# Enums, Domain Value Types, and Polymorphic Data

## 1. The Problem: Java Is Strongly Typed, JSON Only Has Data Structures

In the **SPRING_DATA_COUCHBASE** module, the data access layer uses Spring Data to map Java entities to Couchbase JSON documents, read them via repositories or `CouchbaseTemplate`, and query them via SQL++. Simple types like numbers, strings, and booleans are straightforward. However, business data often carries stricter semantics:

- Order status is `OrderStatus`, allowing only a fixed set of values.
- A SKU code is `SkuCode`, which must match a format and must not be confused with an arbitrary `String`.
- Monetary amounts are `Money`, requiring both an amount and a currency unit.
- Payment methods can be card, e-wallet, or bank transfer, each variant having its own properties.

JSON has no concept of a **Java enum**, **value object**, **interface**, **sealed hierarchy**, or **subclass**. Therefore, `MappingCouchbaseConverter` needs a consistent storage representation to write data today and read it back after the code has evolved.

This lesson answers four questions:

1. What are enums written as, and what risks come from renaming an enum constant?
2. When should a value object remain a JSON object, and when should a custom converter map it to a string/number?
3. How do `_class` type metadata and `@TypeAlias` help reconstruct polymorphic data?
4. When a schema has multiple variants and multiple clients accessing Couchbase, should you use a business discriminator or framework type metadata?

## 2. Enums: Stored as Constant Name Strings by Default

Example order processing status:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    CANCELLED
}
```

Entity declaration:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record OrderDocument(
    @Id String id,
    @Field String customerCode,
    @Field OrderStatus status
) {}
```

Suppose the application persists:

```java
OrderDocument order = new OrderDocument(
    "order::1001",
    "CUS-42",
    OrderStatus.PAID
);
```

Illustrative JSON body under common mapping behavior:

```json
{
  "_class": "com.example.orders.OrderDocument",
  "customerCode": "CUS-42",
  "status": "PAID"
}
```

Points to observe:

- `PAID` is a JSON **string**. There is no dedicated enum type in Couchbase.
- `OrderStatus` is restored from the string value according to Spring Data's enum conversion rules.
- `"PAID"` differs from `"paid"` and `"Paid"`. Do not assume the converter is case-insensitive.
- ID `order::1001` is the document key; it does not need to be repeated as an `id` JSON field.
- `_class` is type metadata used for mapping in the JSON body; it is not an enum value of the `status` property.

**Key design point:** The enum constant name string becomes part of the **long-term data contract**. If you rename `PAID` to `PAYMENT_COMPLETED` in Java without a compatible read path, legacy documents still store `"PAID"` and may fail to materialize under the new code.

### 2.1. Why Should You Not Store `enum.ordinal()`?

Java enums have an ordinal index based on declaration order, such as `CREATED.ordinal() == 0` and `PAID.ordinal() == 1`. However, inserting a new constant before `PAID` changes the ordinal.

```java
// Before change
enum StatusV1 { CREATED, PAID, CANCELLED } // PAID = 1

// After adding state
enum StatusV2 { CREATED, REVIEWING, PAID, CANCELLED } // PAID = 2
```

If the database stored `1` to mean `PAID`, after the new deployment `1` would be interpreted as `REVIEWING`. This causes silent, severe business data corruption without necessarily throwing a technical error.

**Preference:** use string names/codes with a stable contract; never build converters relying on `ordinal()` for durable data.

### 2.2. Enums Do Not Replace State-Transition Rules

Storing `"PAID"` in JSON does not prevent another client from writing `"UNKNOWN"`. The converter can only translate values it recognizes; validation and state-transition checks still belong in business logic.

For example, `CANCELLED → PAID` may be an invalid transition even though both strings belong to the enum. An enum constrains the **set of states**, but it does not replace a state machine, CAS, or transactions.

## 3. Building a Stable Enum Contract as the Application Evolves

Not every Java identifier makes an ideal JSON value. Especially with external clients, legacy data, or multiple programming languages, you can choose a **stable storage code** decoupled from the Java constant name.

```java
public enum OrderStatus {
    CREATED("created"),
    PAID("paid"),
    CANCELLED("cancelled");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Unknown status: " + code);
    }
}
```

