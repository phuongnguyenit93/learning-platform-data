# Fake: a simplified version with real working behavior

In module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, we use test doubles and Mockito to isolate dependencies when writing Java unit tests; while distinguishing stubs, fakes, mocks, and spies, knowing when to use `verify` or `ArgumentCaptor`, and avoiding making tests brittle when refactoring. This lesson belongs to the **Test double types** chapter and focuses on **Fake**: a scaled-down version of a dependency that **actually carries out its promised behavior**.

## 1. What is a Fake?

A **fake** is a working implementation of the same interface/contract as the real dependency, but uses a simpler mechanism suited for testing. For example:

- In production, `CartRepository` reads from and writes to PostgreSQL; in unit tests, `InMemoryCartRepository` reads from and writes to a `HashMap`.
- In production, a file-management system uses object storage; a fake may store file contents in a `Map<String, byte[]>`.
- In production, an appointment service communicates with an external booking system; a fake may manage available time slots in memory according to the same defined business rules.

The deciding factor is not using memory, but **real behavior**: calling `save` then `findById` must allow observing the saved data; updating data must be reflected in subsequent reads. A fake can hold state, check conditions, and handle consecutive operations without pre-configuring the result for each individual call.

A fake is still a *test double*: it replaces a dependency at the boundary of the object under test (*system under test* — SUT), rather than replacing the logic under test itself.

### How does a fake differ from the other test doubles?

| Type | Typical behavior | Choose when |
| --- | --- | --- |
| **Dummy** | Passed in to satisfy parameters, unused by the SUT. | A test branch does not need that dependency. |
| **Stub** | Returns pre-arranged data per call, e.g., `when(...).thenReturn(...)`. | The test only needs a few fixed answers. |
| **Fake** | Executes a simplified version of the contract, usually stateful. | The test needs a meaningful sequence of operations like save → read → update. |
| **Mock** | Allows configuring answers and observing interactions; Mockito supports `verify`. | Calling a collaborator is itself the behavior to confirm. |
| **Spy** | Wraps a real object to track or partially alter behavior. | Need to observe/intercept part of a running implementation, keeping side effects in mind. |

These names refer to **roles in a test**, not necessarily to a library: a single Mockito object can be both stubbed and verified; meanwhile, a fake is usually a hand-written Java class without needing Mockito.

## 2. Full example: a fake repository for a shopping cart

Suppose the business requirement is: add products to a shopping cart, allow adding multiple times, and subsequent reads must see the added products. `CartService` depends only on the `CartRepository` contract; it does not need to know whether data is stored in PostgreSQL or in memory.

```mermaid
flowchart TD
    T["JUnit test"] --> S["CartService (SUT)"]
    S --> I["CartRepository (interface)"]
    I -. "in unit tests" .-> F["InMemoryCartRepository (Fake)"]
    I -. "in production" .-> P["Database-backed repository"]
```

The example below uses **Java 17+** (record) and **JUnit Jupiter 5**. The code is grouped into one file for easy execution; in a real project, the interface and service live in `src/main/java`, while the fake and tests live in `src/test/java`.

