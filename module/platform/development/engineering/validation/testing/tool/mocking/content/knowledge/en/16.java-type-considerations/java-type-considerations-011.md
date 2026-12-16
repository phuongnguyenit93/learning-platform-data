# Why Real Objects Are Preferred for Value Objects and JDK Data Types

## 1. Which Objects Should Be Mocked?

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we use test doubles and Mockito to isolate dependencies in Java unit tests. A common question is: **since we already use Mockito, should we mock every object passed into a service?**

The answer is usually **no**. Values like `String`, `BigDecimal`, `Currency`, `Instant`, `Optional`, `List`, `URI`, or a domain value object should generally be instantiated using constructors, factories, or real JDK APIs. They are **data defined by their values**, not collaborators with external behavior that need isolation.

For example, a pricing service takes `BigDecimal` and `Currency`. If you mock `BigDecimal`, the test must stub `multiply`, `add`, `compareTo`, and whatever calls the algorithm happens to make. When the implementation switches to an equivalent calculation, the test breaks. A real `BigDecimal` already provides deterministic, fast, I/O-free arithmetic; constructing it directly is simpler and far more trustworthy.

Conversely, `PriceCatalog` is a **dependency port** that may query a database, cache, or external service. That is where mocks shine: the test controls price lookup responses without connecting to a real system.

> **Principle:** use real objects for data and value objects; use mocks for behavioral collaborators that need isolation. When a JDK type represents a service or resource (e.g., `Clock`, `HttpClient`, `Executor`, `FileSystem`), decide by its role, not solely because it lives in the JDK.

### After This Lesson, You Will Be Able To

- Distinguish value objects, collections, JDK data types, and behavioral dependencies.
- Explain why mocking `BigDecimal`, `Optional`, `List`, or `Currency` usually weakens tests and hurts readability.
- Use real objects in stubbing, verification, and assertions.
- Test value equality and understand the difference between `BigDecimal`'s `equals()` and `compareTo()`.
- Use `Clock.fixed(...)` for deterministic time testing instead of mocking `Instant` or relying on the system clock.
- Use `List.of(...)`, `Optional.of(...)`, `URI.create(...)`, `UUID.fromString(...)`, and JDK factories to build fixtures.
- Recognize when to use a fake, mock a port, or write an integration test.
- Avoid confusing the technical ability to mock a `final` class with whether mocking it makes design sense.

## 2. Value Objects Are Data Defined by Value

A **value object** represents a value in the domain. Two separate instances represent the same value when their attributes match according to the type's rules.

For instance, a currency code, duration, normalized email, or monetary amount is commonly modeled as a value:

~~~java
record MoneyAmount(
    java.math.BigDecimal value,
    java.util.Currency currency
) {}
~~~

We can construct two independent objects:

~~~java
MoneyAmount first = new MoneyAmount(
    new java.math.BigDecimal("125.00"),
    java.util.Currency.getInstance("USD")
);
MoneyAmount second = new MoneyAmount(
    new java.math.BigDecimal("125.00"),
    java.util.Currency.getInstance("USD")
);

assertEquals(first, second);
assertNotSame(first, second);
~~~

Both objects have distinct references, yet the record auto-generates `equals()` and `hashCode()` from its components. That is true **value equality**.

A mock carries none of this data semantics. It is an object managed by Mockito to record calls and return configured answers. Even though Mockito can mock many `final` classes in supported setups, a mocked `MoneyAmount` does not automatically behave like a valid monetary amount.

| Question | Value Object | Collaborator / Dependency |
| --- | --- | --- |
| Role | Describes a value or data | Executes behavior, accesses resources, or coordinates work |
| Examples | `Money`, `Currency`, `Instant`, `OrderId`, `List<LineItem>` | `PriceCatalog`, `PaymentGateway`, `EmailSender`, `Clock` |
| What to test | Values, invariants, operations, equality | Invocations, dependency outcomes, failures, and side effects |
| Typical test double | Usually none needed | Mock or fake may be appropriate |
| Example fixture | `new BigDecimal("12.50")` | `mock(PriceCatalog.class)` |

`Clock` belongs to the JDK yet is not an ordinary value object: it supplies the current time when queried. For `Clock`, we usually pass a real implementation with a fixed instant (`Clock.fixed`) so results stay deterministic.

## 3. Why Mocking Value Objects Usually Produces Poor Tests

Mocking a value typically causes four problems.

**First, loss of real semantics.** A real `BigDecimal` knows how to multiply, add, compare, and handle scale per the JDK contract. A mock only does what the test stubs; unstubbed operations return default answers or non-arithmetic behavior.

