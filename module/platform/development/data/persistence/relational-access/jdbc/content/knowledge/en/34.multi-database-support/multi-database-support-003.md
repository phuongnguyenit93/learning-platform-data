# Comparing Boolean, Numeric, Text, and Temporal Types Across DBMSs in JDBC

A Java application can use the same **`DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`** interfaces to access PostgreSQL, MySQL, SQL Server, or Oracle. However, **the same business value is not necessarily stored with the same SQL type** across database engines. An on/off flag may live in `BOOLEAN`, `BIT`, or `NUMBER(1)`; money may be `NUMERIC`, `DECIMAL`, or `NUMBER`; Unicode text is affected by character sets and collations; and a "point in time" may be stored as a timestamp with or without time zone information.

This lesson belongs to the **Multi-Database Support** chapter of the **JDBC** module. Its goal is to **compare boolean, numeric, text, and temporal types** across all three layers: the SQL column, the JDBC API used to bind/read values, and the Java type representing the business meaning. We will examine key differences, build DAOs with explicit mapping rules, prevent data loss during type conversion, and design integration tests per DBMS.

> **Key takeaway:** JDBC standardizes how applications talk through a driver; **it does not make every DBMS's data types identical**. Define your data contract around business meaning, choose appropriate SQL types per engine, bind via `PreparedStatement`, and run round-trip tests on the exact driver and DBMS used in production.

## 1. Four layers to align when choosing data types

Suppose the system stores a transaction record:

- `active`: on/off flag.
- `quantity`: integer count.
- `amount`: monetary amount accurate to two decimal places.
- `externalCode`: transaction code that may contain letters and leading zeros.
- `eventDate`: calendar date in business terms.
- `createdAt`: absolute point in time when the record was created.

Each field must be evaluated across four layers:

| Layer | Questions to Answer |
|---|---|
| **Business meaning** | Is this a two-state flag, integer, exact decimal, text, or absolute instant? Is `NULL` permitted? |
| **DBMS SQL type** | Use `BOOLEAN`, `BIT`, `DECIMAL`, `VARCHAR2`, `DATETIME2`, or another type? What are the width, precision/scale, and time zone rules? |
| **JDBC driver mapping** | Which `setBoolean`, `setInt`, `setBigDecimal`, `setString`, `setObject`, and getter methods apply? Does the driver support JDBC 4.2? |
| **Java type and validation** | Use `boolean`/`Boolean`, `long`, `BigDecimal`, `String`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, or `Instant`? |

```mermaid
flowchart LR
    A["Business value"] --> B["Java type and validation"]
    B --> C["PreparedStatement.setXxx / setObject"]
    C --> D["JDBC driver"]
    D --> E["DBMS SQL column"]
    E --> F["ResultSet.getXxx / getObject"]
    F --> G["Java object read back"]
    G --> H["Compare by data semantics"]
```

**The most important verification is a round-trip test:** write a deliberate value, read it back on a new connection, and confirm **its meaning did not change** under the chosen contract. Do not rely solely on SQL executing without error or `ResultSetMetaData` showing plausible type names.

## 2. Quick comparison table across four DBMSs

The table below shows **common choices**; it does not imply every version of a DBMS supports all types or maps them identically.

| Data Need | PostgreSQL | MySQL | SQL Server | Oracle Database |
|---|---|---|---|---|
| True/false flag | `BOOLEAN` | `BOOLEAN`/`BOOL` is an alias for `TINYINT(1)` | `BIT` | Older versions commonly use `NUMBER(1)` or `CHAR(1)`; newer versions support SQL `BOOLEAN` |
| Standard integers | `SMALLINT`, `INTEGER`, `BIGINT` | `SMALLINT`, `INT`, `BIGINT` and unsigned variants | `SMALLINT`, `INT`, `BIGINT`; unsigned `TINYINT` | `NUMBER(p,0)` or `INTEGER` mapped with `NUMBER` semantics |
| Exact decimals | `NUMERIC(p,s)` / `DECIMAL(p,s)` | `DECIMAL(p,s)` / `NUMERIC(p,s)` | `DECIMAL(p,s)` / `NUMERIC(p,s)` | `NUMBER(p,s)` |
| Floating-point numbers | `REAL`, `DOUBLE PRECISION` | `FLOAT`, `DOUBLE` | `REAL`, `FLOAT` (SQL Server precision rules) | `BINARY_FLOAT`, `BINARY_DOUBLE` |
| Short text | `VARCHAR(n)`, `TEXT` | `VARCHAR(n)` with appropriate charset | `NVARCHAR(n)`; `VARCHAR(n)` depending on collation/encoding | `VARCHAR2(n CHAR)`, `NVARCHAR2(n)` |
| Long text | `TEXT` | `TEXT`/`LONGTEXT` | `NVARCHAR(MAX)` / `VARCHAR(MAX)` | `CLOB` / `NCLOB` |
| Calendar date | `DATE` | `DATE` | `DATE` | `DATE`, **also stores hours/minutes/seconds** |
| Wall-clock time only | `TIME` | `TIME` (also has duration semantics) | `TIME` | No equivalent standalone SQL `TIME` type; consider another model |
| Date & time without time zone | `TIMESTAMP` | `DATETIME(fsp)` | `DATETIME2(scale)` | `TIMESTAMP(scale)` |
| Point in time with time zone handling | `TIMESTAMPTZ` | `TIMESTAMP` converts via session time zone | `DATETIMEOFFSET(scale)` | `TIMESTAMP WITH TIME ZONE` or `WITH LOCAL TIME ZONE` |

**Two common traps:** **SQL Server** `TIMESTAMP` is a legacy alias for **`ROWVERSION`**, **not** a date/time type; and **Oracle** `DATE` includes hours, minutes, and seconds, making it not strictly equivalent to date-only `DATE` in other DBMSs.

**Version note:** Oracle SQL `BOOLEAN` exists in modern releases, while many older Oracle applications still use `NUMBER(1)`. In MySQL, `BOOLEAN` is only a numeric alias; the schema and constraints determine whether values are actually restricted to 0/1. Never draw conclusions solely from the type name written in DDL.

## 3. Boolean: one meaning, multiple storage forms

Java types:

```java
boolean enabled = true;      // No null state.
Boolean optionalFlag = null; // Can represent unknown/unset.
```

In business terms, `true` and `false` are two states; if the SQL column allows `NULL`, the data becomes **three-state**. Storage differs per DBMS:

| DBMS / SQL Type | Common Interpretation | JDBC Binder/Getter to Test |
|---|---|---|
| PostgreSQL `BOOLEAN` | SQL values `TRUE/FALSE/NULL`. | `setBoolean`, `getBoolean`; `wasNull` if nullable. |
| MySQL `BOOLEAN` / `TINYINT(1)` | Usually stored as a small integer; 0=false, 1=true by convention. | `setBoolean/getBoolean` or `setInt/getInt`; check Connector/J docs and metadata configuration. |
| SQL Server `BIT` | 0, 1, or `NULL`. | `setBoolean/getBoolean` or driver-compatible APIs. |
| Traditional Oracle `NUMBER(1)` | 0/1 convention defined by schema/application. | Usually `setInt/getInt`; do not assume the driver binds `BOOLEAN` to a `NUMBER` column. |
| Oracle SQL `BOOLEAN` on supported versions | True SQL boolean type. | Use boolean APIs when **driver is compatible**; verify version. |

### 3.1. With native boolean types

