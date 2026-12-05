# Numeric, Boolean, String Types and JSON Representation in Spring Data Couchbase

## 1. Objectives and Context

In the **SPRING_DATA_COUCHBASE** module, the Couchbase access layer is built with document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries. Although Java entities have many data types, JSON document content only has a basic set of types. This difference directly affects data write/read results, query correctness, index design, and compatibility with other clients.

After this lesson, you should be able to:

1. Distinguish numeric, boolean, and string types in Java from their corresponding JSON representations.
2. Explain how `MappingCouchbaseConverter` converts entity fields to JSON and reads them back according to the declared Java type.
3. Choose appropriate data types for counts, money, ratios, status flags, and identifiers.
4. Distinguish `null`, a missing field (`MISSING`), and default values of primitive types.
5. Identify type mismatches, numeric precision loss, and difficulties when querying with SQL++.

The content focuses on **simple types and JSON representation**; complex converter customization, CAS, TTL, transactions, and reactive access are only referenced when needed to clarify the data path.

## 2. What Value Types Does JSON Have?

JSON has six value categories: `string`, `number`, `boolean`, `null`, `array`, and `object`.

```json
{
  "name": "Lan",
  "age": 29,
  "conversionRate": 0.125,
  "verified": false,
  "nickname": null,
  "tags": ["vip", "mobile"],
  "address": {"city": "Đà Nẵng"}
}
```

In this example:

- `"Lan"` is a **string**; all JSON strings must be enclosed in double quotes.
- `29` and `0.125` are both **number**. JSON does not attach labels like `int`, `long`, `float`, or `double`.
- `false` is a **boolean**; `"false"` is a **string**.
- `null` represents an explicitly written empty value.
- `tags` is an array, and `address` is an object. Arrays/objects can contain simple types at multiple nesting levels.

Standard JSON writes the literals `true`, `false`, and `null` in **lowercase**. JSON does not allow tokens such as `NaN`, `Infinity`, `undefined`, trailing commas, comments, or integer literals written with leading zeros like `007`. Values like `007` must be stored as a string `"007"` if leading zeros are meaningful.

**Scope distinction**: SQL++ on Couchbase adds the concept of `MISSING` and query-language literal syntax. `MISSING` **is not a valid literal in stored JSON**.

## 3. From Java Types to JSON via `MappingCouchbaseConverter`

The following table describes simple mappings supported by default in Spring Data Couchbase:

| Java Property Type | JSON Type | Example in JSON | Notes |
| --- | --- | --- | --- |
| `byte`, `Byte` | `number` | `12` | Small Java value range; check for overflow when reading. |
| `short`, `Short` | `number` | `1200` | JSON does not remember that this was originally a `short`. |
| `int`, `Integer` | `number` | `29` | Used for counts within the 32-bit range. |
| `long`, `Long` | `number` | `125000` | Consider precision when data passes through systems using JavaScript `Number`. |
| `float`, `Float` | `number` | `0.125` | Binary floating-point numbers have binary rounding error. |
| `double`, `Double` | `number` | `0.125` | Suitable for approximate quantities, not suitable for exact monetary calculations. |
| `boolean`, `Boolean` | `boolean` | `true` | Not the number `1` and not the string `"true"`. |
| `String` | `string` | `"00042"` | Preserves exact formatting, including leading zeros and Unicode characters. |
| Java `null` field value | Usually field is not written | No corresponding key | Default behavior when **writing entities with Spring Data Couchbase**; differs from JSON containing `"key": null`. |

For primitive types `int`, `long`, `double`, and `boolean`, Java always has a default value when an object is instantiated in the usual way: `0`, `0.0`, `false`. **Wrappers** such as `Integer`, `Long`, `Double`, and `Boolean` can hold `null`. When schemas evolve and old documents omit fields, choosing primitives versus wrappers affects whether an entity can be reconstructed.

`Character`/`char`, `BigInteger`, and `BigDecimal` are not listed in the primitive table in the Couchbase documentation. If you use them, verify their representation in your application version or register explicit conversion rules. If the data is a single character or single-character code, `String` with length validation is usually the clearest JSON contract.

