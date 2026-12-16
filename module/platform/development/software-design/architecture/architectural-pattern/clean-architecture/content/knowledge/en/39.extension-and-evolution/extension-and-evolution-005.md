# Selectively Sharing Domain Concepts and Avoiding a Bloated Shared Kernel

In systems with multiple bounded contexts, some concepts may look alike, yet not every concept with the same name carries the same business meaning. Sales may define "Customer" as the person placing an order; Billing defines "Account" as the party responsible for payment. Forcing two contexts to share a single entity merely because they share a name or a few fields causes changes in one domain to ripple into the other.

**A shared kernel should contain only a small subset of domain concepts that genuinely share semantics and are jointly owned by the contexts.** Clean Architecture keeps the shared kernel independent of frameworks and individual contexts; each context depends inward on the kernel, while the kernel never depends back on them. For concepts that only need to cross a boundary, use integration contracts and anti-corruption layers instead of sharing domain models.

This lesson belongs to the **Extension and Evolution** chapter of the Clean Architecture module. It guides you on choosing which concepts to share, keeping models separate when semantics differ, organizing modules, controlling changes, and writing tests so the shared kernel does not turn into a catch-all `common` module.

## 1. Why shouldn't every domain concept be shared?

Two contexts may use the same term while modeling different rules. Conversely, two differently named concepts can still share a small value object if they share the same definition and invariants.

| Concept | Sales context | Billing context | Appropriate treatment |
| --- | --- | --- | --- |
| Customer | Buyer, shipping address, order history | May not use Customer; needs an account responsible for payment | Keep separate models |
| Order | Order with line items, price at order time, and fulfillment status | May only need a source order reference to issue an invoice | Do not share the `Order` aggregate |
| Money | Amount and currency, same-currency addition | Amount and currency, same-currency addition | Can share a value object if semantics are genuinely identical |
| PaymentStatus | Checkout payment collection status | Billing reconciliation/settlement status | Keep separate enums |
| OrderPlaced | Event from Sales notifying an order was placed | Input for Billing to create a billing document | Share a versioned integration contract, not the aggregate |

Identical names do not prove identical concepts. Before sharing, ask: do both contexts share the same definition, invariants, units, rounding rules, lifecycle, and error interpretation?

If the answers differ, keep separate models and translate at the boundary.

## 2. What is a shared kernel and what should it contain?

A shared kernel is a small portion of the domain model that two or more bounded contexts agree to use together and co-own changes to. It differs from a generic utility library:

- Shared components have clear business meaning.
- Contexts agree on semantics and invariants.
- Changes must be coordinated because they can affect all consumers.
- The kernel contains no logic specific to a single context.
- The kernel does not depend back on any context, database, or framework.

A reasonable shared kernel might hold a `Money` value object if the contexts share the same semantics for amount and currency. It should not hold entire `Customer`, `Order`, `Invoice`, repositories, use cases, ORM entities, or context-specific status enums.

### 2.1. Example of a shared Money value object

Suppose Sales and Billing both need to represent a monetary amount and add two amounts in the same currency. Invoice rounding rules or tax calculations remain inside each context; the shared kernel provides only the representation and basic operations:

```java
package com.example.sharedkernel.money;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }

    public Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("CURRENCY_MISMATCH");
        }
        return new Money(amount.add(other.amount), currency);
    }
}
```

`Money` does not impose a single rounding rule across all contexts. Some domains round per line item, while others round after summing taxes or per invoicing regulations. Putting a specific rounding policy into the kernel can force other contexts into incompatible semantics.

Value objects should also carry no JPA, Spring, or JSON framework annotations. Persistence adapters and communication adapters are responsible for converting them to storage types or wire formats.

### 2.2. When should Money NOT be placed in the shared kernel?

If Sales stores prices in minor units (such as cents) while Billing computes taxes at high precision and rounds per invoice, the two contexts may need distinct types. In that case, keep `SalesPrice` and `BillingAmount` separate, even though both hold a `BigDecimal` and a currency.