```java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE feature_flag SET enabled = ? WHERE feature_id = ?")) {

    ps.setBoolean(1, true);
    ps.setLong(2, 101L);
    ps.executeUpdate();
}
```

This example targets columns where the driver supports boolean binding, such as PostgreSQL `BOOLEAN` or SQL Server `BIT`. Do not treat it as a universal guarantee for legacy Oracle `NUMBER(1)` columns.

### 3.2. With numeric 0/1 convention columns

```java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE feature_flag SET enabled = ? WHERE feature_id = ?")) {

    ps.setInt(1, enabled ? 1 : 0);
    ps.setLong(2, 101L);
    ps.executeUpdate();
}
```

To guarantee a numeric column accepts only 0 or 1, define a **DBMS constraint** if supported by the version/engine:

```sql
-- Example for a numeric enabled column:
CHECK (enabled IN (0, 1))
```

This is a **constraint fragment** that belongs inside dialect-appropriate DDL. Older MySQL versions parsed `CHECK` without enforcing it, so verify behavior on the **actual MySQL version**. The system also needs a convention for unexpected values like 2 or -1 instead of silently treating them as `true`.

### 3.3. Reading booleans and SQL NULL

`ResultSet.getBoolean(...)` returns `false` when the SQL value is `NULL`. Call `wasNull()` **immediately after the getter** if you need to distinguish them:

```java
boolean raw = rs.getBoolean("enabled");
Boolean enabled = rs.wasNull() ? null : raw;
```

For schemas using 0/1 numeric columns, read and validate strictly:

```java
int raw = rs.getInt("enabled");
if (rs.wasNull()) {
    throw new SQLException("enabled must not be NULL");
}
if (raw != 0 && raw != 1) {
    throw new SQLException("enabled value outside 0/1 convention: " + raw);
}
boolean enabled = raw == 1;
```

This is especially valuable when connecting to multiple DBMSs, importing legacy data, or allowing external writers. **Never call `rs.getBoolean("enabled")` and assume every non-zero number is valid business data.**

### 3.4. Driver configuration and metadata

In MySQL Connector/J, mapping `TINYINT(1)` to JDBC `BOOLEAN`/`BIT` in metadata can be affected by driver properties such as `tinyInt1isBit`. Applications should not inspect `ResultSetMetaData.getColumnType(...)` and assume every column reported as boolean is a native SQL boolean type.

When supporting multiple engines, store an explicit **mapping contract** (native boolean vs. numeric 0/1) from schema/dialect configuration instead of inferring it purely from driver-reported type names.

## 4. Integers: width, signedness, and value ranges

Common Java integer types are `byte`, `short`, `int`, and `long`; SQL has similar types whose **ranges do not fully align**.

| Java Type | Range (Signed) | Commonly Used SQL Type |
|---|---|---|
| `byte` | -128 to 127 | Depends on DBMS; do not assume it matches every `TINYINT`. |
| `short` | -32,768 to 32,767 | `SMALLINT` on many DBMSs. |
| `int` | -2,147,483,648 to 2,147,483,647 | `INTEGER/INT` or `NUMBER(10,0)` depending on schema. |
| `long` | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 | `BIGINT` or `NUMBER(19,0)` with range checks. |

### 4.1. Not every TINYINT is signed

- **SQL Server `TINYINT`** accepts **0 to 255**, not -128 to 127.
- **MySQL `TINYINT`** has signed and unsigned variants; likewise, `BIGINT UNSIGNED` can hold values exceeding Java `long`.
- **PostgreSQL** does not have a standard SQL `TINYINT` with those semantics; `SMALLINT` is normally used for small integers.
- **Oracle `NUMBER(p,0)`** defines decimal precision, meaning a `NUMBER(19,0)` can store values larger than `Long.MAX_VALUE`. Choosing precision 19 **does not guarantee** every number in the column fits in `long`.

If values can exceed `long`, redefine the contract: use appropriate SQL and Java types such as `BigDecimal`/`BigInteger` (depending on driver support), or enforce bounds via constraints and validation. Do not call `getLong()` and let values truncate or cast unexpectedly.

### 4.2. Binding and reading nullable integers

```java
ps.setInt(1, quantity);
ps.setLong(2, productId);
```

If an `INTEGER` column can be `NULL`:

```java
int raw = rs.getInt("reorder_level");
Integer reorderLevel = rs.wasNull() ? null : raw;
```

For nullable parameters:

```java
import java.sql.Types;

if (reorderLevel == null) {
    ps.setNull(1, Types.INTEGER);
} else {
    ps.setInt(1, reorderLevel);
}
```

Here, parameter index `1` belongs to an illustrative SQL query targeting an `INTEGER` column. In practice, choose the `Types` constant matching the **target column's SQL type**; do not pass `Types.INTEGER` arbitrarily for `DECIMAL` or `VARCHAR` columns.

### 4.3. Do not store formatted identifiers as numeric types

Identifiers like `"00001234"`, phone numbers, or postal codes should not default to `INTEGER` just because they contain digits. Converting to a number strips leading zeros and risks overflow. Store them as **`VARCHAR`/`NVARCHAR` or an appropriate text type**, then validate pattern and length in the application and DB as required.

## 5. Exact decimals: DECIMAL, NUMERIC, and NUMBER

Quantities such as **money, balances, unit prices, and rates requiring exact arithmetic** should generally use exact decimal types:

- PostgreSQL: `NUMERIC(p,s)` or `DECIMAL(p,s)`.
- MySQL: `DECIMAL(p,s)`.
- SQL Server: `DECIMAL(p,s)` or `NUMERIC(p,s)`.
- Oracle: `NUMBER(p,s)`.

Where:

- **Precision `p`**: maximum total number of decimal digits defined by the type.
- **Scale `s`**: number of digits to the right of the decimal point, for standard `DECIMAL(p,s)` definitions with non-negative scale.

For instance, `DECIMAL(18,2)` allows up to 18 significant digits with 2 fractional digits; the largest positive value typically has 16 integer digits and 2 fractional digits. Exact ranges and rounding/overflow rules still need checking per system.

### 5.1. Java uses BigDecimal, never double by default

```java
import java.math.BigDecimal;

BigDecimal amount = new BigDecimal("129.90");

try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE invoice SET amount = ? WHERE invoice_id = ?")) {

    ps.setBigDecimal(1, amount);
    ps.setLong(2, invoiceId);
    ps.executeUpdate();
}
```

When reading:

```java
BigDecimal stored = rs.getBigDecimal("amount");
if (stored == null) {
    throw new SQLException("amount must not be NULL");
}
```

Use `new BigDecimal("129.90")` rather than `new BigDecimal(129.90)` because `double` literals carry binary approximations. To compare **numeric value**:

```java
boolean sameValue =
        new BigDecimal("129.9").compareTo(new BigDecimal("129.90")) == 0;
```

`BigDecimal.equals(...)` also compares scale, so it can return `false` for numerically equal values. Since DBs may normalize scale, choose comparisons reflecting the **business contract**.

### 5.2. Enforce scale rules at the data boundary

For example, rejecting more than two decimal places:

```java
import java.math.RoundingMode;

BigDecimal normalized = inputAmount.setScale(
        2, RoundingMode.UNNECESSARY);
```

This accepts values representable accurately at scale 2 and **throws `ArithmeticException`** if rounding would be needed to drop significant fractional digits. If the business allows rounding, choose an explicit `RoundingMode` and test it rather than leaving the decision to DBMS defaults.

### 5.3. Do not confuse approximate and exact numbers

