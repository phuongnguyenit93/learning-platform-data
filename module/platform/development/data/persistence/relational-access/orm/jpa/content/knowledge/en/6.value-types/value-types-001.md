# Designing Value Objects with Domain Meaning

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Value Types

In a system using JPA, an attribute does not necessarily have to be just `String`, `BigDecimal`, or `LocalDate`. Data such as **a monetary amount with a currency**, **a product code**, **a shipping address**, or **an effective date range** often carry their own domain rules. If they are stored only as loose fields, the code can allow meaningless states: adding USD and VND, storing an amount with the wrong precision, assembling an invalid product code, or creating a date range whose end is before its start.

A **Value Object** helps encapsulate that meaning and those rules into a dedicated data type. A value is identified by **its domain-meaningful content**, rather than by a separate ID. In JPA, value objects are commonly mapped via `@Embeddable`/`@Embedded`, `AttributeConverter`, or `@ElementCollection`, but the domain design decision must precede the annotation decision.

This lesson guides you from identifying a value object, enforcing invariants, and defining equality and immutability, to JPA mapping and safe data updates.

## 1. Learning Outcomes

After this lesson, you should be able to:

- Distinguish between an **Entity** and a **Value Object** by identity, lifecycle, and comparison semantics.
- Recognize when to introduce a `Money`, `ProductCode`, `Address`, or `DateRange` type instead of passing loose primitives.
- Design constructors/factories that only allow valid values, and place domain behavior inside the data type itself.
- Apply the **immutable value** mindset: replace the object when the value changes, keeping `equals()`/`hashCode()` stable.
- Map a multi-attribute value object with `@Embeddable` and `@Embedded`; reuse the same type with `@AttributeOverrides`.
- Map a value object to a **single column** with `AttributeConverter`; understand how it differs from an embedded object.
- Use `@ElementCollection` when an entity owns a collection of values and understand its lifecycle, SQL, and performance implications.
- Keep domain constraints consistent across Java, JPA mappings, database constraints, and data ingestion paths.

## 2. How Is a Value Object Different from an Entity?

Consider two objects:

- **Order #1024:** even if the customer changes the delivery address, it is still the same order. An order has its own identity and history.
- **Shipping address:** "12 Nguyễn Huệ, District 1, Ho Chi Minh City" describes a value. If two orders have this same address, the two address instances can have **equal values** without necessarily sharing an independent address record.

| Criterion | Entity | Value Object |
|---|---|---|
| Identifying question | "Is it the **same entity**?" | "Does it carry the **same value**?" |
| Identity | Typically has its own ID and persists across changes | Does not need an independent identity for comparison |
| Equality | Typically based on entity identity per domain policy | Typically based on the components that make up the value |
| Mutability | Can change attributes while remaining the same entity | Typically creates a new value to replace the old one |
| Lifecycle | Can be looked up, updated, and deleted independently | Typically belongs to an entity or aggregate |
| Examples | `Order`, `Customer`, `Invoice` | `Money`, `ProductCode`, `Address`, `DateRange` |
| Common JPA annotations | `@Entity`, `@Id` | `@Embeddable`, `@Embedded`, or `@Convert` |

**Key distinction:** having multiple records containing the same address does not automatically make the address an entity. Conversely, if a system manages "delivery locations" with active status, permissions, history, an identifier, and shared relationships, a **location** may be an entity. The same name "Address" can lead to two different models depending on the business domain.

### 2.1. Identity, Equality, and Lifecycle

```text
Entity: Order#1024
   |
   +-- shippingAddress = Address("12 Nguyen Hue", "HCM", "VN")
   |
   +-- total = Money(120.00, "USD")

Entity: Order#2048
   |
   +-- shippingAddress = Address("12 Nguyen Hue", "HCM", "VN")
   |
   +-- total = Money(120.00, "USD")

The two Orders are different because their IDs are different.
The two Addresses can be equal in content.
The two Money instances can be equal if both amount and currency are equal.
```

You should not use all of the current data to define the identity of `Order`: changing the address must not make the order "turn into" a different entity. With `Money`, however, changing the monetary amount literally creates a different value.

### 2.2. Domain Value Object and JPA Embeddable Are Not Strictly Synonymous

A **Value Object** is a domain modeling decision. **`@Embeddable`** is a JPA mapping mechanism. Many value objects fit well as embeddables, while others are mapped to a single column using a converter or used solely within the domain without being persisted directly.

Conversely, annotating a class with `@Embeddable` **does not automatically** give it domain invariants, immutability, or a correct `equals()/hashCode()` implementation. The annotation only tells JPA how to map the class's attributes to stored data.

## 3. When Should You Extract a Value Object?

A dedicated type is worth considering when one or more of the following signals appear:

1. **It has a distinct domain name and meaning:** monetary amount, SKU code, phone number, validity period, address.
2. **It has validation rules:** amounts cannot be added across different currencies, a date range must have start before end, a product code must follow an accepted format.
3. **Fields always travel together:** separating `amount` and `currencyCode` makes them easy to misuse.
4. **There is behavior tied to the value itself:** `Money.add`, `DateRange.contains`, `ProductCode.of`.
5. **Comparison by content is needed:** two normalized codes are equal, two monetary amounts with the same amount and currency are equal.
6. **Multiple use cases repeat the same rules:** if every service checks formatting or rounding on its own, logic will drift.
7. **Passing primitive parameters is error-prone:** `createPayment("USD", 120)` can swap arguments or skip validation; `createPayment(Money.of(...))` expresses intent much more clearly.

There is no need to turn every `String` or `int` into its own class. A value object type is worthwhile when it **names the concept accurately and takes responsibility for enforcing rules**, rather than merely wrapping fields and adding boilerplate.

### 3.1. Questions to Answer Before Writing the Class