```java
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CartServiceFakeTest {

    record Cart(String id, List<String> products) {
        Cart {
            // Store an immutable copy to prevent external data mutation.
            products = List.copyOf(products);
        }
    }

    // Shared contract for the production repository and the fake.
    interface CartRepository {
        Optional<Cart> findById(String id);
        void save(Cart cart);
    }

    // Fake: genuinely stores and retrieves state, rather than returning fixed results.
    static final class InMemoryCartRepository implements CartRepository {
        private final Map<String, Cart> carts = new HashMap<>();

        @Override
        public Optional<Cart> findById(String id) {
            return Optional.ofNullable(carts.get(id));
        }

        @Override
        public void save(Cart cart) {
            carts.put(cart.id(), cart);
        }
    }

    // Object under test.
    static final class CartService {
        private final CartRepository repository;

        CartService(CartRepository repository) {
            this.repository = repository;
        }

        void addProduct(String cartId, String productId) {
            if (productId == null || productId.isBlank()) {
                throw new IllegalArgumentException("productId must not be blank");
            }

            Cart current = repository.findById(cartId)
                    .orElseGet(() -> new Cart(cartId, List.of()));

            List<String> updated = new ArrayList<>(current.products());
            updated.add(productId);
            repository.save(new Cart(cartId, updated));
        }

        List<String> productsIn(String cartId) {
            return repository.findById(cartId)
                    .map(Cart::products)
                    .orElse(List.of());
        }
    }

    @Test
    void addingTwicePreservesTheFirstWrite() {
        var fake = new InMemoryCartRepository();
        var service = new CartService(fake);

        service.addProduct("cart-1", "book");
        service.addProduct("cart-1", "pen");

        assertEquals(List.of("book", "pen"), service.productsIn("cart-1"));
    }

    @Test
    void eachCartHasItsOwnState() {
        var service = new CartService(new InMemoryCartRepository());

        service.addProduct("cart-1", "book");
        service.addProduct("cart-2", "pen");

        assertEquals(List.of("book"), service.productsIn("cart-1"));
        assertEquals(List.of("pen"), service.productsIn("cart-2"));
    }

    @Test
    void invalidInputDoesNotChangeStoredCart() {
        var service = new CartService(new InMemoryCartRepository());
        service.addProduct("cart-1", "book");

        assertThrows(IllegalArgumentException.class,
                () -> service.addProduct("cart-1", " "));

        assertEquals(List.of("book"), service.productsIn("cart-1"));
    }
}
```

**What to observe:**

1. `CartService` receives a `CartRepository` via its constructor (*dependency injection*), so the implementation can be swapped without modifying service code.
2. The fake stores `Cart` under key `id`; the subsequent `findById` call returns the exact value just saved by `save`. This is real behavior of the fake, not a pre-programmed result for a single call.
3. The first test calls `addProduct` twice. The second call must read the result of the first; if the fake only returned a fixed empty cart, the test would catch the bug.
4. Each test creates a fresh fake. State from an earlier test does not leak into the next test. `List.copyOf` prevents covertly mutating data through a reference to the product list.
5. The assertions check **the observable outcome of the service**. The test does not depend on how many times the service calls `findById`, so it is less affected when refactoring the implementation.

This is a unit test of `CartService` because the database is replaced with a fake; it **does not prove** that SQL, schemas, transactions, or production connection configurations work properly.

## 3. Comparison with stubbing and verification in Mockito

If a test only checks that a create operation calls `save` with the right data, a Mockito mock may suffice. In the following example, the two `import` lines go at the top of the file, and the remaining lines go **inside the test method**; `CartRepository` and `CartService` are taken from the previous section:

```java
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.argThat;

// Inside @Test:
CartRepository repository = mock(CartRepository.class);
when(repository.findById("cart-1")).thenReturn(Optional.empty());

CartService service = new CartService(repository);
service.addProduct("cart-1", "book");

verify(repository).save(argThat(cart ->
        cart.id().equals("cart-1")
                && cart.products().equals(List.of("book"))
));
```

Here, `when(...).thenReturn(...)` creates a **stubbed response**, while `verify(...)` checks an **interaction**. Mockito does not automatically make `save` actually write data into `findById`. If `addProduct` is called a second time and `findById` still returns `Optional.empty()`, the service logic will think the cart does not exist yet. To simulate a save-then-read sequence, you would have to declare multiple sequential answers or write a stateful `Answer`; in that case, a fake is usually easier to understand.

`ArgumentCaptor<Cart>` can also capture the argument passed to `save` for assertions, but should only be used when the call's payload itself is an important requirement. In the cart example, confirming that `productsIn("cart-1")` returns the right list expresses business behavior more clearly and depends less on how the service structures internal calls.