`REAL`, `FLOAT`, `DOUBLE`, and floating-point types can vary in precision across DBMSs; they represent **approximate** binary numbers suitable for scientific, measurement, or statistical workloads, **not money by default**.

For example, SQL Server `FLOAT` takes a precision parameter under its own rules, whereas Oracle provides `BINARY_FLOAT`/`BINARY_DOUBLE`. Avoid writing `FLOAT(10,2)` in DDL and expecting identical semantics everywhere.

### 5.4. Vendor-specific currency types

Some DBMSs offer dedicated money types such as `MONEY`. However, scale rules, ranges, and conversions can be vendor-dependent. For portable multi-DBMS designs, **`DECIMAL(p,s)` + `BigDecimal`** usually provides a more testable contract. Still verify precision/scale constraints and overflow behavior on each target DBMS.

## 6. Text: characters, bytes, Unicode, and collation

A Java `String` uses UTF-16 representation inside the JVM. When writing to a DB, the driver translates characters into the **connection/column encoding** as configured. Calling `setString(...)` without error **does not guarantee** Unicode characters, emojis, or Vietnamese diacritics were stored and read back intact if the charset or schema is wrong.

### 6.1. Comparing text types

| DBMS | Short Text | Long Text | Points to Watch |
|---|---|---|---|
| PostgreSQL | `VARCHAR(n)`, `TEXT` | `TEXT` | Database encoding, collation, and comparison rules. |
| MySQL | `VARCHAR(n)` | `TEXT`/`LONGTEXT` | Choose a charset like `utf8mb4` for full Unicode; collation affects comparison/uniqueness. |
| SQL Server | `NVARCHAR(n)`, `VARCHAR(n)` | `NVARCHAR(MAX)`/`VARCHAR(MAX)` | `NVARCHAR` is usually clearest for Unicode; `VARCHAR` with UTF-8 collations has its own semantics. |
| Oracle | `VARCHAR2(n CHAR)` / `VARCHAR2(n BYTE)`, `NVARCHAR2` | `CLOB` / `NCLOB` | Length can be measured in bytes or characters; database and national character sets matter. |

**Do not choose `CHAR(n)` for every code simply because its length is fixed.** `CHAR` can be space-padded and affect comparisons or returned strings depending on the DBMS. Unless a code genuinely requires fixed-width storage semantics, `VARCHAR` is generally simpler.

### 6.2. Vietnamese text, emojis, and length

Test with data such as:

```java
String label = "Cà phê ☕";
String emoji = "Đặt hàng 📦";
String code = "00001234";
```

In MySQL, configuring `utf8mb4` (rather than the legacy 3-byte `utf8`) supports Unicode characters outside the BMP such as emojis. In SQL Server, `NVARCHAR` generally provides clear Unicode handling; in Oracle, evaluate `VARCHAR2` against the database character set and `NVARCHAR2` against the national character set.

**A `VARCHAR(80)` limit does not necessarily mean 80 bytes.** Characters, code points, UTF-16 code units, bytes, and *grapheme clusters* are counted differently. An emoji or accented character built from multiple code points can occupy multiple storage units even though a user sees one character. Test length limits and truncation against the real schema and driver instead of relying solely on `String.length()`.

### 6.3. Binding and reading strings

```java
String sql = "UPDATE customer SET display_name = ? WHERE customer_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "Nguyễn Thị Minh");
    ps.setLong(2, customerId);
    ps.executeUpdate();
}
```

`setString` is the standard API for text columns with matching mappings. JDBC also offers `setNString/getNString` for national SQL types like `NVARCHAR/NCHAR`, though **support and appropriate usage must be verified per driver**; do not blindly replace `setString` with `setNString` for every `VARCHAR` column.

### 6.4. Oracle: empty strings and NULL

A common pitfall when porting from PostgreSQL/MySQL/SQL Server to **Oracle**: for standard SQL character string types, **an empty string `''` is treated as `NULL`**. Writing Java `""` into a `VARCHAR2 NOT NULL` column can fail, or reading it back loses the distinction between "empty" and "no value."

```java
String empty = "";
ps.setString(1, empty);
```

Do not assume this behaves identically across DBMSs. If the domain must distinguish these two states, design a **different data convention** (such as a separate status column or structured format) rather than trying to force `VARCHAR2` to preserve empty strings.

### 6.5. Collation affects comparisons and UNIQUE constraints

In many DBMSs, collation controls:

- Does `"ABC"` equal `"abc"`?
- Are accents and Unicode variants distinguished?
- Is alphabetical sorting locale-dependent?
- Does a `UNIQUE` constraint treat two distinct Java strings as duplicates?

For instance, `sku="Book-A"` and `"book-a"` may be considered duplicates or distinct depending on collation and index setup. JDBC does not control collation; **the DBMS and schema** do. For identifiers requiring exact matching, configure consistent collation/normalization and constraints, then test with mixed-case text, Vietnamese accents, and Unicode normalization forms.

### 6.6. When do you need CLOB/streaming?

A text document tens of megabytes in size should not default to `rs.getString(...)` if the goal is streaming and bounding heap usage. JDBC provides `getCharacterStream(...)` and `CLOB`/`NCLOB` APIs where supported by the driver:

```java
try (java.io.Reader reader =
             rs.getCharacterStream("description")) {
    if (reader != null) {
        char[] buffer = new char[8192];
        int n;
        while ((n = reader.read(buffer)) != -1) {
            // Consume buffer[0..n) immediately without buffering all into a String.
        }
    }
}
```

This snippet belongs inside a method handling `SQLException`/`IOException` while `ResultSet` and `Connection` remain open. Note that character streams may still be buffered by the driver, and `getCharacterStream` does not guarantee identical wire streaming across all DBMSs.

## 7. Temporal types: do not equate DATE, TIMESTAMP, and "Instant"

This group produces the most subtle bugs. Before choosing an SQL type, define **what the value means**:

| Business Data | Appropriate Java Type | Meaning |
|---|---|---|
| Birthday, invoice calendar date | `LocalDate` | Date only, **no time of day or time zone**. |
| Daily opening hours | `LocalTime` | Wall-clock time of day only, no date or time zone. |
| Local appointment "09:00 on Dec 20" | `LocalDateTime` plus contextual **ZoneId** | Wall-clock date/time; does not identify a unique instant without a time zone and DST rules. |
| When an event actually happened | `Instant` | A point on the UTC timeline, without local display formatting. |
| Date/time with offset | `OffsetDateTime` | Has a concrete offset from UTC; not equivalent to a time zone region with DST rules. |
| Appointment tied to a geographic zone | `ZonedDateTime` | Carries a `ZoneId` and time zone rules (such as `Asia/Ho_Chi_Minh` or a DST region). |

**JDBC 4.2** adds mappings for `java.time` types such as `LocalDate`, `LocalTime`, `LocalDateTime`, and `OffsetDateTime`; calling `getObject(column, Class)` for each type still depends on the driver and underlying SQL column type. `Instant` and `ZonedDateTime` are **not uniformly supported** across JDBC implementations, so never assume `setObject(index, Instant)` works on every DBMS.

### 7.1. DATE is not identical everywhere

- PostgreSQL, MySQL, SQL Server: `DATE` is used primarily for calendar dates.
- Oracle: `DATE` **also stores hours, minutes, and seconds**, despite its name.

Thus, if an Oracle DAO uses `getDate(...)` to obtain a `LocalDate`, the time portion stored in the column may be discarded during conversion. If an Oracle column represents **date-only**, enforce normalization (e.g., midnight) by contract or choose a storage model with explicit rules.

