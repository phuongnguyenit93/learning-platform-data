# Chaining Dependent Computations with Result and flatMap

A business workflow often consists of multiple steps that **depend on the output of the preceding step**. For instance, to generate an order quote, the system must normalize the product SKU, parse the quantity, look up the product record, verify stock availability, validate the coupon code, and only then compute the total. Any step can fail, and **subsequent steps should not run once a precondition fails**.

A common imperative style looks like:

```java
if (sku == null) {
    // Return INVALID_SKU error.
}
if (quantityText == null) {
    // Return INVALID_QUANTITY error.
}
// Subsequent branches...
```

As steps grow, decision logic, error paths, and infrastructure calls easily tangle together. Functional programming offers another way to express this: **each computation returns a `Result<T,E>` value**, where `Ok(T)` holds a successful value and `Err(E)` holds a structured failure. `flatMap` chains computations of shape `T -> Result<U,E>`:

```text
Result<A,E>
    --flatMap(A -> Result<B,E>)--> Result<B,E>
    --flatMap(B -> Result<C,E>)--> Result<C,E>
```

If any step returns `Err`, trailing dependent callbacks **are never invoked**; the error stays intact for the caller to handle. If a step returns `Ok`, the callback receives the inner value and continues.

This exercise belongs to the **Hands-on Practice** chapter of the **FUNCTIONAL_PROGRAMMING** module: practicing *pure functions*, immutable data, higher-order functions, composition, reasoning about side effects, and Monad laws at the level needed for practical Java design. The goal is not replacing every `if` with a lambda at all costs, but **expressing success/failure clearly, enforcing dependency order, and isolating the pure core from I/O boundaries**.

**Environment:** main examples use Java 8+ with no external libraries. `Result` here is a custom type built for learning, not a built-in Java 8 class. Short snippets are standalone illustrations or use types defined in the complete program below. Example prices use `long` in *cents*; real commercial systems need fuller currency, rounding, numeric bounds, transaction, inventory, and security designs.

## Learning Objectives

After this lesson, learners will be able to:

1. Identify chains of **dependent computations** where the next step runs only when the previous step succeeds.
2. Describe `Result<T,E>` as a **sum type** of `Ok(T)` and `Err(E)`, distinct from `null` and `Optional<T>`.
3. Implement `map`, `flatMap`, `mapError`, and `fold` for a Java 8 `Result` with an explicit `null` contract.
4. Choose `map` for `T -> U` and `flatMap` for `T -> Result<U,E>`, avoiding accidental `Result<Result<U,E>,E>`.
5. Write **fail-fast** chains for normalization, parsing, lookups, validation, and calculation.
6. Preserve **error codes, field names, and context** across error transformations.
7. Explain **short-circuiting**: which callbacks run or are skipped, and why `flatMap` does not automatically catch exceptions.
8. Distinguish **expected domain errors** from **bugs, system exceptions, and I/O** at the boundary.
9. Verify the **Monad left identity, right identity, and associativity** laws on `Result` with pure callbacks.
10. Refactor a long `if/else` workflow into named, data-tested pure functions.
11. Recognize when sequential `flatMap` **is unsuitable for accumulating all independent errors**, and when to use Validation/Applicative instead.
12. Complete hands-on exercises on `sequence`/`traverse`, nesting context, error selection, overflow prevention, logging, and testing.

## 1. Problem Statement: Creating a Multi-Condition Quote

Suppose a use case receives:

```text
rawSku       = "  book-1 "
quantityText = "3"
couponText   = "WELCOME10"
```

At processing time, the catalog snapshot contains:

```text
sku            = BOOK-1
unitPriceCents = 1_000
available      = 5
```

Policy:

- Product must have a non-blank SKU.
- Quantity must be a positive integer within the per-order limit.
- SKU must exist in the catalog.
- Requested quantity must not exceed snapshot stock.
- No coupon gives `0` discount; coupon `WELCOME10` gives `10%` off.
- Total amount must be computed without `long` overflow.

Success output:

```text
subtotal = 1_000 × 3 = 3_000 cents
discount = 3_000 × 1_000 / 10_000 = 300 cents
total    = 3_000 − 300 = 2_700 cents

Ok(Quote(sku=BOOK-1, quantity=3, total=2700))
```

For quantity `"abc"`, the output should be a **named error** such as `Err(INVALID_QUANTITY)`, rather than `null` or a half-populated `Quote`.

### Dependency Graph

```mermaid
flowchart TD
    A["OrderRequest"] --> B["normalizeSku"]
    B --> C{"Ok SKU?"}
    C -->|Err| X["Return Err"]
    C -->|Ok| D["parseQuantity"]
    D --> E{"Ok quantity?"}
    E -->|Err| X
    E -->|Ok| F["catalog.findProduct"]
    F --> G{"Found?"}
    G -->|Err| X
    G -->|Ok| H["ensureStock"]
    H --> I{"Enough stock?"}
    I -->|Err| X
    I -->|Ok| J["parseCoupon"]
    J --> K{"Valid coupon?"}
    K -->|Err| X
    K -->|Ok| L["calculateQuote"]
    L --> M["Ok Quote or Err overflow"]
```

**Design note:** computations in the example read an **immutable catalog snapshot**. That data is passed in; they never query a database directly. In production, **reading live data or reserving inventory** belongs at an I/O boundary with proper transactions or concurrency controls.

## 2. `Result<T,E>` Represents Exactly Two Possibilities

We write:

```text
Result<T,E> = Ok(T) | Err(E)
```

Where:

- `T` is the **success value** type.
- `E` is the **failure information** type.
- `Ok(value)` does **not** permit `value == null` in every design; in this lesson we **actively forbid `null`** as a success payload.
- `Err(error)` here also **forbids `null`**, ensuring every failure has a reason.
- No state can be both `Ok` and `Err`.

Example:

```text
Result<Integer, OrderError>

Ok(3)
Err(OrderError(INVALID_QUANTITY, field=quantity))
```

`Optional<Integer>` only expresses **presence or absence**. `Result<Integer,OrderError>` states **why it failed**.

| Scenario | `Optional<T>` | `Result<T,E>` |
| --- | --- | --- |
| Data found | `Optional.of(value)` | `Ok(value)` |
| Expected data absent | `Optional.empty()` | `Err(NOT_FOUND)` when reason matters |
| Negative quantity | Easily loses cause | `Err(INVALID_QUANTITY)` |
| Error with field/code | Not built in | Structured `E` payload |
| Chaining dependent steps | `flatMap` | `flatMap` |
| Catching all exceptions | Not automatic | Also **not automatic** |

**Never blindly convert every exception into `Err`.** `Result` models **designed failures**, not a promise to swallow `Error`s, programmer bugs, or arbitrary I/O crashes.

## 3. Why `null` and Propagating Exceptions Make Code Hard to Reason About

A method returning `Product` or `null`:

```java
Product findProduct(String sku) {
    return catalog.get(sku); // Assumes catalog is a Map.
}
```

The caller must remember that `null` means not found, and avoid:

```java
findProduct(sku).priceCents; // Risks NullPointerException.
```

A method throwing exceptions for every case also has downsides when **expected data errors happen frequently**, such as CSV imports: callers must read docs or run code to learn which exceptions might be thrown.

Using `Result` as a contract:

```java
Result<Product, OrderError> findProduct(String sku);
```

lets callers handle `Ok(product)` and `Err(error)` **explicitly**, while the function is easily tested via inputs and return values.

This does not mean using `Result` for **every** method. If a method is simply `int -> int` on valid inputs, wrapping in `Result` adds needless noise. For bugs, I/O, and unrecoverable errors, exceptions still serve an appropriate API role.

## 4. Three Categories of Functions in a Pipeline

To choose between `map` and `flatMap`, inspect the **return type**.

**Category 1 — pure transformation with no error branch in its valid domain:**

```text
formatSku : String -> String
```

**Category 2 — computation with expected failure modes:**

```text
parseQuantity : String -> Result<Integer, OrderError>
```

**Category 3 — action with external effects:**

```text
loadProductFromDb : String -> effectful operation
```

Category 1 pairs with `map`. Category 2 pairs with `flatMap`. Category 3 should be **managed at the boundary** or modeled with an explicit effect/async abstraction; a lambda calling a DB inside `flatMap` is still effectful.

Quick sketch:

```java
Result<String, OrderError> sku = normalizeSku(rawSku);

Result<Integer, OrderError> length =
    sku.map(String::length);

Result<Product, OrderError> product =
    sku.flatMap(catalog::findProduct);
```

