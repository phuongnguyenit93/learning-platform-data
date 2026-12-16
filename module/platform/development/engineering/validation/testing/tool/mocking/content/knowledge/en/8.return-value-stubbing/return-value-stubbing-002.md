# Returning Objects, Collections, and Input-Dependent Values

## 1. Why Do We Need to Stub Complex Return Values?

In the **Return Value Stubbing** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we continue isolating dependencies with Mockito. For methods returning `boolean` or `long`, configuring a fixed response often takes just one line:

~~~java
when(paymentGateway.charge("ORD-1", 12_000L))
    .thenReturn(true);
~~~

In real applications, dependencies frequently return **multi-field objects**, `Optional<Customer>`, `List<Product>`, `Map`, or values that depend directly on the input arguments. Without stubbing configured, Mockito may return `null`, an empty collection, or another default value. Those responses can unintentionally send the service down the wrong branch or make a test appear valid even though proper test data was never constructed.

This lesson focuses on two declaration forms:

- **`thenReturn(value)`:** returns a pre-built object or value for a matching call.
- **`thenAnswer(invocation -> ...)`:** computes a response each time the call occurs, based on actual arguments or test fixture data.

The ultimate goal is to verify **the observable behavior of the service** with assertions, using `verify` and `ArgumentCaptor` only when the interaction is an important part of the contract. We do not need to mock every getter or simulate the entire business algorithm inside stubbing.

After this lesson, you will know how to:

1. Return a domain object, `Optional.of(...)`, `Optional.empty()`, or a populated collection.
2. Use distinct stubbing per parameter set without confusing it with consecutive calls.
3. Use argument matchers such as `eq`, `anyString`, `anyInt`, and `argThat` appropriately.
4. Use `thenAnswer` for a small input-dependent rule; read arguments via `InvocationOnMock`.
5. Avoid state leakage from sharing mutable collections, misusing `null`, or making stubbing overly clever.
6. Choose when to move from a stub to a fake, or use a real object instead of Mockito.

> Examples use **Java 17+** (with `record`), **JUnit Jupiter**, and **Mockito**. A test in this lesson does not need to boot a Spring `ApplicationContext`; if a project uses Spring Boot, you can use the test libraries managed by `spring-boot-starter-test`.

## 2. Distinguishing Fixed Responses from Input-Dependent Responses

Suppose `CustomerDirectory` can look up customers:

~~~java
interface CustomerDirectory {
    Optional<Customer> findById(String id);
}
~~~

If a test only needs customer `C-1`, a fixed response is enough:

~~~java
Customer customer = new Customer("C-1", "Lan", "BOOK");

when(customers.findById("C-1"))
    .thenReturn(Optional.of(customer));
~~~

When the service calls `findById("C-1")`, it receives the `Optional` containing the chosen customer. A call to `findById("C-2")` **does not match the stubbing above**, so it usually receives Mockito's default answer (for `Optional`, typically `Optional.empty()`) if no other stubbing exists.

If multiple IDs are needed, there are two approaches:

- For **a few fixed IDs**, configure each specific case (you can use `doReturn(...).when(...)` when needed to avoid issues with stubbing the same method multiple times in strict mode).
- For **many IDs following a simple rule**, use `thenAnswer` to read the argument, look up an in-memory map, and return `Optional.ofNullable(...)`.

| Need | Suitable Approach | Reason |
| --- | --- | --- |
| One response for one specific call | `thenReturn(...)` | Simple and easy to read |
| Return a pre-built domain object | `thenReturn(new Customer(...))` | Keeps test data explicit |
| Return a specific list | `thenReturn(List.of(...))` | Tests collection-processing logic |
| Response varies by ID, category, or region | `thenAnswer(...)` | Reads arguments and computes from the test fixture |
| Response varies by **call order** for the same invocation | `thenReturn(first, second)` | Simulates a time-ordered sequence of responses, distinct from input dependence |
| Fake system needs to persist state across multiple operations | **Fake** | Easier to understand than an `Answer` containing a state machine |

**Rule:** Stubbing controls dependencies. It is not an assertion. The test must still invoke the real object under test and verify the result or state it needs to prove.