### 7.2. TIMESTAMP without a time zone

Types commonly used for date/time **without a time zone**:

- PostgreSQL `TIMESTAMP WITHOUT TIME ZONE` (also written `TIMESTAMP`).
- MySQL `DATETIME(fsp)`.
- SQL Server `DATETIME2(scale)`.
- Oracle `TIMESTAMP(scale)`.

These match `LocalDateTime` when the business meaning is **wall-clock time**, or can follow a **strict UTC storage convention** if the entire system obeys it. The column itself stores neither a `ZoneId` nor an original offset.

### 7.3. Types that handle time zones or offsets

| DBMS | Common Type | What to Understand |
|---|---|---|
| PostgreSQL | `TIMESTAMP WITH TIME ZONE` / `TIMESTAMPTZ` | Represents an instant; **does not retain the input time zone/offset** as a separate stored attribute. |
| MySQL | `TIMESTAMP(fsp)` | Converts via session time zone on write/read; depends on driver/session config and has a narrower date range than `DATETIME`. |
| SQL Server | `DATETIMEOFFSET(scale)` | Stores date/time with an offset; Java API mapping depends on Microsoft JDBC Driver version. |
| Oracle | `TIMESTAMP WITH TIME ZONE` | Can store offset or region info depending on type/input; verify driver rules. |
| Oracle | `TIMESTAMP WITH LOCAL TIME ZONE` | Normalizes on storage and displays in session time zone; does not retain the input zone as a separate field. |

**Never read a SQL Server `ROWVERSION/TIMESTAMP` column with `getTimestamp(...)`.** It is a binary row-version stamp for change tracking, not a clock timestamp.

### 7.4. Should you use one SQL type for every instant?

There is no single time-zone-aware timestamp type with **identical semantics** across all four DBMSs. Two common strategies exist:

1. **Use the DBMS's native type** (`TIMESTAMPTZ`, `DATETIMEOFFSET`, `TIMESTAMP WITH TIME ZONE`, etc.) and write per-driver JDBC adapters. Suitable when leveraging DBMS features, provided mapping and time zones are tested.
2. **Store UTC date-time by convention** in a *time-zone-less* column (`TIMESTAMP/DATETIME2/DATETIME`) and convert `Instant` ↔ UTC `LocalDateTime` in the application. Easier to keep a uniform contract, though **the DBMS has no idea the column is UTC**, so every writer and reader must obey the rule.

When the domain needs to track the **original time zone region** (e.g., a meeting at a location observing DST), store the `ZoneId` string separately along with business rules. An `OffsetDateTime` does not encode historical or future DST transitions of a region.

## 8. JDBC and java.time: semantically accurate binding and reading

### 8.1. Calendar dates with LocalDate

```java
import java.time.LocalDate;

// JDBC 4.2 when supported by the driver.
LocalDate businessDate = LocalDate.of(2026, 12, 20);
ps.setObject(1, businessDate);
```

When reading:

```java
LocalDate date = rs.getObject("business_date", LocalDate.class);
```

If a driver does not yet support the `java.time` type directly, a traditional fallback is:

```java
ps.setDate(1, java.sql.Date.valueOf(businessDate));

java.sql.Date sqlDate = rs.getDate("business_date");
LocalDate date = sqlDate == null ? null : sqlDate.toLocalDate();
```

This fallback must be tested if the column is an Oracle `DATE` with a time component or if the environment has unexpected session time zone policies. Do not confuse `java.util.Date` with `java.sql.Date`.

### 8.2. Local date/time with LocalDateTime

```java
import java.time.LocalDateTime;

LocalDateTime scheduledLocal =
        LocalDateTime.of(2026, 12, 20, 9, 30);

ps.setObject(2, scheduledLocal); // Time-zone-less TIMESTAMP/DATETIME column.

LocalDateTime readBack =
        rs.getObject("scheduled_local", LocalDateTime.class);
```

These lines are standalone API fragments; `ps` and `rs` must correspond to a real SQL query and schema. If an appointment must be converted into an absolute instant, you also need a business **`ZoneId`**. Never call `scheduledLocal.toInstant(ZoneOffset.UTC)` unless the value is genuinely defined as UTC.

### 8.3. OffsetDateTime is not always portable

```java
import java.time.OffsetDateTime;

// Use only when the SQL type and driver support the corresponding mapping.
OffsetDateTime eventTime = rs.getObject(
        "occurred_at", OffsetDateTime.class);
```

With PostgreSQL `TIMESTAMPTZ`, many driver versions support `OffsetDateTime` under JDBC 4.2. For SQL Server `DATETIMEOFFSET` and Oracle `TIMESTAMP WITH TIME ZONE`, verify driver support and offset preservation in the real driver. With MySQL `TIMESTAMP`, never assume `OffsetDateTime` returns the original written offset: MySQL uses the session time zone and does not store the original offset as a field.

### 8.4. Temporal precision

Engines differ in fractional precision and rounding behavior:

- MySQL `DATETIME(6)` / `TIMESTAMP(6)` stores up to microsecond precision as configured.
- PostgreSQL `TIMESTAMP(6)` typically provides microsecond precision.
- SQL Server `DATETIME2(6)` has scale 6; SQL Server also supports other precisions per type.
- Oracle `TIMESTAMP(6)` is a common choice; precision is configurable.

Java `Instant` and `LocalDateTime` support nanoseconds. If you write `2026-01-01T00:00:00.123456789Z` into a scale-6 column, do not assert that reading it back preserves **all 9 nanosecond digits**. Establish truncation/rounding rules per driver/DBMS and normalize values before asserting in tests.

## 9. One data contract and four illustrative schema variants

To carry one example end to end, let us standardize a record:

| Field | Shared Contract |
|---|---|
| `record_id` | Positive integer ID fitting within Java `long`. |
| `enabled` | Two-state flag, `NOT NULL`. |
| `quantity` | Non-negative integer within Java `int` range. |
| `amount` | Non-negative decimal, up to 18 digits with scale 2. |
| `label` | Short Unicode text, non-`NULL` and **non-empty** per application validation. |
| `event_date` | `LocalDate`, no time component by business rule. |
| `created_at_utc` | `Instant` stored as a **conventional UTC LocalDateTime** in a time-zone-less column with precision 6. |

The goal is preserving **the same meaning**, not forcing every engine into identical DDL.

### 9.1. PostgreSQL

```sql
CREATE TABLE portable_record (
    record_id BIGINT PRIMARY KEY,
    enabled BOOLEAN NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    amount NUMERIC(18, 2) NOT NULL CHECK (amount >= 0),
    label VARCHAR(80) NOT NULL,
    event_date DATE NOT NULL,
    created_at_utc TIMESTAMP(6) WITHOUT TIME ZONE NOT NULL
);
```

### 9.2. MySQL

```sql
CREATE TABLE portable_record (
    record_id BIGINT PRIMARY KEY,
    enabled TINYINT(1) NOT NULL,
    quantity INT NOT NULL CHECK (quantity >= 0),
    amount DECIMAL(18, 2) NOT NULL CHECK (amount >= 0),
    label VARCHAR(80) CHARACTER SET utf8mb4 NOT NULL,
    event_date DATE NOT NULL,
    created_at_utc DATETIME(6) NOT NULL,
    CONSTRAINT ck_portable_record_enabled CHECK (enabled IN (0, 1))
);
```

