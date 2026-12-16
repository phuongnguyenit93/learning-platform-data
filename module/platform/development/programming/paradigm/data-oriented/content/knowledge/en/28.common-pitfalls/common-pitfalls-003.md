# Using `Map` for All Data and Losing Type Contracts

`Map` is an essential data structure: it maps keys to values, making it useful for lookups by ID, dynamic configuration, extensible attributes, and data whose structure is unknown at compile time. However, a common mistake when approaching **Data-Oriented Programming (DOP)** is concluding that "data should be separated from objects" means "every record should be a `Map<String, Object>`." An overly generic `Map` can erase the most important parts of a data contract: which fields are required, what types values have, what units they are measured in, whether they can be absent, and how fields relate to one another.

For example, the same `"amount"` key might hold the string `"12.50"` (12.50 USD), the integer `1250` (1,250 cents), `null` (no amount), or be misspelled as `"ammount"`. The compiler may still accept the entire program passing `Map<String,Object>` across many layers; errors may surface only at runtime—even as **type-valid but business-wrong results**.

This lesson belongs to the **Common Pitfalls** chapter of the `DATA_ORIENTED_PROGRAMMING` module. The module aims to express explicit contracts, reduce hard-to-control mutable state, separate processing from data models, and consider memory layout, locality, ECS, batching, and SIMD. Data-centric thinking **does not mean typeless thinking**: data should be easy to inspect and transform while retaining **its necessary meaning and constraints**.

After this lesson, you will be able to:

1. Recognize when `Map<String,Object>` is mistakenly replacing a record with a stable schema.
2. Distinguish **representation errors** from **semantic errors**, such as USD vs. cents or `missing` vs. `0`.
3. Explain why generic `Map<String,T>` is useful yet cannot self-describe a contract for heterogeneous fields.
4. Design decoding/validation boundaries for dynamic data and normalize into `record`s, domain values, and clear variant types in Java 17.
5. Maintain ownership, snapshots, and nested data safety when `Map` is needed.
6. Decide when to keep `Map`, when to use static types, and when to use SoA or primitive arrays.
7. Migrate gradually away from "Map records" via measurements, equivalence tests, and versioned adapters without rewriting the entire system.

## 1. `Map` Is Not Bad; Using It in the Wrong Role Is

In Java:

```java
Map<String, Object> invoice = new HashMap<>();
invoice.put("invoiceId", "INV-001");
invoice.put("amount", "12.50");     // USD as a string?
invoice.put("status", "PAID");       // Which values are allowed?
invoice.put("occurredAt", 1760000000000L); // Millis or seconds?
```

The code is valid, yet the `Map<String,Object>` type only guarantees:

- Keys at the generic level are declared as `String`.
- Values at the generic level are only known as `Object`.
- Runtime does not automatically know field names, schema version, valid ranges, units, missing states, or cross-field relationships.

The type `Map<String,Object>` **does not declare** that `invoiceId` must be a non-blank string, `amount` must be USD currency, or `status` must belong to `PAID/CANCELLED/REFUNDED`. Those constraints must live elsewhere: parsers/schemas, validation code, domain types, and tests.

### 1.1. When `Map` Is the Right Choice

| Scenario | Why `Map` Fits | What Still Must Be Specified |
| --- | --- | --- |
| Lookup index `Map<Long, Invoice>` | Keys are IDs, values are strongly typed; dynamic element set. | Identity, uniqueness, update/ownership. |
| Extensible metadata `Map<String,String>` | Metadata key set is open, yet values are uniform. | Key bounds, size limits, nulls, access rights. |
| JSON/CSV/parser boundary with unknown schema | Need to read wire data before validation. | Schema version, type conversion, reject/quarantine errors. |
| Grouping/counting `Map<Category, Long>` | Keys are groups, values are meaningful counts. | Category domain, overflow, aggregation rules. |
| Sparse component lookup in ECS | Entity ID maps to slot/handle. | Handle generation, row mapping, invalidation. |
| Documented flexible configuration | Users can add property names. | Typed parsing, defaults, unknown-key policy. |

`Map` shines for **homogeneous key–value collections where the set of keys varies**. It does not mean "every domain object should be a heterogeneous dictionary."

### 1.2. When `Map` Signals a Lost Contract

If a set of fields is almost always present, has fixed meanings, and flows through many functions:

```text
invoiceId, amountMinor, currencyCode, occurredAtEpochMillis
```

then it is usually **a schema-bound record**, not an arbitrary bag of extensible attributes. Keeping it as `Map<String,Object>` throughout the business core forces every consumer to remember the same rules independently.

**Pragmatic rule:** `Map` should represent **dynamic mapping relationships**; record/domain types should represent **a stable set of facts**. Both can coexist side by side in the same DOP design.

## 2. Seven Ways Type Contracts Get Lost

### 2.1. Misspelled Key Names Uncaught by the Compiler

```java
Object amount = invoice.get("ammount"); // Typo.
```

The returned value is `null`, indistinguishable from an absent field unless the caller checks. With a record:

```java
// money.ammountMinor();  // Fails to compile if method does not exist.
long amount = money.amountMinor();
```

Accessor names are part of a compile-time checked API. That **does not automatically ensure domain correctness**, but it catches many errors earlier.

### 2.2. Brittle Casts Caused by JSON Decoders or Different Producers

```java
Long cents = (Long) invoice.get("amountMinor");
```

If a producer/decoder puts a valid integer `1250` into a Java `Integer`, casting directly to `Long` throws `ClassCastException`. If the decoder uses `BigDecimal` or `BigInteger`, casting to `Long` also fails.

The solution is not always calling `((Number) value).longValue()`. That method can **truncate fractional parts** or **overflow**:

```java
// Wrong if exactness is required:
long cents = ((Number) new java.math.BigDecimal("12.75"))
    .longValue(); // 12, loses 0.75!
```

Use exact conditional normalization, such as `BigDecimal.longValueExact()` when the value must be an integer within `long` range, and handle errors explicitly.

### 2.3. Conflating Missing Fields, `null`, and Zero

```java
Map<String, Object> data = new HashMap<>();
data.put("reading", null);

data.get("missingKey");       // null: field absent.
data.get("reading");          // null: field present with null.
data.put("reading", 0);
data.get("reading");          // 0: valid value.
```

Three states can carry distinct meanings:

1. **Absent:** an older producer version did not support the field.
2. **Explicit null:** the producer knows the field but has no value yet.
3. **Zero:** the actual measured value is 0.

`map.get(key)` cannot distinguish the first two states. `containsKey(key)` can distinguish them at the boundary if the map implementation permits `null` values (e.g., `HashMap`); `Map.of` and `Map.copyOf` **forbid null keys and values**. After normalization, required states must be encoded explicitly via domain types (`Optional`, `enum`, record variants) or a validity mask.

### 2.4. Right Type, Wrong Unit

```java
invoice.put("amount", 1250L);
```

`1250L` could mean 1,250 USD, 1,250 cents, 1,250 VND, or reward points. The `long` type does not encode units. Addition or multiplication can still run while producing results off by 100x.

Use names with units and domain types:

```java
record UsdCents(long value) {
    UsdCents {
        if (value < 0) throw new IllegalArgumentException();
    }
}
```

For multi-currency systems, store currency codes and the proper scale for each currency. Never assume every currency has two decimal places.

### 2.5. Enums/Variants Drifting into Arbitrary Strings