Here `catalog` is an **immutable snapshot** and `findProduct` returns `Result`. Querying a live database has very different semantics even if the signature looks similar.

## 5. `map`: Transform Success, Preserve Error

Notation:

\[
map : (T \rightarrow U) \rightarrow Result<T,E> \rightarrow Result<U,E>
\]

Rules:

```text
Ok(x).map(f)  = Ok(f(x))
Err(e).map(f) = Err(e)
```

In Java:

```java
Result<Integer, OrderError> parsed =
    Result.ok(3);

Result<Integer, OrderError> doubled =
    parsed.map(n -> n * 2);

// Ok(6)
```

On error:

```java
Result<Integer, OrderError> invalid =
    Result.err(OrderError.of(
        ErrorCode.INVALID_QUANTITY,
        "quantity"
    ));

Result<Integer, OrderError> unchanged =
    invalid.map(n -> n * 2);

// Still Err(INVALID_QUANTITY); callback is not called.
```

### Do Not Use `map` to Chain Functions Returning `Result`

If `f` returns `Result<U,E>`, you get:

```java
Result<Result<U, E>, E> nested =
    input.map(f);
```

This creates **two layers of context**, not a compile error. Yet pipelines usually want **one** `Result<U,E>` so callers do not unwrap twice.

That is why we need `flatMap`.

## 6. `flatMap`: Chaining a Potentially Failing Computation

Notation:

\[
flatMap : (T \rightarrow Result<U,E>)
          \rightarrow Result<T,E>
          \rightarrow Result<U,E>
\]

Rules:

```text
Ok(x).flatMap(f)  = f(x)
Err(e).flatMap(f) = Err(e)
```

Example:

```java
Result<String, OrderError> normalized =
    normalizeSku("  book-1 ");

Result<Product, OrderError> product =
    normalized.flatMap(catalog::findProduct);
```

If the SKU normalizes cleanly, the callback receives `"BOOK-1"` and looks up the product. If normalization fails, the lookup **never runs**.

Another example with two dependent checks:

```java
Result<Integer, OrderError> quantity =
    parseQuantity("3");

Result<Integer, OrderError> allowed =
    quantity.flatMap(n ->
        n <= available
            ? Result.ok(n)
            : Result.err(OrderError.of(
                ErrorCode.INSUFFICIENT_STOCK,
                "quantity"
            ))
    );
```

`flatMap` does only two core jobs: **pass a success value to the next step** or **preserve the previous error**. It does not open transactions, roll back, retry, log, or catch exceptions.

## 7. `map` and `flatMap` Through the Lens of Types

| Operation | Callback Receives | Callback Returns | Whole Expression Returns |
| --- | --- | --- | --- |
| `map(f)` | `T` | `U` | `Result<U,E>` |
| `flatMap(f)` | `T` | `Result<U,E>` | `Result<U,E>` |
| `mapError(g)` | `E` | `F` | `Result<T,F>` |
| `fold(ok,err)` | `T` or `E` | Same `R` | `R` |

A quick decision tree:

```mermaid
flowchart TD
    A["Have Result<T,E>"] --> B{"What does callback return?"}
    B -->|"U"| C["map"]
    B -->|"Result<U,E>"| D["flatMap"]
    B -->|"Transform error E -> F"| E["mapError"]
    A --> F{"Need to leave Result?"}
    F -->|Yes| G["fold / match at boundary"]
```

**Never use `map` with a `Result`-returning callback and try to force-cast it flat.** The generic type is telling you there really is a nested context.

## 8. What Does Short-Circuiting Mean in Practice?

Given steps:

```text
step1 -> step2 -> step3 -> step4
```

if `step2` returns `Err`, then **callbacks for `step3` and `step4` are not invoked** in a compliant `flatMap` chain.

```java
Result<Integer, String> result = Result.<Integer, String>ok(2)
    .flatMap(n -> Result.<Integer, String>err("STOP"))
    .map(n -> n * 100)
    .flatMap(n -> Result.<Integer, String>ok(n + 1));

// Err("STOP")
```

In a test, a counter can be used **solely to observe mechanics**:

```java
AtomicInteger calls = new AtomicInteger();

Result<Integer, String> result =
    Result.<Integer, String>err("BAD_INPUT")
        .flatMap(n -> {
            calls.incrementAndGet();
            return Result.<Integer, String>ok(n + 1);
        });

// calls.get() == 0
```

`AtomicInteger` here belongs to the **mechanism test harness**, not to a pure business function.

### Short-Circuiting Is Not Retroactive

Suppose `step1` already called an API to send an email, and then `step2` returns `Err`. `Result` **does not undo the email** already sent. Whenever a workflow includes I/O, design **transactions, idempotency, compensation, and external error handling** per requirements.

## 9. Structured Errors: `E` Does Not Have to Be `String`

A bare string error:

```text
Err("bad")
```

does not say which field failed, what to show the user, or what to log.

A better error type:

```java
enum ErrorCode {
    INVALID_SKU,
    INVALID_QUANTITY,
    UNKNOWN_PRODUCT,
    INSUFFICIENT_STOCK,
    INVALID_COUPON,
    AMOUNT_OVERFLOW
}

final class OrderError {
    final ErrorCode code;
    final String field;

    OrderError(ErrorCode code, String field) {
        this.code = code;
        this.field = field;
    }
}
```

The UI layer can map `ErrorCode` to localized messages, and tests can assert error codes without coupling to prose phrasing.

**Never embed sensitive data** like tokens, payment card details, or user payloads inside errors/exceptions merely for debugging convenience.

### Preserving Errors and Adding Context

`flatMap` normally **passes `Err(e)` through unchanged** when an earlier step fails. If a boundary needs safe context, use `mapError` or an error type carrying step details:

```java
Result<Quote, ServiceError> response =
    quoteResult.mapError(e ->
        new ServiceError("issueQuote", e.code())
    );
```

`ServiceError` is an illustrative type. The key rule is **not losing useful root causes** and not confusing business errors with system errors.

## 10. `fold`: Leaving the Result Context at the Boundary

At the end of a chain, the caller must handle both branches:

```java
String message = result.fold(
    quote -> "TOTAL=" + quote.totalCents,
    error -> "ERROR=" + error.code
);
```

`fold` never drops an error before the caller decides how to translate it; it requires providing **both branch handlers**.

A controller might map:

```text
Ok(Quote)            -> HTTP 200 + DTO
Err(INVALID_SKU)     -> HTTP 400 + error code
Err(UNKNOWN_PRODUCT) -> HTTP 404 or API convention
Err(STOCK...)        -> HTTP 409 or API convention
```

Those HTTP statuses are **policy examples**, not automatic rules for every API. The transport layer standardizes responses; the pure quote calculator simply returns data.

## 11. Why Is Immutable Data Needed in This Exercise?

If the catalog or a product mutates **between two steps**, a pure pipeline operating on references may not see a consistent snapshot.

Use **value objects**:

```java
final class Product {
    final String sku;
    final long unitPriceCents;
    final int available;

    Product(String sku, long price, int available) {
        this.sku = sku;
        this.unitPriceCents = price;
        this.available = available;
    }
}
```

The example type contains only `String`, `long`, and `int`, which cannot mutate after construction. `CatalogSnapshot` copies the map and wraps it with `unmodifiableMap`, preventing callers from mutating map structure after handing it in:

```java
this.products = Collections.unmodifiableMap(
    new HashMap<>(products)
);
```

**Limitation:** copying the Map is a shallow copy. For deep immutability, contained `Product` objects must also be truly immutable. **Immutable** data does not guarantee **freshness** when decrementing inventory; atomic updates, versions, or transactions remain the boundary's responsibility.

## 12. Step-by-Step Design Process Before Coding

Do not start with an expression buried in eight levels of parentheses. Build a signature table first:

| Step | Function | Output | Condition for Next Step to Run |
| --- | --- | --- | --- |
| 1 | `normalizeSku(String)` | `Result<String,OrderError>` | Non-blank SKU |
| 2 | `parseQuantity(String)` | `Result<Integer,OrderError>` | Valid positive integer |
| 3 | `snapshot.findProduct(String)` | `Result<Product,OrderError>` | Product exists |
| 4 | `ensureStock(Product,int)` | `Result<Product,OrderError>` | Sufficient stock |
| 5 | `parseCoupon(String)` | `Result<Integer,OrderError>` | Valid coupon |
| 6 | `calculateQuote(Product,int,int)` | `Result<Quote,OrderError>` | No overflow |

Notice step 4 needs **both Product and quantity**, and step 6 needs **Product, quantity, and discount rate**. Java lacks Monad do-notation; the straightforward approach is **nested lambdas keeping known values in scope via closures**:

