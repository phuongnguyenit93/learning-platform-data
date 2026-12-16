# Testing a Spring Component with Mock Beans vs. Pure Unit Tests

> **Chapter:** Integrated Practice. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This exercise combines JUnit Jupiter, Mockito, and Spring Test to **test a real Spring-managed business component** while replacing external ports with mock beans. You will write two test suites for the same `CheckoutService`: (1) **pure unit tests** instantiating the SUT via `new` and `@Mock`, and (2) **Spring component tests with an ApplicationContext** using `@SpringJUnitConfig`, `@Autowired`, and `@MockitoBean`. Then you will compare evidence scope, mock lifecycles, strict stubbing, speed, configuration errors, and refactoring resilience. All examples use Java 17; `@MockitoBean` requires Spring Framework 6.2+ (typically bundled with Spring Boot 3.4+).

## 1. Questions to Answer Before Choosing a Test Type

A Spring service can be tested in several ways. Do not reach for `@SpringBootTest` on every test merely because production uses Spring.

There are **two distinct questions**:

1. **Is the class's business logic correct?** When collaborators are constructor-injected, `new CheckoutService(...)` with per-test Mockito mocks is usually enough.
2. **Does Spring actually instantiate and wire the beans properly?** When you need to verify bean definitions, `@Value`, qualifiers, or Spring mechanisms affecting behavior, you need an appropriate ApplicationContext.

In this lesson, **the exact same `CheckoutService` component** is tested at both layers. Unit tests pass a real `TaxPolicy` via constructor; component tests have **Spring construct `TaxPolicy` from a property**, construct the real `CheckoutService`, and replace `InventoryPort`/`EventPublisher` with Mockito mock beans inside the context.

| Criterion | Pure unit test | Spring component test |
| --- | --- | --- |
| Running SUT | Real `CheckoutService` instantiated by `new` | Real `CheckoutService` bean created by Spring |
| Who wires dependencies? | Test calls constructor | Spring container |
| Test doubles | `@Mock` or `Mockito.mock(...)` | `@MockitoBean` registers/overrides beans in context |
| Configuration source | Test calls `new TaxPolicy(1000)` | Spring reads `shop.tax-bps=1000` and invokes `@Bean` |
| What it verifies | Logic, outputs, side effects on mocks | Logic **and** configuration/wiring within the context scope |
| Not proven by itself | Spring wiring, real DB/HTTP | Real DB/HTTP behind mocked collaborators |
| Cost | Minimal setup, usually fast | Must initialize or reuse an ApplicationContext |
| Pitfalls | Mocking the wrong object, testing stubs | Loading overly broad contexts, mocking wrong bean, cache/parallel state |

**Rule of thumb:** pick the **lightest layer sufficient to answer the test's question**. Never mistake a unit test full of Mockito mocks for an integration test, nor treat a Spring component test using mock beans as an end-to-end test.

## 2. Learning Goals and Business Scenario

We build a simple checkout use case. A buyer submits SKU, quantity, and unit price:

- SKU must be non-blank and trimmed of leading/trailing whitespace.
- Quantity and unit price must be greater than 0.
- Service queries `InventoryPort` to verify sufficient stock.
- If short on stock, throw `OutOfStockException` and **do not deduct stock or emit events**.
- If sufficient, compute `subtotal = quantity × unitPriceCents`.
- Tax is calculated by a real `TaxPolicy`, e.g., **1000 basis points = 10%**.
- Service constructs `CheckoutReceipt`, deducts stock via inventory port, emits an event via publisher port, and returns the receipt.
- On invalid input, zero interactions occur with external dependencies.

Tests should assert **business outcomes first**, then verify critical interactions such as `deduct` and `publish`. Avoid verifying every getter or locking internal calls into an order not required by the contract.

### Behavior Matrix to Verify

| Branch | Inputs / dependency responses | Primary assertions | Interactions to guard |
| --- | --- | --- | --- |
| Success | SKU `" PEN "`; 2 × 2,500 cents; stock has 5 | SKU `PEN`, subtotal `5,000`, tax `500`, total `5,500` | Deduct 2 units, publish exact receipt |
| Out of stock | 4 units, stock has 1 | Throws `OutOfStockException` | No `deduct`, no `publish` |
| Invalid input | Whitespace-only SKU | Throws `IllegalArgumentException` | Zero calls to inventory or publisher |
| Spring wiring | Property `shop.tax-bps=1000` | `TaxPolicy` bean computes 10% | Service receives the exact mock beans from context |
| Config change | Property `shop.tax-bps=500` | 5% tax, if tested in a dedicated context config | No changes needed to SUT algorithm |

Keep real database transactions and real event delivery out of these unit/component tests. Those adapter responsibilities need dedicated contract/integration tests.

## 3. Java 17 Production Code: Keeping the Logic Under Test Real

Create `src/main/java/training/springcomponent/CheckoutService.java`. To keep the example self-contained, only `CheckoutService` is `public`; the records and interfaces are package-private in the same file. Real projects can move each type into its own file when used outside the package.

