# `@MockBean`, `@SpyBean`, and Bean Replacement Mechanisms Across Spring Versions

Mockito can create a mock using `mock(PaymentGateway.class)` or `@Mock` **without Spring**. However, in a test that uses a Spring `ApplicationContext`, the real service is usually instantiated by Spring with its dependencies injected as beans. If the test wants to replace `PaymentGateway` in the context with a mock, a plain `@Mock` field **does not automatically replace the bean** Spring injected into the service.

Therefore, Spring provides a **bean override mechanism in tests**. Annotation names vary across versions: many Spring Boot 3.x projects have `@MockBean` and `@SpyBean`, while projects using Spring Framework 6.2+ have `@MockitoBean` and `@MockitoSpyBean`. In Spring Boot 4.0, those two older Spring Boot annotations were removed.

This lesson explains precisely **what gets replaced**, **when it gets replaced**, **how a spy differs from a mock**, and **when not to start a Spring context just to use Mockito**. The goal is to write readable Java tests that do not send real requests, include business assertions, and resist breaking during refactoring.

> Core rule: **`@Mock` creates a test double inside the test class; `@MockitoBean`/`@MockBean` intervenes in beans inside the Spring test context.** The two annotation groups cannot be swapped merely by changing imports.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish Mockito's `@Mock`/`@Spy` from **Spring bean** mock/spy annotations.
2. Choose the right annotation for Spring Boot 3.3 and earlier, Spring Boot 3.4–3.5, and Spring Boot 4.x.
3. Use `@MockitoBean` to replace a real bean with a mock in the test `ApplicationContext`.
4. Use `@MockitoSpyBean` to wrap an **existing real bean** with a spy; stub using `doReturn(...).when(spy)...` when needed.
5. Understand `REPLACE_OR_CREATE`, `REPLACE` with `enforceOverride = true`, and `WRAP`; choose the right semantics.
6. Avoid errors caused by multiple beans of the same type, missing beans, field names/qualifiers, context caching, AOP proxies, and bean scopes.
7. Write a Spring TestContext test with JUnit Jupiter + Mockito alongside a pure Mockito unit test that does not load Spring.
8. Plan a migration from `@MockBean`/`@SpyBean` to the new API without blindly renaming every annotation.

## 2. Three Testing Levels: Not Every Test Needs Spring

| Testing Level | How the System Under Test Is Created | Replacing Dependencies | When to Use |
| --- | --- | --- | --- |
| Pure Mockito unit test | `new Service(mock)` | `@Mock`, `mock(...)` | Checking logic and interactions when speed and isolation are needed |
| Spring slice/component test | Spring creates a subset of beans/context | `@MockitoBean` or `@MockBean` per version | Checking DI, controllers, MVC slices, or a small group of beans |
| Spring integration test | Spring creates a larger context, possibly with test infrastructure | Selective mocks or real adapters | Checking wiring, configuration, transactions, HTTP/persistence |

A typical pure Mockito test:

```java
@ExtendWith(MockitoExtension.class)
class MembershipServiceUnitTest {
    @Mock MemberGateway members;
    @Mock WelcomePort welcomes;

    @Test
    void registersMemberAndSendsNotification() {
        MembershipService service =
                new MembershipService(members, welcomes);
        when(members.create("lan@example.test")).thenReturn("M-42");

        MembershipReceipt result = service.register("lan@example.test");

        assertEquals(
                new MembershipReceipt("M-42", "lan@example.test"),
                result);
        verify(welcomes).send("lan@example.test", "M-42");
    }
}
```

This snippet uses `MemberGateway`, `WelcomePort`, `MembershipService`, and `MembershipReceipt`, which are fully defined in Section 6. It requires static imports `when`, `verify`, `assertEquals`, and the JUnit/Mockito annotations. **There is no `@SpringBootTest` and no Spring context.** When you do not need to verify bean wiring, this is usually the simplest choice.

If the SUT is obtained from a Spring context:

```java
@Autowired MembershipService service;
@Mock MemberGateway members;
```

then `members` does not automatically replace the bean that `service` received through Spring DI. To replace a bean **inside the context**, you must use Spring's override mechanism or explicitly configure the context.

## 3. Compatibility Matrix by Spring Version

| Platform | Mock Bean Annotation | Spy Bean Annotation | Notes |
| --- | --- | --- | --- |
| Spring Boot 3.3 and older Boot lines supporting this API | `@MockBean` | `@SpyBean` | Provided by Spring Boot Test |
| Spring Boot 3.4–3.5 / Spring Framework 6.2+ | **Prefer** `@MockitoBean` | **Prefer** `@MockitoSpyBean` | Old annotations deprecated since Boot 3.4 |
| Spring Boot 4.x / Spring Framework 7.x | `@MockitoBean` | `@MockitoSpyBean` | Boot's `@MockBean` and `@SpyBean` **have been removed** |
| Spring Framework 6.2+ without Spring Boot | `@MockitoBean` | `@MockitoSpyBean` | Supported by the Spring TestContext framework |