## 4. End-to-End Example: Entity Containing Only Simple Types

Suppose a sales system needs to store transaction attempts, verification status, the smallest monetary amount in VND (dong), and a discount rate.

```java
package com.example.metrics;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record CustomerMetrics(
    @Id String id,
    @Field("customer_code") String customerCode,
    @Field int attempts,
    @Field Boolean verified,
    @Field long balanceDong,
    @Field double discountRate,
    @Field String note
) {}
```

Create an entity:

```java
CustomerMetrics metrics = new CustomerMetrics(
    "metrics::00042",
    "00042",
    3,
    false,
    125000L,
    0.125,
    null
);
```

Illustrative JSON body produced by the standard mapping layer:

```json
{
  "_class": "com.example.metrics.CustomerMetrics",
  "customer_code": "00042",
  "attempts": 3,
  "verified": false,
  "balanceDong": 125000,
  "discountRate": 0.125
}
```

Point-by-point explanation:

- `@Id String id` becomes the **document key** `metrics::00042` managed by Couchbase; the ID does not need to appear as an `id` field in the body.
- `@Field("customer_code")` renames the JSON field from `customerCode` to `customer_code`.
- `attempts` and `balanceDong` are both stored as JSON numbers, even though Java uses `int` and `long`.
- `verified: false` is a **valued** state, not equivalent to an absent field.
- `"00042"` must be a string to preserve leading zeros.
- `note == null`, so the `note` field is omitted under default write behavior.
- `_class` is Spring Data's type hint in standard configurations. The class name is shown with the example package; type mapper/alias settings can alter this representation.

For this lesson, distinguish **JSON values in the body** from **document key, CAS, and expiry/TTL**, which are Couchbase metadata. CAS and TTL do not automatically become JSON numbers just because they are inherently numeric.

## 5. How Do Reading and Writing Occur?

When the application calls `repository.save(metrics)` or the corresponding entity save operation on `CouchbaseTemplate`, the general flow is:

```mermaid
flowchart LR
    A["Java Entity"] --> B["MappingCouchbaseConverter.write"]
    B --> C["CouchbaseDocument"]
    C --> D["JSON body + metadata"]
    D --> E["Couchbase Server"]
    E --> F["JSON body + metadata"]
    F --> G["MappingCouchbaseConverter.read"]
    G --> H["Java Entity"]
```

On the **write** path, the converter uses entity metadata to determine which properties are persisted, resolves stored names from `@Field`, classifies numeric/boolean/string values, handles `null` fields, and builds a `CouchbaseDocument` representation. Only then does the Couchbase SDK layer send the data to the server.

On the **read** path, the SDK retrieves the payload and metadata, and the converter applies the target Java type to reconstruct the object. For example, JSON number `3` can be converted back to `int attempts`, while `0.125` is converted to `double discountRate`. The target Java type, custom conversions, and JSON shape determine whether reading succeeds.

Because JSON only has the `number` type, **do not rely on JSON alone to guess whether the original Java field was `Integer`, `Long`, or `Double`**. When reading a document into an entity, provide an explicit target type. With an untyped `Map<String, Object>` where value types are not declared, the exact `Number` subtype returned depends on the decoding path and serializer configuration.

A mapping-level round-trip can be illustrated as:

```java
// converter is a Spring-configured bean.
CouchbaseDocument intermediate = new CouchbaseDocument();
converter.write(metrics, intermediate);

CustomerMetrics restored =
    converter.read(CustomerMetrics.class, intermediate);
```

Note: converter `write`/`read` are **in-memory** conversion operations; this snippet performs no network writes, validates no indexes, and starts no transactions.

## 6. Primitives and Wrappers: Especially with Missing Fields

Consider two entity versions:

```java
// Version A
@Field int retryCount;

// Version B
@Field Integer retryCount;
```