```java
package training.springcomponent;

import java.util.Objects;

record CheckoutCommand(String sku, int quantity, long unitPriceCents) {}

record CheckoutReceipt(
        String sku,
        int quantity,
        long subtotalCents,
        long taxCents,
        long totalCents
) {}

interface InventoryPort {
    int available(String sku);
    void deduct(String sku, int quantity);
}

interface CheckoutEventPublisher {
    void publish(CheckoutReceipt receipt);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Not enough stock for " + sku);
    }
}

final class TaxPolicy {
    private final int rateBasisPoints;

    TaxPolicy(int rateBasisPoints) {
        if (rateBasisPoints < 0 || rateBasisPoints > 10_000) {
            throw new IllegalArgumentException("Invalid tax rate");
        }
        this.rateBasisPoints = rateBasisPoints;
    }

    long taxFor(long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        // Rounds down to cents in this example.
        return Math.multiplyExact(
                subtotalCents, (long) rateBasisPoints
        ) / 10_000L;
    }
}

public final class CheckoutService {
    private final InventoryPort inventory;
    private final TaxPolicy taxPolicy;
    private final CheckoutEventPublisher publisher;

    public CheckoutService(
            InventoryPort inventory,
            TaxPolicy taxPolicy,
            CheckoutEventPublisher publisher
    ) {
        this.inventory = Objects.requireNonNull(inventory, "inventory");
        this.taxPolicy = Objects.requireNonNull(taxPolicy, "taxPolicy");
        this.publisher = Objects.requireNonNull(publisher, "publisher");
    }

    public CheckoutReceipt checkout(CheckoutCommand command) {
        if (command == null
                || command.sku() == null || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceCents() <= 0) {
            throw new IllegalArgumentException("Invalid checkout");
        }

        String sku = command.sku().trim();
        if (inventory.available(sku) < command.quantity()) {
            throw new OutOfStockException(sku);
        }

        // Compute all values before side effects so arithmetic errors
        // never leave partial stock deductions or events.
        long subtotal = Math.multiplyExact(
                command.unitPriceCents(),
                (long) command.quantity()
        );
        long tax = taxPolicy.taxFor(subtotal);
        long total = Math.addExact(subtotal, tax);

        CheckoutReceipt receipt = new CheckoutReceipt(
                sku, command.quantity(), subtotal, tax, total
        );

        inventory.deduct(sku, command.quantity());
        publisher.publish(receipt);

        return receipt;
    }
}
```

**Key design notes:**

- `CheckoutService` **never** calls `new InventoryPort`, makes no HTTP calls, and creates no Mockito mocks.
- `TaxPolicy` is pure Java code and runs for real in both test layers.
- `Math.multiplyExact`/`addExact` surface overflows instead of silently producing wrong totals.
- Deducting stock then publishing illustrates the use case; there is **no distributed transaction** guaranteeing atomicity if publish fails. If inventory–event consistency is required, add transactions/outbox/idempotency designs and integration tests.
- `InventoryPort` returns stock counts controlled by the test; mocks do not prove production stock holds those counts.

## 4. Test Dependencies and Spring Versions to Know

With Spring Boot, a Groovy DSL Gradle example:

```groovy
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

This assumes the project uses the Spring Boot plugin or BOM to manage versions and includes Spring context dependencies. `spring-boot-starter-test` normally brings in JUnit Jupiter, Mockito, and Spring Test; avoid re-declaring individual versions when managed by the BOM.

This lesson uses:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
```

`@MockitoBean` ships in **Spring Framework 6.2+**. With Spring Boot 3.4+, this API is recommended over the older Spring Boot annotation:

```java
// For legacy projects still using @MockBean:
import org.springframework.boot.test.mock.mockito.MockBean;
```

Spring Boot's `@MockBean` was deprecated in Boot 3.4 in favor of Spring Test's `@MockitoBean`. **Do not swap imports blindly if your project's dependencies do not support it yet.** Check versions, BOMs, and codebase conventions before copying code.

| Component | Used in this lesson | Role |
| --- | --- | --- |
| JUnit Jupiter | `@Test`, `assertEquals`, `assertThrows` | Executes tests and checks outcomes |
| Mockito Core | `when`, `verify`, `never`, `any` | Stubbing and interaction verification |
| Mockito–JUnit Jupiter | `MockitoExtension`, `@Mock` | Mock lifecycle for pure unit tests |
| Spring TestContext | `@SpringJUnitConfig`, `@TestPropertySource`, `@Autowired` | Creates/caches context, injects beans into tests |
| Spring mock-bean override | `@MockitoBean` | Registers or overrides a bean with a Mockito mock |
| Spring Configuration | `@Configuration`, `@Bean`, `@Value` | Creates real service/policy from dependencies and properties |

**Do not use `@SpringBootTest` when a small context already verifies the needed wiring.** When testing auto-configuration, transaction proxies, or real web/security stacks, pick a test context matching that mechanism rather than assuming a minimal context covers every Spring feature.

## 5. Pure Unit Test: `@Mock` + `MockitoExtension`, No Spring Context

The first suite asks only: **does `CheckoutService`'s logic behave right when dependencies respond as expected?**

Place `src/test/java/training/springcomponent/CheckoutUnitTest.java`:

```java
package training.springcomponent;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutUnitTest {

    @Mock
    InventoryPort inventory;

    @Mock
    CheckoutEventPublisher publisher;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Real TaxPolicy, not a mock.
        sut = new CheckoutService(
                inventory,
                new TaxPolicy(1_000),
                publisher
        );
    }

    @Test
    void thanhCongTinhThueTruKhoVaPhatSuKien() {
        CheckoutCommand command =
                new CheckoutCommand(" PEN ", 2, 2_500L);

        when(inventory.available("PEN")).thenReturn(5);

        CheckoutReceipt actual = sut.checkout(command);
        CheckoutReceipt expected = new CheckoutReceipt(
                "PEN", 2, 5_000L, 500L, 5_500L
        );

        // Assert business output first.
        assertEquals(expected, actual);

        // Verify boundary side effects.
        verify(inventory).deduct("PEN", 2);
        verify(publisher).publish(expected);
    }

    @Test
    void thieuHangKhongTruKhoVaKhongPhatSuKien() {
        when(inventory.available("PEN")).thenReturn(1);

        assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(
                        new CheckoutCommand("PEN", 4, 2_500L)
                )
        );

        verify(inventory, never()).deduct(
                anyString(), anyInt()
        );
        verifyNoInteractions(publisher);
    }

    @Test
    void inputSaiBiChanTruocMoiDependency() {
        assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(
                        new CheckoutCommand("  ", 2, 2_500L)
                )
        );

        verifyNoInteractions(inventory, publisher);
    }
}
```

### Exact Conclusions From the Unit Test

These tests exercise **real Java code inside `CheckoutService`** against simulated `InventoryPort` responses. They catch:

- Forgetting to trim SKU, miscalculating subtotal/tax/total.
- Allowing checkout when out of stock.
- Still deducting stock or publishing in failure branches.
- Passing wrong SKU/quantity/receipt to collaborators.

However, they **do not** verify:

- Whether Spring registers a `CheckoutService` bean.
- Whether `shop.tax-bps` is read and converted into `TaxPolicy` properly.
- Whether two `InventoryPort` beans make Spring wiring ambiguous.
- Whether real proxies/qualifiers wire the wrong bean.
- Whether real database and publisher adapters work.

The strength is short, isolated, fast tests with no ApplicationContext startup. `@Mock` creates only local mocks; it registers nothing in Spring.

## 6. Component Test: Spring Builds the Real Service, `@MockitoBean` Replaces Collaborators

Now check the second question: **can Spring assemble `CheckoutService` from `@Bean` definitions and properties while `InventoryPort` and the publisher are replaced with mock beans?**

We use `@SpringJUnitConfig` to load the **smallest context answering the goal**. No need to boot the entire application, datasource, web server, or scan every package.

### 6.1. Complete Test File

Place `src/test/java/training/springcomponent/CheckoutComponentTest.java`:

```java
package training.springcomponent;

import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@SpringJUnitConfig(CheckoutComponentTest.TestConfig.class)
@TestPropertySource(properties = "shop.tax-bps=1000")
class CheckoutComponentTest {

    @Configuration(proxyBeanMethods = false)
    static class TestConfig {

        @Bean
        TaxPolicy taxPolicy(
                @Value("${shop.tax-bps}") int basisPoints
        ) {
            return new TaxPolicy(basisPoints);
        }

        @Bean
        CheckoutService checkoutService(
                InventoryPort inventory,
                TaxPolicy taxPolicy,
                CheckoutEventPublisher publisher
        ) {
            return new CheckoutService(
                    inventory, taxPolicy, publisher
            );
        }

        // No real InventoryPort/Publisher beans registered here.
        // @MockitoBean on the test supplies both mock beans in context.
    }

    @Autowired
    CheckoutService sut;

    @Autowired
    TaxPolicy taxPolicy;

    @Autowired
    ApplicationContext context;

    @MockitoBean
    InventoryPort inventory;

    @MockitoBean
    CheckoutEventPublisher publisher;

    @Test
    void beanVaPropertyDuocNoiDung() {
        // Service is a Spring-created bean, not constructed by test.
        assertSame(sut, context.getBean(CheckoutService.class));

        // Both @MockitoBean fields point to the mock beans in context.
        assertSame(inventory, context.getBean(InventoryPort.class));
        assertSame(
                publisher,
                context.getBean(CheckoutEventPublisher.class)
        );

        // Spring resolved shop.tax-bps=1000 into a real TaxPolicy.
        assertEquals(500L, taxPolicy.taxFor(5_000L));
    }

    @Test
    void componentThanhCongTaoReceiptDung() {
        when(inventory.available("PEN")).thenReturn(5);

        CheckoutReceipt actual = sut.checkout(
                new CheckoutCommand(" PEN ", 2, 2_500L)
        );

        CheckoutReceipt expected = new CheckoutReceipt(
                "PEN", 2, 5_000L, 500L, 5_500L
        );

        assertEquals(expected, actual);
        verify(inventory).deduct("PEN", 2);
        verify(publisher).publish(expected);
    }

    @Test
    void componentThieuHangKhongCoSideEffect() {
        when(inventory.available("PEN")).thenReturn(1);

        assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(
                        new CheckoutCommand("PEN", 4, 2_500L)
                )
        );

        verify(inventory, never()).deduct(
                anyString(), anyInt()
        );
        verifyNoInteractions(publisher);
    }

    @Test
    void componentInputSaiKhongChamCongNgoai() {
        assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(
                        new CheckoutCommand(" ", 1, 1_000L)
                )
        );

        verifyNoInteractions(inventory, publisher);
    }
}
```

**Why is this setup a component test rather than a pure unit test?**