**The two groups have different import packages:**

```java
// Legacy Spring Boot API, no longer present in Boot 4.0:
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.mock.mockito.SpyBean;

// New Spring Framework API (since 6.2):
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

// Pure Mockito; NOT a Spring bean override:
import org.mockito.Mock;
import org.mockito.Spy;
```

The imports above are a **reference table**, not a requirement to import all of them in one test. When writing a test, choose the right group for your framework version.

**Note:** The new mechanism does not match the old one in every attribute. For example, supported annotation locations, creating a bean when missing, proxies, and candidate resolution have differences to verify when upgrading. Do not migrate an entire codebase via search-and-replace without running context tests.

## 4. What Happens When Spring Replaces a Bean in a Test?

Spring TestContext needs to know which beans will be created or replaced **before the context finishes initializing and injecting dependencies**. A bean override is applied while preparing the context for the test so that the Spring-managed SUT receives the appropriate mock/spy.

```mermaid
flowchart TD
    T["JUnit runs Spring TestContext"] --> C["Read @ContextConfiguration / @SpringBootTest"]
    C --> O["Analyze @MockitoBean / @MockitoSpyBean"]
    O --> B{"Override strategy?"}
    B -- "REPLACE_OR_CREATE or REPLACE" --> M["Register mock replacing target bean"]
    B -- "WRAP" --> S["Obtain real bean, wrap with spy"]
    M --> I["Spring injects dependencies into SUT"]
    S --> I
    I --> X["JUnit runs test; when/doReturn, assert, verify"]
```

Concrete example: `MembershipService` has a constructor accepting `MemberGateway`. If a test uses `@MockitoBean MemberGateway members` targeting it properly, the `MembershipService` retrieved from Spring's context receives the **mock bean**, not the real adapter used in production.

Conversely, if the test only declares `@Mock MemberGateway members`, Mockito creates a mock on the test fixture, but Spring **does not automatically update** the `MemberGateway` bean inside the context.

### Replacing a Bean Does Not Replace Every Instance of That Type

- Only Spring-managed beans selected by the override mechanism are affected.
- An object instantiated via `new MemberGatewayImpl()` outside Spring is not replaced.
- A bean created in a **different context** does not automatically receive the same mock.
- Static methods, directly called constructors, and resources created outside Spring do not automatically turn into Mockito mocks.

Therefore, identify the **exact injection boundary** before choosing an annotation.

## 5. Comparing `@Mock`, `@MockBean`, `@MockitoBean`, `@SpyBean`, and `@MockitoSpyBean`

| Annotation | Library | Affects Spring Context? | Runs Real Methods by Default? |
| --- | --- | --- | --- |
| `@Mock` | Mockito | **No** | No; Mockito defaults |
| `@Spy` | Mockito | **Not automatically** | Yes, except stubbed calls |
| `@MockBean` | Legacy Spring Boot Test | **Yes**, mocks a bean | No |
| `@SpyBean` | Legacy Spring Boot Test | **Yes**, spies a bean | Yes |
| `@MockitoBean` | Spring Framework Test | **Yes**, mocks bean via override | No |
| `@MockitoSpyBean` | Spring Framework Test | **Yes**, wraps real bean in a spy | Yes |

**`@InjectMocks` is also not a Spring bean replacement annotation.** It is Mockito's mechanism that attempts to assemble mocks/spies into a target object in the test fixture; it does not control the Spring `ApplicationContext`, does not replace `@Autowired`, and is not equivalent to full Spring dependency injection.

In short, use `@Mock` for **pure unit tests**; only use bean overrides when you **genuinely test the Spring context**.

## 6. Running Java 17 Example: Member Registration

We use a real service taking two collaborators: a gateway to store members and a port to send notifications. Email validation logic still runs for real in every test.

### 6.1. Business Types

```java
record MembershipReceipt(String memberId, String email) {}

interface MemberGateway {
    String create(String email);
}

interface WelcomePort {
    void send(String email, String memberId);
}

final class MembershipService {
    private final MemberGateway members;
    private final WelcomePort welcomes;

    MembershipService(MemberGateway members, WelcomePort welcomes) {
        this.members = java.util.Objects.requireNonNull(members);
        this.welcomes = java.util.Objects.requireNonNull(welcomes);
    }

    MembershipReceipt register(String email) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Invalid email");
        }

        String memberId = members.create(email);
        if (memberId == null || memberId.isBlank()) {
            throw new IllegalStateException("Failed to create member ID");
        }

        welcomes.send(email, memberId);
        return new MembershipReceipt(memberId, email);
    }
}
```

