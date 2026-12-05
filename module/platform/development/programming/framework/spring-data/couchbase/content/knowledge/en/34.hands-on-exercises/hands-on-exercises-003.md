# Nested Document Mapping and Money or Time Converters in Spring Data Couchbase

> **Chapter:** Hands-on Exercises  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer with Spring Data using document mapping, repository, `CouchbaseTemplate`, and SQL++; applying buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to control performance, consistency, and operability.

## 1. Objectives and Deliverables

This lab builds an **order placement service** with a root document containing the **customer at purchase time**, **shipping address**, **line items list**, **unit prices**, **total amount**, and **order placement timestamp**. The focus is how Spring Data Couchbase maps a **Java object graph** to nested JSON while using **custom converters** when Java types and storage representations differ.

Upon completing this exercise, you will be able to:

1. Distinguish a root document from embedded objects, nested arrays, and ID-based references.
2. Design a `PurchaseOrderDocument` aggregate containing `CustomerSnapshot`, `ShippingAddress`, and `List<OrderLine>`.
3. Apply `@Id`, `@Version`, `@Document`, `@Scope`, `@Collection`, and `@Field` at the right levels.
4. Design a `Money` value object with `BigDecimal`, `Currency`, and **lossless** rounding rules.
5. Implement bidirectional `@WritingConverter` and `@ReadingConverter` for `Money ↔ String`.
6. Apply custom `OffsetDateTime ↔ String` conversion under a **UTC** and ISO-8601 policy.
7. Register converters in `CouchbaseCustomConversions` and verify read/write round-trips.
8. Create orders, read by ID, update with CAS, and compare stored JSON against Java objects.
9. Query nested fields and arrays using SQL++, understanding GSI and scan consistency requirements.
10. Write unit tests, integration tests, and migration tests, and classify converter, currency, and time-zone errors.
11. Recognize the limits of embedded snapshots, schema changes, precision, TTL, and business invariants.
12. Turn this exercise into a safe pre-production acceptance checklist.

### 1.1. What Will Appear in Couchbase

~~~json
{
  "order_no": "PO-20261125-001",
  "status": "CREATED",
  "customer": {
    "customer_code": "CUS001",
    "display_name": "Nguyen Van A"
  },
  "shipping_address": {
    "city": "Da Nang",
    "country_code": "VN",
    "address_line": "12 Example Street"
  },
  "items": [
    {
      "line_no": 1,
      "sku": "BOOK001",
      "quantity": 2,
      "unit_price": "USD|12.30"
    },
    {
      "line_no": 2,
      "sku": "PEN001",
      "quantity": 1,
      "unit_price": "USD|1.40"
    }
  ],
  "total": "USD|26.00",
  "placed_at": "2026-11-25T03:00:00Z",
  "placed_at_epoch_ms": 1795575600000
}
~~~

The Document ID is stored in Couchbase metadata, e.g., `po::LAB1::PO-20261125-001`. Spring Data may add a `_class` discriminator and system fields depending on configuration; the JSON above is the **target business representation**, not a byte-for-byte dump verified from a running cluster.

The `unit_price` and `total` amounts are converted into **canonical strings**. `placed_at` stores the absolute UTC instant; `placed_at_epoch_ms` is a numeric field for time-based filtering/sorting under a clear policy. Because money is stored as a string, you cannot run SQL++ `SUM(total)` directly; a later section analyzes when to adjust the schema.

### 1.2. Intentionally Bounded Scope

- Use a **dedicated lab bucket**, never run against production.
- Never accept product prices or exchange rates from user requests without verification.
- One order is one document/aggregate: editing multiple embedded lines shares a single root replace.
- Sum only lines of the **same currency**; do not convert between USD and VND automatically.
- Do not implement real payment, inventory reservation, or event publishing in this exercise.
- Do not claim the snippets have been built: verify exact Spring Boot, Spring Data Couchbase, Java SDK, and Couchbase Server versions in your project.
- Practice with Java 21 or a JDK matching your chosen Spring Boot version.

## 2. Nested Documents and Aggregate Boundaries

In Couchbase, a JSON document can contain objects, arrays, numbers, strings, and booleans. Spring Data Couchbase mapping turns nested POJOs into nested JSON rather than automatically creating a new collection per class.

~~~mermaid
flowchart TB
    Root["PurchaseOrderDocument<br/>@Document / @Id / @Version"]
    Customer["CustomerSnapshot<br/>Embedded object"]
    Address["ShippingAddress<br/>Embedded object"]
    Items["List<OrderLine><br/>JSON array"]
    L1["OrderLine #1<br/>sku, quantity, Money"]
    L2["OrderLine #2<br/>sku, quantity, Money"]
    Total["Money total<br/>Custom conversion"]
    Time["OffsetDateTime placedAt<br/>UTC conversion"]
    Root --> Customer
    Root --> Address
    Root --> Items
    Root --> Total
    Root --> Time
    Items --> L1
    Items --> L2
~~~

For a root document:

- `@Id` applies to the **root key**; it does not assign a Couchbase ID to `OrderLine`.
- `@Version` guards CAS for the **entire root document**, not per line independently.
- Nested objects live in the **same document**; a root KV replace is atomic for that document.
- Partial updates can use **sub-document operations** when appropriate, but this first exercise uses root mapping to clarify converters and CAS.
- If an order has dozens of lines, embedding is usually fine. If it has hundreds of thousands of lines, document bloat, hot-document contention, and size limits make embedding unsuitable.

### 2.1. When to Snapshot vs. Reference?

`CustomerSnapshot` records the customer's name/code **at order creation time**. If the customer changes their name a month later, historical orders still reflect the details used during that transaction.

If displaying an order must always show the **current customer profile**, store a `customerId` referencing a customer collection; cross-document updates have no automatic relational ORM join. You can use KV multi-get or SQL++ JOIN depending on use case and indexes, which is a different design trade-off.

| Design | Advantage | Trade-off |
|---|---|---|
| Embedded snapshot | Reading an order by ID retrieves all info in one call; historical state stays stable | Duplicated data; profile updates do not propagate to past orders |
| ID reference | Centralized profile data | Multiple reads/joins; must handle broken links |
| Combined snapshot + ID | Preserves history and identifies source entity | Requires rules when source is deleted or altered |

### 2.2. Document Size Limits and Hot Keys

Couchbase enforces document size limits and performance constraints; never embed unbounded history in a single document. When multiple writers concurrently edit lines of the same order, the entire root shares one CAS, increasing conflict rates. Choose aggregate boundaries based on **atomic read/write needs** and actual volume—not merely because JSON allows nesting.

## 3. Java ↔ JSON Conversion Flow Diagram

~~~mermaid
flowchart LR
    HTTP["POST /orders"]
    Service["OrderService<br/>Validate/calculate total"]
    Mapping["Spring Data<br/>MappingCouchbaseConverter"]
    Converter["CustomConversions<br/>Money / OffsetDateTime"]
    KV["Couchbase Data Service<br/>JSON document"]
    HTTP --> Service --> Mapping
    Mapping -->|"Money ↔ String"| Converter
    Converter --> Mapping
    Mapping --> KV
    KV -->|"Get by @Id"| Mapping
    Mapping --> Service
~~~

Two behaviors must be distinguished:

1. **Default object mapping:** `CustomerSnapshot`, `ShippingAddress`, and `OrderLine` become nested JSON objects/arrays.
2. **Custom conversion:** a `Money` field becomes a **scalar string** rather than being serialized by the mapper as an object `{currency, amount}`.

If you misregister a converter or forget the reading converter, writes may succeed while reads fail. Therefore, **round-trip testing against real lab data** is a mandatory acceptance criterion, not just compilation.

## 4. Setting Up Spring Boot and Couchbase

### 4.1. Project

In Spring Initializr, select:

- Spring Web.
- Spring Data Couchbase.
- Jakarta Bean Validation.
- Spring Boot Starter Test.

Example dependencies in `pom.xml` generated by Initializr (keep the parent/BOM of your chosen Spring Boot version intact):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-couchbase</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

This is a **fragment**, not a standalone buildable POM. Use the right Spring Boot BOM to avoid forcing incompatible Spring Data/SDK versions.

### 4.2. Suggested Source Structure

~~~text
src/main/java/com/example/po/
  PurchaseOrderApplication.java
  Money.java
  MoneyToStringConverter.java
  StringToMoneyConverter.java
  OffsetDateTimeToStringConverter.java
  StringToOffsetDateTimeConverter.java
  CouchbaseMappingConfiguration.java
  CustomerSnapshot.java
  ShippingAddress.java
  OrderLine.java
  PurchaseOrderDocument.java
  PurchaseOrderRepository.java
  CreateOrderRequest.java
  PurchaseOrderResponse.java
  PurchaseOrderService.java
  PurchaseOrderController.java
  PurchaseOrderExceptionHandler.java
src/main/resources/
  application.yml
src/test/java/com/example/po/
  MoneyConversionTest.java
  TimeConversionTest.java
  PurchaseOrderMappingIT.java
~~~

Java snippets belong to package `com.example.po`. Each public class/record must reside in a properly named file per Java rules.

### 4.3. Creating the Keyspace in the Lab

~~~text
Bucket: commerce_lab
Scope: sales
Collection: purchase_orders

Sample document key:
po::LAB1::PO-20261125-001
~~~

Use the Couchbase Web Console or an authorized admin tool to create the bucket/scope/collection. Only the Data Service is required for KV CRUD by ID. To query by `status`, `sku`, or timestamp via SQL++, you need the Query/Index Service and a GSI.

Never auto-run DDL or create a primary index every time a Spring Boot instance starts. Index deployment should stay separate from runtime permissions.

### 4.4. Configuring `application.yml`

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_CONNECTION_STRING}"
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"
  data:
    couchbase:
      bucket-name: commerce_lab

server:
  port: 8080
~~~

For example, `CB_CONNECTION_STRING=couchbase://127.0.0.1` locally. For Capella, use `couchbases://...` and configure TLS/certificate chains properly. The Spring Boot account only needs Data Reader/Writer and Query permissions for the app's keyspace; **never use production admin credentials**.

~~~java
package com.example.po;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class PurchaseOrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(PurchaseOrderApplication.class, args);
    }
}
~~~

## 5. Why Not Use `double` for Money?

`double` stores binary floating-point numbers and cannot represent all decimal fractions exactly. Monetary additions can accumulate rounding errors or produce uncontrolled precision drift.

~~~java
// Demonstrates floating-point behavior; NEVER use for money:
System.out.println(0.1d + 0.2d == 0.3d); // false
~~~