```text
sku ->
  quantity ->
    product ->
      discount ->
        calculateQuote(product, quantity, discount)
```

For longer pipelines, introduce an **intermediate value object** like `ValidatedOrder` or extract named helpers rather than nesting indefinitely.

## 13. Complete Java 8 Program: `ResultFlatMapPractice.java`

Save the following code in a single file `ResultFlatMapPractice.java` and compile on Java 8+ with no external libraries:

```text
javac ResultFlatMapPractice.java
java ResultFlatMapPractice
```

The program contains five groups of components:

1. `Result<T,E>` holding either success or error.
2. `ErrorCode` and `OrderError` modeling business failures.
3. `Product`, `OrderRequest`, `Quote`, and `CatalogSnapshot` holding data.
4. Functions `normalizeSku`, `parseQuantity`, `ensureStock`, `parseCoupon`, and `calculateQuote`.
5. Two pure coordinators `quote` and `quoteForSku`, plus `main` testing scenarios.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

public final class ResultFlatMapPractice {

    // A sum type: strictly one of Ok(value) or Err(error).
    static final class Result<T, E> {
        private final boolean success;
        private final T value;
        private final E error;

        private Result(boolean success, T value, E error) {
            this.success = success;
            this.value = value;
            this.error = error;
        }

        static <T, E> Result<T, E> ok(T value) {
            return new Result<>(
                true,
                Objects.requireNonNull(value, "Ok(null) is invalid"),
                null
            );
        }

        static <T, E> Result<T, E> err(E error) {
            return new Result<>(
                false,
                null,
                Objects.requireNonNull(error, "Err(null) is invalid")
            );
        }

        boolean isOk() {
            return success;
        }

        T value() {
            if (!success) {
                throw new IllegalStateException("Result is Err");
            }
            return value;
        }

        E error() {
            if (success) {
                throw new IllegalStateException("Result is Ok");
            }
            return error;
        }

        <U> Result<U, E> map(
            Function<? super T, ? extends U> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return success
                ? Result.<U, E>ok(f.apply(value))
                : Result.<U, E>err(error);
        }

        <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> f
        ) {
            Objects.requireNonNull(f, "binder");
            return success
                ? Objects.requireNonNull(
                    f.apply(value),
                    "flatMap callback returned null"
                )
                : Result.<U, E>err(error);
        }

        <F> Result<T, F> mapError(
            Function<? super E, ? extends F> f
        ) {
            Objects.requireNonNull(f, "error mapper");
            return success
                ? Result.<T, F>ok(value)
                : Result.<T, F>err(f.apply(error));
        }

        <R> R fold(
            Function<? super T, ? extends R> onOk,
            Function<? super E, ? extends R> onErr
        ) {
            Objects.requireNonNull(onOk, "onOk");
            Objects.requireNonNull(onErr, "onErr");
            return success
                ? onOk.apply(value)
                : onErr.apply(error);
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Result)) return false;
            Result<?, ?> that = (Result<?, ?>) other;
            return success == that.success
                && (success
                    ? Objects.equals(value, that.value)
                    : Objects.equals(error, that.error));
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                success,
                success ? value : error
            );
        }

        @Override
        public String toString() {
            return success ? "Ok(" + value + ")" : "Err(" + error + ")";
        }
    }

    enum ErrorCode {
        INVALID_SKU,
        INVALID_QUANTITY,
        UNKNOWN_PRODUCT,
        INSUFFICIENT_STOCK,
        INVALID_COUPON,
        AMOUNT_OVERFLOW
    }

    static final class OrderError {
        final ErrorCode code;
        final String field;

        private OrderError(ErrorCode code, String field) {
            this.code = Objects.requireNonNull(code);
            this.field = Objects.requireNonNull(field);
        }

        static OrderError of(ErrorCode code, String field) {
            return new OrderError(code, field);
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof OrderError)) return false;
            OrderError other = (OrderError) obj;
            return code == other.code && field.equals(other.field);
        }

        @Override
        public int hashCode() {
            return Objects.hash(code, field);
        }

        @Override
        public String toString() {
            return code + "[field=" + field + "]";
        }
    }

    static final class OrderRequest {
        final String rawSku;
        final String quantityText;
        final String couponText;

        // Allows null inputs so validation functions represent errors.
        OrderRequest(
            String rawSku,
            String quantityText,
            String couponText
        ) {
            this.rawSku = rawSku;
            this.quantityText = quantityText;
            this.couponText = couponText;
        }
    }

    static final class Product {
        final String sku;
        final long unitPriceCents;
        final int available;

        Product(String sku, long price, int available) {
            this.sku = Objects.requireNonNull(sku);
            if (price < 0L || available < 0) {
                throw new IllegalArgumentException(
                    "Invalid product snapshot"
                );
            }
            this.unitPriceCents = price;
            this.available = available;
        }
    }

    static final class CatalogSnapshot {
        private final Map<String, Product> products;

        CatalogSnapshot(Map<String, Product> products) {
            this.products = Collections.unmodifiableMap(
                new HashMap<>(
                    Objects.requireNonNull(products)
                )
            );
        }

        Result<Product, OrderError> findProduct(String sku) {
            Product product = products.get(sku);
            if (product == null) {
                return Result.err(OrderError.of(
                    ErrorCode.UNKNOWN_PRODUCT,
                    "sku"
                ));
            }
            return Result.ok(product);
        }
    }

    static final class Quote {
        final String sku;
        final int quantity;
        final long subtotalCents;
        final long discountCents;
        final long totalCents;

        Quote(
            String sku,
            int quantity,
            long subtotalCents,
            long discountCents,
            long totalCents
        ) {
            this.sku = Objects.requireNonNull(sku);
            this.quantity = quantity;
            this.subtotalCents = subtotalCents;
            this.discountCents = discountCents;
            this.totalCents = totalCents;
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Quote)) return false;
            Quote other = (Quote) obj;
            return quantity == other.quantity
                && subtotalCents == other.subtotalCents
                && discountCents == other.discountCents
                && totalCents == other.totalCents
                && sku.equals(other.sku);
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                sku, quantity, subtotalCents,
                discountCents, totalCents
            );
        }

        @Override
        public String toString() {
            return "Quote{sku=" + sku
                + ", qty=" + quantity
                + ", subtotal=" + subtotalCents
                + ", discount=" + discountCents
                + ", total=" + totalCents + "}";
        }
    }

    // Step 1: data errors are represented via Result.
    static Result<String, OrderError> normalizeSku(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return Result.err(OrderError.of(
                ErrorCode.INVALID_SKU, "sku"
            ));
        }
        return Result.ok(
            raw.trim().toUpperCase(Locale.ROOT)
        );
    }

    // Step 2: check quantity format and range.
    static Result<Integer, OrderError> parseQuantity(String raw) {
        if (raw == null) {
            return Result.err(OrderError.of(
                ErrorCode.INVALID_QUANTITY, "quantity"
            ));
        }

        try {
            int quantity = Integer.parseInt(raw.trim());
            if (quantity <= 0 || quantity > 1_000) {
                return Result.err(OrderError.of(
                    ErrorCode.INVALID_QUANTITY, "quantity"
                ));
            }
            return Result.ok(quantity);
        } catch (NumberFormatException ex) {
            return Result.err(OrderError.of(
                ErrorCode.INVALID_QUANTITY, "quantity"
            ));
        }
    }

    // Step 4: depends simultaneously on product and quantity.
    static Result<Product, OrderError> ensureStock(
        Product product,
        int quantity
    ) {
        if (product.available < quantity) {
            return Result.err(OrderError.of(
                ErrorCode.INSUFFICIENT_STOCK, "quantity"
            ));
        }
        return Result.ok(product);
    }

    // Step 5: use basis points. 1000 bps = 10%.
    static Result<Integer, OrderError> parseCoupon(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return Result.ok(0);
        }
        String coupon = raw.trim().toUpperCase(Locale.ROOT);
        if ("WELCOME10".equals(coupon)) {
            return Result.ok(1_000);
        }
        return Result.err(OrderError.of(
            ErrorCode.INVALID_COUPON, "coupon"
        ));
    }

    // Step 6: turn arithmetic overflow into an expected error.
    static Result<Quote, OrderError> calculateQuote(
        Product product,
        int quantity,
        int discountBps
    ) {
        try {
            long subtotal = Math.multiplyExact(
                product.unitPriceCents,
                (long) quantity
            );
            long weightedDiscount = Math.multiplyExact(
                subtotal,
                (long) discountBps
            );
            long discount = weightedDiscount / 10_000L;
            long total = Math.subtractExact(subtotal, discount);
            return Result.ok(new Quote(
                product.sku, quantity, subtotal, discount, total
            ));
        } catch (ArithmeticException ex) {
            return Result.err(OrderError.of(
                ErrorCode.AMOUNT_OVERFLOW, "total"
            ));
        }
    }

    // Pure public use case over OrderRequest and catalog snapshot.
    static Result<Quote, OrderError> quote(
        OrderRequest request,
        CatalogSnapshot catalog
    ) {
        Objects.requireNonNull(request);
        Objects.requireNonNull(catalog);

        return normalizeSku(request.rawSku)
            .flatMap(sku -> quoteForSku(request, catalog, sku));
    }

    // Helper extracted so nesting reflects dependencies clearly.
    private static Result<Quote, OrderError> quoteForSku(
        OrderRequest request,
        CatalogSnapshot catalog,
        String sku
    ) {
        return parseQuantity(request.quantityText)
            .flatMap(quantity ->
                catalog.findProduct(sku)
                    .flatMap(product ->
                        ensureStock(product, quantity)
                            .flatMap(validProduct ->
                                parseCoupon(request.couponText)
                                    .flatMap(bps ->
                                        calculateQuote(
                                            validProduct,
                                            quantity,
                                            bps
                                        )
                                    )
                            )
                    )
            );
    }

    static void show(
        String label,
        Result<Quote, OrderError> result
    ) {
        String line = result.fold(
            value -> "OK " + value,
            error -> "ERR " + error
        );
        System.out.println(label + " -> " + line);
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Map<String, Product> data = new HashMap<>();
        data.put("BOOK-1", new Product("BOOK-1", 1_000L, 5));
        data.put("LUX", new Product(
            "LUX", Long.MAX_VALUE, 2
        ));

        CatalogSnapshot catalog = new CatalogSnapshot(data);

        Result<Quote, OrderError> success = quote(
            new OrderRequest(
                "  book-1 ", "3", "WELCOME10"
            ),
            catalog
        );

        show("success", success);
        check(success.isOk(), "Expected a quote");
        check(success.value().subtotalCents == 3_000L,
            "Wrong subtotal");
        check(success.value().discountCents == 300L,
            "Wrong discount");
        check(success.value().totalCents == 2_700L,
            "Wrong total");

        Result<Quote, OrderError> wrongQuantity = quote(
            new OrderRequest("BOOK-1", "abc", ""),
            catalog
        );
        show("quantity", wrongQuantity);
        check(!wrongQuantity.isOk()
            && wrongQuantity.error().code
                == ErrorCode.INVALID_QUANTITY,
            "Expected quantity error"
        );

        show("sku", quote(
            new OrderRequest("   ", "3", ""),
            catalog
        ));

        show("unknown", quote(
            new OrderRequest("MISSING", "3", ""),
            catalog
        ));

        show("stock", quote(
            new OrderRequest("BOOK-1", "6", ""),
            catalog
        ));

        show("coupon", quote(
            new OrderRequest("BOOK-1", "3", "UNKNOWN"),
            catalog
        ));

        show("overflow", quote(
            new OrderRequest("LUX", "2", ""),
            catalog
        ));

        show("noCoupon", quote(
            new OrderRequest("BOOK-1", "2", ""),
            catalog
        ));

        System.out.println("All checks passed");
    }
}
```

**Expected output** per the example logic:

```text
success -> OK Quote{sku=BOOK-1, qty=3, subtotal=3000, discount=300, total=2700}
quantity -> ERR INVALID_QUANTITY[field=quantity]
sku -> ERR INVALID_SKU[field=sku]
unknown -> ERR UNKNOWN_PRODUCT[field=sku]
stock -> ERR INSUFFICIENT_STOCK[field=quantity]
coupon -> ERR INVALID_COUPON[field=coupon]
overflow -> ERR AMOUNT_OVERFLOW[field=total]
noCoupon -> OK Quote{sku=BOOK-1, qty=2, subtotal=2000, discount=0, total=2000}
All checks passed
```

### Assumptions and Limitations

- `CatalogSnapshot` is in-memory data, **not a JDBC adapter**.
- `Product` holds only immutable `String`, `long`, and `int`; if products contain mutable nested collections, enforce deep immutability.
- `quote()` returns the first error in pipeline order; it **does not collect all errors at once**.
- `parseQuantity` and `parseCoupon` handle **expected** failures; `calculateQuote` specifically translates `ArithmeticException` from arithmetic into an overflow error.
- Multiplying `subtotal * discountBps` before dividing can overflow even when the post-division result fits in `long`. That is an **intentionally simple arithmetic policy**, insufficient for all financial domains.
- `Result` does not automatically catch exceptions thrown by callbacks; the example translates to `Err` only at **explicitly designed failure points**.
- `OrderRequest` fields remain untouched; normalization creates new `String`s without mutating inputs.
- `main` uses `System.out` and `AssertionError` to **illustrate boundary testing**. `quote` remains pure with respect to the provided snapshot.
- This is not a full ordering system yet: no transactions, authorization, idempotency, inventory reservation, rounding/tax policy, or durable quote persistence.

## 14. Tracing a Successful Request

Given:

```java
OrderRequest req =
    new OrderRequest("  book-1 ", "3", "WELCOME10");
