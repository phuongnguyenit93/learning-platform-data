# Replacing Dependencies in `@SpringBootTest`

In pure Java unit tests, we typically create `Mockito.mock(...)` or `@Mock` and pass the mock directly into the service's constructor. However, when using **`@SpringBootTest`**, the service is usually instantiated by Spring and injected from the **`ApplicationContext`**. A mock sitting alone in the test class will **not automatically replace** the bean managed by Spring.

Therefore, when you need to keep most of the real Spring context while isolating an external port such as an HTTP client, message publisher, or repository, you must **replace the bean at the Spring TestContext boundary**. In modern Spring versions, the standard choice is `@MockitoBean`; older Spring Boot projects may use `@MockBean`. These two annotations should not be treated as completely identical across all versions, so check your project's dependencies before applying them.

This lesson belongs to the **Spring Integration** chapter of the Java test doubles and Mockito practice module. Goal: understand why `@Mock` is insufficient in `@SpringBootTest`, replace the right beans inside the context, write JUnit Jupiter tests that both assert outcomes and verify business side effects, handle multiple beans of the same type, understand caching/reset, and know when to switch to lighter unit tests.

## 1. Nature of the Problem: Spring Injects Beans, Not Arbitrary Mock Variables

Suppose production has a service:

~~~java
@Service
class CheckoutService {
    private final InventoryGateway inventory;

    CheckoutService(InventoryGateway inventory) {
        this.inventory = inventory;
    }

    boolean checkout(String sku) {
        return inventory.reserve(sku, 1);
    }
}
~~~

If the test only declares an `@Mock` field:

~~~java
@SpringBootTest
class CheckoutTest {
    @Mock InventoryGateway inventory;  // Local mock in the test class.
    @Autowired CheckoutService service; // Bean injected by Spring.

    @Test
    void example() {
        when(inventory.reserve("SKU-7", 1)).thenReturn(true);
        // service.checkout(...) does not necessarily use the mock above!
    }
}
~~~

then `inventory` is a **test variable**, not a bean override. It also still needs Mockito initialization via `MockitoExtension`, `MockitoAnnotations`, or an equivalent mechanism. Even once the field is properly initialized as a mock, the Spring-created `service` may still hold the **real `InventoryGateway` bean** from the context.

Picture two separate object trees:

~~~mermaid
flowchart LR
    subgraph T["Test class"]
       M["@Mock InventoryGateway<br/>local mock"]
    end
    subgraph C["Spring ApplicationContext"]
       S["@Autowired CheckoutService"] --> R["InventoryGateway bean<br/>managed by Spring"]
    end
    T -. "does not auto-replace" .-> R
~~~

When using a bean override, Spring TestContext is configured to create or replace the target bean before the test retrieves the service from the context:

~~~mermaid
flowchart LR
    T["@SpringBootTest"] --> C["Spring Test ApplicationContext"]
    B["@MockitoBean InventoryGateway"] --> C
    C --> S["Real CheckoutService bean"]
    S --> M["InventoryGateway Mockito mock<br/>inside the context"]
    M -. "does not call" .-> E["Real HTTP / remote inventory"]
~~~

**Rule of distinction:** `@Mock` creates a mock for test code to use directly; **`@MockitoBean` / `@MockBean`** participates in the test context's bean replacement mechanism. Never assume that "having a mock of the same interface" is enough for Spring to automatically inject that mock into the SUT.

## 2. Choosing Annotations by Spring Version

Commonly encountered APIs:

| Approach | Where Declared / Import | When Applied |
| --- | --- | --- |
| `@Mock` | `org.mockito.Mock` | Unit tests not needing a Spring context; mock is passed directly into the SUT. |
| `@InjectMocks` | `org.mockito.InjectMocks` | Mockito attempts to construct/inject the SUT outside Spring; does not replace context beans. |
| `@MockitoBean` | `org.springframework.test.context.bean.override.mockito.MockitoBean` | Bean override mechanism in **Spring Framework 6.2+** (present in compatible Spring Boot lines, such as Boot 3.4+). |
| `@MockBean` | `org.springframework.boot.test.mock.mockito.MockBean` | **Previous-generation** Spring Boot API; marked deprecated starting in Spring Boot 3.4 in favor of `@MockitoBean`. |
| `@TestConfiguration` + `@Bean` | `org.springframework.boot.test.context.TestConfiguration` | Explicitly supplies test/fake beans or test configuration, depending on how the context is imported and configured. |

**Do not mix both annotations just to "be sure."** Check your project's Spring Boot / Spring Framework version:

- On Spring lines supporting `@MockitoBean`, prefer the new API for new tests and per stack guidance.
- On older Spring Boot projects without this annotation, use `@MockBean` per the existing API or consider structuring test configuration another way.
- Do not replace `@MockBean` with `@MockitoBean` across an entire repository mechanically: verify target beans, qualifiers, scopes, context caching, resets, and version-specific differences.

Typical modern usage:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
class CheckoutSpringTest {
    @MockitoBean
    InventoryGateway inventory;

    @Autowired
    CheckoutService service;
}
~~~

**Legacy** usage, illustrated for projects still supporting `@MockBean`:

~~~java
import org.springframework.boot.test.mock.mockito.MockBean;

@SpringBootTest
class LegacyCheckoutSpringTest {
    @MockBean
    InventoryGateway inventory;

    @Autowired
    CheckoutService service;
}
~~~

The two snippets are **two independent options**, not a requirement to include both in one test class. The abbreviated snippets assume `@SpringBootTest`, `@Autowired`, and the corresponding domain types are imported and declared.

## 3. Running Example: Order Placement Service with Two Dependencies

To show both returning a result and producing an external side effect, we use an order service with two ports:

- `StockGateway`: talks to an inventory system and returns whether stock was reserved.
- `OrderWriter`: persists order data; this is a `void` method.
- `OrderService`: executes real business logic and returns the result to the caller.

Simple Java 17 models:

~~~java
record PlaceOrder(String orderId, String sku, int quantity) {}

record StoredOrder(String orderId, String sku, int quantity) {}

enum OrderStatus {
    CONFIRMED,
    OUT_OF_STOCK,
    RETRY_REQUIRED
}

record OrderResult(String orderId, OrderStatus status) {}

interface StockGateway {
    boolean reserve(String sku, int quantity);
}

interface OrderWriter {
    void save(StoredOrder order);
}

final class StockTemporarilyUnavailable extends RuntimeException {
    StockTemporarilyUnavailable(String message) {
        super(message);
    }
}
~~~

Real service:

~~~java
import java.util.Locale;
import java.util.Objects;

final class OrderService {
    private final StockGateway stock;
    private final OrderWriter orders;

    OrderService(StockGateway stock, OrderWriter orders) {
        this.stock = Objects.requireNonNull(stock);
        this.orders = Objects.requireNonNull(orders);
    }

    OrderResult place(PlaceOrder command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        String sku = command.sku()
            .trim()
            .toUpperCase(Locale.ROOT);

        try {
            if (!stock.reserve(sku, command.quantity())) {
                return new OrderResult(
                    command.orderId(), OrderStatus.OUT_OF_STOCK
                );
            }

            orders.save(new StoredOrder(
                command.orderId(), sku, command.quantity()
            ));

            return new OrderResult(
                command.orderId(), OrderStatus.CONFIRMED
            );
        } catch (StockTemporarilyUnavailable error) {
            return new OrderResult(
                command.orderId(), OrderStatus.RETRY_REQUIRED
            );
        }
    }
}
~~~

This is an example of a **real SUT** with three branches: successful reservation, out of stock, and temporary inventory gateway failure. The save side effect only happens after reservation succeeds.