- `@SpringJUnitConfig` integrates `SpringExtension` with JUnit Jupiter and loads the context from `TestConfig`.
- `@TestPropertySource` supplies `shop.tax-bps`.
- `@Value` tells Spring to convert the property into an `int` for the `TaxPolicy` bean.
- `@Bean` constructs the **real `TaxPolicy`** and **real `CheckoutService`**.
- `@MockitoBean` creates two mock beans for `InventoryPort` and `CheckoutEventPublisher` so Spring injects them into `CheckoutService`.
- `@Autowired` retrieves the exact beans inside the container. `beanVaPropertyDuocNoiDung` confirms bean identity and property-driven behavior.

By default, `@MockitoBean` can **register or override** a bean matching the target type/name. Because `TestConfig` did not register the two ports, this example illustrates adding mock beans to the context. In an app with real beans, `@MockitoBean` replaces the matching bean per override rules. Keep this distinction in mind while debugging: a test creating a mock bean does not by itself prove production registered the real bean.

### 6.2. `@Value` Expression in Code

In actual Java source, the annotation in the example is:

```java
@Value("${shop.tax-bps}")
```

Spring resolves the placeholder from `@TestPropertySource`. If the property is missing, context creation fails; that is a **wiring/config error**, not a business assertion failure of `CheckoutService`.

## 7. How Do the Two Suites Compare?

Comparing the same `PEN`, quantity 2, unit price 2,500 cents branch:

| Step | Unit test | Spring component test |
| --- | --- | --- |
| Arrange SUT | `new CheckoutService(inventory, new TaxPolicy(1000), publisher)` | Spring invokes `@Bean checkoutService(...)` |
| Arrange inventory | `@Mock InventoryPort` | `@MockitoBean InventoryPort` |
| Arrange publisher | `@Mock CheckoutEventPublisher` | `@MockitoBean CheckoutEventPublisher` |
| Stub | `when(inventory.available("PEN")).thenReturn(5)` | Same |
| Act | `sut.checkout(command)` | Same |
| Assert output | `assertEquals(expected, actual)` | Same |
| Verify side effects | `verify(inventory).deduct(...); verify(publisher).publish(...)` | Same |
| Property checks | Does not test Spring | `taxPolicy.taxFor(5000) == 500`, Spring-managed bean |
| Context caching | Not applicable | Spring TestContext can reuse context |
| Real adapters tested | No | **No**, ports remain mocked |

The two suites **do not need to duplicate every branch identically in a real codebase**. The lesson runs overlapping branches to make side-by-side comparison clear. In production codebases, distribute responsibilities:

- Extensive boundary cases and algorithm branches → pure unit tests.
- Representative scenarios plus wiring, properties, proxies, qualifiers → component tests.
- Real HTTP/DB/event adapters → dedicated contract/integration tests.

Do not push every business branch into a Spring context if pure unit tests already prove it and the context adds no behavioral difference.

## 8. `@Mock` vs. `@MockitoBean`: Which Instance Does the SUT Receive?

A very common mistake is placing `@Mock` inside a `@SpringJUnitConfig` or `@SpringBootTest` class and expecting that mock to automatically replace the bean injected into the service by Spring.

**Wrong wiring:**

```java
@SpringJUnitConfig(MyConfig.class)
class WrongSpringTest {

    @Autowired
    CheckoutService sut;

    @Mock
    InventoryPort inventory;  // Local mock; NOT automatically a Spring bean.

    // Stubbing this inventory does not guarantee sut uses the same instance.
}
```

In this broken snippet, `@Mock` also needs a Mockito initializer such as `MockitoExtension`; even when initialized, it **still does not register itself in the ApplicationContext**.

**Correct when replacing a Spring bean's dependency:**

```java
@SpringJUnitConfig(MyConfig.class)
class CorrectSpringTest {

    @Autowired
    CheckoutService sut;

    @MockitoBean
    InventoryPort inventory;  // Mock registered/overridden by Spring.
}
```

Both snippets are **skeleton examples**: `MyConfig` represents an application or test context configuration.

| API | Who manages the object? | Automatically replaces bean in context? |
| --- | --- | --- |
| `@Mock` | Mockito / `MockitoExtension` | **No** |
| `mock(InventoryPort.class)` | Mockito directly | **No** |
| `@InjectMocks` | Mockito attempts to construct/wire SUT in test | **No**, not Spring DI |
| `@MockitoBean` | Spring Test + Mockito | **Yes**, per bean-override rules |
| `@Autowired` | Spring container | Injects existing object/bean from context |

**Never use both `@InjectMocks CheckoutService` and `@Autowired CheckoutService` assuming they are the same SUT.** One may be constructed by Mockito outside the container while the other is a Spring bean/proxy. Choose a single wiring mechanism matching your test goal.

## 9. Replacing Real Beans Intentionally: Name, Qualifier, and `enforceOverride`

Real applications may contain multiple implementations of the same interface:

```java
interface InventoryPort {
    int available(String sku);
    void deduct(String sku, int quantity);
}

// Example having both @Bean "localInventory" and "remoteInventory".
```

With multiple `InventoryPort` beans, `@MockitoBean InventoryPort inventory` should not be left ambiguous. Spring may fail to decide which bean to override, or mock a different bean than the one injected into the SUT.

Specify the target name when needed:

```java
@MockitoBean(name = "remoteInventory")
InventoryPort inventory;
```

Or match the qualifier:

```java
@MockitoBean
@Qualifier("remoteInventory")
InventoryPort inventory;
```

Make sure the SUT/configuration constructor also references that exact bean (such as via `@Qualifier` on the parameter when multiple implementations exist). **Do not simply rename the test field expecting ambiguity to resolve itself.**