**Second, excessive stubbing.** A test computing a total might have to stub multiple calls to `multiply`, `add`, `compareTo`, and `scale`. If the code changes operation order or uses an equivalent API, setup stops matching.

**Third, equality no longer represents the domain.** A mock is not an expected value fixture. Comparing a mock against a real object does not prove two values are equivalent.

**Fourth, tests mirror the implementation.** If production calculates price via `multiply` and the test stubs `multiply` to return the expected answer, the test only confirms its own stub configuration rather than testing real math.

Anti-pattern example:

~~~java
// Avoid mocking a numeric value to replace real arithmetic.
BigDecimal amount = mock(BigDecimal.class);
when(amount.multiply(BigDecimal.valueOf(2)))
    .thenReturn(new BigDecimal("20.00"));
~~~

This may compile in Mockito configurations supporting mocking such types, yet it does not test whether `BigDecimal.multiply` works properly. It merely declares a canned response for one exact call. Instantiate `new BigDecimal("10.00")` and run real multiplication.

### Isolate I/O, Not Addition

Unit tests do not need a database connection to verify a total formula. Mock the repository to return a real value, and let Java execute the real arithmetic:

~~~java
when(catalog.find("SKU-1"))
    .thenReturn(Optional.of(
        new ProductPrice(
            "SKU-1",
            new BigDecimal("12.50"),
            Currency.getInstance("USD")
        )
    ));
~~~

`PriceCatalog` is a mock; `Optional`, `ProductPrice`, `BigDecimal`, and `Currency` are real objects. Combining them isolates the dependency while keeping value logic faithful to the JDK and domain.

## 4. JDK Types You Should Usually Instantiate for Real

| Data Type | How to Create a Real Fixture | Why Mocking Is Usually Unneeded |
| --- | --- | --- |
| `String` | `"ORD-42"` | Immutable value with clear equality |
| `BigDecimal` | `new BigDecimal("19.95")` | Provides real arithmetic and scale rules |
| `Currency` | `Currency.getInstance("VND")` | Value object describing currency codes |
| `Instant` | `Instant.parse("2026-06-01T10:15:30Z")` | Concrete point in time |
| `LocalDate` | `LocalDate.of(2026, 6, 1)` | Calendar date, no I/O |
| `Duration` | `Duration.ofMinutes(15)` | Time span with real arithmetic |
| `UUID` | `UUID.fromString("123e4567-e89b-12d3-a456-426614174000")` | Deterministic IDs can be created for tests |
| `URI` | `URI.create("https://example.test/orders/42")` | Built-in parsing and equality |
| `Optional<T>` | `Optional.of(value)` / `Optional.empty()` | Real value container |
| `List<T>` | `List.of(...)` / `new ArrayList<>(...)` | Real collection semantics, iteration, and equality |
| `Set<T>` | `Set.of(...)` / `new HashSet<>(...)` | Expresses membership and uniqueness |
| `Map<K,V>` | `Map.of(...)` / `new HashMap<>(...)` | Real key-value storage and lookup |
| `Locale` | `Locale.forLanguageTag("vi-VN")` | Value-like locale configuration |
| `ZoneId` | `ZoneId.of("Asia/Ho_Chi_Minh")` | Time zone descriptor via JDK API |

These are common examples, not a ban on ever mocking classes in `java.*`. Some JDK types represent resources, callbacks, or services. Choose test doubles by the object's **role and contract**.

## 5. End-to-End Example: Quoting With `BigDecimal`, `Currency`, `Optional`, and `Clock`

Let us build `QuoteService`. It fetches a product price from a catalog, multiplies unit price by quantity, checks currency compatibility, and timestamps the generated quote.

**Division of responsibilities:**

- `PriceCatalog`: dependency that may query external sources, mocked.
- `ProductPrice`, `QuoteRequest`, `Quote`: data/value objects, instantiated for real.
- `BigDecimal`, `Currency`, `Optional`, `Instant`: JDK types, instantiated for real.
- `Clock`: injected time source; uses `Clock.fixed(...)` for deterministic tests.

### 5.1. Records and Exceptions

~~~java
package example.pricing;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;

record ProductPrice(
    String sku,
    BigDecimal unitPrice,
    Currency currency
) {}

record QuoteRequest(
    String sku,
    int quantity,
    Currency currency
) {}

record Quote(
    String sku,
    BigDecimal total,
    Currency currency,
    Instant createdAt
) {}