In a pure Mockito unit test, `new OrderService(stockMock, writerMock)` is all you need. However, if you want to confirm **Spring wired the service properly with replacement beans**, we start a Spring TestContext and let `@MockitoBean` replace `StockGateway` and `OrderWriter` **inside the context**.

## 4. Complete Test: Replacing Beans in `@SpringBootTest`

The example below uses `@SpringBootTest(classes = ...)` with a minimal Spring Boot configuration **embedded inside the test class itself**. This keeps the lesson self-contained without requiring any external production repository structure.

**Version note:** this example uses `@MockitoBean` from modern Spring Test (Spring Framework 6.2+). For older stacks, see the `@MockBean` variant in Section 7.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest(classes = OrderSpringBootTest.TestApplication.class)
class OrderSpringBootTest {
    // Real configuration sufficient for Spring to build the SUT and 2 dependent beans.
    @SpringBootConfiguration
    static class TestApplication {
        @Bean
        OrderService orderService(
                StockGateway stock, OrderWriter writer) {
            return new OrderService(stock, writer);
        }

        @Bean
        StockGateway stockGateway() {
            // In production, this could be a real HTTP adapter.
            return (sku, quantity) -> {
                throw new IllegalStateException(
                    "Real adapter must not be called in this test"
                );
            };
        }

        @Bean
        OrderWriter orderWriter() {
            return order -> {
                throw new IllegalStateException(
                    "Real infrastructure must not be written to in this test"
                );
            };
        }
    }

    // Spring manages and injects the real SUT.
    @Autowired OrderService service;
    @Autowired ApplicationContext context;

    // Two fields participating in bean override.
    @MockitoBean StockGateway stock;
    @MockitoBean OrderWriter writer;

    @Test
    void contextActuallyContainsReplacedMockBeans() {
        assertSame(stock, context.getBean(StockGateway.class));
        assertSame(writer, context.getBean(OrderWriter.class));
    }

    @Test
    void savesOrderAndReturnsConfirmedWhenStockIsAvailable() {
        // Given: replace response from the inventory system.
        when(stock.reserve("SKU-7", 2)).thenReturn(true);

        // When: invoke the Spring-injected SUT bean.
        OrderResult actual = service.place(
            new PlaceOrder("ORD-17", " sku-7 ", 2)
        );

        // Then: assert outcome and verify business side effect.
        assertEquals(
            new OrderResult("ORD-17", OrderStatus.CONFIRMED),
            actual
        );

        verify(writer).save(
            new StoredOrder("ORD-17", "SKU-7", 2)
        );
    }

    @Test
    void doesNotSaveOrderWhenOutOfStock() {
        when(stock.reserve("SKU-8", 1)).thenReturn(false);

        OrderResult actual = service.place(
            new PlaceOrder("ORD-18", "SKU-8", 1)
        );

        assertEquals(
            new OrderResult("ORD-18", OrderStatus.OUT_OF_STOCK),
            actual
        );
        verifyNoInteractions(writer);
    }
}
~~~

The test **does not call `new OrderService(...)` in the test body**. Instead, Spring uses the `@Bean orderService(...)` method to create the SUT and inject the two matching beans. The `@MockitoBean` fields cause the dependent beans in the test context to be replaced by Mockito mocks; `assertSame(...)` confirms **the mock instance in the context is the exact instance controlled by the test**.

The two dummy adapters in `TestApplication` only demonstrate that the context has **original beans to replace**. They are neither production HTTP clients nor business fakes; if overriding fails and the service calls an adapter, an explicit exception surfaces the issue immediately.

### Reading the Execution Flow

~~~mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant ST as Spring TestContext
    participant C as ApplicationContext
    participant T as Test
    participant S as Real OrderService bean
    participant M as StockGateway mock
    participant W as OrderWriter mock
    J->>ST: @SpringBootTest
    ST->>C: Create context + process @MockitoBean
    C->>S: Inject StockGateway mock + OrderWriter mock
    ST->>T: Inject OrderService and mock fields
    T->>M: when(reserve(...)).thenReturn(true)
    T->>S: place(command)
    S->>M: reserve("SKU-7", 2)
    M-->>S: true
    S->>W: save(StoredOrder)
    S-->>T: OrderResult(CONFIRMED)
    T->>T: assertEquals + verify