**Assumption:** the MySQL version/engine enforces `CHECK` (e.g., modern MySQL 8.0 releases; verify your exact version). On older versions, use another mechanism to guarantee 0/1 only. `DATETIME(6)` is chosen instead of `TIMESTAMP(6)` so the conventional UTC timestamp **does not shift with the session time zone**.

### 9.3. SQL Server

```sql
CREATE TABLE portable_record (
    record_id BIGINT PRIMARY KEY,
    enabled BIT NOT NULL,
    quantity INT NOT NULL CHECK (quantity >= 0),
    amount DECIMAL(18, 2) NOT NULL CHECK (amount >= 0),
    label NVARCHAR(80) NOT NULL,
    event_date DATE NOT NULL,
    created_at_utc DATETIME2(6) NOT NULL
);
```

`BIT` represents the flag, `NVARCHAR` handles Unicode text, and `DATETIME2(6)` is a date-time without offset. **Do not use SQL Server `TIMESTAMP`** for `created_at_utc`.

### 9.4. Oracle Database with the numeric 0/1 boolean convention

```sql
CREATE TABLE portable_record (
    record_id NUMBER(19, 0) PRIMARY KEY,
    enabled NUMBER(1, 0) NOT NULL
        CONSTRAINT ck_portable_record_enabled CHECK (enabled IN (0, 1)),
    quantity NUMBER(10, 0) NOT NULL
        CONSTRAINT ck_portable_record_quantity CHECK (quantity >= 0),
    amount NUMBER(18, 2) NOT NULL
        CONSTRAINT ck_portable_record_amount CHECK (amount >= 0),
    label VARCHAR2(80 CHAR) NOT NULL,
    event_date DATE NOT NULL,
    created_at_utc TIMESTAMP(6) NOT NULL
);
```

**Oracle-specific notes:**

- This schema uses `NUMBER(1)` to align with older releases and legacy systems lacking SQL `BOOLEAN`; modern releases with compatible drivers can use the SQL boolean type.
- `NUMBER(19,0)` has a range slightly larger than `long`. The `long` contract must be upheld via validation, extra constraints, or narrower type/precision definitions if required.
- `DATE` stores a time component; the application must write normalized date-only values and may add constraints if enforcement is needed.
- `VARCHAR2(80 CHAR)` specifies character-length semantics; **empty strings may still be treated as SQL NULL**.

**These four DDLs are variants for comparison**, not a single migration script runnable across all DBMSs. Manage migrations/dialects per target system and verify accounts, default schemas, encodings, collations, DBMS versions, and DDL privileges.

## 10. Illustrative DAO: identical data semantics, different boolean binding

This Java 17+ example uses a DTO `record` and a plain JDBC DAO. We deliberately choose **UTC instants stored in a time-zone-less column** to focus on organizing multi-DBMS mappings:

- PostgreSQL and SQL Server: native boolean/`BIT` via `setBoolean/getBoolean`.
- MySQL and Oracle under the DDL above: numeric 0/1 via `setInt/getInt` with value validation.
- `quantity` uses `int`; `amount` uses `BigDecimal`; `label` uses `String`.
- `event_date` uses `LocalDate`.
- `created_at_utc` uses UTC `LocalDateTime`, converted back to `Instant`.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class PortableRecordDao {
    public enum BooleanStorage {
        NATIVE_BOOLEAN, NUMERIC_ZERO_ONE
    }

    public record Entry(
            long id,
            boolean enabled,
            int quantity,
            BigDecimal amount,
            String label,
            LocalDate eventDate,
            Instant createdAt
    ) {
        public Entry {
            if (id <= 0 || quantity < 0) {
                throw new IllegalArgumentException("Invalid ID/quantity");
            }
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(label, "label");
            Objects.requireNonNull(eventDate, "eventDate");
            Objects.requireNonNull(createdAt, "createdAt");
            if (label.isEmpty() || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid label/amount");
            }
        }
    }

    private static final String INSERT_SQL =
            "INSERT INTO portable_record "
            + "(record_id, enabled, quantity, amount, label, "
            + "event_date, created_at_utc) "
            + "VALUES (?, ?, ?, ?, ?, ?, ?)";

    private static final String SELECT_SQL =
            "SELECT record_id, enabled, quantity, amount, "
            + "label, event_date, created_at_utc "
            + "FROM portable_record WHERE record_id = ?";

    private final DataSource dataSource;
    private final BooleanStorage booleanStorage;

    public PortableRecordDao(
            DataSource dataSource,
            BooleanStorage booleanStorage
    ) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.booleanStorage = Objects.requireNonNull(booleanStorage);
    }

    public void insert(Entry entry) throws SQLException {
        Objects.requireNonNull(entry, "entry");

        // Avoid sending nanosecond precision when the schema stores microseconds.
        Instant storedInstant =
                entry.createdAt().truncatedTo(ChronoUnit.MICROS);
        LocalDateTime utc =
                LocalDateTime.ofInstant(storedInstant, ZoneOffset.UTC);

        BigDecimal amount =
                entry.amount().setScale(2, RoundingMode.UNNECESSARY);
        if (amount.precision() > 18) {
            throw new IllegalArgumentException("amount exceeds DECIMAL(18,2)");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(INSERT_SQL)) {

            ps.setLong(1, entry.id());
            bindBoolean(ps, 2, entry.enabled());
            ps.setInt(3, entry.quantity());
            ps.setBigDecimal(4, amount);
            ps.setString(5, entry.label());

            // JDBC 4.2: LocalDate and LocalDateTime, if supported by driver.
            ps.setObject(6, entry.eventDate());
            ps.setObject(7, utc);

            int changed = ps.executeUpdate();
            if (changed != 1) {
                throw new SQLException("INSERT did not affect exactly one row");
            }
        }
    }

    public Optional<Entry> findById(long id) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(SELECT_SQL)) {

            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                boolean enabled = readBoolean(rs, "enabled");
                LocalDate eventDate =
                        rs.getObject("event_date", LocalDate.class);
                LocalDateTime utc =
                        rs.getObject("created_at_utc", LocalDateTime.class);

                if (eventDate == null || utc == null) {
                    throw new SQLException("Missing required temporal field");
                }

                Entry result = new Entry(
                        rs.getLong("record_id"),
                        enabled,
                        rs.getInt("quantity"),
                        rs.getBigDecimal("amount"),
                        rs.getString("label"),
                        eventDate,
                        utc.toInstant(ZoneOffset.UTC)
                );
                return Optional.of(result);
            }
        }
    }

    private void bindBoolean(
            PreparedStatement ps,
            int index,
            boolean value
    ) throws SQLException {
        if (booleanStorage == BooleanStorage.NUMERIC_ZERO_ONE) {
            ps.setInt(index, value ? 1 : 0);
        } else {
            ps.setBoolean(index, value);
        }
    }

    private boolean readBoolean(ResultSet rs, String column)
            throws SQLException {
        if (booleanStorage == BooleanStorage.NUMERIC_ZERO_ONE) {
            int value = rs.getInt(column);
            if (rs.wasNull()) {
                throw new SQLException(column + " must not be NULL");
            }
            if (value != 0 && value != 1) {
                throw new SQLException(column + " is invalid: " + value);
            }
            return value == 1;
        }

        boolean value = rs.getBoolean(column);
        if (rs.wasNull()) {
            throw new SQLException(column + " must not be NULL");
        }
        return value;
    }
}
```

Configuring the DAO to match the chosen schema:

```java
// PostgreSQL BOOLEAN or SQL Server BIT:
PortableRecordDao pgOrSqlServer = new PortableRecordDao(
        dataSource, PortableRecordDao.BooleanStorage.NATIVE_BOOLEAN);