Use `BigDecimal` initialized from a **string**, never `new BigDecimal(0.1)`. Beyond the numeric amount, you also need a **currency unit**; `12.30 USD` is not `12.30 EUR`.

### 5.1. Choosing a JSON Representation for Money

| JSON Representation | Example | Pros | Cons |
|---|---|---|---|
| JSON number | `12.30` | Easy numeric querying | Parsers/clients can lose precision; requires scale constraints |
| JSON string | `"USD|12.30"` | Exact decimal preservation, compact; clear custom conversion | Cannot directly run numeric range queries or `SUM` |
| Object with amount string | `{"currency":"USD","amount":"12.30"}` | Readable, extensible schema | Still requires parsing `amount` as decimal |
| Object with minor units | `{"currency":"USD","minorUnits":1230}` | Integer arithmetic and numeric queries on minor units | Must handle currency fraction digits, `long` bounds, and scale |

This exercise chooses **Money ↔ String** to highlight custom conversions clearly. For price reporting, range filtering, or large-scale SQL++ aggregations, an object with numeric minor units **may be preferable**. Do not treat `"USD|12.30"` as the single universally correct storage layout.

### 5.2. `Currency` Is Not an Exchange Rate Service

`Currency.getInstance("USD")` only represents the currency code and default fraction digits; it does **not** supply a USD/VND exchange rate. Likewise, a custom converter only **serializes/deserializes**—it never converts currencies. Foreign-exchange transactions require a separate FX rate source, rate timestamp, rounding policy, and audit trail.

## 6. `Money` Value Object Enforcing Scale, Currency, and Addition Rules

~~~java
package com.example.po;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(Currency currency, BigDecimal amount) {

    public Money {
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(amount, "amount");

        int digits = currency.getDefaultFractionDigits();
        if (digits < 0) {
            throw new IllegalArgumentException(
                "Currency has no defined fraction digits");
        }

        // Do not silently round incoming prices.
        // Allow only numbers representable exactly at this scale.
        amount = amount.setScale(
            digits, RoundingMode.UNNECESSARY);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Unit price cannot be negative in this lab");
        }
        if (amount.precision() > 18) {
            throw new IllegalArgumentException(
                "Amount exceeds lab precision limit");
        }
    }

    public static Money of(
            String currencyCode, String decimalAmount) {
        return new Money(
            Currency.getInstance(currencyCode),
            new BigDecimal(decimalAmount)
        );
    }

    public Money multiply(int quantity) {
        if (quantity < 1) {
            throw new IllegalArgumentException(
                "quantity must be positive");
        }
        return new Money(
            currency,
            amount.multiply(BigDecimal.valueOf(quantity))
        );
    }

    public Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Cannot add two different currencies");
        }
        return new Money(currency, amount.add(other.amount));
    }

    public static Money zero(Currency currency) {
        return new Money(currency, BigDecimal.ZERO);
    }
}
~~~

### 6.1. Principle of No Implicit Rounding

`Money.of("USD","12.345")` must fail because USD has two fraction digits and `12.345` cannot be represented exactly at scale 2. `Money.of("USD","12.300")` succeeds because the trailing digits are zeros; `RoundingMode.UNNECESSARY` proves no precision is lost.

If the business needs VAT or promotional rounding, perform rounding **explicitly before constructing `Money`**, using a business-approved policy such as `HALF_EVEN` or `HALF_UP`. Never hide implicit rounding inside a reading converter.

### 6.2. USD and VND Examples

~~~java
Money usd = Money.of("USD", "12.30");
Money vnd = Money.of("VND", "150000");

Money line = usd.multiply(2); // 24.60 USD
Money total = line.add(Money.of("USD", "1.40"));
// 26.00 USD

// Invalid: different currencies.
total.add(vnd); // IllegalArgumentException
~~~

A currency with 0 default fraction digits like VND does not mean every real-world price in all accounting systems is an integer, but **this is the lab policy** based on ISO default fraction digits. If accounting ledgers require custom scales per currency, define an explicit policy and write migration tests.

### 6.3. Guarding Against Overflow and Input Formatting Abuse

`BigDecimal` is exact but has no default magnitude bound; hence this lab restricts `precision <= 18`. Production systems also need limits on line prices, quantities, and order totals to defend against users sending huge strings (DoS). When reading JSON, never parse a decimal string through `double` before creating a `BigDecimal`.

## 7. Choosing a Stable Wire Format for Money

The converter uses the format:

~~~text
<ISO_4217_CURRENCY_CODE>|<PLAIN_DECIMAL_AMOUNT>

Examples:
USD|12.30
VND|150000
EUR|4.50
~~~

Both directions assume a fixed canonical format. Never store `$` symbols, thousands separators, locale commas, or localized strings like `"12,30 USD"`.

| Property | Policy |
|---|---|
| Currency | `Currency.getCurrencyCode()`, never localized symbols |
| Decimal | `BigDecimal.toPlainString()`, bypassing floating point |
| Separator | `|` character, appearing exactly once |
| Scale | Normalized to the lab's currency fraction digits |
| Parse error | Throw an error with cause, never fall back to 0 |
| Format version | Treat `USD|12.30` as schema v1; changes require migration |
| Querying | Strings must not be used directly for numeric SQL++ math |

### 7.1. Avoid Locale-Dependent Formatting

`String.format(Locale.US,...)` or `NumberFormat` can insert grouping characters or locale-specific decimal separators. Stored data must use a **canonical machine format**, while the UI layer formats values for human display according to `Locale`.

### 7.2. Conversions Must Have No Business Side Effects

A converter must never call an FX rate API, read other database state, log PII, or generate new timestamps. It must be a **pure, deterministic** transformation for any given value.

## 8. Writing the `Money → String` Converter

~~~java
package com.example.po;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class MoneyToStringConverter
        implements Converter<Money, String> {

    @Override
    public String convert(Money source) {
        return source.currency().getCurrencyCode()
            + "|" + source.amount().toPlainString();
    }
}
~~~

Example:

~~~java
Money price = Money.of("USD", "12.30");
String stored = new MoneyToStringConverter().convert(price);
// "USD|12.30"
~~~

Never call `source.amount().doubleValue()`; that risks precision loss. The converter also performs no rounding because the `Money` constructor already enforces scale rules.

### 8.1. Why Is `@WritingConverter` Needed?

Spring Data supports two conversion directions: Java domain → JSON store and JSON store → Java domain. The annotation clarifies intent for the framework, especially when multiple converters involve simple types. It does **not** auto-register the converter; you must still provide `CouchbaseCustomConversions` in configuration.

## 9. Reading the `String → Money` Converter

~~~java
package com.example.po;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class StringToMoneyConverter
        implements Converter<String, Money> {

    @Override
    public Money convert(String source) {
        if (source == null) {
            throw new IllegalArgumentException(
                "Cannot read Money from null");
        }

        int separator = source.indexOf('|');
        if (separator != 3 ||
                separator != source.lastIndexOf('|')) {
            throw new IllegalArgumentException(
                "Money must have format CCC|amount");
        }

        String code = source.substring(0, separator);
        String decimal = source.substring(separator + 1);

        if (!code.matches("[A-Z]{3}") ||
                !decimal.matches("[0-9]+(\\.[0-9]+)?")) {
            throw new IllegalArgumentException(
                "Stored Money has invalid format");
        }

        // Never fall back to zero on old/corrupt data.
        return Money.of(code, decimal);
    }
}
~~~

Sample cases:

~~~text
"USD|12.30"      -> Money(USD, 12.30)
"VND|150000"     -> Money(VND, 150000)
"USD|12.345"     -> Scale error
"usd|12.30"      -> Non-canonical code error
"USD|-12.30"     -> Negative-price policy error
"USD|NaN"        -> Error
"USD|1,234.56"   -> Error (contains locale separator)
"USD|12.30|BAD"  -> Error
~~~

### 9.1. Why Reject Malformed Data?

If the database contains `"USD|abc"`, silently returning `Money.zero(USD)` creates **hard-to-detect financial discrepancies**. Mapping errors must be logged, classified, and resolved via data migration/repair. The API can return 5xx with a safe correlation ID without exposing the raw document to users.

### 9.2. Null, Missing Fields, and Backward Compatibility

A legacy document may lack `unit_price`. Under Spring Data mapping, a missing or null field may bypass the converter and populate `null` on the property. Therefore:

- The service must validate required nested fields before calculating totals.
- Migrations must backfill missing fields or apply controlled business defaults.
- Never assume converters run on every `null`.
- In this exercise, `Money` is required non-null when creating and reading a new `OrderLine`.

## 10. Timestamps: `OffsetDateTime`, `Instant`, and Time Zones

When an API says "placed at 10 o'clock," distinguish:

- **Instant:** an absolute point on the UTC timeline.
- **OffsetDateTime:** date/time with a UTC offset such as `+07:00`.
- **ZonedDateTime:** date/time with a `ZoneId` (e.g., `Asia/Ho_Chi_Minh`) and DST rules where applicable.
- **LocalDateTime:** carries no time zone/offset; **insufficient** to identify an instant globally.
- **Long epoch milliseconds:** milliseconds since the UTC epoch; millisecond precision, cannot store full nanoseconds.

This exercise holds `OffsetDateTime` in Java while persisting **ISO-8601 UTC** on write. Thus `2026-11-25T10:00:00+07:00` and `2026-11-25T03:00:00Z` represent the **same instant**, and after write/read both return with offset `Z`.

If a product must preserve the **original offset** or user-selected time zone, store `originalOffset`/`zoneId` separately. The UTC converter here intentionally **does not preserve the original display offset**.

### 10.1. Do Not Confuse Display Formatting with Chronological Order

ISO-8601 strings can vary in fractional second digits; lexicographical sorting does not always match chronological order when formatting varies. In the target JSON, `placed_at_epoch_ms` supports numeric time filtering/sorting at millisecond precision, while `placed_at` preserves the ISO timestamp.

If queries require nanosecond precision, store `epochSecond` and `nanoAdjustment` separately or adopt a standardized numeric encoding—never promise millisecond epochs preserve full precision.

## 11. `OffsetDateTime ↔ String` with Canonical UTC

### 11.1. Writing Converter

~~~java
package com.example.po;

import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class OffsetDateTimeToStringConverter
        implements Converter<OffsetDateTime, String> {

    @Override
    public String convert(OffsetDateTime value) {
        return DateTimeFormatter.ISO_INSTANT
                .format(value.toInstant());
    }
}
~~~

`ISO_INSTANT` emits a UTC string, preserving nanosecond precision from `Instant` when present. It drops the input offset, matching this exercise's policy.

