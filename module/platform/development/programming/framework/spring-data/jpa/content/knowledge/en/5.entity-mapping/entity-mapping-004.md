# @Column, nullability, length, precision, and scale

In Spring Data JPA, repositories work with entities, while the JPA provider uses mapping metadata to translate entity state into SQL statements. `@Column` describes the column corresponding to a persistent attribute: column name, whether it accepts `NULL`, length, or decimal limits.

This metadata needs to be consistent with business rules and the actual schema. A correct annotation in Java does not automatically alter every existing table, nor does it automatically validate every value the moment a setter is called.

This lesson explains four commonly used attributes—`nullable`, `length`, `precision`, and `scale`—while distinguishing them from Bean Validation and database constraints. Examples use the `jakarta.persistence` package of the Jakarta Persistence generation; specific DDL snippets are explicitly noted as PostgreSQL.

## 1. @Column sits at the mapping layer

Example:

```java
@Column(name = "display_name", nullable = false, length = 200)
private String displayName;
```

Metadata described:

- The Java attribute is `displayName`.
- The storage column is `display_name`.
- The column is described as not accepting `NULL`.
- The string column length is declared as `200`.

`@Column` is placed on a field or property depending on the entity's access strategy. If `@Id` is placed on a field and there is no other access configuration, keep mapping metadata on fields under the same strategy rather than mixing it arbitrarily onto getters.

Some common defaults to know:

| Attribute | Common default in JPA API | Meaning |
|---|---|---|
| `name` | Empty string | Uses default naming rules/naming strategy |
| `nullable` | `true` | Metadata allows a nullable column |
| `length` | `255` | Default length for column types to which this attribute applies |
| `precision` | `0` | Left to the provider to determine when not explicitly declared |
| `scale` | `0` | Should not be relied upon as an implicit contract for money without checking DDL |

`precision=0` does not mean only numbers with zero digits can be stored. When a stable decimal schema is needed, declare precision and scale explicitly and inspect the schema. Applicability and default values are described in the `Column` API. [Jakarta Persistence Column](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/column)

Spring Data JPA does not replace the meaning of these annotations with a separate set of rules. Repositories still rely on the JPA provider and database to perform persistence.

## 2. Distinguish three layers of constraints

| Layer | Example | Primary purpose |
|---|---|---|
| JPA mapping | `@Column(nullable=false, length=200)` | Describes mapping and schema metadata |
| Java-side validation | `@NotBlank`, `@Size`, `@Digits` | Detects invalid data when validation is executed |
| Database constraint | `NOT NULL`, `varchar(200)`, `numeric(12,2)`, `CHECK` | Protects real data from every write path |

The three layers complement one another:

```text
Dữ liệu vào ứng dụng
  → kiểm tra hợp đồng đầu vào và nghiệp vụ
  → entity cùng metadata mapping
  → provider gửi SQL
  → database áp dụng kiểu cột và constraint
```

Bean Validation must be triggered at an appropriate boundary, such as a DTO via `@Valid`, method validation, or persistence-integrated validation when supported and configured by the provider. Merely attaching annotations does not mean every field assignment invokes the validator.

The database still needs constraints because data can arrive from migrations, admin tools, batch jobs, or other applications that do not go through this service's validator.

Some providers can use validation annotations to assist DDL generation. That is not a reason to skip inspecting the actual schema and migrations.

## 3. Nullability: NULL differs from empty and from default values

### 3.1. nullable=false describes a column that rejects NULL

```java
@Column(name = "sku", nullable = false, length = 40)
private String sku;
```

If the corresponding schema is created, the `sku` column has `NOT NULL`. But in memory, Java can still hold an object with `sku == null` before validation or persistence detects the problem.

Do not expect this declaration to throw an exception immediately upon executing:

```java
product.setSku(null);
```

The timing and type of error depend on the layers involved: validation, provider checks, SQL execution, or commit. With different ID generation strategies and flush timing, SQL may also be sent earlier than expected.

### 3.2. NOT NULL does not fully express a required string

In many databases, `""` and `"   "` are non-null strings. They can pass `NOT NULL` even if business rules reject them. Exact empty-string behavior must be checked against the database in use.

For a required code, you can combine:

```java
@NotBlank
@Size(max = 40)
@Column(name = "sku", nullable = false, length = 40)
private String sku;
```