final class ProductNotFoundException extends RuntimeException {
    ProductNotFoundException(String sku) {
        super("Product not found: " + sku);
    }
}

final class CurrencyMismatchException extends RuntimeException {
    CurrencyMismatchException(String sku) {
        super("Currency mismatch: " + sku);
    }
}
~~~

### 5.2. Dependency and Real Service

~~~java
package example.pricing;

import java.math.BigDecimal;
import java.time.Clock;
import java.util.Optional;

interface PriceCatalog {
    Optional<ProductPrice> find(String sku);
}

final class QuoteService {
    private final PriceCatalog catalog;
    private final Clock clock;

    QuoteService(PriceCatalog catalog, Clock clock) {
        this.catalog = catalog;
        this.clock = clock;
    }

    Quote quote(QuoteRequest request) {
        if (request == null
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0
                || request.currency() == null) {
            throw new IllegalArgumentException("Invalid quote request");
        }

        Optional<ProductPrice> found =
            catalog.find(request.sku());

        ProductPrice product = found.orElseThrow(
            () -> new ProductNotFoundException(request.sku())
        );

        if (!product.currency().equals(request.currency())) {
            throw new CurrencyMismatchException(request.sku());
        }

        BigDecimal total = product.unitPrice().multiply(
            BigDecimal.valueOf(request.quantity())
        );

        return new Quote(
            product.sku(),
            total,
            product.currency(),
            clock.instant()
        );
    }
}
~~~

Notice: `QuoteService` uses a real `Optional` to represent presence/absence of a price. It uses a real `BigDecimal` to multiply money and a real `Currency` to check currency matching. Only `PriceCatalog` is mocked because it represents an external data source.

~~~mermaid
flowchart LR
    T["JUnit test"] --> S["Real QuoteService"]
    S --> C["Mock PriceCatalog"]
    C --> O["Real Optional"]
    O --> P["Real ProductPrice"]
    S --> B["Real BigDecimal"]
    S --> M["Real Currency"]
    S --> K["Real Clock.fixed"]
    S --> Q["Real Quote"]
    T --> A["Assert Quote and verify Catalog"]
~~~

## 6. Success Test: Mock Only the Catalog, Keep Value Objects Real

~~~java
package example.pricing;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Currency;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock PriceCatalog catalog;

    private final Instant fixedInstant =
        Instant.parse("2026-06-01T10:15:30Z");

    private final Clock fixedClock =
        Clock.fixed(fixedInstant, ZoneOffset.UTC);

    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(catalog, fixedClock);
    }

    @Test
    void calculatesQuoteUsingRealJdkValues() {
        Currency usd = Currency.getInstance("USD");
        ProductPrice price = new ProductPrice(
            "SKU-BOOK",
            new BigDecimal("12.50"),
            usd
        );

        when(catalog.find("SKU-BOOK"))
            .thenReturn(Optional.of(price));

        QuoteRequest request = new QuoteRequest(
            "SKU-BOOK", 3, usd
        );

        Quote actual = service.quote(request);

        Quote expected = new Quote(
            "SKU-BOOK",
            new BigDecimal("37.50"),
            usd,
            fixedInstant
        );

        assertEquals(expected, actual);
        verify(catalog).find("SKU-BOOK");
    }
}
~~~

The result is computed by real `BigDecimal` math: `12.50 × 3 = 37.50`. The test does not stub `multiply(...)`, `Currency.equals(...)`, `Optional.orElseThrow(...)`, or `Clock.instant()`.

Because `Quote` is a record, `assertEquals(expected, actual)` compares components using `equals()`. `BigDecimal.equals()` accounts for scale; here both expected and actual have scale 2 (`37.50`), so equality succeeds.

**A good test does not mock every value just to micromanage every line of code.** We simply stub the catalog to return a real `Optional` holding a real `ProductPrice`; the price calculation runs normally.

## 7. `Optional`: Use `of` and `empty` Instead of Mocking the Container

`Optional<T>` represents the presence or absence of a value. Construct it directly:

~~~java
Optional<ProductPrice> found =
    Optional.of(new ProductPrice(
        "SKU-BOOK",
        new BigDecimal("12.50"),
        Currency.getInstance("USD")
    ));

Optional<ProductPrice> missing = Optional.empty();
~~~

Stubbing both branches:

~~~java
when(catalog.find("SKU-BOOK"))
    .thenReturn(Optional.of(price));

when(catalog.find("SKU-MISSING"))
    .thenReturn(Optional.empty());
~~~