### 11.2. Reading Converter

~~~java
package com.example.po;

import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class StringToOffsetDateTimeConverter
        implements Converter<String, OffsetDateTime> {

    @Override
    public OffsetDateTime convert(String source) {
        return Instant.parse(source)
                .atOffset(ZoneOffset.UTC);
    }
}
~~~

### 11.3. Testing Two Inputs with Equivalent Instants

~~~java
OffsetDateTime vietnam = OffsetDateTime.parse(
    "2026-11-25T10:00:00+07:00");
OffsetDateTime utc = OffsetDateTime.parse(
    "2026-11-25T03:00:00Z");

var writing = new OffsetDateTimeToStringConverter();
var reading = new StringToOffsetDateTimeConverter();

assert writing.convert(vietnam)
        .equals(writing.convert(utc));

OffsetDateTime restored =
    reading.convert(writing.convert(vietnam));

assert restored.toInstant().equals(vietnam.toInstant());
assert restored.getOffset().equals(ZoneOffset.UTC);
~~~

This is an **illustrative Java assertion snippet**, not a complete JUnit test. Compare round-trips via `toInstant()`, rather than asserting the restored offset equals the original input offset after canonicalization.

### 11.4. Are Custom Time Converters Always Required?

No. Some Spring Data Couchbase/SDK versions support certain date/time types via built-in conversions. If the default mapping already matches your project's storage policy, no custom converter is needed. This exercise uses custom converters **to lock down the UTC string representation** and verify it is actually picked up through `CouchbaseCustomConversions`.

## 12. Registering `CouchbaseCustomConversions` in Spring Boot

Create a configuration bean providing the converters:

~~~java
package com.example.po;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.core.convert.CouchbaseCustomConversions;

@Configuration
public class CouchbaseMappingConfiguration {

    @Bean
    public CouchbaseCustomConversions customConversions() {
        return new CouchbaseCustomConversions(List.of(
            new MoneyToStringConverter(),
            new StringToMoneyConverter(),
            new OffsetDateTimeToStringConverter(),
            new StringToOffsetDateTimeConverter()
        ));
    }
}
~~~

**Compatibility check:** in your concrete Spring Boot/Spring Data Couchbase setup, verify that this custom conversions bean is wired into the active `MappingCouchbaseConverter`. If your project extends `AbstractCouchbaseConfiguration` and overrides `customConversions()`, **consolidate into a single configuration** to avoid duplicate converter beans.

### 12.1. Warning Against Overly Broad Converters

A `Converter<String, Object>` can intercept too many target types and cause subtle bugs. The converters in this lesson are strictly scoped to `Money ↔ String` and `OffsetDateTime ↔ String`.

Specifically, `StringToMoneyConverter` should run only when the **target property type is actually `Money`**. The integration test verifies that other String properties like `sku`, `city`, and `status` are not affected.

### 12.2. Valid Registration Can Still Fail on Corrupt or Legacy Data

If `unit_price` in an old JSON document is an object `{"currency":"USD","amount":12.3}`, `StringToMoneyConverter` **cannot** automatically parse that object. You need a migration or a legacy-aware reader; never assume the framework converts arbitrary JSON shapes into `String`.

## 13. Embedded POJO: `CustomerSnapshot`

A snapshot carries no `@Document` or `@Id` of its own. It lives inside the root JSON rather than being stored as a standalone document.

~~~java
package com.example.po;

import org.springframework.data.couchbase.core.mapping.Field;

public class CustomerSnapshot {

    @Field("customer_code")
    private String customerCode;

    @Field("display_name")
    private String displayName;

    public CustomerSnapshot() {}

    public CustomerSnapshot(String code, String name) {
        this.customerCode = code;
        this.displayName = name;
    }

    public String getCustomerCode() { return customerCode; }
    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
~~~

Corresponding JSON:

~~~json
{
  "customer_code": "CUS001",
  "display_name": "Nguyen Van A"
}
~~~

If a customer changes their name, snapshots in past orders **do not update automatically**. That is the intended behavior of a historical snapshot, not a mapping bug.

### 13.1. `@Field` Only Renames the Property in JSON

`@Field("display_name")` maps `displayName` to the JSON key `display_name`. It does not trigger a SQL++ join or create a separate document ID. Avoid renaming aliases casually once data exists: if older documents store `display_name` while new code reads `name` without a migration, the field may read back as null.

## 14. Embedded `ShippingAddress`

~~~java
package com.example.po;

import org.springframework.data.couchbase.core.mapping.Field;

public class ShippingAddress {

    @Field("address_line")
    private String addressLine;

    @Field("city")
    private String city;

    @Field("country_code")
    private String countryCode;

    public ShippingAddress() {}

    public ShippingAddress(
            String addressLine, String city, String countryCode) {
        this.addressLine = addressLine;
        this.city = city;
        this.countryCode = countryCode;
    }

    public String getAddressLine() { return addressLine; }
    public void setAddressLine(String addressLine) {
        this.addressLine = addressLine;
    }

    public String getCity() { return city; }
    public void setCity(String city) {
        this.city = city;
    }

    public String getCountryCode() { return countryCode; }
    public void setCountryCode(String countryCode) {
        this.countryCode = countryCode;
    }
}
~~~

Corresponding JSON:

~~~json
{
  "address_line": "12 Example Street",
  "city": "Da Nang",
  "country_code": "VN"
}
~~~

### 14.1. Addresses Are Sensitive Data

Sample data uses fake addresses. In production, enforce read permissions, minimize logging/tracing, apply retention policies, and consider encryption or masking as required by regulations. Embedded objects are not inherently safer than references.

### 14.2. Do Not Put Addresses into Document Keys

A purchase order's document ID should be a stable business identifier. Addresses can change and contain PII, so keep them out of the key. Updating an address on an order document is a mutation of the root aggregate.

## 15. Embedded Array `List<OrderLine>` and the Money Converter

~~~java
package com.example.po;

import org.springframework.data.couchbase.core.mapping.Field;

public class OrderLine {

    @Field("line_no")
    private int lineNo;

    @Field("sku")
    private String sku;

    @Field("quantity")
    private int quantity;

    @Field("unit_price")
    private Money unitPrice;

    public OrderLine() {}

    public OrderLine(
            int lineNo, String sku,
            int quantity, Money unitPrice) {
        this.lineNo = lineNo;
        this.sku = sku;
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    public int getLineNo() { return lineNo; }
    public void setLineNo(int lineNo) {
        this.lineNo = lineNo;
    }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public int getQuantity() { return quantity; }
    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }

    public Money getUnitPrice() { return unitPrice; }
    public void setUnitPrice(Money unitPrice) {
        this.unitPrice = unitPrice;
    }
}
~~~

With two lines, the JSON is:

~~~json
[
  {
    "line_no": 1,
    "sku": "BOOK001",
    "quantity": 2,
    "unit_price": "USD|12.30"
  },
  {
    "line_no": 2,
    "sku": "PEN001",
    "quantity": 1,
    "unit_price": "USD|1.40"
  }
]
~~~

**Key observation:** Spring Data maps `OrderLine` to objects inside a JSON array by default, while the `Money` field `unitPrice` passes through the custom converter to become the **string** `USD|12.30`.

### 15.1. Do Not Create Separate Documents per Line

A list inside the root is a JSON array, not a set of separate Couchbase documents with independent IDs. `lineNo` is a business sequence number, not `@Id`. Operations on the root must honor document-level CAS if multiple writers can modify the list.

### 15.2. Nulls and Nested Collections

If a line has `unitPrice == null`, some mapping paths may store `null` or omit the property depending on configuration; the converter might not be invoked. Validate in the service before inserting. Avoid allowing `items = null` when business rules require at least one item.

## 16. Root `PurchaseOrderDocument` Mapping the Entire Aggregate

~~~java
package com.example.po;

import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("purchase_orders")
public class PurchaseOrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    @Field("order_no")
    private String orderNumber;

    @Field("status")
    private String status;

    @Field("customer")
    private CustomerSnapshot customer;

    @Field("shipping_address")
    private ShippingAddress shippingAddress;

    @Field("items")
    private List<OrderLine> items = new ArrayList<>();

    @Field("total")
    private Money total;

    @Field("placed_at")
    private OffsetDateTime placedAt;

    @Field("placed_at_epoch_ms")
    private long placedAtEpochMs;

    public PurchaseOrderDocument() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) {
        this.version = version;
    }

    public String getOrderNumber() { return orderNumber; }
    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public CustomerSnapshot getCustomer() { return customer; }
    public void setCustomer(CustomerSnapshot customer) {
        this.customer = customer;
    }

    public ShippingAddress getShippingAddress() {
        return shippingAddress;
    }
    public void setShippingAddress(
            ShippingAddress shippingAddress) {
        this.shippingAddress = shippingAddress;
    }

    public List<OrderLine> getItems() { return items; }
    public void setItems(List<OrderLine> items) {
        this.items = items;
    }

    public Money getTotal() { return total; }
    public void setTotal(Money total) { this.total = total; }

    public OffsetDateTime getPlacedAt() { return placedAt; }
    public void setPlacedAt(OffsetDateTime placedAt) {
        this.placedAt = placedAt;
    }

    public long getPlacedAtEpochMs() {
        return placedAtEpochMs;
    }
    public void setPlacedAtEpochMs(long value) {
        this.placedAtEpochMs = value;
    }
}
~~~

### 16.1. Distinguishing Java Field Names from JSON Names

| Java Property | JSON Key | JSON Type |
|---|---|---|
| `id` | KV document ID (metadata) | Not a regular business field in the body by default |
| `version` | CAS metadata | Not a regular JSON field by default |
| `orderNumber` | `order_no` | String |
| `customer` | `customer` | Object |
| `shippingAddress` | `shipping_address` | Object |
| `items` | `items` | Array |
| `unitPrice` in line | `unit_price` | String via converter |
| `total` | `total` | String via converter |
| `placedAt` | `placed_at` | UTC ISO string via converter |
| `placedAtEpochMs` | `placed_at_epoch_ms` | Number |

### 16.2. Why Is `@Version Long` Not an Integer Counter?

Spring Data Couchbase uses Couchbase's CAS (compare-and-swap) token for optimistic locking. It is an **opaque document version**, not a sequentially incremented update counter. Never assign `version=1,2,3` or increment it manually in the service. When returning CAS to JavaScript clients over REST, use a **String** instead of a JSON number to prevent 64-bit precision loss.

### 16.3. A Common Mapping Mistake

If you forget `@Collection("purchase_orders")`, the entity may be read/written in a different default collection depending on configuration; writes might succeed while SQL++ queries against the intended collection find no documents. Verify bucket/scope/collection across Repository, Template, and direct SDK paths.