```

Evaluation trace:

| Step | Input | Result |
| --- | --- | --- |
| `normalizeSku` | `"  book-1 "` | `Ok("BOOK-1")` |
| `parseQuantity` | `"3"` | `Ok(3)` |
| `findProduct` | `"BOOK-1"` | `Ok(Product(...))` |
| `ensureStock` | `available=5`, `quantity=3` | `Ok(Product(...))` |
| `parseCoupon` | `"WELCOME10"` | `Ok(1000)` |
| `calculateQuote` | Price 1000, qty 3, discount 1000 bps | `Ok(Quote(total=2700))` |

`flatMap` connects the results and **unwraps each success value** inside its corresponding lambda scope. When step 6 needs `validProduct`, `quantity`, and `bps`, those variables remain available via closures over enclosing lambdas.

Every step is a **data transformation**; no database or network requests are needed inside the computation core.

## 15. Tracing a Failing Request

With `quantityText="abc"`:

```text
normalizeSku("BOOK-1") -> Ok("BOOK-1")
parseQuantity("abc")   -> Err(INVALID_QUANTITY)

findProduct             -> DOES NOT RUN
ensureStock             -> DOES NOT RUN
parseCoupon             -> DOES NOT RUN
calculateQuote          -> DOES NOT RUN
```

This is **fail-fast**. If a user sends both a nonexistent SKU and an invalid coupon, this pipeline returns only `UNKNOWN_PRODUCT` because it fails before reading the coupon. That **does not mean the coupon is valid**.

### Error Precedence Is a Design Contract

Stage order determines **which error is observed first**:

```text
normalize -> parseQuantity -> lookup -> stock -> coupon -> calculate
```

Reordering validation stages can change **which error returns first**, even when both stop on error. Never swap stages arbitrarily just because individual functions are pure.

When product requirements ask to report **all independent errors**, use accumulating `Validation` or an intentional independent-check strategy; sequential `Result.flatMap` is not designed for that.

## 16. Why Does `flatMap` Chain Steps Instead of "Eliminating All Conditionals"?

Some conditionals still live inside pure functions:

```java
static Result<Product, OrderError> ensureStock(
    Product product, int quantity
) {
    return product.available >= quantity
        ? Result.ok(product)
        : Result.err(OrderError.of(
            ErrorCode.INSUFFICIENT_STOCK, "quantity"
        ));
}
```

`flatMap` **does not replace validation**; it **defines how validation outcomes compose**.

Nor must you delete `if` inside `Result`'s implementation:

```java
if (success) {
    return f.apply(value);
}
return Result.err(error);
```

Keeping clean branches inside **small, law-abiding abstractions** makes caller code vastly simpler. FP is not a contest to minimize `if` keywords.

## 17. `mapError`: Translating Error Domains at the Boundary

Suppose the public API uses its own error type `ApiError`:

```java
final class ApiError {
    final String code;
    final String field;

    ApiError(String code, String field) {
        this.code = code;
        this.field = field;
    }
}
```

You can translate:

```java
Result<Quote, ApiError> response =
    quote(request, catalog).mapError(
        err -> new ApiError(
            err.code.name(),
            err.field
        )
    );
