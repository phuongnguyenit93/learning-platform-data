# Default Behavior with Collections, Optional, and Supported Types

When creating a mock with Mockito, we do not have to stub every method before using it. If a method is called without a matching stubbing, Mockito uses a **default answer** to determine the return value. Under the standard configuration (`RETURNS_DEFAULTS`), the result is not simply `null`: many types have appropriate empty values, such as `List`, `Map`, `Optional`, or `Stream`.

This behavior makes mocks convenient to use, yet it introduces a trap: **a test for the "no data" case can pass green without ever describing the scenario via stubbing**. Therefore, it is necessary to distinguish the tool's default values from the responses the business logic genuinely expects from a dependency.

In the *Default Behavior* chapter of the Mockito module, this lesson focuses on supported value types, verifying behavior with JUnit 5, the limitations of default answers, and deciding when to stub explicitly.

## 1. Learning objectives

After this lesson, you can:

1. Explain how the default answer works when calling an unstubbed method on a mock.
2. Recognize default return values for primitives, wrappers, common collections, `Optional`, `Stream`, and ordinary objects.
3. Distinguish `Optional.empty()`, empty collections, and `null` in Java tests.
4. Write Mockito unit tests covering branches with data, missing data, and dependency errors.
5. Spot "accidentally green" tests caused by default values; know when to use `when(...).thenReturn(...)`, `thenThrow(...)`, and `verify(...)`.
6. Understand why changing the default answer, deep stubs, or smart nulls cannot replace testable dependency design.

## 2. What is a default answer?

Mockito creates a mock with `mock(Type.class)` or `@Mock`. When code invokes a method on a mock:

1. If there is a stubbing **matching the method and arguments**, Mockito returns the configured value or throws the configured exception.
2. If there is no matching stubbing, Mockito delegates the invocation to the mock's **default answer**.
3. The invocation is recorded so `verify(...)` can be used when interaction checking is needed.

```mermaid
flowchart TD
    A["Real service calls a method on the mock"] --> B{"Is there a matching stubbing?"}
    B -- "Yes" --> C["Return value / throw exception per stub"]
    B -- "No" --> D["Invoke the mock's default answer"]
    D --> E["Primitive: 0 / false ..."]
    D --> F["Collection / Optional / Stream: empty"]
    D --> G["Regular object: null"]
    C --> H["Service continues processing"]
    E --> H
    F --> H
    G --> H
```

`RETURNS_DEFAULTS` is Mockito's commonly used default answer. It can be specified explicitly:

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

ProductCatalog catalog = mock(ProductCatalog.class, Answers.RETURNS_DEFAULTS);
```

With `@Mock`:

```java
@Mock(answer = Answers.RETURNS_DEFAULTS)
ProductCatalog catalog;
```

In standard practice, `@Mock ProductCatalog catalog;` alone is sufficient. The examples below assume the **standard default answer** of modern Mockito, without a custom project-wide Answer configuration.

## 3. Lookup table of default values for common types

| Declared return type of method | When **unstubbed** with standard default answer | Thing to remember |
| --- | --- | --- |
| `boolean` | `false` | Can inadvertently send the service down the "feature disabled" branch |
| `int`, `long`, `double`, and other numeric primitives | `0` or type-appropriate zero value | Does not prove the real value from the dependency is 0 |
| `char` | `'\u0000'` (NUL character) | Rarely used directly in business assertions |
| Numeric/boolean wrappers such as `Integer`, `Long`, `Boolean` | Corresponding `0` or `false` value | Do not assume wrappers always return `null` |
| `List<T>` | Empty collection | Must not be assumed to be a specific implementation or mutable |
| `Set<T>` | Empty collection | Suitable for loop processing over an empty set |
| `Map<K,V>` | Empty map | `get(key)` on an empty map still returns `null` |
| Other common collections supported by Mockito | Usually an empty collection | Check the concrete type when using specialized APIs |
| `Optional<T>` | `Optional.empty()` | Not the same as `null`; `get()` throws `NoSuchElementException` |
| `OptionalInt`, `OptionalLong`, `OptionalDouble` | Empty primitive Optional | Check with `isPresent()` |
| `Stream<T>` | Empty stream | `count()` yields 0 |
| `IntStream`, `LongStream`, `DoubleStream` | Empty primitive stream | Each stream can only be consumed once |
| `Duration`, `Period` | Corresponding zero value in Mockito versions supporting Java Time | Not `null` or "current time" |
| `String` or ordinary DTO/domain objects | Normally `null` | May cause `NullPointerException` if code accesses it immediately |
| `void` | Executes no real logic by default | Mockito still records the call for `verify` |

The entries in this table represent typical behaviors of `ReturnsEmptyValues` in Mockito; do not apply this table blindly to **every** interface or class extending `Collection`/`Stream`, or arbitrary library types. Default answers can be overridden via custom configuration or vary by version. When a result is an important part of the contract, **stub explicitly** so the test states its intent.

### Key distinction: "empty" and "no object" are not synonymous

```java
List<String> list = List.of();                   // Empty List
Optional<String> found = Optional.empty();      // Optional without a value
String name = null;                             // No String reference
```

These three results lead to three different ways of handling them. An empty `List` still allows `size()` or `stream()`. An empty `Optional` still allows `isEmpty()` or `orElse(...)`. With `name == null`, calling `name.trim()` throws `NullPointerException`.

## 4. Java/JUnit 5 example: observing an unstubbed mock

Suppose the following interfaces and records belong to a catalog management application:

```java
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Stream;