## 17. Input DTO: Never Let Callers Choose Arbitrary Prices

To keep focus on nested mapping, the API accepts SKU and quantity; unit prices come from a **server-controlled catalog**.

~~~java
package com.example.po;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;

public record CreatePurchaseOrderRequest(
    @NotBlank
    @Pattern(regexp = "[A-Za-z0-9_-]{3,40}")
    String orderNumber,

    @NotBlank
    @Pattern(regexp = "[A-Za-z0-9_-]{3,40}")
    String customerCode,

    @NotBlank
    @Size(max = 120)
    String customerName,

    @Valid @NotNull
    AddressInput address,

    @Valid @NotEmpty @Size(max = 50)
    List<LineInput> items
) {}

record AddressInput(
    @NotBlank @Size(max = 160) String addressLine,
    @NotBlank @Size(max = 80) String city,
    @NotBlank @Pattern(regexp = "[A-Z]{2}") String countryCode
) {}

record LineInput(
    @NotBlank
    @Pattern(regexp = "[A-Za-z0-9_-]{3,40}")
    String sku,
    @Min(1) @Max(1000)
    int quantity
) {}
~~~

### 17.1. Bean Validation Is Only the Outer Layer; the Service Still Needs Domain Validation

`@Valid` covers basic HTTP JSON checks; business logic must validate line count, duplicate SKUs, currency consistency, and order totals. If code is invoked from a batch job or message consumer bypassing Spring MVC, controller validation will not protect it. Never trust client-supplied `total` or `unitPrice`.

### 17.2. Quantities and Total Prices

To prevent overflows and business rule bypasses, bound `quantity` and line counts. In this lab, `total` starts at `Money.zero(USD)` and sums each `unitPrice.multiply(quantity)`. Production systems may include discounts, taxes, shipping fees, and rounding allocation—each requiring explicit business rules.

## 18. Simulated Catalog and Currency-Safe Total Calculation

A small in-memory catalog keeps the lab independent of an external pricing service:

~~~java
package com.example.po;

import java.util.Map;
import org.springframework.stereotype.Component;

@Component
public class LabPriceCatalog {

    private final Map<String, Money> prices = Map.of(
        "BOOK001", Money.of("USD", "12.30"),
        "PEN001",  Money.of("USD", "1.40"),
        "BOX001",  Money.of("USD", "5.00")
    );

    public Money priceOf(String normalizedSku) {
        Money value = prices.get(normalizedSku);
        if (value == null) {
            throw new IllegalArgumentException(
                "SKU does not exist in lab catalog");
        }
        return value;
    }
}
~~~

With two BOOK001 and one PEN001:

~~~text
2 × USD 12.30 = USD 24.60
1 × USD  1.40 = USD  1.40
Total          = USD 26.00
~~~

### 18.1. Why Compute Totals in the Service Rather Than a Converter?

Converters only perform **representation translation**; they must know nothing about pricing, promotions, or discount rules. Totals should be computed from business-validated data first, then persisted via converters. Mixing calculation logic into converters risks reading back a different total than what was written.

### 18.2. Price Snapshots vs. Current Catalog Prices

If BOOK001 increases in price a week later, already-stored orders must retain the `unitPrice` **from creation time** rather than recalculating from the catalog on read. That is why each line stores a snapshot `unitPrice`.

## 19. Repository and Template on the Root Entity

~~~java
package com.example.po;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface PurchaseOrderRepository
        extends CouchbaseRepository<PurchaseOrderDocument, String> {
}
~~~

KV lookup by ID:

~~~java
PurchaseOrderDocument current = repository
    .findById("po::LAB1::PO-20261125-001")
    .orElseThrow();
~~~

This retrieves the entire aggregate document; Spring Data's mapping converter decodes nested objects/arrays, `Money`, and timestamps.

To express create-only intent explicitly:

~~~java
PurchaseOrderDocument saved = template
    .insertById(PurchaseOrderDocument.class)
    .one(candidate);
~~~

To update an existing record with CAS:

~~~java
PurchaseOrderDocument current = repository
    .findById(id).orElseThrow();

current.setStatus("CONFIRMED");

// @Version was populated from CAS on read.
PurchaseOrderDocument confirmed =
    repository.save(current);
~~~

### 19.1. `repository.save` Has State-Dependent Semantics

New entities with `version == null` and loaded entities with a version behave differently under new-entity detection. This lesson selects Template `insertById` for Create because it explicitly **refuses to overwrite** if the ID already exists, and uses Repository `save` for updates loaded with CAS. Both paths require integration tests against your actual dependency versions.

### 19.2. Template Operation-Level Controls

When your environment has enough Data nodes/replicas for synchronous durability, you can specify it per operation:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

PurchaseOrderDocument saved = template
    .insertById(PurchaseOrderDocument.class)
    .withDurability(DurabilityLevel.MAJORITY)
    .one(candidate);
~~~

This only specifies mutation acknowledgment requirements—it **does not create replicas automatically** and does not protect against all failure modes. A single-node/0-replica lab does not demonstrate HA.

## 20. PurchaseOrderService: Building the Nested Graph, Calculating Totals, and Writing Atomically

The service below deliberately performs all input normalization, validation, and calculation **before** the KV insert; converters remain strictly responsible for representation conversion.

~~~java
package com.example.po;

import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Currency;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Service;

@Service
public class PurchaseOrderService {

    private final PurchaseOrderRepository repository;
    private final CouchbaseTemplate template;
    private final LabPriceCatalog catalog;

    public PurchaseOrderService(
            PurchaseOrderRepository repository,
            CouchbaseTemplate template,
            LabPriceCatalog catalog) {
        this.repository = repository;
        this.template = template;
        this.catalog = catalog;
    }

    public PurchaseOrderDocument create(
            String tenantId, CreatePurchaseOrderRequest request) {

        String tenant = normalizeCode(tenantId);
        String orderNo = normalizeCode(request.orderNumber());
        String customerCode =
            normalizeCode(request.customerCode());

        if (!tenant.matches("[A-Z0-9_-]{2,32}")) {
            throw new IllegalArgumentException(
                "Invalid Tenant ID");
        }
        if (request.address() == null ||
                request.items() == null ||
                request.items().isEmpty()) {
            throw new IllegalArgumentException(
                "Missing shipping address or line items");
        }
        if (request.items().size() > 50) {
            throw new IllegalArgumentException(
                "Too many line items");
        }

        Set<String> seenSkus = new HashSet<>();
        List<OrderLine> lines = new ArrayList<>();

        Money total = Money.zero(
            Currency.getInstance("USD"));

        int lineNo = 1;
        for (LineInput input : request.items()) {
            if (input == null) {
                throw new IllegalArgumentException("Null line");
            }

            String sku = normalizeCode(input.sku());
            if (!sku.matches("[A-Z0-9_-]{3,40}") ||
                    input.quantity() < 1 ||
                    input.quantity() > 1000 ||
                    !seenSkus.add(sku)) {
                throw new IllegalArgumentException(
                    "Invalid or duplicate SKU/quantity");
            }

            Money unitPrice = catalog.priceOf(sku);
            total = total.add(
                unitPrice.multiply(input.quantity()));

            lines.add(new OrderLine(
                lineNo++, sku,
                input.quantity(), unitPrice));
        }

        OffsetDateTime placedAt =
            OffsetDateTime.now(ZoneOffset.UTC);

        PurchaseOrderDocument candidate =
            new PurchaseOrderDocument();

        candidate.setId("po::" + tenant + "::" + orderNo);
        candidate.setOrderNumber(orderNo);
        candidate.setStatus("CREATED");

        candidate.setCustomer(new CustomerSnapshot(
            customerCode, request.customerName().trim()));

        candidate.setShippingAddress(new ShippingAddress(
            request.address().addressLine().trim(),
            request.address().city().trim(),
            request.address().countryCode()));

        candidate.setItems(lines);
        candidate.setTotal(total);
        candidate.setPlacedAt(placedAt);
        candidate.setPlacedAtEpochMs(
            placedAt.toInstant().toEpochMilli());

        // Atomic INSERT of one root document including embedded content.
        return template
            .insertById(PurchaseOrderDocument.class)
            .one(candidate);
    }

    public PurchaseOrderDocument get(
            String tenantId, String orderNumber) {
        String tenant = normalizeCode(tenantId);
        String no = normalizeCode(orderNumber);
        String id = "po::" + tenant + "::" + no;
        PurchaseOrderDocument found =
            repository.findById(id).orElseThrow(() ->
                new NotFound("Order not found"));

        // Cross-check only; not a substitute for authorization.
        if (!id.equals(found.getId())) {
            throw new IllegalStateException(
                "Document ID mismatch");
        }
        return found;
    }

    public PurchaseOrderDocument confirm(
            String tenantId, String orderNumber,
            String expectedVersion) {
        PurchaseOrderDocument current =
            get(tenantId, orderNumber);

        if (!String.valueOf(current.getVersion())
                .equals(expectedVersion)) {
            throw new Conflict(
                "Order version has changed");
        }
        if (!"CREATED".equals(current.getStatus())) {
            throw new Conflict(
                "Status does not allow confirmation");
        }

        current.setStatus("CONFIRMED");
        // Repository save uses @Version/CAS via mapping.
        return repository.save(current);
    }

    public static class Conflict extends RuntimeException {
        public Conflict(String message) { super(message); }
    }

    public static class NotFound extends RuntimeException {
        public NotFound(String message) { super(message); }
    }

    private static String normalizeCode(String input) {
        if (input == null) {
            throw new IllegalArgumentException(
                "Code cannot be null");
        }
        return input.trim().toUpperCase(Locale.ROOT);
    }
}
~~~

### 20.1. Why Use `insertById` for the Entire Graph?

All order fields live inside **one document**, so a single KV insert writes the entire payload atomically. There is no need to "insert customer snapshot then insert items" via separate mutations. However, **correctness of the total amount** remains the service's responsibility; Couchbase does not automatically verify `total` against the lines.

### 20.2. CAS Guards Concurrent Writers on the Root

Suppose two requests read version A and both attempt to update status. Once one commits, the other carrying the stale CAS hits an optimistic locking conflict (or framework-translated exception). Never strip CAS and call `upsert` if you want to prevent lost updates. `@Version` protects only the root; array items have no independent CAS.

### 20.3. Limitations of the Sample Service Code