When an old document lacks `retryCount`, application code must handle the missing data in a way compatible with the constructor and Java type. `Integer` can represent an unknown state using `null`; `int` cannot. With an immutable constructor requiring an `int` parameter, do not assume every document missing the field will safely read as `0`: the instantiation path and conversion behavior of your specific version must be tested.

Design guidance:

- Use `int`/`long` for fields that always have valid values guaranteed by schema/migration contracts.
- Use `Integer`/`Long` when you need to distinguish "unknown" from the number `0`.
- Use `Boolean` when the domain genuinely has three states: `true`, `false`, and "undetermined".
- Use `boolean` when the domain requirement is strictly two clear states and all documents follow a consistent default policy.

**Business-logic anti-pattern**: a moderation system uses `boolean approved` and treats any missing field as `false`. Legacy unreviewed data will be misinterpreted as "rejected". `Boolean approved` combined with explicit `null` handling can more accurately reflect the "not yet evaluated" state.

## 7. Integers: Range, Precision Loss, and Identifiers

### 7.1. JSON Numbers Do Not Remember Java Type Width

An object with `int quantity = 12` and `long total = 12L` both produce the JSON value `12`. That is a valid representation; Spring Data uses the property type to restore it. However, do not arbitrarily change a field from `long` to `int` if legacy data could exceed the `int` range (`-2_147_483_648` to `2_147_483_647`).

```json
{
  "smallCounter": 12,
  "largeCounter": 3000000000
}
```

`largeCounter` cannot fit intact into a Java `int`. Depending on the conversion path, overflow or mapping errors can occur. The recommendation is to **choose types from domain bounds**, not from sample values that happen to be small today.

### 7.2. Large Integers and the JavaScript Boundary

Java `long` is a 64-bit signed integer. Meanwhile, JavaScript `Number` only represents **integers exactly within the range `-(2^53 - 1)` to `2^53 - 1`**. Consequently, a value like:

```json
{
  "eventSequence": 9007199254740993
}
```

can be rounded if the JSON is read and rewritten by a client using JavaScript `Number`. This is a **cross-system risk**; do not conclude that every Couchbase server component or client rounds in the same way.

For transaction codes, customer IDs, document identifiers, or large sequence numbers used only for equality comparison, consider storing them as strings:

```json
{
  "externalEventId": "9007199254740993",
  "customerCode": "00042"
}
```

When using strings, comparisons and sorting are lexicographical rather than naturally numeric. For instance, `"100"` may sort before `"20"` in lexicographical order. Choose the type based on actual usage.

## 8. Floating-Point Numbers: `float` and `double` Are Not Exact Decimals

`float` and `double` use IEEE 754 binary floating-point representation. Some decimal values such as `0.1` cannot be encoded with finite exactness in binary:

```java
double a = 0.1;
double b = 0.2;
boolean exact = (a + b == 0.3); // usually false
```

This is not a Couchbase bug. JSON may display `0.3`, yet in-memory arithmetic still obeys the precision of the numeric type and computation engine.

**Choosing types by purpose**:

| Need | Recommended Representation | Reason |
| --- | --- | --- |
| Item quantity | `int` or `long` | Integer count; manage overflow. |
| Whole-unit VND amount | `long amountDong`, if domain bounds allow | Avoids binary error from fractional values. |
| Money with fixed decimal places | Integer in smallest unit or explicit decimal contract | Avoid adding/subtracting money with `double`. |
| Ratios, approximate sensor readings | `double` | Accepts floating-point rounding error, with defined tolerance. |
| Digit-only customer code | `String` | Should never lose leading zeros or undergo arithmetic operations. |

If using `BigDecimal`, define and test the **storage contract**: a JSON number may not preserve precision across all codecs/languages and query operations; a JSON string preserves exact decimal formatting but lacks native numeric ordering/comparison; an integer in the smallest unit allows exact arithmetic within the chosen integer type's range. Do not assume `BigDecimal` behaves like `double` just because both are numbers in Java.

Standard JSON also **does not support** `Double.NaN`, `Double.POSITIVE_INFINITY`, or `Double.NEGATIVE_INFINITY`. Before persisting:

```java
if (!Double.isFinite(metrics.discountRate())) {
    throw new IllegalArgumentException("discountRate must be a finite number");
}
```

How a serializer reacts to non-finite values can depend on configuration. Validating at the business layer keeps the JSON contract stable.

## 9. Booleans: `true`, `false`, and Boolean-Looking Strings

The representations below differ in type:

```json
{
  "enabled": true,
  "verified": false,
  "legacyEnabled": "true",
  "numericEnabled": 1,
  "pending": null
}
```

- `enabled`/`verified` are JSON booleans.
- `legacyEnabled` is a string; do not assume the converter automatically understands variants like `"TRUE"`, `"yes"`, or `"1"`.
- `numericEnabled` is a number; converting from legacy numeric storage to boolean requires explicit migration/customization rules.
- `pending` has value `null`, completely distinct from `false`.

In SQL++, filtering entities by a boolean should use a type-accurate predicate, such as `WHERE d.verified = TRUE`, assuming `verified` is actually stored as a JSON boolean. Do not use `WHERE d.verified = "true"` unless that field has a prior string storage contract.

Do not turn business flags into `"Y"`/`"N"` or `0`/`1` merely to save a few characters unless there is a concrete compatibility reason. JSON booleans express intent clearly and reduce the risk of type-mismatched queries.

## 10. Strings: Characters, Unicode, Escaping, and Numeric-Looking Codes

JSON strings are enclosed in **double quotes** and support Unicode characters. Example:

```json
{
  "displayName": "Nguyễn Ánh",
  "customerCode": "00042",
  "line": "Line 1\nLine 2",
  "quoted": "Customer said: \"agreed\"",
  "contact": "lan@example.com"
}
```

`\n` and `\"` are JSON text escapes; when decoded into a Java `String`, they correspond to a newline and a double quote respectively. JSON does not impose a single-character length limit like Java `char`; if only one code character is allowed, validate length/Unicode rules per business requirements.

Design notes:

1. **Keep identifiers as strings**: phone numbers, postal codes, customer codes, account numbers, or SKUs can contain leading zeros, `+` signs, hyphens, or letters.
2. **Distinguish empty from missing**: `""` is a zero-length string; `null` is a null value; omitting the field is `MISSING` when queried.
3. **Standardize comparison conventions**: case sensitivity, leading/trailing whitespace, and Unicode normalization are application policies, not automatic responsibilities of `MappingCouchbaseConverter`.
4. **Do not assume `toString()` is a JSON serializer**: data must go through the proper mapping/serializer layer, especially when containing quotes, newlines, and special characters.

For searchable, matchable, or indexed data, stay consistent across write time, query construction, and normalization. Changing the stored string format can cause existing SQL++ queries to stop matching even though the Java type remains `String`.

## 11. `null`, Absent Fields, and Default Values

Consider three JSON bodies:

```json
{"verified": false}
```

```json
{"verified": null}
```

```json
{}
```

These three cases have distinct meanings:

| JSON | `verified` in SQL++ Queries | Common Meaning |
| --- | --- | --- |
| `{"verified": false}` | Boolean `FALSE` | A negative conclusion has been recorded. |
| `{"verified": null}` | `NULL` | The field exists but has no value yet. |
| `{}` | `MISSING` | The field does not exist in the document. |

Spring Data Couchbase documentation states that Java `null` values **are omitted on the default write path** for simple-typed properties. However, documents can still contain JSON `null` if written via the SDK, imports, or another pipeline. When reading into `Boolean`, both `NULL` and an absent field can result in Java `null`, depending on constructor and mapping, so you cannot infer the original state from the entity alone.

With SQL++, you can explicitly query the state of a field:

```sql
-- Field exists and has value null
SELECT META(d).id
FROM `shop`.`crm`.`customers` AS d
WHERE d.verified IS NULL;

-- Field does not exist at all
SELECT META(d).id
FROM `shop`.`crm`.`customers` AS d
WHERE d.verified IS MISSING;

-- Field exists and is not null
SELECT META(d).id
FROM `shop`.`crm`.`customers` AS d
WHERE d.verified IS VALUED;
```