Do not share merely to avoid a few lines of mapping. The cost of a shared model is that every context must coordinate whenever semantics change.

## 3. Keep separate models when business meanings differ

Suppose Sales has `CustomerId`, while Billing has `BillingAccountId`. Do not create a single shared `Customer` entity full of nullable fields to serve both.

Sales may need:

These are two public types in the same package; in a Java project, place them in separate files named `CustomerId.java` and `Customer.java`.

```java
package com.example.sales.domain.customer;

public record CustomerId(String value) {}

public record Customer(
        CustomerId id,
        String displayName,
        String shippingAddress) {}
```

Billing may need:

Place the two public types in separate files named `BillingAccountId.java` and `BillingAccount.java`.

```java
package com.example.billing.domain.account;

public record BillingAccountId(String value) {}

public record BillingAccount(
        BillingAccountId id,
        String legalName,
        String taxNumber,
        String invoiceAddress) {}
```

Both models may refer to the same real-world organization, yet their lifecycles and rules differ. Sales may allow changing the shipping address per order; Billing needs to preserve the legal address at the time an invoice is issued. Sharing a mutable `Customer` could cause a shipping address change to inadvertently alter invoice data.

**Keeping two separate models does not mean data is improperly duplicated.** Each context owns a representation tailored to its policies. When data must be exchanged, use IDs/references or boundary contracts.

## 4. Use integration contracts and anti-corruption layers

A shared kernel is for domain concepts with shared semantics. An integration contract is for exchanging information across contexts or systems. These two serve different purposes.

For example, Sales emits an `OrderPlacedV1` event. Billing receives that contract and translates it into Billing's own model:

```java
package com.example.contracts.salesbilling;

import java.math.BigDecimal;

public record OrderPlacedV1(
        String eventId,
        String orderId,
        String buyerReference,
        BigDecimal totalAmount,
        String currencyCode) {}
```

This is a versioned integration contract, not Sales's `Order` entity. Do not let Billing import internal Sales aggregates or repositories.

Billing defines its own model:

```java
package com.example.billing.domain.invoice;

import com.example.billing.domain.account.BillingAccountId;
import com.example.sharedkernel.money.Money;

public record InvoiceDraft(
        String sourceOrderReference,
        BillingAccountId accountId,
        Money total) {}
```

The anti-corruption layer resides in Billing's adapter and is responsible for translating the external contract into the internal model:

```java
package com.example.billing.adapters.sales;

import com.example.contracts.salesbilling.OrderPlacedV1;
import com.example.billing.domain.account.BillingAccountId;
import com.example.billing.domain.invoice.InvoiceDraft;
import com.example.sharedkernel.money.Money;

import java.util.Currency;

public final class OrderPlacedMapper {
    public InvoiceDraft toInvoiceDraft(OrderPlacedV1 event) {
        return new InvoiceDraft(
                event.orderId(),
                new BillingAccountId(event.buyerReference()),
                new Money(
                        event.totalAmount(),
                        Currency.getInstance(event.currencyCode())));
    }
}
```

In this example, Billing understands only its own `InvoiceDraft` and `BillingAccountId`. If Sales changes how it stores `Customer`, Billing does not have to change; only the mapper/contract needs updates if the exchanged information changes.

If a contract is a public message, it needs versioning and consumer compatibility rules. Adding optional fields is usually easier to keep compatible than renaming fields or altering the semantics of existing fields. For breaking changes, publish a new version and support legacy consumers during the transition window.

## 5. Dependency direction and module organization

A shared kernel should occupy a neutral position. Contexts depend on the kernel; the kernel never depends on Sales or Billing. Integration contracts are also independent boundaries, managed according to producer/consumer ownership.