Three key requirements:

1. Invalid input → throw `IllegalArgumentException` **before calling any ports**.
2. Creation succeeds → return the right receipt and **send the notification to the right email with the newly generated ID**.
3. ID creation gateway fails/returns blank → do not send a success notification.

From here, we will replace **beans** rather than merely creating a mock on an arbitrary field.

### 6.2. Spring Configuration for Testing

The `@Configuration` example below creates three beans. The two default adapters throw exceptions if invoked, making it easy to notice if a test fails to replace the right beans:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MembershipTestConfig {
    @Bean
    MemberGateway memberGateway() {
        return email -> {
            throw new IllegalStateException("Do not call real gateway in test");
        };
    }

    @Bean
    WelcomePort welcomePort() {
        return (email, id) -> {
            throw new IllegalStateException("Do not send real notification in test");
        };
    }

    @Bean
    MembershipService membershipService(
            MemberGateway members, WelcomePort welcomes) {
        return new MembershipService(members, welcomes);
    }
}
```

In a real project, this configuration can live in the test source set or be replaced by production configuration depending on the scope you want to verify. The name `MembershipTestConfig` is illustrative only; the dummy ports throw errors with no network or database involved.

## 7. `@MockitoBean`: Testing a Spring Context with Two Replaced Beans

The following example runs on **Spring Framework 6.2+** and JUnit Jupiter via `@SpringJUnitConfig`, without depending on Spring Boot to explain the annotation:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@SpringJUnitConfig(MembershipTestConfig.class)
class MembershipSpringContextTest {
    @Autowired MembershipService service;
    @Autowired ApplicationContext context;

    @MockitoBean(enforceOverride = true) MemberGateway members;
    @MockitoBean(enforceOverride = true) WelcomePort welcomes;

    @Test
    void contextReplacedExpectedBeans() {
        assertSame(members, context.getBean(MemberGateway.class));
        assertSame(welcomes, context.getBean(WelcomePort.class));
    }

    @Test
    void registersSuccessfullyThroughSpringInjectedService() {
        when(members.create("lan@example.test")).thenReturn("M-42");

        MembershipReceipt result = service.register("lan@example.test");

        assertEquals(
                new MembershipReceipt("M-42", "lan@example.test"),
                result);
        verify(members).create("lan@example.test");
        verify(welcomes).send("lan@example.test", "M-42");
    }

    @Test
    void blankEmailDoesNotCallAnyPort() {
        assertThrows(IllegalArgumentException.class,
                () -> service.register("  "));

        verifyNoInteractions(members, welcomes);
    }

    @Test
    void emptyMemberIdFromGatewayDoesNotSendWelcome() {
        when(members.create("lan@example.test")).thenReturn("");

        assertThrows(IllegalStateException.class,
                () -> service.register("lan@example.test"));

        verifyNoInteractions(welcomes);
    }
}
```

**What is tested here:** Spring builds `MembershipService` with both overridden collaborators, and the real code in `MembershipService.register(...)` executes against responses supplied by Mockito. `@MockitoBean(enforceOverride = true)` guarantees candidate beans must exist to be replaced; if the configuration lacks `MemberGateway` or `WelcomePort`, test context preparation fails instead of silently adding new beans.

**You do not need `@ExtendWith(MockitoExtension.class)` just to make `@MockitoBean` work.** `@SpringJUnitConfig` already integrates `SpringExtension` and Spring TestContext's bean override mechanism. `MockitoExtension` is a different tool suited for `@Mock` fields in unit tests that do not need a context.

With Spring Boot, `@SpringJUnitConfig(...)` can be replaced by a test setup like `@SpringBootTest(classes = ...)`, in which case you should pick an appropriate context scope. Do not load the entire application just to check a pure calculation that can be tested via `new Service(mock)`.

## 8. Spring Boot 3.x `@MockBean`: The Legacy Syntax

On Spring Boot 3.3 and earlier, and Boot 3.4–3.5 projects not yet migrated, tests may use:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;

@SpringBootTest(classes = MembershipTestConfig.class)
class LegacyMembershipBootTest {
    @Autowired MembershipService service;

    @MockBean MemberGateway members;
    @MockBean WelcomePort welcomes;