## 3. Running Example: Creating a Quote with Customer and Product List

We have a quote-creation service. The business rules are simple:

1. Look up the customer by customer ID.
2. Fetch the list of products in the customer's preferred category.
3. Sum the product prices and ask the shipping fee service for the fee based on country and item count.
4. Return a quote containing the customer, product list, subtotal, and shipping fee.
5. If the customer does not exist, throw an exception and do not query the product catalog or shipping fee.

Two data dependencies return **`Optional<Customer>` and `List<Product>`**; the third returns **`long` depending on two parameters**.

~~~java
package example.quote;

import java.util.List;
import java.util.Optional;

record Customer(String id, String name, String preferredCategory) {}

record Product(String sku, long priceCents) {}

record Quote(
    String customerId,
    List<Product> products,
    long subtotalCents,
    long shippingCents
) {
    long totalCents() {
        return Math.addExact(subtotalCents, shippingCents);
    }
}

interface CustomerDirectory {
    Optional<Customer> findById(String id);
}

interface ProductCatalog {
    List<Product> findByCategory(String category);
}

interface ShippingFee {
    long estimateCents(String country, int productCount);
}

final class QuoteService {
    private final CustomerDirectory customers;
    private final ProductCatalog catalog;
    private final ShippingFee shippingFee;

    QuoteService(
        CustomerDirectory customers,
        ProductCatalog catalog,
        ShippingFee shippingFee
    ) {
        this.customers = customers;
        this.catalog = catalog;
        this.shippingFee = shippingFee;
    }

    Quote quote(String customerId, String country) {
        Customer customer = customers.findById(customerId)
            .orElseThrow(
                () -> new IllegalArgumentException(
                    "Unknown customer: " + customerId
                )
            );

        List<Product> selected = List.copyOf(
            catalog.findByCategory(customer.preferredCategory())
        );

        long subtotal = selected.stream()
            .mapToLong(Product::priceCents)
            .sum();

        long shipping = shippingFee.estimateCents(
            country, selected.size()
        );

        if (shipping < 0) {
            throw new IllegalArgumentException(
                "Shipping fee cannot be negative"
            );
        }

        return new Quote(
            customer.id(), selected, subtotal, shipping
        );
    }
}
~~~

This is a learning model: product prices are in **cents**, assuming non-negative prices, without going into taxes, rounding, exchange rates, or concurrency. In a real commerce system, those constraints and total overflow must be handled.

Dependency diagram:

~~~mermaid
flowchart LR
    T[JUnit test] --> S[Real QuoteService]
    S --> C[CustomerDirectory mock]
    S --> P[ProductCatalog mock]
    S --> F[ShippingFee mock]
    C --> OC["Optional<Customer>"]
    P --> LP["List<Product>"]
    F --> L["long shipping fee"]
~~~

## 4. Returning Objects: Using `thenReturn` with Clear Fixtures

Below is the complete test. Mockito creates three mocks, while `QuoteService` is a **real object**.

~~~java
package example.quote;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock
    CustomerDirectory customers;

    @Mock
    ProductCatalog catalog;

    @Mock
    ShippingFee shippingFee;

    @Test
    void returnsQuoteFromObjectAndProductList() {
        Customer lan = new Customer("C-1", "Lan", "BOOK");

        List<Product> books = List.of(
            new Product("B-1", 3_000L),
            new Product("B-2", 7_000L)
        );

        // Arrange: explicitly declare the return values.
        when(customers.findById("C-1"))
            .thenReturn(Optional.of(lan));
        when(catalog.findByCategory("BOOK"))
            .thenReturn(books);
        when(shippingFee.estimateCents("VN", 2))
            .thenReturn(2_500L);

        // Act.
        Quote result =
            new QuoteService(customers, catalog, shippingFee)
                .quote("C-1", "VN");

        // Assert on public output.
        assertEquals("C-1", result.customerId());
        assertEquals(books, result.products());
        assertEquals(10_000L, result.subtotalCents());
        assertEquals(2_500L, result.shippingCents());
        assertEquals(12_500L, result.totalCents());
    }
}
~~~

How to read this test:

- `Optional.of(lan)` returns a **real customer object built in the test**, not a mock of `Customer`. When `QuoteService` reads `preferredCategory()`, real record logic runs.
- `List.of(...)` supplies two products with explicit prices; the service computes the sum using real logic.
- `thenReturn(2_500L)` isolates the shipping fee policy: we are not testing the policy formula in this test.
- The `assertEquals` calls prove the quote is right, without verifying getter calls or the order in which the service sums prices.

Mockito does not invent a `Customer` named `Lan` just because the method returns `Optional<Customer>`. **The fixture must represent the data the test needs.**

### Returning a Domain Object Directly

If the interface returns a `Customer` instead of `Optional<Customer>`, the syntax is similar:

~~~java
interface LegacyCustomerLookup {
    Customer getById(String id);
}

LegacyCustomerLookup lookup = mock(LegacyCustomerLookup.class);

when(lookup.getById("C-1"))
    .thenReturn(new Customer("C-1", "Lan", "BOOK"));
~~~

Consider the legacy system's `null` contract. For APIs returning `Optional`, use `Optional.empty()` for the not-found case; do not use `thenReturn(null)`, because code calling `orElseThrow` or `isPresent` will throw `NullPointerException`, obscuring the intent of the branch under test.

## 5. Returning Collections: Elements, Order, and Empty Data

Dependencies can return `List`, `Set`, or `Map`. For small datasets, immutable collections created with `List.of` and `Map.of` keep fixtures free of side effects.

~~~java
when(catalog.findByCategory("BOOK")).thenReturn(
    List.of(
        new Product("B-1", 3_000L),
        new Product("B-2", 7_000L)
    )
);
~~~

The service will receive the **exact configured list** for matching calls. Mockito does not create a fresh copy each time `thenReturn` is triggered; if the returned object is mutable, subsequent calls can observe mutations on that same instance.

### Testing the Empty Collection Case

If a category has no items, do not implicitly rely on Mockito's default empty value. Stub explicitly so readers see this is intentional input data:

~~~java
@Test
void returnsEmptyQuoteWhenCategoryHasNoProducts() {
    Customer noItems =
        new Customer("C-3", "Binh", "EMPTY");

    when(customers.findById("C-3"))
        .thenReturn(Optional.of(noItems));
    when(catalog.findByCategory("EMPTY"))
        .thenReturn(List.of());
    when(shippingFee.estimateCents("VN", 0))
        .thenReturn(0L);

    Quote quote =
        new QuoteService(customers, catalog, shippingFee)
            .quote("C-3", "VN");

    assertEquals(List.of(), quote.products());
    assertEquals(0L, quote.subtotalCents());
    assertEquals(0L, quote.totalCents());
}
~~~

**Important note:** This test verifies quote logic when the category is empty; it does not prove that the real repository/database actually has no items. If the goal is to test real data queries, an appropriate integration test is needed.

### Collection Order and Type Must Match Requirements

- For `List`, element order matters: `List.of(a, b)` differs from `List.of(b, a)`. If the UI requires sorting by price, the test must provide unsorted data to exercise the service's real sorting logic.
- For `Set`, do not expect a fixed iteration order unless the contract/implementation guarantees it.
- For `Map`, configuring concrete keys/values tests key-based branching.
- If code mutates the collection after receiving it, `List.of` throws `UnsupportedOperationException`. This can be a sign that code is modifying input data. If mutation is permitted by requirements, choose an explicit mutable collection and test that behavior.

## 6. Returning Input-Dependent Values with `thenAnswer`

When the response must vary by arguments and you do not want to write a long list of `when(...)` statements, use `thenAnswer`.

`thenAnswer` accepts a callback taking an `InvocationOnMock` argument. Each time a call **matches the stubbing**, Mockito runs that callback, allowing you to inspect the actual arguments:

~~~java
when(shippingFee.estimateCents(
    anyString(), anyInt()
)).thenAnswer(invocation -> {
    String country = invocation.getArgument(0, String.class);
    int productCount = invocation.getArgument(1, Integer.class);

    if ("VN".equals(country)) {
        return 1_000L + 500L * productCount;
    }
    return 10_000L + 2_000L * productCount;
});
~~~