### Creating New vs. Enforcing Override

`@MockitoBean` can create a mock bean **even when no existing bean is found**, depending on configuration. That is handy in Section 6's minimal `TestConfig`, yet sometimes you want the test to fail if the application lacks the real bean.

In Spring Framework 6.2+, you can write:

```java
@MockitoBean(enforceOverride = true)
InventoryPort inventory;
```

`enforceOverride = true` requires **an existing target bean to replace**; if no matching bean exists, context loading fails instead of registering a brand-new mock bean. Use it when testing **that the production bean definition is present**—not in Section 6's `TestConfig`, which intentionally omits real ports.

**Practice:** When a slice test intentionally loads only part of the context and lacks real beans, creating mock beans makes sense. When loading the full application and asserting real wiring exists, consider `enforceOverride` or add a wiring test that does not override that port.

## 10. Component Tests Do Not Imply Full `@SpringBootTest`

Common context-loading levels:

| Test type | Context loaded | Best suited for |
| --- | --- | --- |
| Unit test `@ExtendWith(MockitoExtension.class)` | No Spring | Class logic with mocked dependencies |
| `@SpringJUnitConfig(classes = TestConfig.class)` | Small context from declared config | Bean wiring / properties for one component |
| `@WebMvcTest(Controller.class)` | Spring Boot MVC slice | Routing, web validation, HTTP responses; service mocked behind |
| `@DataJpaTest` | Persistence slice | Entity mapping/queries and database tests |
| `@SpringBootTest` | Broad Boot context per app config | Multiple beans/auto-configurations verified together |

**A `@WebMvcTest` controller test does not prove service logic** when the service is replaced via `@MockitoBean`. It verifies controller/MVC mapping when the collaborator (service) returns canned responses.

Illustrative sketch:

```java
@WebMvcTest(CheckoutController.class)
class CheckoutControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    CheckoutService checkoutService;

    @Test
    void traHttp200KhiCheckoutThanhCong() throws Exception {
        // Stub checkoutService.checkout(...) to return CheckoutReceipt.
        // MockMvc sends HTTP request to real controller.
        // Assert HTTP status/body per endpoint contract.
    }
}
```

This sketch **illustrates structure** and needs a controller, route, security setup, and imports to run. If your project uses Spring Security, `@WebMvcTest` may still apply security filters; configure proper test authentication rather than disabling security just to make requests pass.

### Picking Test Layers by Cost and Evidence Coverage

- Testing tax math: use real `TaxPolicy` and JUnit, no Spring needed.
- Testing checkout logic: use real `CheckoutService` and Mockito mocks, no Spring needed.
- Testing `@Value`, bean factories, qualifiers: use a small context like `@SpringJUnitConfig`.
- Testing controller mapping: use `@WebMvcTest`.
- Testing SQL/constraints: use real adapters + test DB, do not mock the repository.
- Testing full production flow: use a proper integration/E2E environment, never mock every collaborator and call it E2E.

## 11. Mock Bean Lifecycles and Context Caching

In Section 5's unit tests, `MockitoExtension` initializes `@Mock` fields and manages the Mockito session per test. By default JUnit Jupiter creates a separate test instance per test method, so tests should not rely on mock state from earlier tests.

In Section 6's component tests, **two lifecycles interact**:

1. The ApplicationContext can be **cached and reused** across multiple tests with compatible configurations.
2. `@MockitoBean` is a mock bean inside the context; by default, Spring Test resets stubbing and invocation history **after each test method** (`MockReset.AFTER`).

```text
JUnit test A                     JUnit test B
     |                                |
     v                                v
  @Autowired                      @Autowired
  CheckoutService                 CheckoutService
     |                                |
     +---- same ApplicationContext ---+
                    |
                    v
     InventoryPort mock bean M
                    |
        A: stub -> act -> verify
                    |
           Spring reset M (AFTER)
                    |
        B: stub -> act -> verify
```

**Resetting does not recreate the context or recreate every bean.** Real beans continue living across tests; the mock bean typically keeps the same object reference while losing prior stubs and recorded invocations after reset.

### Implications for `@BeforeEach`

Avoid placing all stubbing inside `@BeforeEach`, because a validation test that never calls inventory will have unused stubs. Poor setup example:

```java
@BeforeEach
void setUp() {
    when(inventory.available("PEN")).thenReturn(5);
}
```

This stub is needed only in the happy-path test; invalid-input tests never use it. If Mockito strict stubbing is active in that test/session, unused stubs can raise `UnnecessaryStubbingException`. Moving stubs into individual tests also clarifies intent.

**Note:** `@MockitoBean`'s reset policy does not automatically enable every `STRICT_STUBS` check of `MockitoExtension`; do not treat those two mechanisms as identical.

## 12. Context Cache, `@DirtiesContext`, and Parallel Execution

### 12.1. Cache Keys and Bean Overrides

Spring's TestContext cache key depends on context configuration: config classes, profiles, test properties, context customizers, and bean overrides. Two component tests sharing the same configuration reuse the cached context, cutting startup cost.

If every test class declares different mock beans or relies on varying qualifier/field-name fallbacks, context customizers differ and Spring boots extra contexts. When aiming for context reuse, keep override declarations and qualifiers **consistent** across related tests.

Never force unrelated tests into one giant context just for caching; isolation and clarity still matter.

### 12.2. `@DirtiesContext` Is Not a Mockito Reset Button