```java
Map<String, Object> event = new HashMap<>();
event.put("type", "PAID");
event.put("payload", Map.of("amountMinor", 1250));
```

If raw strings `"PAID"`, `"REFUNDED"`, `"CANCELED"` are used without a validating decoder, every handler must check unknown cases itself. A new variant can fall into a default branch, be silently ignored, or be misinterpreted as an older event.

In Java 17, `sealed interface` and `record` can represent **finite variant types**. Still, when data goes from wire to static types, you must check **unknown variants and new versions** at the boundary; the compiler cannot verify external JSON.

### 2.6. Nested Data Remains Mutable Even If the Outer Map Is Unmodifiable

```java
List<String> tags = new ArrayList<>(List.of("urgent"));
Map<String, Object> input = new HashMap<>();
input.put("tags", tags);
Map<String, Object> snapshot = Map.copyOf(input);
tags.add("changed-after-snapshot");
```

`snapshot` cannot have entries added or removed through the map API, yet `snapshot.get("tags")` still points to **the same mutable `List`**; its contents have changed. `Map.copyOf` is a **shallow copy / snapshot of entries**, not a deep freeze of the entire object graph.

To ensure an immutable snapshot, copy or wrap nested values per contract, or normalize into records holding only ownership-protected components.

### 2.7. Schema Versions and Historical Meaning Are Lost

A consumer reads data from years ago:

```text
V1: {"amountUsd": "12.50"}
V2: {"amountMinor": 1250, "currencyCode": "USD"}
```

If the system turns both into `Map<String,Object>` and every layer just looks up `"amount"`, the question **which version and which conversion is right?** has no answer. You need versioned adapters, exact conversions, and a single domain representation after validation. Keeping an old field name while changing its meaning can be more dangerous than a cast error, because the program might never throw an exception.

## 3. Map of Cause → Bug → Mitigation

| Code Symptom | Typical Bug | Consequence | Change to Try |
| --- | --- | --- | --- |
| Many `(String) map.get("...")` | Missing key or wrong value type | Runtime NPE / `ClassCastException` | Decode/validate at boundary into records. |
| Functions taking `Map<String,Object>` everywhere | Everyone assumes schema independently | Duplicated logic, version drift | Canonical domain types and typed functions. |
| `getOrDefault("amount", 0)` | Absent replaced with 0 | Wrong monetary amount or measurement | Presence-aware fields. |
| String keys scattered across layers | Typos/renames uncaught by compiler | Missing field reads, broken migrations | Accessors / domain constants only at boundary. |
| `Map<String,Object>` for variants | Default branch drops new variants | Lost critical events | Discriminated unions / sealed hierarchies. |
| Passing raw `Map` across threads | Mutable aliases, shallow copies | Races, inconsistent snapshots | Immutable typed snapshots, ownership/barriers. |
| Map objects for millions of same-schema rows | String hashing, boxing, many entries/objects | Possible GC/cache pressure, high footprint | Measure records/arrays/SoA instead of guessing. |
| Changed to `long` but kept field `amount` | Confused USD and cents | Wrong money with no exception | Unit-explicit types/names, versioned adapters. |

## 4. Type Contracts Have Multiple Layers, Not Just Java Classes

Do not treat `record` as a "magic shield." A complete data contract spans multiple layers:

| Layer | Common Tools | What It Can Guarantee |
| --- | --- | --- |
| **Wire/parser** | JSON Schema, Protobuf/Avro, or DTO parser | Structure, wire types, field presence per protocol. |
| **Boundary validation** | Decode functions and domain checks | Non-negativity, valid timestamps, supported currencies, versions. |
| **Domain representation** | `record`, `enum`, `sealed interface`, value objects | Clear field names and access types, constructor invariants. |
| **Transform/processing** | Pure functions taking domain types | No repeated casting or key-guessing at every step. |
| **Storage/serialization** | Versioned adapters and migrations | Writing representations understood by recipients. |
| **Tests/observability** | Golden data, property tests, contract tests | Catching semantic bugs, drift, and operational failures. |

**Static typing catches many errors at compile time, but does not prove inputs are always valid.** Runtime validation remains mandatory at untrusted boundaries. Conversely, having only a JSON schema while the business core keeps passing `Map<String,Object>` through 40 functions throws away domain type guarantees across most of the codebase.

### 4.1. Principle: "Decode Once, Validate Once, Operate on Typed Data"

```mermaid
flowchart LR
    W["JSON / Map at boundary"] --> V["Version + field presence + exact conversion"]
    V --> D["Immutable typed domain records"]
    D --> P["Pure transforms / queries / batch"]
    P --> O["Versioned encoder / storage"]
    V --> E["Reject / quarantine errors with reason"]
```

"Validate once" does not mean dropping checks everywhere else: data can still have context-dependent constraints such as credit limits and balances. It means **not forcing every transformation to re-cast the same raw wire field**. Domain boundaries enforce core invariants; business logic still checks context-dependent rules.

### 4.2. Stringly Typed and Primitive Obsession Are Distinct Problems

Both designs below can be ambiguous:

```java
Map<String, Object> invoice;  // Unknown fields and types.
record Invoice(String id, long amount, String currency) {}
```

The `Invoice` record is structurally better, yet `amount` still hides its unit, and `currency` permits any string unless validated. A tighter design:

```java
record MoneyUsdMinor(long cents) {
    MoneyUsdMinor {
        if (cents < 0) {
            throw new IllegalArgumentException("Negative cents");
        }
    }
}
record Invoice(String invoiceId, MoneyUsdMinor amount) {}
```

Dedicated types help readers and the compiler distinguish **quantities**, though APIs still need documentation, validation, and tests. Do not create thousands of useless wrappers if units/semantics are already clear at boundaries and carry no real confusion risk; weigh complexity against payoff.

### 4.3. Generic `Map` Has No "Different Type per Key"

`Map<String, Long>` states that **every value** in the `Map` has generic type `Long`; it does not state that `"amountMinor"` is non-negative while `"occurredAt"` is epoch millis. `Map<String,Object>` allows heterogeneous value types without binding each type to its key name.

To describe a structure where each field has its own type, `record Invoice(String id, long amountMinor, Instant occurredAt)` usually expresses it directly. To describe an open set of uniform values, such as `Map<String,String> labels`, `Map` fits well.

### 4.4. Type Erasure and Unsafe Casts at Boundaries

When a decoder library returns `Map<?, ?>`, casting straight to `Map<String,Object>` via an unchecked cast does not make the runtime validate every key:

```java
// Do not treat an unchecked cast as validation:
@SuppressWarnings("unchecked")
Map<String, Object> raw =
    (Map<String, Object>) decodedObject;
```

If the map actually contains an `Integer` key, the map-level cast still succeeds because generics are erased at runtime; failure occurs later when a consumer assumes `String` keys. Validate the values you need at the boundary, with specific error messages and clear unknown-field/version policies.

## 5. Keep Schema-Fixed Data, Extensible Fields, and Indexes Separate

An order can simultaneously have three kinds of data:

1. **Schema-fixed core:** `invoiceId`, `Money`, `occurredAt` — typed record.
2. **Extensible metadata:** `labels: Map<String,String>` — dynamic keys, bounded string values.
3. **Lookup index:** `Map<String,Invoice> byInvoiceId` — maps identifiers to typed objects.