~~~

**What is verified:** Spring wiring and `OrderService` behavior when dependencies return controlled results. **What is not verified:** real inventory HTTP endpoints, real SQL, real broker configuration, and external infrastructure transactions. Write corresponding integration/contract tests if those are your goal.

## 5. Why Assert Results First and Verify Interactions Second?

With `@SpringBootTest`, a wiring bug can fail the test before the SUT even runs. Once wiring works, the test must still prove **business logic**, not merely that "the beans exist."

The success scenario above uses:

~~~java
assertEquals(
    new OrderResult("ORD-17", OrderStatus.CONFIRMED),
    actual
);
verify(writer).save(
    new StoredOrder("ORD-17", "SKU-7", 2)
);
~~~

These two assertions protect two different contracts:

1. The caller must receive `CONFIRMED`, not `OUT_OF_STOCK` or `RETRY_REQUIRED`.
2. The system must ask to save the **exact** order with the normalized SKU, rather than merely returning a success status.

If you only assert the result, the service could return `CONFIRMED` and forget to save. If you only verify `save(...)`, the service could save properly yet return the wrong status.

The out-of-stock scenario **forbids** saving:

~~~java
verifyNoInteractions(writer);
~~~

`verifyNoInteractions(writer)` is strong because it forbids every interaction on the writer. Use it only when the contract stipulates the writer must not be touched at all. If the writer later gains a legitimate read/metric method and you only want to forbid `save(...)`, switch to a narrower verification:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

verify(writer, never()).save(any(StoredOrder.class));
~~~

The line above is an **alternative** rather than something to add mechanically to the same test. Note that type matchers like `any(StoredOrder.class)` do not match `null`; if you also need to forbid `save(null)`, pick a suitable matcher or verification scope.

## 6. Error Scenarios and Invalid Input

### When the Inventory Gateway Fails Temporarily

Per `OrderService`'s policy, `StockTemporarilyUnavailable` is caught and mapped to `RETRY_REQUIRED`; no order may be saved in this case.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// This snippet is a @Test method placed inside OrderSpringBootTest above.
@Test
void returnsRetryAndDoesNotSaveWhenStockGatewayFails() {
    when(stock.reserve("SKU-9", 1)).thenThrow(
        new StockTemporarilyUnavailable("Inventory timeout")
    );

    OrderResult actual = service.place(
        new PlaceOrder("ORD-19", "SKU-9", 1)
    );

    assertEquals(
        new OrderResult("ORD-19", OrderStatus.RETRY_REQUIRED),
        actual
    );
    verifyNoInteractions(writer);
}
~~~

This example illustrates a test method **that can be added to the class in Section 4**; it is not a standalone Java file with full imports and fields. Because the SUT handles the exception, `assertThrows` is inappropriate for this branch. If the contract required the exception to propagate, `assertThrows(...)` would be used instead.

### When Input Is Invalid

The SUT must reject before calling any collaborator:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// @Test method in the same class, using fields injected by Spring/Mockito.
@Test
void zeroQuantityDoesNotCallDependencies() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(
            new PlaceOrder("ORD-20", "SKU-7", 0)
        )
    );

    verifyNoInteractions(stock, writer);
}
~~~

Do not stub `stock.reserve(...)` in this test: the stub will go unused if the SUT validates input properly, adding noise and potentially triggering `UnnecessaryStubbingException` under strict stubbing.

## 7. Supporting Legacy Stacks with `@MockBean`

In Spring Boot projects using the legacy API, tests with the same intent can declare:

~~~java
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest(classes = OrderSpringBootTest.TestApplication.class)
class OrderSpringBootLegacyTest {
    @MockBean StockGateway stock;
    @MockBean OrderWriter writer;