`@DirtiesContext` marks the context dirty so it is evicted from cache and closed per configured phase. That is far more expensive than resetting mock state.

| Problem | Preferred solution |
| --- | --- |
| Mock retains stubs/invocations from prior test | Check reset policy; stub inside each test; do not dirty context |
| Real singleton bean carries unrecoverable test state | Reset/restore state, or consider `@DirtiesContext` |
| Test alters properties/profiles | TestContext already keys separate configs; do not dirty habitually |
| Database retains rows | Transaction rollback/cleanup, not Mockito reset |
| External files/events remain | Resource-specific cleanup or isolated test environment |

### 12.3. Shared Mock Beans and Parallel Execution

If two tests execute concurrently against **the same ApplicationContext and mock bean**, they race: one stubs/verifies while the other resets the mock upon finishing. `AFTER` reset does not isolate concurrent tests sharing a singleton mock bean.

Mitigations:

- Prefer pure unit tests with per-method mocks to parallelize business-branch cases.
- Do not run component tests sharing mutable mock beans in parallel without explicit isolation/synchronization.
- Split contexts or test resources as needed.
- Never call `Mockito.reset(mock)` manually to fix races; it wipes state on the shared object mid-flight too.

## 13. Unit, Component, and Integration Tests Looking at the Same Risk

Suppose production adapters use PostgreSQL and RabbitMQ:

```text
                 CheckoutCommand
                       |
                       v
        +-------------------------------+
        | Real CheckoutService          |
        | validation + pricing + flow   |
        +-------------------------------+
           |           |          |
           v           v          v
    InventoryPort   TaxPolicy  CheckoutEventPublisher
           |           |          |
      SQL adapter   pure Java   message adapter
           |                      |
        Database                Broker
```

**Unit test:** `CheckoutService` + Mockito mocks for inventory/publisher + real `TaxPolicy` created directly.

**Spring component test:** `CheckoutService` + real `TaxPolicy` created by Spring; inventory/publisher are `@MockitoBean`s in the context.

**Integration test:** real inventory or publisher adapters connected to dedicated test DB/broker; verifies mappings, transactions, serialization, and delivery contracts.

No single option replaces all the others. A green component test with mock beans **does not prove the database decremented stock** or that a message reached the broker. It proves Spring wired the SUT to mocks properly and the SUT **requested** side effects when required.

### A Critical Bug Still Unsolved in This Example

`inventory.deduct(...)` can succeed and then `publisher.publish(...)` can throw an exception. Stock changed while no event was emitted. Mock-based unit/component tests can demonstrate the failure path, yet ensuring real consistency requires transactional boundaries, outboxes, or recovery policies tested against real adapters/systems.

**Never infer:** `verify(publisher).publish(receipt)` means the broker persisted or consumers received the event. `verify` only confirms a call on a mock.

## 14. Debugging Common Component Test Failures

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `@MockitoBean` fails to compile | Spring Framework older than 6.2 or wrong import | Use compatible version/BOM; older Boot projects may use `@MockBean` |
| `@Autowired CheckoutService` is `null` | Spring TestContext not active or missing bean config | Use `@SpringJUnitConfig`/`SpringExtension`, declare `@Bean`/scan properly |
| `NoSuchBeanDefinitionException` for port | Bean undeclared and no override applied | Check `@MockitoBean`, context customizer, types/qualifiers |
| Multiple `InventoryPort` beans | Ambiguous which bean to inject/override | Specify bean name or `@Qualifier` explicitly |
| Test uses `@Mock` yet SUT calls real bean | Local mock is not inside ApplicationContext | Use `@MockitoBean` for Spring beans |
| Stub has no effect on SUT | Test stubbed different instance/mock, or bean has different qualifier | Compare identity with `context.getBean(...)`, check wiring |
| Tax assertion fails | Property unresolved or different rate | Check `@TestPropertySource`, `@Value`, `TaxPolicy` bean |
| `UnnecessaryStubbingException` | Stub placed in shared setup but unused by test | Move stub to the test needing it; avoid blanket `lenient` |
| `WantedButNotInvoked` | SUT took another branch or mock bean wasn't injected | Check input data, bean identity, business logic |
| Context startup too slow | Broad `@SpringBootTest` or configs changing per test | Use narrower contexts, optimize cache reuse |
| Tests pass alone, fail in suite | Mock/context shared across parallel tests or global state | Check reset policy, parallelism, singletons, cleanup |
| `@DirtiesContext` slows suite down | Used dirtying just to clear mocks | Remove `@DirtiesContext` if only Mockito reset is needed |
| Service test passes yet production SQL fails | `InventoryPort` was mocked so SQL never ran | Add adapter integration tests with a real DB |
| Controller test passes yet `CheckoutService` logic is broken | `@WebMvcTest` mocked the entire service | Test service separately in unit/component tests |
| Test verifies side effects only, never asserts total | Missing business assertion | Assert receipt first, verify meaningful interactions after |

### Diagnostic Order

1. Which test runner executes the test? Does JUnit Jupiter have Spring extension active?
2. Does the ApplicationContext use the right configs, profiles, and properties?
3. Which dependencies did the SUT receive? Is that the exact mock bean your test stubs?
4. How many beans exist of that type? Do qualifiers or names need specifying?
5. What input reached the SUT, and which branch ran?
6. Did the failure come from a business assertion or Mockito verification?
7. Is there leftover state from other tests, context caching, or parallel races?

