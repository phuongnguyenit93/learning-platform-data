# Designing a Domain Model Library with Sealed Types and Pattern Matching

A **domain model library** expresses business concepts, states, and rules as Java types that other applications can consume. If the design relies solely on `String`, `Map<String, Object>`, and a slew of boolean flags, callers can easily construct invalid states or overlook a business variant.

In **Java 27**, three groups of stabilized language features can be combined:

- **`record`** to represent data values with explicit components; records provide a constructor, accessors, `equals`, `hashCode`, and `toString` by contract.
- **`sealed interface` / `sealed class`** to restrict the permitted direct variants of a domain type.
- **Pattern matching** in `switch`, `instanceof`, and **record patterns** to handle variants with clear code whose coverage (*exhaustiveness*) is checked by the compiler.

This lesson belongs to the **Integration Projects** chapter of the **Java 27 and Related Topics** course. We will build a **payment quoting library** independent of HTTP, databases, and frameworks: modeling payment methods, delivery options, quote requests, and accepted/rejected outcomes; writing business logic, a Java Platform Module System (JPMS) module, a client application calling the library, tests, and a release workflow.

**Modern scope:** `sealed` has been final since Java 17 (JEP 409); record patterns and pattern matching for `switch` have been final since Java 21 (JEP 440/441); unnamed patterns (`_`) have been final since Java 22 (JEP 456). The examples use no preview features and compile with `javac --release 27` without `--enable-preview`. **Primitive type patterns as top-level cases remain preview in Java 27**; this lesson does not use them.

## 1. Problem Statement and Domain Boundaries

Suppose a commerce system needs a **quote before capturing payment**:

- Payment methods are **card**, **bank transfer**, or **digital wallet**.
- Delivery options are **digital product** or **physical shipping**.
- Each method has a different processing fee.
- Physical shipping supports only a specific country in the example.
- Digital wallets have a quote limit; when exceeded, the outcome is a **rejection with a reason**, not a crash.
- The library only **computes quotes**; it never actually charges money, stores card tokens, sends emails, or calls payment APIs.

The goal is an API design that guides callers to construct valid types:

```java
// Intent can be expressed clearly right at the API boundary.
new Request(
    new OrderId("ORD-001"),
    new Money(12_000),              // USD 120.00, in cents
    new Card("4242"),               // Only the last 4 digits, not the PAN
    new Physical(new Address("US", "94105"))
);
```

Instead of an error-prone API:

```java
// Avoid APIs that blur states and units.
quote("ORD-001", 120, "CARD", "US", true, false, null);
```

The latter makes the meaning of `120`, the relationship among booleans, and state validity depend on comments or scattered runtime checks.

### Domain Model Diagram

```mermaid
flowchart TD
    REQ["Request"] --> ID["OrderId"]
    REQ --> MONEY["Money (USD cents)"]
    REQ --> PM["PaymentMethod (sealed)"]
    PM --> CARD["Card"]
    PM --> BANK["BankTransfer"]
    PM --> WALLET["Wallet"]
    REQ --> DELIVERY["Delivery (sealed)"]
    DELIVERY --> DIG["Digital"]
    DELIVERY --> PHYS["Physical(Address)"]
    REQ --> ENGINE["Checkout.quote(...)"]
    ENGINE --> OUT["Outcome (sealed)"]
    OUT --> OK["Accepted(Quote)"]
    OUT --> NO["Rejected(Rejection)"]
    NO --> REASON["Rejection (sealed)"]
    REASON --> REGION["UnsupportedDestination"]
    REASON --> LIMIT["WalletLimit"]
```

This structure deliberately **closes** the sets of business variants owned by the library, while letting users supply values like order IDs, addresses, and monetary amounts through validating record constructors.

## 2. Why Are Sealed Types Suited to Finite Variant Sets?

An ordinary interface can be implemented by external code:

```java
interface PaymentMethod {}

final class Card implements PaymentMethod {}
// A third-party library can still implement PaymentMethod.
```

If the fee calculator only knows about Card/BankTransfer/Wallet, an unexpected subtype can fall into a `default` branch or an incomplete `if/else` chain.

With `sealed`, the library explicitly declares which subtypes are **permitted to exist**:

```java
public sealed interface PaymentMethod
        permits Card, BankTransfer, Wallet {
}
```

Direct subtypes must satisfy the following conditions:

| Keyword/Type | Property | When to Use |
|---|---|---|
| `final class` | Cannot be subclassed further | Variant with its own state/behavior |
| `record` | Implicitly final; cannot be extended via inheritance | Data-oriented variant with clear components |
| `sealed class/interface` | Further restricts its direct subtypes | Multi-level hierarchy |
| `non-sealed class/interface` | Reopens extension on this branch | External extension point needed |

In a **named module**, `permits` subtypes must reside in the **same module** as the sealed type; in an **unnamed module**, they must be in the same package. Here, all variants reside in the same named module `com.example.checkout`, so an external module cannot define an extra `PaymentMethod`.

### Sealed Does Not Replace Validation

`sealed` restricts the **types of variants**, but does not guarantee valid field data:

```java
record Card(String lastFour) implements PaymentMethod {}
```

Without validation, a caller can still construct `new Card(null)` or `new Card("invalid")`. Invariants must be checked directly in the constructor.

## 3. Records and Model Invariants

Records fit values whose **business identity lies in their data**, such as a monetary amount, an address, or an immutable request.

A record does not automatically make data valid:

```java
record Money(long cents) {
    public Money {
        if (cents < 0) {
            throw new IllegalArgumentException("Cents must be >= 0");
        }
    }
}
```

This is a **compact canonical constructor**. The `cents` parameter is validated before Java assigns it to the component field. Records are **shallowly immutable**: record fields cannot be reassigned after construction, though if a component references a mutable `List`, the inner object can still be mutated.

### Why Choose `long cents` in the Example?

In this program, `Money(long cents)` is defined to **represent only USD with two decimal places**:

- `new Money(12_000)` means USD 120.00.
- `new Money(25)` means USD 0.25.
- Never use `double` to compute cents.
- Use `Math.addExact` to detect overflow during addition.
- Percentage fees are computed using `BigDecimal` and rounded to **whole cents** under a declared rule.

This is a **choice for the exercise**, not a Money definition for all currencies. JPY has 0 decimal places, and some currencies have different rules; if expanding to multi-currency, model the currency and scale/rounding policy explicitly rather than assuming two digits.

### Validate Early, Report Errors at the Right Layer

