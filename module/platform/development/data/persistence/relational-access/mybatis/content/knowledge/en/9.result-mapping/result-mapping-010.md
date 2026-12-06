# Mapping Exact Numbers, Temporal Types, and Binary Data

A monetary value converted into an approximate floating-point number, a timestamp losing its offset, or a binary file converted through a string with the wrong encoding can corrupt data even when the SQL statement executes without error.

In the **Result Mapping** chapter of MYBATIS, these three data groups require an explicit contract across SQL types, JDBC types, and Java types. MyBatis helps the application write SQL explicitly and map parameters and results to objects; `TypeHandler` is the component that handles reading, writing, and converting types at the JDBC boundary.

This lesson uses PostgreSQL along with a JDBC driver supporting the presented `java.time` types. Examples focus on `BigDecimal`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, and `byte[]`. When switching database engines or drivers, re-verify SQL types, JDBC types, and conversion support instead of keeping every configuration unchanged solely because names look similar.

## 1. A Multi-Layered Data Contract

You can view mapping in two directions:

```text
Write:
Java value → TypeHandler → JDBC parameter → SQL column

Read:
SQL column → JDBC value → TypeHandler → Java property
```

You also need to identify the **domain meaning** of the value:

- Is a number exact money or an approximate measurement?
- Is a date an accounting date or an instant that must be compared system-wide?
- Is a byte sequence file content or text needing character encoding?

Matching property names to column names only tells MyBatis where to assign the value. It does not answer those questions.

For example, `created_at AS createdAt` may map the name properly yet still be semantically wrong if the column holds an absolute instant while the Java property drops necessary offset information.

## 2. Exact Decimals: `NUMERIC`/`DECIMAL` and `BigDecimal`

### 2.1. Precision and scale

A column:

```sql
amount NUMERIC(19, 4)
```

has:

- `precision = 19`: maximum total number of digits.
- `scale = 4`: number of digits after the decimal point.
- Up to 15 digits in the integer part under the standard range of this declaration.

The value `1234.5678` fits. A value whose integer part is too large cannot be stored even if it only has four decimal places.

If the application sends more fractional digits than the column permits, the database may round or handle it per data-type rules. Do not let that silently dictate business rules.

### 2.2. Constructing `BigDecimal` from exact sources

Prefer:

```java
java.math.BigDecimal amount =
    new java.math.BigDecimal("1234.5678");
```

Avoid for monetary data already in exact decimal form:

```java
java.math.BigDecimal amount =
    new java.math.BigDecimal(0.1);
```

Here the literal `0.1` is a `double` before entering the constructor. Its binary floating-point approximation gets carried straight into `BigDecimal`.

`BigDecimal.valueOf(double)` behaves differently from the `double` constructor, yet if the data source is already a decimal string or exact decimal, keep that source rather than passing unnecessarily through `double`.

### 2.3. Define a scale policy before writing

If business logic accepts at most four decimal digits, you can normalize while forbidding rounding:

```java
java.math.BigDecimal normalized = amount.setScale(
    4, java.math.RoundingMode.UNNECESSARY
);
```

If the input has excess fractional digits that would require altering the value to reach scale `4`, this operation fails. If business rules allow rounding, explicitly select a mode such as `HALF_UP` or `HALF_EVEN` per agreed rules.

Setting scale does not expand the column's value range. With `NUMERIC(19,4)`, total digits and the integer part must still stay within bounds.

### 2.4. Compare `BigDecimal` according to intent

```java
new java.math.BigDecimal("1.0")
    .equals(new java.math.BigDecimal("1.00")); // false
```

`equals` checks scale representation as well. To test whether two values have the same numerical magnitude:

```java
boolean numericallyEqual = left.compareTo(right) == 0;
```

If scale is also part of the contract—for example, an API requiring four decimal places—check scale separately. Do not rely on a single comparison criterion for both numeric value and formatting representation.

## 3. Choosing Java Types by Temporal Meaning