Never reach for `verifyNoMoreInteractions` or `lenient()` first to mask errors. Confirm the right bean and business path first.

## 15. Extended Practice: Different Properties, Fakes, and Errors

### 15.1. Testing a 5% Property With Another Spring Context

Create a separate test class reusing `TestConfig` with:

```java
@SpringJUnitConfig(CheckoutComponentTest.TestConfig.class)
@TestPropertySource(properties = "shop.tax-bps=500")
class CheckoutFivePercentComponentTest {

    @Autowired
    TaxPolicy taxPolicy;

    @MockitoBean
    InventoryPort inventory;

    @MockitoBean
    CheckoutEventPublisher publisher;

    @Test
    void thueNamPhanTram() {
        assertEquals(250L, taxPolicy.taxFor(5_000L));
    }
}
```

This snippet requires JUnit/Spring/Mockito imports like Section 6's test class. Because the property differs, Spring TestContext creates a separate cached context. **Never mutate a global static property mid-test** to switch 10% to 5%; declare explicit configuration instead.

This example asserts only property-driven `TaxPolicy`; to confirm `CheckoutService` applies the 5% rate end-to-end, add a test calling the real service and asserting the receipt.

### 15.2. Simulating Publisher Exceptions

In unit tests, to verify behavior when `publish` throws:

```java
when(inventory.available("PEN")).thenReturn(5);

doThrow(new IllegalStateException("broker unavailable"))
        .when(publisher)
        .publish(any(CheckoutReceipt.class));

assertThrows(
        IllegalStateException.class,
        () -> sut.checkout(new CheckoutCommand("PEN", 2, 2_500L))
);
```

This is an **additional test snippet** assuming Mockito/JUnit imports and a fixture like `CheckoutUnitTest`. It verifies the exception propagates under the current design. Because stock deduction was already requested before publishing failed, tests should highlight compensation/outbox requirements if consistency is needed—never call this branch "transaction rollback."

### 15.3. Asserting Event Payloads With `ArgumentCaptor`

When a receipt has dynamically generated fields, capture what the publisher receives:

```java
ArgumentCaptor<CheckoutReceipt> captor =
        ArgumentCaptor.forClass(CheckoutReceipt.class);

verify(publisher).publish(captor.capture());

CheckoutReceipt sent = captor.getValue();
assertEquals("PEN", sent.sku());
assertEquals(5_500L, sent.totalCents());
```

Because `CheckoutReceipt` is a record with full `equals`, `verify(publisher).publish(expected)` as in the original test is shorter. **Do not use captors merely to inflate verification lines.**

### 15.4. Verify Ordering Only If Required by Contract

If the system states **stock must be deducted before emitting the event**, tests can use:

```java
InOrder order = inOrder(inventory, publisher);
order.verify(inventory).deduct("PEN", 2);
order.verify(publisher).publish(expected);
```

Make sure ordering is a real business/protocol requirement, not merely because the current code puts those two lines in that sequence. If a later transactional outbox changes invocation order while preserving external contracts, update tests to reflect the new contract.

## 16. Step-by-Step Integrated Practice Exercises

### Exercise A — Build Pure Unit Tests

Using `CheckoutService` from Section 3, create `CheckoutUnitTest` with `@ExtendWith(MockitoExtension.class)`. Write three tests:

1. Success with trimmed SKU, exact subtotal/tax/total.
2. Out of stock throws exception and emits no event.
3. Invalid input calls zero dependencies.

Do not create an ApplicationContext; use `new TaxPolicy(1000)` and `new CheckoutService(...)`.

### Exercise B — Move to a Component Test With Mock Beans

Create `@SpringJUnitConfig` with two real beans:

- `TaxPolicy` reading `shop.tax-bps`.
- `CheckoutService` receiving dependencies via bean method parameters.

Declare `@MockitoBean` for `InventoryPort` and `CheckoutEventPublisher`. Inject `@Autowired CheckoutService` and repeat the happy-path test. Prove via `ApplicationContext.getBean` that the mock stubbed in the test is the exact bean received by the SUT.

### Exercise C — Compare Two Failures

Remove `@MockitoBean` on inventory from the component test while `TestConfig` defines no `InventoryPort`. Predict the context load failure. Then restore the annotation, yet stub a local `@Mock InventoryPort` instead of the bean. Predict why the test receives default responses from **a different mock bean**.

Note clearly: context failure is a Spring wiring issue; stubbing the wrong instance is a test-double identity issue.

### Exercise D — Switch 10% to 5%

Change only `@TestPropertySource(properties = "shop.tax-bps=500")` in a new component test class. Assert `TaxPolicy.taxFor(5000) == 250`. In unit tests, pass `new TaxPolicy(500)` directly. Contrast what each test proves.

### Exercise E — Use Qualifiers Intentionally

Suppose the app has `localInventory` and `remoteInventory` of the same type. Apply qualifiers to the target dependency and `@MockitoBean(name = "...")` to override the right bean. Explain what happens if the test mocks one bean while the SUT still receives the other.

### Exercise F — Verify Zero Events on Error Branches

In both unit and component tests, set stock to 1 unit while the command requests 4. Assert `OutOfStockException`. Verify only that `deduct` never happened and `publisher` had zero interactions. Do not add `verifyNoMoreInteractions` on every mock.

### Exercise G — Pick Test Layers per Risk