- Constructors of `OrderId`, `Card`, `Address`: reject **contract-violating object construction** with `IllegalArgumentException` or `NullPointerException`.
- `Checkout.quote`: returns `Rejected` when a request is structurally valid but **does not satisfy business rules**.
- Programming/infrastructure faults (such as arithmetic overflow from unbounded input): do not turn them into a "customer rejected" outcome unless a matching domain rule exists.

Do not use exceptions for ordinary business outcomes: "country X is unsupported" or "wallet exceeds limit" are **typed results** that can be returned explicitly.

## 4. Designing the Library's Public API

To make the example easy to copy into a small project and compile, the lesson places the public types as **nested records and nested sealed interfaces** inside the public class `Checkout`. They are still public API; callers can `import com.example.checkout.Checkout.*`.

In a larger library, you can split them into multiple top-level types in their own files while keeping the same `permits` relationships and module export rules.

### Project Structure

```text
checkout-workspace/
└── src/
    ├── com.example.checkout/
    │   ├── module-info.java
    │   └── com/
    │       └── example/
    │           └── checkout/
    │               └── Checkout.java
    └── com.example.app/
        ├── module-info.java
        └── com/
            └── example/
                └── app/
                    └── Main.java
```

**Library module** `src/com.example.checkout/module-info.java`:

```java
module com.example.checkout {
    exports com.example.checkout;
}
```

There is no need to declare `requires java.base` because every module implicitly reads `java.base`. Only the package containing the public API is exported; private implementation packages (if added in the future) can remain encapsulated.

### Library Source Code — Checkout.java

Save at `src/com.example.checkout/com/example/checkout/Checkout.java`:

```java
package com.example.checkout;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import java.util.Objects;

public final class Checkout {

    private Checkout() {}

    // The exercise only supports USD, stored as integer cents.
    public record Money(long cents) {
        public static final Money ZERO = new Money(0);

        public Money {
            if (cents < 0) {
                throw new IllegalArgumentException(
                    "Amount must not be negative"
                );
            }
        }

        public Money plus(Money other) {
            Objects.requireNonNull(other, "other");
            return new Money(Math.addExact(cents, other.cents));
        }

        @Override
        public String toString() {
            return "USD " + BigDecimal.valueOf(cents, 2)
                                     .toPlainString();
        }
    }

    public record OrderId(String value) {
        public OrderId {
            Objects.requireNonNull(value, "value");
            value = value.strip();
            if (!value.matches("[A-Za-z0-9-]{3,40}")) {
                throw new IllegalArgumentException("Invalid OrderId format");
            }
        }
    }

    // Only the three defined methods may implement this.
    public sealed interface PaymentMethod
            permits Card, BankTransfer, Wallet {}

    public record Card(String lastFour) implements PaymentMethod {
        public Card {
            if (lastFour == null
                    || !lastFour.matches("[0-9]{4}")) {
                throw new IllegalArgumentException(
                    "Store only the exact last 4 digits of the card"
                );
            }
        }
    }

    public record BankTransfer(String reference)
            implements PaymentMethod {
        public BankTransfer {
            Objects.requireNonNull(reference, "reference");
            reference = reference.strip();
            if (reference.isEmpty()) {
                throw new IllegalArgumentException(
                    "Bank transfer reference must not be empty"
                );
            }
        }
    }

    public record Wallet(String provider) implements PaymentMethod {
        public Wallet {
            Objects.requireNonNull(provider, "provider");
            provider = provider.strip();
            if (provider.isEmpty()) {
                throw new IllegalArgumentException(
                    "Wallet provider name must not be empty"
                );
            }
        }
    }

    // Two delivery options form a closed set of variants.
    public sealed interface Delivery permits Digital, Physical {}

    public record Digital(String email) implements Delivery {
        public Digital {
            Objects.requireNonNull(email, "email");
            email = email.strip();
            if (email.isEmpty()) {
                throw new IllegalArgumentException(
                    "Digital delivery address must not be empty"
                );
            }
            // Real email verification requires a separate layer/standard.
        }
    }

    public record Address(String countryCode, String postalCode) {
        public Address {
            Objects.requireNonNull(countryCode, "countryCode");
            Objects.requireNonNull(postalCode, "postalCode");

            countryCode = countryCode.strip()
                                     .toUpperCase(Locale.ROOT);
            postalCode = postalCode.strip();

            if (!countryCode.matches("[A-Z]{2}")
                    || postalCode.isEmpty()) {
                throw new IllegalArgumentException(
                    "Invalid address information"
                );
            }
        }
    }

    public record Physical(Address address) implements Delivery {
        public Physical {
            Objects.requireNonNull(address, "address");
        }
    }

    public record Request(
            OrderId orderId,
            Money subtotal,
            PaymentMethod payment,
            Delivery delivery) {
        public Request {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(subtotal, "subtotal");
            Objects.requireNonNull(payment, "payment");
            Objects.requireNonNull(delivery, "delivery");
        }
    }

    public record Quote(
            OrderId orderId,
            Money subtotal,
            Money processingFee,
            Money shippingFee,
            Money total) {
        public Quote {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(subtotal, "subtotal");
            Objects.requireNonNull(processingFee, "processingFee");
            Objects.requireNonNull(shippingFee, "shippingFee");
            Objects.requireNonNull(total, "total");

            Money expected = subtotal.plus(processingFee)
                                     .plus(shippingFee);
            if (!expected.equals(total)) {
                throw new IllegalArgumentException(
                    "Total does not match components"
                );
            }
        }
    }

    public sealed interface Outcome permits Accepted, Rejected {}

    public record Accepted(Quote quote) implements Outcome {
        public Accepted {
            Objects.requireNonNull(quote, "quote");
        }
    }

    public record Rejected(Rejection reason) implements Outcome {
        public Rejected {
            Objects.requireNonNull(reason, "reason");
        }
    }

    public sealed interface Rejection
            permits UnsupportedDestination, WalletLimit {}

    public record UnsupportedDestination(String countryCode)
            implements Rejection {
        public UnsupportedDestination {
            Objects.requireNonNull(countryCode, "countryCode");
        }
    }

    public record WalletLimit(Money maximum) implements Rejection {
        public WalletLimit {
            Objects.requireNonNull(maximum, "maximum");
        }
    }

    public static Outcome quote(Request request) {
        Objects.requireNonNull(request, "request");

        // Digital(_) is an unnamed record pattern, stable since Java 22.
        return switch (request.delivery()) {
            case Digital(_) ->
                calculate(request, Money.ZERO);

            // Guard 'when' specifically selects addresses in US.
            case Physical(Address(String country, _))
                    when country.equals("US") ->
                calculate(request, new Money(500));

            // This branch covers all remaining Physical cases.
            case Physical(var address) ->
                new Rejected(
                    new UnsupportedDestination(address.countryCode())
                );
        };
    }

    private static Outcome calculate(Request request, Money shipping) {
        // Exceeding USD 100.00 is a business rejection outcome.
        if (request.payment() instanceof Wallet(_)
                && request.subtotal().cents() > 10_000L) {
            return new Rejected(new WalletLimit(new Money(10_000)));
        }

        Money processingFee = switch (request.payment()) {
            case Card(_) ->
                percentage(request.subtotal(), "0.02");
            case BankTransfer(_) ->
                Money.ZERO;
            case Wallet(_) ->
                new Money(25);
        };

        Money total = request.subtotal()
                             .plus(processingFee)
                             .plus(shipping);

        return new Accepted(new Quote(
            request.orderId(),
            request.subtotal(),
            processingFee,
            shipping,
            total
        ));
    }

    private static Money percentage(Money base, String rate) {
        long roundedCents = BigDecimal.valueOf(base.cents())
            .multiply(new BigDecimal(rate))
            .setScale(0, RoundingMode.HALF_UP)
            .longValueExact();

        return new Money(roundedCents);
    }

    public static String describe(Outcome outcome) {
        Objects.requireNonNull(outcome, "outcome");

        return switch (outcome) {
            case Accepted(var quote) ->
                "ACCEPTED " + quote.orderId().value()
                    + ": subtotal=" + quote.subtotal()
                    + ", processing=" + quote.processingFee()
                    + ", shipping=" + quote.shippingFee()
                    + ", total=" + quote.total();

            case Rejected(var reason) -> switch (reason) {
                case UnsupportedDestination(var country) ->
                    "REJECTED: No shipping to " + country;
                case WalletLimit(var maximum) ->
                    "REJECTED: Wallet limit is " + maximum;
            };
        };
    }
}
```