**Note:** simply defining `code()` **does not make Spring Data Couchbase use that code automatically**. If you keep an `OrderStatus status` property without extra configuration, default enum rules will usually continue storing the constant name such as `"PAID"`.

There are two ways to enforce a custom contract:

1. Keep the persistence property as `String statusCode` and convert at the domain boundary. The read/write path is predictable, especially across heterogeneous clients.
2. Register custom `@WritingConverter` / `@ReadingConverter` implementations between the enum and string, and verify round-trips on the exact Spring Data Couchbase version in use.

A bidirectional converter example:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class OrderStatusWritingConverter
        implements Converter<OrderStatus, String> {

    @Override
    public String convert(OrderStatus source) {
        return source.code();
    }
}

@ReadingConverter
public class OrderStatusReadingConverter
        implements Converter<String, OrderStatus> {

    @Override
    public OrderStatus convert(String source) {
        return OrderStatus.fromCode(source);
    }
}
```

Once the converters are **actually registered** via the application's custom conversions mechanism, target JSON will contain `"status": "paid"`. Verify that custom converters take precedence over the default enum converter; exact behavior depends on framework configuration and version.

### 3.1. Unknown Enum Values: Fail Fast, Map to OTHER, or Retain Raw?

Suppose a new service writes `"refunded"` while an older service only knows `created`, `paid`, and `cancelled`. There are three policies:

| Policy | Benefit | Risk |
| --- | --- | --- |
| **Fail fast** on unknown code | Never silently misinterprets a state; catches contract violations quickly | Older services cannot process new documents. |
| Map to `UNKNOWN` or `OTHER` | Service can continue reading | Risks masking semantics and preventing accurate state-transition decisions. |
| Keep both **raw code** and interpreted status | Preserves unknown values; fits multi-version compatibility flows | Increases model and business-logic complexity. |

For statuses used in billing, fulfillment, or security checks, never automatically coerce every unknown value into a valid state like `CREATED`. Choose the policy based on business safety requirements.

## 4. Value Objects: Using Java Types to Enforce Invariants

An arbitrary `String` should not stand in for every business code. For example:

```java
public record SkuCode(String value) {
    public SkuCode {
        if (value == null || !value.matches("[A-Z0-9-]{3,32}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
    }
}
```

`SkuCode` is a **value object**: its identity is defined by its value, it validates invariants upon construction, and it cannot be confused with an email, person name, or country code even though all are stored as strings.

Value objects can include:

- Product codes `SkuCode`, order codes `OrderCode`.
- `Money` combining amount and currency.
- `DateRange`, coordinates `GeoPoint`, `Percentage`.
- Codes with dedicated format/length/validation rules.

In Spring Data Couchbase, there are two common storage choices: a **structured object** or a **single scalar value**.

## 5. Option A: Keeping the Value Object as a JSON Object

Example monetary amount combining minor units and currency code:

```java
public record Money(long amountMinor, String currency) {
    public Money {
        if (currency == null || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency code");
        }
    }
}

@Document
public record InvoiceDocument(
    @Id String id,
    @Field Money total
) {}
```

If `Money` is mapped as a nested object, expected JSON representation:

```json
{
  "_class": "com.example.billing.InvoiceDocument",
  "total": {
    "amountMinor": 155000,
    "currency": "VND"
  }
}
```

In this example, `amountMinor` is named per the **application contract**: the smallest unit of the respective currency. Define per-currency scale rules and rounding conventions at the business layer; never assume every currency has two decimal places.

### Advantages

- Data keeps meaningful structure: amount and currency always travel together.
- SQL++ queries can inspect `total.currency` and `total.amountMinor` for clear filtering or aggregation.
- Easy to add attributes such as `pricingSource` or `precisionVersion` later if planned with versioning.

### Considerations

- The class must have an appropriate constructor/metadata so Spring Data can re-instantiate it.
- Renaming a Java property changes the JSON field name unless anchored with `@Field`.
- Nested types may carry type hints depending on configuration and context; do not treat illustrative JSON as a byte-for-byte guarantee.
- When **multiple currencies** exist, never sum `amountMinor` values across records without converting to a common currency unit.

Structuring JSON as an object works well when subfields must be queried or when the concept has multiple inseparable components.

## 6. Option B: Converting a Value Object to a Simple JSON Value

If `SkuCode` merely wraps a string, a document like:

```json
{ "sku": "BOOK-2026-01" }
```

is usually easier to integrate than a nested representation:

```json
{ "sku": { "value": "BOOK-2026-01" } }
```

You can register converters:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class SkuCodeToString implements Converter<SkuCode, String> {
    @Override
    public String convert(SkuCode source) {
        return source.value();
    }
}

@ReadingConverter
public class StringToSkuCode implements Converter<String, SkuCode> {
    @Override
    public SkuCode convert(String source) {
        return new SkuCode(source);
    }
}
```

In a configuration extending `AbstractCouchbaseConfiguration`, versions supporting `additionalConverters` allow adding:

```java
@Override
protected void additionalConverters(List<Object> converters) {
    converters.add(new SkuCodeToString());
    converters.add(new StringToSkuCode());
}
```

Import `java.util.List` in the configuration class. If your version uses a different configuration style, register them through `CouchbaseCustomConversions` accordingly; **annotations on converter classes do not auto-register beans**.

Entity example:

```java
@Document
public record ProductDocument(
    @Id String id,
    @Field SkuCode sku
) {}
```

Input data:

```java
ProductDocument product = new ProductDocument(
    "product::42",
    new SkuCode("BOOK-2026-01")
);
```

Target JSON contract:

```json
{
  "_class": "com.example.catalog.ProductDocument",
  "sku": "BOOK-2026-01"
}
```

**A type-wide converter can affect every `SkuCode` property in entities**, including nested fields. Review its impact across documents and check whether existing mappings expect a JSON object. Avoid overriding whole-entity conversion when only one property needs adjustment; consider a property converter in versions that support it.

### 6.1. Test Both Directions and Invalid Data

```java
SkuCode source = new SkuCode("BOOK-2026-01");

String stored = new SkuCodeToString().convert(source);
SkuCode restored = new StringToSkuCode().convert(stored);

assert source.equals(restored);
```

This test verifies pure converter logic; it does not prove that Spring Data **registered and selected** the converter. Follow up with `MappingCouchbaseConverter.write/read` or repository round-trip tests under the real configuration.

Also test empty strings, `null`, long SKUs, Unicode characters, SKU format changes, and JSON produced by other clients. Never assume data in Couchbase has already passed Java constructor validation.

## 7. When to Use String, Object, or Number for a Value Object?

| Domain Concept | Suggested JSON Shape | What to Guarantee |
| --- | --- | --- |
| SKU, country code, customer code | String with format contract | Preserve leading zeros and special characters; no arithmetic. |
| Money | Object `{amountMinor, currency}` | Define scale/rounding; ensure amount and currency match units. |
| Percentage | Number with defined precision, or fixed-point integer | Clarify whether 0.15 means 15% or 0.15%; avoid uncontrolled rounding. |
| Email | Validated string | Separate normalization policy; never assume every string is a valid email. |
| DateRange | Object `{start, end}` | Unit, time zone, boundary inclusivity, and `start < end` invariant. |
| Coordinates | Object with two numeric fields and axis convention | Specify coordinate system, precision, and lat/lon order. |

A simple scalar choice is often best when the value has a **single component** and a clear contract. Conversely, an object is usually easier to maintain when multiple inseparable components exist.

## 8. Polymorphic Data: Same Field, Different Structures

An order's payment details can take several shapes:

- Card: requires `last4` and `network`.
- E-wallet: requires `provider` and a transaction reference.
- Bank transfer: requires `bankCode` and a reference code.

In Java, this can be modeled with an interface or sealed interface:

```java
public sealed interface PaymentDetails
    permits CardPayment, WalletPayment, BankTransferPayment {}

public record CardPayment(
    String last4, String network
) implements PaymentDetails {}

public record WalletPayment(
    String provider, String transactionRef
) implements PaymentDetails {}

public record BankTransferPayment(
    String bankCode, String reference
) implements PaymentDetails {}
```

Yet a JSON object like:

```json
{
  "payment": {
    "provider": "PAY_WALLET",
    "transactionRef": "TX-42"
  }
}
```

contains no concrete Java type, so if the entity simply declares `PaymentDetails payment`, the converter needs **enough information to pick the subtype**. There are two main strategies.

## 9. Strategy 1: Using Type Metadata `_class` / `@TypeAlias`

In standard mapping flows, Spring Data writes type information under the `_class` key to assist reconstructing the concrete class. Illustrative example when storing a `WalletPayment` subtype:

```json
{
  "_class": "com.example.orders.OrderDocument",
  "payment": {
    "_class": "com.example.orders.WalletPayment",
    "provider": "PAY_WALLET",
    "transactionRef": "TX-42"
  }
}
```

The exact output depends on metadata, Spring Data Couchbase version, type mapper mechanism, and subtype writing strategy. This example illustrates the **role of a discriminator**, not a guarantee that every nested object always contains `_class`.

When an entity in the hierarchy carries `@TypeAlias`, the type hint can use the alias instead of the long class name:

```java
import org.springframework.data.annotation.TypeAlias;

@TypeAlias("wallet-payment")
public record WalletPayment(
    String provider,
    String transactionRef
) implements PaymentDetails {}
```

If the mapping context knows the subtype and the type mapper is configured to write aliases, JSON can contain:

```json
{
  "payment": {
    "_class": "wallet-payment",
    "provider": "PAY_WALLET",
    "transactionRef": "TX-42"
  }
}
```

**Critical conditions:**

1. `@TypeAlias` only declares the alias; to read it back, the target type must already be **known in the mapping context** (for example, via initial entity set, mapping metadata, or prior registration). Do not assume a new service automatically resolves every alias in legacy documents.
2. Renaming a package or class when full class names are stored as type hints can break reading of previously stored documents.
3. Changing `@TypeAlias("wallet-payment")` to a new alias requires migrating data and handling services still using the old alias.
4. If a SQL++ query returns a projection omitting the discriminator, the converter may lack sufficient information to instantiate the subtype.
5. `_class` is **metadata managed by Spring Data**. Jackson `@JsonTypeInfo` and subtype annotations must not be assumed to replace the Couchbase mapping converter.

When data is primarily handled within a Java/Spring Data ecosystem with clear migration policies, framework type metadata reduces manual subtype conversion code.

### 9.1. Avoid Over-Coupling to Java Class Names

Couchbase documents outlive individual deployments. If document bodies store `"com.example.orders.WalletPayment"`, moving that class to another package can render historical documents unreadable. Stable aliases reduce coupling to source code layout, yet aliases must still be treated as a **public storage contract** and never changed arbitrarily.

## 10. Strategy 2: Using an Explicit Business Discriminator

When multiple clients, languages, or long schema lifecycles are involved, consider a stable `kind` field:

```json
{
  "payment": {
    "kind": "WALLET",
    "provider": "PAY_WALLET",
    "transactionRef": "TX-42"
  }
}
```

In this case, `kind` belongs to an **application-managed business contract**, independent of Java class names. A typical read flow is:

1. Read a JSON object or persistence DTO containing the `kind` field.
2. Validate that `kind` belongs to the allowed codes and check its corresponding field schema.
3. Map it to the appropriate subtype/domain object, such as `WalletPayment`.
4. Handle unknown variants via an explicit compatibility policy.

Example explicit persistence DTO with a flat/nested payload shape:

```java
public record PaymentPayload(
    String kind,
    String last4,
    String network,
    String provider,
    String transactionRef,
    String bankCode,
    String reference
) {}
```

In this model, fields unused by a given variant are left empty by convention. When there are many variants, switch to a `{kind, data}` structure per variant or a dedicated DTO → domain mapper to avoid classes bloated with nullable fields.

Pseudocode illustrating the idea:

```java
PaymentDetails decode(PaymentPayload p) {
    return switch (p.kind()) {
        case "CARD" -> new CardPayment(p.last4(), p.network());
        case "WALLET" -> new WalletPayment(
            p.provider(), p.transactionRef());
        case "BANK_TRANSFER" -> new BankTransferPayment(
            p.bankCode(), p.reference());
        default -> throw new IllegalArgumentException(
            "Unsupported payment kind: " + p.kind());
    };
}
```

This handles mapping **at the application boundary**. If you rely directly on the subtype as a Spring Data entity field, verify the converter's type-resolution mechanism. Having a `kind` field in JSON does not automatically cause `MappingCouchbaseConverter` to instantiate an arbitrary interface using it.

### 10.1. Comparing the Two Strategies

| Criterion | Spring Data `_class` | Business Discriminator `kind` |
| --- | --- | --- |
| Who defines the value? | Framework/type mapper and Java class/alias | Domain schema designers |
| Coupling to Java | High with full class names, lower with `@TypeAlias` | Low if `kind` codes stay decoupled from class names |
| Multi-language compatibility | External clients must understand Spring Data metadata | Easier with JSON schemas/documented codes |
| Subtype reconstruction | Converter can handle when metadata/context is complete | Requires explicit mapping or custom conversions |
| Package refactor | May require migrating type hints | Unaffected if the `kind` contract stays intact |
| Query/indexing | Can filter `_class`, though tied to framework | Natural to query `payment.kind` as a domain field |
| Legacy data / unknown subtypes | Requires valid alias/class mapping | Can explicitly support `UNKNOWN` or version policies |

No single choice fits every system. You can use `_class` for internal Spring Data mapping while **also keeping `kind`** as a business field for reporting, external integration, and schema validation. When using both, ensure they never contradict each other.

## 11. Querying Enums and Variants with SQL++

Suppose data lives in bucket `shop`, scope `sales`, collection `orders`.

### 11.1. Filtering by an Enum Stored as a String

```sql
SELECT META(o).id AS orderId, o.status
FROM `shop`.`sales`.`orders` AS o
WHERE o.status = "PAID";
```

If the application configured an enum converter storing `"paid"`, the query above must replace `"PAID"` with `"paid"`. SQL++ operates on **actual JSON values**; it has no awareness of how Java enums are named.

### 11.2. Filtering by a Business Discriminator

```sql
SELECT META(o).id AS orderId,
       o.payment.provider AS walletProvider
FROM `shop`.`sales`.`orders` AS o
WHERE o.payment.kind = "WALLET";
```

Example index for a wallet-filtering workload:

```sql
CREATE INDEX ix_orders_payment_kind
ON `shop`.`sales`.`orders`(payment.kind);
```

Indexes must be evaluated against actual predicates, extra filters, sorting, and selectivity. `MappingCouchbaseConverter` does not create indexes automatically.

### 11.3. Field Types When Data Drifts from Schema

You can audit unnormalized data:

```sql
SELECT META(o).id AS orderId,
       TYPE(o.status) AS statusType,
       TYPE(o.payment.kind) AS paymentKindType
FROM `shop`.`sales`.`orders` AS o
WHERE TYPE(o.status) != "string"
   OR o.payment.kind IS MISSING;
```

SQL++ distinguishes `NULL` from `MISSING`. In polymorphic data, card-specific fields may be **absent** in a wallet payload and that is completely valid. Conversely, missing `kind` when the contract requires it is a schema error.

**Do not query all orders using a predicate on a field present in only some subtypes** and assume other subtypes are malformed data. Check `kind` or the type hint first.

## 12. Schema Evolution: Adding, Renaming, and Removing Variants

Systems may undergo changes such as:

- Adding `REFUNDED` to `OrderStatus`.
- Renaming Java constant `PAID` to `SETTLED`.
- Changing `Money` from `{amountMinor, currency}` to add `scaleVersion`.
- Adding `PAY_LATER` to `PaymentDetails`.
- Moving `WalletPayment` to another package.

These are **storage contract** changes, not mere code refactors.

### 12.1. Designing Step-by-Step Migrations

A practical workflow:

1. **Audit existing JSON**: enum values, field types, object shapes, alias/class discriminators, missing fields, and frequency of each variant.
2. **Define the target**: stable enum codes, value object format, `kind` list, unknown-value policy, and required fields.
3. **Deploy a compatible read path first**: accept both old and new formats during the transition window, while safely rejecting unintelligible data.
4. **Switch the write path to the new format**: ensure all writers are consistent, using CAS/optimistic locking or appropriate transactions when updating documents concurrently.
5. **Backfill historical documents** via retryable/idempotent jobs. Monitor parse errors and remaining legacy variant counts.
6. **Update queries/indexes** for the new fields/values and inspect SQL++ query plans.
7. **Tighten compatibility** only after all readers and clients are ready, verified by metrics rather than guesswork.

Reader/writer rollout order must be planned alongside rollback safety. A writer emitting new codes can break an older reader with unknown states even when the new code itself works properly.

### 12.2. Versioning Polymorphic Data

For complex structures, you can include:

```json
{
  "payment": {
    "kind": "WALLET",
    "schemaVersion": 2,
    "data": {
      "provider": "PAY_WALLET",
      "transactionRef": "TX-42"
    }
  }
}
```

`schemaVersion` is the **payload schema version**, completely different from `@Version` used for CAS optimistic locking. One is an application convention; the other is write-concurrency metadata. Never use a CAS value as a schema version.

When making breaking changes, use the pair `kind + schemaVersion` to pick an explicit parser/migrator; avoid guessing variants from the incidental presence of a field.

## 13. Validating Invariants and Untrusted Data

Couchbase may be written to via direct SDK calls, imports, operational scripts, or other services. Never rely solely on Java constructors to guarantee that every stored document is valid.

Key invariants:

| Data | Rules to Enforce |
| --- | --- |
| `OrderStatus` | Valid code; state transitions obey workflow rules. |
| `SkuCode` | Length, character set, normalization, and uniqueness if required by business rules. |
| `Money` | Valid `currency`, non-overflowing amount, and scale rules. |
| `CARD` payload | Contains required card fields; never accidentally stores sensitive data that must not be persisted. |
| `WALLET` payload | Contains valid `provider` and transaction reference. |
| `kind`/`schemaVersion` | Supported combination of code and version; parser does not skip required fields. |
| `_class` | Only accept type mappings known and tested by the application; never blindly trust arbitrary type hints from untrusted documents. |

Never store full card numbers, CVVs, or payment authentication secrets in example documents; store only tokens/references or minimal business data allowed by system policy.

A Java field declared `non-null` does not guarantee legacy documents always contain that field. For records/immutable entities, errors can occur when a constructor requires a value that is missing in stored data. Test absent fields, `null`, and unknown variants.

## 14. Notes on Repositories, Templates, Reactive, and Transactions

When using `CouchbaseRepository`, `CouchbaseTemplate`, or reactive APIs to access entities, Spring Data's mapping layer translates Java objects to document representations and back per configuration. However:

- **Direct SDK usage** with `JsonObject` or custom serializers can bypass Spring Data mapping annotations and registered converters.
- **SQL++ projection queries** returning only selected fields may omit `_class` or `kind`; do not try to materialize a full entity/subtype when data is incomplete.
- **Reactive** changes I/O orchestration and asynchronous results; it does not alter JSON enum or subtype contracts.
- **CAS/optimistic locking** guards concurrent updates but does not validate business state transitions.
- **Transactions** provide atomicity across eligible operations; they do not automatically transform legacy JSON formats into new ones.
- **Bucket/scope/collection** define document placement; key and index design must follow real query/access patterns.

Two services may read the exact same JSON yet behave differently if their enum/converter versions differ. Thus, data contracts and rollout policies matter just as much as writing Java classes.

## 15. Debugging Workflow for Enums, Value Objects, and Polymorphism

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| Enum read failure | JSON has unknown code or mismatched casing | Inspect raw JSON and unknown policy; deploy compatible parser/migration. |
| Adding new enum value breaks old service | Old reader does not recognize new value | Deploy compatible reader before writer emits new code, or handle unknown gracefully. |
| Enum saved as constant name instead of `code()` | Converter not registered or not selected | Check `CouchbaseCustomConversions` configuration and actual written JSON. |
| `SkuCode` appears as object instead of string in JSON | Mapping falls back to nested object instead of desired custom converter | Check converter registration, direction, and precedence. |
| Value object instantiation failure | Legacy data violates validation or constructor mismatch | Clean data, pick persistence constructor and migration rules. |
| Cannot reconstruct `PaymentDetails` subtype | Missing `_class`/alias, unknown type, or projection stripped type hint | Inspect payload, mapping context, and target type; use explicit DTO/domain mapper if needed. |
| Package rename breaks old documents | `_class` stored old full class name | Establish alias/migration strategy; avoid careless storage-contract refactors. |
| SQL++ filter does not match enum | Query filters `"PAID"` while JSON stores `"paid"` | Query by actual stored value; align indexes and code. |
| SDK results differ from repository | Two paths use different serializers/converters | Standardize JSON contract and test both paths. |
| Adding new subtype skews reports | Reports infer variant from variant-specific fields instead of a stable discriminator | Use `kind` and schema version; update queries. |

Verification should follow the order: **input object → `MappingCouchbaseConverter.write` → `CouchbaseDocument`/JSON body → SQL++ query output → `read` into entity/domain**. For polymorphic bugs, specifically inspect `_class`, `kind`, and registered type names/aliases.

## 16. Guided Practice

### Exercise 1 — Enums and Renaming

1. Create `OrderDocument` with `OrderStatus.PAID` and inspect the JSON body.
2. Rename the Java constant to `PAYMENT_COMPLETED` on a test branch.
3. Read back the old document and record the error or actual behavior.
4. Design an independent `code` such as `"paid"`; test custom converters in both directions.
5. Propose a rollout sequence so old and new services operate safely together during transition.

### Exercise 2 — Value Objects and Custom Conversion

1. Create `SkuCode` with constructor validation.
2. Register `SkuCode ↔ String` converters and write the entity using a repository or `CouchbaseTemplate`.
3. Read the raw JSON and confirm `sku` is a string.
4. Insert a document with an invalid SKU via a test path; observe the conversion error on read.
5. Compare storing `SkuCode` as a string versus an object `{"value": "..."}` in terms of querying, validation, and migration.

### Exercise 3 — Money as an Object

1. Create `Money` with `amountMinor` and `currency`.
2. Persist two documents in two different currencies.
3. Query `total.currency` and `total.amountMinor` with SQL++.
4. Explain why amounts of two currencies cannot be summed directly.
5. Add a `schemaVersion` field for major structural changes and define the legacy read path.

### Exercise 4 — Polymorphic Payment

1. Design `CardPayment` and `WalletPayment` behind an interface field on the parent entity.
2. Inspect the actual type hint/alias via `CouchbaseDocument.export()` and round-trip tests.
3. Create a persistence DTO version with an explicit `payment.kind`, converting to domain objects via `switch`.
4. Compare behavior when adding a new subtype unknown to an older reader.
5. Write a SQL++ query counting documents by `payment.kind`; consider indexing for that workload.

### Self-Check Questions

1. Why can a Java enum name effectively become part of the JSON contract?
2. What can go wrong when persisting `enum.ordinal()`?
3. Why does `OrderStatus.code()` not automatically alter Spring Data mapping?
4. When should a value object be stored as a scalar, and when should it remain a nested object?
5. What is the difference between `@ReadingConverter` and `@WritingConverter`?
6. Why must converters be tested inside the real configuration rather than only calling `convert` directly?
7. What role does `_class` play in subtype reconstruction?
8. When is `@TypeAlias` helpful, and why do aliases also require versioning/migration?
9. Why does a `kind` field not automatically cause Spring Data to instantiate the right interface subtype?
10. What is the difference between `schemaVersion` and `@Version` backed by CAS?
11. What errors can a custom SQL++ projection omitting the discriminator cause?
12. If an SDK in another language and Spring Data both write to the same collection, what must be agreed upon?

## References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): entity mapping, enums, `@Field`, object structures, and type information.
- [Spring Data Couchbase — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): read/write converters and configuration.
- [Spring Data Commons — Type Mapping](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): persistent entities, `@TypeAlias`, constructors, and mapping metadata.
- [Spring Data Couchbase — `MappingCouchbaseConverter` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/convert/MappingCouchbaseConverter.html): read/write and customization.
- [Couchbase Server — SQL++ Data Types](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/datatypes.html): numbers, strings, objects, arrays, `NULL`, and `MISSING`.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): indexes for querying enum and discriminator fields.

> For enums, value objects, and polymorphic data, define a **stable JSON contract before release**. Java mapping is only one of the read/write paths; every client, SQL++ query, and migration job must agree on the same values and structures.