record Product(String sku, String title, boolean active) {}
record CustomerProfile(String id, String displayName) {}

interface ProductCatalog {
    List<Product> featured();
    Optional<Product> findBySku(String sku);
    Map<String, Integer> stockBySku();
    Stream<Product> streamProducts();
    CustomerProfile loadProfile(String customerId);
    boolean maintenanceMode();
    int retryLimit();
}
```

The following test **intentionally omits stubbing** to illustrate values produced by the default answer:

```java
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;

class ProductCatalogDefaultsTest {
    @Test
    void giaTriMacDinhKhiChuaStub() {
        ProductCatalog catalog = Mockito.mock(ProductCatalog.class);

        assertTrue(catalog.featured().isEmpty());
        assertEquals(Optional.empty(), catalog.findBySku("P-404"));
        assertTrue(catalog.stockBySku().isEmpty());
        assertEquals(0L, catalog.streamProducts().count());

        assertNull(catalog.loadProfile("C-1"));
        assertFalse(catalog.maintenanceMode());
        assertEquals(0, catalog.retryLimit());
    }
}
```

The test above verifies **Mockito behavior**, not that a real-world repository/database is empty. This distinction is critical: leaving `findBySku("P-404")` unstubbed **does not mean** the system queried and truly failed to find the product.

If you need to verify an invocation occurred, Mockito still retains interaction history for `verify(catalog).findBySku("P-404")`. Default values and invocation recording are two independent mechanisms.

## 5. Why can a default empty collection mask test bugs?

Consider the following service:

```java
import java.util.List;

final class FeaturedProductService {
    private final ProductCatalog catalog;

    FeaturedProductService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    List<String> featuredTitles() {
        return catalog.featured().stream()
                .map(Product::title)
                .toList();
    }
}
```

A hastily written test:

```java
@Test
void khongCoSanPhamNoiBat() {
    ProductCatalog catalog = mock(ProductCatalog.class);
    FeaturedProductService service = new FeaturedProductService(catalog);

    assertEquals(List.of(), service.featuredTitles());
}
```

The test passes green because `catalog.featured()` **returns an empty List by default**. However, the scenario "the store genuinely has no featured products" is not expressed in the setup. If later the service calls the wrong list source and that wrong source also defaults to empty, the test can still pass.

Explicitly state the expected data on the empty branch and always include a test for the **non-empty data branch**:

```java
@Test
void khongCoSanPhamNoiBatDuocMoTaTuongMinh() {
    ProductCatalog catalog = mock(ProductCatalog.class);
    when(catalog.featured()).thenReturn(List.of());
    FeaturedProductService service = new FeaturedProductService(catalog);

    assertEquals(List.of(), service.featuredTitles());
}

@Test
void traVeDungTenSanPhamNoiBat() {
    ProductCatalog catalog = mock(ProductCatalog.class);
    when(catalog.featured()).thenReturn(List.of(
            new Product("P-1", "Java Testing", true),
            new Product("P-2", "Mockito Basics", true)
    ));
    FeaturedProductService service = new FeaturedProductService(catalog);

    assertEquals(
            List.of("Java Testing", "Mockito Basics"),
            service.featuredTitles()
    );
}
```

In the code above, the required static imports are:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
```