- No authorization yet; `tenantId` from HTTP must not be trusted in production.
- No taxes, discounts, shipping fees, refunds, or price versions yet.
- `customerName` and `addressLine` need service-level validation if called outside MVC; here DTO annotations cover MVC, while the service validates only a subset of constraints.
- The service uses `Conflict` and `NotFound` for state/missing errors; production code still needs to verify error mapping and HTTP 409/404 responses on the live REST path.
- Default `OffsetDateTime.now(UTC)` depends on the node clock. Inject `java.time.Clock` for deterministic integration tests.
- No idempotent HTTP create: a deterministic `orderNo` and insert-only prevent overwriting the same ID, but returning 200 on matching payload replays requires a separate fingerprint/command policy.

## 21. Response DTO and Mapper: Exposing Money Safely over HTTP

Do not return `PurchaseOrderDocument` directly as a public REST contract. For monetary amounts, expose a decimal **String** with a separate currency field so clients neither have to parse `USD|26.00` nor accidentally pass through `double`.

~~~java
package com.example.po;

import java.util.List;

public record PurchaseOrderResponse(
    String documentId,
    String orderNumber,
    String status,
    String customerCode,
    String customerName,
    AddressView address,
    List<LineView> items,
    String totalAmount,
    String currency,
    String placedAt,
    long placedAtEpochMs,
    String version
) {}

record AddressView(
    String addressLine,
    String city,
    String countryCode
) {}

record LineView(
    int lineNo,
    String sku,
    int quantity,
    String unitPrice,
    String currency
) {}
~~~

Mapper:

~~~java
package com.example.po;

import java.time.format.DateTimeFormatter;

public final class PurchaseOrderPresenter {
    private PurchaseOrderPresenter() {}

    public static PurchaseOrderResponse from(
            PurchaseOrderDocument order) {
        ShippingAddress a = order.getShippingAddress();

        var lines = order.getItems().stream()
            .map(line -> new LineView(
                line.getLineNo(),
                line.getSku(),
                line.getQuantity(),
                line.getUnitPrice().amount().toPlainString(),
                line.getUnitPrice()
                    .currency().getCurrencyCode()
            ))
            .toList();

        return new PurchaseOrderResponse(
            order.getId(), order.getOrderNumber(),
            order.getStatus(),
            order.getCustomer().getCustomerCode(),
            order.getCustomer().getDisplayName(),
            new AddressView(
                a.getAddressLine(), a.getCity(),
                a.getCountryCode()),
            lines,
            order.getTotal().amount().toPlainString(),
            order.getTotal().currency().getCurrencyCode(),
            DateTimeFormatter.ISO_INSTANT.format(
                order.getPlacedAt().toInstant()),
            order.getPlacedAtEpochMs(),
            String.valueOf(order.getVersion())
        );
    }
}
~~~

### 21.1. Why Is `version` a String?

`@Version Long` represents Couchbase's 64-bit CAS. JavaScript `Number` cannot represent every 64-bit integer accurately. REST responses should return CAS as a String so callers pass it back **verbatim** on updates rather than computing `version+1`.

### 21.2. Why Not Return `Money` Directly in JSON?

Spring Data Couchbase converters apply to **persistence mapping**; Spring Web's Jackson serializer **does not automatically use `CouchbaseCustomConversions`**. Returning the entity or `Money` directly can yield an HTTP JSON shape different from the JSON in Couchbase. Separating DTOs keeps the contract between database and API explicit.

## 22. Controller and REST Responses

~~~java
package com.example.po;

import java.net.URI;
import jakarta.validation.Valid;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/tenants/{tenantId}/purchase-orders")
public class PurchaseOrderController {
    private final PurchaseOrderService service;