// MySQL TINYINT(1) or Oracle NUMBER(1) with 0/1 convention:
PortableRecordDao mysqlOrOracle = new PortableRecordDao(
        dataSource, PortableRecordDao.BooleanStorage.NUMERIC_ZERO_ONE);
```

**These are alternative configuration examples**—do not create both DAOs against the same `DataSource` and mix them when the schema has only one boolean representation.

### Preconditions for this code to run properly

1. Java 17+ (the example uses `record`).
2. A JDBC driver supporting `setObject(LocalDate/LocalDateTime)` and `getObject(..., Class)` per JDBC 4.2. Otherwise, add a **dedicated temporal adapter** using `java.sql.Date`/`Timestamp` according to the driver contract.
3. All four schemas are built properly and `created_at_utc` **has no trigger/default that shifts time zones**.
4. All other writers to `created_at_utc` follow the **time-zone-less UTC convention**; if another writer inserts local time, reading with `toInstant(UTC)` yields the wrong instant.
5. `label` is non-empty; the application should add length/collation validation suited to the DBMS.
6. `insert` shows a **single DML statement** and does not call `commit()`; it assumes the connection follows the appropriate auto-commit contract. If a transaction manager is active or auto-commit is off, the transaction-owning layer must finish the transaction.

**Do not reuse a DAO configured for one dialect against a different schema without evaluating the mapping.** Matching table names do not guarantee identical boolean or timestamp semantics.

## 11. UTC convention with time-zone-less timestamps: pros and cons

Why did the example choose a time-zone-less `created_at_utc` column?

- `LocalDateTime.ofInstant(instant, ZoneOffset.UTC)` derives **UTC calendar fields** from an `Instant`.
- JDBC stores those fields in a time-zone-less `TIMESTAMP`/`DATETIME` column.
- On read, `localDateTime.toInstant(ZoneOffset.UTC)` reconstructs the same instant within column precision limits.

```mermaid
flowchart LR
    A["Instant: 2026-12-20T02:00:00Z"] --> B["UTC LocalDateTime: 2026-12-20 02:00"]
    B --> C["Time-zone-less TIMESTAMP/DATETIME"]
    C --> D["Read UTC LocalDateTime"]
    D --> E["toInstant(ZoneOffset.UTC)"]
```

**Pros:** you can pick closely aligned column types across all four DBMSs and avoid depending on how each DBMS handles original offsets.

**Cons:** the database **does not know** the column holds UTC; a manual `INSERT` using local time will be accepted. Furthermore, the mapping requires a driver that truly passes `LocalDateTime` without altering time zones. For strictly audited data, verify every driver, connection/session setting, and consider DBMS-native time-zone-aware types.

### Do not let SQL current-time functions silently break the convention

SQL functions such as `CURRENT_TIMESTAMP`, `NOW()`, `SYSDATE`, and `SYSTIMESTAMP` determine system/session time differently. If a column follows a UTC convention while SQL inserts the DBMS's "current time" without specifying a time zone, data can drift.

In multi-DBMS systems, pick one consistent time source:

- Pass `Instant.now(clock)` from the application through a tested UTC adapter; or
- Use a **DBMS-specific UTC function** with explicit conventions and integration tests.

Never hardcode `ZoneId.systemDefault()` and assume every JVM, DB server, and CI runner uses UTC.

## 12. Comparing temporal data: UTC instants vs. local calendar dates

A record at **09:00 in Vietnam** differs from **09:00 UTC** when representing a real-world instant. When displaying a timestamp in a local time zone:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant event = Instant.parse("2026-12-20T02:00:00Z");
ZonedDateTime local = event.atZone(
        ZoneId.of("Asia/Ho_Chi_Minh"));

// Display time: 09:00 at UTC+07:00 on the illustrative date.
```

**Distinguish clearly:**

- `LocalDate`: "which calendar date" in business terms; never shifts across time zones.
- `LocalDateTime`: "what time on the wall clock" in an unspecified region.
- `Instant`: "when on the timeline."
- `ZoneId`: regional rules for interpreting local time.
- `OffsetDateTime`: date-time plus offset, not guaranteed to store regional DST transition rules.

### Time ranges should use half-open intervals

A query for "all records on UTC date 2026-12-20" can be written as:

```sql
SELECT record_id, created_at_utc
FROM portable_record
WHERE created_at_utc >= ?
  AND created_at_utc < ?
ORDER BY created_at_utc, record_id;
```

Bind both UTC bounds:

```java
import java.time.LocalDate;
import java.time.LocalDateTime;

LocalDate day = LocalDate.of(2026, 12, 20);
LocalDateTime startUtc = day.atStartOfDay();
LocalDateTime nextUtc = day.plusDays(1).atStartOfDay();

ps.setObject(1, startUtc);
ps.setObject(2, nextUtc);
```

A **`[start, nextDay)`** interval avoids guessing whether "end of day" is `23:59:59.999`, `23:59:59.999999`, or another precision. When filtering by a **date in a local time zone**, first use `ZoneId` to compute the two real instants under regional rules and convert them to UTC; **a DST day may not be 24 hours long**. Never blindly add 86,400 seconds for every day in every zone.

## 13. JDBC metadata: verify what types the driver reports

Never infer all SQL types from column names alone. JDBC provides:

- `ResultSetMetaData` to inspect **column types of a `SELECT` result**.
- `DatabaseMetaData.getColumns(...)` to inspect **physical table columns**.
- `DatabaseMetaData.getTypeInfo()` to inspect **SQL types advertised by the driver**.