```

This **does not recompute the quote** and never turns `Ok` into `Err`. It only transforms the `Err` branch via the provided function.

In the complete program, `Quote` and `Result` are nested inside `ResultFlatMapPractice`; the snippet assumes placement inside that class or qualified references.

**Caution:** `mapError` can **add structured context**, yet if it erases the original code or turns every error into `"UNKNOWN"`, diagnostics suffer. Keep domain, infrastructure, and transport errors cleanly separated.

## 18. `fold` at the End: Handling Both Branches Once

At the boundary:

```java
String display = quote(request, catalog).fold(
    q -> "Final price: " + q.totalCents + " cents",
    e -> "Cannot quote: " + e.code.name()
);
```

Inside the core, we **preserve `Result`** so callers retain full information. The interface layer calls `fold` when converting into messages, HTTP responses, or CLI output.

If the UI distinguishes error codes:

```java
return response.fold(
    q -> ApiResponse.ok(q),
    e -> ApiResponse.error(
        errorPolicy.statusFor(e.code),
        e.code.name()
    )
);
```

`ApiResponse` and `errorPolicy` are hypothetical boundary types, not part of the standalone runnable file.

**Avoid casually calling `value()`:** in our illustrative `Result`, calling `value()` on `Err` throws `IllegalStateException`. Prefer `flatMap`/`map`/`fold` instead of ad-hoc checks at every stage.

## 19. How Do `Result` and Exceptions Relate?

In the hands-on program, there is an example converting an exception into a value:

```java
try {
    return Result.ok(Integer.parseInt(raw));
} catch (NumberFormatException ex) {
    return Result.err(OrderError.of(
        ErrorCode.INVALID_QUANTITY, "quantity"
    ));
}
```

This makes sense because **bad number formatting** is an expected data error.

Conversely:

```java
try {
    return operation();
} catch (Throwable ex) {
    return Result.err("ANYTHING_FAILED");
}
```

is a dangerous design: it catches severe `Error`s, erases causes, and conflates programmer bugs with business errors.

**Practical rules:**

- Return `Err` for **explicitly modeled failure branches**.
- For controlled infrastructure failures, use a dedicated infrastructure error carrying cause/metadata, or let exceptions propagate to the layer responsible for handling them.
- Never turn `null` bugs into `Ok(null)` when constructors forbid null.
- Never auto-retry side-effecting computations without idempotency.
- `flatMap` does not mean "catch every exception and proceed."

## 20. External Data Must Be Snapshotted at a Point in Time

In real code:

```text
HTTP request
    -> read live PriceCatalog
    -> snapshot Product and price
    -> quote(snapshot) with Result/flatMap
    -> write transaction or return HTTP response
```

If `findProduct` queries the DB directly inside a callback:

```java
.flatMap(sku -> jdbcRepository.findProduct(sku))
```

the chain still **type-checks**, yet it is no longer a **pure functional core**. Beyond business errors, the app must address timeouts, transactions, authorization, retries, resource lifecycles, and concurrent transaction races.

**Correctness on a snapshot does not guarantee stock remains sufficient at commit time.** For instance, `ensureStock` sees 5 units, yet another transaction may consume them before commit. You still need conditional updates, optimistic locking, or transactions at the boundary—not just another `flatMap`.

## 21. Mini-Practice: Fixing Nested `Result`s

Suppose you have:

```java
Function<String, Result<Integer, OrderError>> parser =
    ResultFlatMapPractice::parseQuantity;

Result<String, OrderError> text =
    Result.ok("3");
```

If you call:

```java
Result<Result<Integer, OrderError>, OrderError> nested =
    text.map(parser);
```

you get:

```text
Ok(Ok(3))
```

To give the caller **a single error layer**:

```java
Result<Integer, OrderError> flat =
    text.flatMap(parser);

// Ok(3)
```

With invalid input:

```java
Result<String, OrderError> text = Result.ok("N/A");

Result<Integer, OrderError> flat =
    text.flatMap(parser);

// Err(INVALID_QUANTITY)
```

**Why isn't `flatMap` an unconditional `flatten`?** It takes a **function** from `T` to `Result<U,E>` and invokes it only if the source is `Ok`. A standalone `flatten` flattens `Result<Result<U,E>,E>`, whereas `flatMap` combines **transformation + flattening** in one step.

### Check Types Before Editing Code

```text
map      : Result<T,E> + (T -> U)
           -> Result<U,E>

map(f) when f : T -> Result<U,E>
         -> Result<Result<U,E>,E>

flatMap  : Result<T,E> + (T -> Result<U,E>)
           -> Result<U,E>
```

Return types are **design signals**, not compiler nuisances to silence with casts.

## 22. Practicing with Lists: `traverse`

A frequent case is a list of strings where **every string needs parsing**:

```java
List<String> raw = Arrays.asList("1", "2", "3");
```

We want:

```text
List<String>
  -> Result<List<Integer>, OrderError>
```

If any element fails, **fail fast at the first failing element in traversal order**.

A generic Java 8 helper:

```java
static <A, B, E> Result<List<B>, E> traverse(
    List<A> input,
    Function<? super A, ? extends Result<B, E>> f
) {
    Objects.requireNonNull(input, "input");
    Objects.requireNonNull(f, "f");

    List<B> output = new ArrayList<>();

    for (A item : input) {
        Result<B, E> step =
            Objects.requireNonNull(
                f.apply(item),
                "traverse callback returned null"
            );

        if (!step.isOk()) {
            return Result.err(step.error());
        }
        output.add(step.value());
    }

    return Result.ok(Collections.unmodifiableList(
        new ArrayList<>(output)
    ));
}
```

This uses `Result` from the main program; add imports for `List`, `ArrayList`, `Objects`, `Collections`, and `Function` in the enclosing class.

Example:

```java
Result<List<Integer>, OrderError> parsed =
    traverse(
        Arrays.asList("1", "2", "3"),
        ResultFlatMapPractice::parseQuantity
    );

// Ok([1, 2, 3])
```

When input is `["1", "N/A", "3"]`, the result is `Err(INVALID_QUANTITY)`. The callback for `"3"` **never runs**.

### Why Is a Loop Inside This Helper Reasonable?

Because the helper encapsulates **an iteration and early-exit rule**, letting callers express "traverse this list through a fallible function." A local `for` loop updating a private accumulator does not violate FP thinking when **no mutable state escapes** and the result contract holds.

**The returned `List<B>` is wrapped unmodifiable**, yet if `B` is mutable, the result **is not automatically deeply immutable**. If the input is mutated concurrently during iteration, separate snapshotting/synchronization is still needed.

## 23. `sequence`: Turning `List<Result<T,E>>` into `Result<List<T>,E>`

A related case:

```text
List<Result<Integer, OrderError>>
    -> Result<List<Integer>, OrderError>
```

We already have several `Result`s and want to combine them:

```java
static <T, E> Result<List<T>, E> sequence(
    List<Result<T, E>> input
) {
    return traverse(input, result -> result);
}
```

If:

```text
[Ok(1), Ok(2), Ok(3)]
```

then:

```text
Ok([1, 2, 3])
```

If:

```text
[Ok(1), Err(INVALID_QUANTITY), Ok(3)]
```

then:

```text
Err(INVALID_QUANTITY)
```

Here `sequence` is a special case of `traverse` with the **identity function on Result**. The code stays concise because branching is encapsulated inside `traverse`.

### An Important Limitation

The `List<Result<T,E>>` may have been constructed **before** calling `sequence`. If constructing each element had side effects, `sequence` **cannot prevent effects that already ran** beforehand. Short-circuiting controls only traversal and combination **within the current call**.

## 24. Combining Two Results with `map2`

Two independent computations can combine when both succeed:

```text
Result<A,E> × Result<B,E>
    -> Result<C,E>
```

A **fail-fast** helper:

```java
static <A, B, C, E> Result<C, E> map2(
    Result<A, E> first,
    Result<B, E> second,
    BiFunction<? super A, ? super B, ? extends C> combine
) {
    Objects.requireNonNull(combine);
    return first.flatMap(a ->
        second.map(b -> combine.apply(a, b))
    );
}
```

In this snippet, `BiFunction` must be imported from `java.util.function`.

Example:

```java
Result<Integer, String> quantity = Result.ok(3);
Result<Integer, String> unitPrice = Result.ok(1000);

Result<Integer, String> subtotal =
    map2(quantity, unitPrice, (q, p) -> q * p);

// Ok(3000)
```

This combines **already-evaluated values**, without creating asynchronous tasks.

### Pitfall: Java Evaluates Both Arguments Before Entering the Call

```java
map2(
    validateSku(rawSku),
    fetchPriceOverNetwork(rawSku),
    (sku, price) -> build(sku, price)
);
```

This is **pseudocode** illustrating a risk. Java evaluates `validateSku(...)` and `fetchPriceOverNetwork(...)` **before entering `map2`**. Thus, even if validation returns `Err`, the network call **may already have run**.

To run the second operation only after the first succeeds, write:

```java
validateSku(rawSku)
    .flatMap(sku ->
        fetchPriceOverNetwork(sku)
            .map(price -> build(sku, price))
    );
