# Verifying Data Representations to Avoid Wrong Comparisons or Sorting

A Cypher query can be syntactically valid yet still return wrong results if data is stored with the wrong type. For example, ages stored as strings cause numeric comparisons to mismatch; dates stored in multiple formats cause sorting to deviate from chronological order; prices using floating-point numbers can introduce rounding errors. These bugs are often hard to spot because the data still renders normally in the UI.

When working with Spring Data Neo4j, check both the property types in Neo4j and the Java types passed into repositories. This lesson shows how to inspect data representations, identify incorrect comparison and sorting cases, normalize legacy data, and choose appropriate Java types.

## 1. Data Types Directly Affect Queries

Neo4j stores properties using supported data types such as strings, integers, floats, booleans, temporal types, spatial points, and lists of compatible property values. Nodes and relationships can hold different property types, yet a specific property still needs a consistent representation aligned with business semantics.

For example, the following two nodes look nearly identical when displayed:

```cypher
CREATE (:Person {name: 'An', age: 18})
CREATE (:Person {name: 'Bình', age: '18'})
```

The first node has `age` as an integer (`INTEGER`), while the second node has `age` as a string (`STRING`). Therefore, the numeric predicate:

```cypher
MATCH (p:Person)
WHERE p.age >= 18
RETURN p.name, p.age
```

does not mean Neo4j will automatically convert every digit-containing string into an integer. Comparisons must use values of the same type and semantics. Do not rely on implicit casting or cross-type comparison ordering to express business rules.

A useful convention is defining canonical types right when designing the model: age as an integer, money as an integer in minor units or a decimal representation with clear rules, birth date as `DATE`, transaction creation instant as `DATETIME`, and activation flag as boolean.

## 2. Inspecting Property Types in Neo4j

When inconsistent data is suspected, inspect actual types before modifying queries. In Neo4j versions supporting the `valueType()` function, you can view an expression's type:

```cypher
MATCH (p:Person)
WHERE p.age IS NOT NULL
RETURN p.name AS name,
       p.age AS age,
       valueType(p.age) AS ageType
ORDER BY name
```

`valueType(p.age)` returns a type description for the value, such as `INTEGER NOT NULL` or `STRING NOT NULL`. You can summarize node counts by type:

```cypher
MATCH (p:Person)
RETURN CASE
         WHEN p.age IS NULL THEN 'MISSING'
         ELSE valueType(p.age)
       END AS ageType,
       count(*) AS total
ORDER BY total DESC
```

In Neo4j, a missing property reads as `null`; assigning `null` to a property also removes it from the node or relationship. Thus, the `MISSING` label in the query above covers cases where the property is absent on the node.

If your Neo4j version does not support `valueType()`, you can inspect data by returning properties directly in Neo4j Browser or using an appropriate administration tool. Regardless of the method, identify both the data types and outlier values before choosing a conversion approach.

### Checking Missing Data and Anomalous Values

```cypher
MATCH (p:Person)
WHERE p.age IS NULL
RETURN p.name AS name
```

This query finds nodes missing the `age` property. For numeric-string data, you can find values that cannot be parsed into integers:

```cypher
MATCH (p:Person)
WHERE p.age IS NOT NULL
  AND toIntegerOrNull(p.age) IS NULL
RETURN p.name AS name, p.age AS invalidAge
```

Do not run bulk conversions before inspecting invalid values. They may contain empty strings, symbols, measurement units, or data-entry mistakes requiring specific handling rules.

## 3. Strings and Numbers: Avoiding Lexicographical Comparisons or Sorting

A common mistake is storing numbers as strings. String comparison and sorting usually follow lexicographical order—comparing character by character—rather than numeric value.

Example:

```cypher
CREATE (:Product {sku: 'P-1', stockText: '3'})
CREATE (:Product {sku: 'P-2', stockText: '20'})
CREATE (:Product {sku: 'P-3', stockText: '100'})

MATCH (p:Product)
RETURN p.sku AS sku, p.stockText AS stock
ORDER BY p.stockText ASC
```

The string-sorted result can be `100`, `20`, `3`, instead of the intended numeric order `3`, `20`, `100`.