    @Autowired OrderService service;

    // @Test: when(stock.reserve(...)).thenReturn(...);
    // then call service.place(...) and assert/verify.
}
~~~

In terms of purpose, `@MockBean` in previous Spring Boot versions was used to **add or replace a Mockito mock in the Spring `ApplicationContext`**. However, this API was marked deprecated in newer Boot lines (starting at Boot 3.4). If the project has upgraded to a platform supporting `@MockitoBean`, use the new mechanism per the current version's guidance.

Do not copy `import org.springframework.test.context.bean.override.mockito.MockitoBean` into a project lacking a Spring Framework version that provides that annotation. Conversely, do not write new guides relying on `@MockBean` without noting its deprecated status.

## 8. Replacing Beans by Type, Name, and Qualifier

Replacing a bean by **type** is the easiest case when the context has only **one candidate bean**:

~~~java
@MockitoBean
StockGateway stock;
~~~

If the context has two `StockGateway` beans:

~~~java
@Configuration
class StockConfig {
    @Bean("primaryStockGateway")
    StockGateway primary() {
        return (sku, quantity) -> true;
    }

    @Bean("backupStockGateway")
    StockGateway backup() {
        return (sku, quantity) -> false;
    }
}
~~~

writing only `@MockitoBean StockGateway stock` may be insufficient to identify which bean to replace. Specify the bean name or matching qualifier clearly:

~~~java
// Override only the bean with the matching name.
@MockitoBean(name = "primaryStockGateway")
StockGateway primaryStock;
~~~

And if the SUT requires that exact bean:

~~~java
@Service
class InventoryFacade {
    private final StockGateway stock;

    InventoryFacade(
            @Qualifier("primaryStockGateway") StockGateway stock) {
        this.stock = stock;
    }

    boolean available(String sku) {
        return stock.reserve(sku, 1);
    }
}
~~~

Here `@Qualifier` belongs to `org.springframework.beans.factory.annotation.Qualifier`. If the service receives a bean by name/qualifier, the test must likewise specify the **bean used by the SUT**. Mocking the backup bean by mistake will prevent your stub from affecting the branch under test.

A few notes on `@MockitoBean`:

- Under normal behavior, Spring can **create a new mock bean if no matching bean is found**, rather than always guaranteeing an existing bean was replaced.
- When you need to enforce that an original bean exists to be replaced, you can use `@MockitoBean(enforceOverride = true)` in Spring versions supporting this attribute. That catches misspelled bean names or broken configuration.
- In certain scenarios, Spring TestContext uses the field name or `@Qualifier` as disambiguating metadata. Inconsistent names/qualifiers across tests can increase the number of distinct cached contexts.
- Do not treat `@Primary` as a fix for every conflict: determine **which bean the SUT actually injects** and why.

When a system has multiple beans of the same type, read context error messages and pick beans based on functionality, names, and real qualifiers—never arbitrarily delete another bean just to turn tests green.

## 9. Scope and Constraints of Bean Overrides

Spring manages multiple scopes such as singleton, prototype, request, or session. `@MockitoBean` in Spring Test uses the bean override mechanism with its own constraints; one key rule is **replacing singleton beans**. Attempting to replace a non-singleton bean can be rejected by the framework; do not work around that with forced casts or Mockito resets.

For beans defined via `FactoryBean`, the override mechanism also has specific rules; do not assume replacing the "product" of a factory is identical to replacing the factory itself. Check the Javadoc for your exact version and design the test context explicitly in such cases.

**Boundary to remember:** replacing a bean does not eliminate **all external side effects** of the application. Other beans may still be instantiated during context startup, run initialization callbacks, read config, open database connections, or trigger schedulers if the environment permits.

For example, mocking `StockGateway` alone does not prevent a `@PostConstruct` on another bean from executing or an `ApplicationRunner` from calling an external API. Test configuration must actively disable unrelated side effects via profiles, properties, or test configs rather than assuming a single `@MockitoBean` isolates the whole system.