```text
Invoice { invoiceId, Money, occurredAt, labels }
         |         |          |          |
       String    domain     Instant   Map<String,String>

byInvoiceId: Map<String, Invoice>
    looks up records by ID; does not replace the record's schema.
```

A common mistake is seeing `Map` work well for lookups and then using it to replace the entire `Invoice`. **`Map` is a lookup relation**, while a record can be **a domain value**.

### 5.1. Flexible Boundary, Strict Core

At CSV/JSON import or user plugin boundaries, schemas may be uncertain. A temporary `Map` adapter makes sense:

```text
Plugin payload → Map<String,?> → Schema-aware adapter
                               → Typed invoice/event
                               → Domain processing
```

Keep null handling, numeric parsing, unknown keys, and versioning inside the adapter. The business core should not need `Object`, `instanceof Number`, casts, or string key names for fixed fields.

### 5.2. Dynamic Labels Must Not Become a Backdoor Around Domain Rules

Suppose `labels` allows arbitrary names; never let `labels.get("isPaid")` decide payment status. When a metadata key starts driving **core business rules**, that is a signal to promote it into a validated, versioned, owned schema field.

Metadata also needs bounds:

- Key/value length and entry count limits to prevent unbounded payloads.
- Character sets, case sensitivity, and namespaces.
- Read/write permissions; prevent callers from spoofing system fields.
- Rules for null/empty strings and duplicate keys during parsing.
- Lifetimes and data security requirements.

This is a **contract for a dynamic Map**, not abandoning contracts because data is flexible.

## 6. Java 17: Converting Boundary Maps into Typed Domain Values

Suppose an application receives an invoice-paid event under protocol V2:

```json
{
  "schemaVersion": 2,
  "invoiceId": "INV-001",
  "amountMinor": 1250,
  "currencyCode": "USD",
  "occurredAtEpochMillis": 1760000000000
}
```

Example contract:

- `schemaVersion` is required and must equal 2.
- `invoiceId` is a non-blank string.
- `amountMinor` is an **exact non-negative integer**, in **USD cents**.
- `currencyCode` currently supports only `USD`. Do not apply scale 2 to all currencies.
- `occurredAtEpochMillis` is an exact integer, milliseconds since Unix epoch, required to be `> 0` in this example.
- All five fields are required; absent and `null` are rejected, **never defaulted to 0**.
- The lesson chooses a **strict V2** policy: unlisted fields are also rejected. Another system might allow unknown fields for forward compatibility, but must specify that intentionally.
- The Java adapter accepts standard Java integer types and `BigInteger`/`BigDecimal` that convert **exactly** to `long`; it rejects `Double`, `Float`, and numeric strings.

### 6.1. Conversion Flow

```mermaid
flowchart TD
    A["Map<?,?> from decoder"] --> B["Verify all keys are String"]
    B --> C["Verify field set + schemaVersion"]
    C --> D["Parse exact integers + validate domains"]
    D --> E["PaidInvoice(id, Money, Instant)"]
    C --> X["Reject unknown / missing / null"]
    D --> Y["Reject overflow / fraction / wrong units"]
    E --> F["Typed processing: sum, group, publish"]
```

### 6.2. Standalone Java 17 Program