| Data meaning | Illustrative SQL type | Usually appropriate Java type |
|---|---|---|
| Accounting date or birth date | `DATE` | `LocalDate` |
| Time of day, without date or time zone | `TIME WITHOUT TIME ZONE` | `LocalTime` |
| Local date-time without attached offset | `TIMESTAMP WITHOUT TIME ZONE` | `LocalDateTime` |
| An instant with PostgreSQL time zone semantics | `TIMESTAMP WITH TIME ZONE` | `OffsetDateTime` via matching JDBC support |
| An instant used in Java processing | Depends on storage design | `Instant`, with a defined mapping |

This is a semantic relationship, not a mechanical renaming rule. Read the exact SQL type semantics of the database engine in use.

### 3.1. `LocalDate` is not a UTC instant

`2026-03-20` is a calendar date. Turning it into an instant requires adding at least a time of day and a time zone per business rules.

Do not automatically convert an accounting date to "midnight UTC" unless business logic defines it that way. Doing so can shift the displayed date when interpreted in another time zone.

### 3.2. `LocalDateTime` carries no time zone

```java
java.time.LocalDateTime scheduledAt =
    java.time.LocalDateTime.parse("2026-03-20T09:30:00");
```

This value does not inherently mean 09:30 in Vietnam, UTC, or anywhere else. If a scheduled appointment must be interpreted with a time zone, you need an accompanying rule or `ZoneId` data.

Do not use `LocalDateTime` as proof that the application preserved an absolute point in time from the database.

### 3.3. `OffsetDateTime` and `TIMESTAMP WITH TIME ZONE`

A value:

```java
java.time.OffsetDateTime settledAt =
    java.time.OffsetDateTime.parse(
        "2026-03-20T09:30:00.123456+07:00"
    );
```

represents the same instant as:

```text
2026-03-20T02:30:00.123456Z
```

In PostgreSQL, `TIMESTAMP WITH TIME ZONE` preserves the instant; it does not store the original region time zone name like `Asia/Ho_Chi_Minh`, nor does it promise to preserve the exact offset string the user entered.

Values read through the driver may carry a normalized offset. If the goal is to verify that the instant was preserved, compare:

```java
expected.toInstant().equals(actual.toInstant());
```

If business logic needs to keep the original zone name or offset, store that data in a dedicated design. Do not infer it just because the column contains `WITH TIME ZONE`.

### 3.4. Do not assume every driver handles `Instant` identically

`Instant` is well-suited to representing points in time in Java. However, do not assume every combination of driver and SQL column directly supports every JDBC call with `Instant`.

MyBatis includes temporal handlers; usage must still align with the driver and column type. In this lesson's PostgreSQL example, `OffsetDateTime` is used for `TIMESTAMP WITH TIME ZONE`, and can be converted to `Instant` in the processing layer if needed.

## 4. Temporal Precision Also Has Limits

Java's `java.time` can represent fractional seconds down to nanoseconds. A SQL column or driver may only preserve milliseconds or microseconds.

For example:

```sql
scheduled_at TIMESTAMP(6) WITHOUT TIME ZONE
```

specifies fractional-second precision to six digits in PostgreSQL. A Java value with nine fractional digits may not survive a write–read round-trip with every nanosecond intact.

Align on:

- The precision business logic truly needs.
- Column declarations and driver capabilities.
- How to normalize or round at the data boundary.
- Comparison criteria upon reading back.

Do not use identical `toString()` output as the sole criterion. Two strings with different offsets can represent the same instant; conversely, two `LocalDateTime` values with identical digits do not prove the same instant if time zone context is absent.

The practice example below uses six fractional digits so it does not rely on an implicit rounding rule.

## 5. Binary Data: Preserve Raw Bytes

For a file or binary payload, the simplest Java representation is:

```java
byte[] attachment;
```

In PostgreSQL, this can be stored in a `BYTEA` column. Other database engines may use `VARBINARY`, `BLOB`, or another LOB mechanism; those names are not completely synonymous in how drivers handle them.

### 5.1. Do not convert arbitrary bytes to `String`

Doing:

```java
String text = new String(binaryData);
```

does not preserve an arbitrary binary file. Decoding uses a charset, and invalid byte sequences can be replaced or misinterpreted.

If the data is genuinely text, pick an explicit charset. If the data is binary, keep it as bytes when storing and reading. Base64 is an encoding for certain text protocols, not a default requirement for writing data into a binary column.

### 5.2. `NULL` differs from an empty array

With `BYTEA` in the example:

```text
attachment = null          → no content supplied
attachment = new byte[0]   → content of zero-byte length
```

Determine whether the application distinguishes the two states. Do not automatically convert empty arrays to `NULL` or vice versa unless the contract specifies it.

### 5.3. Compare contents with `Arrays.equals`

Two arrays containing identical bytes are not necessarily the same Java object:

```java
boolean sameContent = java.util.Arrays.equals(expected, actual);
```

`expected.equals(actual)` on arrays is not the content comparison wanted here.

`byte[]` is also mutable. If an object is shared or cached and the array is mutated, other holders can see altered data. Business layers or API boundaries may need defensive copying depending on object-management policy.

## 6. Complete Example: A Payment Record

### 6.1. PostgreSQL schema

```sql
CREATE TABLE payment_record (
    record_id BIGINT PRIMARY KEY,
    amount NUMERIC(19, 4) NOT NULL,
    accounting_date DATE NOT NULL,
    scheduled_at TIMESTAMP(6) WITHOUT TIME ZONE,
    settled_at TIMESTAMP(6) WITH TIME ZONE,
    attachment BYTEA
);
```

Column meanings:

- `amount`: exact decimal value, following the example's scale rules.
- `accounting_date`: accounting date, not an instant.
- `scheduled_at`: local date-time per the system's business convention.
- `settled_at`: actual payment instant.
- `attachment`: optional binary content.

In a multi-currency system, monetary values also require a currency code and matching business rules. The `amount` column in the example focuses solely on the precision contract.

### 6.2. Java class

```java
package example.payments;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;

public class PaymentRecord {
    private Long id;
    private BigDecimal amount;
    private LocalDate accountingDate;
    private LocalDateTime scheduledAt;
    private OffsetDateTime settledAt;
    private byte[] attachment;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }

    public LocalDate getAccountingDate() {
        return accountingDate;
    }

    public void setAccountingDate(LocalDate accountingDate) {
        this.accountingDate = accountingDate;
    }

    public LocalDateTime getScheduledAt() {
        return scheduledAt;
    }

    public void setScheduledAt(LocalDateTime scheduledAt) {
        this.scheduledAt = scheduledAt;
    }

    public OffsetDateTime getSettledAt() {
        return settledAt;
    }

    public void setSettledAt(OffsetDateTime settledAt) {
        this.settledAt = settledAt;
    }

    public byte[] getAttachment() {
        return attachment;
    }

    public void setAttachment(byte[] attachment) {
        this.attachment = attachment;
    }
}
```

This is a straightforward illustrative bean for MyBatis. If the class is used across boundaries requiring immutability, design an appropriate DTO or array-copying policy rather than sharing mutable arrays across all layers by default.

### 6.3. Mapper interface

```java
package example.payments;

import org.apache.ibatis.annotations.Param;

public interface PaymentRecordMapper {
    int insert(PaymentRecord record);

    PaymentRecord findById(@Param("id") Long id);
}
```

### 6.4. XML mapper

```xml
<mapper namespace="example.payments.PaymentRecordMapper">
    <resultMap id="paymentRecordMap"
               type="example.payments.PaymentRecord"
               autoMapping="false">
        <id property="id" column="record_id"/>
        <result property="amount" column="amount"/>
        <result property="accountingDate" column="accounting_date"/>
        <result property="scheduledAt" column="scheduled_at"/>
        <result property="settledAt" column="settled_at"/>
        <result property="attachment" column="attachment"/>
    </resultMap>

    <insert id="insert" parameterType="example.payments.PaymentRecord">
        INSERT INTO payment_record (
            record_id,
            amount,
            accounting_date,
            scheduled_at,
            settled_at,
            attachment
        )
        VALUES (
            #{id,jdbcType=BIGINT},
            #{amount,jdbcType=NUMERIC},
            #{accountingDate,jdbcType=DATE},
            #{scheduledAt,jdbcType=TIMESTAMP},
            #{settledAt,jdbcType=TIMESTAMP_WITH_TIMEZONE},
            #{attachment,jdbcType=VARBINARY}
        )
    </insert>

    <select id="findById" resultMap="paymentRecordMap">
        SELECT
            record_id,
            amount,
            accounting_date,
            scheduled_at,
            settled_at,
            attachment
        FROM payment_record
        WHERE record_id = #{id}
    </select>
</mapper>
```