## 10. `ApplicationContext` Cache and Mock Interaction History

`@SpringBootTest` is usually costlier than pure Mockito tests because Spring must construct the context and run auto-configuration per configuration. Spring TestContext provides **context caching** so tests with equivalent configurations reuse contexts.

This introduces two distinct concerns to separate:

### 10.1. Context Reuse Does Not Automatically Reset Business Data

If the context holds a singleton fake repository backed by a `Map` or a service with a `counter`, that bean's state can persist from an earlier test when the same context is reused. Replacing `StockGateway` with a mock does not empty data in other beans either.

For stateful fixtures, better options usually include:

- Using mocks for external ports and verifying only necessary side effects.
- Providing fakes with an explicit cleanup API via `@BeforeEach` if in-memory state must be inspected.
- Using isolated test configurations or separating data with appropriate transactions/cleanup.
- Using `@DirtiesContext` only when you truly must discard a mutated context that cannot be cleaned up, since rebuilding contexts is expensive.

### 10.2. Mock Beans Also Have Their Own Reset Lifecycle

In Spring Test's Mockito bean override mechanism, mocks follow a per-test-method reset policy (configurable via the `MockReset` API in supported versions). By default, the framework typically resets mocks between tests so stubbing and verification history from one scenario do not carry over.

**However, do not deduce** that Spring resets every singleton, fake, database row, static field, or stateful SUT object. If a test only passes when executed in a specific order, inspect real bean state and fixture creation rather than merely adding `Mockito.reset(...)`.

Bean mocks/overrides also participate in context configuration; differing sets of overrides or qualifiers across tests can yield **different context cache keys**, forcing the suite to boot multiple contexts. Keep test configuration consistent with the test objective, yet **do not** dump every mock in the entire system into a base class just to optimize caching.

## 11. Testing with the HTTP Layer: `@SpringBootTest` and `MockMvc`

When you need to verify HTTP requests flowing through controllers, Spring MVC, services, and replaced beans, you can combine:

~~~java
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHttpIntegrationTest {
    @MockitoBean StockGateway stock;
    @MockitoBean OrderWriter writer;

    // @Autowired MockMvc mvc;
    // @Test: when(stock.reserve(...)).thenReturn(true);
    // then mvc.perform(post("/orders")...) and check status/body.
}
~~~

**This is a test skeleton**; real controllers, routes, JSON models, and application security configuration are needed to complete it. `MockMvc` dispatches requests through the MVC infrastructure **in-JVM**, without requiring a real HTTP server. The `AutoConfigureMockMvc` import in this skeleton reflects the package layout common in Spring Boot 3.x; on newer Boot lines that reorganize test modules, use the package matching your actual dependencies.

When you only want to test controllers/MVC and do not need the entire application, a slice test like `@WebMvcTest` can be faster. Conversely, when the requirement is verifying wiring across multiple production beans, `@SpringBootTest` is a meaningful choice.

Consider the boundaries:

| What Needs Proving | Usually Suitable Test Type |
| --- | --- |
| `OrderService` algorithm with fake ports | Pure JUnit 5 + Mockito, no Spring needed. |
| Spring creates SUT and injects the right overridden beans | `@SpringBootTest` + `@MockitoBean` / version-appropriate API. |
| Routing, validation, JSON, MVC advice | `@WebMvcTest` or `@SpringBootTest` + `MockMvc` depending on scope. |
| Real SQL/JPA mappings or transactions | Integration test with a test/suitable database; do not mock every repository if the database is the goal. |
| Real HTTP client sending/receiving the right protocol | Contract/integration test with a test server; mock beans do not prove real transport. |

## 12. Why Cannot `@Mock` + `@InjectMocks` Replace a Context?