Here:

- Parameter **0** is the country code; parameter **1** is the product count.
- `getArgument(1, Integer.class)` reads the `int` via its boxed `Integer` type.
- The return value is `long`; Mockito uses that value as the method's response.
- The two matchers `anyString()` and `anyInt()` let the callback handle many input combinations.
- The fee rule is **intentional fake logic for testing**, not a claim about real-world fee calculation.

For 2 products in Vietnam, the fee is `1_000 + 500 × 2 = 2_000` cents. For 1 product in another country, the fee is `10_000 + 2_000 = 12_000` cents.

**Complexity warning:** When the callback starts reproducing the entire real shipping-fee algorithm, the test risks maintaining two complex algorithms in parallel. If the real formula is what needs testing, use the real implementation and write dedicated unit tests for it; if only specific responses for a few cases are needed, `thenReturn` is simpler.

### Complete Example: Objects, Collections, and Amounts All Depend on Input

The following is an additional test method inside `QuoteServiceTest` from Section 4. The `customers`, `catalog`, and `shippingFee` fields remain `@Mock`-created in that class.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Map;
import java.util.Optional;

@Test
void returnsDifferentQuotesForDifferentCustomers() {
    Map<String, Customer> customerById = Map.of(
        "C-1", new Customer("C-1", "Lan", "BOOK"),
        "C-2", new Customer("C-2", "Minh", "GADGET")
    );

    Map<String, List<Product>> productsByCategory = Map.of(
        "BOOK", List.of(
            new Product("B-1", 3_000L),
            new Product("B-2", 7_000L)
        ),
        "GADGET", List.of(
            new Product("G-1", 8_000L)
        )
    );

    when(customers.findById(anyString()))
        .thenAnswer(invocation -> {
            String id = invocation.getArgument(0, String.class);
            return Optional.ofNullable(customerById.get(id));
        });

    when(catalog.findByCategory(anyString()))
        .thenAnswer(invocation -> {
            String category =
                invocation.getArgument(0, String.class);
            return List.copyOf(
                productsByCategory.getOrDefault(
                    category, List.of()
                )
            );
        });

    when(shippingFee.estimateCents(eq("VN"), anyInt()))
        .thenAnswer(invocation -> {
            int count = invocation.getArgument(1, Integer.class);
            return 1_000L + 500L * count;
        });

    QuoteService service = new QuoteService(
        customers, catalog, shippingFee
    );

    Quote bookQuote = service.quote("C-1", "VN");
    Quote gadgetQuote = service.quote("C-2", "VN");

    assertEquals("C-1", bookQuote.customerId());
    assertEquals(List.of(
        new Product("B-1", 3_000L),
        new Product("B-2", 7_000L)
    ), bookQuote.products());
    assertEquals(12_000L, bookQuote.totalCents());

    assertEquals("C-2", gadgetQuote.customerId());
    assertEquals(List.of(
        new Product("G-1", 8_000L)
    ), gadgetQuote.products());
    assertEquals(9_500L, gadgetQuote.totalCents());
}
~~~

The same set of stubbings returns different results depending on **customer ID**, **category**, and **item count**. Both `quote(...)` calls execute the real `QuoteService`, so assertions can catch bugs in how the service coordinates dependencies.

**Intentional limitation:** `anyString()` does not match `null`; `eq("VN")` only matches Vietnam. If a test needs to handle `null` or other countries, declare those cases explicitly rather than expecting Mockito to infer an answer.

## 7. Argument Matchers: Do Not Over-Widen the Contract

Mockito matches calls by the arguments used in stubbing:

~~~java
when(shippingFee.estimateCents("VN", 2))
    .thenReturn(2_500L);
~~~

This stubbing is for `("VN", 2)`, excluding `("VN", 3)` or `("JP", 2)`. An unmatched call uses the default answer on a regular mock, or may trigger a strict stubbing warning if there are signs of misconfiguration.

When one parameter is not something the test needs to fix, use a matcher:

~~~java
when(shippingFee.estimateCents(eq("VN"), anyInt()))
    .thenReturn(2_500L);
~~~