```

Still, making network calls inside callbacks remains **effectful I/O**; in production, manage transactions, timeouts, and retries in an application service or explicit effect type, rather than calling a pipeline pure just because it uses `flatMap`.

## 25. Fail-Fast vs. Error Accumulation Are Two Different Problems

Suppose a request arrives with:

```text
SKU        = ""       -> INVALID_SKU
Quantity   = "zero"   -> INVALID_QUANTITY
Coupon     = "BAD"    -> INVALID_COUPON
```

A `flatMap` chain starting with `normalizeSku` returns **only `INVALID_SKU`**, because the trailing checks never run.

For an input form, users may want **to see all three errors at once**. When checks are **independent** and do not rely on each other's outputs, use an accumulating *Validation* strategy:

```text
Validation<T,E> =
    Valid(T)
  | Invalid(List<E>)
```

An Applicative `map3` checks all three independent fields and **concatenates error lists** when multiple fail.

| Criterion | `Result` + `flatMap` | Accumulating Validation |
| --- | --- | --- |
| Next step needs prior value | Ideal fit | Usually not the primary goal |
| Stop at first error | Yes | No, for independent branches |
| Collect multiple independent errors | Not by default | Yes |
| Ordering rule | Sequential along chain | Checks can evaluate independently |
| Error type | Single `E` | One or many `E` |
| Typical use cases | Lookups, dependent workflows, fail-fast | Form checks, data imports |

**Do not misuse Validation** to run `reserveStock` when `findProduct` already failed. Computations with **true data dependencies** must remain ordered.

### Coherence Between Applicative and Monad

If a `Validation` type defines `ap` to **accumulate all errors** yet `flatMap` to **stop on the first error**, the two combinators are **not equivalent** on multi-error inputs. Never claim they form a coherent Applicative–Monad pair. Use **two distinct types or policies** when needs differ.

## 26. Three Monad Laws Explain Why Refactoring Is Safe

Although Java lacks native higher-kinded types, `Result<T,E>` with `flatMap` and `ok` models Monad behavior when **keeping the same error type `E`**.

### Left Identity

\[
Ok(a).flatMap(f) \simeq f(a)
\]

Wrapping `a` in `Ok` and calling `flatMap(f)` must equal calling `f(a)` directly.

### Right Identity

\[
m.flatMap(Result::ok) \simeq m
\]

Wrapping a value in `m` back into `Ok` leaves `m` unchanged.

### Associativity

\[
m.flatMap(f).flatMap(g)
\simeq
m.flatMap(x \to f(x).flatMap(g))
\]

Grouping steps left-to-right or right-to-left preserves the order `f` then `g`, so for **pure, valid callbacks sharing the same error type**, both sides are equivalent.

In Java:

```java
Function<Integer, Result<Integer, OrderError>> f =
    n -> n >= 0
        ? Result.ok(n + 1)
        : Result.err(OrderError.of(
            ErrorCode.INVALID_QUANTITY, "quantity"
        ));

Function<Integer, Result<Integer, OrderError>> g =
    n -> n % 2 == 0
        ? Result.ok(n / 2)
        : Result.err(OrderError.of(
            ErrorCode.INVALID_QUANTITY, "quantity"
        ));

Result<Integer, OrderError> m = Result.ok(3);

Result<Integer, OrderError> left =
    m.flatMap(f).flatMap(g);

Result<Integer, OrderError> right =
    m.flatMap(n -> f.apply(n).flatMap(g));

// Both left and right equal Ok(2).
```

**The law does not permit swapping `f` and `g`**. It only permits changing **parenthesization** of chained steps without changing semantics.

## 27. Writing Tests for All Three Laws Across Multiple States

Place this test method inside `ResultFlatMapPractice`, where nested types are accessible:

```java
static void checkMonadLaws() {
    Function<Integer, Result<Integer, OrderError>> f =
        n -> n >= 0
            ? Result.ok(n + 1)
            : Result.err(OrderError.of(
                ErrorCode.INVALID_QUANTITY, "quantity"
            ));

    Function<Integer, Result<Integer, OrderError>> g =
        n -> n % 2 == 0
            ? Result.ok(n / 2)
            : Result.err(OrderError.of(
                ErrorCode.INVALID_QUANTITY, "quantity"
            ));

    java.util.List<Result<Integer, OrderError>> cases =
        java.util.Arrays.asList(
        Result.<Integer, OrderError>ok(0),
        Result.<Integer, OrderError>ok(3),
        Result.<Integer, OrderError>err(
            OrderError.of(
                ErrorCode.INVALID_QUANTITY, "quantity"
            )
        )
    );

    for (Result<Integer, OrderError> m : cases) {
        check(
            m.flatMap(Result::ok).equals(m),
            "Monad right identity"
        );

        check(
            m.flatMap(f).flatMap(g)
                .equals(
                    m.flatMap(n -> f.apply(n).flatMap(g))
                ),
            "Monad associativity"
        );
    }

    for (int a : new int[] {-1, 0, 3, 4}) {
        check(
            Result.<Integer, OrderError>ok(a)
                .flatMap(f)
                .equals(f.apply(a)),
            "Monad left identity"
        );
    }
}
```

**Java 8 note:** use `List<Result<Integer,OrderError>>` rather than a generic array to avoid unchecked array creation. Put this test method inside the main example class and invoke `checkMonadLaws()` from `main` to run these extra checks.

### Law Tests Do Not Replace Business Tests

An implementation can obey all three Monad laws while **`parseQuantity` is still broken** because it accepts negative numbers. Combine:

- `Result` law tests for **chaining mechanics**.
- Unit tests per function (`normalizeSku`, `parseQuantity`, ...).
- End-to-end use-case tests for **error precedence and quote totals**.
- Integration tests for **real snapshots and I/O**.

## 28. Verifying Callbacks Do Not Run on `Err`

Algebraic laws using pure callbacks may **miss operational bugs** in callback invocation counts, since invoking a pure function twice can still yield the same value.

A test can use a local counter:

```java
AtomicInteger count = new AtomicInteger(0);

Result<Integer, String> invalid =
    Result.err("STOP");

Result<Integer, String> output =
    invalid.flatMap(n -> {
        count.incrementAndGet();
        return Result.ok(n + 1);
    });

if (count.get() != 0) {
    throw new AssertionError(
        "flatMap invoked callback on Err"
    );
}
```

Here `count` is **used solely in tests** to verify the short-circuit contract. Never put `AtomicInteger` inside domain functions and claim they remain pure.

Another variant checks `Ok`:

```java
Result.<Integer, String>ok(3)
    .flatMap(n -> {
        count.incrementAndGet();
        return Result.ok(n * 2);
    });
```

After this call, in an eager implementation like our sample, the counter increments once. **That is the operational contract of this illustrative type**, not something guaranteed solely by the name `flatMap` across lazy or asynchronous effect libraries.

## 29. Error Type `E` Must Align or Be Explicitly Converted

A chain may call APIs returning **different error types**:

```text
parseInput : String -> Result<Integer, ParseError>
loadUser   : Integer -> Result<User, DatabaseError>
```

With our `Result<T,E>`, `flatMap` preserves `E`, so you cannot chain those two directly without converting error types.

One design maps both errors to a shared application error type:

```text
ParseError     -> ApplicationError
DatabaseError  -> ApplicationError
```

Then:

```java
Result<Integer, ApplicationError> parsed =
    parseInput(raw).mapError(
        parseError -> ApplicationError.fromParse(parseError)
    );
```

and the next callback returns `Result<User, ApplicationError>`:

```java
Result<User, ApplicationError> user =
    parsed.flatMap(id ->
        loadUser(id).mapError(
            dbError -> ApplicationError.fromDb(dbError)
        )
    );
```

`ParseError`, `DatabaseError`, `ApplicationError`, `User`, `parseInput`, and `loadUser` in these snippets are illustrative placeholders, absent from the full Java 8 program.

**Never "fix generics" with raw `Result<?, ?>` casts or `Object` errors.** A shared error type should have explicit variants/codes preserving all information upper layers need. Infrastructure errors still need `cause`, correlation IDs, or structured reporting.

## 30. When Lambda Nesting Grows Deep: Use Intermediate Value Objects

For short chains, nested lambdas work well. With many steps, group already-validated values:

```java
final class ValidatedOrder {
    final Product product;
    final int quantity;