`@NotBlank` expresses the requirement for content that is not only whitespace. `@Size` limits size at the validation layer. The mapping preserves the corresponding column metadata.

If the non-empty rule also needs protection at the database level, add an appropriate constraint in the migration. `NOT NULL` alone does not replace that rule.

### 3.3. Wrapper and primitive types

```java
private Integer reservedQuantity; // Có thể biểu diễn chưa biết bằng null.
private int availableQuantity;    // Không biểu diễn null trong Java.
```

Using a primitive does not automatically fix an existing nullable column in the database. Conversely, a `NOT NULL` column does not automatically supply a valid value for a null wrapper in the entity.

Choose null according to business meaning: "unknown" is different from the number `0`. Do not replace null with zero just to avoid persistence errors if the two states have different meanings.

## 4. length: limit of a string column

Example:

```java
@Column(name = "description", length = 1000)
private String description;
```

`length` describes the length for a column type to which a length parameter applies. It is not an in-memory string validation annotation, does not truncate strings before saving, and does not limit the number of digits of a `BigDecimal`.

To validate on the Java side:

```java
@Size(max = 1000)
@Column(name = "description", length = 1000)
private String description;
```

`@Size` normally allows null; that fits if description is optional. If the attribute is required, add the corresponding null/content rules.

Do not assume `length=1000` always generates the exact same SQL type name across all dialects. The provider, Java type, and database determine the specific column type. When large data without a similar bound is needed, choose an appropriate mapping strategy rather than picking a huge number without understanding DDL and storage characteristics.

### Characters do not always equal bytes