    public PurchaseOrderController(
            PurchaseOrderService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<PurchaseOrderResponse> create(
            @PathVariable String tenantId,
            @Valid @RequestBody CreatePurchaseOrderRequest body) {
        var saved = service.create(tenantId, body);
        return ResponseEntity.created(
            URI.create("/tenants/" + tenantId.toUpperCase()
                + "/purchase-orders/"
                + saved.getOrderNumber())
        ).body(PurchaseOrderPresenter.from(saved));
    }

    @GetMapping("/{orderNo}")
    public PurchaseOrderResponse get(
            @PathVariable String tenantId,
            @PathVariable String orderNo) {
        return PurchaseOrderPresenter.from(
            service.get(tenantId, orderNo));
    }

    @PostMapping("/{orderNo}/confirm")
    public PurchaseOrderResponse confirm(
            @PathVariable String tenantId,
            @PathVariable String orderNo,
            @RequestHeader("If-Match") String version) {
        return PurchaseOrderPresenter.from(
            service.confirm(tenantId, orderNo, version));
    }
}
~~~

An illustrative handler mapping domain errors:

~~~java
package com.example.po;

import com.couchbase.client.core.error.DocumentExistsException;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class PurchaseOrderExceptionHandler {
    @ExceptionHandler(PurchaseOrderService.NotFound.class)
    public ResponseEntity<ProblemDetail> missing(Exception e) {
        return problem(HttpStatus.NOT_FOUND, "ORDER_NOT_FOUND");
    }

    @ExceptionHandler({
        PurchaseOrderService.Conflict.class,
        OptimisticLockingFailureException.class,
        DocumentExistsException.class,
        DuplicateKeyException.class
    })
    public ResponseEntity<ProblemDetail> conflict(Exception e) {
        return problem(HttpStatus.CONFLICT, "ORDER_CONFLICT");
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ProblemDetail> invalid(Exception e) {
        return problem(HttpStatus.BAD_REQUEST, "INVALID_ORDER");
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String code) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(
                status, "Request could not be completed.");
        body.setProperty("code", code);
        return ResponseEntity.status(status).body(body);
    }
}
~~~

**Limitation:** Spring Data may translate or wrap SDK exceptions; run integration tests to confirm actual duplicate and optimistic-lock exception mapping. Never catch all database exceptions as 409. An `IllegalArgumentException` from a legacy converter wrapped inside a mapping error must be treated as a data/5xx failure rather than a caller 400; production systems need clearly categorized domain-specific exceptions.

### 22.1. Expected HTTP Statuses

| Operation | HTTP | Meaning |
|---|---:|---|
| Valid create | 201 | Inserted a root document with nested fields |
| Get by ID | 200 | Returned DTO via mapping/read converters |
| Confirm with current CAS | 200 | Status updated |
| Duplicate order ID | 409 | Insert-only, not upserted |
| Stale CAS | 409 | Writer must reload |
| Order not found | 404 | KV ID does not exist |
| Invalid input | 400 | Bean Validation/domain checks |
| Converter fails reading bad legacy data | 5xx/triage | Never return zero money or fake 404 |

### 22.2. Tenant Checks in Production

The lab uses `tenant` from the URL to build keys and performs only a read cross-check. In production, derive `tenant` from the authenticated principal and enforce authorization across KV paths, SQL++ filters, and endpoints. A tenant-prefixed ID is **not** a complete authorization mechanism.

## 23. Testing HTTP and Comparing Raw JSON Against POJOs

### 23.1. POST to Create an Order

~~~http
POST /tenants/LAB1/purchase-orders HTTP/1.1
Host: localhost:8080
Content-Type: application/json

{
  "orderNumber": "PO-20261125-001",
  "customerCode": "CUS001",
  "customerName": "Nguyen Van A",
  "address": {
    "addressLine": "12 Example Street",
    "city": "Da Nang",
    "countryCode": "VN"
  },
  "items": [
    {"sku": "BOOK001", "quantity": 2},
    {"sku": "PEN001", "quantity": 1}
  ]
}
~~~

Expect `201 Created` and a response containing:

~~~json
{
  "documentId": "po::LAB1::PO-20261125-001",
  "orderNumber": "PO-20261125-001",
  "status": "CREATED",
  "totalAmount": "26.00",
  "currency": "USD",
  "placedAt": "2026-11-25T03:00:00Z",
  "version": "<CAS_TOKEN>"
}
~~~

The sample response shows only a subset of fields; the actual API also returns `address`, `items`, `customer`, and epoch milliseconds. The real timestamp and CAS are determined at runtime by the server—never hardcode them from examples.

### 23.2. GET by ID

~~~http
GET /tenants/LAB1/purchase-orders/PO-20261125-001 HTTP/1.1
Host: localhost:8080
~~~

Expect `200 OK`, with nested `address`/`items` reconstructed and `unitPrice`/`total` retaining full scale through the reading converter.

### 23.3. Inspecting the Raw Document in the Couchbase Lab

Look up key `po::LAB1::PO-20261125-001` in bucket `commerce_lab`, scope `sales`, collection `purchase_orders`. Verify:

- `shipping_address` is a JSON object.
- `items` is a JSON array of exactly two embedded objects.
- `unit_price` is the string `"USD|12.30"`, not an object.
- `total` is the string `"USD|26.00"`.
- `placed_at` contains a UTC ISO string.
- `placed_at_epoch_ms` is a JSON number.
- `id` and CAS are metadata and do not have to appear as body fields.
- `_class` may be added by Spring Data to store type information.

Do not assert only HTTP responses: Jackson has its own serialization, so **you must inspect the raw storage representation** to prove your custom Couchbase converters were used.

### 23.4. Confirm with the Received Version

~~~http
POST /tenants/LAB1/purchase-orders/PO-20261125-001/confirm HTTP/1.1
Host: localhost:8080
If-Match: <VERSION_FROM_GET>
~~~

Expect status `CONFIRMED` and a new CAS. Resending the old version must be rejected; never bypass CAS to overwrite the root.

## 24. SQL++ Queries on Nested Objects and Arrays

KV `repository.findById` reads by ID without needing a GSI. However, searching by city or SKU inside `items` is a SQL++ query requiring matching indexes.

### 24.1. Index by City

~~~sql
CREATE INDEX ix_po_city_status
ON `commerce_lab`.`sales`.`purchase_orders`
    (shipping_address.city, status);
~~~

~~~sql
SELECT META(o).id AS documentId,
       o.order_no, o.status, o.shipping_address.city
FROM `commerce_lab`.`sales`.`purchase_orders` AS o
WHERE o.shipping_address.city = "Da Nang"
  AND o.status = "CREATED"
LIMIT 20;
~~~

Notice SQL++ uses the **JSON field** `shipping_address.city`, not Java `shippingAddress.city`. Never create a primary index in production simply because an appropriate secondary index is missing.

### 24.2. Index and `ANY` Query on Arrays

~~~sql
CREATE INDEX ix_po_items_sku
ON `commerce_lab`.`sales`.`purchase_orders`
    (DISTINCT ARRAY i.sku FOR i IN items END);
~~~

~~~sql
SELECT META(o).id AS documentId, o.order_no
FROM `commerce_lab`.`sales`.`purchase_orders` AS o
WHERE ANY i IN o.items
      SATISFIES i.sku = "BOOK001"
      END
LIMIT 20;
~~~

This is an **array index** matching certain `ANY` predicates. Check `EXPLAIN` and the query planner on your specific server version; never assume an index is chosen automatically across all query variants.

### 24.3. `UNNEST` to Read Individual Lines

~~~sql
SELECT o.order_no,
       item.line_no, item.sku,
       item.quantity, item.unit_price
FROM `commerce_lab`.`sales`.`purchase_orders` AS o
UNNEST o.items AS item
WHERE item.sku = "BOOK001"
LIMIT 20;
~~~

`UNNEST` can produce multiple rows from one order. Do not map this projection directly to a full `PurchaseOrderDocument` without reconstructing nested items.

### 24.4. Distinguishing KV and SQL++ Paths

- `findById`: reads the entire aggregate by document key.
- Queries by `status`/`city`: SQL++ Query Service + GSI, requiring indexes and scan consistency.
- `REQUEST_PLUS`: waits for the index up to the query timestamp, potentially increasing p99 latency or timeouts.
- Durability: mutation majority/persistence condition—does **not** force GSI freshness.

## 25. When You Need to Query Amounts or Timestamps

### 25.1. Storing Time as String and Epoch Millis

To filter by time in the lab, create a numeric index:

~~~sql
CREATE INDEX ix_po_status_time
ON `commerce_lab`.`sales`.`purchase_orders`
    (status, placed_at_epoch_ms);
~~~

~~~sql
SELECT META(o).id AS id,
       o.order_no, o.placed_at
FROM `commerce_lab`.`sales`.`purchase_orders` AS o
WHERE o.status = "CREATED"
  AND o.placed_at_epoch_ms >= 1795575600000
  AND o.placed_at_epoch_ms <  1795662000000
ORDER BY o.placed_at_epoch_ms
LIMIT 100;
~~~

The epoch bounds above illustrate a UTC window. For local time-zone requests, use `ZoneId` and the `java.time` API to compute instant boundaries—never add hours manually across DST transitions.

**Trade-off:** `placedAtEpochMs` is a redundant field that must be derived from **the exact same instant** as `placedAt`. It does not retain nanoseconds; if business queries need higher precision, design a dedicated schema.

### 25.2. Money Strings Are Unsuitable for Numeric SQL++ Aggregation

~~~text
total = "USD|26.00"   // string, not a JSON number
~~~

Never use `SUM(o.total)` or lexicographical string comparisons like `"USD|9.00" > "USD|100.00"` for money calculations. When reporting, sorting, or range queries matter, consider a schema like:

~~~json
{
  "total": {
    "currency": "USD",
    "minor_units": 2600
  }
}
~~~

In USD, `2600` minor units equal `26.00`; other currencies with different fraction digits convert differently. Build an appropriate index and never sum numbers across different currencies.

### 25.3. Custom Scalar Conversion Is Not the Only Option

If you need deep queries on `money.currency` and `money.minorUnits`, instead of a scalar converter you can model an embedded `MoneyJson` with explicit fields or convert to a version-verified store-native object. Choose your schema based on **how it will be queried**, not merely Java value-object convenience.

## 26. Schema Evolution and Reading Legacy Documents

An earlier deployment might have stored:

~~~json
{
  "unit_price": {"currency": "USD", "amount": 12.30}
}
~~~

A new deployment expects:

~~~json
{
  "unit_price": "USD|12.30"
}
~~~

`StringToMoneyConverter` will not automatically convert an old object into a string. A safe migration procedure:

1. Inventory existing schema versions and field types.
2. Define the official canonical representation.
3. Add a reader capable of handling legacy formats **if** rolling upgrades are needed.
4. Backfill existing data via a runbook without passing numbers through `double`.
5. Test round-trips on old, new, and malformed records.
6. Monitor conversion exceptions during rollout.
7. Remove legacy compatibility only after verifying migration and rollback readiness.

### 26.1. Do Not Rename Aliases Without Checking Existing Data

Changing `@Field("unit_price")` to `@Field("price")` does not rename fields inside existing Couchbase documents. Likewise, changing package/class names or type discriminators can break mapping. Schema evolution must be tested against existing documents, not only freshly inserted ones.

### 26.2. Never Turn Corrupt Data into Zero Money

If reading `"USD|abc"`, the converter must fail; returning `Money.zero(USD)` silently could turn corrupted orders into "free" orders. Quarantine affected records, alert, and perform audited data repair—never patch silently on the read path.

### 26.3. Legacy Timestamps

Some older records may carry non-Z offsets or local date-times without a zone. Formats with offsets can be parsed and canonicalized to UTC once the instant is known. For `LocalDateTime` values lacking a zone, never attach UTC arbitrarily if the source time zone is unknown; obtain a business migration rule first.

## 27. Null, Missing, and Mismatched Types in Nested JSON

| Stored Data | What Can Happen | Correct Response |
|---|---|---|
| Missing `customer` | Java field is null | Do not return success for orders requiring a customer |
| `items: []` | Empty list | Reject via business validation |
| `unit_price: null` | Converter may not run | Reject/triage, never default to 0 |
| `unit_price: "USD|abc"` | Parse failure | Fail explicitly, preserve evidence |
| Old `unit_price` is an object | Type mismatches String converter | Migration/legacy reader |
| Missing `placed_at` | Null timestamp | Decide migration policy |
| Mismatched `placed_at_epoch_ms` | Wrong time sort/filter | Validate/recompute |
| Extra unknown JSON field | Mapper may ignore it | Decide forward-compatibility policy |
| Unexpected `_class` | Type resolution may fail | Test mapping per version |

### 27.1. MVC Validation Does Not Protect Direct SDK Writes

Another API using the Java SDK directly can write a document violating DTO Bean Validation annotations. Restrict write paths and enforce schema contracts rather than expecting the database to enforce business invariants automatically.

### 27.2. CAS Applies to the Entire Root

Two writers reading the same root and modifying different nested fields will still encounter a CAS conflict. That is an inherent trade-off of a single-document aggregate. If a document becomes too "hot," consider command routing or splitting the aggregate—never enable unconditional `upsert` just to hide conflicts.

## 28. Unit Testing Converters: Round-Trips and Financial Errors

~~~java
package com.example.po;

import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class MoneyConversionTest {
    private final MoneyToStringConverter writer =
        new MoneyToStringConverter();
    private final StringToMoneyConverter reader =
        new StringToMoneyConverter();

    @Test
    void usdRoundTripPreservesPrecision() {
        Money expected = Money.of("USD", "12.30");
        String stored = writer.convert(expected);

        assertEquals("USD|12.30", stored);
        Money actual = reader.convert(stored);
        assertEquals(expected, actual);
        assertEquals(new BigDecimal("12.30"), actual.amount());
        assertEquals(2, actual.amount().scale());
    }

    @Test
    void vndRoundTripIsIntegerInLabPolicy() {
        Money vnd = Money.of("VND", "150000");
        assertEquals("VND|150000", writer.convert(vnd));
        assertEquals(vnd, reader.convert("VND|150000"));
    }

    @Test
    void fractionalLossIsRejected() {
        assertThrows(ArithmeticException.class, () ->
            Money.of("USD", "12.345"));
    }

    @Test
    void malformedStoredValueIsRejected() {
        for (String raw : new String[]{
            "USD|abc", "usd|12.30",
            "USD|-1.00", "USD|1,000.00",
            "USD|1.00|X"
        }) {
            assertThrows(RuntimeException.class, () ->
                reader.convert(raw));
        }
    }

    @Test
    void totalIsExactAndCurrencySafe() {
        Money total = Money.of("USD", "12.30")
            .multiply(2)
            .add(Money.of("USD", "1.40"));

        assertEquals(Money.of("USD", "26.00"), total);
        assertThrows(IllegalArgumentException.class, () ->
            total.add(Money.of("VND", "1000")));
    }
}
~~~

Time converter test:

~~~java
package com.example.po;

import static org.junit.jupiter.api.Assertions.*;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TimeConversionTest {
    @Test
    void twoOffsetsRepresentSameInstantInStorage() {
        var writer = new OffsetDateTimeToStringConverter();
        var reader = new StringToOffsetDateTimeConverter();

        var vietnam = OffsetDateTime.parse(
            "2026-11-25T10:00:00+07:00");
        var utc = OffsetDateTime.parse(
            "2026-11-25T03:00:00Z");

        assertEquals(writer.convert(vietnam),
                     writer.convert(utc));

        var restored = reader.convert(
            writer.convert(vietnam));

        assertEquals(vietnam.toInstant(),
                     restored.toInstant());
        assertEquals(ZoneOffset.UTC,
                     restored.getOffset());
    }
}
~~~

These tests prove the **Java converter functions** work, not that `MappingCouchbaseConverter` actually applies them to every nested property. The next section tests against a **real Couchbase lab bucket**.

## 29. Integration Test: Spring Data Round-Trip and Raw Couchbase JSON

Unit tests on converters cannot catch failures such as:

- The `CouchbaseCustomConversions` bean is not picked up by `MappingCouchbaseConverter`.
- A `@Field` alias is misspelled, writing data under a different key.
- A list of embedded objects is mapped unexpectedly.
- A `Money` field is serialized as an object instead of a String.
- `OffsetDateTime` uses a built-in conversion instead of the custom converter.
- `@Scope`/`@Collection` points to the wrong keyspace.

Therefore, run integration tests **strictly on a Couchbase lab bucket**, reading back through both Spring Data and raw Java SDK JSON.

### 29.1. Testing Object-to-JSON and JSON-to-Object Mapping

~~~java
package com.example.po;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@EnabledIfEnvironmentVariable(
    named = "RUN_CB_IT", matches = "true")
class PurchaseOrderMappingIT {

    @Autowired
    PurchaseOrderService service;

    @Autowired
    PurchaseOrderRepository repository;

    @Autowired
    Cluster cluster;