For each candidate, write down:

- **Components:** what information makes up the value? For example, `Money` = amount + currency code.
- **Invariants:** what states are forbidden? For example, amount must not be `null`; storage scale must be appropriate.
- **Normalization:** should whitespace be trimmed, or letter case or scale normalized? Does normalization lose information?
- **Equality:** which two values are considered the same value?
- **Operations:** addition, comparison, unit conversion, containment checks... what rules apply?
- **Ownership:** which entity owns the value object? Does it need to be accessed/updated independently?
- **Persistence shape:** stored in a single column, multiple columns in the same table, or a separate collection table?
- **Errors:** where is invalid input reported, via which exception/validation, and how does the database re-check it?

Only after answering these should you decide on the specific JPA mapping.

## 4. Design Principles: Creating Valid Values and Preserving Semantics

### 4.1. Encapsulation Instead of Loose Fields

Error-prone design:

```java
class Product {
    BigDecimal priceAmount;
    String priceCurrency;
}

BigDecimal total = product.priceAmount.add(discountAmount);
// Nobody checks the currency of the two monetary amounts.
```

Value object approach:

```java
Money price = Money.of(new BigDecimal("125.00"), "USD");
Money fee = Money.of(new BigDecimal("5.00"), "USD");

Money total = price.add(fee); // Result: 130.00 USD

// price.add(Money.of(new BigDecimal("5.00"), "VND"))
// => Rejected because currencies differ.
```

A `Money` instance can reject an invalid addition right inside its `add` method. The rule lives in **the meaningful type itself**, instead of being scattered across controllers, services, mappers, and repositories.

### 4.2. Domain Invariants

A value object should protect its invariants upon creation. For example, a date range cannot have its start date after its end date:

```java
public final class DateRange {
    private final LocalDate startInclusive;
    private final LocalDate endExclusive;

    public DateRange(LocalDate startInclusive,
                     LocalDate endExclusive) {
        Objects.requireNonNull(startInclusive);
        Objects.requireNonNull(endExclusive);

        if (!startInclusive.isBefore(endExclusive)) {
            throw new IllegalArgumentException(
                    "Date range must have positive length");
        }

        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
    }

    public boolean contains(LocalDate day) {
        return !day.isBefore(startInclusive)
            && day.isBefore(endExclusive);
    }
}
```

This is a **pure Java domain class** example, without JPA mapping declarations yet. It illustrates a decision that must be stated explicitly: the range above is **start-inclusive** and **end-exclusive** (a half-open interval convention). If the business chooses both ends to be inclusive, adjust the condition and field names accordingly.

### 4.3. Immutability Mindset: Replace the Value, Do Not Mutate In Place

Instead of:

```java
order.getShippingAddress().setCity("Da Nang");
```

prefer:

```java
order.changeShippingAddress(
    order.getShippingAddress().withCity("Da Nang")
);
```

The `withCity` method returns **a new `Address`**, keeping the remaining fields intact. This prevents an object used in a `Set` or as a `Map` key from changing its hash because a field was mutated after insertion into the collection.

With JPA, **immutability at the API/domain level** does not necessarily mean every field must be `final`. The specification/provider has requirements and mechanisms for instantiating and hydrating objects; a broadly compatible `@Embeddable` class typically needs a no-arg constructor and fields that the provider can assign. You can **provide no public setters** and only allow application code to create valid instances through a factory, while letting the provider hydrate data via field access.

This is a practical compromise between domain modeling and persistence mechanics: application code treats the object as an immutable value; the provider is allowed to instantiate it to reconstruct stored data.

### 4.4. Equality Across All Value-Defining Components

For `Money`, two monetary amounts should only be equal when **both amount and currency** are equivalent according to the rules chosen by the domain:

```text
Money(100.00, USD) == Money(100.00, USD)  -> true
Money(100.00, USD) == Money(100.00, VND)  -> false
Money(100.00, USD) == Money(200.00, USD)  -> false
```

If you omit the currency code when writing `equals()`, the application may treat two completely different values as the same value.

## 5. Complete Example: Money as a JPA-Embedded Value Object

We build `Money` with two components:

- `BigDecimal amount`: monetary amount, avoiding binary floating-point rounding errors of `double` in monetary calculations.
- `String currencyCode`: currency code, e.g., `USD` or `VND`.

This example chooses **two fixed decimal places** and only accepts values that can be represented exactly at that scale. This is a **rule of the sample application**, not a universal rule for all currencies: VND typically has no fractional part in many workflows; some currencies require three decimal places, and many intermediate calculations require higher precision.

### 5.1. `Money` Implementation

```java
package demo.domain;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Embeddable;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Locale;
import java.util.Objects;

@Embeddable
@Access(AccessType.FIELD)
public class Money {

    private BigDecimal amount;
    private String currencyCode;

    protected Money() {
        // JPA instantiates the object first, then hydrates the fields.
    }

    private Money(BigDecimal amount, String currencyCode) {
        this.amount = normalizeAmount(amount);
        this.currencyCode = normalizeCurrency(currencyCode);
    }

    public static Money of(BigDecimal amount, String currencyCode) {
        return new Money(amount, currencyCode);
    }

    public static Money of(String amount, String currencyCode) {
        return of(new BigDecimal(amount), currencyCode);
    }

    private static BigDecimal normalizeAmount(BigDecimal source) {
        Objects.requireNonNull(source, "amount");

        // Do not round implicitly: require the caller to supply a value
        // representable with exactly 2 decimal places.
        return source.setScale(2, RoundingMode.UNNECESSARY);
    }

    private static String normalizeCurrency(String source) {
        Objects.requireNonNull(source, "currencyCode");

        String code = source.trim().toUpperCase(Locale.ROOT);
        Currency.getInstance(code); // Reject invalid currency codes.
        return code;
    }

    public BigDecimal amount() {
        return amount;
    }

    public String currencyCode() {
        return currencyCode;
    }

    public Money add(Money other) {
        Objects.requireNonNull(other, "other");

        requireSameCurrency(other);
        return Money.of(amount.add(other.amount), currencyCode);
    }

    public Money subtract(Money other) {
        Objects.requireNonNull(other, "other");

        requireSameCurrency(other);
        return Money.of(amount.subtract(other.amount), currencyCode);
    }

    public boolean isNegative() {
        return amount.signum() < 0;
    }

    private void requireSameCurrency(Money other) {
        if (!currencyCode.equals(other.currencyCode)) {
            throw new IllegalArgumentException(
                "Cannot combine different currencies: "
                + currencyCode + " and " + other.currencyCode);
        }
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Money)) {
            return false;
        }

        Money that = (Money) other;
        return Objects.equals(amount, that.amount)
            && Objects.equals(currencyCode, that.currencyCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(amount, currencyCode);
    }

    @Override
    public String toString() {
        return amount + " " + currencyCode;
    }
}
```