Because a matcher is used for one parameter, **the remaining parameter must also go through a matcher**:

~~~java
// Wrong: mixing a literal and a matcher in the same invocation.
when(shippingFee.estimateCents("VN", anyInt()))
    .thenReturn(2_500L);

// Correct.
when(shippingFee.estimateCents(eq("VN"), anyInt()))
    .thenReturn(2_500L);
~~~

A few useful options:

| Matcher | What It Matches | Risk If Misused |
| --- | --- | --- |
| `eq("VN")` | Exact code `VN` | Needs updating if contract changes |
| `anyString()` | Non-null string | Does not match `null` |
| `anyInt()` | Any `int` value (including 0 and negative) | Can hide invalid-quantity bugs |
| `argThat(predicate)` | Value satisfying predicate | Complex predicates make tests hard to read |
| `isNull()` | `null` | Use only when `null` is part of the contract |
| `any()` | General context-typed matcher | Can over-widen input conditions |

Example requiring a positive quantity:

~~~java
when(shippingFee.estimateCents(
    eq("VN"), intThat(count -> count > 0)
)).thenReturn(2_500L);
~~~

Only do this if accepting multiple positive counts is meaningful in the test. **If the count must be exactly 2**, exact stubbing `estimateCents("VN", 2)` will catch a service that miscounts items. In `verify`, prefer comparing critical amounts/counts with literals or `eq` so the test can catch bugs.

### Matchers Are Not Verification Conditions

`when(...).thenReturn(...)` or `when(...).thenAnswer(...)` only prepares the context. If you want to know whether the service sent **the right item count** to the fee estimator, that is a separate interaction requirement:

~~~java
verify(shippingFee).estimateCents("VN", 2);
~~~

When the fee's answer already reflects the right item count and the output is thoroughly asserted, an extra `verify` may sometimes be unnecessary. Choose based on contract and risk, avoiding checking every intermediate call just because Mockito supports it.

## 8. Input-Based Return vs. Call-Order Return

Two situations that are easy to confuse:

**Varying by parameter set:**

~~~java
when(shippingFee.estimateCents("VN", 1))
    .thenReturn(1_500L);

// Another configuration for quantity 2.
// If both are needed on the same mock, doReturn can be used to
// avoid re-evaluating when syntax on an already-stubbed method:
doReturn(2_000L).when(shippingFee)
    .estimateCents("VN", 2);
~~~

The result corresponds to the **argument tuple**; calling `("VN", 2)` before or after `("VN", 1)` does not change stub selection logic.

**Varying by call turn for the same argument tuple:**

~~~java
when(shippingFee.estimateCents("VN", 2))
    .thenReturn(2_500L, 3_000L);
~~~

With this stubbing, the first call to `("VN", 2)` returns `2_500L`, the second returns `3_000L`, and subsequent calls continue returning the last value unless additional behavior is declared. This simulates a service changing over time or call count, **not a fee formula based on item count**.

| Problem to Test | Chosen Approach |
| --- | --- |
| Different customers have different data | Stub by ID or `thenAnswer` map lookup |
| Different categories return different lists | Stub by category or `thenAnswer` |
| Fee depends on item count | `thenAnswer` computing from count, or multiple exact stubs |
| Same call returns "error then success" | Sequential `thenReturn(...)`/`thenThrow(...)` if the contract requires it |
| Behavior must remember state across many consecutive operations | Stateful fake, or appropriate integration test |

Do not rely on call order as an implicit way to map data for multiple customers; simply reordering processing inside the service can break the test even when business results remain right.

## 9. Mutable Collections, Reused Objects, and `null` Values

### `thenReturn` Holds a Reference to the Object

~~~java
List<Product> mutableProducts =
    new java.util.ArrayList<>(
        List.of(new Product("B-1", 3_000L))
    );

when(catalog.findByCategory("BOOK"))
    .thenReturn(mutableProducts);
~~~

Mockito returns the **same configured reference** across matching calls. If the test or code under test mutates `mutableProducts`, later calls may see the modified state.

For stable fixtures, prefer `List.of(...)` when mutation is unnecessary. If each call must receive an independent collection, you can use:

~~~java
List<Product> template = List.of(
    new Product("B-1", 3_000L)
);

when(catalog.findByCategory("BOOK"))
    .thenAnswer(invocation ->
        new java.util.ArrayList<>(template)
    );
~~~

Each matching call receives a fresh `ArrayList`. However, only copy when it is part of the behavior being simulated; do not turn tests into a reimplementation of caching or persistence logic.

### `null`, `Optional.empty()`, and Empty Collections Mean Three Different Things

In the example:

- `Optional.empty()` means **customer not found** per `CustomerDirectory`'s contract.
- `List.of()` means **the category was queried and has no products**.
- `null` on APIs committed to returning `Optional` or `List` is usually **a contract violation** that can cause `NullPointerException`.

Unknown customer case:

~~~java
@Test
void rejectsUnknownCustomerBeforeReadingProducts() {
    when(customers.findById("missing"))
        .thenReturn(Optional.empty());

    QuoteService service = new QuoteService(
        customers, catalog, shippingFee
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.quote("missing", "VN")
    );

    verifyNoInteractions(catalog, shippingFee);
}
~~~

To place this test inside `QuoteServiceTest`, the class needs to import `assertThrows` and `verifyNoInteractions` (or use the corresponding static imports); the `@Mock` fields are already initialized by `MockitoExtension`.

In this test, `Optional.empty()` and the exception are two sides of the same case. `verifyNoInteractions(catalog, shippingFee)` makes sense because the service **must not** fetch products or compute shipping when the customer does not exist.

**Do not call `thenReturn(null)` just to avoid building a fixture.** If the goal is to test how the application handles `null` from a legacy API that might return `null`, name the test clearly and stub `null` deliberately; that is a distinct scenario.

## 10. When to Use `thenAnswer` vs. a Fake

`thenAnswer` is convenient when a response **can be described concisely and does not rely on hidden state**:

~~~java
when(customers.findById(anyString()))
    .thenAnswer(invocation -> {
        String id = invocation.getArgument(0, String.class);
        return Optional.ofNullable(customerById.get(id));
    });
~~~

This snippet simply looks up a test data map: easy to understand and easy to control.

If the dependency also has `save`, `delete`, `find`, and commands that must maintain data across multiple operations, a **fake repository** is usually clearer:

~~~java
final class InMemoryCustomerDirectory implements CustomerDirectory {
    private final Map<String, Customer> data = new HashMap<>();

    void save(Customer customer) {
        data.put(customer.id(), customer);
    }

    @Override
    public Optional<Customer> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }
}
~~~

In this example, import `java.util.Map`, `java.util.HashMap`, and `java.util.Optional` if extracted to its own file. A fake provides a simple real stateful implementation and lets the test inspect state after steps. It still does not prove the real database works properly; that requires an integration test.

### Avoid Putting Business Logic Into Stubs

Suppose the real shipping policy has discounts, weight limits, regional exceptions, and taxes. If `QuoteService`'s test rewrites all that logic inside `thenAnswer`, the test becomes hard to maintain and risks having both real code and stub share the same bug.

How to separate:

- Test **`QuoteService`**: stub one or a few known fees, assert the quote and dependency coordination.
- Test real **`ShippingFee`**: test the policy formula with dedicated unit tests covering multiple cases.
- Integration test: test the real adapter of the fee API if it is an external service.

## 11. Strict Stubbing, Buggy Answers, and Diagnosis

With `MockitoExtension`, strict stubbing generally helps catch unused stubs or calls whose arguments diverge from existing stubs.

For example:

~~~java
when(shippingFee.estimateCents("VN", 2))
    .thenReturn(2_500L);

// Real code calls estimateCents("VN", 3) instead.
~~~

The bug may stem from the service miscounting, the test using unexpected data, or the stubbing becoming obsolete. Do not mechanically fix it with `anyInt()`: if the item count matters, find the root cause.

When multiple stubbings of the **same method** with different arguments interact unexpectedly with `when(...)` and strict stubbing, the `doReturn(...).when(mock).method(...)` form avoids re-invoking the stubbing syntax on an already-configured method. Or choose a clear `thenAnswer` if mapping many inputs is genuinely needed.