If the data has been verified as valid numeric strings, you can cast inside the query for verification or temporary handling:

```cypher
MATCH (p:Product)
WHERE toIntegerOrNull(p.stockText) IS NOT NULL
RETURN p.sku AS sku,
       toIntegerOrNull(p.stockText) AS stock
ORDER BY stock ASC
```

This is a query-time conversion workaround. For data frequently used for filtering, comparison, or sorting, normalize the property to a numeric type directly in the database. Calling conversion functions on every row can also prevent the query from leveraging an index on the original property.

### Normalizing Numeric String Data

First, list invalid values:

```cypher
MATCH (p:Product)
WHERE p.stockText IS NOT NULL
  AND toIntegerOrNull(p.stockText) IS NULL
RETURN p.sku AS sku, p.stockText AS invalidStock
```

After handling or excluding anomalous cases, write the normalized value to a new numeric property:

```cypher
MATCH (p:Product)
WHERE p.stockText IS NOT NULL
WITH p, toIntegerOrNull(p.stockText) AS parsedStock
WHERE parsedStock IS NOT NULL
SET p.stock = parsedStock
RETURN count(p) AS convertedCount
```

This example retains `stockText` for reconciliation. Only after verifying converted counts and confirming the application reads the new property should the team decide whether to drop the old property. Do not delete source data in the very first conversion step.

## 4. Temporal Types: Storing Dates and Instants with Temporal Types

Dates and instants have distinct meanings. Neo4j supports temporal types such as:

| Cypher Type | Meaning | Representation Example |
|---|---|---|
| `DATE` | Calendar date, without time | `date('2026-11-26')` |
| `LOCAL TIME` | Time of day, without time zone | `localtime('09:30:00')` |
| `TIME` | Time of day with timezone offset | `time('09:30:00+07:00')` |
| `LOCAL DATETIME` | Date and time, without time zone | `localdatetime('2026-11-26T09:30:00')` |
| `DATETIME` | Date and time with time zone info | `datetime('2026-11-26T09:30:00+07:00')` |
| `DURATION` | Time duration | `duration('P2DT3H')` |

If dates are stored as strings in multiple formats such as `26/11/2026`, `2026-11-26`, and `11-26-2026`, string comparisons or sorting will not reflect chronological order. Choose a temporal type based on business semantics.

Example querying orders within a date range:

```cypher
MATCH (o:Order)
WHERE o.createdDate >= date($fromDate)
  AND o.createdDate < date($toDate)
RETURN o.orderNumber AS orderNumber,
       o.createdDate AS createdDate
ORDER BY createdDate ASC
```

If parameters are already passed as `LocalDate` through the Java Driver, you can compare directly against `$fromDate` and `$toDate` without calling `date()` in Cypher. The key point is that both the property and parameter represent the same date type.

### Choosing Types by Temporal Semantics

- Birth dates, effective dates, or accounting dates generally fit `DATE`.
- Daily opening hours can fit `LOCAL TIME` when not tied to a specific time zone.
- Order creation, payment, or event timestamps require a time zone/offset; typically use `DATETIME`.
- `LOCAL DATETIME` is only appropriate when business logic truly does not need to anchor the instant to a time zone, such as a local appointment whose location is not yet determined.

Do not use `LocalDateTime` for a global timestamp if the system needs to compare events across multiple time zones. Conversely, do not attach an artificial offset to a calendar date that inherently has no time component.

ISO 8601 strings can be readable and useful for data exchange, yet storing strings is still storing `STRING`. In particular, timestamp strings with different offsets should not be sorted lexicographically to infer chronological order. Using temporal types allows Neo4j to compare with temporal semantics.

## 5. Booleans, Enums, and Categorical Values

An on/off flag should be stored as a boolean:

```cypher
CREATE (:Account {accountId: 'A-01', active: true})
```

Query:

```cypher
MATCH (a:Account)
WHERE a.active = true
RETURN a.accountId AS accountId
```