MyBatis can infer Java types from properties to pick standard handlers. You do not need to write custom handlers for `BigDecimal`, supported temporal types, or `byte[]` just because column names differ.

The `jdbcType` attributes in parameters clarify binding types, especially when a value may be `NULL`. In the PostgreSQL example, `BYTEA` data binds as binary data; do not assign `jdbcType=BLOB` just because the content is a file.

`jdbcType` is a JDBC type name, not an arbitrary SQL type name like `BYTEA`. Nor does it automatically add a `BigDecimal` rounding policy or a time zone policy for the application.

## 7. Writing and Reading Back with Criteria Appropriate for Each Type

The snippet below assumes `SqlSessionFactory sqlSessionFactory` is configured and the mapper is registered. It uses a fresh ID so it does not collide with prior practice records.

```java
PaymentRecord input = new PaymentRecord();
input.setId(9001L);
input.setAmount(
    new java.math.BigDecimal("1234.5678")
        .setScale(4, java.math.RoundingMode.UNNECESSARY)
);
input.setAccountingDate(java.time.LocalDate.of(2026, 3, 20));
input.setScheduledAt(
    java.time.LocalDateTime.parse("2026-03-20T09:30:00.123456")
);
input.setSettledAt(
    java.time.OffsetDateTime.parse("2026-03-20T09:30:00.123456+07:00")
);
input.setAttachment(new byte[] {0, 1, (byte) 0xFF, 65});

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    PaymentRecordMapper mapper = session.getMapper(PaymentRecordMapper.class);
    int affectedRows = mapper.insert(input);
    if (affectedRows != 1) {
        throw new IllegalStateException("Failed to insert record");
    }
    session.commit();
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    PaymentRecordMapper mapper = session.getMapper(PaymentRecordMapper.class);
    PaymentRecord stored = mapper.findById(input.getId());

    if (stored == null) {
        throw new IllegalStateException("Stored record not found");
    }

    boolean amountMatches =
        input.getAmount().compareTo(stored.getAmount()) == 0;
    boolean dateMatches =
        input.getAccountingDate().equals(stored.getAccountingDate());
    boolean localTimeMatches =
        input.getScheduledAt().equals(stored.getScheduledAt());
    boolean instantMatches =
        input.getSettledAt().toInstant()
            .equals(stored.getSettledAt().toInstant());
    boolean bytesMatch =
        java.util.Arrays.equals(input.getAttachment(), stored.getAttachment());

    if (!(amountMatches && dateMatches && localTimeMatches
            && instantMatches && bytesMatch)) {
        throw new IllegalStateException("Read-back data violates contract");
    }
}
```

The comparison criteria intentionally differ:

| Data | Criterion in the example |
|---|---|
| Decimal number | Same numeric value |
| Accounting date | Same `LocalDate` |
| Local date-time | Same `LocalDateTime` within chosen precision |
| Payment instant | Same `Instant`, without requiring offset representation preservation |
| File content | Byte-for-byte equality |

If business logic requires a fixed scale, also check `stored.getAmount().scale()`. If the original time zone must be preserved, inspect separate time zone data; comparing instants does not verify that.

## 8. `NULL` in Parameters and Results

A Java `null` value does not tell JDBC the SQL type from the value alone. Declaring an appropriate `jdbcType` helps the driver handle `NULL` parameters properly; applications also have global settings related to `NULL` binding.

However, declaring a type does not make `NULL` valid for a `NOT NULL` column. In the schema above:

- `scheduled_at`, `settled_at`, and `attachment` are nullable.
- `amount` and `accounting_date` cannot be `NULL`.

On the read side, reference types represent `NULL`. Do not switch `BigDecimal` to `double` or a sentinel timestamp just to avoid handling `NULL`.

Distinguish "no file" from "attachment column not selected in the query." If one DTO serves both summary queries and full queries, both states can appear as `attachment == null`. A separate list DTO makes that contract clearer.

## 9. Large Files Require Considering Memory and Resources

### 9.1. `byte[]` loads the entire content into memory

Mapping to `byte[]` works when sizes stay within limits acceptable to the application. A list of many records with large attachments can sharply increase memory usage.