**Intentional points in the code:**

1. `PaymentMethod`, `Delivery`, `Outcome`, and `Rejection` are all **closed variant sets**. The implementing records are implicitly final.
2. `Money` uses `long` cents and `Math.addExact`; the 2% fee uses `BigDecimal` with an explicit `HALF_UP` rule.
3. Constructors check invariants **that the model actually promises**; for example, `Digital` only checks for a non-empty string, without promising to verify that the email exists.
4. A valid `Request` can receive `Rejected`. Rejection is a **domain value**, not a programming exception.
5. `switch` over sealed types **has no `default`**. When a new variant is added and the client is recompiled, the compiler reports the missing branches.
6. `case Physical(Address(String country, _)) when ...` is a **nested record pattern with a guard**; `case Physical(var address)` covers all remaining cases, including when the guard does not hold.
7. `case Card(_)` avoids naming an unused component; this is the stabilized unnamed pattern syntax, not the primitive-pattern preview.

The fee rates and limits in the lesson are **exercise assumptions**, not fee rules of real banks, wallet providers, or payment processors.

## 5. Client Application Consuming the Library via JPMS

To establish a proper **library–client boundary**, place the application in a **different named module** rather than calling test code from the same class.

File `src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.checkout;
}
```

File `src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import com.example.checkout.Checkout;
import com.example.checkout.Checkout.*;

import java.util.List;

public final class Main {

    private Main() {}

    public static void main(String[] args) {
        var requests = List.of(
            new Request(
                new OrderId("ORD-001"),
                new Money(12_000),
                new Card("4242"),
                new Physical(new Address("US", "94105"))
            ),
            new Request(
                new OrderId("ORD-002"),
                new Money(5_500),
                new BankTransfer("TRF-100"),
                new Digital("buyer@example.test")
            ),
            new Request(
                new OrderId("ORD-003"),
                new Money(15_000),
                new Wallet("DEMO-WALLET"),
                new Digital("buyer@example.test")
            ),
            new Request(
                new OrderId("ORD-004"),
                new Money(3_000),
                new Card("1000"),
                new Physical(new Address("VN", "700000"))
            )
        );

        for (Request request : requests) {
            Outcome outcome = Checkout.quote(request);
            System.out.println(Checkout.describe(outcome));
        }
    }
}
```

Here `Main` knows only the **public API** exported by module `com.example.checkout`. It does not need to know how fees are calculated inside `Checkout.calculate` or which database API is called.

### Compiling and Running with JDK 27

From the `checkout-workspace` directory, with the source tree arranged as above:

```shell
# Compile both the library module and the client module.
javac --release 27 \
  --module-source-path src \
  -d out \
  -m com.example.checkout,com.example.app

# Run the application module, using the output directory as the module path.
java --module-path out \
  -m com.example.app/com.example.app.Main
```

`--release 27` forces the compiler to apply Java 27 language/API rules. No `--enable-preview` is needed. Module `com.example.app` can read the API of `com.example.checkout` because it declares `requires`; the library exposes its public package via `exports`.

Expected output:

```text
ACCEPTED ORD-001: subtotal=USD 120.00, processing=USD 2.40, shipping=USD 5.00, total=USD 127.40
ACCEPTED ORD-002: subtotal=USD 55.00, processing=USD 0.00, shipping=USD 0.00, total=USD 55.00
REJECTED: Wallet limit is USD 100.00
REJECTED: No shipping to VN
```

Explanation:

1. `ORD-001`: 2% of 12,000 cents is 240 cents, US shipping fee is 500 cents; total is 12,740 cents.
2. `ORD-002`: bank transfer has zero fee per the example rules, digital delivery has zero shipping; total remains 5,500 cents.
3. `ORD-003`: digital wallet with a 15,000-cent subtotal exceeds the 10,000-cent limit and returns `Rejected(WalletLimit)`; no `Quote` is created.
4. `ORD-004`: physical goods outside the US are rejected; no extra fees are calculated.

**The result is deterministic** given fixed data and policies in the source, independent of the network or clock. This is an illustrative quote, not an executed payment transaction.

### Why Use Two Modules Instead of Two Packages in the Same Module?

With the Java Platform Module System:

- `com.example.checkout` **exports** the required API surface.
- `com.example.app` has an explicit **requires** and cannot access `private` members of the library.
- The compiler enforces module boundaries and `permits` rules on sealed types.
- The library module can be packaged as a JAR and published separately, though changing versions requires considering **semantic versioning and client compatibility**.