**Note:** Merely adding `thenReturn(List.of())` is still not enough to prevent all false positives; the populated-data branch is what protects the transformation and title-mapping logic. If accessing the `featured()` source is itself a contract that must be preserved, you can add `verify(catalog).featured()`. Do not verify every getter just to inflate assertion counts.

### Are empty collections from Mockito mutable?

You should not rely on a specific collection implementation or assume elements can be added. If business code requires a **mutable** collection, stub an appropriate value:

```java
when(catalog.featured()).thenReturn(
        new java.util.ArrayList<>(List.of(
                new Product("P-1", "Java Testing", true)
        ))
);
```

Even better, many services should avoid mutating collections returned by repositories directly. When transformation is needed, create a new result (e.g., `stream().map(...).toList()`) to limit side effects and unnecessary assumptions.

## 6. Optional.empty(): safe for the Optional API, yet easily masks an uncontrolled branch

For a method returning `Optional<Product>`, an unstubbed invocation normally returns `Optional.empty()`:

```java
Optional<Product> value = catalog.findBySku("P-9");
// On a default mock: value.isEmpty() == true
```

This is better than an unexpected `null` when the service uses `isPresent()` or `orElse(...)`. Yet the test can enter the "not found" branch due to mock behavior rather than an intentionally set-up scenario.

Service example:

```java
final class ProductLabelService {
    private final ProductCatalog catalog;

    ProductLabelService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    String labelOf(String sku) {
        return catalog.findBySku(sku)
                .map(Product::title)
                .orElse("Không tìm thấy");
    }
}
```

Two tests should express both branches:

```java
@ExtendWith(MockitoExtension.class)
class ProductLabelServiceTest {
    @Mock ProductCatalog catalog;
    ProductLabelService service;

    @BeforeEach
    void setUp() {
        service = new ProductLabelService(catalog);
    }

    @Test
    void coSanPhamThiLayTen() {
        when(catalog.findBySku("P-1"))
                .thenReturn(Optional.of(
                        new Product("P-1", "JUnit 5", true)));

        assertEquals("JUnit 5", service.labelOf("P-1"));
    }

    @Test
    void khongTimThayThiTraNhanMacDinh() {
        when(catalog.findBySku("P-404"))
                .thenReturn(Optional.empty());

        assertEquals("Không tìm thấy", service.labelOf("P-404"));
    }
}
```

Imports used in the example:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;
```

If the service calls `catalog.findBySku(sku).get()` immediately, `Optional.empty().get()` throws `NoSuchElementException`. This is **not** a mock null error. A more maintainable approach is usually `orElse(...)`, `orElseThrow(...)` with a meaningful business exception, or an appropriate `map(...)`.

`OptionalInt`, `OptionalLong`, and `OptionalDouble` also have corresponding empty values in the standard default configuration; they are not a "found" `0`. Use `isPresent()` to distinguish the two states.

## 7. Empty Streams and the multiple-consumption trap

Mockito can return `Stream.empty()` for an unstubbed method whose return type is `Stream<T>`. Example:

```java
ProductCatalog catalog = mock(ProductCatalog.class);
long count = catalog.streamProducts().count();  // 0
```

For scenarios with data, explicitly stub the stream:

```java
when(catalog.streamProducts()).thenReturn(
        java.util.stream.Stream.of(
                new Product("P-1", "JUnit", true),
                new Product("P-2", "Mockito", false)
        )
);
```

**A Stream can only be consumed once.** If the service needs to call `streamProducts()` multiple times within the same scenario, do not return **the same** already-consumed `Stream` instance:

```java
// Risk of failure when the service calls streamProducts() a second time:
Stream<Product> oneStream = Stream.of(new Product("P-1", "JUnit", true));
when(catalog.streamProducts()).thenReturn(oneStream);
```

If you truly need to return a fresh stream on every invocation:

```java
when(catalog.streamProducts()).thenAnswer(invocation ->
        Stream.of(new Product("P-1", "JUnit", true))
);
```

This section requires importing `java.util.stream.Stream`. `thenAnswer(...)` creates a new `Stream` instance each time the mock is called. However, if business logic frequently needs to traverse the data again, consider a contract returning `List<T>` or a source capable of producing new streams, rather than designing the service to consume the same stream repeatedly.

## 8. For DTOs, String, and unsupported types, do not assume "empty"

Many developers mistakenly deduce: "Since Mockito returns empty collections, every object returns an empty object." That is **incorrect**.

```java
ProductCatalog catalog = mock(ProductCatalog.class);
CustomerProfile profile = catalog.loadProfile("C-9");
// With the standard default answer, profile == null.
```

If the service writes:

```java
String title = catalog.loadProfile("C-9").displayName();
```

the call above can throw `NullPointerException` because `loadProfile(...)` is unstubbed. In that case, the error lies in test setup or how the service handles the result, and does not prove real dependency behavior.

To simulate valid data:

```java
when(catalog.loadProfile("C-9"))
        .thenReturn(new CustomerProfile("C-9", "Lan"));