In PostgreSQL, `varchar(n)` limits by number of characters, not bytes. Overflow behavior also has exceptions related to spaces or explicit casts, so check actual write behavior. [PostgreSQL character types](https://www.postgresql.org/docs/16/datatype-character.html)

On the Java side, `String.length()` counts UTF-16 code units. Some characters such as emojis can occupy two of those units, while a database's character counting may differ. Therefore, do not assume `@Size(max=n)` and a `varchar(n)` column have identical semantics for every Unicode input.

If the product has a requirement for "200 user-visible characters," explicitly define whether code units, code points, or grapheme clusters are being counted, then validate according to that contract. Mapping annotations do not automatically solve language and Unicode normalization issues.

## 5. Precision and scale of decimal numbers

For a typical decimal column with `0 <= scale <= precision`:

```text
precision = tổng số chữ số tối đa
scale     = số chữ số ở phần thập phân
phần nguyên tối đa = precision - scale
```

Example:

```java
@Column(name = "unit_price", precision = 12, scale = 2)
private BigDecimal unitPrice;
```

A typical `numeric(12,2)` schema allows:

- `12` total digits.
- `2` digits after the decimal point.
- At most `10` digits before the decimal point.

The minus sign and decimal point are not counted as digits in this interpretation. The typical finite range is `-9999999999.99` to `9999999999.99`, before applying additional business constraints.

| Illustrative column type | Integer digits | In-range example |
|---|---:|---|
| `numeric(8,2)` | 6 | `123456.78` |
| `numeric(12,2)` | 10 | `9999999999.99` |
| `numeric(10,4)` | 6 | `123456.7890` |
| `numeric(6,0)` | 6 | `123456` |

Do not interpret `precision=12, scale=2` as "12 integer digits plus two decimal digits." That misunderstanding inflates the value range by a factor of one hundred.

Databases may support negative scale or scale larger than precision via proprietary extensions. This lesson uses the standard range to keep mappings understandable and portable; do not infer that every extension of one database has portable meaning through JPA.

## 6. Use BigDecimal for values requiring decimal accuracy

Example value creation:

```java
BigDecimal price = new BigDecimal("19.90");
```

Avoid using:

```java
BigDecimal price = new BigDecimal(0.1);
```

In the second example, the `double` input is already a binary approximation; the constructor does not recover the original decimal intent. When data comes from text/API, parse according to a defined format rather than converting needlessly through `double`.

`precision` and `scale` on `@Column` are for appropriate exact numeric types. Putting those two attributes on a `double` field does not turn binary arithmetic into exact decimal arithmetic.

Also distinguish:

- The scale of a `BigDecimal` object in Java.
- The declared scale of the database column.
- The number of digits displayed in the UI.

These three are related but not identical. Formatting two digits for display does not prove data was stored with exactly two digits; nor does a two-digit column replace a rounding policy during calculations.

## 7. Declare validation matching the column range

For `numeric(12,2)` and a non-negative price:

```java
@NotNull
@Digits(integer = 10, fraction = 2)
@DecimalMin("0.00")
@Column(name = "unit_price", nullable = false, precision = 12, scale = 2)
private BigDecimal unitPrice;
```

The rules have distinct roles:

| Declaration | What is expressed |
|---|---|
| `@NotNull` | Price must be provided |
| `@Digits(integer=10, fraction=2)` | At most 10 integer digits and 2 fractional digits for validation |
| `@DecimalMin("0.00")` | Rejects negative numbers |
| `nullable=false` | Non-nullable column metadata |
| `precision=12, scale=2` | Decimal column type metadata |

`@Digits` does not round automatically and allows null per the constraint contract; hence `@NotNull` is needed if the price is required. [Jakarta Validation Digits API](https://jakarta.ee/specifications/bean-validation/3.1/apidocs/jakarta/validation/constraints/digits)

Do not use `@Digits(integer=12, fraction=2)` for a `numeric(12,2)` column and assume the two layers match. That rule allows integers longer than the column capacity in the example.

Bean Validation requires an appropriate dependency/implementation. In a Spring Boot project, `spring-boot-starter-validation` is typically added if these constraints and the corresponding validation mechanism are needed; having Spring Data JPA alone is not a reason to assume every input boundary is validated.

## 8. Complete entity example

```java
package com.example.catalog;

import java.math.BigDecimal;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

@Entity
@Table(name = "product")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotBlank
    @Size(max = 40)
    @Column(name = "sku", nullable = false, length = 40)
    private String sku;

    @NotBlank
    @Size(max = 200)
    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    @Size(max = 1000)
    @Column(name = "description", length = 1000)
    private String description;

    @NotNull
    @Digits(integer = 10, fraction = 2)
    @DecimalMin("0.00")
    @Column(name = "unit_price", nullable = false, precision = 12, scale = 2)
    private BigDecimal unitPrice;

    protected Product() {
    }

    public Product(String sku, String displayName,
                   String description, BigDecimal unitPrice) {
        this.sku = sku;
        this.displayName = displayName;
        this.description = description;
        this.unitPrice = unitPrice;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getDescription() {
        return description;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
```

The entity uses field access, has a no-arg constructor for the provider, and uses explicit column names. The business constructor here only assigns fields and does not automatically invoke Bean Validation. If you want objects to always be valid upon creation, add checks in a factory/constructor per domain design rather than expecting annotations to run automatically.

The Spring Data JPA repository does not need to repeat length or precision:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository extends JpaRepository<Product, Long> {
}
```

The repository does not truncate strings or automatically round prices simply by extending `JpaRepository`.

## 9. Actual DDL is part of the contract

A corresponding PostgreSQL migration might be:

```sql
create table product (
    id bigint generated by default as identity primary key,
    sku varchar(40) not null,
    display_name varchar(200) not null,
    description varchar(1000),
    unit_price numeric(12, 2) not null,
    constraint ck_product_unit_price_nonnegative check (unit_price >= 0)
);
```

This DDL includes a non-negative check corresponding to part of the business rules. It does not yet have a non-blank rule for sku/name; if that rule must be protected for all write paths, add a check matching the database's string semantics.

This is illustrative PostgreSQL DDL, not a guarantee that the provider will generate the exact same statement on every database.

A clear workflow:

```text
Quy tắc nghiệp vụ
  → mapping entity và validation
  → migration schema
  → kiểm tra metadata và hành vi ghi/đọc
```

Changing `length` from `100` to `200` in Java does not prove an existing `varchar(100)` column has been widened. If the schema is managed by migrations, a corresponding migration is required.

You can use:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
```

This is a startup check layer in an appropriate Hibernate configuration. Do not treat it as proof that every detail of nullability, length, and precision has been verified across every dialect. You still need to cross-check the schema and important boundary cases.

Do not use `columnDefinition` simply to replace all standard attributes. The SQL fragment there is dialect-dependent; if the schema is managed by migrations, it also does not automatically alter existing columns.

## 10. Rounding and range overflow are two different problems

With PostgreSQL `numeric(p,s)`, data with more fractional digits than scale is rounded to the scale first, then checked for integer-part range. Therefore, "exceeding scale" does not always mean the database rejects immediately. [PostgreSQL numeric types](https://www.postgresql.org/docs/16/datatype-numeric.html)

SQL examples in a PostgreSQL test environment:

```sql
select cast(12.345 as numeric(12, 2));
-- 12.35
```

Meanwhile:

```sql
select cast(10000000000.00 as numeric(12, 2));
-- Vượt miền phần nguyên cho numeric(12,2).
```

A boundary-adjacent value such as `9999999999.995` can even be pushed into a longer integer part after rounding. Testing only obviously huge values while skipping rounding boundaries misses an important case.

Do not apply PostgreSQL's rounding conclusions to all databases, SQL modes, and drivers. Choose the target database and verify the write path the application actually uses.

If the business does not accept losing digits, you can check beforehand:

```java
BigDecimal exactAtTwoDecimals =
        input.setScale(2, java.math.RoundingMode.UNNECESSARY);
```

`UNNECESSARY` requires the scale change to lose no value. A number with extra trailing zeros can have its scale reduced exactly; a number like `12.345` cannot be reduced to two digits without rounding and will throw `ArithmeticException`.

If the business allows rounding, choose an explicit mode such as `HALF_UP` or `HALF_EVEN` per contract. Do not accidentally let the database become the place deciding rounding rules for every calculation.

After rounding/normalizing, still re-check the total-digit range. Changing scale does not make an overly large value fit into the column.

## 11. Comparing BigDecimal when reading back

Two objects:

```java
BigDecimal a = new BigDecimal("19.9");
BigDecimal b = new BigDecimal("19.90");
```

Have the same numeric value but not the same scale. `BigDecimal.equals` considers scale as well, whereas `compareTo` compares numeric value.

When a round-trip test needs to check a monetary value, you can use a numeric comparison assertion:

```java
assertThat(reloaded.getUnitPrice())
        .isEqualByComparingTo(new BigDecimal("19.90"));
```

If the Java scale itself after reading is also part of the contract, check `scale()` separately. Do not conflate two requirements into one assertion without understanding what representation the driver/provider returns.

Do not call `stripTrailingZeros()` and expect it to preserve a two-digit display scale. Normalization for comparison, storage, and display formatting should each have their own purpose.

## 12. Verifying schema and boundary values

### 12.1. Read actual metadata

PostgreSQL example:

```sql
select column_name,
       is_nullable,
       data_type,
       character_maximum_length,
       numeric_precision,
       numeric_scale
from information_schema.columns
where table_schema = 'public'
  and table_name = 'product'
order by ordinal_position;
```

Compare important columns against the migration and entity. The schema name in the example must be replaced with the actual schema of the test environment.

### 12.2. Test at the right boundaries

| Situation | Layer to test | Expectation per sample contract |
|---|---|---|
| `sku=null` | Validation and database | Rejected |
| `sku="   "` | Validation; DB if corresponding check exists | Rejected at layers having the non-blank rule |
| SKU exactly 40 ASCII characters | Mapping/DB | Stored and read back |
| SKU 41 non-whitespace characters | Validation and DB | Rejected by length limit |
| Description null | Mapping/DB | Allowed |
| Price `9999999999.99` | Validation/DB | Within range and non-negative |
| Price `10000000000.00` | Validation/DB | Exceeds integer-part range |
| Price `12.345` | Validation and rounding rule | Invalid per `@Digits`; direct SQL path needs separate expectation |
| Negative price | Validation/DB check | Rejected |
| String with emojis/combining characters | Unicode contract and target DB | Per the defined counting rule |

Do not try to use a repository test alone to prove all database constraints if Bean Validation blocks the data before SQL runs. To test the real DB, you can use direct JDBC/SQL in the test environment along with the corresponding migration.

Conversely, direct SQL does not verify `@NotBlank` or Java-side validation logic.

## 13. Round-trip testing through the persistence context

A test skeleton with the target database configured and schema created by migration:

```java
import java.math.BigDecimal;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class ProductColumnMappingTest {
    @Autowired
    EntityManager entityManager;

    @Test
    void storesAndReloadsDecimalAndNullableDescription() {
        Product product = new Product(
                "SKU-001", "Bàn phím", null, new BigDecimal("19.90"));

        entityManager.persist(product);
        entityManager.flush();
        Long id = product.getId();
        entityManager.clear();

        Product reloaded = entityManager.find(Product.class, id);
        assertThat(reloaded.getDescription()).isNull();
        assertThat(reloaded.getUnitPrice())
                .isEqualByComparingTo(new BigDecimal("19.90"));
    }
}
```

`Replace.NONE` does not automatically start PostgreSQL. The project must provide the test datasource, such as via a managed container and the right database migration. If it still runs on H2, the result does not prove PostgreSQL numeric/varchar behavior.

`flush()` forces data synchronization in the context at the checkpoint. `clear()` prevents `find` from simply returning the same object sitting in the first-level cache, helping the test actually read back from the database.

Some ID strategies can make INSERT run early, so do not assume every error appears only at `flush`. When testing constraint errors, catch the error at the boundary that actually emits SQL and do not continue using a failed transaction as if it were still normal.

## 14. Changing constraints on existing data

Changes require evaluating existing data:

- Converting nullable to `NOT NULL`: find and handle null rows first.
- Reducing length: check strings exceeding the new limit, including Unicode counting.
- Reducing scale: determine whether precision is lost or rounding is needed.
- Reducing precision: check range overflow, especially after rounding.
- Widening range: evaluate column alteration cost and compatibility with running application versions.

Example PostgreSQL inspection step before making description required:

```sql
select count(*)
from product
where description is null;
```

Do not arbitrarily pick an empty string as filler data just to make the migration pass if it has no business meaning. You may need intentional backfill, phased rollout, and updating input contracts before tightening constraints.

When multiple applications write to the same table, changing an entity in one service does not update the behavior of the remaining writers. Database constraints and compatibility plans are a necessary part of schema changes.

## 15. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `nullable=false` validates every assignment | Invalid objects still exist in memory | Validate at business/validation boundaries and keep DB constraints |
| `NOT NULL` means non-empty | Blank strings still slip through | Add appropriate content rules |
| Using `length` to limit BigDecimal | Numeric schema lacks intended range | Use precision/scale for exact numeric |
| Precision is the number of integer digits | Column is smaller than intended business range | Compute `precision - scale` in normal range |
| `@Digits(integer=p,fraction=s)` matches `numeric(p,s)` | Validation allows an integer part that is too long | Use integer limit `p-s` |
| Database surely rejects every number with excess scale | Data is rounded unintentionally | Set clear validation/rounding policy and test target DB |
| Changing annotations automatically fixes existing schema | Mapping and actual column diverge | Write migrations and check metadata |
| Using double for exact monetary amounts | Binary approximation makes results hard to control | Use BigDecimal and appropriate decimal inputs |
| Test only re-reads a still-managed entity | Has not tested real round-trip | Flush, clear, then reload |
| Testing DB constraint but validator blocks first | Does not prove the constraint exists | Add JDBC/SQL tests at the database layer |

## 16. Practice exercise

Build the product entity following the example and carry out:

1. Write the mapping for a 40-character SKU, 200-character name, optional description, and non-negative `numeric(12,2)` price.
2. Add corresponding validation and indicate which rules lack an equivalent DB constraint.
3. Create the migration on the target database and verify metadata with a schema query.
4. Save/reload a valid record after clearing the persistence context.
5. Test null, exact-length/over-length strings, boundary-adjacent prices, and over-scale prices.
6. Run the validation path and direct SQL path separately to see what each layer protects.
7. Try a value requiring rounding and record the desired policy before inspecting DB results.
8. Propose steps needed if you must shrink length or convert a nullable column to required.

Record results by Java type, annotation, actual DDL, input value, and the layer that detected the error. Do not just write "save failed" while omitting the cause and SQL execution timing.

## 17. Completion criteria

After this lesson, you should be able to:

- Read the roles and defaults of the `@Column` attributes in use correctly.
- Distinguish mapping metadata, Java validation, and database constraints.
- Choose nullability based on data meaning, without confusing null with blank or zero.
- Set length according to string requirements and check Unicode/database specifics.
- Calculate precision/scale ranges accurately and use BigDecimal according to a decimal policy.
- Control rounding, boundary values, and post-rounding overflow cases.
- Keep entities, validation, and migrations consistent with appropriate schema/round-trip checks.

A good mapping expresses the exact data domain that the business accepts and the actual schema can hold. `@Column` is an important descriptive part of that contract; correctness also requires input validation rules and database constraints designed, implemented, and verified together.