    ValidatedOrder(Product product, int quantity) {
        this.product = product;
        this.quantity = quantity;
    }
}
```

A helper combining two steps:

```java
static Result<ValidatedOrder, OrderError> validateOrder(
    CatalogSnapshot catalog,
    String sku,
    int quantity
) {
    return catalog.findProduct(sku)
        .flatMap(product ->
            ensureStock(product, quantity)
                .map(valid ->
                    new ValidatedOrder(valid, quantity)
                )
        );
}
```

Then:

```java
Result<Quote, OrderError> result =
    normalizeSku(request.rawSku)
        .flatMap(sku ->
            parseQuantity(request.quantityText)
                .flatMap(qty ->
                    validateOrder(catalog, sku, qty)
                )
        )
        .flatMap(order ->
            parseCoupon(request.couponText)
                .flatMap(bps ->
                    calculateQuote(
                        order.product,
                        order.quantity,
                        bps
                    )
                )
        );
```

This lets **function signatures document validated data**. If `ValidatedOrder` carries strict invariants, avoid letting external callers construct invalid instances directly; here it is simply an internal helper.

### When Should You Keep `if/else` Instead of Forcing `flatMap`?

When a workflow mixes many side effects, transaction compensation, complex error recovery, or async steps needing cancellation/retries, an **explicit imperative application service** is often clearer than deeply nested lambdas. Keeping domain rules in pure functions still preserves testability without forcing functional syntax at every layer.

## 31. Hands-On Lab: Rebuild the Chain Stage by Stage

Cover up section 13's complete program and practice stage by stage. At each stage, write **function signatures, error cases, and tests** before wiring into the pipeline.

| Stage | Task | Completion Criterion |
| --- | --- | --- |
| A | Implement `Result.ok`, `Result.err`, `map` | `Err.map(f)` does not run `f` |
| B | Implement `flatMap` | `Ok(2).flatMap(f)` equals `f(2)` |
| C | Implement `parseQuantity` | `"0"`, `"abc"`, `"1001"` return error |
| D | Implement `CatalogSnapshot.findProduct` | Missing SKU returns `UNKNOWN_PRODUCT` |
| E | Implement `quote` | Accurate total and first error |
| F | Add `parseCoupon` | Bad code returns `INVALID_COUPON` |
| G | Add overflow check | `Long.MAX_VALUE × 2` rejected |
| H | Add `mapError`/`fold` | Converts errors and handles both branches |
| I | Implement `traverse` | Stops at first failing element |
| J | Verify three Monad laws | Left/right identity, associativity |

### Stage A: Checking State and Immutability

```text
Ok(5).isOk()          = true
Err(e).isOk()         = false
Ok(5).map(x -> x + 1) = Ok(6)
Err(e).map(x -> x + 1)= Err(e)
```

With our type, both `Result.ok(null)` and `Result.err(null)` are **rejected**. That policy prevents ambiguous states, while requiring callbacks never to return `null`.

### Stage B: Trying a Fallible Function

```java
static Result<Integer, OrderError> plusOneIfPositive(int n) {
    return n > 0
        ? Result.ok(n + 1)
        : Result.err(OrderError.of(
            ErrorCode.INVALID_QUANTITY, "quantity"
        ));
}
```

Given `Ok(3)`, `flatMap(plusOneIfPositive)` yields `Ok(4)`; given a source `Err`, the callback does not run. Once clear, chaining the 6 quote steps is just applying the same rule repeatedly.

### Stage C: Input Matrix to Test

```text
SKU       = null, "", "  book-1 "
Quantity  = null, "", "-3", "0", "3", "1001", "abc"
Coupon    = null, "", "WELCOME10", "BAD"
```

Write down **which stage stops first** and the **expected error code**, then compare with the complete program. Reordering stages changes the first error code even while individual validations remain accurate.

## 32. Practice Exercises and Sample Solutions

### Exercise 1. Distinguish `map` and `flatMap`

Given `parse: String -> Result<Integer,E>` and `r: Result<String,E>`, which operation produces `Result<Integer,E>`?

**Answer:** `r.flatMap(parse)`. `r.map(parse)` produces `Result<Result<Integer,E>,E>`.

### Exercise 2. Predict Value on Early Failure

```java
Result.<Integer, String>err("STOP")
    .map(n -> n * 2)
    .flatMap(n -> Result.ok(n + 1));
```

**Answer:** `Err("STOP")`, with zero callbacks invoked.

### Exercise 3. Predict Value on Success Chain

```java
Result.<Integer, String>ok(3)
    .map(n -> n * 2)
    .flatMap(n -> Result.ok(n + 1));