A listing API usually only needs ID, amount, date, and file metadata. Use a separate query omitting the binary column, then read content when needed.

Using a cursor or row-by-row processing does not solve every file-size issue. If the handler still loads a row's entire attachment into `byte[]`, the application still needs memory for that payload.

### 9.2. `Blob` or streams have their own lifecycle

With some databases and drivers, LOB handling may involve `Blob`, locators, or streams tied to the connection, statement, result set, or transaction.

Do not return such a resource and close the session before reading it while assuming it remains usable. Design where reading occurs, where closing occurs, and how resources are released according to the driver's specific mechanism.

A custom handler can participate in the solution, yet it cannot erase JDBC lifecycle constraints. If choosing streaming, control the entire data path, not merely changing the property type from `byte[]` to `InputStream`.

### 9.3. No need to log entire contents for diagnostics

When verifying a file passed along the right path, inspect its length or an appropriate hash. Printing all bytes or Base64 to logs makes output hard to read and adds processing overhead, especially for large payloads.

## 10. When Is a Custom `TypeHandler` Needed?

Standard handlers are the starting point when Java, JDBC, and SQL types already align. A custom handler may be needed when a specific conversion convention exists, such as:

- A legacy system storing date-times in a fixed string format.
- A numeric column storing values in another unit, such as an integer representing minor currency units.
- Payloads that are encrypted, compressed, or use a custom binary format.
- A specialized driver or data type requiring reading/writing beyond the active standard handlers.

In every case, specify the write direction and read direction precisely, along with `NULL` handling, conversion errors, and handler registration scope.

Do not register a broad handler for every `String`, `BigDecimal`, or `byte[]` just to serve one special column if doing so alters semantics for other mappers. You can opt for local declarations on the mapping or parameter matching the design.

## 11. Subtle Bugs Easy to Overlook

| Symptom | Cause to investigate | Fix direction |
|---|---|---|
| Unexpected fractional error in money | Value passed through `double` or approximate numeric column | Keep exact decimal source and use `BigDecimal` with `NUMERIC`/`DECIMAL` |
| Save succeeds yet loses decimal digits | Column scale is smaller than input data | Pick scale and rounding rules before writing |
| Two `BigDecimal`s of equal magnitude return `false` for `equals` | Different scales | Use numeric comparison or verify scale per contract |
| Timestamp shifted by several hours | Confusing local date-time with instant or unclear time zone policy | Cross-check SQL type, Java type, session, and domain meaning |
| Offset string changes after reading | Database/driver normalized instant representation | Compare instants if that is the goal; store offset/zone separately if needed |
| Nanoseconds lost | Column or driver precision lower than Java type | Standardize precision and comparison criteria |
| Corrupted binary content | Converted through `String` improperly | Keep raw bytes or use explicit text encoding where truly needed |
| Two seemingly identical arrays return `false` for `equals` | Reference comparison on arrays | Use `Arrays.equals` |
| Reading attachment after closing session fails | LOB/stream resource tied to closed JDBC state | Read and release within an appropriate lifecycle |
| List page uses too much memory | Every row loads full binary payload | Split metadata query and content query |

These bugs do not always cause the mapper to throw an exception. Some produce values of valid types yet wrong precision or wrong meaning, so verification must use criteria tailored to each data group.

## 12. Practice Exercises

Use the lesson's schema and mapper in separate practice runs:

1. Write a value with exactly four decimal digits and compare via `compareTo`; also check scale if the contract requires it.
2. Test a value with more than four decimal digits using `RoundingMode.UNNECESSARY`; observe how the error is caught before SQL.
3. Write an instant with offset `+07:00`, then compare the read-back instant via `toInstant` while observing its offset representation.
4. Test temporal data with nine fractional-second digits and compare against the schema's `(6)` precision.
5. Write three attachment states: `NULL`, an empty array, and an array containing bytes `0x00`, `0xFF`; verify using content criteria.
6. Design a list query omitting `attachment` and a separate query reading the content; clearly describe the data each DTO represents.

For each column, be able to state its domain meaning, value range, precision, Java type, `NULL` handling, and read-back verification criteria. Those decisions keep Mappers, `resultMap`s, `TypeHandler`s, and transactions working together to preserve the exact data the application intends to store.