Decisions to understand:

1. `Money` has no `@Id` because it does not need an independent identity. Two instances with the same amount/currency are considered the same value.
2. The `of` factory centralizes input validation and normalization. Domain code cannot arbitrarily set `amount = null` or `currencyCode = "???"`.
3. `BigDecimal(String)` is used to construct values accurately from decimal strings, avoiding `new BigDecimal(0.1)`.
4. `setScale(2, UNNECESSARY)` normalizes `1`, `1.0`, and `1.00` to `1.00`, while rejecting inputs that would require rounding. Any rounding policy when rounding is genuinely required must live in the operation/use case with explicit business rules.
5. `add` and `subtract` preserve the currency and reject adding/subtracting different units. Currency conversion is a separate domain operation requiring exchange rates, effective timestamps, and rounding rules.
6. The sample allows negative amounts at the `Money` level to support differences, adjustments, or refunds. If a **selling price** cannot be negative, that invariant belongs in `Product` or a specialized `NonNegativeMoney` type.
7. `Objects.equals`/`Objects.hash` express equality over the components. The provider can instantiate the object via the no-arg constructor and assign fields afterward; application code should only use validly initialized values.
8. Both `BigDecimal` and `String` are themselves immutable; domain code has no setters to mutate fields after `Money` is created.

**Intentional limitation:** `Currency.getInstance` checks whether the code is recognized by Java, but does not confirm whether that currency is permitted for payment in the application's market. If the domain accepts only a specific set of currencies, validate against that set or build a dedicated rule.

### 5.2. BigDecimal Equality: Why Must Scale Be Standardized?

`BigDecimal` has two comparison concepts that must be distinguished:

```java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.compareTo(b) == 0); // true
System.out.println(a.equals(b));          // false
```

`compareTo` compares numeric value, whereas `equals` also considers scale. If a value object computes `equals` using `compareTo` while still hashing with `BigDecimal.hashCode()`, **two equal objects can have different hash codes**, violating the `equals/hashCode` contract.

The `Money` sample above **normalizes the scale** at creation time so `BigDecimal.equals/hashCode` can be used consistently for normalized values. If a system requires multiple different scales, you must define another canonical form and apply it to both `equals` and `hashCode`.

In particular, never use `double` as the basis for monetary equality because decimal representation errors can leak into business conditions.

### 5.3. Do Not Hide Validation in Persistence Annotations

`@Embeddable` does not automatically check for negative money or mismatched currencies. `@Column(nullable=false)` primarily supplies mapping/DDL metadata; the application still needs factories/constructors to guard invariants, the database needs constraints, and other data ingestion paths must also be controlled.

When the provider hydrates an entity from stored rows, it can assign fields directly **without calling the `Money.of` factory**. Therefore, bad data from direct SQL, faulty migrations, or historical data can still enter the object. Production designs typically combine:

- **Domain validation:** factories and value-replacement methods.
- **Bean Validation:** e.g., `@NotNull`, `@Valid`, custom validators if the application integrates Jakarta Validation.
- **Database constraints:** `NOT NULL`, `CHECK`, `UNIQUE`, and appropriate column types.
- **Migrations and backfills:** cleaning up legacy data before tightening new constraints.

No single layer should be treated as a complete substitute for all the other layers.

## 6. Mapping Money to an Entity Using @Embedded

Suppose `Product` has a selling price `unitPrice`. Because `Money` consists of two components, we store it in **two columns of the product table**:

```text
products
+----+----------+-------------------+---------------------+
| id | sku      | unit_price_amount | unit_price_currency |
+----+----------+-------------------+---------------------+
| 10 | PEN-001  |            12.50  | USD                 |
+----+----------+-------------------+---------------------+
```

Mapping:

```java
package demo.domain;

import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 32)
    private String sku;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "amount",
            column = @Column(
                name = "unit_price_amount",
                nullable = false,
                precision = 19,
                scale = 2
            )
        ),
        @AttributeOverride(
            name = "currencyCode",
            column = @Column(
                name = "unit_price_currency",
                nullable = false,
                length = 3
            )
        )
    })
    private Money unitPrice;

    protected Product() {
        // JPA
    }

    public Product(String sku, Money unitPrice) {
        this.sku = Objects.requireNonNull(sku, "sku");
        changeUnitPrice(unitPrice);
    }

    public Long getId() {
        return id;
    }

    public Money getUnitPrice() {
        return unitPrice;
    }

    public void changeUnitPrice(Money replacement) {
        Objects.requireNonNull(replacement, "unitPrice");

        if (replacement.isNegative()) {
            throw new IllegalArgumentException(
                "Unit price cannot be negative");
        }
        this.unitPrice = replacement;
    }
}
```