Example inspecting result column types:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void printColumnTypes(DataSource dataSource)
        throws SQLException {

    String sql = "SELECT enabled, quantity, amount, label, "
            + "event_date, created_at_utc "
            + "FROM portable_record WHERE 1 = 0";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql);
         ResultSet rs = ps.executeQuery()) {

        ResultSetMetaData md = rs.getMetaData();

        for (int i = 1; i <= md.getColumnCount(); i++) {
            System.out.printf(
                    "%s: JDBC type=%d, DB type=%s, "
                    + "precision=%d, scale=%d, nullable=%d%n",
                    md.getColumnLabel(i),
                    md.getColumnType(i),
                    md.getColumnTypeName(i),
                    md.getPrecision(i),
                    md.getScale(i),
                    md.isNullable(i)
            );
        }
    }
}
```

Results can vary:

- A MySQL `TINYINT(1)` column may be described by the driver as `BIT`/`BOOLEAN` or numeric depending on configuration.
- Oracle `NUMBER(p,s)` may show JDBC type `NUMERIC`/`DECIMAL` or another type depending on driver and context.
- An Oracle `DATE` column still holds time-of-day data in the DBMS even if its JDBC code suggests "date only."
- A `SELECT CAST(...)` or computed expression can cause metadata to **differ from the physical column type**; use `DatabaseMetaData.getColumns` when inspecting table schemas.

**Metadata is a diagnostic tool, not a substitute for testing real values.** For multi-DB work, record `getDatabaseProductName()`, `getDatabaseProductVersion()`, `getDriverName()`, and `getDriverVersion()` in test logs (never logging passwords/secrets) so the exact environment is documented.

## 14. Round-trip testing across a DBMS matrix

A multi-DBMS data test should create the schema using each dialect and run **the same data contract** against every DBMS with real driver configurations.

| Group | Data to Test | What to Confirm |
|---|---|---|
| Boolean | `true`, `false`, `NULL` if nullable, invalid numbers 2/-1 for numeric schemas | 0/1 distinction preserved; constraints reject invalid data. |
| Integers | 0, -1 if allowed, `int`/`long` boundaries, out-of-range values | No overflow, truncation, or silent casting. |
| Decimal | `0.00`, `129.90`, precision/scale boundaries, excess decimal digits | Rounding/overflow matches contract; read-back `BigDecimal` matches value. |
| Text | `"00001234"`, Vietnamese, emojis, strings with quotes, mixed case, empty strings | No lost characters or leading zeros; constraints/collation behave as expected. |
| DATE | Regular dates, month ends, leap day Feb 29 | Correct calendar date; Oracle introduces no unexpected time component. |
| Local timestamp | Timestamps with fractional seconds, day rollovers, values near DST | Wall-clock time does not shift unexpectedly. |
| UTC Instant | `Instant` with fractional seconds up to microseconds, varying JVM/session time zones | Reads back the exact instant within declared precision. |
| SQL NULL | On nullable columns, test `NULL` separately from empty string/0 | Getters and `wasNull` never conflate states. |

### JUnit 5 example for a shared contract

Assume the test framework configures `dataSource` against the **target test database**, runs the proper migration, and constructs `PortableRecordDao` with the DBMS's boolean storage mode:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class PortableRecordContractTest {
    private PortableRecordDao dao; // Initialized in test setup.

    @Test
    void roundTripPreservesBusinessValues() throws Exception {
        PortableRecordDao.Entry input =
                new PortableRecordDao.Entry(
                        101L,
                        true,
                        7,
                        new BigDecimal("129.90"),
                        "Cà phê ☕",
                        LocalDate.of(2026, 12, 20),
                        Instant.parse("2026-12-20T02:00:00.123456Z")
                );

        dao.insert(input);

        PortableRecordDao.Entry found =
                dao.findById(101L).orElseThrow();

        assertTrue(found.enabled());
        assertEquals(input.quantity(), found.quantity());
        assertEquals(0, input.amount().compareTo(found.amount()));
        assertEquals(input.label(), found.label());
        assertEquals(input.eventDate(), found.eventDate());
        assertEquals(input.createdAt(), found.createdAt());
    }
}
```

This is a **test template**; `dao` is not initialized in the snippet. To execute it, provide test setup with schemas/migrations, test credentials, `DataSource`, cleanup, and the matching `BooleanStorage`. Real DBMS tests must handle Oracle `VARCHAR2`, MySQL charsets, SQL Server `NVARCHAR`, and temporal precision as agreed.

**Never** run tests on H2 alone and conclude all four DBMSs are compatible. H2 has its own types, conversions, and SQL dialect; use containers or test instances of the exact DB products and versions to verify driver behavior.

### Why test changing the session time zone?

If the system stores instants in `TIMESTAMP` types with time zone or driver conversion, run the same test suite under several controlled session/JVM time zone configurations. If results shift, fix the contract or conversion setup. Under the UTC-naive strategy in Section 10, reading/writing `LocalDateTime` must keep the UTC fields invariant regardless of system time zone.

**Never mutate the global JVM time zone casually during parallel tests**, as global state affects other tests. Isolate test processes/runners or use scoped test configuration.

## 15. Architectural choices when supporting multiple DBMSs

There are three levels of flexibility:

| Approach | Pros | Cost / Risk |
|---|---|---|
| Stick to a closely aligned subset of types/syntax | Simple code and schemas; few adapters. | Misses DBMS features; Unicode/time zone/boolean differences still remain. |
| Define dedicated mapper/dialect interfaces | Clear boundaries for booleans, timestamps, DDL, and specific SQL. | Must maintain and test each dialect. |
| Use a framework/ORM with dialect support | Can reduce SQL/DDL boilerplate on some paths. | Does not eliminate precision, collation, transaction, and driver differences. |

A JDBC application may need only a **`BooleanStorage` enum**, a temporal adapter, and per-DBMS migrations; you do not need a massive "dialect framework" from day one. However, if queries involve many vendor-specific constructs (UPSERT, pagination, generated keys), isolate them rather than scattering `if (dbVendor)` branches across DAOs.

### Do not blindly infer mappings solely from DBMS name

`DatabaseMetaData.getDatabaseProductName()` identifies the engine, yet **a column can have different types within the same DBMS across schema versions**. For example, newer Oracle schemas might use SQL `BOOLEAN` while older migrations still use `NUMBER(1)`. Therefore, choose adapters based on the **actual verified schema and migration version**, not just the DBMS name.

## 16. Common pitfalls and how to avoid them

| Misconception | Consequence | Correct Practice |
|---|---|---|
| Treating `BOOLEAN` as an identical native type everywhere | MySQL uses a numeric alias; older Oracle uses `NUMBER(1)`. | Define boolean storage and test driver/constraints. |
| Calling `getBoolean` without `wasNull` | SQL `NULL` can silently become `false`. | Distinguish nullable vs. `NOT NULL`; check `wasNull` immediately. |
| Assuming `TINYINT` is a signed byte everywhere | SQL Server is 0–255; MySQL has unsigned. | Match Java types to actual ranges. |
| Assuming `NUMBER(19)` always fits in Java `long` | Values can exceed `Long.MAX_VALUE`. | Constrain values or use larger numeric types. |
| Using `double` for money | Binary approximation and rounding errors. | `DECIMAL/NUMBER` + `BigDecimal` with explicit scale rules. |
| Using `BigDecimal.equals` to compare read-back values | Scales may differ despite equal numeric values. | Use `compareTo` when business logic compares numeric value. |
| Storing code `"00001234"` as an integer | Loses leading zeros. | Store as text with proper validation/collation. |
| Picking legacy MySQL `utf8` and assuming full Unicode support | Emojis/non-BMP Unicode characters fail to store. | Choose `utf8mb4` when full Unicode is needed. |
| Using SQL Server `VARCHAR` and assuming it matches `NVARCHAR` | Depends on collation/encoding; characters may corrupt. | Select Unicode types per version and schema. |
| Treating `String.length()` as byte length for `VARCHAR(n)` | Unexpected truncation or character limits. | Verify byte vs. char semantics and test Unicode. |
| Assuming Oracle distinguishes `''` from `NULL` in `VARCHAR2` | Loses distinction or violates `NOT NULL`. | Design a separate contract for empty strings. |
| Thinking SQL Server `TIMESTAMP` is a date/time | It is actually `ROWVERSION`. | Use `DATETIME2`/`DATETIMEOFFSET`. |
| Thinking Oracle `DATE` has no time component | Stored time parts cause unexpected behavior. | Normalize or prevent time parts if date-only is needed. |
| Thinking PostgreSQL `TIMESTAMPTZ` stores the original `ZoneId` | Original zone/offset is not retained as a field. | Store `ZoneId` separately if needed. |
| Treating MySQL `TIMESTAMP` like `DATETIME` without conversion | Session time zone shifts displayed values. | Choose explicit semantics and configure session/driver. |
| Passing `Instant` directly to `setObject` on every driver | Mapping may be unsupported or vary in semantics. | Convert deliberately and test JDBC 4.2 driver support. |
| Asserting full nanoseconds on a `TIMESTAMP(6)` column | Precision truncation breaks tests with wrong assumptions. | Normalize precision and test rounding. |
| Testing only on H2 | Real SQL differs in booleans, collation, and date/time. | Run contract tests against each target DBMS. |
| Inferring from metadata type names that data is untouched | Metadata does not reveal full semantics. | Run round-trip tests and verify real constraints. |