```mermaid
flowchart TD
    SALES["Sales domain / application"]
    BILLING["Billing domain / application"]
    KERNEL["Shared kernel<br/>Money"]
    CONTRACT["Sales-Billing contract<br/>OrderPlacedV1"]
    SA["Sales adapter / publisher"]
    BA["Billing adapter / ACL"]
    SALES --> KERNEL
    BILLING --> KERNEL
    SALES --> SA
    SA --> CONTRACT
    BA --> CONTRACT
    BA --> BILLING
```

A possible module structure:

```text
modules/
  shared-kernel/
    money/
      Money.java
  contracts-sales-billing/
    events/
      OrderPlacedV1.java
  sales/
    domain/
      customer/
      order/
    application/
    adapters/
  billing/
    domain/
      account/
      invoice/
    application/
    adapters/
      sales/
```

Do not dump everything shared into `common`, `core`, or `shared`. Module names should reflect concrete responsibilities, such as `shared-kernel-money` when sharing only a small group of concepts, or `contracts-sales-billing` for integration schemas.

With Gradle, a context can depend on the shared kernel:

```kotlin
dependencies {
    implementation(project(":shared-kernel"))
}
```

If `Money` appears in the public API of a Java library and consumers need that dependency on their compile classpath, use `api(project(":shared-kernel"))` with the `java-library` plugin. If the kernel is used only internally, `implementation` is usually more appropriate.

## 6. Criteria for deciding whether to share

Before placing a type in the shared kernel, evaluate:

| Criterion | Share when | Keep separate when |
| --- | --- | --- |
| Meaning | Both contexts define it identically | Same name but different responsibilities |
| Invariants | Same validity rules | Different validation/state transitions |
| Units and precision | Same currency, precision, and semantics | Different rounding/calculation rules |
| Lifecycle | Same creation, mutation, and termination | Lifecycle belongs to separate policies |
| Rate of change | Stable and changes rarely | One context changes frequently |
| Ownership | Shared person/team accountability | Nobody owns the shared model |
| Benefit | Eliminates genuine inconsistency | Only saves a few lines of duplicate code |

A pragmatic rule: share small, immutable value objects with stable semantics before considering sharing entities or aggregates. Entities typically carry context-specific identity, lifecycles, and invariants, making coupling risks much higher.

You do not need a shared kernel on day one. Start with two separate models; extract a shared concept only when evidence shows they truly share semantics and require coordinated changes.

## 7. Keeping the shared kernel from bloating

A shared kernel easily turns into a "junk drawer" when teams add types simply because they look useful elsewhere. To keep it small:

1. **Require a business rationale:** proposers must describe shared semantics and invariants, not merely point out two classes with similar fields.
2. **Assign an owner:** someone is responsible for reviewing, versioning, and releasing the kernel.
3. **Review consumers:** identify which contexts use the type and the impact of changing it.
4. **Keep dependencies unidirectional:** the kernel must not import contexts, ORMs, web frameworks, or integration clients.
5. **Do not add arbitrary utilities:** date formatters, HTTP clients, generic repositories, and helpers are not domain concepts just because multiple modules use them.
6. **Maintain a deprecation policy:** unused types must follow a removal schedule rather than keeping legacy APIs forever.
7. **Monitor changes:** if the kernel keeps changing because of a single context, consider moving that type back to the owning context.

When the shared kernel changes, run the kernel's own tests and relevant tests across all consumers. For independently released modules, define versioning and compatibility policies. Even in a single-build monorepo, review impact and run suites for affected contexts.

## 8. Testing the shared kernel and context boundaries

Tests must prove that shared semantics are stable, mappers translate accurately, and contexts do not depend on each other's internals.

### 8.1. Unit tests for a shared value object