    @Test
    void register() {
        when(members.create("lan@example.test")).thenReturn("M-42");

        assertEquals("M-42",
                service.register("lan@example.test").memberId());
        verify(welcomes).send("lan@example.test", "M-42");
    }
}
```

The snippet above assumes JUnit and static imports matching Section 7. `@MockBean` is a **Spring Boot API**, not a direct Mockito API; it adds or replaces beans in the Boot test context depending on configuration.

**Important version notes:**

- In Spring Boot **3.4**, `@MockBean` and `@SpyBean` were marked deprecated in favor of Spring Framework annotations.
- In Spring Boot **4.0**, these older Boot annotations **no longer exist**; legacy imports will fail to compile.
- For projects still on Boot 3.3, Spring Framework 6.2's `@MockitoBean` may **not exist yet**, so do not simply change imports without upgrading to a compatible platform.

Do not confuse deprecation warnings with a Mockito error: on Boot 3.4–3.5, old code may still run, but migration should be planned before upgrading to Boot 4.

## 9. `@SpyBean` and `@MockitoSpyBean`: Preserving Real Methods

**Mock bean:** does not execute real implementations by default, letting tests actively stub responses.

**Spy bean:** wraps a **bean with a real implementation**, calling real methods by default; tests can replace selected calls and verify interactions. This can be useful when preserving part of a behavior, though it also makes tests more likely to depend on implementation details.

Example:

```java
class FeePolicy {
    long baseFee() {
        return 10_000L;
    }

    long total(int packages) {
        if (packages <= 0) {
            throw new IllegalArgumentException("Package count must be positive");
        }
        return baseFee() + 1_000L * packages;
    }
}
```

With the new Spring TestContext API:

```java
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.verify;

@SpringJUnitConfig(FeePolicySpyTest.Config.class)
class FeePolicySpyTest {
    @Configuration(proxyBeanMethods = false)
    static class Config {
        @Bean FeePolicy feePolicy() {
            return new FeePolicy();
        }
    }

    @MockitoSpyBean FeePolicy feePolicy;

    @Test
    void runsRealMethodWhenUnstubbed() {
        assertEquals(12_000L, feePolicy.total(2));
    }

    @Test
    void overridesOneMethodWhileKeepingTheRestReal() {
        doReturn(20_000L).when(feePolicy).baseFee();

        assertEquals(22_000L, feePolicy.total(2));
        verify(feePolicy).baseFee();
    }
}
```

**Why use `doReturn`?** On a spy, `when(spy.method()).thenReturn(...)` can **call the real method during the Arrange phase**, causing I/O, mutating state, or throwing exceptions. `doReturn(...).when(spy)...` avoids executing the method while declaring the stub.

### Legacy `@SpyBean`

In Spring Boot 3.x projects still using the legacy API:

```java
import org.springframework.boot.test.mock.mockito.SpyBean;

// Inside a Spring Boot 3.x test class where a FeePolicy bean exists:
@SpyBean FeePolicy feePolicy;
```

When moving to Spring Boot 4.x, use Spring Framework's `@MockitoSpyBean` and re-check bean wrapping semantics, AOP proxies, and candidate selection—not just the annotation rename.

## 10. Distinguishing `REPLACE_OR_CREATE`, `REPLACE`, and `WRAP`

Spring Framework TestContext defines the **override strategies** used by `@MockitoBean` and `@MockitoSpyBean`:

| Declaration | Strategy | When Target Bean Does Not Exist | Meaning |
| --- | --- | --- | --- |
| `@MockitoBean` | `REPLACE_OR_CREATE` | **Creates a new mock bean** | Replaces a bean or supplies a mock if missing |
| `@MockitoBean(enforceOverride = true)` | `REPLACE` | **Fails** | Only accepts replacing an existing real bean |
| `@MockitoSpyBean` | `WRAP` | **Fails** | Must have exactly one candidate bean to wrap |

This significantly affects test reliability.

Suppose a configuration module accidentally drops the `PaymentGateway` bean. A test with default `@MockitoBean PaymentGateway payments` may still create a new bean and allow the Spring context to start. If the goal is to verify that the production bean **must be present** and replaced, use:

```java
@MockitoBean(enforceOverride = true)
PaymentGateway payments;
```

Of course, `PaymentGateway` must be a type declared in the corresponding application; this is a standalone snippet illustrating syntax, not part of `MembershipService` above.

**Do not assume `REPLACE_OR_CREATE` is always wrong:** in a slice test, you may intentionally omit the real adapter and want a new mock bean to satisfy injection. What matters is knowing whether the test is **replacing an existing bean** or **creating a missing one**.

## 11. Multiple Beans of the Same Type: `name` and `@Qualifier`

Suppose the context has two mail-sending ports:

```java
interface MailPort {
    void send(String recipient);
}

@Configuration(proxyBeanMethods = false)
class MailConfig {
    @Bean("primaryMail")
    MailPort primaryMail() {
        return recipient -> { };
    }

