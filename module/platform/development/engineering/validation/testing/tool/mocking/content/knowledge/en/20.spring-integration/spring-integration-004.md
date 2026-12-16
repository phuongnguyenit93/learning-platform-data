# Compatibility and Annotation Migration Roadmap Across Spring Boot and Spring Framework

## 1. Why Did a Mockito Annotation Suddenly Trigger Warnings?

A Spring Boot project may already have hundreds of tests written like this:

~~~java
@SpringBootTest
class QuoteServiceTest {
    @MockBean
    private CatalogClient catalog;
}
~~~

Upon upgrading Spring Boot, the IDE starts warning that `@MockBean` is deprecated. Moving further to Spring Boot 4, the old import no longer exists. A developer hastily changes `@MockBean` to `@Mock`; the test compiles, yet the service inside the Spring `ApplicationContext` uses a different bean—not the mock just declared.

The issue lies in the fact that **the annotations perform two distinct jobs**:

- **Pure Mockito:** creates a test double inside the test instance, such as `@Mock` initialized by `MockitoExtension`.
- **Spring TestContext:** replaces or wraps a **bean inside the `ApplicationContext`**, so Spring-managed components are injected with the right mock or spy.

Starting in **Spring Framework 6.2**, Spring TestContext provides `@MockitoBean` and `@MockitoSpyBean`. Spring Boot 3.4 marked Boot's `@MockBean` and `@SpyBean` as **deprecated**, and Spring Boot 4.0 **removed** the two legacy annotations. This is a change requiring an understanding of **packages, bean scope, versions, and behavior**, not just search-and-replace renaming.

This lesson belongs to the **Spring Integration** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module. The module's goal is practicing test doubles and Mockito to isolate dependencies in Java unit tests—from stubbing and argument matchers to verification and `ArgumentCaptor`; distinguishing mocks, stubs, fakes, and spies; and verifying just enough interactions so tests remain resilient under refactoring. This lesson focuses strictly on **compatibility and the annotation migration path when integrating Mockito with Spring Boot and Spring Framework**.

After this lesson, you can:

1. Identify which Spring Boot/Framework versions do or do not include bean-mocking annotations.
2. Distinguish `@Mock`, `@Spy`, `@MockBean`, `@SpyBean`, `@MockitoBean`, and `@MockitoSpyBean`.
3. Migrate imports and mock bean declarations from Boot 3.x to Framework 6.2+.
4. Understand `REPLACE_OR_CREATE`, `enforceOverride`, bean qualifiers, and bean existence requirements for spies.
5. Move annotations placed on `@Configuration` to locations supported by Spring TestContext.
6. Keep tests fast when a Spring Context is unnecessary and avoid inflating the number of contexts.
7. Recognize risks with Spring AOP proxies, bean scopes, resets, and parallel test execution.
8. Build a phased migration roadmap instead of performing blind bulk text replacement.

> **Documentation Reference Baseline:** changes are presented according to Spring Framework 6.1, 6.2, 7.0/7.1 and Spring Boot 3.3, 3.4, 3.5, 4.0–4.2. Always check the documentation for the exact version branch your project manages; do not assume the latest version is what is deployed.

## 2. Version Map: Who Provides Which Annotation?

The table below describes combinations **typically managed by Spring Boot dependency management**, not advice to mix Spring versions arbitrarily.

| Spring Boot Branch | Typical Spring Framework Branch | Boot `@MockBean` / `@SpyBean` | Framework `@MockitoBean` / `@MockitoSpyBean` | Reasonable Action |
| --- | --- | --- | --- | --- |
| **3.3.x** | **6.1.x** | Present, no deprecation warning from Boot 3.4 yet | **Not yet available** | Keep Boot annotations or write pure Mockito unit tests; do not change imports to a nonexistent annotation |
| **3.4.x** | **6.2.x** | Present, **deprecated since 3.4.0** | Present, introduced in Framework 6.2 | Start migrating tests to the Framework annotations |
| **3.5.x** | **6.2.x** | Retained for transition support, still deprecated | Present | Complete migration before a major upgrade |
| **4.0.x / 4.1.x** | **7.0.x** | **Removed** | Present | Use Framework annotations; also review the Boot 4 migration guide |
| **4.2.x** | **7.1.x** | Do not use removed Boot annotations | Present | Keep Framework annotations and check new APIs in 7.1 documentation |

Official sources:

- [Spring Boot 3.4 API — `@MockBean` deprecated since 3.4](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/test/mock/mockito/MockBean.html).
- [Spring Framework 6.2.0 API — `@MockitoBean`, Since 6.2](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoBean.html).
- [Spring Boot 4.0 Migration Guide — removal of `@MockBean`/`@SpyBean`](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide).
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html).

### 2.1. "Deprecated" vs. "Removed"

**Deprecated:** code may still compile and run, yet the compiler/IDE signals that a replacement is needed and the API may eventually be dropped.

**Removed:** the old import or symbol no longer exists in the target library version; tests will fail to compile if they continue using it.

In Spring Boot 3.4/3.5:

~~~java
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.mock.mockito.SpyBean;
~~~

is the **legacy, deprecated** API.

In Spring Boot 4.x, do not continue using those two imports. The primary replacement is:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
~~~

Remember: the new annotations belong to **Spring Framework, `spring-test` module**, not the `org.springframework.boot.test.mock.mockito` package.

### 2.2. Do Not Upgrade `spring-test` Alone Just to "Get the New Annotations"