```java
package com.example.sharedkernel.money;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;

class MoneyTest {
    @Test
    void addsAmountsWithSameCurrency() {
        var usd = Currency.getInstance("USD");
        var total = new Money(new BigDecimal("10.25"), usd)
                .add(new Money(new BigDecimal("5.25"), usd));

        assertEquals(new BigDecimal("15.50"), total.amount());
        assertEquals(usd, total.currency());
    }

    @Test
    void rejectsAdditionAcrossCurrencies() {
        var usd = new Money(
                new BigDecimal("10.00"), Currency.getInstance("USD"));
        var eur = new Money(
                new BigDecimal("5.00"), Currency.getInstance("EUR"));

        assertThrows(IllegalArgumentException.class, () -> usd.add(eur));
    }
}
```

These tests cover the semantics all contexts agreed to share. If one context wants cross-currency addition via exchange rates or custom rounding, that is a context-specific policy or an explicitly defined capability—do not unilaterally add it to `Money`.

### 8.2. Testing the anti-corruption mapper

```java
package com.example.billing.adapters.sales;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.contracts.salesbilling.OrderPlacedV1;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderPlacedMapperTest {
    @Test
    void mapsSalesContractIntoBillingOwnedModel() {
        var event = new OrderPlacedV1(
                "event-1",
                "order-42",
                "buyer-7",
                new BigDecimal("125.50"),
                "USD");

        var draft = new OrderPlacedMapper().toInvoiceDraft(event);

        assertEquals("order-42", draft.sourceOrderReference());
        assertEquals("buyer-7", draft.accountId().value());
        assertEquals(new BigDecimal("125.50"), draft.total().amount());
        assertEquals("USD", draft.total().currency().getCurrencyCode());
    }
}
```

This test verifies mapping from the contract into Billing's model. If the contract changes fields or semantics, the test exposes the change that needs to be handled in the adapter instead of letting the dependency leak into the domain.

### 8.3. Architecture tests preventing the shared kernel from depending on contexts

```java
package com.example.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.example",
        importOptions = ImportOption.DoNotIncludeTests.class)
class SharedKernelArchitectureTest {

    @ArchTest
    static final ArchRule shared_kernel_must_not_depend_on_contexts =
            noClasses()
                    .that().resideInAPackage("com.example.sharedkernel..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "com.example.sales..",
                            "com.example.billing..",
                            "org.springframework..",
                            "jakarta.persistence..");
}
```

You can add rules prohibiting Sales from importing Billing's internal packages and vice versa. When two contexts need to communicate, permit dependencies only on integration contracts or calls through published ports/APIs.

```java
@ArchTest
static final ArchRule sales_must_not_depend_on_billing_domain =
        noClasses()
                .that().resideInAPackage("com.example.sales..")
                .should().dependOnClassesThat()
                .resideInAPackage("com.example.billing.domain..");

@ArchTest
static final ArchRule billing_must_not_depend_on_sales_domain =
        noClasses()
                .that().resideInAPackage("com.example.billing..")
                .should().dependOnClassesThat()
                .resideInAPackage("com.example.sales.domain..");
```

Place these rules in the same test class and adjust package patterns to your real layout. If Billing's adapter reads `OrderPlacedV1`, that dependency points to `contracts.salesbilling`, not to `sales.domain`.

### 8.4. Contract tests for messages

Beyond mapper unit tests, you can test serialization of `OrderPlacedV1` and compatibility with published payloads. Store representative payload fixtures, deserialize them using the current consumer, and verify required fields, defaults, and versions. Do not rely solely on two Java classes compiling together; actual consumers may use different JSON/Avro/Protobuf schemas.

## 9. When the shared kernel has grown too large

Warning signs:

- The kernel contains multiple entities or aggregates with differing lifecycles.
- Changes for one context frequently force another context to bump versions.
- Enums have many states understood by only one context.
- The kernel depends on Spring, ORMs, HTTP clients, or database drivers.
- Multiple `common`, `util`, or `misc` packages appear without domain ownership.
- Contexts must use nullable fields or optionals to fit another context's model.
- Kernel tests need multiple modules or infrastructure spun up to run.