In a pure unit test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceUnitTest {
    @Mock StockGateway stock;
    @Mock OrderWriter writer;

    @InjectMocks OrderService service;

    @Test
    void confirmsOrderWhenInStock() {
        when(stock.reserve("SKU-7", 2)).thenReturn(true);

        OrderResult actual = service.place(
            new PlaceOrder("ORD-17", "SKU-7", 2)
        );

        assertEquals(
            new OrderResult("ORD-17", OrderStatus.CONFIRMED),
            actual
        );
    }
}
~~~

`@InjectMocks` is Mockito's mechanism that attempts to instantiate and inject mocks into the SUT; it **does not** ask Spring to construct beans, process `@Configuration`, or validate application profiles/qualifiers. This example tests **service logic**, not Spring wiring.

If you want dependency flow to be even more transparent, you can drop `@InjectMocks` and call `new OrderService(stock, writer)` directly inside `@BeforeEach`. Both styles suit small unit tests; there is no need to start a Spring context merely to check a simple decision rule.

**Never mix `@InjectMocks` and `@Autowired` on the same SUT out of confusion over which object is being called.** When a test needs Spring wiring, obtain the SUT via `@Autowired`; when a test needs pure logic, instantiate the SUT manually or use explicit Mockito injection.

## 13. Common Errors When Replacing Dependencies

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Stub `when(...)` has no effect on service | Mock is a local `@Mock`; SUT holds a different bean from Spring. | Use a version-appropriate bean override annotation, or construct the SUT manually for unit tests. |
| `NullPointerException` at `when(mock.method())` | `@Mock` was not initialized; confusion between Spring and Mockito extensions. | Use the right annotation initialization mechanism; `@MockitoBean` requires Spring TestContext. |
| Context fails to start due to multiple beans of same type | Ambiguous bean to inject/override. | Use bean name, `@Qualifier`, inspect injection target. |
| Mock created even though original bean is absent | Replace-or-create can add a new bean. | When replacing an existing bean is mandatory, use `enforceOverride = true` if supported. |
| Cannot resolve `@MockitoBean` at compile time | Spring Test version lacks the annotation or wrong import. | Check Framework/Boot versions; use the corresponding API. |
| Deprecation warning on `@MockBean` | Legacy API used on newer Boot. | Plan migration to the new bean override per version and verify behavioral differences. |
| `Wanted but not invoked` | SUT uses a different bean, branch did not run, or wrong qualifier mocked. | Check injected bean, input, and business branch; avoid arbitrary verification. |
| `UnnecessaryStubbingException` | Stub in setup unused by scenario. | Place stubs close to tests needing them; do not disable strictness out of habit. |
| Test passes alone, fails in suite | Dirty singleton/fake/database state or cache/reset config. | Create/clean per-test fixtures, check context/data lifecycles, use `@DirtiesContext` only when needed. |
| Tests boot slowly | Too many `@SpringBootTest` classes and distinct override combinations. | Use unit tests/slices where sufficient; separate wiring goals. |
| Mockito test is green yet production adapter fails | Bean was mocked so real HTTP/SQL never ran. | Add integration/contract tests at the appropriate layer. |
| Tests are order-dependent or flaky in parallel | Shared mocks/fakes and singleton state across tests/contexts. | Isolate state and watch context caching, transactions, and parallel execution. |

A frequent architectural mistake is mocking the `OrderService` under test itself and then asserting that the controller returns the exact data the test stubbed. That test only verifies controller routing/mapping and **no longer tests `OrderService` logic**. Pick mock boundaries according to the test question, not the number of beans available to replace.

## 14. Exercise: Replacing the Right Qualified Bean Without Over-Mocking

Suppose an application has two inventory gateways:

~~~java
@Configuration
class InventoryConfiguration {
    @Bean("warehouseInventory")
    StockGateway warehouseInventory() {
        return (sku, quantity) -> true;
    }

    @Bean("partnerInventory")
    StockGateway partnerInventory() {
        return (sku, quantity) -> false;
    }
}
~~~

In production, `OrderService` receives `@Qualifier("partnerInventory") StockGateway` via constructor, and `OrderWriter` is the order persistence bean.