In this example, `Product` is an **Entity** with an ID, whereas `Money` is a **Value Object** embedded in the state of `Product`. Changing the selling price **does not change the identity of `Product`**.

`@AttributeOverride(name = "amount")` and `@AttributeOverride(name = "currencyCode")` specify the physical columns for **the fields of `Money`**, not the getter names on `Product`. `precision = 19, scale = 2` is useful mapping metadata, but actual DDL and database capabilities must be verified; domain bounds and arithmetic policies must still be written explicitly.

### 6.1. Usage Inside a Transaction

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

try {
    Product product = em.find(Product.class, productId);

    if (product == null) {
        throw new IllegalArgumentException("Unknown product: " + productId);
    }

    product.changeUnitPrice(Money.of("19.90", "USD"));

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

This snippet assumes `em` is an `EntityManager` from a `RESOURCE_LOCAL` persistence unit created and closed in an outer scope. The `Product` entity retrieved via `find` inside the transaction is typically managed; the provider detects the change to the embedded field on flush/commit.

The domain mindset here is to **replace the entire `Money` value**, rather than calling `product.getUnitPrice().setAmount(...)`. This preserves the "amount travels with currency" invariant and avoids mutating a value object referenced by multiple code paths.

In a Spring application using `@Transactional`, transactions are managed by Spring; do not mechanically reuse resource-local `getTransaction()`.

## 7. Embedding the Same Value Object Type Multiple Times

An order can have both a **shipping address** and a **billing address**. Both are `Address`, yet each needs its own columns. This is the natural situation for `@AttributeOverrides`.

### 7.1. Domain Type Address

```java
package demo.domain;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Embeddable;

import java.util.Objects;

@Embeddable
@Access(AccessType.FIELD)
public class Address {

    private String street;
    private String city;
    private String countryCode;

    protected Address() {
        // JPA
    }

    public Address(String street, String city, String countryCode) {
        this.street = requireText(street, "street");
        this.city = requireText(city, "city");
        this.countryCode = requireText(countryCode, "countryCode");
    }

    private static String requireText(String text, String fieldName) {
        Objects.requireNonNull(text, fieldName);
        String result = text.trim();
        if (result.isEmpty()) {
            throw new IllegalArgumentException(fieldName + " must not be blank");
        }
        return result;
    }

    public String getStreet() {
        return street;
    }

    public String getCity() {
        return city;
    }

    public String getCountryCode() {
        return countryCode;
    }

    public Address withCity(String newCity) {
        return new Address(street, newCity, countryCode);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Address)) return false;
        Address that = (Address) other;
        return Objects.equals(street, that.street)
            && Objects.equals(city, that.city)
            && Objects.equals(countryCode, that.countryCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city, countryCode);
    }
}
```

Here, `Address` has no `id`, no public setters, and provides `withCity` to create a new instance. Equality uses the domain-meaningful components chosen by the model. In an international system, address formats are often much more complex; country codes, postal codes, administrative regions, and normalization rules must be designed according to the product's supported scope. Do not automatically strip diacritics, convert everything to uppercase, or concatenate display strings to serve as an address identifier key.

### 7.2. Two @Embedded Fields in the Same Entity

```java
package demo.domain;

import jakarta.persistence.*;

import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "ship_street", nullable = false)
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "ship_city", nullable = false)
        ),
        @AttributeOverride(
            name = "countryCode",
            column = @Column(
                name = "ship_country_code", nullable = false, length = 3)
        )
    })
    private Address shippingAddress;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "bill_street", nullable = false)
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "bill_city", nullable = false)
        ),
        @AttributeOverride(
            name = "countryCode",
            column = @Column(
                name = "bill_country_code", nullable = false, length = 3)
        )
    })
    private Address billingAddress;

    protected PurchaseOrder() {
        // JPA
    }

    public PurchaseOrder(Address shipping, Address billing) {
        this.shippingAddress =
            Objects.requireNonNull(shipping, "shipping");
        this.billingAddress =
            Objects.requireNonNull(billing, "billing");
    }

    public Address getShippingAddress() {
        return shippingAddress;
    }

    public void changeShippingAddress(Address replacement) {
        this.shippingAddress =
            Objects.requireNonNull(replacement, "replacement");
    }
}
```

At the data level, a row in `purchase_orders` might look like:

```text
id | ship_street | ship_city | ship_country_code |
   | bill_street | bill_city | bill_country_code
```

There is no separate `addresses` table just because the `Address` class is used. On each embedding, the value's attributes are mapped into columns of the owning entity's table. If you do not override when embedding multiple instances, default column names may collide or depend on the provider's naming strategy.

### 7.3. Nullability Decisions for a Multi-Column Value Object

An `@Embedded Address` can be considered `null` when absent, but actual representation depends on the mapping/provider and column values. For a three-column `Address`, the following states can arise:

```text
street = null, city = null, country = null
street = "12 ...", city = null, country = "VN"
street = "12 ...", city = "HCM", country = "VN"
```

The domain must decide whether the address is **required**, **optional**, or allowed to be **partial**. If a required address must be complete, you can use `NOT NULL` on the columns, entity validation, and domain constructors; if the address is optional, you can allow the entire column group to be null and add an "either all null or all populated" constraint at the database level when appropriate.

Do not assume `@Embedded` automatically enforces an "all fields or no fields" rule.

## 8. Single-Column Value Objects: AttributeConverter

Not every value object needs multiple columns. A **product code** can be a single string, yet carry its own domain meaning and rules:

- Must not be blank.
- Accepts only a specified character set.
- Case-insensitive code convention.
- Normalized upon creation.
- Two codes with the same normalized form are equal.

In this case, the domain model can be a standalone Java class, while the database stores only a single `VARCHAR` column. `AttributeConverter` is an appropriate choice.

### 8.1. Domain Type ProductCode

```java
package demo.domain;

import java.util.Locale;
import java.util.Objects;

public final class ProductCode {

    private final String value;

    private ProductCode(String normalized) {
        this.value = normalized;
    }

    public static ProductCode of(String raw) {
        Objects.requireNonNull(raw, "productCode");

        String code = raw.trim().toUpperCase(Locale.ROOT);
        if (!code.matches("[A-Z0-9][A-Z0-9._-]{1,31}")) {
            throw new IllegalArgumentException(
                "Product code must be 2..32 valid characters");
        }
        return new ProductCode(code);
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ProductCode)) return false;
        ProductCode that = (ProductCode) other;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return value;
    }
}
```

This class **does not need `@Embeddable` or a JPA constructor**: when mapped via a converter, JPA treats it as an attribute converted to a single column. It is a pure Java immutable value object.

The regex rule above is a **sample domain** example, not a universal product code standard. Replace it with your real system's rules.

### 8.2. Converter

```java
package demo.persistence;

import demo.domain.ProductCode;

import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class ProductCodeConverter
        implements AttributeConverter<ProductCode, String> {

    @Override
    public String convertToDatabaseColumn(ProductCode attribute) {
        return attribute == null ? null : attribute.value();
    }

    @Override
    public ProductCode convertToEntityAttribute(String dbData) {
        return dbData == null ? null : ProductCode.of(dbData);
    }
}
```

Two conversion directions:

```text
Java domain:
ProductCode.of(" pen-001 ")  -> ProductCode("PEN-001")
                                 |
                                 | convertToDatabaseColumn
                                 v
Database:
VARCHAR sku = "PEN-001"
                                 |
                                 | convertToEntityAttribute
                                 v
Java domain:
ProductCode("PEN-001")
```

Attach the converter to the field:

```java
@Convert(converter = ProductCodeConverter.class)
@Column(name = "sku", nullable = false, unique = true, length = 32)
private ProductCode sku;
```

If you want to apply this converter to the `Product` class in section 6, replace the `String sku` field with `ProductCode sku` and update the corresponding constructor to `Product(ProductCode sku, Money unitPrice)`. This is an improved version, not a different entity.

- `autoApply = false`: the converter is only applied where `@Convert` is declared.
- If `autoApply = true` is enabled, it can apply automatically to attributes of the same type across the persistence unit per JPA rules; avoid unintended side effects.
- `@Column(unique = true)` is metadata; the uniqueness rule must exist in the actual schema, especially when environments use migrations rather than auto-generated DDL.
- Normalization in Java only applies when values pass through the factory/converter. If there are direct SQL write paths, normalization and uniqueness must also be enforced at the database/ingestion layer.

### 8.3. Choosing @Convert or @Embedded?

| Question | `AttributeConverter` | `@Embeddable` + `@Embedded` |
|---|---|---|
| Physical stored data | Typically a single JDBC value / target column | Multiple attributes/columns in the owner table, or more complex mapping |
| Example | `ProductCode` → `VARCHAR` | `Money` → amount + currency |
| Querying by sub-component | Depends on how the converter encodes it; DB only sees one column | JPQL can navigate sub-attributes, such as `p.price.amount` |
| Mapping decoupled from internal details | Converter controls serialization to column | JPA inspects the persistent fields of the embeddable |
| When appropriate | A single value with domain invariants/logic | A structured group of values whose components need querying |

A value object can have two Java fields yet be serialized into a single JSON/text column via a converter; conversely, a single-field VO can still be `@Embeddable`. The decision depends on query, indexing, constraint, portability, and schema requirements. Avoid putting both `@Convert` and `@Embedded` on **the same attribute** as two simultaneous mapping mechanisms.

## 9. Collections of Value Objects with @ElementCollection

Sometimes an entity owns **multiple values**, none of which have an independent lifecycle. For example, an article has multiple content tags. If tags are not managed as entities in the domain, you can use `Set<Tag>` and `@ElementCollection`.

### 9.1. Tag as a Value Object

```java
package demo.domain;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.util.Locale;
import java.util.Objects;

@Embeddable
@Access(AccessType.FIELD)
public class Tag {

    @Column(name = "tag_value", nullable = false, length = 40)
    private String value;

    protected Tag() {
        // JPA
    }

    public Tag(String input) {
        Objects.requireNonNull(input, "tag");

        String normalized =
            input.trim().toLowerCase(Locale.ROOT);

        if (normalized.isEmpty() || normalized.length() > 40) {
            throw new IllegalArgumentException("Invalid tag");
        }
        this.value = normalized;
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Tag)) return false;
        Tag that = (Tag) other;
        return Objects.equals(value, that.value);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(value);
    }
}
```

Because `Tag` provides no setters and `value` does not change after creation, it is suitable as an element of a `HashSet`. If `value` were allowed to mutate in place while inside the Set, its hash code would change and `contains`/`remove` could fail to locate the element.

### 9.2. Entity Owning the Collection

```java
package demo.domain;

import jakarta.persistence.*;

import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

@Entity
@Table(name = "articles")
public class Article {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "article_tags",
        joinColumns = @JoinColumn(name = "article_id")
    )
    private Set<Tag> tags = new HashSet<>();

    protected Article() {
        // JPA
    }

    public void addTag(Tag tag) {
        tags.add(Objects.requireNonNull(tag));
    }

    public void removeTag(Tag tag) {
        tags.remove(tag);
    }

    public Set<Tag> getTags() {
        return java.util.Collections.unmodifiableSet(tags);
    }
}
```

The storage structure can be:

```text
articles
  id (PK)

article_tags
  article_id (FK -> articles.id)
  tag_value
```

There is no independent `Tag` entity and no `@Id` for each collection element. `article_tags` is a table storing values belonging to `Article`. If the domain needs to manage shared tags with creator info, moderation status, usage counts, or separate relationships, **`Tag` may need to become an entity**, and the mapping will change to an entity association.

`@ElementCollection` defaults to lazy loading per the JPA specification, though actual SQL behavior still depends on the provider and access pattern. Do not assume a single SQL statement for every collection mutation: some providers may delete and re-insert multiple rows when the set of values changes, depending on the mapping and row identification. Observe the generated SQL before using large or frequently updated collections.

### 9.3. Sets in JPA Require Stable equals/hashCode

With value objects, equality by **immutable content** is natural:

```java
Set<Tag> tags = new HashSet<>();

tags.add(new Tag("Java"));
tags.add(new Tag(" java "));

System.out.println(tags.size()); // 1
```

Both `Tag` instances have the same normalized value, so they deduplicate in the Set. However, a Set only enforces uniqueness in Java memory. When data consistency matters, the database schema should also have an appropriate unique constraint on the `(article_id, tag_value)` pair; that must be configured/managed in migrations.

Distinguish `@ElementCollection` from `@OneToMany`:

| Characteristic | `@ElementCollection` | `@OneToMany` |
|---|---|---|
| Elements | Basic type or embeddable/value | Entities with independent identity |
| Lifecycle | Belongs to the owning entity | Depends on mapping, cascade, and ownership |
| Per-element ID | No independent entity ID | Entity typically has `@Id` |
| Independent lookup via EntityManager | Cannot `find(Tag.class, id)` | Can `find(ChildEntity.class, id)` |
| Examples | Tag set, value group, code list | Order–OrderLine, Customer–AddressEntity if address has identity |

Do not use `@ElementCollection` merely to "avoid creating an entity" when elements genuinely have their own lifecycle or data volume makes collection updates a bottleneck.

## 10. Querying with Value Objects in JPA

With `@Embedded`, JPQL normally uses **Java property names** of the object graph, not directly the column names in the database.

Example finding products priced at `10.00 USD` or higher:

```java
List<Product> products = em.createQuery(
        "select p from Product p " +
        "where p.unitPrice.currencyCode = :currency " +
        "and p.unitPrice.amount >= :minimum",
        Product.class)
    .setParameter("currency", "USD")
    .setParameter("minimum", new BigDecimal("10.00"))
    .getResultList();
```

`p.unitPrice.currencyCode` traverses the embedded `unitPrice` field to the `currencyCode` field of `Money`; the provider maps it down to `unit_price_currency`. The currency condition **must not be omitted** when comparing amounts because `100.00 USD` and `100.00 VND` cannot be compared directly in purchasing power.

With `@Convert`, querying by the value object attribute:

```java
ProductCode code = ProductCode.of("PEN-001");

List<Product> products = em.createQuery(
        "select p from Product p where p.sku = :sku",
        Product.class)
    .setParameter("sku", code)
    .getResultList();
```

This snippet assumes `Product.sku` has been changed to type `ProductCode` and configured with `@Convert` as in section 8. When querying via JPQL over a converted attribute, the provider applies the converter according to the mapping. With native SQL, the SQL operates directly on physical columns, so do not assume the provider will automatically convert every native parameter to/from a value object via the same mechanism.

### 10.1. Value Objects Do Not Eliminate the Need for Index Design

`@Embedded` still maps to real columns in the owning table. If queries frequently filter by `unit_price_currency` and `unit_price_amount`, the database may need an appropriate index. If filtering heavily by `sku`, a unique index or query-supporting index is needed.

Do not let domain abstractions make you forget the physical data layout. The domain may call a "price" an immutable `Money`, but the query optimizer still sees numeric and string columns.

## 11. Value Objects and Consistency During Updates

### 11.1. Replace the Whole Value Instead of Mutating Individual Components

Suppose a requirement changes the selling price from 100 USD to 120 EUR. If code mutates field by field:

```java
price.setAmount(new BigDecimal("120.00"));
price.setCurrencyCode("EUR");
```

between the two assignments there is an intermediate state of **120 USD**, which could be observed or misused by other logic. With an immutable value, the caller supplies the complete value:

```java
product.changeUnitPrice(Money.of("120.00", "EUR"));
```

`Product` validates the price invariant, and the provider subsequently synchronizes the corresponding columns when the transaction completes. If converting from USD to EUR is a currency exchange workflow, **you must use an exchange rate with a timestamp/business policy**; do not merely change the currency code on the same amount.

### 11.2. Placing Invariants in the Right Location

| Invariant | Appropriate Location |
|---|---|
| Money must have valid amount and currency | `Money.of` |
| Two Money values to be added must have the same currency | `Money.add` |
| Product selling price must not be negative | `Product.changeUnitPrice` or a specialized selling-price type |
| SKU follows format rules | `ProductCode.of` |
| Each SKU belongs to at most one Product | Database unique constraint + domain conflict handling |
| Address must have street/city/country | `Address` factory/constructor and constraints |
| Shipped order cannot change address | `Order`/aggregate behavior and state rules |
| Two transactions cannot silently overwrite each other | Transactions/locking/versioning on entity and database |

**A value object should protect what is always true for that value itself.** Rules involving entity state, authorization, or multiple aggregates typically belong in the corresponding entity, aggregate, or domain service.

### 11.3. Historical Data and Value Snapshots

In e-commerce, the shipping address on a **placed order** is typically a snapshot of the address at checkout time. If a customer later edits their default address, past orders usually **must not have their history altered**. This is a strong case for storing an `Address` value object inside `Order` rather than forcing every order to reference a shared `Address` entity.

Similarly, the unit price at purchase time can be a `Money` stored in `OrderLine`, even as the product's current price changes. The domain must decide what is a **point-in-time value** and what is a **relationship to an entity whose data evolves**.

## 12. Dates/Times, Units of Measure, and Identifiers

The Value Object mindset does not apply only to `Money`.

### 12.1. DateRange / ValidityPeriod

A `ValidityPeriod` consisting of `startInclusive` and `endExclusive` is valid only when start is before end. Operations can include `contains(date)`, `overlaps(other)`, and `intersect(other)`, with explicitly documented boundary conventions.

When mapped in JPA with `@Embeddable`, two `LocalDate` attributes correspond to two `DATE` columns. **`LocalDate` carries no timezone**; it is suited for a calendar date rather than representing an exact instant on the timeline. For absolute points in time, consider `Instant` and a consistent timezone/UTC policy.

### 12.2. Quantity with Units

```text
Quantity(5, "kg")
Quantity(5000, "g")
```

These two values can be equivalent after conversion, but equality and storage must follow the designed rules. If a system uses multiple units, conversion rules, precision, and unit types are needed; do not add `5` and `5000` without knowing their units.

If a single canonical unit (e.g., grams) is chosen as the internal representation, the factory can convert inputs into that unit. Equality/hashing based on the canonical representation will be simpler and more consistent.

### 12.3. EmailAddress / PhoneNumber / CustomerCode

These types help prevent mixing up `String` parameters. However, normalization requires care:

- Email local-parts have complex rules; do not automatically assume every email address can be lowercased entirely without affecting semantics.
- Phone numbers involve country codes, input formats, and display formatting. A canonical format such as E.164 can be appropriate if the product scope allows it and a reliable validation tool is used.
- A customer code may be an immutable business key or merely a mutable display code; the two cases should not share the same equality policy.

The label "Value Object" is no substitute for writing the **specific domain rules** of each type.

## 13. Common Design Pitfalls

### 13.1. Value Object with Only Getters/Setters and No Rules

```java
class Money {
    BigDecimal amount;
    String currency;
}
```

This snippet only groups fields; it does not enforce invariants or provide meaningful operations. It might be a suitable DTO in some contexts, but it does not realize the strength of a value object in the domain.

### 13.2. Using @Entity for Every Data Group

If `Money` is an entity with its own ID, storing prices may require a money table, foreign keys, a separate lifecycle, and unnecessary joins. A Value Object can be embedded directly in its owner. **Only use an entity when the object genuinely has an identity and lifecycle to manage.**

### 13.3. Confusing Immutability with Mandatory final Class/Fields

In plain Java, `final` fields express immutability. With traditional JPA `@Embeddable`, however, a no-arg constructor and field access by the provider are practical requirements. Do not force `final` on the class or persistent fields purely for immutability if your provider does not support it. Some versions/providers support constructor mapping, records, or advanced immutability strategies; verify what your actual stack supports. A broadly safe pattern is a class with no public mutators, domain constructors producing valid values, and JPA hydrating via field access.

### 13.4. Including Collections or Related Entities in equals/hashCode

A Value Object should compare **the components that truly define its value**. Including a mutable/lazy association or object graph in `equals()` can cause recursion, unintended queries, or equality results that change based on data not belonging to the value.

For example, with `Address`, compare street/city/country. There is no need to touch `Customer.orders` to compare two addresses.

### 13.5. Mutating a Value Object's Field After Adding It to a Set

```java
Set<Address> addresses = new HashSet<>();
Address address = new Address("12 A", "HCM", "VN");
addresses.add(address);

// If address had a setter changing city, the hash could change
// and Set.contains / removal could fail.
```

The design in this lesson only allows `address.withCity(...)` returning a new object. When replacing a value in a Set, **remove the old value and add the new value** using objects with stable equality/hashing. With `@ElementCollection Set<Tag>`, this rule is especially important.

### 13.6. Confusing a Business Key with Long-Term Entity Identity

`ProductCode` can be a value object, yet `Product` still has its own entity identity. If the business allows changing SKUs, decide whether that is a mutable attribute of the same `Product` or an action creating a new `Product`. Do not automatically implement `Product.equals()` based on SKU if the SKU itself can change.

### 13.7. Merging Currencies Without Preserving Currency Code

A single amount column is not enough for multi-currency monetary data. If an API receives `Money` but the schema only stores amount and silently assumes USD, VND data can be misinterpreted. Persistence design must preserve the full meaning of the value object, unless a system convention strictly enforces one currency and is explicitly verified.

### 13.8. Letting Normalization Logic Depend on the Default Locale

For example, if an SKU code must be uppercased according to Latin/A-Z rules, use `Locale.ROOT` or a defined normalization. Using `toUpperCase()` dependent on the host machine's default locale can produce different results in certain languages. For natural-language text or addresses, avoid mechanical normalization if it destroys information.

### 13.9. Thinking @Embeddable Automatically Creates a Separate Table

A standard `@Embedded` maps the value object's fields to columns in the owner's table. To store a collection of values in a secondary table, use `@ElementCollection` with `@CollectionTable`. To give an object its own identity and independent table for standalone lookup, consider an `@Entity`.

### 13.10. Relying Solely on @Column/Bean Validation to Protect the Domain

`@Column(nullable=false)` cannot express "end must be after start" or "two currencies must match when adding." Bean Validation can check certain constraints before writing, but does not automatically cover every write path. Domain factories/behaviors, application transactions, schema constraints, and migrations must work together.

## 14. Testing Value Objects by Domain Behavior

For value objects, the most important tests usually **do not need to start JPA**. You can verify invariants, equality, and operations with plain Java unit tests, then add integration tests to confirm the mapping.

### 14.1. Unit Testing Money

JUnit 5 syntax example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class MoneyTest {

    @Test
    void addsAmountsOfSameCurrency() {
        Money a = Money.of("10.00", "USD");
        Money b = Money.of("2.50", "USD");

        assertEquals(Money.of("12.50", "USD"), a.add(b));
        assertEquals(Money.of("10.00", "USD"), a);
    }

    @Test
    void refusesToAddDifferentCurrencies() {
        Money usd = Money.of("10.00", "USD");
        Money vnd = Money.of("10.00", "VND");

        assertThrows(
            IllegalArgumentException.class,
            () -> usd.add(vnd)
        );
    }

    @Test
    void normalizedScaleProducesConsistentEquality() {
        Money first = Money.of(new BigDecimal("1"), "USD");
        Money second = Money.of(new BigDecimal("1.00"), "usd");

        assertEquals(first, second);
        assertEquals(first.hashCode(), second.hashCode());
    }

    @Test
    void rejectsImplicitRounding() {
        assertThrows(
            ArithmeticException.class,
            () -> Money.of("1.234", "USD")
        );
    }
}
```

These tests express **domain type behavior**: adding matching units, disallowing implicit rounding, and normalizing scale/currency consistently. They do not depend on Hibernate, EclipseLink, or Spring Data JPA.

### 14.2. Persistence Integration Testing

With a test database having a compatible schema:

1. Create a `Product` with `Money.of("15.50", "USD")`.
2. Persist and commit.
3. Create a new `EntityManager` and reload `Product` by ID.
4. Verify `product.getUnitPrice()` equals the original value.
5. Replace `unitPrice` with `Money.of("20.00", "USD")` inside a transaction.
6. Commit, open a new context, and confirm both amount and currency were saved properly.
7. Test data violating `NOT NULL`/`UNIQUE` through an appropriate persistence path to verify database constraints.
8. Query with JPQL on `p.unitPrice.currencyCode` and `p.unitPrice.amount`, checking results.

For `ProductCodeConverter`, add tests:

- Persist `ProductCode.of(" pen-001 ")`; verify the DB stores `PEN-001`.
- Reload via JPA; receive a `ProductCode` object rather than a raw string.
- Query using a `ProductCode` parameter.
- Verify how the application handles legacy database rows that violate factory rules.

For `Set<Tag>`, test adding duplicate tags, removing tags, reloading the collection, and DB uniqueness if required by the business. These are **recommended test scenarios** for the lesson; the illustrative content does not claim they were run in a specific project.

## 15. Design Exercise: Ordering System

Build a mini project with the following requirements:

- `Product` has an immutable `ProductCode` per application rules and `Money unitPrice`.
- `Order` has `Address shippingAddress`, `Money total`, order status, and its own ID.
- `OrderLine` stores the price locked at order placement, quantity, and line total.
- `Article` or `Product` has a `Set<Tag>` of tags.
- A shipped order cannot change its address; changing the address before shipment uses **a new `Address`**.
- Currencies cannot be mixed in addition; currency conversion must go through a separate exchange-rate service.
- Each `ProductCode` may belong to only one `Product` in the DB.

Step-by-step practice:

1. List the **entities** and **value objects** and explain why each does or does not have an independent identity.
2. Write constructors/factories for each value object; clearly document invariants and rejected inputs.
3. Implement `equals()/hashCode()` across the exact value components; handle normalization for consistent comparison.
4. Choose `@Embedded` for multi-column structures, `@Convert` for single-column codes, and `@ElementCollection` for value sets.
5. Define database constraints and migrations before persisting real data.
6. Build use cases for changing price, replacing address, and adding/removing tags via value replacement.
7. Observe the SQL when updating `@ElementCollection`; inspect statement count and affected rows.
8. Write unit tests for domain behavior and integration tests for mappings and constraints.

### 15.1. Responsibility Breakdown Diagram

```text
Application / Service
    |
    | creates unit of work, manages transaction, invokes domain
    v
Entity: Order
    |  id, status, lines
    |
    +-- Address shippingAddress (Value Object)
    |     street, city, countryCode
    |
    +-- Money total (Value Object)
    |     amount, currencyCode
    |
    +-- OrderLine (Entity or lifecycle-owned structure,
          depending on domain requirements)
          |
          +-- Money agreedPrice (Value Object)

JPA provider:
    @Entity -> table and identity
    @Embedded -> multiple columns in owner table
    @Convert -> single column via converter
    @ElementCollection -> value collection owned by owner

Database:
    PK / FK / UNIQUE / CHECK / NOT NULL / INDEX
```

In this diagram, `OrderLine` may be an entity inside the `Order` aggregate or another model depending on identity/lifecycle needs. Do not automatically treat every element in an `Order` collection as a value object.

## 16. Summary of Selection Criteria

| If the data… | Design Direction |
|---|---|
| Has independent identity, lifecycle, and history | Model as `@Entity` |
| Is identified by content and has its own invariants | Create a Value Object |
| Has one stored value and domain rules | Value Object + `AttributeConverter` |
| Has multiple components needing separate storage/querying | Value Object + `@Embeddable`/`@Embedded` |
| Has the same type embedded twice in one owner | Use `@AttributeOverrides` for explicit column names |
| Is a set of values tied to the owner entity's lifecycle | Consider `@ElementCollection` |
| Needs content-based comparison in Set/Map | Design equality/hashing over **stable** values |
| Has validation spanning multiple entities or domain state | Place on the appropriate entity, aggregate, or domain service |
| Can be written by multiple systems/transactions | Add database constraints, migrations, and concurrency strategies |

**Takeaway principle:** *A good value object carries domain meaning, represents only valid states, and provides behavior based on those values*. When integrating JPA, choose a mapping that preserves these semantics in full; JPA is the persistence mechanism, while the rules for "what makes a valid value" remain in the domain model.