The examples above assume bucket `shop`, scope `crm`, collection `customers`, and suitable indexes exist. `IS NULL`, `IS MISSING`, and `IS VALUED` serve three distinct cases; in particular, `IS NULL` cannot substitute for `IS MISSING`.

When you need to explicitly store both "not present" and "unprocessed", consider a domain status field such as `"verificationState": "PENDING"`, paired with migration. Do not overload the entire business meaning onto the difference between `NULL` and `MISSING` if multiple JSON writers exist in the system.

## 12. Type Checks Using SQL++

SQL++ provides `TYPE(expression)` to identify the type of an expression in Couchbase data.

```sql
SELECT TYPE(42)      AS integerValue,
       TYPE(0.125)   AS decimalValue,
       TYPE("42")    AS stringValue,
       TYPE(TRUE)    AS booleanValue,
       TYPE(NULL)    AS nullValue,
       TYPE(MISSING) AS missingValue;
```

The returned values are `"number"`, `"number"`, `"string"`, `"boolean"`, `"null"`, and `"missing"`, respectively. `TYPE(42)` and `TYPE(0.125)` both return `number`, because SQL++ does not return `int`/`double` labels in this function.

An example checking a real document:

```sql
SELECT META(d).id AS docId,
       TYPE(d.customer_code) AS codeType,
       TYPE(d.balanceDong) AS balanceType,
       TYPE(d.verified) AS verifiedType
FROM `shop`.`crm`.`customers` AS d
WHERE META(d).id = "metrics::00042";
```

With the body from Section 4, the expected values in order are `"string"`, `"number"`, and `"boolean"`. If the result differs, inspect the source data or migration before suspecting the converter.

Real-world queries must consider **indexes on filter fields**, SQL++ parameter control, and consistent JSON field names. The name `customer_code` in the query must match the stored name, not necessarily `customerCode` in the Java class.

## 13. Nested Arrays, Objects, and Numeric/String Values

Although the focus is on simple types, they often live inside `List` and `Map`. Spring Data Couchbase can map collections containing supported types using natural JSON structures:

```java
@Field
List<String> tags;

@Field
Map<String, Integer> quantities;

@Field
List<Boolean> auditFlags;
```

JSON representation:

```json
{
  "tags": ["vip", "app"],
  "quantities": {"sku-A": 2, "sku-B": 5},
  "auditFlags": [true, false]
}
```

JSON object keys are strings; array elements can hold heterogeneous JSON types. For well-structured data, prefer concrete Java types like `Map<String, Integer>` or `List<String>` to reduce decoding ambiguity. With `Map<String, Object>` over arbitrary data, receiving `Integer`, `Long`, `Double`, or another `Number` subtype should not be relied upon as a stable contract unless verified against the codec.

Avoid storing quantities as `"2"` in one element and `2` in another: the JSON remains valid, but application code and queries will have to cope with inconsistent schemas.

## 14. Practical Pitfalls and Troubleshooting

| Symptom | Possible Causes | Resolution |
| --- | --- | --- |
| `Boolean verified` reads as `null` | Field absent or holds JSON `null`; writing `null` omitted the field | Inspect actual body, use `IS NULL`/`IS MISSING`, define business default. |
| Reading a number into `int` fails | JSON number exceeds 32-bit range or was stored as a string | Pick an appropriate Java type, validate data, and migrate before changing schema. |
| Monetary total off by a few minor units | Arithmetic with `float`/`double` caused rounding error | Use smallest integer unit or a tested decimal contract. |
| Code `"00042"` becomes `"42"` | Code was processed as a number at some point | Store identifier codes as `String` from the start; add input validation. |
| Large integer changes after round-trip | Intermediate client uses JavaScript `Number` or different codec | Identify the altering client; use strings for large IDs needing no arithmetic. |
| `verified = TRUE` predicate fails to match | Legacy data contains `"true"` or `1` | Normalize/migrate to JSON boolean; avoid ad-hoc conversions in queries. |
| Query cannot find newly added field | Old JSON lacks the field; or stored name differs from Java property | Check `@Field`, actual data, index, and default values. |
| Exception when writing `NaN` or `Infinity` | Not valid numbers in standard JSON | Validate finite numbers before mapping. |
| Reading from `Map<String, Object>` loses expected Java numeric type | JSON only preserves `number`; serializer picks intermediate type | Use strongly typed DTOs/entities and test specifically against the configured serializer. |