Having modules does not make transactions secure or automatically generate serialization, authentication, or persistence mechanisms. Those are separate responsibilities.

## 6. Pattern Matching: Type Patterns, Record Patterns, and Guards

The three forms in the library serve distinct purposes.

### Type Pattern

Checks the type and binds a variable when the check succeeds:

```java
if (payment instanceof Checkout.Wallet wallet) {
    System.out.println("Provider = " + wallet.provider());
}
```

This is pattern matching with `instanceof`, as opposed to using `instanceof` followed by a manual cast:

```java
// Verbose and easy to cast to the wrong type.
if (payment instanceof Checkout.Wallet) {
    Checkout.Wallet wallet = (Checkout.Wallet) payment;
}
```

In Java 27, type patterns for **reference types** are stable and require no preview flag.

### Record Pattern

A record pattern deconstructs components after checking the shape:

```java
String summary = switch (delivery) {
    case Checkout.Digital(String email) ->
        "Send digital product to " + email;

    case Checkout.Physical(Checkout.Address(String country, _)) ->
        "Physical delivery in " + country;
};
```

`Checkout.Physical` contains `Address`, and `Address` contains `countryCode` and `postalCode`. The nested pattern extracts `country` directly; `_` ignores the unused postal code.

**Null data:** Standard type/record patterns do not match a `null` selector value. When a `switch` receives null without a `case null`, it normally throws `NullPointerException`. The constructors of `Request` and `Physical` guard the boundary for required fields.

### Guards When a Subtype Needs Additional Business Conditions

```java
return switch (request.delivery()) {
    case Digital(_) -> calculate(request, Money.ZERO);

    case Physical(Address(String country, _))
            when country.equals("US") ->
        calculate(request, new Money(500));

    case Physical(var address) ->
        new Rejected(
            new UnsupportedDestination(address.countryCode())
        );
};
```

Here `when` checks a condition **beyond the data type**. A guard does not make a branch exhaustive on its own: if only the US case existed without a fallback `Physical` case, the program would still have to handle unsupported addresses.

**Case ordering matters:** the guarded (narrower) branch must precede the general `Physical` branch. Placing the general branch first causes the subsequent case to fail compilation as *dominated* or never be selected.

### Is the Unnamed Pattern a Preview Feature?

Since Java 22, `_` in an unnamed pattern position is a **permanent** feature (JEP 456). For example:

```java
case Card(_) -> ...
```

means we care that the value is a `Card` variant, without needing the contents of `lastFour`. `_` here does **not** declare a Java variable named `_` that can be referenced later.

**Do not confuse** this with JEP 532 for primitive types in top-level patterns, `instanceof`, and `switch`. Those extensions are still **preview in JDK 27**. This lesson does not use them, so preview does not need to be enabled.

## 7. Exhaustive Switch: Compiler-Assisted Behavioral Invariants

Consider the sealed interface:

```java
public sealed interface PaymentMethod
        permits Card, BankTransfer, Wallet {}
```

The following snippet is **exhaustive**, without needing `default`:

```java
String kind = switch (method) {
    case Card(_) -> "card";
    case BankTransfer(_) -> "bank-transfer";
    case Wallet(_) -> "wallet";
};
```

If the library is modified to allow a new subtype, such as `GiftCard`, recompiling the corresponding `switch` code enables the compiler to report an error because not all variants are covered. This is a valuable property of **closed-world modeling**.

Conversely, the following loses that helpful warning:

```java
String kind = switch (method) {
    case Card(_) -> "card";
    case BankTransfer(_) -> "bank-transfer";
    default -> "other";
};
```

When `Wallet` or a future subtype is added, the code still compiles but can silently route the new business case into `other` without reviewers noticing.

### When Is `default` Appropriate?

`default` is not always wrong. It can be appropriate when:

- The input is genuinely an **open** set, such as `Object`, an external JSON field, or an unknown plugin.
- The business contract has a true, **intentionally designed** fallback branch.
- Backward compatibility must be preserved when encountering new extensions from external sources.

However, for a sealed hierarchy that the library **actively closes and owns**, you should generally handle every existing case and **not add `default` just to silence the compiler**.

### Compile-Time Exhaustiveness Still Faces Version Skew

If a client compiled against a library version with only three subtypes, while at runtime it loads a library version whose hierarchy has changed, an old exhaustive `switch` may fail to match the new subtype and throw `MatchException`. That is why **binary compatibility testing and consumer recompilation** are required when changing a public sealed hierarchy.

Thus: the compile-time benefit is substantial, but it does not mean new subtypes can be shipped without considering clients and deployment.

## 8. Result Type Design: Expected Failures vs. Exceptions

In the lesson, `Outcome` is a sealed interface:

```java
public sealed interface Outcome permits Accepted, Rejected {}

public record Accepted(Quote quote) implements Outcome {}
public record Rejected(Rejection reason) implements Outcome {}
```

For a structurally valid request, an unsupported country or exceeded wallet limit is an **outcome of business rules**. The client can handle it as:

```java
void render(Checkout.Outcome outcome) {
    switch (outcome) {
        case Checkout.Accepted(var quote) ->
            System.out.println("Total: " + quote.total());

        case Checkout.Rejected(var reason) ->
            System.out.println("Rejected: " + reason);
    }
}
```

By contrast, `new Money(-100)` violates a value object invariant and should be rejected immediately by the constructor. Do not create `Rejected(InvalidMoney)` if the `Money` API itself declares negative amounts disallowed: that belongs to **boundary parsing/validation**.

The library can expand `Rejection` with additional reasons as business needs evolve, though that expansion itself is an **API change affecting exhaustive consumers**.

### What Do `Outcome` Types Not Describe?

`Accepted(Quote)` does **not** mean "payment captured." If an asynchronous capture workflow is added later, separate concepts such as `PaymentAuthorization`, `CaptureResult`, idempotency keys, and payment states are required. Never conflate **quote** with **settlement** merely because both involve money.

A sound domain design states clearly **what each state commits to**, and does not imply commitments it has not carried out.

## 9. Framework-Free Testing

We can write a simple test program to verify rules using the public API. To use it within the JPMS example, add the file:

`src/com.example.app/com/example/app/SmokeTest.java`