```

To simulate "not found," clarify the **real contract of the interface**: if the API permits `null`, stub `null` and test how it is handled; if the API uses `Optional<CustomerProfile>`, update the interface and use `Optional.empty()`. Do not let Mockito dictate the data contract in place of your application's design.

Types such as `CompletableFuture<T>` or library-specific containers do not necessarily have a corresponding "empty answer." Do not assume Mockito will synthesize a completed future or a valid domain object. If a dependency returns an asynchronous result, stub a concrete value:

```java
// Example when an interface declares CompletableFuture<CustomerProfile> fetch(String id):
when(client.fetch("C-9")).thenReturn(
        java.util.concurrent.CompletableFuture.completedFuture(
                new CustomerProfile("C-9", "Lan")
        )
);
```

The snippet above illustrates a hypothetical `client` interface, separate from `ProductCatalog` in earlier examples.

## 9. Default values can cause business branches to be tested incorrectly

Look at this service:

```java
final class CheckoutPolicy {
    private final ProductCatalog catalog;

    CheckoutPolicy(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    boolean canCheckout() {
        return !catalog.maintenanceMode();
    }
}
```

If the `ProductCatalog` mock is unstubbed, `maintenanceMode()` returns `false`. A test asserting `canCheckout() == true` can pass even though **it does not prove** the service handles maintenance mode properly.

Both branches need explicit data:

```java
@Test
void choPhepThanhToanKhiKhongBaoTri() {
    when(catalog.maintenanceMode()).thenReturn(false);
    assertTrue(new CheckoutPolicy(catalog).canCheckout());
}

@Test
void chanThanhToanKhiDangBaoTri() {
    when(catalog.maintenanceMode()).thenReturn(true);
    assertFalse(new CheckoutPolicy(catalog).canCheckout());
}
```

The same happens with `retryLimit()` defaulting to 0 or an empty collection. Whenever a default value coincides with the test's expected result, **add the opposite scenario** to verify real branching, calculation, or data-processing logic.

## 10. When should you change the default answer?

Mockito supports multiple default answer strategies. They are useful in special situations, but they are not a substitute for intentional stubbing.

| Default answer | Characteristics | Usage recommendation |
| --- | --- | --- |
| `Answers.RETURNS_DEFAULTS` | Primitives 0/false, empty collections/Optional/Stream for supported types, other objects usually null | Default for most mocks |
| `Answers.RETURNS_SMART_NULLS` | Attempts to return an object reporting useful error details when an unstubbed object is used; has exceptions and type-based fallbacks | Helps diagnose unstubbed interactions |
| `Answers.RETURNS_MOCKS` | Attempts to create mocks for some eligible return types instead of null | Use carefully; easily masks unprepared dependencies |
| `Answers.RETURNS_DEEP_STUBS` | Allows stubbing multi-level call chains when types are compatible | Legacy code that is hard to refactor; avoid overuse |
| `Answers.CALLS_REAL_METHODS` | Calls real method code as a partial mock mechanism | Be careful with I/O and side effects |

Example enabling smart nulls:

```java
ProductCatalog catalog = mock(
        ProductCatalog.class,
        Answers.RETURNS_SMART_NULLS
);
```

Smart nulls can help identify where an unstubbed invocation occurred, yet they do not guarantee every type gets a smart null and do not turn missing data into a valid scenario. For collections or `Optional`, standard empty values may still be returned. When controlling branches, **explicit stubbing remains easier to read**.

Deep stubs also do not fix multi-level designs like `service.getClient().getRepository().findAll()`; they merely synthesize mocks across a compatible chain. If tests continually need deep stubs, consider extracting an interface directly suited to the service's boundary.

## 11. Explicit stubbing, just-enough verify, and strict stubbing

A clear unit test should distinguish:

- **Setup:** `when(catalog.findBySku("P-1")).thenReturn(Optional.of(product))` specifies the input coming from a dependency.
- **Act:** runs the real method under test.
- **Assert:** checks the business outcome, exception, or state.
- **Verify when needed:** `verify(gateway).send(command)` checks side effects or communication that are part of the contract.

`MockitoExtension` normally uses strict stubbing to catch unused stubs or mismatched arguments in appropriate cases. This **does not mean** Mockito will throw an error whenever an unstubbed method is called: in those cases, the default answer can still be used.

Do not sprinkle `lenient()` everywhere to silence warnings; remove redundant stubs, separate test scenarios cleanly, and ensure input arguments match. If a method needs no stub for the scenario being tested (such as a `void` interaction that only needs `verify(...)`), adding `doNothing()` is usually unnecessary.

Another note is **using matchers in the right places**. If a test only stubs `when(catalog.findBySku("P-1"))` while the service calls `findBySku("P-2")`, the result can fall back to default `Optional.empty()` (or strict stubbing reports a mismatch depending on how it runs). Do not replace every argument with `anyString()` just to make the test pass; verify the exact product code when that behavior matters.

## 12. Self-check questions

Consider this mock:

```java
interface RemoteCatalog {
    java.util.List<String> tags();
    java.util.Optional<String> owner();
    java.util.stream.Stream<String> allNames();
    String title();
    int sizeLimit();
}

RemoteCatalog remote = mock(RemoteCatalog.class);
```

Try answering before running the code:

1. What does `remote.tags().size()` return if unstubbed? **0**.
2. Is `remote.owner().isPresent()` `true` or `false`? **false**.
3. What is `remote.allNames().count()`? **0**.
4. Is `remote.title().length()` safe? **No**; `title()` normally returns `null`, leading to `NullPointerException`.
5. What is `remote.sizeLimit()` by default? **0**; it does not mean the real API limit is 0.
6. If we add `when(remote.owner()).thenReturn(Optional.of("Lan"))`, what is `owner().isPresent()`? **true**, because stubs take precedence over the default answer.
7. If the mock returns an empty List and the test expects an empty List, is that enough to confirm business behavior? **Not necessarily**; add a scenario with data and appropriate assertions.

### Practice exercise

Write `LibraryService` accepting `BookRepository` via constructor. The repository has `List<Book> listAvailable()` and `Optional<Book> findByIsbn(String isbn)`. Requirements:

1. When the list has no books, the service returns an empty `List<String>`.
2. With two books, the service returns the exact two titles in order.
3. For a non-existent ISBN, the service returns a clear message or throws a chosen business exception.
4. For an existing ISBN, the service returns the corresponding title.

Write **four separate tests**, stubbing return values in each scenario. Afterward, try deleting the stubbing in the two empty-branch tests and observe which tests still pass: that illustrates why intentional setup data must be combined with populated-data branches.

## 13. Key takeaways

- Mockito does not only return `null`: `RETURNS_DEFAULTS` provides empty values for many collections, `Optional`, and `Stream`, as well as 0/false for primitives and their corresponding wrappers.
- For ordinary objects such as DTOs or `String`, unstubbed calls normally return `null`; let return types and API contracts determine how they are handled.
- `Optional.empty()` is a valid `Optional`, **not** the same state as `null`; an empty `Stream` cannot be treated as real queried data.
- Default values make mocks convenient, yet **they do not prove the real dependency returned that data**. Create both populated and empty scenarios with appropriate stubbing.
- Combine result assertions with verifying **business-meaningful** interactions. If you need to prove that a real database, HTTP call, or event broker integration works, use integration/contract tests rather than relying on mocks.

The practical rule is: **each test must clearly express the data and behavior it is meant to protect**. Do not let the default answer accidentally decide the most important part of a test scenario.