To diagnose `thenAnswer`, check:

1. **Does the call match the matchers?** `anyString()` does not match `null`; `eq("VN")` does not match `"JP"`.
2. **Right parameter index/type?** `getArgument(0)` is the first parameter, `getArgument(1)` is the second.
3. **Right return value type?** A `long` method needs a `long`-compatible response; do not accidentally return a `String` or other object.
4. **Hidden state?** Avoid callbacks incrementing counters or mutating fixtures unintentionally when only input mapping is required.
5. **Was the mock injected properly?** `thenAnswer` on a different mock from the one inside the service will not affect the service.
6. **Did Act actually execute?** Stubbing does not trigger logic under test and is not an assertion itself.
7. **Is a default answer masking a bug?** When stubbing doesn't match, the mock may return `0` or an empty collection; under strict mode it may also report a stubbing error.

### Avoid Returning Random or Environment-Dependent Data

Do not call the network, read a real database, use the current clock time, or generate random numbers inside `thenAnswer` for ordinary unit tests. Such values make tests non-deterministic. Small, immutable fixtures or fixed maps ensure every run has the same conditions.

## 12. Verification and `ArgumentCaptor`: Check Only When Needed

The quote test primarily needs **assertions on `Quote`**. For example:

~~~java
assertEquals(12_500L, quote.totalCents());
~~~

Add `verify` only when calling the dependency boundary is part of the commitment, for example that shipping fee **must receive the exact country and product count**:

~~~java
verify(shippingFee).estimateCents("VN", 2);
~~~

This is interaction testing, whereas `assertEquals` tests the output. Both perspectives complement each other when both matter, but not every test needs to verify every call.

If a call receives a **complex object** like `QuoteRequest` constructed inside the service, `ArgumentCaptor<QuoteRequest>` captures the argument so you can inspect its fields. However, a captor **does not verify that data was actually persisted** and does not replace assertions on the final output. For simple parameters `("VN", 2)`, verifying with literals is easier to read than a captor.

### Note on Spies

With an ordinary mock, `when(mock.method(...)).thenReturn(value)` is convenient. But with a **spy** wrapping a real object, `when(spy.method(...))` can invoke the real method right during configuration. When you need to avoid that, use:

~~~java
doReturn(2_500L).when(spyShippingFee)
    .estimateCents("VN", 2);
~~~

`spyShippingFee` here must be a spy created from an appropriate object. Do not use spies as a substitute for separating dependency boundaries; an ordinary mock or fake is usually sufficient for service tests.

## 13. Common Mistakes

| Symptom | Typical Cause | Targeted Fix |
| --- | --- | --- |
| `NullPointerException` when reading customer fields | Mock returned `null` or an improperly prepared `Optional` | Construct a real `Customer`, return `Optional.of(customer)` |
| "No data" test passes on its own | Default empty collection or `Optional` when unstubbed | Explicitly stub `List.of()` or `Optional.empty()` if that is test data |
| Customer B's quote equals Customer A's | Shared `thenReturn` for all IDs or accidentally reusing the same fixture | Stub separately per ID or use `thenAnswer` map lookup |
| Fee unexpectedly returns `0` | Call did not match amount/quantity or matcher | Check actual inputs, stubbing, and strictness |
| Test fails after reordering processing | Used `thenReturn(first, second)` to simulate ID-based mapping | Stub by arguments or use `thenAnswer` |
| Fixture mutates across multiple calls | Returned the same mutable list and code modified it | Use an immutable list or intentionally return a fresh copy |
| `InvalidUseOfMatchersException` | Mixed matcher and literal in the same invocation | Use `eq(...)` for all literals whenever a matcher is used |
| Test contains a long business formula inside `thenAnswer` | Stub is reimplementing real logic | Use real object/fake; split tests by responsibility |
| Verifying every getter and auxiliary query | Test checks implementation structure instead of contract | Assert outputs; verify only important interactions |

## 14. Practice Exercises

**Exercise A — Objects:** For customer `C-9` named `Hoa` who prefers category `BOOK`, stub `CustomerDirectory.findById("C-9")` to return the right `Optional<Customer>`. Explain why you do not need to mock `Customer` itself.