Classify these requirements: tax calculation, `@Value` wiring, HTTP endpoint status, JSON serialization, SQL unique constraint, broker event delivery, and inventory logic. Choose unit / component / MVC slice / integration for each, explaining why mock beans alone never prove real adapters work.

### Exercise H — Speed Up a Slow Suite

A suite has 100 service tests, each using `@SpringBootTest` with mock beans, while 90 tests only exercise pure Java branches. Propose moving 90 tests to `MockitoExtension`/unit tests, keeping 10 representative context tests for critical property/bean wiring/auto-config, and adding targeted integration tests for real adapters.

### Exercise I — Spot Non-Atomicity in Checkout

When `inventory.deduct` succeeds and `publisher.publish` throws, what happens? Write a test showing the failure path, then propose transactional/outbox/compensation or idempotency designs instead of adding more `verify` lines.

### Suggested Answers

- **A:** `new` SUT and `TaxPolicy`, `@Mock` for both boundaries; assert outcome and verify key side effects.
- **B:** `@SpringJUnitConfig` + `@TestPropertySource` + `@Autowired` + `@MockitoBean` so Spring builds real beans and wires mocks into context.
- **C:** Missing both mock bean and real bean fails dependency resolution on startup; a local `@Mock` never replaces beans in context.
- **D:** Both check tax logic, while the component test also verifies Spring resolves the property into the bean.
- **E:** Keep names/qualifiers consistent across override and injection points.
- **F:** Exception assertion comes before checking forbidden side effects.
- **G:** Match test layers to risks; databases/brokers require integration/contract tests with real adapters.
- **H:** Most branch logic needs no Spring; keep representative component tests and test adapters separately.
- **I:** Sequential calls to two side effects do not guarantee atomicity; design consistency mechanisms and test at matching layers.

## 17. Practice Evaluation Rubric

| Criterion | Meets expectations when |
| --- | --- |
| **SUT/double separation** | `CheckoutService` and `TaxPolicy` run for real; only `InventoryPort`/`Publisher` are mocked |
| **Unit test independence** | No Spring context; `MockitoExtension` initializes `@Mock` |
| **Spring component wiring** | `@Autowired` receives real bean; `@MockitoBean` is the exact dependency bean used by SUT |
| **Property configuration** | 10% tax comes from `@TestPropertySource` and `@Value`, not manual `new` policy in component test |
| **Assertions** | Receipt has exact SKU, subtotal, tax, total; exceptions match error branches |
| **Minimal verification** | Verifies only meaningful `deduct`/`publish`; forbids side effects on errors |
| **Anti-brittleness** | Never verifies getters/helpers or arbitrary internal order out of habit |
| **Evidence boundaries** | Explicitly states mock beans do not prove real SQL/HTTP/event brokers |
| **Lifecycle management** | Tests do not depend on execution order; understands mock reset and context caching |
| **Layer choice** | Clear rationale for choosing unit, component, MVC slice, or integration |

If unit and component tests duplicate significant Arrange code, extract **pure fixture factories** returning input/expected records, never static mutable mocks or pre-stubbed global fixtures. Avoid over-abstracting until individual tests lose standalone readability.

## 18. Pre-Completion Checklist for Component Tests Using Mock Beans

- [ ] I identified whether the question is **class logic** or **Spring wiring/config**.
- [ ] I use `@Mock` for Spring-free unit tests and `@MockitoBean` for context-managed beans.
- [ ] I do not confuse `@InjectMocks` with `@Autowired`.
- [ ] I keep the SUT real, mocking only collaborators needing isolation.
- [ ] I verified my Spring version supports `@MockitoBean` (Framework 6.2+).
- [ ] I use `@SpringJUnitConfig`/small contexts when sufficient instead of defaulting to full `@SpringBootTest`.
- [ ] I confirmed `@TestPropertySource` and `@Value` actually populate `TaxPolicy` in component tests.
- [ ] I target the exact bean when qualifiers or multiple implementations exist.
- [ ] I know when `@MockitoBean` creates a new bean vs. when to set `enforceOverride = true`.
- [ ] I assert SUT outputs/state/exceptions before verifying interactions.
- [ ] I verify counts/ordering only when genuinely required by business rules.
- [ ] I keep unused stubs out of `@BeforeEach`.
- [ ] I understand Spring resets mock beans after each test by default while potentially reusing the context.
- [ ] I do not use `@DirtiesContext` merely to reset Mockito mocks.
- [ ] I do not run tests sharing mutable mock beans in parallel without isolation.
- [ ] I do not claim a mock-bean component test verified real DB/broker/HTTP adapters.
- [ ] I maintain separate contract/integration tests for risks beyond the boundaries.
- [ ] I do not use `verifyNoMoreInteractions` or `lenient` to hide wiring mismatches.
- [ ] I keep tests readable, order-independent, and resilient to valid refactoring.

**Conclusion:** For the same `CheckoutService`, **Mockito unit tests** guard Java logic by constructing the SUT directly with local mocks; **Spring component tests** run the real Spring-created SUT, using `@MockitoBean` to isolate ports and additionally verifying bean/property wiring within an ApplicationContext. Both layers complement each other: unit tests run fast and cover branches deeply, component tests prove context wiring/configuration works as loaded, and real adapters require dedicated integration tests. Pick layers according to **the evidence you need**, assert business behavior first, verify side effects just enough, and manage mock/context lifecycles so tests stay reliable and easy to maintain through refactoring.