    @Test
    void nestedMappingAndCustomConvertersRoundTrip() {
        String suffix = UUID.randomUUID()
            .toString().substring(0, 8).toUpperCase();
        String orderNo = "IT-" + suffix;

        var request = new CreatePurchaseOrderRequest(
            orderNo,
            "CUS001",
            "Nguyen Van A",
            new AddressInput(
                "12 Example Street", "Da Nang", "VN"),
            List.of(
                new LineInput("BOOK001", 2),
                new LineInput("PEN001", 1)
            )
        );

        PurchaseOrderDocument saved =
            service.create("LAB1", request);
        String id = saved.getId();

        Collection sdkCollection = cluster
            .bucket("commerce_lab")
            .scope("sales")
            .collection("purchase_orders");

        try {
            // 1. Spring Data round-trip read:
            PurchaseOrderDocument loaded =
                repository.findById(id).orElseThrow();

            assertEquals("Da Nang",
                loaded.getShippingAddress().getCity());
            assertEquals("CUS001",
                loaded.getCustomer().getCustomerCode());
            assertEquals(2, loaded.getItems().size());
            assertEquals(Money.of("USD", "12.30"),
                loaded.getItems().get(0).getUnitPrice());
            assertEquals(Money.of("USD", "26.00"),
                loaded.getTotal());
            assertEquals(
                loaded.getPlacedAt().toInstant().toEpochMilli(),
                loaded.getPlacedAtEpochMs()
            );

            // 2. Raw SDK JSON read to verify wire format:
            JsonObject raw = sdkCollection
                .get(id)
                .contentAsObject();

            assertEquals("USD|26.00",
                raw.getString("total"));
            assertEquals("USD|12.30",
                raw.getArray("items")
                    .getObject(0)
                    .getString("unit_price"));
            assertEquals("Da Nang",
                raw.getObject("shipping_address")
                    .getString("city"));
            assertEquals(Instant.parse(
                    raw.getString("placed_at")),
                loaded.getPlacedAt().toInstant());
            assertEquals(
                Long.valueOf(
                    loaded.getPlacedAtEpochMs()),
                raw.getLong("placed_at_epoch_ms")
            );
        } finally {
            try {
                sdkCollection.remove(id);
            } catch (DocumentNotFoundException ignored) {
                // Test cleanup when document was already deleted.
            }
        }
    }
}
~~~

**This sample code was not executed in STEP 4.** Running it requires a real test cluster, credentials, bucket/scope/collection, and compatible Java SDK and Spring Data versions. `@EnabledIfEnvironmentVariable` keeps the test off by default, but it does not replace environment allowlists or RBAC.

### 29.2. Why Read Raw JSON via the SDK?

Going solely through Spring Data can mask storage compatibility issues because the reading and writing converters can cancel out quirks—the Java object "looks right" after fallback logic while external consumers see an unexpected JSON shape. Reading raw JSON proves `unit_price` is stored as a **string** and `placed_at` as a UTC string, matching the schema contract.

### 29.3. Add Legacy/Corruption Tests in a Dedicated Lab

Seed a synthetic document with `unit_price="USD|bad"`. When the Repository reads it, the system must throw a conversion error rather than returning 0. Isolate test data and clean up even when the mapper throws; never inject corrupt data into production just to verify an exception.

### 29.4. Do Not Conflate HTTP/Jackson with Couchbase Mapping

An HTTP controller might serialize `Money` as `{"currency": "...", "amount": ...}` via Jackson while the raw DB stores `"USD|12.30"`. These are two separate contracts. `MockMvc`/HTTP tests ensure network DTOs stay stable, but they cannot replace raw storage tests.

## 30. CAS and Concurrency Testing on the Root Aggregate

Two writers both read order version `V1`:

~~~text
A: reads V1, sets status to CONFIRMED.
B: reads V1, sets shipping_address.city to Hanoi.
A: saves with CAS V1 -> succeeds, root now has CAS V2.
B: saves with CAS V1 -> must be rejected, never overwriting A.
~~~

This lesson models a single-document root aggregate: CAS applies at the root level regardless of which nested property a writer modifies.

### 30.1. JUnit Optimistic Locking Test

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.springframework.dao.OptimisticLockingFailureException;

// Assumes repo and ID exist in the lab.
// Run inside an isolated integration test with cleanup.
PurchaseOrderDocument writerA =
    repository.findById(id).orElseThrow();
PurchaseOrderDocument writerB =
    repository.findById(id).orElseThrow();

writerA.setStatus("CONFIRMED");
repository.save(writerA);

writerB.getShippingAddress().setCity("Hanoi");

assertThrows(OptimisticLockingFailureException.class, () ->
    repository.save(writerB)
);
~~~

Exact exception names may be translated/wrapped by the framework depending on version; integration tests must confirm the observed exception. Never remove CAS or switch to `upsert` just to "make the test pass."

### 30.2. Resolving Conflicts

- Reload the latest root document.
- Check current state and business invariants.
- Decide whether the new address update is valid on an already `CONFIRMED` order.
- If valid, apply the change with the fresh CAS in a **new mutation**; never blindly re-save the stale body.
- Bound retry budgets and limit concurrency on hot orders.

### 30.3. Sub-Document Operations Do Not Bypass CAS

Couchbase supports modifying specific JSON paths inside a document via sub-document APIs. They can reduce payload size and optimize certain updates, yet you must still reason about atomicity, last-writer wins, CAS, and monetary invariants. Never use a sub-document mutation casually to edit `items[0].unit_price` while forgetting to update `total`.

## 31. Reactive Extension: Same Schema, Different Execution Model

In a reactive application, you can use `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate` if supported by your Spring Data version. Converters must be wired into the **mapping layer** of that reactive pipeline.

~~~java
package com.example.po;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactivePurchaseOrderRepository
        extends ReactiveCouchbaseRepository<
            PurchaseOrderDocument, String> {
}
~~~

Reactive readback example:

~~~java
reactiveRepository.findById(id)
    .map(PurchaseOrderPresenter::from);
~~~

### 31.1. Never Call `block()` on the Event Loop

If a Controller uses WebFlux while calling blocking `CouchbaseTemplate`, it can block event-loop threads. Choose a consistent stack or isolate blocking schedulers carefully; better yet, use the reactive API end-to-end when throughput/latency demands it.

### 31.2. Retries Do Not Automatically Keep Data Valid

`Mono.retryWhen` can resubscribe and re-execute a mutation. When a mutation hits an ambiguous timeout, the operation may already have committed even though the response was lost. Never mint a new `orderNo`/document ID per retry, and never place side effects inside callbacks that may replay. Converters must remain pure—no FX API calls or read-time timestamps.

### 31.3. Reactive Mapping Also Needs Integration Tests

A unit test of `MoneyToStringConverter` does not prove the reactive repository path uses the same custom conversions if a project configures multiple `CouchbaseMappingContext`/converter beans. Test the real reactive path on the lab and inspect raw JSON just as in the synchronous path.

## 32. Observability, Security, and Operational Impact

### 32.1. Recommended Metrics

| Group | Metric / Observation | Question |
|---|---|---|
| Mapping | `po_mapping_error_total` | Which documents failed to deserialize? |
| Conversion | `po_money_parse_error_total` | Are there malformed or legacy money values? |
| Validation | `po_invalid_input_total` | Are SKU/quantity/address inputs invalid? |
| CAS | `po_optimistic_conflict_total` | Is a root document becoming hot? |
| Latency | KV `insert/get/replace` p95/p99 | Is the Data Service slow? |
| SQL++ | Query p95/p99 and index state | Is there a GSI or query plan issue? |
| Payload | Document bytes, item count | Is the aggregate bloating? |
| Time | Epoch mismatch count | Did a writer skip updating the derived field? |
| Business | Total differs from line sum | Did a write path bypass the service? |
| Durability | Errors/ambiguous outcomes | Are there quorum/persistence issues? |

These are **application-defined metric names**, not built-in metrics emitted automatically by Couchbase Server.

### 32.2. Logging Diagnostic Info Without Leaking PII

~~~text
event=PURCHASE_ORDER_READ_FAILED
requestId=req-123
tenant=LAB1
documentIdHash=redacted
fieldPath=items[0].unit_price
errorCategory=MONEY_PARSE_ERROR
schemaVersion=1
sdkVersion=observed
action=REQUIRES_DATA_REPAIR
~~~

Never log customer display names, street addresses, raw document bodies, or credentials. `fieldPath` and `errorCategory` give SREs enough context to pinpoint a money-conversion error without mistaking it for an Index Service outage.

### 32.3. Security

- Restrict runtime account RBAC to the required bucket/scope/collection.
- Use TLS and a secret manager; never store credentials in source control.
- Enforce tenant authorization across both KV and SQL++ paths.
- Use response DTOs to filter customer/address fields by role.
- Enforce length/format checks in string-reading converters to avoid unbounded parsing.
- Never expose raw parser errors to callers as a JSON data leak.
- Snapshot data may live across many orders, requiring appropriate retention, masking, and erasure policies.

### 32.4. Time Management and Business Clocks

- For deterministic tests, inject `Clock` instead of calling `now()` directly.
- Store UTC instants for events that have already occurred.
- When scheduling for 09:00 in a user's time zone, retain `ZoneId` and handle DST properly.
- Any redundant `placedAtEpochMs` field must be verified to match `placedAt`.
- Do not conflate server wall-clock time with business source-of-truth timestamps in systems with clock skew.

## 33. Troubleshooting Common Errors

| Symptom | Likely Cause | How to Check |
|---|---|---|
| `unit_price` written as object instead of string | Converter not registered/picked up | Read raw JSON; inspect `CouchbaseCustomConversions` bean |
| Write succeeds but read fails | Missing `ReadingConverter` or legacy format | Unit + integration round-trip tests |
| Price becomes `12.299999...` | Used `double` before `BigDecimal` | Inspect input parsing and arithmetic |
| Price `12.345` rejected | Exceeds USD scale policy | Verify rounding policy rather than dropping validation |
| Total is `25.99` instead of `26.00` | Floating-point math or missing line | Use `Money.multiply`/`add` and assert |
| VND saved as `150000.00` | Scale policy ignores currency | Check `Money` normalization |
| `placed_at` off by 7 hours | Inconsistent time-zone parsing/formatting | Compare `toInstant()` and UTC |
| Original `+07:00` reads back as `Z` | Intentional UTC canonicalization | Store original offset separately if required |
| SQL++ SKU query finds nothing | Index lag, wrong `ARRAY` index, wrong `@Field` alias | Raw KV, `EXPLAIN`, index state |
| `findById` returns not found | Wrong bucket/scope/collection/key | Check `@Scope`/`@Collection` and key |
| CAS mismatch on confirm | Another writer updated the root | Reload/re-evaluate state machine |
| Reading legacy object throws Money error | Converter expects string | Backfill or legacy-compatible reader |
| Index scan consistency times out | GSI lagging/catching up | Check query metrics; do not blindly raise KV durability |
| UI shows wrong decimal formatting | HTTP formatter/locale | Do not alter wire/storage format for UI |
| Price reports cannot `SUM` | `total` stored as String | Design a numeric `minor_units` field |
| App starts without using converters | Wrong config/multiple contexts | Raw JSON IT and bean inspection |

### 33.1. Separating Mapping Errors from Infrastructure Errors

A `DataAccessException` wrapping a conversion error does not mean a Data node is down. A 404 on KV ID does not mean the Index Service is lagging. Categorize errors by layer: validation, conversion, KV, query/index, CAS, and durability.

## 34. Five Case Studies

### 34.1. Case A — Wrong Totals Caused by `double`

**Context:** Code summed totals using `double` and passed `new BigDecimal(doubleValue)`, producing long decimal artifacts in reports.

**Bug:** Confusing binary floating point with exact decimal arithmetic.

**Fix:** Source prices from decimal strings or minor units; use `Money.of("USD", "12.30")` and `BigDecimal` addition. Apply rounding only per explicit business policy.

**Test:** Two BOOK001 plus one PEN001 must total exactly `USD|26.00`.

### 34.2. Case B — Converter Writes Successfully but Fails to Read

**Context:** The team registered `MoneyToStringConverter` but forgot `StringToMoneyConverter`, or the mapper did not pick up the bean.

**Bug:** Write path works, but compatible read/round-trip path is missing.

**Fix:** Register both converters, unit-test each direction, and run raw JSON integration tests including nested `items[0].unit_price`.

**Test:** Repository `findById` returns `Money.of("USD","12.30")`, and raw SDK sees `"USD|12.30"`.

### 34.3. Case C — Seven-Hour Offset Error Between UTC and Local Time

**Context:** A request created at 10:00 +07 was saved/read back as 10:00Z—off by seven hours.

**Bug:** Treating a zone-less `LocalDateTime` as an instant.

**Fix:** Convert `OffsetDateTime.toInstant()` to ISO UTC when saving; convert to the user's time zone only for display.

**Test:** `2026-11-25T10:00:00+07:00` and `2026-11-25T03:00:00Z` must produce the exact same instant.

### 34.4. Case D — Renaming an Alias Makes Data "Disappear"

**Context:** A new release changed `@Field("shipping_address")` to `@Field("shippingAddress")` without migrating older documents.

**Bug:** The framework reads from the new JSON key while historical documents use the old key.

**Fix:** Preserve aliases, or deploy a version-aware reader/backfill with tests. Never assume a document is lost when its KV ID still exists.

**Test:** Both old and new records read properly during the approved rollout window.

### 34.5. Case E — Two Writers Lose Nested Updates

**Context:** Writer A edits the address while writer B edits items from the same snapshot; B saves the stale root and overwrites A's change.

**Bug:** Omitting `@Version` or using unconditional `upsert`.

**Fix:** Use CAS/optimistic locking, reload/merge per the state machine, and revalidate invariants when updating lines and totals.

**Test:** Two writers sharing an old CAS cannot both silently succeed and drop committed updates.

## 35. Advanced Exercises

### Exercise A — Diagramming the Object Graph

Diagram `PurchaseOrderDocument` and its three embedded classes. Which annotations go on the root, and which go on nested fields? What would `@Id` on a line item mean?

### Exercise B — Nested Mapping

From POJO path `shippingAddress.city`, determine the JSON path and SQL++ expression needed for queries. Why must `@Field` aliases be respected?

### Exercise C — Exact Money

Why is `new BigDecimal(0.1)` unsuitable? Write a test verifying `2 × 12.30 + 1 × 1.40 = 26.00 USD`.

### Exercise D — Currency Conflict

Given `Money(USD,12.30)` and `Money(VND,150000)`, can they be added directly? If FX conversion is required, what audit metadata must be recorded?

### Exercise E — Bidirectional Converter

Write `MoneyToStringConverter` and `StringToMoneyConverter`, testing malformed inputs `USD|abc` and `USD|12.345`. Why never default to zero?

### Exercise F — Instants and Offsets

Write two timestamps with different offsets representing the same instant. Explain why canonical UTC drops the original offset and how to store `ZoneId` if needed.

### Exercise G — Bean Wiring

Converter unit tests pass, yet raw JSON still contains an object; which beans/configurations and write paths should you inspect?

### Exercise H — Legacy Schema

Old documents have `unit_price={"currency":"USD","amount":12.3}`; the new release expects `"USD|12.30"`. Design a migration with fallback and rollback.

### Exercise I — Array SQL++

Write a query finding orders containing SKU `BOOK001` using `ANY ... SATISFIES`; propose an appropriate index and inspect `EXPLAIN`.

### Exercise J — Time Ranges

If the UI selects a calendar day in `Asia/Ho_Chi_Minh`, use `ZoneId` to compute start/end instants and query `placed_at_epoch_ms`. Why never hardcode `+07` across regions?

### Exercise K — CAS

Two writers edit different nested fields using the same CAS. Why does it still conflict? Choose an appropriate retry/merge strategy.

### Exercise L — Money in Analytics

Design a JSON object with `currency` and `minor_units` for SQL++ `SUM`/filtering. Check how VND, USD, and overflow are handled.

### Exercise M — Query Freshness

A KV `get` sees the new order while `NOT_BOUNDED` SQL++ does not. Is this a durability failure? When should you use `REQUEST_PLUS`?

### Exercise N — Test Fixtures

Write a `@SpringBootTest` gated by `RUN_CB_IT` that creates a nested order, reads it via repository and raw SDK JSON, and cleans up by ID. Why are converter unit tests alone insufficient?

### Exercise O — Domain Validation

Add rules forbidding duplicate SKUs within an order and capping the order total. Should they live in converters or the service? Why?

### Exercise P — Security

Design tenant isolation across KV IDs, SQL++ queries, and HTTP authorization; why is an ID prefix not a security policy?

## 36. Acceptance Checklist

- [ ] Dedicated Couchbase lab exists with properly scoped bucket/scope/collection permissions.
- [ ] Spring Boot BOM, SDK, and Spring Data versions are compatible.
- [ ] No real credentials or PII exist in source code or test data.
- [ ] Root `PurchaseOrderDocument` has `@Document`, `@Id`, `@Version`, `@Scope`, and `@Collection`.
- [ ] Embedded POJOs are not mistaken for independent documents.
- [ ] `@Field` aliases match the JSON contract and SQL++ paths.
- [ ] `items` is a JSON array and `shipping_address` is a JSON object.
- [ ] `Money` uses `BigDecimal` and `Currency`, never `double`.
- [ ] Scale and rounding policies are explicit with no silent rounding.
- [ ] Different currencies are never summed without an explicit FX policy.
- [ ] `@WritingConverter` `Money → String` is registered.
- [ ] `@ReadingConverter` `String → Money` is registered.
- [ ] `OffsetDateTime` persists in UTC with consistent writer/reader converters.
- [ ] Verified that canonical UTC intentionally drops the original offset.
- [ ] `placed_at_epoch_ms` is generated from the exact same instant as `placed_at`.
- [ ] The `CouchbaseCustomConversions` bean is actually used by the mapping layer.
- [ ] Unit tests for round-trips, malformed values, scale, and currency mismatch pass when run.
- [ ] Integration tests reading back via Repository/Template and raw SDK JSON pass when run.
- [ ] `unitPrice` values inside the nested array are stored as `USD|...`.
- [ ] Total equals the sum of same-currency line items.
- [ ] Create-only prevents `upsert` from overwriting orders with the same ID.
- [ ] Updates/confirmations use CAS without skipping version checks.
- [ ] SQL++ nested paths and `ARRAY` indexes are checked with `EXPLAIN` in the lab.
- [ ] `NOT_BOUNDED` SQL++ is never used to conclude a KV insert does not exist.
- [ ] No attempts are made to run `SUM` directly on Money string fields.
- [ ] A schema migration plan exists for legacy nested formats.
- [ ] Converter errors are never turned into zero or hidden behind catch-alls.
- [ ] DTOs/Controllers do not expose raw entities, CAS as JSON numbers, or arbitrary PII.
- [ ] Tenant authorization applies across reads, writes, and queries.
- [ ] Metrics distinguish conversion, CAS, KV, and Query errors separately.
- [ ] Production is never touched for experiments; builds/tests belong to a subsequent execution step.

## 37. Summary

**Spring Data Couchbase maps a nested JSON document to a Java object graph**, with `@Document`/`@Id`/`@Version` at the root and embedded POJOs sharing the same aggregate. `@Field` customizes JSON key names, while `@Scope`/`@Collection` select the keyspace. A root KV insert/replace applies atomically to all nested objects/arrays, while CAS detects concurrent overwrites.

Custom converters bridge the gap when domain types do not map directly to the JSON storage schema. This exercise stores `Money(BigDecimal, Currency)` as canonical strings `"USD|12.30"` and `OffsetDateTime` as UTC ISO-8601 strings. To get this right, you need **both writing and reading converters**, registered in `CouchbaseCustomConversions`, deterministic formatting, and **tests verifying both raw JSON and entity round-trips**. Never use `double` or default invalid prices to zero.

A Money-string schema preserves decimals cleanly but is unsuitable for numeric SQL++ aggregation; UTC timestamp strings protect instants but drop user offsets and may require an epoch field for range queries. Choose formats based on **business rules, query patterns, precision, migration, and operations**—not merely serialization convenience.

## Official References

1. [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, `@Version`, and mapping rules.
2. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): `@Scope`, `@Collection`, and keyspace selection.
3. [Spring Data Couchbase — Template and Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): KV insert/find/replace and operation overrides.
4. [Spring Data Couchbase — CouchbaseCustomConversions API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/convert/CouchbaseCustomConversions.html): configuring converters.
5. [Spring Data Commons — ReadingConverter](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/ReadingConverter.html): store-to-domain reading direction.
6. [Spring Data Commons — WritingConverter](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/WritingConverter.html): domain-to-store writing direction.
7. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): document IDs, CAS, mutation options, and raw `JsonObject`.
8. [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): Index Service/Query Service and consistency.
9. [Couchbase Server — SQL++ Array Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing-arrays.html): `ANY`, `UNNEST`, and array indexes.
10. [Spring Boot — Couchbase Configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html): application properties and auto-configuration.
11. [Java SE — BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html): precision, scale, rounding.
12. [Java SE — OffsetDateTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/OffsetDateTime.html): UTC offset and absolute instant.

**Scope:** STEP 4 covers authoring Markdown and technical review of reading/writing logic. Java/JUnit/SQL++ snippets have not been built or run on a real cluster. Verify exact SDK/Spring Data/Server versions, converter bean wiring, legacy compatibility, and security before applying them; specialized Content QA/refactoring belongs to a separate STEP 6 phase.