```java
package com.example.app;

import com.example.checkout.Checkout;
import com.example.checkout.Checkout.*;

import java.util.Objects;

public final class SmokeTest {

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void equal(Object expected, Object actual) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                "Expected " + expected + " but got " + actual
            );
        }
    }

    private static void expectInvalid(Runnable action) {
        try {
            action.run();
            throw new AssertionError("Should throw IllegalArgumentException");
        } catch (IllegalArgumentException expected) {
            // PASS: constructor rejects invalid data.
        }
    }

    public static void main(String[] args) {
        var usCard = new Request(
            new OrderId("TEST-001"),
            new Money(12_000),
            new Card("4242"),
            new Physical(new Address("us", "94105"))
        );

        Outcome outcome = Checkout.quote(usCard);
        if (!(outcome instanceof Accepted(Quote quote))) {
            throw new AssertionError("US/card quote must be accepted");
        }

        equal(new Money(12_000), quote.subtotal());
        equal(new Money(240), quote.processingFee());
        equal(new Money(500), quote.shippingFee());
        equal(new Money(12_740), quote.total());

        // Record compact constructor normalized countryCode.
        equal("US", ((Physical) usCard.delivery())
            .address().countryCode());

        var bankDigital = new Request(
            new OrderId("TEST-002"),
            new Money(5_500),
            new BankTransfer("REF-01"),
            new Digital("buyer@example.test")
        );

        Outcome bankOutcome = Checkout.quote(bankDigital);
        check(bankOutcome instanceof Accepted,
              "Bank/digital must be accepted");

        var walletOverLimit = new Request(
            new OrderId("TEST-003"),
            new Money(15_000),
            new Wallet("DEMO"),
            new Digital("buyer@example.test")
        );

        Outcome walletOutcome = Checkout.quote(walletOverLimit);
        check(walletOutcome instanceof Rejected(WalletLimit _),
              "Wallet exceeding USD 100.00 must be rejected");

        var vnShipment = new Request(
            new OrderId("TEST-004"),
            new Money(3_000),
            new Card("1234"),
            new Physical(new Address("VN", "700000"))
        );

        check(
            Checkout.quote(vnShipment)
                instanceof Rejected(UnsupportedDestination _),
            "Unsupported country must be rejected"
        );

        expectInvalid(() -> new Money(-1));
        expectInvalid(() -> new Card("424242"));
        expectInvalid(() -> new OrderId("x"));

        // Do not silently overflow.
        try {
            new Money(Long.MAX_VALUE).plus(new Money(1));
            throw new AssertionError("Must detect overflow");
        } catch (ArithmeticException expected) {
            // PASS.
        }

        System.out.println("All checkout smoke tests passed");
    }
}
```

**Syntax note:** `instanceof Rejected(WalletLimit _)` is a nested record pattern (`Rejected` record containing `Rejection`) with an unnamed pattern; it is not a primitive pattern preview.

Recompile both modules:

```shell
javac --release 27 \
  --module-source-path src \
  -d out \
  -m com.example.checkout,com.example.app

java --module-path out \
  -m com.example.app/com.example.app.SmokeTest
```

Expected output:

```text
All checkout smoke tests passed
```

This is a **smoke test** covering core cases, not a replacement for full unit/integration test suites. In larger projects, use a current JUnit version, property-based tests where appropriate, CI, and public API compatibility checks.

### Test Matrix to Cover

| Test Group | Scenario | Expectation |
|---|---|---|
| Value object | Negative amount | Constructor rejects |
| Value object | Total exceeds `long` | `Math.addExact` detects |
| Order ID | Empty/invalid regex | Constructor rejects |
| Card | Not exactly four trailing digits | Constructor rejects |
| Address | Lowercase `us` | Normalized to `US` |
| Delivery | Digital | Zero shipping fee |
| Delivery | Physical US | 500-cent shipping fee |
| Delivery | Physical outside US | `Rejected(UnsupportedDestination)` |
| Payment | Card | 2% fee rounded per policy |
| Payment | BankTransfer | 0 processing fee |
| Payment | Wallet within limit | Fixed 25-cent fee |
| Payment | Wallet over limit | `Rejected(WalletLimit)` |
| Outcome | Accepted | `Quote` satisfies subtotal + fees = total |
| Outcome | Rejected | No valid `Quote` created |
| Consumer | Every variant in sealed hierarchy | Complete branch mapping |
| Module boundary | Client imports public API | Compiles cleanly |
| Module boundary | Client attempts to subtype `PaymentMethod` outside module | Rejected by compiler |

In monetary domains, also test very small values, half-cent rounding boundaries, extreme upper limits, other currencies (if supported), and fee policy changes.

## 10. Testing Exhaustiveness via an Intentional API Change

Suppose a new library version wants to add `GiftCard`:

```java
// Design sketch for a NEW library version, not added to main source.
//
// public sealed interface PaymentMethod
//         permits Card, BankTransfer, Wallet, GiftCard {}
//
// public record GiftCard(String code) implements PaymentMethod {}
```

After this change, `switch (request.payment())` inside the library **must** handle `GiftCard`. If an external client uses an exhaustive `switch` without `default`, that client must also be recompiled and handle the new subtype.

This is how the compiler turns "adding a business variant" into a **verifiable** change.

### Warning About Public APIs

If `PaymentMethod` is a public API depended on by multiple teams, adding a subtype—even while keeping the interface name—can affect:

- **Source compatibility:** clients' exhaustive switches may stop compiling.
- **Runtime compatibility:** older compiled clients can encounter `MatchException` on the new subtype value.
- **Serialization:** JSON/event schemas need a new discriminator that older consumers do not understand.
- **Contract documentation:** business teams must define the new fee policy/handling rules.

Therefore, `sealed` fits best when the library truly **owns a finite set of variants** and accepts updating clients when expanding the model. It is not suitable if the primary requirement is allowing **third-party plugins to freely implement the interface**.

### What If an Extension Point Is Truly Needed?

You can separate an open policy layer from the closed model:

```java
@FunctionalInterface
interface PricingPolicy {
    Money calculate(Request request);
}
```

This is an **architectural illustration**; in a real project, define the interface with properly qualified/imported types and error-handling rules. Plugins can provide policies via DI or `ServiceLoader`, while **domain values** remain inside sealed hierarchies where appropriate. If plugins genuinely need to add new payment methods, the `PaymentMethod` model may need an open design or a controlled extension subtype within the module.

Do not use `non-sealed` merely to evade the compiler and still claim that switches are exhaustive over all external subtypes.

## 11. Choosing Between `sealed interface` and `sealed class`

In Java, both `sealed interface` and `sealed class` restrict direct subtypes, but serve slightly different problems.