    @Bean("backupMail")
    MailPort backupMail() {
        return recipient -> { };
    }
}
```

Then:

```java
@MockitoBean MailPort mail;
```

can be ambiguous because multiple candidate beans exist. Specify which one:

```java
@MockitoBean(name = "primaryMail", enforceOverride = true)
MailPort primaryMail;
```

or use a qualifier where appropriate:

```java
@MockitoBean
@Qualifier("primaryMail")
MailPort mail;
```

Here `MailPort` is an illustrative interface, and the two no-op implementations simply represent **two beans of the same type**; this is not production email-sending code. `primaryMail`/`backupMail` are **bean names**, not necessarily class names. This snippet requires importing `@Configuration` and `@Bean` from `org.springframework.context.annotation` as in Section 6's configuration.

**Candidate lookup mechanism in newer Spring Framework:**

1. The field annotation indicates the **type** to mock/spy.
2. Multiple beans of that type → Spring can use `@Qualifier`.
3. Without an explicit qualifier, the **field name** may serve as a fallback qualifier.
4. `name`/`value` on the annotation can state the **bean name** directly.

Do not rely on accidental field names when multiple beans share a type. For important beans, choose an explicit qualifier/name so readers know exactly which bean was replaced.

## 12. Context Caching: Same Mock Type Does Not Guarantee Context Reuse

Spring TestContext has a **context cache** to reuse contexts with equivalent configuration across test classes, reducing startup time.

However, **bean overrides are part of the context configuration**. Two test classes with different configurations may force Spring to create separate contexts. In particular, with `@MockitoBean`/`@MockitoSpyBean`, qualifiers and **fallback field names** can affect the context cache key.

For example:

```java
// Test A
@MockitoBean PaymentGateway paymentGateway;

// Test B
@MockitoBean PaymentGateway payments;
```

Even though both fields have the same type, differing names can affect the context cache in some setups. **Use consistent field names and qualifiers** across test classes that replace the same bean.

Useful principles:

- Keep override declarations consistent across tests sharing a context.
- Do not overuse `@DirtiesContext`; it evicts the context from cache and can make the suite slow.
- Avoid having each test class define a long, distinct list of mock beans when pure unit tests would suffice.
- Distinguish **reusing a context** from **reusing stubbing/verification history**. Spring has appropriate mock reset mechanisms between tests depending on configuration; do not rely on mock state from an earlier test.

Each test class should maintain **its own data and stubbing per scenario**, even when Spring reuses a context. If a test only passes when executed in a specific order, that is a test isolation bug to fix.

## 13. `@MockitoSpyBean` with Spring AOP Proxies and `@Transactional`

When a real bean has `@Transactional`, `@Cacheable`, or `@Retryable`, Spring may wrap it in an **AOP proxy**. Mock replacement and spy wrapping behave **differently**:

- `@MockitoBean` replaces the bean with a **plain mock**, bypassing parts of the original bean's post-processing; the replacement mock is not an AOP proxy of the real bean.
- `@MockitoSpyBean` wraps the real bean instance in a spy; if the original bean has a Spring AOP proxy, that proxy may still sit **outside the spy**.
- When tests verify/stub a spy through a proxied reference, behavior can depend on the proxy/target structure. Consult the `@MockitoSpyBean` documentation and target the appropriate object for your version and proxy type when needed.

**Important consequence:** a `@MockitoBean` test **does not prove** that transaction/cache/retry advice on the replaced bean still works. It only verifies that other beans cooperate properly with a fake collaborator. To prove `@Transactional` starts real transactions or `@Cacheable` works, use integration tests with the real bean and appropriate environment.

With spies, **self-invocation** between methods may bypass the proxy in ways you do not expect. Do not use a chain of internal `verify(spy)...` calls to claim Spring AOP was applied. Verify observable effects and transaction boundaries at the right test layer.

## 14. Scope, `FactoryBean`, and Spy Limitations

Bean override mechanisms do more than change a field value; they can alter **bean lifecycle**.

In modern Spring Framework mechanics:

- A non-singleton bean (such as `prototype`) replaced by `@MockitoBean` can become a **singleton mock** in tests.
- Wrapping a non-singleton bean with `@MockitoSpyBean` can likewise cause the bean definition to be handled as a singleton within the test scope.
- For beans produced by a `FactoryBean`, mock/spy overrides apply to the **product object produced by the `FactoryBean`**, rather than simply spying the factory object itself.
- Certain scoped proxies cannot be wrapped by `@MockitoSpyBean` in the usual way.

Consequently, a test using a mock bean **does not prove the request/prototype lifecycle of the real bean**. If your problem concerns scope, per-request instantiation, or AOP proxies, test separately with real beans.

With spies in particular, there must be **exactly one candidate bean** to wrap. A missing bean or multiple unresolved candidates of the same type can cause context preparation to fail.

## 15. Spring Boot Slice Tests vs. Full Context: Choose the Smallest Level

Spring Boot offers slice tests that load only part of an application, such as an MVC/controller slice. In those tests, the controller's service dependencies are typically **not loaded as full production beans**, so a mock bean must be supplied at the boundary:

```java
// Conceptual sketch: the @WebMvcTest import varies by Boot version.
@WebMvcTest(MembershipController.class)
class MembershipControllerWebTest {
    @Autowired MockMvc mvc;