## 17. Step-by-step exercises

### Exercise 1 — Boolean differences

1. Create a small flag table on at least two test DBMSs—one with native `BOOLEAN`/`BIT` and one with numeric 0/1.
2. Write `true`, `false`, and test `NULL` if permitted by the schema.
3. Read using `getBoolean`/`wasNull` and `getInt`/`wasNull` according to schema.
4. Attempt to insert `2` into the numeric column in a test environment; verify whether the constraint blocks it.

### Exercise 2 — Integer ranges and decimals

1. Write `0`, `Integer.MAX_VALUE`, and several negative integers into matching numeric columns.
2. Test `BIGINT UNSIGNED` or `NUMBER(19,0)` with values outside Java `long` in a separate test, observe driver behavior, and choose a handling policy.
3. Write `BigDecimal("129.90")`, `BigDecimal("0.01")`, and a value exceeding scale 2.
4. Verify whether `DECIMAL(18,2)` rounds, rejects, or converts the value per DBMS; never allow results violating the business contract.

### Exercise 3 — Vietnamese text, emojis, and collation

1. Insert `"Cà phê ☕"`, `"Đặt hàng 📦"`, and `"00001234"` using `PreparedStatement.setString`.
2. Read them back with `getString` and assert exact string equality.
3. Test two SKUs differing only in case under the configured collation.
4. On Oracle, test empty strings vs. SQL `NULL`.
5. For very long text, try `getCharacterStream` and observe memory usage while processing.

### Exercise 4 — Comparing DATE and TIMESTAMP

1. Pick calendar date `2026-12-20` and an `Instant` with microseconds.
2. Write and read `LocalDate` and UTC-naive timestamps per Section 10.
3. On Oracle, observe via appropriate SQL queries that `DATE` actually holds a time component.
4. On SQL Server, distinguish `DATETIME2` from `ROWVERSION`.
5. Change session/test time zones in a controlled manner and confirm stored data does not drift unexpectedly.

### Exercise 5 — Verifying metadata

1. Run `printColumnTypes(...)` against all four table variants.
2. Record `getColumnType`, `getColumnTypeName`, precision, scale, and nullable values.
3. Compare reported types for `enabled` and `created_at_utc` across drivers.
4. Explain why metadata alone cannot prove emojis, precision, or time zones are preserved.

### Exercise 6 — Multi-DBMS contract testing

1. Provision each schema via migrations on each test DBMS.
2. Run the same `PortableRecordContractTest` with the appropriate boolean adapter configuration.
3. Add negative tests: empty label, numeric boolean outside 0/1, amount exceeding precision/scale.
4. Do not conflate schema incompatibility errors with business validation errors.
5. Include DBMS version, JDBC driver version, and critical session time zone/charset settings in test reports.

## 18. Self-check questions

**1. Why does JDBC use the same `PreparedStatement` yet lack a single boolean column DDL that works identically everywhere?**

Because JDBC standardizes access APIs and value transfer, while SQL column types and semantics are determined by the DBMS. PostgreSQL has `BOOLEAN`, SQL Server uses `BIT`, MySQL uses a numeric alias, and older Oracle commonly uses `NUMBER(1)`.

**2. For SQL `NULL`, what does `rs.getBoolean(...)` return and how do you detect it?**

Primitive getters return `false`; call `rs.wasNull()` immediately after the getter to determine whether the actual SQL value was `NULL`.

**3. Why shouldn't you use `double` for a `DECIMAL(18,2)` monetary amount?**

Because binary floating-point numbers approximate many decimal fractions. `BigDecimal` provides exact representation and explicit scale/rounding control.

**4. If a column is `NUMBER(19,0)`, is `getLong()` guaranteed safe for every value?**

No. The range of a 19-digit decimal number can exceed signed `long`. Either constrain the data or choose another Java/driver mapping.

**5. Why should a code like `"00001234"` be stored as a string?**

Because it is a **formatted identifier**, not an arithmetic quantity. Converting to a number strips leading zeros.

**6. Do SQL Server `TIMESTAMP` and PostgreSQL `TIMESTAMP` mean the same thing?**

No. SQL Server `TIMESTAMP` is `ROWVERSION`, whereas PostgreSQL `TIMESTAMP` is a date-time type.

**7. Why can Oracle `DATE` cause surprises when mapped to `LocalDate`?**

Because Oracle `DATE` also stores hours, minutes, and seconds; reading it as `LocalDate` may discard time components present in the data.

**8. Does `TIMESTAMPTZ` store the original `ZoneId` such as `Asia/Ho_Chi_Minh`?**

No. PostgreSQL stores an instant and does not preserve the original time zone name as a separate field. Store `ZoneId` separately if the original zone is required.

**9. Why is a UTC-naive timestamp a convention rather than a column-enforced guarantee?**

Because time-zone-less `TIMESTAMP`/`DATETIME` columns simply store date-time fields. If a writer inserts local time, the DBMS cannot automatically detect that the UTC convention was violated.

**10. Why are tests on H2 insufficient for a multi-DBMS application?**

Because drivers, boolean types, encodings/collations, constraints, precision, and temporal conversions can differ from PostgreSQL, MySQL, SQL Server, and Oracle.

## 19. Multi-DBMS design checklist

- Did you document each field's **business meaning** before picking its SQL type?
- Does boolean storage use native `BOOLEAN/BIT` or numeric 0/1 with proper `NULL` handling and constraints?
- Do integers fit Java type ranges, accounting for signedness and Oracle `NUMBER(p,0)`?
- Are monetary amounts stored with `DECIMAL/NUMERIC/NUMBER` + `BigDecimal` and explicit precision/scale/rounding rules?
- Are identifiers with leading zeros stored as text rather than coerced into numbers?
- Have charset, Unicode, `VARCHAR/NVARCHAR/VARCHAR2`, byte/char length semantics, and collation been verified?
- Are empty strings and `NULL` handled according to Oracle behavior if Oracle is supported?
- Are `LocalDate`, `LocalDateTime`, `Instant`, and `OffsetDateTime` used according to their **exact semantics**, not merely because a driver accepts them?
- Have you avoided SQL Server `TIMESTAMP` for time values and accounted for the time component in Oracle `DATE`?
- For instants, have you explicitly chosen either DBMS time-zone-aware types **or** a UTC-naive convention followed by every writer?
- Have microsecond/nanosecond precision, `[start, end)` intervals, and DST dates been handled and tested?
- Does the driver support `java.time` `setObject/getObject`, with fallbacks if needed?
- Is SQL bound via `PreparedStatement` without concatenating user data into statements?
- Is metadata used for schema inspection **without replacing** round-trip tests?
- Have migrations and contract tests run against the exact **DBMS, driver, version, and encoding/time-zone configuration** used in production?

**Remember:** When supporting multiple DBMSs through **JDBC**, what must remain invariant is **data meaning**, not SQL type names. Booleans can be `BOOLEAN`, `BIT`, or 0/1; money requires `BigDecimal` and exact decimals; text requires proper charsets, collations, and Unicode handling; and temporal values require distinguishing calendar dates, local wall-clock times, and instants. Bind with `PreparedStatement`, read with `ResultSet`, isolate driver/schema differences behind small adapters, and **run round-trip tests on each real DBMS** to prevent silent type-conversion bugs.