| Criterion | Sealed interface | Sealed class |
|---|---|---|
| Relationship | "Is a variant/capability" | "Is a specialized kind of base class" |
| Shared state | No instance fields like a class | Can hold shared fields and constructors |
| Multiple roles | A class can implement multiple interfaces | Can extend only one superclass |
| Combining with records | A record can implement a sealed interface | A record cannot extend an arbitrary sealed class |
| Fit in this lesson | `PaymentMethod`, `Delivery`, `Outcome` | Suitable for a base class needing shared state/behavior |

For **data-oriented domains**, `sealed interface` combined with `record` usually minimizes ceremony and avoids unnecessary shared state.

A `sealed class` makes sense when a base class needs shared invariants, a constructor protecting state, or meaningful shared behavior across all subtypes. Never create a base class just to avoid writing a few similar lines; inheritance must express true domain semantics.

### Multi-Level Example

```java
sealed interface Notification
        permits EmailNotification, PushNotification {}

record EmailNotification(String address)
        implements Notification {}

// This branch is itself a sealed interface.
sealed interface PushNotification extends Notification
        permits AndroidPush, IosPush {}

record AndroidPush(String token) implements PushNotification {}
record IosPush(String token) implements PushNotification {}
```

In this example, the compiler infers branch coverage across **both sealed levels**. However, when a public library has deeply nested hierarchies, the blast radius of subtype changes spreads farther. Use them only when meaningful subgroupings are genuinely needed.

## 12. Value Objects, Entities, and Domain Services

Not every record is an "entity" in the domain-driven design sense.

| Domain Concept | Example | Characteristics |
|---|---|---|
| Value object | `Money`, `Address` | Compared by value; validated |
| Entity identity | `OrderId` | Represents an identifier, embedded in request/quote |
| Command/request | `Request` | A processing request, immutable data |
| Result/outcome | `Accepted`, `Rejected` | Outcomes with a closed set of variants |
| Domain service | `Checkout.quote` | Rules combining multiple values |
| Aggregate | Long-lived stateful order in a DB | Requires state transitions and separate version/concurrency policy |

The quoting library here is a **domain calculation library**, not an aggregate repository. It owns no database transactions, holds no locks, schedules no retries, and executes no payment side effects.

### When Are Records Unsuitable?

Do not force every kind of object into a record:

- An entity with continuously mutating state and stable identity often needs a class and controlled state-transition APIs.
- A resource-holding object such as a JDBC connection or native handle may need `AutoCloseable` and lifecycle management rather than a bare record.
- A public type requiring subclassing for plugin extensibility does not fit records (records are always final).
- An object holding mutable structures that cannot be copied needs clearer ownership design.

Use a record when **data value** is the essence of the object, not merely for terse syntax.

## 13. Records Are Only Shallowly Immutable: Protecting Collection Components

A record with a `List` component does not automatically make that list immutable:

```java
record BasketUnsafe(java.util.List<String> skuCodes) {}

var mutable = new java.util.ArrayList<String>();
mutable.add("A");
var basket = new BasketUnsafe(mutable);

mutable.add("B"); // Indirectly alters the record's contents.
```

Defensive-copy protection pattern:

```java
import java.util.List;
import java.util.Objects;

record Basket(List<String> skuCodes) {
    public Basket {
        skuCodes = List.copyOf(
            Objects.requireNonNull(skuCodes, "skuCodes")
        );
        if (skuCodes.isEmpty()) {
            throw new IllegalArgumentException("Basket is empty");
        }
    }
}
```

Then neither the source list nor the list returned by the accessor can mutate `Basket` via structural list operations. However, `List.copyOf` is a **shallow copy**; if elements are mutable objects, their internal state must also be controlled.

`List.copyOf` disallows null elements. If the business contract permits null, choose a more expressive type instead of using null as an implicit signal for a state that deserves a name.

In the example library, components are `String`, primitives, or validated records/value objects, so there are no mutable lists needing copying.

## 14. Null, Pattern Matching, and Function Totality

A sealed hierarchy with all subtypes covered **does not** automatically handle `null`.

For example:

```java
PaymentMethod method = null;

// Without case null, a pattern switch normally throws NPE.
// var name = switch (method) {
//     case Card(_) -> "card";
//     case BankTransfer(_) -> "bank";
//     case Wallet(_) -> "wallet";
// };
```

If input comes from an unvalidated external system, one option is handling null explicitly:

```java
String result = switch (method) {
    case null -> "missing";
    case Card(_) -> "card";
    case BankTransfer(_) -> "bank";
    case Wallet(_) -> "wallet";
};
```

At the **library boundary** in this lesson, the `Request` constructor requires a non-null `payment`. Inside `Checkout.quote`, an exhaustive `switch` can therefore be used without a null branch for business errors; if a caller attempts to build a null request, the constructor fails immediately.

Distinguish among:

- **Compiler exhaustiveness:** the code lists every valid subtype in the sealed model.
- **Runtime invariant:** the value is genuinely non-null, obeys business rules, and is not corrupted via mutable references.
- **Wire/input validation:** JSON, HTTP, or DB inputs may contain missing/mistyped fields; validate before instantiating domain values.

Scattered `if (x != null)` checks do not substitute for designing an explicit nullability contract on the public API.

## 15. Serialization and External Contract Compatibility

A **record** is a Java type; a **sealed interface** is a Java subtyping rule. They do **not automatically create a stable JSON protocol**.

Suppose an HTTP API sends a payment method:

```json
{
  "type": "CARD",
  "lastFour": "4242"
}
```

Parser design should:

1. Check `type` against an **allowlist of permitted values**.
2. Validate the fields required for each kind.
3. Instantiate `Card`, `BankTransfer`, or `Wallet` via domain constructors.
4. Translate invalid input errors into clear boundary error messages.
5. Never invoke a class loader on an arbitrary class name received from the client (e.g., `Class.forName` directly on the `type` field).

If using Jackson or another serialization framework, configure the library version, polymorphic type handling, and discriminator **explicitly and safely**. Do not assume that adding a `record` to `permits` means older clients automatically understand the new JSON.

### External DTOs, Internal Domain Model

A design can separate:

```text
HTTP JSON
   ↓ parse + validate
Transport DTO (versioned wire schema)
   ↓ mapping/normalization
Checkout.Request + sealed domain values
   ↓ quote
Checkout.Outcome
   ↓ map
HTTP response DTO
```

Advantages:

- JSON schemas can evolve under their own versioning.
- Business logic does not depend on HTTP or framework annotations.
- Serialization can change without forcing every consumer to recompile against wire formats.
- Untrusted input is easily controlled and mapped to proper 4xx errors without leaking stack traces.

Do not automatically expose every record component as the public contract of a REST API, especially when they carry private or internal-only data.

## 16. Designing Fees, Money, and Changeable Policies

In the example, the fee policy is written directly inside `Checkout`:

```java
Money processingFee = switch (request.payment()) {
    case Card(_) -> percentage(request.subtotal(), "0.02");
    case BankTransfer(_) -> Money.ZERO;
    case Wallet(_) -> new Money(25);
};
```

The advantage is readability, testability, and having **one place** stating the rules. In a real product, however, fees may depend on effective dates, promotions, providers, regions, or custom contracts.

When fees must vary by environment/data, you can keep the **sealed model** while extracting fee calculation to a managed policy object. However, a policy is **open behavior**, so you must prevent plugins from bypassing validation, producing negative amounts, or computing in the wrong currency.

### Money and Overflow

`Math.addExact` detects integer overflow, but that exception is not a business rejection outcome. If a product allows very large orders or unbounded external amounts, you should:

- Enforce a **maximum order amount** at the boundary per product rules.
- Return a typed business error code if the threshold is exceeded.
- Test near the `Long.MAX_VALUE` boundary.
- Consider `BigDecimal` and `Currency` if expanding currency/scale.
- Define rounding mode, fee rates, and rounding order **in the contract**.

Do not use `double` to calculate fees and convert back to cents without understanding precision loss and rounding rules.

### Identifying and Protecting Sensitive Data

`Card("4242")` in the lesson stores only the **last four digits**, not the full card number, CVV, expiry, or payment token. Real payment systems must comply with relevant security, tokenization, access control, and compliance requirements. Do not use this exercise model as a real card-processing service.

## 17. Packaging Modular JARs and Releasing

A **library** needs an artifact consumable by other projects. Once modules are compiled into `out`, each module can be packaged into a modular JAR.

From the project directory:

```shell
mkdir -p dist

jar --create \
  --file dist/com.example.checkout.jar \
  -C out/com.example.checkout .

jar --create \
  --file dist/com.example.app.jar \
  -C out/com.example.app .

java --module-path dist \
  -m com.example.app/com.example.app.Main
```

This packages the compiled `module-info.class` and inner classes. If a main class needs to be set in the manifest/module descriptor for another launcher, configure it accordingly rather than assuming every JAR runs with `java -jar`.

In real projects, use **Gradle/Maven** with a JDK 27-compatible plugin/toolchain, checking dependency locking, version pinning, checksums/signatures, tests, and modular JAR builds. This lesson does not require running build commands inside the learning-material workspace; the commands here are for learners to practice on their own.

### Modules Are Not an Automatic Runtime Policy Distribution Mechanism

`exports` defines which packages a client may access via the module system; it does not prevent consumers from copying data, sending bad requests, or calling `Checkout.quote` repeatedly. Providing a stable library also requires:

- API documentation and semantic versioning.
- Source/binary compatibility tests across supported versions.
- A release policy for sealed hierarchy changes.
- DTO/JSON/DB evolution rules.
- Licensing, provenance, and vulnerability updates for dependencies if any.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Representing every payment type as `String` | Typos, unhandled branches | Sealed hierarchy with named variants |
| Using `Object`/`Map<String,Object>` as public API | Runtime casts, easy to build bad data | Strongly typed records/value objects |
| Using `sealed` without constructor validation | `Card(null)` or `Money(-1)` still possible | Enforce invariants in canonical constructors |
| Adding `default -> null` to an exhaustive switch | Hides new subtypes, leaks null | Handle every variant explicitly |
| Overusing `non-sealed` | Breaks closed-world modeling | Reopen a branch only with an extension contract |
| Assuming records are deeply immutable | Nested lists can still be mutated | `List.copyOf` and immutable elements |
| Returning `Rejected` for programming bugs | Blurs bugs with business refusals | Design a clear error taxonomy |
| Throwing `Exception` for every business refusal | Clunky API, catch-based control flow | Typed sealed `Outcome` |
| Using `double` for money | Precision errors and unclear rounding | Integer cents/`BigDecimal` + policy |
| Exposing domain records directly as public JSON | Domain refactors break wire contracts | Separate DTO/protocol versioning |
| Letting external modules implement sealed types | Fails to compile | Design an open API when plugins are needed |
| Forgetting `case null` at input boundaries | Unexpected `NullPointerException` | Validate or handle null intentionally |
| Changing `permits` without testing clients | Compile breaks / runtime `MatchException` | Rebuild and run compatibility tests |
| Storing sensitive card data in records/logs | Security risk | Tokenization, avoid PAN/CVV |
| Conflating quotes with actual payment capture | Broken business commitments | Separate quote, authorize, capture, settlement |

## 19. Domain Model Library Review Checklist

1. **Boundary:** which business rules does the library model, and what does it exclude?
2. **Ubiquitous language:** do type/method names match domain concepts?
3. **Closed vs open:** is the variant set genuinely finite and owned by the module?
4. **Invariants:** do all public constructors prevent invalid states?
5. **Nullable fields:** are required/optional fields explicitly declared?
6. **Value semantics:** do records holding mutable collections perform defensive copies?
7. **Currency/precision:** do units, scale, rounding, and overflow have explicit contracts?
8. **Exhaustiveness:** do sealed `switch` statements intentionally avoid `default` masking errors?
9. **Errors:** are programming faults, input validation, and business refusals separated?
10. **Module API:** are only public packages exported, with implementation kept private?
11. **Serialization:** is the domain model decoupled from wire schemas?
12. **Extensibility:** do clients outside the module need to add variants?
13. **Compatibility:** is there a consumer update process when subtypes/record components change?
14. **Tests:** are all variants, null, invalid data, numeric bounds, and API changes tested?
15. **Security:** does sensitive data enter records, logs, or `toString`?
16. **Packaging:** are source/build, JDK target, modular JARs, and published artifacts reproducible?
17. **Documentation:** are usage examples and rejection behaviors clearly documented?
18. **Observability:** can consumers safely log rejection reasons without leaking sensitive data?

## 20. Extension Exercises

### Exercise 1 — Add the `GiftCard` Payment Method

Add `GiftCard(String code)` to the `PaymentMethod` hierarchy with a processing fee of 0. Verify that the compiler pinpoints which `switch` expressions need updating. Why can this change affect consumers outside the module?