Spring Boot manages a synchronized set of dependencies. If a Boot 3.3 / Framework 6.1 project forcibly overrides `spring-test` alone to 6.2 just to import `@MockitoBean`, you risk API mismatches across `spring-core`, `spring-context`, `spring-test`, and other components.

**Safe path:** upgrade Spring Boot to a branch that ships Framework 6.2 via Boot's BOM or dependency management, then migrate annotations. If the project must stay on Boot 3.3, continue using the annotations compatible with that branch or pure Mockito tests.

## 3. Three Distinct Layers: Mockito, Spring TestContext, Spring Boot

~~~mermaid
flowchart TB
    T["JUnit Test"] --> D{"Needs ApplicationContext?"}
    D -- "No" --> M["MockitoExtension + @Mock + real SUT"]
    D -- "Yes" --> S["Spring TestContext / Spring Boot Test"]
    S --> B{"Which Spring Framework version?"}
    B -- "6.1 or older" --> O["Spring Boot @MockBean / @SpyBean if supported by branch"]
    B -- "6.2 or 7.x" --> N["@MockitoBean / @MockitoSpyBean from spring-test"]
    N --> C["Replace/wrap bean in test ApplicationContext"]
    O --> C
    M --> E["No Spring Context loaded"]
    C --> F["Spring injects mock/spy into SUT bean"]
~~~

**Pure Mockito**:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderUnitTest {
    @Mock PaymentGateway paymentGateway;
}
~~~

The mock belongs to the test object. You must actively pass it to the SUT's constructor; it does not automatically replace beans in Spring.

**Spring TestContext**:

~~~java
@SpringJUnitConfig(TestConfig.class)
class OrderSpringTest {
    @MockitoBean PaymentGateway paymentGateway;
}
~~~

The annotation is processed by Spring TestContext infrastructure. It creates/overrides a bean in the test's `ApplicationContext`, allowing Spring to inject it into other services.

**Spring Boot Test**:

~~~java
@SpringBootTest
class OrderBootTest {
    @MockitoBean PaymentGateway paymentGateway;
}
~~~

`@SpringBootTest` builds a Spring application context according to Boot, while `@MockitoBean` is still provided by **Spring Framework**.

### 3.1. When Is `@Mock` the Better Choice?

If you want to test a service that only uses constructor injection and does not need properties, transactions, auto-configuration, AOP, or the web layer, a test with `MockitoExtension`:

- Does not need to initialize an `ApplicationContext`.
- Gives direct control over mocks and fixtures.
- Carries less risk of context caching or bean ambiguity issues.
- Usually runs faster and is easier to refactor.

Do not use `@MockitoBean` merely because the production application is built with Spring Boot. Choose it when what you need to test **involves Spring wiring or Spring TestContext behavior**.

## 4. Comparing Old and New Annotations by Purpose

| Need | Pure Mockito | Spring Boot 3.3 and Earlier / Legacy API in 3.4–3.5 | Spring Framework 6.2+ / Boot 3.4+ and 4.x |
| --- | --- | --- | --- |
| Create a mock instance | `@Mock` | `@Mock` | `@Mock` |
| Create a spy instance | `@Spy` | `@Spy` | `@Spy` |
| Replace a bean with a mock in context | Not automatic | `@MockBean` | **`@MockitoBean`** |
| Wrap a real bean with a spy | Not automatic | `@SpyBean` | **`@MockitoSpyBean`** |
| Create a mock via API | `Mockito.mock(Type.class)` | Also available | Also available |
| Override a bean without Mockito | Not Mockito | Can use test configuration | `@TestBean` (Spring TestContext) |
| Run SUT without opening a context | `@ExtendWith(MockitoExtension.class)` | Also available | Also available |

Bean override annotations do not replace `when`, `thenReturn`, `doThrow`, `verify`, or `ArgumentCaptor`. **Mockito stubbing/verification remains Mockito**, while the annotation determines which mock is placed inside the Spring container.

### 4.1. Renaming Alone Is Not Enough

A test might rely on:

- Annotations on **fields** vs. on `@Configuration`.
- Type-level declarations with multiple beans.
- Bean names and `@Qualifier`.
- Whether the target bean actually exists.
- `@SpyBean` across multiple beans of the same type.
- Beans with special scopes, `FactoryBean`, or Spring AOP proxies.
- Context hierarchies, context caches, and resets between tests.

These cases require verifying **annotation semantics**, not just changing imports.

## 5. Spring Framework 6.2.0 Milestone and Later APIs

One easily overlooked detail: even within the **Framework 6.2** line, annotation declaration capabilities evolved across patch releases.

- **Framework 6.2.0:** `@MockitoBean` and `@MockitoSpyBean` already exist and support declarations on **test fields**.
- **Framework 6.2.2 and later:** `@MockitoBean` adds support for `types` for **type-level** declarations; subsequent 6.2 releases support repeatable or composed annotations per the corresponding Javadoc.
- **Framework 6.2.6 and later:** the `contextName` attribute appears for `@ContextHierarchy` scenarios.
- **Framework 7.1:** current documentation also describes supporting annotations on **test constructor parameters**; do not backport that syntax to 6.2.0 if that branch's Javadoc does not support it.

Therefore, the **field-level example** below is chosen as the most broadly compatible pattern from initial Framework 6.2 through 7.x:

~~~java
@MockitoBean
CatalogClient catalog;
~~~

Do not write:

~~~java
// Do not assume this works on every 6.2.0 release:
@MockitoBean(types = CatalogClient.class)
class QuoteTest { }
~~~

before confirming your project uses Framework 6.2.2+.

Detailed references:

- [`@MockitoBean` Javadoc Framework 6.2.0](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoBean.html).
- [`@MockitoBean` Javadoc Framework 6.2.19](https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoBean.html).
- [Spring Framework reference — Mockito bean overrides](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html).

## 6. Before and After: Migrating Field-Level `@MockBean`

Example test in Boot 3.3 or legacy code in Boot 3.4/3.5:

~~~java
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PriceServiceTest {
    @MockBean
    CatalogClient catalog;

    @Autowired
    QuoteService quotes;

    @Test
    void usesCatalogResponse() {
        when(catalog.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        Quote actual = quotes.create("BOOK-1", 2);

        assertEquals(
                new Quote("BOOK-1", 2, new BigDecimal("100.00")),
                actual);
    }
}
~~~

Once on Boot 3.4+ / Framework 6.2+, update the import and annotation:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PriceServiceTest {
    @MockitoBean
    CatalogClient catalog;

    @Autowired
    QuoteService quotes;

    @Test
    void usesCatalogResponse() {
        when(catalog.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        Quote actual = quotes.create("BOOK-1", 2);

        assertEquals(
                new Quote("BOOK-1", 2, new BigDecimal("100.00")),
                actual);
    }
}
~~~

Both examples test the **real SUT bean**. The difference is the **annotation used to replace the catalog bean in the test context**. All Mockito and JUnit `when`, `verify`, and `assertEquals` calls keep their original roles.

**Note on short examples:** `CatalogClient`, `QuoteService`, and `Quote` are defined in full in Section 9 so you can practice without guessing implementations.

## 7. Migrating `@SpyBean` to `@MockitoSpyBean`

When you want to preserve a bean's real behavior and only observe or replace one method, legacy code may use:

~~~java
import org.springframework.boot.test.mock.mockito.SpyBean;

@SpyBean
PriceFormatter formatter;
~~~

After migration:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

@MockitoSpyBean
PriceFormatter formatter;
~~~

**Do not equate spies with mocks:**

- `@MockitoBean` **replaces** a bean with a Mockito mock; unstubbed calls use Mockito's default answers.
- `@MockitoSpyBean` **wraps** an existing bean with a Mockito spy; unstubbed calls run the real implementation.
- A spy can trigger real I/O if the wrapped bean is a JDBC repository, HTTP client, or file writer.

When stubbing a spy while avoiding running the real method during setup:

~~~java
doReturn("FORMAT_FOR_TEST")
        .when(formatter)
        .format(any(BigDecimal.class));
~~~

Be cautious with:

~~~java
when(formatter.format(any(BigDecimal.class)))
        .thenReturn("FORMAT_FOR_TEST");
~~~

on a spy: `when(spy.realMethod())` can execute the real implementation while configuring the stub.

### 7.1. Having an Existing Bean Is a Crucial Difference

`@MockitoSpyBean` requires an **existing target bean** to wrap with a spy, following the `WRAP` strategy. If the context has no bean or cannot resolve a single candidate, context creation may fail.

With `@MockitoBean`, default behavior can **replace an existing bean or create a new mock bean if missing**, following the `REPLACE_OR_CREATE` strategy.

This is why spy migration should not rely on a blind replace-all when older tests depended on Boot automatically adding a spy in certain situations.

## 8. `REPLACE_OR_CREATE`, `enforceOverride`, and the "Orphan Mock Bean" Bug

Consider:

~~~java
@MockitoBean
CatalogClient catalog;
~~~

The framework searches for a bean matching the type/qualifier. If none exists, it can create a new mock bean. This is handy when a slice test lacks a required collaborator for injection.

However, in an **integration test checking wiring**, that behavior can hide a bug: the real service is supposed to depend on a `catalogService` bean, yet a typo in the test's type or configuration causes the real bean never to appear; the annotation creates a new mock and the context still boots.

To require that the **target bean already exists**, use:

~~~java
@MockitoBean(enforceOverride = true)
CatalogClient catalog;
~~~

When no matching bean is found, the context fails early. This is especially valuable when **migrating from legacy `@MockBean`** and you need to prove you are replacing the right bean in the context rather than accidentally registering a new one.

| Mode | Behavior When Target Bean Exists | When Bean Does Not Exist |
| --- | --- | --- |
| Default `@MockitoBean` | Replaces bean with mock | Can create a new mock bean |
| `@MockitoBean(enforceOverride = true)` | Replaces bean with mock | **Fails** |
| `@MockitoSpyBean` | Wraps existing bean with spy | **Fails**, because there is no bean to wrap |

Do not mechanically add `enforceOverride = true` to every `@WebMvcTest`: a slice may intentionally skip loading the real collaborator and need a new mock created. Distinguish "a bean that must exist to be overridden" from "a collaborator only introduced for the test context."

## 9. Runnable Java 17 Example with Spring TestContext

We build a quote-generation service with two components:

- `CatalogClient`: port retrieving unit prices, representing an external dependency.
- `QuoteService`: the real SUT, computing totals and validating inputs.

Spring manages `QuoteService` and `CatalogClient`; the test replaces `CatalogClient` with `@MockitoBean`.

### 9.1. Production Code and Context Configuration

Save in `src/main/java/com/example/pricing/QuoteService.java`:

~~~java
package com.example.pricing;

import java.math.BigDecimal;
import java.util.Objects;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

public final class QuoteService {
    private final CatalogClient catalog;

    public QuoteService(CatalogClient catalog) {
        this.catalog = Objects.requireNonNull(catalog);
    }

    public Quote create(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote request");
        }

        BigDecimal price = Objects.requireNonNull(
                catalog.priceFor(sku), "Catalog price missing");

        return new Quote(
                sku, quantity,
                price.multiply(BigDecimal.valueOf(quantity)));
    }
}

record Quote(String sku, int quantity, BigDecimal total) {}

interface CatalogClient {
    BigDecimal priceFor(String sku);
}

@Configuration(proxyBeanMethods = false)
class QuoteModule {
    @Bean
    CatalogClient catalogClient() {
        // Guard: if override does not work, the test must surface the error.
        return sku -> {
            throw new IllegalStateException(
                    "Real catalog adapter must not be called in this test");
        };
    }

    @Bean
    QuoteService quoteService(CatalogClient catalogClient) {
        return new QuoteService(catalogClient);
    }
}
~~~

`QuoteModule` defines two beans. `CatalogClient` illustrates an adapter that might connect externally in a real application; in this example, the original implementation intentionally throws an error to prevent any real I/O.

Do not turn `QuoteService` into a mock. We want to test the **SUT's** validation and multiplication.

### 9.2. Spring Framework Test Without Spring Boot

Save in `src/test/java/com/example/pricing/QuoteSpringTest.java`:

~~~java
package com.example.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(QuoteModule.class)
class QuoteSpringTest {
    @Autowired
    QuoteService quotes;

    @MockitoBean(enforceOverride = true)
    CatalogClient catalog;

    @Test
    void replacesCatalogBeanUsedByService() {
        when(catalog.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        Quote actual = quotes.create("BOOK-1", 2);

        assertEquals(
                new Quote("BOOK-1", 2, new BigDecimal("100.00")),
                actual);

        verify(catalog).priceFor("BOOK-1");
    }

    @Test
    void rejectsInputBeforeReadingCatalog() {
        assertThrows(
                IllegalArgumentException.class,
                () -> quotes.create("", 2));

        verifyNoInteractions(catalog);
    }
}
~~~

**Why does this test prove the annotation integrates correctly?**

1. Spring initializes the `ApplicationContext` using `QuoteModule`.
2. TestContext uses `@MockitoBean(enforceOverride = true)` to **replace** the already declared `CatalogClient` bean.
3. Spring injects the mock into `QuoteService` when creating the bean.
4. The test stubs `catalog.priceFor("BOOK-1")`, calls the **real SUT**, and asserts the total.
5. `verify(catalog)` confirms the service used the mock owned by the test.

No HTTP, database, or file access occurs in this scenario.

### 9.3. Replacing `@SpringJUnitConfig` with `@SpringBootTest` When Spring Boot Is Needed

If the application needs to check Boot auto-configuration, properties, or wiring under Spring Boot, you can write a similar test class with:

~~~java
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(classes = QuoteModule.class)
class QuoteBootTest {
    @Autowired
    QuoteService quotes;

    @MockitoBean(enforceOverride = true)
    CatalogClient catalog;

    // @Test methods similar to QuoteSpringTest.
}
~~~

This is an **alternative pattern** to `@SpringJUnitConfig`; you do not need both annotations on the same class. With `@SpringBootTest`, Boot uses Spring TestContext to load the context per Spring Boot, while `@MockitoBean` is still supplied by Spring Framework.

`@SpringBootTest` can be slower than a pure Mockito test. If you only want to verify arithmetic and the decision to call the catalog, a test with constructor injection and `MockitoExtension` is sufficient.

## 10. Gradle Configuration for a Spring Boot Branch Supporting the New Annotations

Example `build.gradle` for the **Spring Boot 3.5.x / Framework 6.2.x** branch using Java 17:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.16'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

This is a **fixed example configuration for one branch**, not a recommendation for choosing the latest release or a requirement that every project use those exact versions. In real projects, use a compatible Spring Boot BOM/dependency management and avoid pinning `spring-test` or Mockito versions separately from the rest of the libraries.

Run:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.pricing.QuoteSpringTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.pricing.QuoteSpringTest'
~~~

**When upgrading to Spring Boot 4.x:** update the plugin/BOM version to your chosen branch and review the migration guide for the **entire dependency and test infrastructure**, not just a single version line. Spring Boot 4 uses Spring Framework 7.x; `spring-boot-starter-test` remains the main starter for common tests, though there are additional feature-based test modules to consider depending on the application.

## 11. Comparison with a Pure Mockito Unit Test

If `QuoteService` only needs constructor injection, the test does not necessarily have to start Spring:

~~~java
package com.example.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteUnitTest {
    @Mock
    CatalogClient catalog;

    @Test
    void calculatesTotalWithoutSpringContext() {
        QuoteService quotes = new QuoteService(catalog);

        when(catalog.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        assertEquals(
                new Quote("BOOK-1", 2, new BigDecimal("100.00")),
                quotes.create("BOOK-1", 2));

        verify(catalog).priceFor("BOOK-1");
    }
}
~~~

Both `QuoteUnitTest` and `QuoteSpringTest` check multiplication inside the SUT. Yet only `QuoteSpringTest` additionally checks that the **Spring Context actually injects the overridden bean**.

### 11.1. Choosing Tests by Goal

| Goal | Reasonable Choice |
| --- | --- |
| Check calculations, retries, or branch logic of a service | `MockitoExtension` + `@Mock` |
| Check Spring DI/wiring and bean overrides in a small context | `@SpringJUnitConfig` + `@MockitoBean` |
| Check Boot auto-configuration or Boot-specific behavior | `@SpringBootTest` |
| Check a controller slice without loading the full application | Slice test like `@WebMvcTest` + `@MockitoBean` |
| Check repositories/transactions with a real DB | Integration test with a dedicated test DB |
| Check that a real HTTP adapter handles requests/responses properly | Contract/integration test with a mock server |
| Simply need an object returning in-memory values | Stub or fake, possibly without Spring |

There is no reason to convert all existing `@Mock` unit tests to `@MockitoBean` just because Spring Boot is upgraded.

## 12. The `@Configuration` Case: Annotations Cannot Be Swapped Directly

Some Boot 3.x projects place mocks inside a `@TestConfiguration` class:

~~~java
// Legacy style - do not use as a direct migration target.
@TestConfiguration
class SharedMockConfig {
    @MockBean
    CatalogClient catalog;
}
~~~

With Spring TestContext's `@MockitoBean` and `@MockitoSpyBean`, **do not move these field annotations into `@Configuration` or `@TestConfiguration`**. The override infrastructure looks for annotations on the **test class**, fields in the test class, or locations supported by TestContext for that version; field annotations inside configuration classes are not equivalent.

The simplest approach:

~~~java
@SpringBootTest
class QuoteBootTest {
    @MockitoBean
    CatalogClient catalog;
}
~~~

If multiple tests need a similar set of mocks, and the Spring Framework version **supports type-level declarations** (e.g., Framework 6.2.2+):

~~~java
@MockitoBean(types = {CatalogClient.class})
@SpringBootTest
class QuoteBootTest {
    // No field declaration needed when the test does not stub/verify directly.
}
~~~

To reuse test configuration, create a **composed annotation** on the test class:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@MockitoBean(types = CatalogClient.class)
public @interface WithMockCatalog {
}
~~~

~~~java
@WithMockCatalog
@SpringBootTest
class QuoteBootTest {
    // ...
}
~~~

If you use this composed annotation, place it in a **separate Java file whose name matches the public annotation** in a real project. This is a design pattern, not a required third file to run the two tests in Section 9.

Specifically: **type-level declarations are not available in the initial Framework 6.2.0 release**. On that version, use field-level declarations or upgrade to an appropriate patch release managed by the BOM.

## 13. Beans with Multiple Implementations: `name`, `@Qualifier`, and Caching

Suppose the context has two beans of the same type:

~~~java
@Bean("primaryCatalog")
CatalogClient primaryCatalog() {
    return sku -> new BigDecimal("50.00");
}

@Bean("backupCatalog")
CatalogClient backupCatalog() {
    return sku -> new BigDecimal("55.00");
}
~~~

If you write:

~~~java
@MockitoBean
CatalogClient catalog;
~~~

the framework cannot necessarily determine which bean to replace. Use `@Qualifier` or an explicit name:

~~~java
@MockitoBean
@Qualifier("primaryCatalog")
CatalogClient catalog;
~~~

or:

~~~java
@MockitoBean(name = "primaryCatalog")
CatalogClient catalog;
~~~

When the type is not unique, bean names and qualifiers are part of the **test configuration contract**. If after migration the context reports ambiguity or selects the wrong bean, inspect qualifiers rather than loosening matchers or blindly mocking both beans.

### 13.1. Field Names Can Affect the `ApplicationContext` Cache

Spring TestContext uses bean override metadata when deciding whether to reuse an `ApplicationContext`. A field name can act as a **fallback qualifier**.

Two tests:

~~~java
@MockitoBean CatalogClient catalog;
~~~

and:

~~~java
@MockitoBean CatalogClient priceGateway;
~~~

can be treated as two different override configurations, causing an extra context to be created instead of reused. When multiple tests mock the **same bean**, use a consistent field name or an explicit qualifier/name.

This is about **test execution time** and context reuse, not a reason to force all tests to share one global singleton mock.

## 14. Spies Require a Real Bean: Difference from Legacy `@SpyBean`

`@MockitoSpyBean` uses the **WRAP** strategy and requires exactly one matching existing bean. In some older usage patterns, Boot's `@SpyBean` could create a new object when no matching bean was found; new code should not rely on that.

For example:

~~~java
@MockitoSpyBean
PriceFormatter formatter;
~~~

first requires a `PriceFormatter` bean to exist in the context.

Common migration pitfalls:

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Bean to spy not found | Bean is not scanned/imported in the slice | Pick a suitable slice or import the right configuration |
| Two beans of the same type | Cannot select a single candidate | Add a qualifier or bean name |
| Spy runs real method unexpectedly | Method is unstubbed or uses `when(spy.method())` | Use `doReturn` when avoiding real code during setup |
| Spy on an AOP bean makes verification confusing | Test sees a proxy instead of the spy target | Check `AopTestUtils`/Mockito guidance for your version |
| Spy hits HTTP/DB unexpectedly | Real method performs I/O | Mock a boundary interface instead of spying a real adapter |

### 14.1. When Should You Drop a Spy for a Mock?

If the goal is only "the service must receive a deterministic unit price," use `@MockitoBean` to replace the catalog bean with a mock. Spying a real pricing adapter can trigger HTTP requests from unstubbed methods.

A spy makes more sense for a bean **whose real behavior must be preserved**, such as a pure formatter, policy, or legacy logic. It is still a partial mock, so side effects must be controlled.

## 15. Spring AOP Proxies and Changes to Verify

Spring may wrap beans in proxies due to `@Transactional`, `@Cacheable`, or other AOP advice. Bean overrides can alter proxy structure:

- `@MockitoBean` replaces the bean with a **bare mock**. A mock bean does not automatically retain AOP advice that applied to the replaced bean.
- `@MockitoSpyBean` creates a spy around the original bean; an AOP proxy (if present) may still wrap outside the spy. The test may see the proxy rather than holding the target spy directly.

This affects verification/stubbing, especially if tests relied on `@SpyBean(proxyTargetAware = true)` in older Boot. **Do not assume legacy attributes keep the exact same name or meaning** on the new annotations.

If a test receives a proxy:

1. Determine whether you truly need to verify **calls on the spy** or observable results through the public API.
2. Consult Spring AOP documentation on obtaining the right target, such as `AopTestUtils.getUltimateTargetObject(...)` when appropriate.
3. Avoid unwrapping targets and verifying too deeply if business-result assertions are enough.
4. Verify Spring transaction/cache tests at the appropriate layer rather than inferring that mocking a bean proves real AOP runs.

Source: [Spring TestContext — Bean Overriding in Tests and AOP proxies](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html).

## 16. Scopes, `FactoryBean`, `ContextHierarchy`, and Other Limitations

An annotation migration can expose hidden test assumptions.

### 16.1. Bean Scope

In Framework 6.2.0, the Javadoc of `@MockitoBean` and `@MockitoSpyBean` notes restrictions around singleton beans. In Framework 7.1 documentation, the override mechanism also describes how **non-singleton beans can be converted to singletons** in certain scenarios.

Therefore, **do not infer one-to-one compatibility for request/prototype/session-scoped beans** across all versions. Check the Javadoc for your exact version and consider dedicated tests for scope behavior.

### 16.2. `FactoryBean`

If a bean is created by a `FactoryBean`, overriding with a mock may replace the **produced object**, rather than merely replacing a factory field in the test. With a spy, wrapping also targets the produced object, not necessarily the `FactoryBean` itself.

If older tests interacted with the factory, re-check bean identity after migration.

### 16.3. `ContextHierarchy`

With `@ContextHierarchy`, overrides can apply across multiple context levels by default. In Framework **6.2.6+**, the `contextName` attribute lets you target a specific level:

~~~java
@MockitoBean(contextName = "application")
CatalogClient catalog;
~~~

This name must match the name configured in `@ContextConfiguration(name = "application")`. Do not use `contextName` when running Framework 6.2.0–6.2.5, as earlier Javadoc releases lacked that attribute.

### 16.4. `@TestBean` Is Not a Mockito Mock

Spring Framework also provides `@TestBean` to override a bean with a test implementation without using Mockito. Choose it when a fake or real test implementation is clearer:

~~~java
@TestBean
CatalogClient catalog;
~~~

However, `@TestBean` has its own factory-method lookup rules; do not treat it as a drop-in syntax replacement for `@MockitoBean`. It is a different design approach suited when tests want an in-memory fake rather than interaction verification.

## 17. Reset Between Tests and Spring Context Caching

An easy point of confusion:

- Pure Mockito tests typically create **fresh mocks for each test method** via `MockitoExtension`.
- Spring TestContext can **cache and reuse an `ApplicationContext`** across tests with equivalent configuration.
- Mock beans inside a context have lifecycles managed by Spring TestContext; `@MockitoBean` has a `reset` attribute, typically defaulting to **AFTER** to reset the mock after each test method.

Explicit example:

~~~java
import org.springframework.test.context.bean.override.mockito.MockReset;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean(reset = MockReset.AFTER)
CatalogClient catalog;
~~~

Do not mix up the legacy Boot `MockReset` import:

~~~java
// Old (Boot 3.x, deprecated):
org.springframework.boot.test.mock.mockito.MockReset

// New (Framework 6.2+):
org.springframework.test.context.bean.override.mockito.MockReset
~~~

### 17.1. What Does Reset Mean in This Context?

Having the **framework actively reset mock beans between tests** prevents stubbing and invocations from a prior scenario from leaking into the next scenario when the context is reused.

This differs from the anti-pattern of **manually calling `Mockito.reset(mock)` inside tests** just to mask a poorly scoped shared fixture. If your project needs `BEFORE`, `AFTER`, or `NONE` modes, understand the TestContext policy, lifecycle ordering, and test isolation requirements before changing it.

Reset does **not** automatically clear:

- Data in a test database, SUT caches, files, or queues.
- State inside test-authored fakes.
- Singleton/static state outside Mockito.
- Side effects already executed for real by a spy.

### 17.2. Parallel Execution and Shared `ApplicationContext`

When multiple test classes share a cached context and mock bean, concurrent mutation/stubbing is a risk to evaluate. Do not assume an `AFTER` reset automatically makes all parallel tests sharing a context safe.

For parallel scenarios, design isolated contexts/fixtures or control execution and shared resources. Avoid using mutable shared state as a precondition for tests.

## 18. Phased Migration, Not Blind Bulk Replacement

### Phase A — Audit Before Editing Code

Record:

1. Exact Spring Boot version from the **project's** BOM/plugin, not from guesswork.
2. Spring Framework version managed by Boot.
3. Locations using `@MockBean`, `@SpyBean`, `@MockBeans`, `@SpyBeans`, and `MockReset`.
4. Whether annotations appear on test fields, type-level, or inside `@Configuration`.
5. Beans with multiple candidates, qualifiers, or fixed names.
6. Tests involving AOP proxies, scoped beans, `FactoryBean`, or context hierarchies.
7. Tests that truly need a Spring Context versus those convertible to pure Mockito unit tests.

### Phase B — Upgrade to a Branch with Framework 6.2

If on **Boot 3.3**: do not change imports to `@MockitoBean` before upgrading Spring Framework via a compatible Boot branch (usually Boot 3.4/3.5).

If already on **Boot 3.4/3.5**: you can migrate tests incrementally. The legacy annotations remain in the branch as deprecated, allowing side-by-side comparison if needed.

### Phase C — Migrate Simple Cases First

Find fields:

~~~java
@MockBean
CatalogClient catalog;
~~~

and change them to:

~~~java
@MockitoBean
CatalogClient catalog;
~~~

For spies:

~~~java
@SpyBean PriceFormatter formatter;
~~~

change to:

~~~java
@MockitoSpyBean PriceFormatter formatter;
~~~

Do not forget to update **imports**. Verify the test actually uses the right bean after the override.

### Phase D — Handle Special Cases

In priority order:

1. `@Configuration` containing legacy annotations: move to test fields or type-level/composed annotations per version.
2. Missing beans in context: decide whether to allow creating a new bean or require `enforceOverride = true`.
3. Multiple beans of the same type: add `name`/`@Qualifier`.
4. Spies: ensure a real bean exists; evaluate real code and AOP.
5. Context hierarchies, scopes, `FactoryBean`: consult the matching documentation.
6. Context caching and resets: ensure test independence without shared stubbing.

### Phase E — Run Targeted Test Layers

For each migrated group:

- Compile tests to catch removed imports/attributes.
- Run an individual test to verify wiring and stubbing.
- Run the entire test class to verify context reuse/reset.
- Run the whole module to detect cache/context mismatches.
- Run CI under realistic parallel settings if enabled.
- Keep integration/contract tests for HTTP, DB, and brokers separate.

### Phase F — Only Then Upgrade to Spring Boot 4

Spring Boot 4 removes the legacy Boot annotations. Any remaining `@MockBean`/`@SpyBean` usages must be migrated before or during the upgrade. Beyond annotations, Boot 4 introduces other changes in starter structure, Jakarta modules, and the Java/testing stack; follow the [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide).

**Do not perform a major upgrade by merely swapping two imports.** A Mockito test might be fixed properly while the module still fails due to other dependency or auto-configuration changes.

## 19. Common Post-Migration Errors

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| `Cannot resolve symbol MockitoBean` | Framework has not reached 6.2 or `spring-test` mismatches | Check Boot/Framework branch and dependency management |
| `Cannot resolve symbol MockBean` on Boot 4 | Legacy Boot API was removed | Migrate to the Framework annotation |
| Test has `@Mock`, yet SUT bean does not receive the mock | `@Mock` does not override the Spring Context | Use `@MockitoBean` if Spring wiring is needed |
| Bean is absent yet test still loads context | `@MockitoBean` can create by default | Check `enforceOverride = true` if an existing bean must be replaced |
| `No bean to spy` | `@MockitoSpyBean` requires an existing bean | Configure the context/slice and qualifier |
| `NoUniqueBeanDefinitionException` | Multiple beans share the type | Select the right `name` or `@Qualifier` |
| Migrated field inside `@TestConfiguration` has no effect | New annotation placement is unsupported | Move to the test class / type-level per version |
| Type-level `types` fails to compile on early 6.2 | Attribute absent in 6.2.0 Javadoc | Use field-level or upgrade to a BOM-managed Spring patch |
| `contextName` fails to compile | Framework lower than 6.2.6 | Check branch Javadoc or remove the attribute |
| Spy test calls real HTTP/DB | Spy keeps real methods when unstubbed | Mock the boundary; use `doReturn` if a spy is truly needed |
| Verifying AOP spy misses invocations | Verifying proxy instead of target | Inspect AOP target and test contract |
| Test suite is slower after migration | Context cache fragmented by field names/qualifiers | Standardize field names and override metadata |
| Another test sees stale stubs or resets mid-run | Shared context/mock, lifecycle, or parallel execution | Review `MockReset` and context sharing |
| Some slice tests fail | Target bean is outside the slice | Supply mocks/fakes per slice scope rather than opening the full app by default |
| Spring Context test passes yet real behavior still fails | Mock hides adapter implementation | Add integration/contract tests for the adapter |

### 19.1. Read Errors from the Root Cause

If a test fails while loading the context, the error usually lies in **bean resolution or override lifecycle**, not on the `assertEquals` line. Look for the root cause in the stack trace:

- No bean found to wrap.
- Multiple beans of the same type.
- Annotation ignored due to invalid placement.
- Incompatible bean scope/proxy.

If the context loaded yet the result is wrong, check:

- Is the SUT actually using the right mock?
- Does the stub match the argument matchers?
- Were there extra invocations on the mock?
- Is a spy calling real code?
- Did resetting between tests wipe a stub while in use?

## 20. Writing Just-Enough Interaction Tests After Changing Annotations

Migration is not an excuse to "lock down" every internal call:

~~~java
when(catalog.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));

Quote actual = quotes.create("BOOK-1", 2);

assertEquals(
        new Quote("BOOK-1", 2, new BigDecimal("100.00")),
        actual);

verify(catalog).priceFor("BOOK-1");
~~~

In this test, `assertEquals` protects the output and `verify` protects the required catalog interaction where meaningful. If the SUT adds caching or changes how it fetches prices while still honoring the contract, an overly specific verification of invocation counts can make the test brittle.

Likewise, do not add `verifyNoMoreInteractions` to every test just to "keep mocks clean," and do not call `Mockito.reset` between phases of a single business test. Maintain a clear separation:

- **Stubbing:** supplies responses to steer the SUT down the desired branch.
- **Assertions:** verify public outputs/exceptions.
- **Verification:** verifies required interactions or forbidden behavior.
- **Bean override annotation:** ensures Spring wiring uses the right test double.
- **Integration test:** proves real adapters and infrastructure work.

## 21. Practice Exercises

### Exercise 1 — Classify by Version

Project A uses Boot 3.3, Project B uses Boot 3.5, and Project C uses Boot 4.0. For each project, state whether `@MockBean`/`@MockitoBean` is available and why an import statement might fail.

### Exercise 2 — Migrate Field-Level

Given a `@SpringBootTest` using `@MockBean CatalogClient catalog`, update the import/annotation to `@MockitoBean` while keeping `when`, `assertEquals`, and `verify` intact.

### Exercise 3 — Do Not Confuse `@Mock` with `@MockitoBean`

Write a first test with `MockitoExtension` constructing `QuoteService` via its constructor. Then write a second test with `SpringJUnitConfig`, fetching `QuoteService` from the Spring Context and using `@MockitoBean` to replace `CatalogClient`. Compare the goals of the two tests.

### Exercise 4 — `enforceOverride` and Missing Beans

Intentionally remove the `CatalogClient` bean from the configuration, then try `@MockitoBean` and `@MockitoBean(enforceOverride = true)`. Predict whether a new bean is created or the context fails. Fix the issue by configuring the bean properly instead of masking broken wiring.

### Exercise 5 — Spies Require a Target

Create a plain formatter bean and test it with `@MockitoSpyBean`. Then remove the formatter bean from the context; observe why you cannot spy a nonexistent bean.

### Exercise 6 — Multiple Candidates

Create two `CatalogClient` beans named `primaryCatalog` and `backupCatalog`. Use `@Qualifier("primaryCatalog")` or `@MockitoBean(name = "primaryCatalog")` to target the right bean.

### Exercise 7 — Annotations in `@TestConfiguration`

Place a legacy `@MockBean` inside `@TestConfiguration`, then try merely renaming it to `@MockitoBean` in the same class. Explain why it must move to a test field or type-level declaration, and choose the suitable approach for Framework 6.2.0 vs. 6.2.2+.

### Exercise 8 — Patch-Level Milestones

Compare the Javadocs for Framework 6.2.0 and 6.2.19. Find when `types` and `contextName` appeared, and explain why code using type-level annotations can compile in one project and fail in another.

### Exercise 9 — Choose the Test Layer

For the requirements "calculate total price," "ensure Spring injects the right catalog override," "verify controller mapping," and "verify HTTP adapter," choose between Mockito unit test, Spring TestContext, Spring Boot slice, or integration test, and explain why.

### Exercise 10 — Reset and Context Cache

Write two tests using a mock bean in a cached context. Explain the role of `MockReset.AFTER` and why you should not stub the same shared mock in parallel inside a context without an isolation strategy.

### Exercise 11 — Spring AOP

Suppose the formatter bean is wrapped by an AOP proxy. Analyze the difference between replacing the bean with `@MockitoBean` and wrapping it with `@MockitoSpyBean`. Point out why verification may require understanding proxy vs. target.

### Exercise 12 — Team Migration Checklist

Draft a checklist for a Boot 3.5 repository planning to upgrade to Boot 4: locate legacy annotations, migrate field-level usages, check `@Configuration`, qualifiers, spies, scopes, context caches, run single-class and full-suite tests, and check other Boot 4 changes.

## 22. End-of-Lesson Checklist

- [ ] Distinguish Mockito `@Mock` from Spring TestContext `@MockitoBean`.
- [ ] Know that Boot's legacy annotations are `@MockBean` and `@SpyBean`.
- [ ] Remember that Boot 3.4 deprecated both old annotations and Boot 4.0 removed them.
- [ ] Know that Framework 6.2 introduced `@MockitoBean`/`@MockitoSpyBean`.
- [ ] Remember that the new package resides under `org.springframework.test.context.bean.override.mockito`.
- [ ] Cross-reference Boot 3.3/3.4/3.5/4.x with Framework 6.1/6.2/7.x.
- [ ] Avoid forcing a standalone `spring-test` upgrade out of sync with the Boot BOM.
- [ ] Know that field-level annotations are the pattern compatible with Framework 6.2.0.
- [ ] Know that type-level `types` and `contextName` have distinct patch-level thresholds.
- [ ] Know that `@MockitoBean` defaults to replace-or-create; `enforceOverride` requires the bean to exist.
- [ ] Know that `@MockitoSpyBean` requires an existing target bean and can run real code.
- [ ] Avoid placing `@MockitoBean` fields inside `@Configuration` as in legacy style.
- [ ] Know how to select a bean by `name` or `@Qualifier` when multiple candidates exist.
- [ ] Understand that field names/qualifiers can affect the Spring Context cache.
- [ ] Understand that AOP proxies and bean scopes may prevent a migration from being strictly 1:1 equivalent.
- [ ] Distinguish mock bean reset in a Spring context from manually resetting Mockito mocks to mask bugs.
- [ ] Avoid mistaking `@MockitoBean` for an integration test of a real adapter.
- [ ] Know when to use `MockitoExtension` for fast unit tests.
- [ ] Keep the SUT real, stub minimally, assert outputs, and verify just enough interactions.
- [ ] Have a migration plan before a Spring Boot major upgrade and run full CI checks.

**Key takeaway:** Mockito annotation changes in Spring represent a shift in **bean override responsibility from Spring Boot to Spring Framework TestContext**. Base decisions on exact versions, choose the right annotation for each test layer, confirm which bean is being replaced or wrapped, and migrate test groups incrementally with verification. Do not merely swap imports; protect lifecycle, Spring configuration, and business contracts so your test suite stays reliable across upgrades.