How to shrink it:

1. Classify each type by the context that owns its semantics.
2. Move context-specific types back into their corresponding contexts.
3. Replace direct dependencies with integration contracts or anti-corruption mappers.
4. Keep only truly shared value objects.
5. Run consumer tests and architecture tests before releasing changes.
6. Remove old types once no consumers remain and a compatibility path is complete.

Do not extract a type from the kernel if contexts genuinely share the same invariants and coordinated changes are intentional. The goal is a small, stable kernel—not an empty kernel at all costs.

## 10. Process for adding a domain concept to the shared kernel

1. Describe the concept in business language and list the contexts using it.
2. Compare definitions, invariants, precision, lifecycles, and error semantics.
3. Determine whether the type is a domain concept or merely an integration DTO/technical utility.
4. Write unit tests for shared semantics before publishing.
5. Assign an owner, list consumers, and set versioning/deprecation rules.
6. Place the type in a neutral package with no context or framework dependencies.
7. Add architecture rules and run tests across all consumers.
8. If one context has differing needs, keep separate models and write a mapper/ACL.
9. Monitor changes post-release; split again if shared semantics no longer hold.

## 11. Hands-on exercises

**Exercise A — Choosing Money:** Sales and Billing both have `Money`. List the currencies, precision, rounding, and operations each context uses. Decide which parts genuinely share semantics; write tests for shared behavior.

**Exercise B — Separating Customer:** Sales uses a shipping address, while Billing uses a legal name and tax ID. Design two separate models and explain why you should not create a shared `Customer` with many nullable fields.

**Exercise C — Anti-corruption layer:** Write a mapper from `OrderPlacedV1` to `InvoiceDraft`. Test invalid currency, blank buyer reference, and older payload versions.

**Exercise D — Architecture rules:** Write an ArchUnit rule forbidding `sharedkernel` from depending on `sales`, `billing`, and Spring/JPA. Introduce a violating dependency on a test branch to confirm the rule catches it.

**Exercise E — Shared kernel governance:** Propose a review process for adding a value object, including owner, consumers, tests, versioning, and deprecation.

**Exercise F — Shrinking a kernel:** Given a shared module containing `Money`, `Customer`, `OrderStatus`, `JpaBaseRepository`, `DateUtils`, and `Invoice`, classify which types stay, which move back to contexts or integration boundaries, and why.

### Self-check questions

1. How does a shared kernel differ from a general utility library?
2. Why does having the same name `Customer` not mean having the same domain concept?
3. What conditions must be met before sharing a value object?
4. Why should aggregates and entities usually belong to a single bounded context?
5. May the shared kernel depend on Sales or Billing?
6. How does an integration contract differ from a shared domain model?
7. How does an anti-corruption layer protect Billing from changes in Sales?
8. When should you keep two separate `Money` models?
9. Who should own and review changes to the shared kernel?
10. Why does `common` easily become a dumping ground for everything?
11. Which tests protect the semantics of a shared value object?
12. How can ArchUnit prevent dependencies pointing in the wrong direction?
13. What should contract tests verify beyond two Java classes compiling together?
14. What signs indicate a kernel is becoming bloated?
15. When should a type be split out of the shared kernel?

## 12. Conclusion

**Selectively sharing domain concepts and avoiding a bloated shared kernel** requires distinguishing truly shared semantics from models that merely share names or structure. Include in the kernel only small, stable concepts whose invariants are agreed upon by all participating contexts and that have clear ownership. Entities, aggregates, statuses, and specific policies should stay within their owning bounded contexts.

When contexts must exchange data, use versioned integration contracts and anti-corruption layers to translate into internal models. Keep dependencies pointing from contexts into the kernel, never allowing the kernel to depend back; safeguard boundaries with unit, mapper, contract, and architecture tests. A small, stable shared kernel reduces inconsistency without depriving contexts of their ability to evolve independently.