**Requirements:**

1. Write a `@SpringBootTest` and select the right inventory bean to override using `@MockitoBean(name = "partnerInventory")`; explain why declaring `@Mock StockGateway inventory` alone is insufficient.
2. Stub the replaced bean so `reserve("SKU-7", 2)` returns `true`, then call the `@Autowired` `OrderService`.
3. Assert the result is `CONFIRMED` and verify `StoredOrder` is saved with the right data.
4. Write a scenario where inventory returns `false` and prove no order is saved.
5. If the `partnerInventory` bean is removed from configuration, how can you make the test **fail deterministically** instead of silently adding a new mock?
6. If you only want to check the service's `true`/`false` branches without checking Spring wiring, is `@SpringBootTest` needed?
7. Explain the risk when one test replaces a bean with `@MockitoBean` while another test uses a stateful singleton fake in the same context or suite.

**Hint:**

~~~java
// Inside a test class using a Spring Framework version supporting MockitoBean:
@MockitoBean(name = "partnerInventory", enforceOverride = true)
StockGateway inventory;

@MockitoBean
OrderWriter writer;

@Autowired
OrderService service;

// Inside the success @Test:
when(inventory.reserve("SKU-7", 2)).thenReturn(true);
OrderResult result = service.place(
    new PlaceOrder("ORD-7", "SKU-7", 2)
);
assertEquals(
    new OrderResult("ORD-7", OrderStatus.CONFIRMED),
    result
);
verify(writer).save(
    new StoredOrder("ORD-7", "SKU-7", 2)
);
~~~

This skeleton assumes Spring actually configures `OrderService` to inject the `partnerInventory` bean and an `OrderWriter` bean already exists; imports and application beans are provided in the exercise. If a project lacks `enforceOverride` due to an older version, check the equivalent option supported by that stack and verify the target bean exists.

## 15. Checklist When Using `@SpringBootTest` and Mockito

- Does the test truly need **Spring wiring/configuration**, or is a pure service unit test enough?
- Have you identified the **real SUT** and the exact dependency ports to isolate?
- Is the bean replacement annotation compatible with your project's Framework/Boot versions?
- Is the mock inside the **`ApplicationContext`** and properly injected into the SUT, rather than being a local test variable?
- If multiple beans share a type, did you use the exact name/qualifier for the target to replace?
- If you must guarantee an existing bean is replaced, did you configure appropriate override checks?
- Could unmocked beans perform I/O on startup? Have you configured safe test profiles/properties?
- Is stubbing placed close to the scenario to avoid `UnnecessaryStubbingException`?
- Does the test assert **business outcomes** and verify only essential side effects with meaningful arguments?
- Are you avoiding `verifyNoMoreInteractions` or `times(n)` not belonging to the contract?
- Do you recognize that context caching, mock resets, and fake/singleton/database state are distinct concerns?
- Are you avoiding overuse of `@DirtiesContext` and excessive distinct context configurations?
- Do you have separate integration/contract tests for external adapters replaced by mocks?
- If using legacy `@MockBean`, is there a noted compatibility plan for Spring upgrades?

**Official reference documentation:** [Spring Framework TestContext — Mockito Bean Override](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html), [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html), [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html), and [Mockito documentation](https://site.mockito.org/). Always cross-check against your **actual dependency versions**, because bean overrides and test APIs evolve across Spring releases.

**Key takeaway:** In `@SpringBootTest`, to replace a dependency of a **Spring-managed bean**, you must replace it **inside the `ApplicationContext`** using a version-appropriate bean override mechanism such as `@MockitoBean`; a standalone `@Mock` will not do that. Keep the SUT real, stub only I/O ports, assert outputs, and verify significant side effects. At the same time, manage context caching, singleton state, and other beans capable of I/O. Drawing clear boundaries keeps Spring tests both valuable for wiring and free from slowness or refactoring fragility.