```

**Answer:** `Ok(7)`.

### Exercise 4. Why Is `Optional.empty()` Insufficient?

A parser must distinguish empty strings, negative numbers, and out-of-range numbers.

**Answer:** `Optional.empty()` retains no cause. `Result<Integer,ParseError>` can carry `EMPTY`, `NON_POSITIVE`, and `OUT_OF_RANGE`.

### Exercise 5. Write a Positive-Integer Parser

**Sample answer:**

```java
static Result<Integer, String> positiveInt(String raw) {
    if (raw == null) return Result.err("MISSING");
    try {
        int n = Integer.parseInt(raw.trim());
        return n > 0
            ? Result.ok(n)
            : Result.err("NON_POSITIVE");
    } catch (NumberFormatException ex) {
        return Result.err("INVALID_NUMBER");
    }
}
```

This illustrates a helper within a scope that defines `Result`.

### Exercise 6. What If a Mapper Returns `null`?

How does `Result.ok("A").map(x -> null)` behave?

**Answer:** `Result.ok(null)` violates the type's contract and throws `NullPointerException`; it does not automatically become `Err`.

### Exercise 7. What If a `flatMap` Callback Returns `null`?

**Answer:** `NullPointerException`, because the callback must return a non-null `Result`. Return `Result.err(...)` for expected failures.

### Exercise 8. Quantity `"1001"`

The lesson maximum is `1000`; which stage stops?

**Answer:** `parseQuantity` returns `INVALID_QUANTITY`, before stock lookup even runs.

### Exercise 9. Missing SKU and Bad Coupon

```text
sku = "MISSING"
quantity = "3"
coupon = "BAD"
```

**Answer:** `UNKNOWN_PRODUCT`. `findProduct` fails before `parseCoupon`, and trailing callbacks do not run.

### Exercise 10. Insufficient Stock

`available=5`, requested quantity `6`.

**Answer:** `ensureStock` returns `INSUFFICIENT_STOCK`; quote is not calculated.

### Exercise 11. Discount Calculation

Unit price `2000` cents, quantity `4`, `10%` off.

**Answer:** `subtotal=8000`, `discount=800`, `total=7200` cents.

### Exercise 12. Overflow Check

Price `Long.MAX_VALUE`, quantity `2`.

**Answer:** `Math.multiplyExact` throws `ArithmeticException`, which `calculateQuote` turns into `Err(AMOUNT_OVERFLOW)`.

### Exercise 13. Does `mapError` Run on `Ok`?

**Answer:** No. `Ok(3).mapError(f)` remains `Ok(3)`; `f` runs only on errors.

### Exercise 14. Use `fold` to Format a `Result` as a String

**Answer:**

```java
String message = result.fold(
    n -> "VALUE=" + n,
    err -> "ERROR=" + err
);
```

`fold` requires the caller to supply both branches.

### Exercise 15. Why Doesn't `Result` Roll Back an Email?

**Answer:** Side effects executed prior to `Err` are not undone by `flatMap`. Business-level transactions, compensation, or idempotency are needed.

### Exercise 16. Why Not Catch `Throwable` and Return a Generic `Err`?

**Answer:** It can swallow fatal errors, lose causes, and equate bugs with expected data failures. Translate only well-defined failure modes.

### Exercise 17. Output of `sequence`

```text
[Ok(1), Err("STOP"), Ok(3)]
```

**Answer:** `Err("STOP")`, not `Ok([1,3])`.

### Exercise 18. Does `traverse` Run Elements After an Error?

Given `["1","bad","3"]` where the parser turns invalid format into `Err` at `"bad"`.

**Answer:** In section 22's helper, `"3"` **never** invokes the mapper because the loop returns immediately on the first `Err`.

### Exercise 19. Why Can `map2(first(), second())` Run Both?

**Answer:** Java evaluates arguments before invoking the method. If computing `second()` has side effects, it already ran even when `first()` returned `Err`. Use `first().flatMap(a -> second().map(...))` when step two must truly be deferred.

### Exercise 20. When to Choose `Validation`?

A form has three independent fields and the user wants to see **all three errors**.

**Answer:** Use error-accumulating Validation/Applicative; `Result`/`flatMap` stops at the first error.

### Exercise 21. Does Monad Associativity Allow Reordering Steps?

**Answer:** No. `m.flatMap(f).flatMap(g)` can be regrouped as `m.flatMap(x -> f(x).flatMap(g))` for pure, type-compatible callbacks; you cannot swap `g` before `f`.

### Exercise 22. Same Request, Different Snapshots

Two quotes with the same `OrderRequest` and two different `CatalogSnapshot`s yield different totals. Does that prove `quote` has side effects?

**Answer:** No. The snapshot is **part of the input**, so the two calls did not actually receive identical inputs.

### Exercise 23. Is Wrapping DB Errors into `UNKNOWN_PRODUCT` Correct?

**Answer:** Wrong on DB timeouts or connection drops, because infrastructure outages do not mean the SKU does not exist. Separate infrastructure failures and preserve cause/context at the boundary.

### Exercise 24. Must You Always Replace `Optional` with `Result`?

**Answer:** No. `Optional` suffices when absence needs no explanation. Use `Result` when callers need **the failure kind** to react differently.

### Exercise 25. Deeply Nested Lambdas

What should you do when 15 `flatMap` steps nest deeply?

**Answer:** Extract named helpers and intermediate value objects, keep pure logic testable, and orchestrate I/O in a clear service. Never force an entire workflow into one giant expression.

### Exercise 26. First Error Code on an Input Failing Three Fields

```text
sku = ""
quantity = "abc"
coupon = "BAD"
```

**Answer:** `INVALID_SKU`, because SKU normalization stops before subsequent steps.

## 33. Design Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `map` with `Result`-returning function | Nested `Result<Result<...>>` | `flatMap` |
| Using `flatMap` with function returning `U` | Type mismatch | `map` |
| Callback returns `null` | Violates `Result` contract | Return valid `Ok`/`Err` |
| Calling `value()` on `Err` | `IllegalStateException` | `map`, `flatMap`, `fold` |
| Catching all `Throwable` into `Err` | Masks critical bugs/errors | Handle expected failure types |
| Using `"bad"` as the sole error info | Unknown field/code | Structured error type |
| Omitting overflow checks | Silent wrong arithmetic | `Math.multiplyExact` or suitable numeric policy |
| Querying DB inside `flatMap` and calling it "pure" | Hidden side effects | Separate boundary/snapshot |
| Equating DB timeout with missing SKU | Wrong feedback | Distinct system vs. domain errors |
| `map2` receiving two I/O expressions | Both may have executed | Intentional lazy/effectful coordination |
| Assuming `flatMap` collects all errors | Only gets first error | `Validation` |
| Retrying a write arbitrarily | Risks duplicate effects | Idempotency/transactions |
| Mutating objects inside inputs | Loses determinism | Immutability/snapshots |
| Unbounded live-data cache | Stale data, memory leak | Freshness and eviction |
| Testing only happy paths | Misses short-circuit bugs | Error matrix and boundary tests |

## 34. Acceptance Test Matrix

Against the catalog in the Java 8 program:

| ID | SKU | Quantity | Coupon | Result |
| --- | --- | --- | --- | --- |
| T01 | `" book-1 "` | `"3"` | `"WELCOME10"` | `Ok(total=2700)` |
| T02 | `"BOOK-1"` | `"2"` | `""` | `Ok(total=2000)` |
| T03 | `null` | `"3"` | `""` | `Err(INVALID_SKU)` |
| T04 | `" "` | `"3"` | `""` | `Err(INVALID_SKU)` |
| T05 | `"BOOK-1"` | `null` | `""` | `Err(INVALID_QUANTITY)` |
| T06 | `"BOOK-1"` | `"0"` | `""` | `Err(INVALID_QUANTITY)` |
| T07 | `"BOOK-1"` | `"-1"` | `""` | `Err(INVALID_QUANTITY)` |
| T08 | `"BOOK-1"` | `"abc"` | `""` | `Err(INVALID_QUANTITY)` |
| T09 | `"BOOK-1"` | `"1001"` | `""` | `Err(INVALID_QUANTITY)` |
| T10 | `"MISSING"` | `"3"` | `""` | `Err(UNKNOWN_PRODUCT)` |
| T11 | `"BOOK-1"` | `"6"` | `""` | `Err(INSUFFICIENT_STOCK)` |
| T12 | `"BOOK-1"` | `"3"` | `"BAD"` | `Err(INVALID_COUPON)` |
| T13 | `"LUX"` | `"2"` | `""` | `Err(AMOUNT_OVERFLOW)` |
| T14 | `" "` | `"abc"` | `"BAD"` | `Err(INVALID_SKU)` |
| T15 | `"BOOK-1"` | `"1"` | `null` | `Ok(total=1000)` |

T14 tests **error precedence**. T13 tests overflow instead of silent `long` wraparound. Beyond individual cases, assert invariants on **Ok results**:

```text
subtotal >= 0
discount >= 0
discount <= subtotal
total = subtotal - discount
total >= 0
```

This illustrative program **enforces invariants only when returning Ok**; operations return `Err` when an arithmetic step cannot be represented.

## 35. Extension: When Is `Result` Not Enough?

| Requirement | Usually Suitable Approach |
| --- | --- |
| Presence/absence without needing a reason | `Optional<T>` |
| Success or failure with an error code | `Result<T,E>` |
| Next step needs previous output | `flatMap` |
| Transformation `T -> U` with no expected errors | `map` |
| Collect all errors across independent fields | Validation/Applicative |
| Combine multiple `Result`s in a list | `traverse`/`sequence` |
| DB, network, clock calls | Adapter/application service or effect abstraction |
| Asynchronous operations | `CompletableFuture` or suitable async library |
| Safe inventory updates | Transactions/conditional updates/versions |
| Complex multi-effect workflows | Explicit service, potentially imperative syntax |

What matters is not "the more lambdas, the more functional." The goal is **explicit data and failure states, clear ownership of side effects, and pure transformations that are easy to test and compose**.

## 36. Submission Checklist

1. Are `Ok` and `Err` branches both implemented cleanly?
2. Is the `null` policy explicitly decided?
3. Does `map` run the callback only on `Ok`?
4. Does `flatMap` flatten `Result` and preserve `Err`?
5. Does `mapError` transform only the error branch?
6. Does `fold` handle both branches?
7. Do stages have clear input/output/error signatures?
8. Are validations named after domain concepts?
9. Do errors carry codes and relevant fields?
10. Is dependency order accurate?
11. After `Err`, do trailing callbacks stay uninvoked?
12. Are tests checking the difference between `map` and `flatMap`?
13. Are null, blank, negative, and malformed inputs tested?
14. Is missing SKU tested?
15. Is insufficient snapshot stock tested?
16. Are missing, valid, and invalid coupons tested?
17. Is overflow tested?
18. Are rounding and money-domain limits stated?
19. Is the first error by stage order tested?
20. Is `Validation` used when multiple independent errors are needed?
21. Are all three Monad laws verified?
22. Are short-circuiting and callback invocation counts tested?
23. Are bugs, domain errors, and I/O errors distinguished?
24. Have you avoided catching all exceptions into one generic code?
25. Is `CatalogSnapshot` immutable per contract?
26. Do you account for snapshots not guaranteeing DB transaction consistency?
27. Are idempotency and transactions present when writing?
28. Does `sequence` recognize that elements were already constructed beforehand?
29. Are helpers or value objects extracted to avoid deep lambda nesting?
30. After refactoring, do outputs and error precedence match?

## 37. Summary: Pick the Right Combinator for the Job

```text
T -> U:
    map
    transform the value inside Ok

T -> Result<U,E>:
    flatMap
    chain fallible computations and short-circuit on Err

E -> F:
    mapError
    translate error type or representation

Result<T,E> -> R:
    fold
    handle both branches at the boundary
```

**Conclusion:** `Result` turns expected failures into **typed data**; `flatMap` chains dependent computations without nesting `Result`s or dropping errors. Thanks to the Monad laws, we can reason safely about **how chained steps group** when callbacks are pure and valid. Still, `flatMap` does not catch exceptions automatically, does not collect independent errors, and does not roll back I/O. Good Java design keeps **formulas and validations** inside a testable core, uses `Result` for modeled failure branches, and lets **services/adapters** manage real effects like databases, concurrency, retries, and transactions. That is pragmatic functional programming: **explicit types, explicit errors, explicit dependencies, and controlled side effects**.