Avoid storing the same field sometimes as boolean `true`, sometimes as the string `'true'`, or arbitrary values like `'yes'`, `'Y'`, `'1'`. If legacy data has multiple representations, normalize them into a single boolean convention.

For statuses or enums, store stable string codes such as `PENDING`, `PAID`, `CANCELLED`. Do not store ordinals that depend on enum declaration order in Java code, because adding or reordering enum constants can alter the meaning of existing data.

If Vietnamese UI labels are needed, separate the status code from the UI label. For example, `PAID` is a stable storage code, whereas `Đã thanh toán` is display content that can vary by language.

## 6. Numeric Types and Precision of Monetary Data

Neo4j has integer and floating-point types. Floating-point numbers use binary floating-point representation, so some decimal calculations can incur rounding errors. For money, do not default to `FLOAT` for summing and reconciling amounts that require decimal precision.

A common approach is storing monetary amounts as integers in the smallest currency unit. For example, 125,000 VND is stored as `125000` when the minor unit is 1 VND; for currencies with cents, store 12.34 units as `1234` cents. Store the currency code as well if the system supports multiple currencies:

```cypher
CREATE (:Payment {
    paymentId: 'PAY-001',
    amountMinor: 125000,
    currency: 'VND'
})
```

Do not directly add amounts of different currencies. Before aggregating, convert them according to defined exchange rates and rounding rules.

In Java, `long` fits minor-unit integers if value bounds are controlled. If business logic requires exact decimal numbers, consider storing canonical decimal strings with an explicit converter or another representation model; thoroughly test bidirectional conversion and ensure values never pass through `double` and lose precision.

## 7. Checking Java Types When Mapping with Spring Data Neo4j

Spring Data Neo4j uses entity metadata and the Spring Data/Neo4j Java Driver conversion mechanism to map properties between Neo4j and Java. Java types should reflect the property's data type and business semantics.

Entity example:

```java
import java.time.LocalDate;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    @Id
    private String personId;

    private String name;

    private Integer age;

    private LocalDate birthDate;

    private Boolean active;

    private List<String> tags;
}
```

In this example:

- `String` maps string data such as `name` and `personId`.
- `Integer` fits age if values fall within the type's range; use `Long` if a larger integer range is needed.
- `LocalDate` represents a calendar date, matching a Neo4j `DATE` property.
- `Boolean` represents a toggle flag; use the `Boolean` wrapper if you need to distinguish `null` from `false`.
- `List<String>` fits a list of string tags stored as a list property.

Neo4j properties are not arbitrary JSON. Nested structures such as maps or lists of lists cannot be stored arbitrarily as a single node property; model complex data as nodes/relationships or convert intentionally.