### Exercise 2 — Add the `Pickup` Delivery Option

Add `Pickup(String storeId)` to `Delivery` with a shipping fee of 0. Which `permits`, constructors, `switch` statements, and tests need updates?

### Exercise 3 — Tiered Card Fees

Specify a 2% card fee when subtotal is under USD 50.00, and 1.5% when USD 50.00 or higher. Where is using `when` appropriate? Or should the condition live in the domain service using a separate policy?

### Exercise 4 — Null from JSON

A JSON request omits the `payment` field. Should `Checkout.quote` be called with `null` and let `switch` throw? Design the validation/HTTP error boundary.

### Exercise 5 — Immutable Collection

Create a record `Basket(List<LineItem> items)`. Copy the input list and protect each `LineItem` from unintended mutation.

### Exercise 6 — Exhaustive Switch

Write a `switch` mapping every `Outcome` to status code `SUCCESS` or `FAILED` without using `default`. Then add a new subtype to the hierarchy and observe the compile error.

### Exercise 7 — Library Versioning

The team adds `PaymentMethod.NewProvider` in a new release while old clients have not recompiled. Describe what issues can occur and how to plan the rollout.

### Exercise 8 — Business Errors vs. Technical Errors

Distinguish among: unsupported country, negative amount, lost database connection, wallet over limit, and overflow when adding cents. Which are `Rejected`, and which need separate validation/exceptions/technical errors?

### Exercise 9 — Testing Immutability

A record containing `List<String>` is returned by the library. Write a test proving the caller cannot alter the record's contents through either the original list or the accessor.

### Exercise 10 — Changing Currency Units

The sample lesson supports only USD cents. Design `Money(BigDecimal amount, Currency currency)` with explicit scale/rounding rules. Why is using a single `double` value unsuitable?

### Solutions and Guidance

**1.** Add the subtype to `permits`, add constructor validation, and update all `switch`/codec/API tests. Exhaustive clients may need recompiling and logic updates.

**2.** `Delivery permits Digital, Physical, Pickup`; create a validated `Pickup` record, add `case Pickup(_)` in `Checkout.quote`, and add new tests.

**3.** A guard can be used if branching by both type and threshold; however, fee rates may be easier to test in a `PricingPolicy` or helper function called in the `Card` case. Most importantly, unify rounding and test the USD 50.00 boundary.

**4.** The parser/DTO boundary must return an explicit input error before building a domain request; never rely on NPE as a default business HTTP response.

**5.** Use `List.copyOf(items)` and an immutable value object/record for each item. If an item holds mutable objects, perform deep defensive copying or redesign the structure.

**6.** `switch (outcome) { case Accepted(var q) -> "SUCCESS"; case Rejected(var r) -> "FAILED"; }`. When adding a new direct subtype, the compiler will require handling the new branch.

**7.** Plan versioning, a client–library build matrix, serialization testing, and coordinated rollouts when changing subtypes. Older clients may throw `MatchException` upon encountering an unknown subtype at runtime.

**8.** Country/Wallet limit: `Rejected`. Negative money: validation error. Database connection lost: technical error (outside the current quote library). Overflow: technical exception / input-limit violation, requiring an explicit business policy if classified as a rejection.

**9.** Create an `ArrayList`, construct `Basket`, mutate the original list and verify `Basket` is unchanged; attempt `basket.items().add(...)` and expect failure; also verify inner elements are immutable.

**10.** Default fraction digits per currency, rounding rules, currency conversion, currency-matched comparisons, and monetary policies are needed. `double` uses binary approximation and cannot guarantee exact representation of decimals like 0.1.

## 21. Summary

**Sealed types + records + pattern matching** form a modern toolkit for designing domain model libraries in Java 27:

- `record` expresses data values with clear constructors and equality contracts.
- `sealed interface/class` publishes the **permitted variant set**, preventing unexpected extensions.
- `switch` pattern matching and record patterns express value-structured processing; the compiler can verify **exhaustive** branches.
- `when` and nested record patterns express complex business conditions without long cast/`instanceof` chains.
- `_` ignores unused components, stabilized since Java 22.
- JPMS enforces a clear public boundary between library and client; constructor validation protects invariants; sealed `Outcome` separates business rejections from programming faults.

However, **sealed does not replace validation, records are not automatically deeply immutable, and compiler exhaustiveness does not eliminate versioning or serialization challenges**. In public libraries, adding a subtype requires consumer testing; in network APIs, separate DTOs/protocols from the domain model.

This exercise designed a side-effect-free quoting library using integer cents/`BigDecimal` with clear fee rules and producing `Accepted`/`Rejected` outcomes. These ideas apply to orders, workflows, document states, notifications, validation results, and other domains with **finite variant sets**—whenever they are genuinely needed.

## References

- [Oracle Java SE 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): when `sealed`, records, record patterns, switch patterns, and unnamed patterns were standardized; previews in Java 27.
- [Oracle Java SE 27 — Sealed Classes and Interfaces](https://docs.oracle.com/en/java/javase/27/language/sealed-classes-interfaces.html): `sealed`, `permits`, `final`, `non-sealed`, and module restrictions.
- [Oracle Java SE 27 — Pattern Matching with switch](https://docs.oracle.com/en/java/javase/27/language/pattern-matching-switch.html): exhaustiveness, guarded `when`, dominance, null behavior.
- [Oracle Java SE 27 — Record Patterns](https://docs.oracle.com/en/java/javase/27/language/record-patterns.html): destructuring and nested record patterns.
- [Oracle Java SE 27 — Unnamed Patterns and Variables](https://docs.oracle.com/en/java/javase/27/language/unnamed-variables-patterns.html): `_` stable since Java 22 (JEP 456).
- [JEP 395 — Records](https://openjdk.org/jeps/395): data values and record classes.
- [JEP 409 — Sealed Classes](https://openjdk.org/jeps/409): sealed types in Java 17.
- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440): record patterns since Java 21.
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): pattern switch since Java 21.
- [JEP 456 — Unnamed Variables and Patterns](https://openjdk.org/jeps/456): `_` standardized in Java 22.
- [Oracle Java SE 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release 27` and `--module-source-path`.
- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--module-path`, `-m`, and launching modules.
- [Oracle Java SE 27 — The jar Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html): packaging modular JARs.
- [Oracle Java SE 27 — The Java Language Specification](https://docs.oracle.com/javase/specs/jls/se27/html/index.html): rules for sealed classes/interfaces, records, pattern matching, exhaustiveness, and `MatchException`.