To isolate the cause, check step by step: **Java type before write → stored JSON representation → SQL++ query result → Java type after read**. Which boundary exhibits the mismatch typically reveals whether to fix mapping, serializer, migration, or query logic.

## 15. Practice Lab: Verifying the Data Type Contract

### Exercise 1 — Producing Accurate JSON from an Entity

Create `CustomerMetrics` from Section 4 and persist it via a repository into a test collection. Read back the document as JSON to verify:

1. `customer_code` is JSON string `"00042"` and there is no `customerCode` field.
2. `attempts` and `balanceDong` are both JSON numbers.
3. `verified` is JSON boolean `false`, not string `"false"`.
4. `note` is omitted when writing a `null` value under default mapping.
5. The document key is `metrics::00042`, separate from the JSON body.

### Exercise 2 — Reading Legacy Schemas

Prepare three documents containing `verified: false`, `verified: null`, and no `verified` field. Use `TYPE`, `IS NULL`, `IS MISSING`, and `IS VALUED` to classify them. Read each document into an entity with `Boolean verified` and record which distinctions remain observable after mapping.

### Exercise 3 — Testing Limits and Precision

- Try a value larger than `Integer.MAX_VALUE` and read it into both `Integer` and `Long`, recording the behavior.
- Compute `0.1 + 0.2` using `double` and compare with `0.3`; from that, propose a type for storing money.
- Pass `9007199254740993` through an environment using JavaScript `Number`, if available, and compare with string `"9007199254740993"`.
- Try validating `Double.NaN` with `Double.isFinite()` before writing.

### Self-Check Questions

1. Why does JSON `29` not reveal whether the original Java property was `int` or `long`?
2. When is `Boolean` needed instead of `boolean`?
3. What is the difference between `{"active": false}`, `{"active": null}`, and `{}`?
4. Why should customer code `"00042"` be stored as a string?
5. Why can a Java `long` face precision risks in another client?
6. When should you use `long amountDong`, and when do you need a dedicated decimal contract?
7. Do `TYPE(1)` and `TYPE(1.0)` return two different results?
8. Why should `NaN` not be placed into JSON data?
9. Which step is responsible for mapping Java fields, and which step actually sends JSON to Couchbase?
10. When SQL++ reports `TYPE(d.verified) = "string"`, what should you check before modifying the Java entity?

## References

- [Spring Data Couchbase — Modeling Entities / Datatypes and Converters](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): primitive Java types table and JSON representation, `null` fields skipped on write, `Map` and `List`.
- [Couchbase Server — SQL++ Data Types](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/datatypes.html): definitions of `number`, `string`, `boolean`, `NULL`, and `MISSING`.
- [Couchbase Server — Type Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/typefun.html): `TYPE()`, type-checking/conversion functions.
- [Couchbase Server — Comparison Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/comparisonops.html): `IS NULL`, `IS MISSING`, `IS VALUED`.
- [Couchbase Java SDK — JSON Modelling](https://docs.couchbase.com/java-sdk/current/howtos/json.html): SDK serializer, `JsonObject`, and JSON mapping.
- [Couchbase Eventing — JSON Number Precision](https://docs.couchbase.com/server/current/eventing/eventing-Terminologies.html): exact integer limits in JavaScript/V8 environments.

> **Remember:** Choose Java types by data semantics and bounds; define the JSON contract independently of Java types; test round-trips with the exact versions of Spring Data, SDK, and clients used in your system.