When writing repositories, parameter types must also match:

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)
        WHERE p.age >= $minAge
          AND p.birthDate >= $fromDate
        RETURN p
        ORDER BY p.age ASC
        """)
    List<Person> findAdultsFromDate(
        @Param("minAge") Integer minAge,
        @Param("fromDate") LocalDate fromDate
    );
}
```

`minAge` is an integer and `fromDate` is a date. Avoid declaring `minAge` as `String` merely because initial HTTP input arrives as text; parse and validate at the application boundary and pass proper Java types to the repository.

## 8. Null, Missing Properties, and Default Values

In Neo4j, `null` typically indicates that a property has no value. Assigning `null` to a property removes it from the node or relationship. Therefore, `p.age IS NULL` can be used to find nodes without an age.

```cypher
MATCH (p:Person)
WHERE p.age IS NULL
RETURN p.personId AS personId
```

Do not automatically replace every missing value with `0`, `false`, or an empty string if those values carry a different business meaning from "unknown". For example, age 0 is not equivalent to missing age data; `active = false` differs from an undetermined state.

`coalesce()` returns the first non-`null` value:

```cypher
MATCH (p:Person)
RETURN p.personId AS personId,
       coalesce(p.nickname, p.name, 'Unnamed') AS displayName
```

Only use default values when explicitly specified by business rules. If a report needs to distinguish missing data, return a separate missing status instead of masking it with `coalesce()`.

In Java, wrappers like `Integer`, `Long`, and `Boolean` can represent `null`; primitives like `int` and `boolean` cannot. When a property may be missing, use wrappers or explicit default rules at the application layer.

## 9. Sorting with Proper Types and Checking Execution Plans

`ORDER BY` sorts by expression value. For meaningful results, expressions must have the right type and data must be consistent.

Integer sorting example:

```cypher
MATCH (p:Person)
WHERE p.age IS NOT NULL
RETURN p.name AS name, p.age AS age
ORDER BY age ASC
```

Date sorting example:

```cypher
MATCH (o:Order)
WHERE o.createdAt IS NOT NULL
RETURN o.orderNumber AS orderNumber,
       o.createdAt AS createdAt
ORDER BY createdAt DESC
```

If you want case-insensitive name sorting, you can use a normalized expression:

```cypher
MATCH (p:Person)
RETURN p.name AS name
ORDER BY toLower(name) ASC
```

`toLower()` only changes case comparison; it does not handle all locale-specific collation or diacritic rules. For complex locale sorting requirements, define collation rules at the application layer or design an appropriate sort key.

When queries are slow, inspect the plan with `EXPLAIN` and measure execution with `PROFILE`. Expressions like `toInteger(p.ageText)` or `date(p.createdAtText)` can reduce the ability to use indexes on the original property. If a field is frequently filtered or sorted, store it in its canonical type from the start, create an appropriate index, and inspect execution plans on realistic data.

## 10. Safe Data Normalization Workflow

When discovering a property with mixed types or formats, do not update all data at once immediately. Follow a structured sequence:

1. **Audit current state:** use `valueType()`, query missing values, and inspect anomalous data samples.
2. **Define the canonical type:** align on the Neo4j type, Java type, and business rules.
3. **Catalog exceptions:** find empty strings, invalid characters, out-of-range values, or unparseable dates.
4. **Choose conversion strategy:** convert in the application for new writes, or run a controlled migration for legacy data.
5. **Write to a new property if needed:** keep source data for reconciliation before removing it.
6. **Verify counts and values:** compare record counts before/after, inspect samples, and test boundary cases.
7. **Switch the application to the canonical property:** update entities, repositories, DTOs, and indexes.
8. **Monitor after rollout:** verify new data continues adhering to the convention.

At the write layer, validate data before calling repositories. For instance, parse age into `Integer`, parse dates into `LocalDate`, reject invalid values, and never write unnormalized strings into canonical properties. That way, errors are caught at the source instead of being patched in every read query.

## 11. Quick Diagnostic Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `WHERE age >= 18` misses nodes with `age: '18'` | Property is currently `STRING` | Check with `valueType()`, migrate to numeric type, and standardize write paths. |
| `ORDER BY stock` gives `100, 20, 3` order | Lexicographical string sorting | Store `stock` as integer; cast in queries only as a temporary measure. |
| Date filtering returns wrong range | Dates stored as strings or mixed temporal types | Consistently use `DATE`/`DATETIME` and matching temporal parameters. |
| Booleans fail to match conditions | Data mixes `true`, `'true'`, `'Y'`, `'1'` | Normalize to boolean and standardize input parsing. |
| Monetary totals have small discrepancies | Using floats for values needing exact precision | Use minor-unit integers or controlled decimal rules. |
| Some nodes are missing from reports | Missing property or filtered out by predicate | Check `IS NULL` and distinguish missing data from default values. |
| Queries slow down after adding type casts | Conversion functions execute on properties for every row | Normalize the property, create indexes, and verify with `EXPLAIN`/`PROFILE`. |

## 12. Key Takeaways

Accurate comparison and sorting begin with storing the right types. Numeric strings are not equivalent to integers; date strings are not equivalent to `DATE` or `DATETIME`; booleans should not be mixed with toggle strings. Missing data must also be distinguished from zero, `false`, or empty strings.

With Spring Data Neo4j, keep Java types and property types consistent, pass properly typed parameters into repositories, audit existing data before migration, and use `EXPLAIN`/`PROFILE` when optimizing. Normalizing on the write path makes Cypher queries simpler, results more predictable, and gives indexes the chance to work effectively.