Place the code below in `MapContractDemo.java` and run with JDK 17. The example requires no JSON library: the input `Map` simulates what a decoder produces after reading JSON. With real JSON, configure parser limits and duplicate-key policies **before** creating a `Map`.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class MapContractDemo {
    private MapContractDemo() {}

    enum Currency { USD }

    record Money(long amountMinor, Currency currency) {
        Money {
            if (amountMinor < 0) {
                throw new IllegalArgumentException(
                    "Cents amount cannot be negative");
            }
            Objects.requireNonNull(currency, "currency");
        }
    }

    record PaidInvoice(
        String invoiceId, Money amount, Instant occurredAt
    ) {
        PaidInvoice {
            if (invoiceId == null || invoiceId.isBlank()) {
                throw new IllegalArgumentException("Empty invoiceId");
            }
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(occurredAt, "occurredAt");
        }
    }

    private static final Set<String> V2_FIELDS = Set.of(
        "schemaVersion",
        "invoiceId",
        "amountMinor",
        "currencyCode",
        "occurredAtEpochMillis"
    );

    private static String requiredString(
            Object raw, String field) {
        if (!(raw instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException(
                "Missing or invalid string: " + field);
        }
        return text;
    }

    // Do not call Number.longValue() on arbitrary Double/BigDecimal.
    private static long exactLong(Object raw, String field) {
        if (raw instanceof Byte ||
            raw instanceof Short ||
            raw instanceof Integer ||
            raw instanceof Long) {
            return ((Number) raw).longValue();
        }
        try {
            if (raw instanceof BigInteger bigInteger) {
                return bigInteger.longValueExact();
            }
            if (raw instanceof BigDecimal bigDecimal) {
                return bigDecimal.longValueExact();
            }
        } catch (ArithmeticException overflowOrFraction) {
            throw new IllegalArgumentException(
                "Non-integral or out-of-range long: " + field,
                overflowOrFraction);
        }
        throw new IllegalArgumentException(
            "Missing or invalid integer type: " + field);
    }

    // Accept Map<?,?> and validate key types at the boundary.
    public static PaidInvoice decodeUnknown(Map<?, ?> raw) {
        Objects.requireNonNull(raw, "raw");
        Map<String, Object> keysAsStrings = new HashMap<>();
        for (Map.Entry<?, ?> entry : raw.entrySet()) {
            if (!(entry.getKey() instanceof String key)) {
                throw new IllegalArgumentException(
                    "All field names must be strings");
            }
            keysAsStrings.put(key, entry.getValue());
        }
        return decodeV2(keysAsStrings);
    }

    // Confine Map knowledge to one adapter.
    private static PaidInvoice decodeV2(Map<String, ?> raw) {
        if (!raw.keySet().equals(V2_FIELDS)) {
            Set<String> missing = new HashSet<>(V2_FIELDS);
            missing.removeAll(raw.keySet());
            Set<String> unknown = new HashSet<>(raw.keySet());
            unknown.removeAll(V2_FIELDS);
            throw new IllegalArgumentException(
                "Invalid V2 fields, missing=" + missing +
                ", unknown=" + unknown);
        }

        long version = exactLong(
            raw.get("schemaVersion"), "schemaVersion");
        if (version != 2L) {
            throw new IllegalArgumentException(
                "Only schemaVersion=2 is supported");
        }
        String id = requiredString(
            raw.get("invoiceId"), "invoiceId");
        long minor = exactLong(
            raw.get("amountMinor"), "amountMinor");
        String currencyCode = requiredString(
            raw.get("currencyCode"), "currencyCode");
        if (!"USD".equals(currencyCode)) {
            throw new IllegalArgumentException(
                "Unsupported currency: " + currencyCode);
        }

        long millis = exactLong(
            raw.get("occurredAtEpochMillis"),
            "occurredAtEpochMillis");
        if (millis <= 0) {
            throw new IllegalArgumentException(
                "Timestamp in example must be > 0");
        }

        return new PaidInvoice(
            id,
            new Money(minor, Currency.USD),
            Instant.ofEpochMilli(millis));
    }

    // Processing core needs no Map, string keys, or casts.
    static long totalUsdMinor(List<PaidInvoice> invoices) {
        Objects.requireNonNull(invoices, "invoices");
        long total = 0L;
        for (PaidInvoice invoice : invoices) {
            Objects.requireNonNull(invoice, "invoice");
            if (invoice.amount().currency() != Currency.USD) {
                throw new IllegalArgumentException(
                    "Cannot directly add different currencies");
            }
            total = Math.addExact(
                total, invoice.amount().amountMinor());
        }
        return total;
    }

    private static void expectRejected(Map<?, ?> input) {
        try {
            decodeUnknown(input);
            throw new AssertionError("Should have rejected: " + input);
        } catch (IllegalArgumentException expected) {
            // Boundary rejects data violating the contract.
        }
    }

    public static void main(String[] args) {
        Map<String, Object> raw = new HashMap<>();
        raw.put("schemaVersion", 2);
        raw.put("invoiceId", "INV-001");
        raw.put("amountMinor", new BigDecimal("1250"));
        raw.put("currencyCode", "USD");
        raw.put("occurredAtEpochMillis", 1760000000000L);

        PaidInvoice paid = decodeUnknown(raw);
        if (paid.amount().amountMinor() != 1250L ||
            paid.amount().currency() != Currency.USD ||
            !paid.invoiceId().equals("INV-001")) {
            throw new AssertionError("Wrong V2 normalization");
        }

        // Business core accepts only typed records.
        List<PaidInvoice> invoices = new ArrayList<>();
        invoices.add(paid);
        invoices.add(new PaidInvoice(
            "INV-002",
            new Money(250L, Currency.USD),
            Instant.ofEpochMilli(1760000001000L)));
        if (totalUsdMinor(invoices) != 1500L) {
            throw new AssertionError("Total should be 1500 cents");
        }

        Map<String, Object> missing = new HashMap<>(raw);
        missing.remove("amountMinor");
        expectRejected(missing);

        Map<String, Object> explicitNull = new HashMap<>(raw);
        explicitNull.put("amountMinor", null);
        expectRejected(explicitNull);

        Map<String, Object> fraction = new HashMap<>(raw);
        fraction.put("amountMinor", new BigDecimal("1250.5"));
        expectRejected(fraction);

        Map<String, Object> overflow = new HashMap<>(raw);
        overflow.put("amountMinor",
            new BigInteger("9223372036854775808"));
        expectRejected(overflow);

        Map<String, Object> floatNumber = new HashMap<>(raw);
        floatNumber.put("amountMinor", 1250.0);
        expectRejected(floatNumber);

        Map<String, Object> wrongCurrency = new HashMap<>(raw);
        wrongCurrency.put("currencyCode", "EUR");
        expectRejected(wrongCurrency);

        Map<String, Object> extraField = new HashMap<>(raw);
        extraField.put("debug", "unrecognized");
        expectRejected(extraField);

        Map<String, Object> wrongVersion = new HashMap<>(raw);
        wrongVersion.put("schemaVersion", 3);
        expectRejected(wrongVersion);

        Map<Object, Object> nonStringKey = new HashMap<>(raw);
        nonStringKey.put(123, "not-a-field-name");
        expectRejected(nonStringKey);

        System.out.println(paid);
        System.out.println("Total USD cents = " +
            totalUsdMinor(invoices)); // 1500
    }
}
```

### 6.3. What Gets Encoded into Types?

After `decodeUnknown`, downstream processing receives a `PaidInvoice` with:

- `invoiceId()` as a `String` constrained to be non-blank.
- `amount()` as `Money`, holding a non-negative `long amountMinor` and a validated `Currency`.
- `occurredAt()` as `Instant`, no longer a raw number with an ambiguous unit.

Business functions access fields via accessors. A call like `paid.get("amountMinor")` no longer exists on `PaidInvoice`, so the compiler catches it. When summing money, `Math.addExact` checks for overflow instead of letting `long` silently wrap.

This example supports only USD. If multiple currencies are needed, `Currency`/`Money` can be extended, yet **you must never sum different currencies or assume a 2-digit scale for every currency** without a conversion contract.

### 6.4. What Can Still Only Be Checked at Runtime?

A JSON parser cannot conjure a valid `PaidInvoice` from a class name alone. The adapter must still handle:

- Missing fields and `null`.
- Numeric types produced by the decoder: `Integer`, `Long`, `BigInteger`, `BigDecimal`, etc.
- `long` overflow or fractional parts when converting to integers.
- Unsupported currencies and unknown schema versions.
- Payload size limits, duplicate keys in JSON, untrusted data, and resource limits.

`decodeUnknown` takes `Map<?,?>` to avoid unchecked casts at the boundary; it **cannot detect duplicate keys that were already overwritten when the JSON parser built the `Map`**. Configure duplicate-key policies in the real parser prior to the adapter. Exceptional parser/transport failures must also be handled per production architecture; the demo class throws `IllegalArgumentException` only for data violating the contract.

### 6.5. Why Accept Exact `BigDecimal` Integers While Rejecting `Double`?

`BigDecimal("1250.00").longValueExact()` converts cleanly to `1250` because its mathematical value is an exact integer. `BigDecimal("1250.5")` is rejected. That is an intentional **arithmetic policy**, not necessarily a JSON **token-level** policy.

A parser might instantiate `Double(1250.0)` from a JSON number even when its value is integral. The demo deliberately rejects `Double` to avoid accidentally accepting lossy floating-point numbers when `Double` holds large magnitudes. In production, choose and document number decoding explicitly—for example, parsing JSON integers via an exact API—rather than relying on implicit decoder behavior.

### 6.6. Beware Three-State Missing Values

The example requires all five fields, so both absent and explicit null are rejected. However, if an application must distinguish all three cases, `Optional<T>` alone is usually insufficient because `Optional.empty()` conflates **absent** and **explicit null**. You can use a sum type:

```java
import java.util.Objects;

sealed interface FieldState<T>
    permits Missing, ExplicitNull, Present {}

record Missing<T>() implements FieldState<T> {}
record ExplicitNull<T>() implements FieldState<T> {}
record Present<T>(T value) implements FieldState<T> {
    Present {
        Objects.requireNonNull(value, "value");
    }
}
```

Add this three-state model only when **the business genuinely needs to distinguish them**. Do not overcomplicate every optional field if the contract only cares about "has value" vs. "no value."

## 7. Data Variants: Use Sum Types Instead of Arbitrarily Tagged Maps

Consider a stream containing capture and refund events:

```json
{"type":"CAPTURED","invoiceId":"INV-001","amountMinor":1250}
{"type":"REFUNDED","invoiceId":"INV-001","amountMinor":250}
```

If handled via a `Map` where every handler checks the `"type"` string itself, new types can easily be missed or `amountMinor` read with the wrong sign. A typed representation:

```java
import java.time.Instant;

final class PaymentEvents {
    private PaymentEvents() {}

    sealed interface PaymentEvent
        permits Captured, Refunded {
        String invoiceId();
    }

    record Captured(
        String invoiceId, long amountMinor, Instant occurredAt
    ) implements PaymentEvent {}

    record Refunded(
        String invoiceId, long amountMinor, Instant occurredAt,
        String originalCaptureId
    ) implements PaymentEvent {}

    static long signedDelta(PaymentEvent event) {
        if (event instanceof Captured captured) {
            return captured.amountMinor();
        }
        if (event instanceof Refunded refunded) {
            return Math.negateExact(refunded.amountMinor());
        }
        throw new IllegalArgumentException("Unsupported event");
    }
}
```

**Note:** `PaymentEvents` is a standalone illustration class, yet its inner records **do not validate domain invariants**; a real application must check IDs, non-negative amounts, currency, capture references, and timestamps in constructors/boundaries. Java 17 supports `sealed`, `record`, and `instanceof` pattern matching; pattern-matching `switch` was still preview in Java 17, so the example avoids it.

A tagged union tells business code which cases are supported; however, **unknown event versions from the wire** still require rejection, quarantine, or proper routing at the boundary. Do not treat a sealed hierarchy as an excuse to skip version compatibility tests.

### 7.1. Do Not Collapse Everything into One Kitchen-Sink Type

Conversely, avoid building one giant record with dozens of nullable fields for every variant:

```java
record EverythingEvent(
    String type, Long capturedMinor, Long refundMinor,
    String captureId, String refundReason, String deviceId
) {}
```

It still permits nonsensical states like `type=CAPTURED` with only `refundReason` populated. Separate variant records express valid combinations more directly, while cross-field constraints still require validation.

## 8. `Map`, Immutability, and Data Ownership

**"Minimize mutable state"** is a key goal of DOP, yet choosing `Map` does not automatically ensure immutability or prevent aliasing.

### 8.1. Four Things Commonly Confused

| Mechanism | What It Does | What It Does Not Automatically Do |
| --- | --- | --- |
| `Collections.unmodifiableMap(map)` | Creates a view disallowing mutation through the view. | If the original mutates, the view reflects it; does not deep-freeze values. |
| `Map.copyOf(map)` | Creates/returns an API-unmodifiable map with no null keys/values. | Does not deep-copy value objects; does not make nested mutable lists immutable. |
| `record` | Fields are `final`, accessors are statically typed. | Does not deep-copy a mutable `List` or `Map` passed into it. |
| Immutable domain values with defensive copies | Protects ownership structure and appropriate values. | Does not solve publication/transactions if external sources stay mutable. |

If a record has a `List<Reading>` field, the constructor must clarify ownership: does it take an already-immutable list or snapshot one via `List.copyOf`? If `Reading` elements themselves contain mutable arrays/lists, `List.copyOf` is still only a **list-level copy**, not an interior freeze.

### 8.2. Record With Protected Metadata `Map<String,String>`

```java
import java.util.Map;
import java.util.Objects;

record InvoiceMetadata(String invoiceId, Map<String, String> labels) {
    InvoiceMetadata {
        if (invoiceId == null || invoiceId.isBlank()) {
            throw new IllegalArgumentException("Invalid Invoice ID");
        }
        Objects.requireNonNull(labels, "labels");
        if (labels.size() > 32) {
            throw new IllegalArgumentException("Too many labels");
        }
        for (var entry : labels.entrySet()) {
            if (entry.getKey() == null ||
                entry.getKey().isBlank() ||
                entry.getKey().length() > 64 ||
                entry.getValue() == null ||
                entry.getValue().length() > 256) {
                throw new IllegalArgumentException(
                    "Invalid label");
            }
        }
        // Strings are immutable; copy Map so caller cannot mutate later.
        labels = Map.copyOf(labels);
    }
}
```

This example keeps **`Map` in its proper role as extensible metadata**, while `invoiceId` is a clear record field. `Map.copyOf` does not alter field count or invoice semantics. The upper limits here are **illustrative policies**, not universal thresholds for all systems.

### 8.3. Aliasing Test

```java
Map<String, String> mutable = new java.util.HashMap<>();
mutable.put("source", "api");
InvoiceMetadata record = new InvoiceMetadata("INV-100", mutable);

mutable.put("source", "changed");
if (!"api".equals(record.labels().get("source"))) {
    throw new AssertionError("Data aliased via source Map");
}
```

For a `Map` holding mutable objects instead of `String`s, deeper copying/validation is needed. **Never** wrap only the outer layer and assume another thread cannot mutate nested values while a kernel runs.

### 8.4. Avoid "One Shared Map Anyone Can Put Into"

A hard-to-debug scenario:

```text
Producer builds a Map containing amountMinor.
Service A puts internal state.
Service B deletes currencyCode while "cleaning up."
Service C computes total and finds currencyCode missing.
```

You cannot tell who owns state or when it changed if layers share one mutable reference. A better architecture has each step accept **validated values**, return new values, or write to buffers with clear ownership. When optimizing to avoid big copies, use single-writer ownership, batch buffers, or contracted immutable snapshots—do not revert to an uncontrolled shared mutable `Map`.

## 9. Performance Impact: `Map`, Records, and Columnar Data

Overusing `Map<String,Object>` can also add runtime overhead:

- Each field access is a key lookup: hashing and comparing field names.
- In `HashMap`, bucket/node structures and references cause memory footprint overhead and pointer chasing.
- `Object` forces primitives to be boxed or wrapped.
- Runtime type casts and null checks repeat on every row.
- Data for the same field name can be scattered in memory instead of sitting in contiguous arrays.

However, **you must not claim `Map` is always slower than records or SoA**:

- `HashMap` looks up dynamic keys efficiently in expectation when hashes distribute well.
- Sparse data may not fit dense arrays well.
- For small datasets, overhead may be negligible relative to I/O or network calls.
- A Java `record` is still an object; `List<Record>` does not automatically become a contiguous primitive array.
- SoA incurs packing costs, column synchronization, validity tracking, and extra work on inserts, deletes, or sorts.
- The JVM/JIT, data size, update frequency, and GC determine actual outcomes.

### 9.1. Three Representations for One Workload

Suppose we need to count measurements `>= threshold`:

| Representation | Logical Example | Core Tradeoff |
| --- | --- | --- |
| **Map per row** | `{"id": 1, "reading": 7}` | Flexible, yet many lookups/casts and objects. |
| **Typed record per row** | `Reading(long id, Integer reading)` | Clear schema; in Java still many objects/references. |
| **Columnar SoA** | `id[]`, `reading[]`, `present[]` | Good locality on column scans, but must keep indices aligned and manage missing values. |

**SoA example for a hot loop:**

```java
long[] ids;
int[] readings;
boolean[] present;
int size;
```

Every column must use **the same row index**, `size` counts valid rows, and `present[i]` distinguishes missing from `0`. With a stabilized schema and repeated passes over a few columns, SoA can improve locality. Choose it only after verifying access patterns and measuring results.

### 9.2. A Misleading Comparison

If a benchmark runs:

```text
Map:    read Map, validate types, sum.
Record: read already-validated record, sum.
```

then the `Map` path is measuring **validation** that the record path skips in the hot loop. That might reflect an old production path repeating validation, yet it is not a fair comparison of `Map` vs. `record` structure alone.

To analyze carefully, measure at least:

1. **Boundary parsing + validation + compute** for both approaches from identical inputs.
2. **Compute-only** over already-normalized representations.
3. **Packing/unpacking + compute** if converting to SoA.
4. **Memory/allocation/GC** and end-to-end pipeline throughput/latency.

When schema flexibility, sparse-data correctness, and ownership are factored in, design costs matter just as much as `ns/op`.

### 9.3. Microbenchmarks Must Reflect Real Conditions

When using JMH:

- Prepare data in `@State`/`@Setup` for compute-only measurements.
- Do not allocate `Map` inside the hot loop if measuring lookup; use a **separate** benchmark to time creation.
- Return results or use `Blackhole` to prevent dead-code elimination.
- Use identical values, record counts, missing rates, and read order.
- Include warm-up/forks and record raw numbers and variance.
- Also measure cold/hot key workloads, duplicate lookups, and skewed distributions.
- Include end-to-end cost when the pipeline must decode/map/serialize.

An optimization is worth shipping only when **correctness and data contracts remain intact**; if replacing a `Map` with arrays misaligns rows, higher speed has zero value.

## 10. `Map` Does Not Replace ECS Storage Architecture

In ECS, because an entity has multiple components, newcomers sometimes imagine "an entity is a `Map` from component name to `Object`." Such an implementation is quick to prototype:

```java
Map<Long, Map<String, Object>> entityComponents;
```

Yet with millions of entities and systems updating the same component types, problems emerge:

- Repeated `String` field lookups inside hot loops.
- No compile-time type checks for `Position` or `Velocity`.
- No guarantee components share the same entity identity/generation.
- Poor cache locality when rows/components scatter across objects.
- When an entity is deleted and an ID reused, stale references can read the new entity's data.

A different DOP/ECS approach uses:

```text
EntityHandle = (entityId, generation)
Position: entityIds[] + x[] + y[]
Velocity: entityIds[] + vx[] + vy[]
Index: Map<EntityHandle, rowIndex>   (if lookup is needed)
```

Here `Map` still exists **as an index**, while components are typed data with clear lifecycle contracts. In archetype/chunk ECS, entities sharing component sets live together in chunks, and systems iterate only over entities carrying the needed components.

**Do not** force every application into ECS. For an order service, `Map<String,Invoice>` paired with immutable records may be vastly better than a dynamic component system.

### 10.1. Batching and SIMD Require Homogeneous Data

If every loop element is a `Map<String,Object>` holding varied runtime types, the JIT has a much harder time emitting a single simple primitive operation across the batch than over an `int[]`. Even with `int[]`, SIMD is never guaranteed: branches, dependencies, operation types, and JIT heuristics decide.

In a real pipeline:

```mermaid
flowchart LR
    A["Map/JSON input"] --> B["Boundary validation"]
    B --> C["Typed event/record"]
    C --> D["Pack selected columns"]
    D --> E["Batch loop: CPU/cache/SIMD if suitable"]
    E --> F["Typed result"]
```

If packing each batch costs more than the kernel saves, keeping typed records and processing directly can be more effective. Measure break-even and reuse rather than claiming "`Map` is wrong, SoA always wins."

## 11. Migrating Away from Sprawling Maps Without a Full Rewrite

When a codebase uses `Map<String,Object>` in hundreds of places, do not change everything in one commit. The goal is to **shrink the dynamic-data zone** and strengthen type guarantees along critical processing paths in testable slices.

### Phase A — Inventory the Actual Schema

Collect every field in use:

```text
invoiceId: sources, readers, writers
amount: USD string or cents? versioned?
currencyCode: required since when?
occurredAt: seconds or milliseconds?
status/type: allowed values, unknowns?
labels: extensible metadata or business field?
```

Do not just grep for `get("amount")`; inspect JSON parsers, data warehouses, caches, event logs, retry jobs, and consumers. Without historical contracts, switching to records can create the false assumption "all data is V2."

### Phase B — Pick One Processing Path and Build an Adapter

```mermaid
flowchart TD
    A["Legacy Map input"] --> B["Versioned adapter"]
    B --> C["Typed canonical record"]
    C --> D["Single processing path"]
    D --> E["Legacy output or versioned writer"]
    A --> F["Legacy Map path"]
    F --> V["Reference output for comparison"]
    D --> V
```

Do not change the boundary format just because internal representation changed. You can keep V1 APIs/events for legacy consumers, normalize into a typed domain model, and serialize back into a representation consumers understand.

### Phase C — Differential Testing and Shadow Runs

- Using the exact same **input snapshot**, run old and new logic in side-effect-free mode.
- Compare every important field, not just totals or record counts.
- Reconcile absent/null/default, unknown variants, numeric overflow, currency, and version.
- For float outputs, define acceptable tolerance rather than rounding arbitrarily to make tests pass.
- For side-effectful events, only **one path** should actually publish/commit; avoid duplicate emission.
- Record mismatch causes and storable input IDs for reproduction while respecting security policies.

### Phase D — Measure and Roll Out Gradually

- Measure baseline `Map`, typed records, and/or SoA on representative data.
- Account for adapter cost, GC, memory, and end-to-end latency.
- Enable the new path via feature flag/canary once contracts match.
- Monitor mismatches, error rates, p95/p99, throughput, and memory.
- Keep rollback ready until no consumer depends on old types/formats.
- Only then remove replaced `Map` paths.

Even if the new representation is **not faster**, catching bad data earlier and cutting maintenance can make it worthwhile, provided costs and complexity are weighed explicitly. DOP goals include **correctness and understandability**, not just benchmarks.

### 11.1. When Not to Migrate Immediately

- The `Map` genuinely holds an open user/plugin-defined field set.
- Historical data lacks evidence to assign units/semantics safely.
- Performance bottlenecks sit primarily in network/DB; changing JVM layout lacks a clear hypothesis.
- Key semantics are still disputed across teams.
- Shadowing or rollback is impossible on a side-effectful path.

In these cases, a better first step is **writing boundary schemas and validation**, adding observability, fixing ownership, and collecting golden data before changing representations.

## 12. Test Contracts Instead of Only Testing Successful Casts

To verify that a `Map`-to-domain adapter is right, test **both valid values and invalid-value rejections**. Eliminating `ClassCastException` is only the first step.

### 12.1. Input Error Matrix

| Category | Example Input | Expected Result |
| --- | --- | --- |
| Required field | Missing `invoiceId` or `amountMinor` | Reject with reason; do not default. |
| Explicit null | `amountMinor = null` | Reject; do not treat as 0. |
| Exact zero | `amountMinor = 0` | Valid if domain permits 0-cent invoices. |
| Wrong type | `amountMinor = "1250"` | Reject if V2 schema requires a number. |
| Fractional/float | `amountMinor = 1250.5` or `1250.0D` | Reject per exact-integral policy. |
| Exact decimal | `BigDecimal("1250.00")` | Accept if adapter permits exact integral values. |
| Overflow | `BigInteger` larger than `Long.MAX_VALUE` | Reject; never wrap or truncate. |
| Negative | `amountMinor = -1` | Reject per example domain. |
| Unit | `currencyCode = "EUR"` | Reject since example supports only USD. |
| Timestamp | Absent, negative, or seconds mistakenly placed in millis field | Check type/range and semantics; wrong units in a millis field may need cross-source checks to detect. |
| Version | `schemaVersion = 1` or `3` | Reject or route to another adapter; never guess. |
| Extra field | `debug = ...` | Reject per **the example's strict policy**. |
| Wrong key type | Key is `Integer` instead of `String` | Reject at boundary. |
| Duplicate JSON key | Two `amountMinor` fields in JSON | Parser must enforce policy; a built `Map` does not retain both. |
| Extensible labels | Too many keys, blank key, null value, oversized | Reject per metadata contract. |
| Alias/mutation | Caller mutates nested list after snapshot | Typed snapshot remains unchanged if immutability is required. |

### 12.2. JUnit Jupiter 5: Core Checks

Place `MapContractDemoTest.java` in the same package as the demo, with JUnit Jupiter 5 configured in the test source set:

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MapContractDemoTest {
    static Map<String, Object> valid() {
        Map<String, Object> raw = new HashMap<>();
        raw.put("schemaVersion", 2);
        raw.put("invoiceId", "INV-001");
        raw.put("amountMinor", new BigDecimal("1250.00"));
        raw.put("currencyCode", "USD");
        raw.put("occurredAtEpochMillis", 1760000000000L);
        return raw;
    }

    @Test
    void acceptsExactIntegerAndKeepsDomainMeaning() {
        var event = MapContractDemo.decodeUnknown(valid());
        assertEquals("INV-001", event.invoiceId());
        assertEquals(1250L, event.amount().amountMinor());
        assertEquals(
            MapContractDemo.Currency.USD,
            event.amount().currency());
        assertEquals(
            Instant.ofEpochMilli(1760000000000L),
            event.occurredAt());
    }

    @Test
    void missingNullAndZeroRemainDistinct() {
        Map<String, Object> missing = valid();
        missing.remove("amountMinor");
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(missing));

        Map<String, Object> explicitNull = valid();
        explicitNull.put("amountMinor", null);
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(explicitNull));

        Map<String, Object> zero = valid();
        zero.put("amountMinor", 0);
        assertEquals(0L, MapContractDemo
            .decodeUnknown(zero).amount().amountMinor());
    }

    @Test
    void rejectsFractionOverflowWrongCurrencyAndUnknownFields() {
        Map<String, Object> badFraction = valid();
        badFraction.put(
            "amountMinor", new BigDecimal("1250.01"));
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(badFraction));

        Map<String, Object> huge = valid();
        huge.put("amountMinor",
            new BigInteger("9223372036854775808"));
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(huge));

        Map<String, Object> wrongCurrency = valid();
        wrongCurrency.put("currencyCode", "EUR");
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(wrongCurrency));

        Map<String, Object> extra = valid();
        extra.put("surprise", "new");
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(extra));
    }

    @Test
    void rejectsFloatingNumbersAndNumericStrings() {
        Map<String, Object> floating = valid();
        floating.put("amountMinor", 1250.0D);
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(floating));

        Map<String, Object> numericString = valid();
        numericString.put("amountMinor", "1250");
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(numericString));
    }

    @Test
    void sourceMapMutationCannotRewriteAnAlreadyDecodedValue() {
        Map<String, Object> raw = valid();
        var decoded = MapContractDemo.decodeUnknown(raw);
        raw.put("amountMinor", 9999L);
        assertEquals(1250L, decoded.amount().amountMinor());
    }
}
```

These tests target Java 17 and JUnit Jupiter 5, though **this does not imply they were executed when authoring this document**. When adding them to a project, build and run them with your toolchain, and add tests for actual parser settings, serialization, persistence, and concurrency where applicable.

### 12.3. Schema Testing and Consumer-Driven Contracts

An adapter passing unit tests can still break when an API changes:

```text
Producer V1 emits amountUsd as String.
Producer V2 emits amountMinor as integer + currencyCode.
Old consumer understands only amountUsd.
New consumer decodes both V1 and V2 via separate adapters.
```

Test the producer–consumer matrix and real JSON fixtures. With a schema registry, knowing "the schema is structurally valid" is not enough to prove **currency units** or **field semantics** did not shift. If a converter cannot accurately migrate an old field due to missing evidence, provide an unknown/quarantine state or audited repair process—never guess with defaults.

### 12.4. Property-Based and Metamorphic Testing

Useful properties:

1. For any `long cents >= 0` in the supported range, `Long(cents)`, `BigInteger.valueOf(cents)`, and `BigDecimal.valueOf(cents)` must normalize to the same `Money`.
2. For any `BigDecimal` with a non-zero fractional part or outside `long` range, the adapter must never return a truncated result.
3. Two `Map`s with the same five fields/values but different iteration orders must normalize to equal `PaidInvoice` instances.
4. Mutating the source `Map` **after** decoding must not alter the created record.
5. Once `labels` are snapshotted, mutating the source `Map` must not change `labels` in the record.
6. When data is packed to SoA and unpacked, every `(id,amount,currency,time,presence)` tuple must match, not just the total.

Property-based tests can use seeded reproducible generators and shrink failing inputs. Keep manually verified **golden examples** to prevent the oracle and implementation from sharing the same semantic bug.

## 13. Security and Operations: Dynamic Data Does Not Mean Every Key Is Trusted

When a `Map` comes from external input, watch for risks beyond Java type safety:

- **Field injection / over-posting:** a sender includes `isAdmin`, `settled`, or `internalStatus`; copying the entire `Map` into domain state and letting business logic read it can bypass authorization.
- **Duplicate keys in JSON:** decoders may pick first-wins, last-wins, or reject; enforce an explicit policy for sensitive fields.
- **Excessive field count or nested depth:** unbounded `Map`s cause CPU/heap pressure; enforce parser and validation limits.
- **Keys differing in encoding or casing:** `amountMinor`, `AmountMinor`, or lookalike Unicode can create distinct fields.
- **Sensitive data in logs:** never dump a customer's entire `Map` just to debug a cast error. Log error codes, schema versions, and IDs per policy, redacting protected values.
- **Unclear schema ownership:** multiple teams adding/changing fields without versions or contract tests cause chronic schema drift.

**Allowlisting core fields** at decode time and **scoping metadata namespaces** helps. However, rejecting unknown fields as in the demo trades off against forward compatibility; choose per protocol. Never enable "ignore all unknown fields" if doing so could alter the semantics of processed data.

## 14. Common Mistakes and Fixes

| Mistake | Why It Hurts | Fix |
| --- | --- | --- |
| Thinking DOP means replacing every class with `Map` | Removes schemas from the type system, pushing bugs to runtime | Typed immutable data + pure transforms are still DOP. |
| Treating `Map<String,Object>` as "self-describing" | `Object` states neither fields, units, nor nullability | Schemas + validation + domain records. |
| Directly casting `(Long)map.get("amountMinor")` | Decoder may produce `Integer`/`BigDecimal` | Exact conversion with validation. |
| Using `Number.longValue()` to dodge casts | Truncates decimals or overflows | Use `longValueExact()` when integers are required. |
| `getOrDefault(key, 0)` on every field | Turns missing into zero | Explicit presence/nullable policy. |
| Keeping field name `amount` when switching USD to cents | Right type, wrong unit | Include units and version in names/types. |
| Checking `type` in only a few handlers | New variants get silently dropped | Sealed variants + boundary unknown policy. |
| Using raw `Map`/unchecked casts | Key/value types go unvalidated at runtime | Validate `Map<?,?>` at the boundary. |
| Sharing mutable `Map` across services/threads | Aliases and races, unclear mutation origin | Clear ownership, defensive copies, snapshots/locks. |
| Believing `Map.copyOf` deep-freezes nested lists | Mutable values still change | Deep copy or use immutable domain values. |
| Allocating new `Map` per row for millions of uniform rows | Can raise allocation/GC and pointer chasing | Benchmark typed records, primitive arrays, SoA by workload. |
| Turning every `Map` into dense arrays | Sparse data and dynamic keys waste memory | Keep `Map` where it fits as an index or metadata. |
| Replacing `Map` with `record` and dropping validation | Typed fields don't guarantee domain/units | Constructor and boundary checks. |
| Sorting one SoA column alone for cache locality | Breaks row identity across columns | Apply shared permutation and test per row. |
| Benchmarking pre-populated SoA kernels without packing | Overstates end-to-end speed | Measure pack + compute + output. |
| Ignoring historical events/consumers | Migrations break replays/compatibility | Versioned adapters and contract tests. |
| Using `Map` labels as source of truth for payment | Arbitrary metadata drives core logic | Validated, owned domain fields. |
| Logging raw `Map` on errors | Can leak sensitive data or bloat logs | Selective logging, redaction, and bounds. |

## 15. Quick Decision Rules

Walk through these questions in order:

1. **Is the field set stable with domain semantics?** If yes, prefer `record`/value objects or schema DTOs rather than passing `Map<String,Object>` everywhere.
2. **Is the key set genuinely open with uniform value types/contracts?** If yes, `Map<K,V>` can be a good representation.
3. **Are there multiple event kinds with distinct structures?** Use a validated discriminator; inside the core, consider `sealed interface` and variant records.
4. **Is data still at an untrusted wire/parser boundary?** `Map<?,?>` can serve temporarily, provided keys/values, versions, and semantic contracts are checked before entering the core.
5. **Is data scanned millions of times over a few fields?** Benchmark typed records against primitive/SoA batches, including conversion, cache, and GC.
6. **Do you need lookups by ID?** `Map<ID,TypedValue>` is completely valid; there is no reason to turn `TypedValue` into a `Map`.
7. **Do you need immutability/snapshots?** Establish ownership and defensive copying, especially with nested collections and concurrency.

No single structure is always optimal. **The goal is data with explicit contracts and a representation matched to actual access patterns.**

## 16. Codebase Review Checklist

```text
Do Maps represent stable record schemas or dynamic key/values?
Do service/domain contracts define field names, units, versions, nullability?
Does Map<String,Object> pass through too many business layers?
Are Numbers cast with longValue()/intValue() anywhere?
Are there string key typos or renames missed by consumers?
Are missing, explicit null, and zero cleanly distinguished?
Which Integer/Long/BigDecimal/Double types does the real JSON decoder emit?
Are overflow, fractions, invalid enums, and unknown versions handled?
Do Maps share mutable nested Lists/Maps/arrays?
Do Map.copyOf/records truly protect required ownership?
Is dynamic metadata bounded and blocked from overriding system fields?
Do Map<ID,Value> indexes use stable keys and generations if needed?
Are lookup Maps distinguished from schema-backed domain records?
Do hot paths have profiler/GC/allocation evidence?
If using SoA, do columns and validity share the same permutation?
Do microbenchmarks include packing and compare identical workloads/semantics?
Are golden V1/V2 JSON fixtures, schema contract tests, and fuzzing present?
Is the unknown-fields policy explicit: reject, ignore, or preserve?
Does the parser bound depth/size and handle duplicate keys?
Are feature flags, shadow validation, and rollback ready for migrations?
When production sees invalid fields, do logs redact and emit reason metrics?
```

## 17. Hands-On Exercise: Eliminating Sprawling Maps in an Order Flow

A service receives JSON events:

```json
{
  "schemaVersion": 2,
  "orderId": "ORD-100",
  "amountMinor": 2500,
  "currencyCode": "USD",
  "status": "PAID",
  "labels": {"channel": "app", "campaign": "spring"},
  "occurredAtEpochMillis": 1760000000000
}
```

The application currently passes `Map<String,Object>` from controller through pricing, fraud, reporting, and publisher. Some consumers misread `amountMinor` as whole USD, the fraud filter uses `getOrDefault("amountMinor", 0)`, and a worker occasionally injects `labels["paid"] = "true"` to mark payment status.

### 17.1. Requirements

1. List which fields belong in a typed record and which belong in `Map<String,String>`. Explain why `labels["paid"]` must not be the source of truth for payment status.
2. Specify contracts for `amountMinor` (unit, range, null, overflow), `occurredAtEpochMillis` (time unit), and `status` (allowed set).
3. Propose an adapter accepting `Map<?,?>`, verifying `schemaVersion`, and distinguishing missing/null/zero. Do not use `(Long) get(...)` or convert `BigDecimal` via `longValue()`.
4. Use Java 17 `record` for `Order` and `Money`; describe constructor validation. If supporting multiple statuses/variants, use `enum` or sealed hierarchies where appropriate.
5. Define an unknown-fields policy: fail-fast vs. ignore/preserve? Discuss the tradeoff between forward compatibility and accepting sensitive spoofed fields.
6. Design `InvoiceMetadata` with bounded `Map<String,String>` and defensive copying. Write a test where the caller mutates the original `Map` while the record stays intact.
7. Build an error matrix: missing amount, explicit null, 0 cents, negative, fractional `BigDecimal`, overflow, unknown currency, wrong timestamp unit, duplicate JSON keys, and unknown status.
8. Propose a migration strategy converting one processing path at a time, with typed adapters, differential tests, and compute-only shadowing without double-publishing.
9. If reporting reads 5 million events per day needing only `amountMinor`/`currencyCode`, design a benchmark comparing Map per row, typed records, and SoA batches—including parse/pack, allocation, and GC.
10. Describe cases **where `Map` should stay**: arbitrary label sets, `orderId` lookup indexes, or validated dynamic-schema configurations.

### 17.2. A Verifiable Direction for a Solution

Domain representation can be:

```java
import java.time.Instant;
import java.util.Map;

enum OrderStatus { NEW, PAID, CANCELLED, REFUNDED }

record Order(
    String orderId,
    long amountMinorUsd,
    OrderStatus status,
    Instant occurredAt,
    Map<String, String> labels
) {
    Order {
        if (orderId == null || orderId.isBlank() ||
            amountMinorUsd < 0 ||
            status == null ||
            occurredAt == null ||
            labels == null) {
            throw new IllegalArgumentException("Invalid Order");
        }
        labels = Map.copyOf(labels);
    }
}
```

This shows fixed fields belonging in the type while dynamic labels remain a `Map`. It is **not yet** a complete production contract: add key/label limits, verify currency if not USD-only, handle schema versions and unknown statuses at the adapter, define refund/negative-amount policies, and add tests for semantic changes. The name `amountMinorUsd` makes the **USD cents** unit clear in the example; never reuse this field for an EUR order.

A pragmatic plan:

```text
1. Capture golden V2 inputs and current behavior (correct + buggy).
2. Build a strict adapter emitting errors with reason codes.
3. Create typed Order and migrate only one reporting path.
4. Compare Map vs. typed outputs on the same input snapshot.
5. Measure end-to-end latency, allocations, and workload metrics.
6. Roll out behind a flag while monitoring invalids/mismatches.
7. Expand to remaining paths, keeping labels and index Maps.
```

**Conclusion:** The pitfall is not `Map` itself, but **using heterogeneous Maps to replace every data contract**, scattering field names, types, units, missing states, versions, and ownership across the code. In Data-Oriented Programming, keep `Map` in its proper role for dynamic data or indexes, promote stable schemas into validated records/value objects, normalize inputs at boundaries, and keep processing functions explicitly typed. Only after guaranteeing correctness should you pick layouts by measurement—whether `Map`, typed records, SoA, ECS, batching, or SIMD. A good design is not the one with the fewest classes, but the one where **readers, the compiler, tests, and the runtime all agree on what the data means**.