Testing the missing-product branch:

~~~java
@Test
void missingProductUsesRealEmptyOptional() {
    when(catalog.find("SKU-MISSING"))
        .thenReturn(Optional.empty());

    ProductNotFoundException thrown = assertThrows(
        ProductNotFoundException.class,
        () -> service.quote(new QuoteRequest(
            "SKU-MISSING",
            1,
            Currency.getInstance("USD")
        ))
    );

    assertEquals("Product not found: SKU-MISSING", thrown.getMessage());
    verify(catalog).find("SKU-MISSING");
}
~~~

This snippet lives inside `QuoteServiceTest` from Section 6. `Optional.empty()` preserves proper container semantics. Mocking `Optional` forces the test to stub `isPresent()`, `isEmpty()`, `get()`, or `orElseThrow()` according to current code structure; refactoring from `orElseThrow` to `map/orElse` can break the setup.

**Rule:** mock `PriceCatalog`, not the `Optional<ProductPrice>` returned by the catalog.

## 8. `BigDecimal`: Numeric Value and Scale Are Two Distinct Concerns

`BigDecimal` is a value type with special equality rules:

~~~java
BigDecimal oneDecimal = new BigDecimal("10.0");
BigDecimal twoDecimals = new BigDecimal("10.00");

assertNotEquals(oneDecimal, twoDecimals);
assertEquals(0, oneDecimal.compareTo(twoDecimals));
~~~

- `equals()` requires both numeric value and matching scale.
- `compareTo()` compares numeric value; the two numbers above return 0 despite differing scales.

Therefore, when testing monetary amounts:

- If domain rules require a fixed scale (e.g., always storing two decimal places), use `equals()` and fixtures with the exact scale.
- If requirements care only about numeric value, use `compareTo(...) == 0` or an assertion helper expressing that intent clearly.
- Do not switch every assertion blindly to `compareTo`, because scale/precision can belong to a serialization or accounting contract.

Assertion comparing numeric value only:

~~~java
assertEquals(
    0,
    actual.total().compareTo(new BigDecimal("37.5"))
);
~~~

Assertion requiring a two-decimal-place representation:

~~~java
assertEquals(new BigDecimal("37.50"), actual.total());
assertEquals(2, actual.total().scale());
~~~

**Do not mock `BigDecimal` to bypass scale differences.** Determine the right currency semantics and test with real `BigDecimal` instances.

## 9. `Currency`, `Instant`, `LocalDate`, and `UUID`: Creating Deterministic Values

These JDK types have clear factory APIs for creating values:

~~~java
Currency vnd = Currency.getInstance("VND");

Instant createdAt =
    Instant.parse("2026-06-01T10:15:30Z");

java.time.LocalDate dueDate =
    java.time.LocalDate.of(2026, 6, 15);

java.util.UUID orderId =
    java.util.UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
    );
~~~

There is no need to mock `Currency`, `Instant`, `LocalDate`, or `UUID` just to assert them. Constructing fixed values makes tests readable and reproducible.

If UUIDs are generated inside a service and tests must control the **ID generation source**, inject an abstraction like `OrderIdGenerator` or stub the generator collaborator—still returning a real `UUID` value:

~~~java
interface OrderIdGenerator {
    UUID next();
}

@Mock OrderIdGenerator idGenerator;

when(idGenerator.next())
    .thenReturn(UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
    ));
~~~

Mock the generator because it is a behavioral dependency; the returned UUID is a real value.

## 10. `Clock`: A Behavioral JDK Type Where a Fixed Clock Fits Best

Not every JDK type is a value object. `Clock` is a behavioral time source. Calling `Instant.now()` directly ties tests to the system clock and undermines reproducibility. Injecting `Clock` lets you pass the real `Clock.fixed(...)` implementation:

~~~java
Instant fixed = Instant.parse("2026-06-01T10:15:30Z");
Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);

assertEquals(fixed, clock.instant());
~~~

This provides deterministic time without mocking `Instant` or `Clock`.

To advance time, the JDK offers `Clock.offset(...)`:

~~~java
Clock later = Clock.offset(
    Clock.fixed(fixed, ZoneOffset.UTC),
    Duration.ofMinutes(30)
);

assertEquals(
    fixed.plus(Duration.ofMinutes(30)),
    later.instant()
);
~~~

Using `Clock.fixed` for date/time tests is concise, clear, and preserves full time-API behavior. Mocking `Clock` may help in rare cases, yet is usually unnecessary.