    @MockitoBean MembershipService service;

    @Test
    void registerReturnsCreated() throws Exception {
        // Stub service, call mvc.perform(...), assert response.
    }
}
```

This snippet is an **illustrative skeleton** and will not compile as-is because it omits the controller definition and request setup. Use `@MockitoBean` when your Spring Framework/Boot version supports it; on older Boot, the corresponding syntax is `@MockBean`.

**Note on upgrading to Spring Boot 4:** Mockito bean annotations are not the only thing changing; several Spring Boot test annotations and auto-configurations moved packages/modules as well. When writing slice tests, check imports **for your project's exact Boot version** rather than copying Boot 3.x imports verbatim into Boot 4.

Selection rules:

| What Do You Want to Prove? | Appropriate Test |
| --- | --- |
| Does the service process inputs/outputs properly on its own? | Pure Mockito unit test |
| Does the controller map HTTP status/body properly? | MVC slice, mocking the service bean |
| Does Spring inject the right beans, qualifiers, profiles, or conditional config? | Spring TestContext/component test |
| Do real transactions, repositories, SQL, and migrations work? | Integration test with an appropriate adapter/database |
| Spy a real bean to selectively observe side effects? | Context test with `@MockitoSpyBean`, keeping proxies in mind |

Do not use `@SpringBootTest` for every service in a project. Overly large contexts make tests slow, complex, and sensitive to configuration/infrastructure outside what needs verification.

## 16. Migrating `@MockBean`/`@SpyBean` to the New Annotations

When upgrading from Boot 3.x to a line supporting Spring Framework bean overrides—and especially Boot 4.x—follow a safe process:

1. **Identify the exact Spring Boot and Spring Framework versions**; do not infer them from old test syntax.
2. **Update imports** from `org.springframework.boot.test.mock.mockito` to `org.springframework.test.context.bean.override.mockito`.
3. For simple fields, convert `@MockBean` → `@MockitoBean` and `@SpyBean` → `@MockitoSpyBean`; re-run tests to verify.
4. If old annotations were placed inside `@Configuration`/`@TestConfiguration`, **do not keep them there**. Move them to fields or type-level annotations on the **test class**, a shared superclass/interface, or a custom composed annotation supported by the new version.
5. Check for missing beans: if the intent is to **replace a bean that must exist**, consider `@MockitoBean(enforceOverride = true)`.
6. When multiple beans share a type, declare `@Qualifier` or `name` explicitly; keep field names stable so context caching stays effective.
7. Review spy tests involving AOP proxies, `FactoryBean`, special scopes, and real side effects.
8. Run the suite slice by slice and with full context; fix mismatches at the configuration source rather than loosening overrides just to turn tests green.

### Before and After: Simple Field Case

```java
// Spring Boot 3.x:
@MockBean MemberGateway members;
@SpyBean FeePolicy feePolicy;

// Spring Framework 6.2+ / newer Spring Boot:
@MockitoBean MemberGateway members;
@MockitoSpyBean FeePolicy feePolicy;
```

This is a **two-version comparison**—do not place all four fields in the same test. Ensure `FeePolicy` has a single real bean before using a spy.

### Before and After: Using `@TestConfiguration` to Group Mocks

In older Boot, a `@TestConfiguration` could contain multiple `@MockBean` fields. With the new API, that placement is **not supported**; declare overrides at the test class level instead:

```java
// Example on a test class using Spring Framework 6.2+:
@MockitoBean(types = {MemberGateway.class, WelcomePort.class})
@SpringJUnitConfig(MembershipTestConfig.class)
class MembershipGroupOverrideTest {
    @Autowired MembershipService service;