**Exercise B — Collections:** Stub category `BOOK` to return a list of three products priced at `1_000`, `2_500`, and `3_000` cents. If the shipping fee is `1_500` cents, what must the quote's total amount be? Write assertions checking the product list and total.

**Exercise C — Empty Category:** Stub a valid customer whose category has no products. Verify an empty product list, subtotal 0, and fee per contract. Why should you not rely implicitly on the default empty collection?

**Exercise D — Input-Dependent:** Use `thenAnswer` to compute the domestic fee as `1_000 + 500 × productCount`. Make two calls with 1 and 3 products and verify the respective fees. Then call with `country="JP"` when the matcher only matches `"VN"` and explain the result.

**Exercise E — Sequential Responses:** Stub the same call `estimateCents("VN", 2)` to return `2_000` then `3_000`. How does this differ from stubbing `("VN", 1)` and `("VN", 2)`? When does that difference make a test brittle?

**Exercise F — Mutable Objects:** Stub `catalog` to return an `ArrayList` and call `findByCategory` twice. If the test adds an item to the first result, what does the second call see? Replace it with `List.of` or a copying `thenAnswer` and explain.

**Exercise G — Unknown Customer:** Stub `findById("missing")` to return `Optional.empty()`, assert `IllegalArgumentException`, and verify `catalog`/`shippingFee` are not called. How do the roles of these two assertion styles differ?

### Guiding Answers

| Exercise | Answer Direction |
| --- | --- |
| A | `thenReturn(Optional.of(new Customer("C-9", "Hoa", "BOOK")))`; the real record holds test data |
| B | Subtotal `6_500` cents; plus `1_500` fee gives **`8_000` cents** |
| C | Explicit empty stub communicates intentional test data, avoiding confusion between default values and real behavior |
| D | Domestic: 1 item → `1_500`; 3 items → `2_500`; another country does not match the restricted stub |
| E | Sequential `thenReturn` depends on **call count**, while parameter-specific stubs depend on **input values** |
| F | `thenReturn` keeps the reference; `List.of` is immutable; `thenAnswer` can return a fresh copy |
| G | Exception checks public output; `verifyNoInteractions` verifies no side effects/queries occur after customer is missing |

## 15. Checklist Before Finalizing a Test

- [ ] I have clearly identified the unit under test as a **real implementation**.
- [ ] Domain objects are stubbed with real data; only dependency boundaries are mocked.
- [ ] Returned `Optional.of(...)` or `Optional.empty()` per contract, not arbitrary `null`.
- [ ] Returned collections with elements and order meaningful for the scenario.
- [ ] I know `thenReturn` reuses the same configured object across matching calls.
- [ ] Used `thenAnswer` only when the response depends on inputs and the rule is short and clear.
- [ ] Matchers have tight enough scope; all arguments follow the matcher rule.
- [ ] Did not confuse call-ordered `thenReturn(a, b)` with parameter-based branching.
- [ ] Tested responses for missing data or empty list branches.
- [ ] I know that if stubbing does not match, Mockito may apply a default response or raise a strict stubbing warning.
- [ ] Tests assert return values/state; `verify` is used only for necessary interactions.
- [ ] I did not reimplement full business logic inside fixtures or `thenAnswer`.
- [ ] I know when a stateful fake or integration test for real persistence is needed.

### References

- [Mockito documentation — stubbing and verification](https://site.mockito.org/)
- [Mockito API — `when`, `doReturn`, and `verify`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito ArgumentMatchers](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentMatchers.html)
- [Mockito Answer API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/stubbing/Answer.html)
- [JUnit User Guide](https://docs.junit.org/current/user-guide/)

---

**Remember:** `thenReturn` is the clearest way to return known objects, `Optional`, or collections. When responses genuinely vary by parameter, `thenAnswer` can inspect the invocation and map test data deterministically. Always distinguish **input-based** stubbing from **call-order** stubbing, watch for mutable data risks, and use assertions to verify business behavior; add Mockito `verify` or `ArgumentCaptor` only when the interaction itself needs to be guaranteed.