**Do not** try to stub `LocalDate.now()` or `Instant.now()` as if they were instance collaborators. Inject `Clock` via constructor, or wrap the time source in an abstraction if the existing architecture demands it.

## 11. Collections: Use Real `List`, `Set`, and `Map`

Collections are data containers with well-defined JDK behavior. Instantiate them for real:

~~~java
List<String> skus = List.of("BOOK-1", "PEN-1");

Set<String> uniqueSkus = Set.of("BOOK-1", "PEN-1");

Map<String, Integer> quantityBySku =
    Map.of("BOOK-1", 2, "PEN-1", 1);
~~~

When a test needs mutable collections:

~~~java
List<String> mutableSkus =
    new ArrayList<>(List.of("BOOK-1", "PEN-1"));

mutableSkus.add("BAG-1");
assertEquals(3, mutableSkus.size());
~~~

A mocked `List` lacks coherent collection semantics. You can stub `size()` or `get(0)`, yet iteration, `contains`, `stream`, `isEmpty`, and mutation will not behave consistently together. Whenever code under test processes lists, pass real `List.of(...)` or `ArrayList`.

### Collection Equality and Ordering

- `List.equals()` compares elements **in order**.
- `Set` represents membership/uniqueness; do not rely on iteration order unless guaranteed by implementation/contract.
- `Map.equals()` compares key-value mappings regardless of iteration order.
- If ordering is part of the API output, assert a `List` in exact order.
- If only value membership matters, choose a set/multiset comparison; do not convert lists to sets if duplicates are significant.

### Immutable vs. Mutable Collections

`List.of(...)`, `Set.of(...)`, and `Map.of(...)` fit read-only fixtures. They reject additions or removals by throwing `UnsupportedOperationException`.

If production code mutates a collection, supply `new ArrayList<>(...)`, `new HashMap<>(...)`, or the appropriate implementation. Choose based on what real code requires instead of mocking collections to avoid constructing data.

## 12. `URI`, `Path`, and Resource-Related JDK Types

`URI` and `Path` can usually be constructed for real to check identifier data:

~~~java
java.net.URI endpoint =
    java.net.URI.create("https://api.example.test/orders/42");

java.nio.file.Path report =
    java.nio.file.Path.of("reports", "daily.csv");
~~~

Still, distinguish **an object describing a resource** from **accessing the resource**:

- `Path.of(...)` builds a path value; it does not prove a file exists.
- `Files.readString(path)` performs real I/O.
- When testing URL/path construction logic, construct real `URI`/`Path`.
- When testing an adapter reading/writing files, use a temporary directory (such as JUnit's `@TempDir`) to exercise real filesystem behavior safely within test scope.
- When working with virtual filesystems or remote storage, consider an abstraction for file operations and fake/adapter tests.

Do not mock a `Path` just to compare paths, and do not assume a real `Path` implies real file access occurred.

### Example Test With a Temporary Directory

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportWriterTest {
    @TempDir
    Path tempDir;

    @Test
    void writesReportToRealTemporaryDirectory() throws Exception {
        Path report = tempDir.resolve("daily.csv");

        Files.writeString(report, "sku,quantity\nBOOK-1,2\n");

        assertTrue(Files.exists(report));
        assertEquals(
            "sku,quantity\nBOOK-1,2\n",
            Files.readString(report)
        );
    }
}
~~~

This is an isolated real-filesystem test using a temporary directory, not a pure unit test of the quote service. It illustrates that using a real resource in an isolated scope is sometimes simpler than mocking file APIs.

## 13. When Is a JDK Type a Dependency That Should Be Mocked or Wrapped?

Do not apply a blanket rule like "never mock anything in the JDK." Certain JDK types represent **behavior or resources**, not pure data.

| Type | Role | Usually Appropriate Approach |
| --- | --- | --- |
| `Clock` | Time provider | Prefer `Clock.fixed`/`Clock.offset`; inject via constructor |
| `HttpClient` | Sends HTTP requests, performs I/O | Wrap in an application port or use a test server / adapter test |
| `Executor` | Schedules/runs tasks | Use a deterministic executor in unit tests or an appropriate abstraction |
| `InputStream` / `Reader` | Reads data, stateful with lifecycle | Use real streams/strings for parsers; mock when testing special read errors/streams |
| `FileSystem` | Storage resource | Use temporary filesystem / fake / adapter tests as needed |
| `RandomGenerator` | Generates random numbers | Use a fixed seed or inject a controlled abstraction |
| `Optional<T>` | Value container | Create real `Optional.of/empty` |
| `BigDecimal` | Numeric value | Construct real values, run real arithmetic |
| `List<T>` | Data collection | Create real lists |
| `URI`, `UUID`, `Currency` | Value-like JDK objects | Real JDK factories |

For instance, `HttpClient` differs from `URI`: `URI` describes an address, while `HttpClient` executes network requests. A test can instantiate real `URI`s while mocking an `OrderApi` port to isolate networking.

**Prefer wrapping JDK services behind an application-owned interface** if mocking the JDK API directly makes tests awkward. Your interface expresses the exact contract needed and keeps business logic decoupled from library specifics.

## 14. Mockito Still Accepts Real Value Objects in Stubbing and Verification

One reason newcomers mock value objects is thinking arguments to `when` or `verify` must also be mocks. That is false.

~~~java
Currency usd = Currency.getInstance("USD");
ProductPrice expectedPrice = new ProductPrice(
    "SKU-BOOK",
    new BigDecimal("12.50"),
    usd
);

when(catalog.find("SKU-BOOK"))
    .thenReturn(Optional.of(expectedPrice));

verify(catalog).find("SKU-BOOK");
~~~

In this example:

- `catalog` is a mock.
- `"SKU-BOOK"` is a real `String`.
- `ProductPrice` is a real record.
- `BigDecimal` and `Currency` are real JDK objects.
- `Optional` is a real container.

Mockito uses these real arguments to match via standard equality. `eq(...)` is unnecessary when every argument in an invocation is a literal or value object with no other matchers.

If any parameter uses a matcher, all remaining parameters in the same invocation must also use matchers:

~~~java
verify(catalog).find(eq("SKU-BOOK"));
~~~

Here there is only one parameter, so this syntax is valid. For multi-parameter methods, wrap exact values in `eq(value)` when another parameter uses `any(...)`, `argThat(...)`, or `capture()`.

### `same()` Is Not the Default for Value Objects

`same(expected)` checks **same instance identity**. Value objects normally require value equality:

~~~java
interface PriceSink {
    void accept(ProductPrice price);
}

PriceSink priceSink = mock(PriceSink.class);
ProductPrice expected = new ProductPrice(
    "SKU-BOOK",
    new BigDecimal("12.50"),
    Currency.getInstance("USD")
);

// Assume the real service passed a newly constructed yet equivalent ProductPrice.
verify(priceSink).accept(expected); // Value-semantics equality.
~~~

Use `same(...)` only when identity itself belongs to the contract, such as preserving a specific handle or a mutable object with a distinct lifecycle. For records and immutable value objects, value comparison is usually right.

## 15. When Using `ArgumentCaptor`, Capture Real DTOs

Sometimes a service creates an object and passes it to a collaborator, making `ArgumentCaptor` useful. Even then, **the captured object remains a real object**, with no need to mock its internal fields.

Example:

~~~java
import java.math.BigDecimal;
import java.util.Currency;

import org.mockito.ArgumentCaptor;

import static org.mockito.Mockito.*;

record PriceNotice(
    String sku,
    BigDecimal total,
    Currency currency
) {}

interface PriceNoticeSender {
    void send(PriceNotice notice);
}
~~~

After running the real service, capture the payload:

~~~java
PriceNoticeSender sender = mock(PriceNoticeSender.class);

// Assume the real service was injected with sender and already executed Act.
ArgumentCaptor<PriceNotice> captor =
    ArgumentCaptor.forClass(PriceNotice.class);

verify(sender).send(captor.capture());

PriceNotice sent = captor.getValue();
assertEquals("SKU-BOOK", sent.sku());
assertEquals(new BigDecimal("37.50"), sent.total());
assertEquals(Currency.getInstance("USD"), sent.currency());
~~~

`PriceNotice`, `BigDecimal`, and `Currency` are all real values. The captor simply retrieves the **argument passed into the mock sender**.

If the entire expected payload is known and the record has solid equality, pass it directly:

~~~java
verify(sender).send(new PriceNotice(
    "SKU-BOOK",
    new BigDecimal("37.50"),
    Currency.getInstance("USD")
));
~~~

You do not have to use a captor for every DTO. Pick whichever form is shortest and clearest for the contract.

## 16. Anti-Patterns to Avoid

| Anti-Pattern | Why It Is Problematic | Alternative |
| --- | --- | --- |
| Mocking `BigDecimal` and stubbing multiplication | Does not test real arithmetic | Instantiate `new BigDecimal(...)` |
| Mocking `Optional` | Loses container semantics; setup mirrors call style | `Optional.of(...)` / `Optional.empty()` |
| Mocking `List` just to hold fixtures | Iteration, mutation, and equality no longer act like a real collection | `List.of(...)` / `ArrayList` |
| Mocking `Currency`, `Instant`, `UUID` | JDK types already have deterministic factories | `getInstance`, `parse`, `fromString` |
| Using `same(expectedValue)` on records | Enforces unnecessary instance identity | Value-based equality |
| Mocking an entire DTO and stubbing every getter | Duplicates object structure and masks mapping bugs | Real DTO/record |
| Stubbing every operation on a value object | Turns the test into a mirror of the implementation | Execute real operations |
| Calling `Instant.now()` directly in tests with fixed expectations | Depends on system clock and execution time | `Clock.fixed(...)` |
| Mocking `Path` to check path strings | Does not verify `Path` semantics | `Path.of(...)`/`resolve(...)` |
| Sharing mutable fixture objects across tests | State leaks, order-dependent tests | Fresh fixtures per test |
| Only comparing three payloads against one another | All three could be equally wrong | Add independent expected values derived from inputs |

### Anti-Pattern: Mocking a DTO to Test Mapping

~~~java
// Avoid: DTOs exist to carry data.
ProductPrice price = mock(ProductPrice.class);
when(price.sku()).thenReturn("SKU-BOOK");
when(price.unitPrice()).thenReturn(new BigDecimal("12.50"));
when(price.currency()).thenReturn(Currency.getInstance("USD"));
~~~

This turns a record/value object into a mock with three stubs. Use its constructor:

~~~java
ProductPrice price = new ProductPrice(
    "SKU-BOOK",
    new BigDecimal("12.50"),
    Currency.getInstance("USD")
);
~~~

To test mapping from an entity to a DTO, instantiate both the real entity and real DTO and assert their fields. Mock only ports with external behavior.

## 17. When Do You Need a Fake or Integration Test Instead of Simple Real Objects?

Using real objects alone is not always enough. Match test level to responsibility:

- **Pure value objects:** instantiate for real and verify invariants/operations with unit tests.
- **Small stateful dependencies:** mock with a concise `Answer` or build an in-memory fake.
- **Database/HTTP/file adapters:** unit-test orchestration against mocked ports; integration-test adapters against real or test resources.
- **Time:** `Clock.fixed` for time logic; separate integration tests if verifying real scheduler execution.
- **Serialization:** instantiate real objects and serialize with the real mapper in dedicated tests; never mock `String` or JSON `Map`s to fake output.
- **Concurrency/transactions:** require tests with concurrency and real infrastructure; mocking value objects proves nothing about atomicity.

A fake fits well when multiple operations interact over shared state. For example, `InMemoryPriceCatalog` can store prices in a real `Map<String, ProductPrice>`. When a test merely needs the catalog to return one fixed price, mocking `PriceCatalog` with `Optional.of(price)` is usually shorter.

## 18. Commonly Confused Cases and How to Choose

| Case | Do This | Avoid |
| --- | --- | --- |
| Monetary price in input | `new BigDecimal("19.95")` | Mocking `BigDecimal` |
| Missing product lookup | Stub catalog to return `Optional.empty()` | Mocking `Optional` and stubbing `isEmpty()` |
| List of order line items | `List.of(line1, line2)` | Mocking `List` |
| Deterministic date/time | `Clock.fixed(...)` and real `Instant` | Relying on `Instant.now()` |
| Fixed ID in fixture | `UUID.fromString(...)` | Mocking `UUID` |
| Currency validation | `Currency.getInstance(...)` | Mocking `Currency` |
| Making HTTP calls | Mock an application port or use a test server | Mocking `URI` |
| Reading/writing files | Real `Path` and a temporary directory | Mocking `Path` to fake file existence |
| Testing event payloads | Real record + captor or `eq(expected)` | Mocking individual event getters |
| Checking resource identity | Use `same` if the contract specifies it | Using `same` merely out of convenience |

## 19. Practice Exercises

**Exercise A — Choosing real objects:** Create a `ProductPrice` fixture for SKU `SKU-PEN`, price `2.75` USD. List which components should be real objects and which should be mocked when testing `QuoteService`.

**Exercise B — `Optional`:** Stub `PriceCatalog.find(...)` for both found and missing cases using `Optional.of(...)` and `Optional.empty()`. Why does mocking `Optional` bring no benefit?

**Exercise C — `BigDecimal`:** Compare `new BigDecimal("10.0")` and `new BigDecimal("10.00")` with `equals()` and `compareTo()`. When the contract requires scale 2, which assertion fits?

**Exercise D — Time:** Construct `Clock.fixed` at `2026-06-01T10:15:30Z`. Use it to assert `Quote.createdAt`. Why should you avoid calling `Instant.now()` inside expected values?

**Exercise E — Collections:** Create two `List<OrderLine>` instances with the same elements in different orders. Predict their `equals()` result. If the API requires order, how should the test assert it?

**Exercise F — Mock or real:** A service invokes `HttpClient.send(...)` and processes the response. Distinguish `URI` (address value) from `HttpClient` (I/O dependency). Propose an application port for testing the service.

**Exercise G — Captor:** A service builds a `PriceNotice` and sends it via `PriceNoticeSender`. Write an `ArgumentCaptor<PriceNotice>` and assert SKU, amount, and currency. Why is mocking the inner `BigDecimal` unnecessary?

**Exercise H — `same` vs. `equals`:** A service constructs a new `ProductPrice` record with the same components as a fixture. Should you verify with value equality or `same`? Explain the difference.

**Exercise I — `Path` and real files:** Write a test using `@TempDir`, `Path.resolve`, and `Files.writeString` to create a file. Which part tests path logic and which part verifies real I/O?

**Exercise J — Test design:** A teammate mocked `BigDecimal`, `Currency`, `Optional`, and `List`, writing dozens of method stubs. Propose replacing them with real objects while keeping mocks only on collaborators that need isolation.

### Answer Hints

| Exercise | Key Takeaway |
| --- | --- |
| A | Real `ProductPrice`, `BigDecimal`, `Currency`; mock `PriceCatalog` |
| B | Real `Optional.of(price)` and `Optional.empty()`; mock catalog because it is the query port |
| C | `equals()` is false across scales; `compareTo()` is 0; assert scale 2 if scale is contractual |
| D | `Clock.fixed(instant, ZoneOffset.UTC)`; expected value stays deterministic across runs |
| E | `List.equals()` is order-sensitive; assert against an ordered expected list if order is contractual |
| F | `URI` is data; `HttpClient` performs I/O and can be wrapped behind an `OrderApi`/`HttpTransport` port |
| G | Capture the real DTO; real `BigDecimal` already has defined math and equality |
| H | Equality by record components; `same` only for identical instance identity |
| I | Real `Path`/`Files` in a temporary directory; this is an isolated-scope I/O test |
| J | Build real values/collections; mock `PriceCatalog`, API ports, or collaborators with side effects |

## 20. Pre-Test Checklist Before Writing a Mockito Test

- [ ] I have classified whether each object is a **value** or a **behavioral dependency**.
- [ ] I use real objects for `String`, `BigDecimal`, `Currency`, `Instant`, `Optional`, collections, and domain value objects.
- [ ] I do not mock value objects merely to control operations the JDK already provides.
- [ ] I use mocks at I/O boundaries or for collaborators needing isolation.
- [ ] For time, I consider injecting `Clock` and passing `Clock.fixed`.
- [ ] I understand `BigDecimal.equals()` and `compareTo()` have different semantics.
- [ ] Collection fixtures match the ordering/membership semantics required by the contract.
- [ ] I do not confuse `Path` (path descriptor) with a file actually existing on disk.
- [ ] I use real `Optional.of/empty` to represent present/absent results.
- [ ] I use value equality for records/value objects and reserve `same` for contractual identity.
- [ ] When capturing DTOs, I capture real objects and assert needed business fields.
- [ ] Each test uses independent fixtures, avoiding shared mutable state.
- [ ] Tests do not stub every method of a data type merely to mirror implementation.
- [ ] I pick fakes or integration tests when dependencies have complex state or I/O.
- [ ] Tests protect the public contract and stay resilient when implementations refactor.

### References

- [Java SE 17 — BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html)
- [Java SE 17 — Optional](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Optional.html)
- [Java SE 17 — Currency](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Currency.html)
- [Java SE 17 — Clock](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html)
- [Java SE 17 — Collection](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collection.html)
- [Mockito — stubbing, verification and mock maker](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)

---

**Remember:** Mocks isolate **dependency behavior**, not replace data values that already have reliable implementations. Instantiate real `BigDecimal`, `Currency`, `Optional`, collections, `Instant`, and value objects; use `Clock.fixed` when deterministic time is needed; mock `PriceCatalog`, gateways, or I/O ports. Your tests will be simpler, honor Java semantics, and stay far less coupled to implementation details.