**Quick selection rule:** for testing *state/outcomes* across a sequence of operations, consider a fake; for testing *required interactions* (for example, ensuring exactly one event is sent to a notification gateway), consider a mock/`verify`; when only a return value is needed, use a stub.

## 4. Designing a fake faithful to the contract

A compact fake must still **stay faithful to the parts of the contract that unit tests rely on**.

| Aspect | Fake in the example | What to verify against the real implementation |
| --- | --- | --- |
| ID not found | `Optional.empty()` | The real repository uses the same convention. |
| Save then read | `save` changes the result of `findById`. | Real data can be written and read under the same contract. |
| Saving the same ID again | `Map.put` replaces the old value. | Update/upsert handling must match. |
| State isolation | Each instance has its own `Map`. | Never assume a production database always isolates in this manner. |
| Data copying | `Cart` contains an immutable list. | Contracts regarding returned objects/mutable state must be consistent. |

A fake easily causes **false positives** if it oversimplifies the contract incorrectly. For instance, a fake ignores a unique constraint while the real database rejects duplicate emails; the test passes, yet production flows can fail. Likewise, a `HashMap`-based fake cannot represent transactions, isolation, concurrent locks, SQL query ordering, timeouts, or network errors.

When those factors affect functionality, clarify the contract and add **integration tests** against the real dependency. For a repository, you can build a shared *contract test* suite for behaviors such as "not found", "write then read", and "overwrite by ID", and run that suite against both the fake and the real implementation (with corresponding test configuration). This is how you catch when a fake drifts from reality.

## 5. Common mistakes when using fakes

- **A fake that only pretends to work:** `save` is a no-op, `findById` always returns a constant. It does not satisfy the write → read rule; this is usually just a stub insufficient for the scenario.
- **Putting business logic inside the fake instead of the service:** if the fake enforces product-addition rules itself, the service could be broken while tests still pass. A fake should implement the *dependency's* contract, while the logic under evaluation must stay in the SUT.
- **Sharing state across tests:** a `static Map` or singleton fake easily makes tests depend on execution order. Instantiate a fresh fake in `@BeforeEach` or inside each test; only use shared state when intentionally controlled.
- **Making the fake as complex as production:** if you have to simulate an SQL engine, retries, queues, or distributed locks, maintenance costs will outweigh benefits. Move the verification of those aspects to integration/contract tests.
- **Asserting implementation details:** `verify(repository, times(2)).findById("cart-1")` or inspecting internal structures of the fake breaks tests during refactoring even when outcomes do not change. Prefer assertions on observable behavior, and only verify interactions with business significance.
- **Not clearly stating differences:** state openly that a fake lacks cross-process persistence, does not guarantee thread safety, and does not reproduce infrastructure failures on its own. When you need to simulate errors, you can add explicitly named error-control hooks, while avoiding turning the fake into a large framework.

## 6. Practice and self-check

Extend `CartService` with `removeProduct(cartId, productId)`. Define the behavior before writing tests: remove a single occurrence or remove all occurrences? Keep the cart unchanged when the product does not exist? Then write tests using a **fresh fake for each test**:

1. Add `book`, add `pen`, remove `book`; reading back leaves only `pen`.
2. Modifying `cart-1` does not affect `cart-2`.
3. Attempt to remove a non-existent product and assert the result according to the chosen contract.

Ask yourself: if you only used `when(findById(...)).thenReturn(...)`, how many intermediate states would you have to set up? In what ways does a fake express the business sequence more cleanly? Which outcomes still require integration tests against a real database?

**Takeaway:** A fake is a simple implementation **with working behavior**, useful when tests need to read, write, and observe state changes across multiple steps. Use fakes to isolate dependencies and keep tests focused on outcomes; use Mockito mocks/spies, stubbing, argument matchers, `verify`, and `ArgumentCaptor` when those corresponding roles are truly needed.