    @Test
    void contextLoads() {
        assertNotNull(service);
    }
}
```

`@MockitoBean(types = {...})` at the class level is one option for sharing multiple mock beans, though it does not provide fields directly for stubbing. If a test needs to stub/verify, you can retrieve the bean from `ApplicationContext` or declare field annotations on the test. The snippet above needs JUnit's `assertNotNull`. A custom composed annotation is another option for override sets reused across multiple test classes.

**Do not mechanically carry over legacy attributes** such as `classes`/`value` without checking the new `@MockitoBean` schema: the API and bean lookup rules are not identical.

## 17. Mock Lifecycle vs. Pure `@Mock`

In a pure unit test:

```java
@ExtendWith(MockitoExtension.class)
class UnitTest {
    @Mock MemberGateway members;
}
```

`MockitoExtension` manages the test class's mocks. There is no Spring `ApplicationContext` to alter.

In a Spring context test:

```java
@SpringJUnitConfig(MembershipTestConfig.class)
class ContextTest {
    @MockitoBean MemberGateway members;
}
```

Spring TestContext manages the bean override and appropriate lifecycle of the mock inside the context. Mockito still provides stubbing and verification, while **registering and selecting the bean** belongs to Spring.

Spring Boot 4 also removed certain older listeners that previously helped process pure Mockito annotations inside Spring tests. If your `@Mock` or `@Captor` fields are no longer initialized in a context test after upgrading, use **`MockitoExtension` when you truly need pure Mockito annotations**, or create mocks explicitly in the test method. Do not confuse that with `@MockitoBean`, which handles bean overrides via Spring.

Some setups also reset Spring-managed mocks after each test. Regardless of exact reset rules per version and configuration, **never write tests that depend on interaction history or stubs from previous tests**, and do not call `Mockito.reset(...)` indiscriminately in teardown.

## 18. Common Errors and How to Diagnose Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `@Autowired` service still calls real adapter | Test uses `@Mock` with no bean override | Use `@MockitoBean` / `@MockBean` appropriate for the version |
| `Cannot resolve symbol MockBean` when upgrading to Boot 4 | Legacy API was removed | Migrate to Spring Framework's `@MockitoBean` |
| `Cannot resolve symbol MockitoBean` on older Boot | Spring Framework lacks the new annotation | Use the API supported by your platform or upgrade compatibly |
| Test boots even though production bean is missing | `@MockitoBean` defaults to `REPLACE_OR_CREATE` | Use `enforceOverride = true` if the bean must exist |
| `@MockitoSpyBean` reports bean not found | `WRAP` requires a real bean and does not create one | Import/configure the bean; check scope and qualifiers |
| `NoUniqueBeanDefinitionException` or wrong target overridden | Multiple beans of the same type; missing qualifier/name | Specify `name`/`@Qualifier`; inspect wiring |
| Suite creates too many contexts | Inconsistent field names/qualifiers and override configs | Standardize field names, reduce context variants, prefer pure unit tests |
| Spy triggers real HTTP during stubbing | `when(spy.call()).thenReturn(...)` calls real method | Use `doReturn(...)` or a mock bean if real logic is not needed |
| `NotAMockException` when verifying a proxied bean | Actual reference is an AOP proxy, not directly the Mockito spy | Inspect proxy/target; verify behavior, use appropriate Spring Test API |
| Mock bean test fails to verify `@Transactional` | Mock replacement bypasses the real bean's AOP | Write integration tests with the real bean and transactions |
| Test only passes when run in isolation | Context cache state, shared fixtures, reset/parallel execution | Isolate stubbing per test; do not share mutable state |
| `@MockBean` inside `@TestConfiguration` stops working after migration | New API does not support that placement | Move overrides to test class / type-level |
| Bean with same name in another context still calls real code | Bean override applies to **one specific test context** | Check context hierarchy, bean owner, and test configuration |

If a test fails during context initialization, read the **root cause** before switching annotations: the error may be `NoSuchBeanDefinitionException`, bean name mismatch, multiple candidates, scope, or context configuration rather than Mockito failing to create a mock.

## 19. Checklist for Choosing the Right Version and Scope

Before adding a mock bean, ask yourself:

1. **Do I need a Spring context?** If not, use `@Mock` and instantiate the real SUT via its constructor.
2. **Which Spring Boot version does the project run?** Boot 3.3 and earlier use the older Boot API; Boot 3.4–3.5 should migrate; Boot 4 uses the new Spring Framework annotations.
3. **Does the target bean exist?** `@MockitoBean` can create one if missing; `@MockitoSpyBean` requires exactly one existing bean.
4. **Are there multiple beans of the same type?** Use `name`/`@Qualifier` to pick the right one.
5. **Do real methods truly need to execute?** If not, use a mock instead of a spy.
6. **Does the bean have transactions/caching/AOP or a special scope?** Tests with spies/mocks may not preserve production semantics.
7. **Is the suite slowing down from too many contexts?** Consider narrower slices or pure unit tests; keep mock field names and qualifiers consistent.
8. **Has the business outcome been asserted?** Verifying a single call does not prove the SUT handles the output properly.

A good test expresses the **exact Spring contract being verified**, instead of slapping an annotation onto every service.

## 20. Practice Exercises

### Exercise A — Choose the Right Annotation

For the three tests below, pick an annotation and explain why:

1. `DeliveryFeeService` is created via `new DeliveryFeeService(gateway)` in JUnit 5; only shipping fees need to be mocked.
2. `PaymentController` is loaded in a Spring MVC slice; the `PaymentService` bean needs to be replaced with a mock.
3. `TaxPolicy` is a real bean in the Spring context; you want real methods to run, while stubbing one auxiliary lookup for the test.

**Hint:** Consider `@Mock`, `@MockitoBean`, and `@MockitoSpyBean` respectively on a Spring platform supporting the new API. On legacy Boot, use the corresponding legacy annotation names.

### Exercise B — Member Registration

Based on `MembershipService` in Section 6:

1. Write a pure Mockito test with `@ExtendWith(MockitoExtension.class)`, two `@Mock` fields, and the real SUT.
2. Write a Spring TestContext test with `@SpringJUnitConfig` and two `@MockitoBean(enforceOverride = true)` fields.
3. Try removing the `WelcomePort` bean from the test config. The context test with `enforceOverride = true` should fail appropriately; explain why default `@MockitoBean` can mask missing beans.
4. Add a second `WelcomePort` bean; use `@Qualifier` or `name` to target the exact bean to replace.
5. Measure execution time for 10 pure tests vs. 10 context tests under the same conditions; explain why context count should be limited.

### Exercise C — Spy and AOP

1. Define a real `FeePolicy` as a Spring `@Bean`, using `@MockitoSpyBean`.
2. Stub `baseFee()` with `doReturn(...)` and assert `total(...)`.
3. Try `when(spy.baseFee()).thenReturn(...)` on a method with a hypothetical side effect; explain the risk.
4. If the bean is wrapped by `@Transactional`/`@Cacheable`, explain why a single `verify(...)` call does not prove advice behavior.

### Exercise D — Upgrading Spring Versions

A Spring Boot 3.4 project has 25 `@MockBean` tests, 3 `@SpyBean` tests, and one `@TestConfiguration` containing multiple `@MockBean` fields.

1. List tests using **field annotations** and tests using **annotations inside configuration**.
2. Convert fields to `@MockitoBean`/`@MockitoSpyBean` and update imports.
3. Replace annotations in `@TestConfiguration` with test-class annotations or composed annotations.
4. Verify spy tests have a single real bean; check fields sharing a type with different names/qualifiers.
5. Re-run the suite and compare the number of contexts created, cache warnings, or missing beans.

### Self-Check Questions

- Why does `@Mock` not automatically replace a bean injected by Spring?
- Why is `@MockitoBean(enforceOverride = true)` helpful when verifying wiring?
- Does `@MockitoSpyBean` automatically create a new bean if no candidate exists?
- When do `@MockBean`/`@SpyBean` stop compiling?
- Why can renaming a field from `payments` to `paymentGateway` affect the context cache?
- Does a mock bean preserve `@Transactional` semantics from the original bean?

## 21. Official Reference Documentation

- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): override semantics, qualifiers, AOP, and scopes.
- [Spring Framework — Bean Overriding in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html): override model in Spring TestContext.
- [Spring Boot 3.4 — @MockBean Javadoc](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/test/mock/mockito/MockBean.html): marked deprecated in favor of the Spring Framework API.
- [Spring Boot 3.4 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.4-Release-Notes): warnings on differences between old and new APIs.
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide): details on removing `@MockBean`/`@SpyBean` and moving mock configuration out of `@Configuration`.

The example versions here reflect **published change milestones**. In practice, always verify the exact version in your project's build before choosing imports and annotation attributes.

## 22. Summary

**`@MockBean` and `@SpyBean` are legacy Spring Boot APIs for replacing or spying beans in a test context.** They were deprecated in Spring Boot 3.4 and removed in Boot 4.0; the modern mechanism uses Spring Framework's **`@MockitoBean` and `@MockitoSpyBean`**.

More important than renaming is **correct semantics**: `@MockitoBean` defaults to replace-or-create; `enforceOverride = true` requires the target bean to exist; `@MockitoSpyBean` wraps a single real bean. Qualifiers, bean names, AOP proxies, scopes, and context caches can all influence test results.

**Prefer pure Mockito unit tests** for service logic, load a Spring context only when verifying wiring or a slice, and never use spies/mocks as substitutes for testing real infrastructure behavior. Regardless of which annotation you use, tests must run real business code, assert outputs, and verify meaningful interactions—that is how you keep a test suite trustworthy across Spring upgrades and application refactoring.
