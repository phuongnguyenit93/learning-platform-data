# Mapping Decimals, Date/Time, UUIDs, and Large Data

A Java application may send a payment amount `1250.75`, a transaction timestamp `2026-11-14T09:30:00+07:00`, a UUID identifier, and a multi-megabyte attachment to the database. SQL provides `NUMERIC`, `TIMESTAMP WITH TIME ZONE`, `UUID`, `BLOB`, or `BYTEA`; Java provides `BigDecimal`, `java.time` types, `java.util.UUID`, `InputStream`, and `Reader`.

Mapping between the two sides sounds simple, yet bugs frequently appear at the boundary:

- Using `double` for money causes loss of decimal precision.
- Storing a time-zoned point in time in a time-zone-less column and reinterpreting it wrongly.
- Converting UUIDs into arbitrary strings, wrong formats, or mismatched byte order.
- Reading a large file with `getBytes()` and holding the entire payload on the Java heap.
- Setting `fetchSize` and assuming the driver streams a single BLOB value.
- Closing `ResultSet` too early while a column stream is still being read.

The lesson **"Mapping Decimals, Date/Time, UUIDs, and Large Data"**, in the **SQL in Applications** chapter of the **Database SQL** module, explains how to choose matching SQL and Java types, pass and read data via JDBC, and manage precision, scale, time zones, binary/text data, and resource lifecycles.

The primary examples use **Java JDBC and PostgreSQL**. Comparison tables also mention MySQL, SQL Server, and Oracle, though syntax, drivers, and time-zone/LOB behaviors may differ. Check your database and JDBC driver versions before relying on a specific behavior.

> **Principle:** Choose types by data semantics, not by how they happen to be displayed. Money needs exact decimals; instants need time-zone rules; UUIDs need consistent formatting; large data needs streaming and clear ownership for closing resources.

## 1. SQL-to-Java Mapping Overview

The following table is a practical guide for JDBC 4.2 and later. Exact support depends on the database and driver:

| Data semantics | Common SQL type | Recommended Java type | JDBC |
|---|---|---|---|
| Money / exact decimals | `DECIMAL(p,s)` / `NUMERIC(p,s)` | `BigDecimal` | `setBigDecimal`, `getBigDecimal` |
| 32-bit integer | `INTEGER` | `Integer` / `int` | `setInt`, `getInt` |
| 64-bit integer | `BIGINT` | `Long` / `long` | `setLong`, `getLong` |
| Calendar date | `DATE` | `LocalDate` | `setObject`, `getObject(..., LocalDate.class)` |
| Time of day, no time zone | `TIME` | `LocalTime` | `setObject`, `getObject(..., LocalTime.class)` |
| Local date and time, no time zone | `TIMESTAMP` | `LocalDateTime` | `setObject`, `getObject(..., LocalDateTime.class)` |
| Absolute point in time with offset | `TIMESTAMP WITH TIME ZONE` | `OffsetDateTime` (driver-supported) | `setObject`, `getObject(..., OffsetDateTime.class)` |
| 128-bit identifier | PostgreSQL `UUID`; equivalent or binary/text in other DBs | `UUID` | `setObject`, `getObject(..., UUID.class)` when supported |
| Binary content | `BLOB`, PostgreSQL `BYTEA`, or Large Object | `byte[]`, `InputStream`, `Blob` | `setBytes`, `setBinaryStream`, `getBinaryStream`, `getBlob` |
| Large text | `CLOB`, `NCLOB`, `TEXT` | `String`, `Reader`, `Clob` | `setString`, `setCharacterStream`, `getCharacterStream`, `getClob` |

Not every Java type has an exact one-to-one SQL equivalent. For example, `ZonedDateTime` preserves a time-zone region name like `Asia/Ho_Chi_Minh`, whereas PostgreSQL `TIMESTAMPTZ` stores an instant and **does not preserve the original time-zone region name**.

### 1.1. Three Layers Must Agree

```text
Business semantics
      │
      ▼
Java type in domain/application
      │
      ▼
JDBC type and driver
      │
      ▼
SQL type and database storage
```

For instance, "payment timestamp" should be understood as an **instant**. Java can represent it with `Instant` or `OffsetDateTime`; PostgreSQL typically stores it as `TIMESTAMPTZ`. Picking `LocalDateTime` merely for convenience can lose needed offset information.

## 2. Exact Decimals: SQL `NUMERIC`/`DECIMAL` and Java `BigDecimal`

Money, taxes, rates, and measurements needing decimal precision should generally use:

```sql
NUMERIC(12, 2)
```

or:

```sql
DECIMAL(12, 2)
```

In PostgreSQL, `NUMERIC` and `DECIMAL` are equivalent names for exact decimal numbers.

### 2.1. Precision and Scale

With `NUMERIC(p,s)`:

- `p` (*precision*): total number of significant digits stored.
- `s` (*scale*): number of digits after the decimal point.

Example:

```sql
amount NUMERIC(12, 2)
```

allows up to **12 digits**, of which **2 are decimal digits**. That leaves at most 10 digits before the decimal point:

```text
9999999999.99
```

A value exceeding the range can trigger an overflow error; a value with more decimal digits than `s` may be rounded per database rules. If business rules require **rejecting** inputs with excess decimal digits, validate before writing rather than relying solely on the column type.

### 2.2. Why Does Java Use `BigDecimal`?

`BigDecimal` represents decimal numbers using unscaled integers without binary precision loss like `float`/`double`.

Example:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");

BigDecimal sum = a.add(b);

System.out.println(sum); // 0.3
```

Avoid writing:

```java
BigDecimal wrong = new BigDecimal(0.1);
```

Because the literal `0.1` is already an approximate `double`; the constructor copies that approximate binary value into `BigDecimal` and cannot recover the original decimal intent.

When receiving decimal inputs from users/APIs, parse from a validated string:

```java
BigDecimal amount = new BigDecimal("1250.75");
```

### 2.3. `BigDecimal` Is Immutable

Operations produce a new `BigDecimal`:

```java
BigDecimal total = BigDecimal.ZERO;
total.add(new BigDecimal("10.50"));

System.out.println(total); // 0
```

This snippet does not update `total`, because `add` returns a new object. You must reassign it:

```java
total = total.add(new BigDecimal("10.50"));
```

### 2.4. Comparing `compareTo` and `equals`

```java
BigDecimal x = new BigDecimal("1.0");
BigDecimal y = new BigDecimal("1.00");

System.out.println(x.equals(y));    // false
System.out.println(x.compareTo(y)); // 0
```

`equals` considers both value and scale; `compareTo` checks numeric ordering. When checking whether two monetary amounts are numerically equal, usually use:

```java
if (x.compareTo(y) == 0) {
    // Numerically equal.
}
```

Scale can still matter for storage/display rules, but do not accidentally turn it into a business equality check.

## 3. Rounding Rules Must Be Chosen Explicitly

Suppose a calculation yields `10.235`, while the money column stores only two decimal places.

Java lets you specify scale and rounding mode:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal raw = new BigDecimal("10.235");

BigDecimal halfUp = raw.setScale(2, RoundingMode.HALF_UP);
BigDecimal halfEven = raw.setScale(2, RoundingMode.HALF_EVEN);

System.out.println(halfUp);   // 10.24
System.out.println(halfEven); // 10.24
```

At another exact midpoint, `HALF_UP` and `HALF_EVEN` can differ:

```java
new BigDecimal("10.245").setScale(2, RoundingMode.HALF_UP);   // 10.25
new BigDecimal("10.245").setScale(2, RoundingMode.HALF_EVEN); // 10.24
```

### 3.1. Common `RoundingMode`s

| Mode | General meaning |
|---|---|
| `UP` | Round away from zero if discarding non-zero digits |
| `DOWN` | Truncate toward zero |
| `CEILING` | Round toward positive infinity |
| `FLOOR` | Round toward negative infinity |
| `HALF_UP` | Midpoint rounds away from zero |
| `HALF_DOWN` | Midpoint rounds toward zero |
| `HALF_EVEN` | Midpoint rounds to nearest even digit |
| `UNNECESSARY` | Throw error if rounding would be required |

### 3.2. Reject Instead of Implicitly Rounding

If an API requires at most two decimal places and forbids rounding:

```java
BigDecimal amount = new BigDecimal("10.235");

BigDecimal normalized = amount.setScale(
    2,
    RoundingMode.UNNECESSARY
);
```

With `"10.235"`, Java throws `ArithmeticException` because decimal precision would be lost. This clearly enforces a policy of **no implicit rounding**.

### 3.3. Do Not Round at Every Layer

If every step—tax, discount, proration, and summation—rounds independently, the final total can differ from keeping higher precision internally and rounding at a defined business boundary.

Document clearly:

- How many digits are retained during intermediate calculations?
- Round per line or after summing?
- Use `HALF_UP`, `HALF_EVEN`, or another rule?
- Is the database or application authoritative for final rounding?

### 3.4. `NUMERIC(p,s)` Does Not Replace Business Validation

`NUMERIC(12,2)` does not know whether an amount may be negative, matches the right currency, or exceeds a contract limit. You can add:

```sql
amount NUMERIC(12,2) NOT NULL
    CHECK (amount >= 0)
```

If negative adjustments are permitted, constraints must reflect the actual domain model rather than applying `CHECK` mechanically.

## 4. Writing and Reading `BigDecimal` with JDBC

Example table:

```sql
CREATE TABLE app_invoice_amounts (
    invoice_id BIGINT PRIMARY KEY,
    currency_code CHAR(3) NOT NULL,
    amount NUMERIC(19, 4) NOT NULL
);
```

### 4.1. Writing with `PreparedStatement.setBigDecimal`

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public void insertAmount(
        Connection connection,
        long invoiceId,
        String currencyCode,
        BigDecimal amount) throws SQLException {

    String sql = """
        INSERT INTO app_invoice_amounts
            (invoice_id, currency_code, amount)
        VALUES (?, ?, ?)
        """;

    try (PreparedStatement statement =
            connection.prepareStatement(sql)) {

        statement.setLong(1, invoiceId);
        statement.setString(2, currencyCode);
        statement.setBigDecimal(3, amount);
        statement.executeUpdate();
    }
}
```

Never concatenate amounts into SQL strings. `PreparedStatement` sends properly typed values and prevents SQL injection.

### 4.2. Reading with `ResultSet.getBigDecimal`

```java
String sql = """
    SELECT invoice_id, currency_code, amount
    FROM app_invoice_amounts
    WHERE invoice_id = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, 1001L);

    try (var result = statement.executeQuery()) {
        while (result.next()) {
            long invoiceId = result.getLong("invoice_id");
            String currency = result.getString("currency_code");
            BigDecimal amount = result.getBigDecimal("amount");

            System.out.println(invoiceId + " " + currency + " " + amount);
        }
    }
}
```

`getBigDecimal` returns `BigDecimal`, suitable for further exact calculations.

### 4.3. SQL NULL and `BigDecimal`

If the column is nullable, `getBigDecimal` returns Java `null` when the SQL value is `NULL`:

```java
BigDecimal discount = result.getBigDecimal("discount_amount");

if (discount == null) {
    // No discount.
} else {
    // Specific numeric value, possibly 0.
}
```

Never automatically turn `null` into `BigDecimal.ZERO` if business rules distinguish "unknown/not applicable" from "0."

### 4.4. Do Not Use `getDouble` for Money Columns

```java
double amount = result.getDouble("amount");
```

can introduce errors in subsequent calculations. For `NUMERIC`/`DECIMAL`, use `getBigDecimal`.

### 4.5. SQL NULL for Java Primitive Types

`ResultSet.getInt`, `getLong`, and `getBoolean` do not return Java `null`; they return default values on SQL `NULL`, requiring `wasNull()` immediately afterward:

```java
int count = result.getInt("optional_count");
if (result.wasNull()) {
    // SQL NULL.
} else {
    // Actual count value, including 0.
}
```

Reference types like `BigDecimal`, `String`, `LocalDate`, and `UUID` can receive Java `null` through appropriate getters.

## 5. Date/Time: First Determine the Semantics

No single date/time type fits every case. Distinguish:

1. **Calendar date:** birthday, invoice date, holiday.
2. **Time of day:** opens at 08:30, with no date attached.
3. **Local date-time:** appointment at 09:00 at a location, requiring external zone rules.
4. **Absolute point in time:** when a payment actually occurred, identifying an instant on the timeline.

### 5.1. Java `java.time` Mapping

| Semantics | Java | PostgreSQL |
|---|---|---|
| Calendar date | `LocalDate` | `DATE` |
| Local time of day | `LocalTime` | `TIME WITHOUT TIME ZONE` |
| Date-time without time zone | `LocalDateTime` | `TIMESTAMP WITHOUT TIME ZONE` |
| Point in time with offset | `OffsetDateTime` | `TIMESTAMP WITH TIME ZONE` (`timestamptz`) |
| UTC point in time | `Instant` | Usually stored in `timestamptz` via supported conversion |
| Date-time with named zone | `ZonedDateTime` | Usually store instant and **zone name separately** if policy must be reconstructed |

JDBC 4.2 brings `java.time` types into typed `setObject`/`getObject`, though **the driver must support** the specific SQL type.

### 5.2. `LocalDate` Is Not an `Instant`

`LocalDate.of(2026, 11, 14)` holds only a calendar date, with no time or time zone. An absolute instant cannot be inferred without supplying time and zone.

### 5.3. `LocalDateTime` Has No Offset

```java
LocalDateTime appointment =
    LocalDateTime.of(2026, 11, 14, 9, 30);
```

It says "09:30 on Nov 14," without stating where. In multi-timezone applications, avoid implicitly interpreting `LocalDateTime` in the server's time zone.

### 5.4. `OffsetDateTime` Has an Offset

```java
OffsetDateTime paymentTime =
    OffsetDateTime.parse("2026-11-14T09:30:00+07:00");
```

It pinpoints an instant via the `+07:00` offset. An offset is not a time-zone region name: `+07:00` does not encode historical or future rules of `Asia/Ho_Chi_Minh`.

## 6. SQL `DATE`, `TIME`, `TIMESTAMP`, and `TIMESTAMPTZ`

### 6.1. `DATE`

```sql
CREATE TABLE app_calendar_entries (
    entry_id BIGINT PRIMARY KEY,
    due_date DATE NOT NULL
);
```

Used for calendar dates. Stores neither time nor time zone.

### 6.2. `TIME WITHOUT TIME ZONE`

```sql
opening_time TIME NOT NULL
```

Used for local time of day, e.g., store opens at `08:30`. It identifies neither a specific date nor an instant.

### 6.3. `TIMESTAMP WITHOUT TIME ZONE`

```sql
scheduled_local TIMESTAMP NOT NULL
```

Stores date-time without offset/zone. Fits local times when an external zone convention exists or data genuinely does not represent an instant.

### 6.4. `TIMESTAMP WITH TIME ZONE`

In PostgreSQL, abbreviated `TIMESTAMPTZ`:

```sql
occurred_at TIMESTAMPTZ NOT NULL
```

Stores an **absolute instant**. PostgreSQL normalizes the instant to UTC internally and formats output according to the session time zone. It **does not store the original zone name or offset** sent by the client.

Example:

```sql
SET TIME ZONE 'UTC';
SELECT TIMESTAMPTZ '2026-11-14 09:30:00+07';

SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT TIMESTAMPTZ '2026-11-14 09:30:00+07';
```

Two sessions can display the same instant in different local clock formats.

### 6.5. `TIMESTAMP` Is Not Equivalent to `TIMESTAMPTZ`

In PostgreSQL:

```sql
TIMESTAMP
```

is equivalent to `TIMESTAMP WITHOUT TIME ZONE`.

```sql
TIMESTAMP WITH TIME ZONE
```

is a different type. Never rely on a generic "timestamp" name and guess whether an offset is stored.

## 7. Mapping `java.time` with JDBC 4.2

Example table:

```sql
CREATE TABLE app_scheduled_events (
    event_id BIGINT PRIMARY KEY,
    event_date DATE,
    start_time TIME,
    scheduled_local TIMESTAMP,
    occurred_at TIMESTAMPTZ
);
```

### 7.1. Writing Date and Time

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;

public void insertEvent(
        Connection connection,
        long eventId,
        LocalDate eventDate,
        LocalTime startTime,
        LocalDateTime scheduledLocal,
        OffsetDateTime occurredAt) throws SQLException {

    String sql = """
        INSERT INTO app_scheduled_events
            (event_id, event_date, start_time,
             scheduled_local, occurred_at)
        VALUES (?, ?, ?, ?, ?)
        """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, eventId);
        statement.setObject(2, eventDate);
        statement.setObject(3, startTime);
        statement.setObject(4, scheduledLocal);
        statement.setObject(5, occurredAt);
        statement.executeUpdate();
    }
}
```

### 7.2. Reading into Java Types

```java
try (PreparedStatement statement = connection.prepareStatement("""
        SELECT event_date, start_time, scheduled_local, occurred_at
        FROM app_scheduled_events
        WHERE event_id = ?
        """)) {

    statement.setLong(1, 1001L);

    try (var result = statement.executeQuery()) {
        if (result.next()) {
            LocalDate eventDate =
                result.getObject("event_date", LocalDate.class);

            LocalTime startTime =
                result.getObject("start_time", LocalTime.class);

            LocalDateTime scheduledLocal =
                result.getObject("scheduled_local", LocalDateTime.class);

            OffsetDateTime occurredAt =
                result.getObject("occurred_at", OffsetDateTime.class);
        }
    }
}
```

### 7.3. Verify Driver Support

`getObject(column, LocalDate.class)` and `setObject(LocalDate)` follow JDBC 4.2. However, older drivers or DBMSs that do not support a given type may reject them. Check driver version, documentation, and integration tests against the real database.

With the PostgreSQL JDBC driver, `TIMESTAMPTZ` is typically read as `OffsetDateTime`; returned values are normalized to UTC offset. The driver does not preserve the sender's original zone name.

### 7.4. `Instant` via JDBC

`Instant` is an excellent domain choice for absolute points in time. However, direct support for `setObject(Instant)`/`getObject(Instant.class)` varies across drivers. A common compatibility bridge with legacy JDBC is:

```java
import java.sql.Timestamp;
import java.time.Instant;

Instant instant = Instant.now();
Timestamp timestamp = Timestamp.from(instant);

Instant restored = timestamp.toInstant();
```

When using `Timestamp` with PostgreSQL, understand the target SQL type and driver/session time-zone rules. Do not mix `Timestamp` representing `TIMESTAMP WITHOUT TIME ZONE` with `TIMESTAMPTZ` as though they shared identical semantics.

## 8. Time Zones, DST, and Appointment Data

This is where a mapping can **run without errors yet still be wrong for business rules**.

### 8.1. Instant vs. Wall-Clock Time

Examples:

- "Payment happened right now" → an **instant**.
- "Store opens at 09:00 every day" → a **local time**.
- "Appointment at 09:00 in Hanoi on Nov 14" → local date-time plus **zone `Asia/Ho_Chi_Minh`** if resolving to an instant.

Do not use the same SQL type merely because all three contain a time component.

### 8.2. Store Zone Name When Rules Must Be Reconstructed

When regional schedules must be reconstructed:

```sql
CREATE TABLE app_local_appointments (
    appointment_id UUID PRIMARY KEY,
    local_start TIMESTAMP NOT NULL,
    zone_id TEXT NOT NULL,
    resolved_instant TIMESTAMPTZ
);
```

`local_start` holds the local wall-clock time; `zone_id` holds `Asia/Ho_Chi_Minh`; `resolved_instant` (if needed) stores the resolved instant per rules at scheduling time.

In regions with DST, a `LocalDateTime` can fall into:

- **Gap:** a local hour that does not exist because clocks jumped forward.
- **Overlap:** a local hour that occurs twice because clocks turned back.

The application must choose an explicit resolution policy; storing `LocalDateTime` alone cannot tell which instant was chosen during an overlap.

### 8.3. `ZoneId` vs. `ZoneOffset`

```java
ZoneOffset.ofHours(7);           // +07:00
ZoneId.of("Asia/Ho_Chi_Minh");   // region name and zone rules
```

`ZoneOffset` is a fixed offset. `ZoneId` looks up historical and future rule transitions.

### 8.4. Never Use the Machine's Default Time Zone as a Contract

Calls such as:

```java
LocalDateTime.now()
```

depend on the JVM's default clock/zone. If a server moves regions or a container runs in UTC, generated values can diverge from expectations. For absolute instants, normally use:

```java
Instant.now()
```

and convert explicitly to a display zone when needed.

## 9. Querying Time Ranges Correctly

When filtering a day or month, use a **half-open** interval:

```sql
WHERE occurred_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
```

This avoids guessing what microsecond/nanosecond fraction constitutes "the end of the day."

### 9.1. Create Month Boundaries in the Business Zone

If reporting a Vietnam month, compute both boundaries in `Asia/Ho_Chi_Minh` and pass the corresponding instants, or write explicitly:

```sql
WHERE occurred_at >=
      TIMESTAMP '2026-11-01 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
  AND occurred_at <
      TIMESTAMP '2026-12-01 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
```

### 9.2. Avoid Wrapping the Column in `DATE()` When Using Range Indexes

```sql
-- May prevent efficient use of an index on occurred_at:
WHERE occurred_at::date = DATE '2026-11-14'
```

With `TIMESTAMPTZ`, casting to `date` also depends on the session time zone. A half-open range with explicit time-zone boundaries is clearer and more index-friendly.

### 9.3. Sub-Second Precision

Java `Instant` has nanosecond precision. PostgreSQL `TIMESTAMP`/`TIMESTAMPTZ` supports up to microsecond precision (6 fractional digits). When writing from Java, the driver/database may round or truncate precision beyond column limits. If comparing timestamps after a round-trip, define storage precision and normalize in the application.

## 10. UUID: Mapping `java.util.UUID` to the Database

A UUID is a 128-bit identifier, typically represented as a string:

```text
550e8400-e29b-41d4-a716-446655440000
```

Java provides:

```java
UUID id = UUID.fromString(
    "550e8400-e29b-41d4-a716-446655440000"
);
```

### 10.1. PostgreSQL Has a Native `UUID` Type

```sql
CREATE TABLE app_documents (
    document_id UUID PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

There is no need to store UUIDs as `VARCHAR(36)` when the database has a native type supported by the application/driver.

### 10.2. Writing with `setObject`

```java
UUID documentId = UUID.randomUUID();

try (PreparedStatement statement = connection.prepareStatement("""
        INSERT INTO app_documents (document_id, title)
        VALUES (?, ?)
        """)) {

    statement.setObject(1, documentId);
    statement.setString(2, "Design notes");
    statement.executeUpdate();
}
```

With modern PostgreSQL JDBC drivers, `UUID` is supported directly for PostgreSQL `uuid` columns.

### 10.3. Reading with `getObject`

```java
try (PreparedStatement statement = connection.prepareStatement("""
        SELECT document_id, title
        FROM app_documents
        WHERE document_id = ?
        """)) {

    statement.setObject(1, documentId);

    try (var result = statement.executeQuery()) {
        if (result.next()) {
            UUID id = result.getObject("document_id", UUID.class);
            String title = result.getString("title");
        }
    }
}
```

### 10.4. When Drivers Lack Native UUID Support

For databases/drivers that do not map `UUID` directly:

```java
statement.setString(1, documentId.toString());
```

and when reading:

```java
UUID id = UUID.fromString(result.getString("document_id"));
```

Only use string form if the actual SQL type is a compatible string or the database supports explicit conversion. Never send a UUID string into a binary column without a defined encoding rule.

## 11. UUIDs Across Different DBMSs

| Database | Common type | Java |
|---|---|---|
| PostgreSQL | `UUID` | `UUID` |
| SQL Server | `uniqueidentifier` | `UUID` or `String`, depending on driver |
| MySQL | Commonly `BINARY(16)` or `CHAR(36)`; newer versions have `UUID_TO_BIN`/`BIN_TO_UUID` | `UUID`, `byte[]`, or `String` via explicit mapping |
| Oracle | Commonly `RAW(16)` or `VARCHAR2(36)` by design | `UUID`, `byte[]`, or `String` |

### 11.1. `CHAR(36)` Is Readable but Uses More Space

The standard UUID string is 36 characters (including hyphens). It is easy to inspect in SQL clients, but uses more bytes than 16-byte binary and requires consistent casing and canonical formatting.

### 11.2. `BINARY(16)` Saves Space, but Byte Order Must Agree

When storing UUIDs in binary, all components must agree on:

- Byte order.
- How UUIDs convert to and from 16 bytes.
- Whether a DB-version byte-swap transformation is used.
- Compatibility across Java, migrations, backups, and other services.

Do not write a custom `ByteBuffer` byte swap and assume it matches MySQL's `UUID_TO_BIN(uuid, swap_flag)`. If using binary, define **a single canonical encoding standard** and run round-trip tests with fixed UUID vectors.

### 11.3. Random UUIDs and Index Ordering

`UUID.randomUUID()` generally generates random UUID v4 values. When used as a primary key on very large write-heavy tables, random values can scatter B-tree inserts compared to sequential keys.

Some systems use time-ordered UUIDs such as UUID v7 when supported by libraries, databases, and application contracts. Do not change UUID versions arbitrarily because it affects compatibility, generation, and predictability/security policies.

### 11.4. UUIDs Are Not Secrets or Automatic Auth Tokens

A UUID is an identifier. Knowing a UUID must not implicitly grant access to a record; the system still has to enforce authorization. UUID v4 is harder to guess than sequential integers, but it does not replace access control.

## 12. Large Data: Distinguish BLOB, CLOB, and Large Result Sets

"Large data" in JDBC can refer to two different problems:

1. **One large value:** an 80 MB PDF, an image, or a long document body.
2. **Many result rows:** a query returning millions of small records.

These two problems have different fetching and memory management mechanisms.

### 12.1. Common SQL Types

| Kind | PostgreSQL | MySQL | SQL Server | Oracle |
|---|---|---|---|---|
| Binary | `BYTEA`, Large Object (OID) | `BLOB`, `LONGBLOB` | `VARBINARY(MAX)` | `BLOB`, `RAW` depending on size |
| Large text | `TEXT` | `TEXT`, `MEDIUMTEXT`, `LONGTEXT` | `VARCHAR(MAX)`, `NVARCHAR(MAX)` | `CLOB`, `NCLOB` |

Type names are general; size limits, encodings, and how drivers transfer data vary.

### 12.2. BLOB and CLOB Are Different

- **BLOB** (*Binary Large Object*): raw binary bytes with no character encoding assumption.
- **CLOB** (*Character Large Object*): text handled according to database character/encoding rules.
- **NCLOB**: national/Unicode character text in DBMSs with a distinct type.

A PDF, ZIP, or image is binary. A large HTML/JSON/plain-text document is character data if you want the database to treat it as text.

Never read a binary file as a `String` using a default charset; bytes can be altered and the file corrupted.

## 13. PostgreSQL: `BYTEA` vs. Large Objects

PostgreSQL has two common binary storage approaches:

### 13.1. `BYTEA`

```sql
CREATE TABLE app_attachments (
    attachment_id UUID PRIMARY KEY,
    file_name TEXT NOT NULL,
    content_type TEXT NOT NULL,
    content BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

`BYTEA` stores a byte sequence inside an SQL value. PostgreSQL uses TOAST internally to handle large values when appropriate.

For moderately sized files that need to be committed/backed up atomically with the row, `BYTEA` is usually the simpler choice.

### 13.2. Large Objects (LO) Using OIDs

PostgreSQL Large Objects are a separate mechanism where objects are referenced by **OID** and manipulated via the Large Object API. This suits certain very large files or positional/streaming access needs.

Key points:

- The OID in the application table is a **reference** to the Large Object, not the binary bytes themselves.
- The Large Object API is bound to transactions; operations require an active connection/transaction.
- Deleting the referencing row does not automatically delete the Large Object by default. Cleanup via `lo_unlink` is needed to prevent orphans.
- Backups, restores, permissions, and migrations must account for Large Object data.
- PostgreSQL Large Objects have different limits/details than `BYTEA`; choose based on actual sizes and access patterns.

### 13.3. Do Not Confuse `OID` with `BYTEA`

`BYTEA` is the byte content. `OID` in the Large Object model is an identifier pointing to storage elsewhere. Storing an OID integer in a column does not guarantee the file uploaded intact or remains readable if the LO was unlinked.

### 13.4. Choosing Between Database and Object Storage

For very large images/videos or CDN delivery, object storage may fit better than storing blobs inside the database. The database then stores metadata such as:

```text
attachment_id
object_key
content_type
size_bytes
checksum
created_at
owner_id
```

You must design consistency between uploading the object and recording metadata: upload succeeding while DB fails, or DB committing before upload fails, both require retry/cleanup workflows. Never treat two external systems as a single SQL transaction.

## 14. Writing Large Binary Data with `setBinaryStream`

If a file already has an `InputStream`, you do not need to load it all into a `byte[]` before inserting.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.util.UUID;

public void insertAttachment(
        Connection connection,
        UUID attachmentId,
        String fileName,
        String contentType,
        Path file) throws Exception {

    String sql = """
        INSERT INTO app_attachments
            (attachment_id, file_name, content_type, content)
        VALUES (?, ?, ?, ?)
        """;

    long size = Files.size(file);

    try (InputStream input = Files.newInputStream(file);
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setObject(1, attachmentId);
        statement.setString(2, fileName);
        statement.setString(3, contentType);
        statement.setBinaryStream(4, input, size);

        statement.executeUpdate();
    }
}
```

This example uses `BYTEA` with the PostgreSQL JDBC driver. Streaming support, buffering, and length overloads can differ across drivers; test with realistic file sizes.

### 14.1. Why Can `setBytes` Consume Too Much Memory?

```java
byte[] bytes = Files.readAllBytes(file);
statement.setBytes(4, bytes);
```

`Files.readAllBytes` allocates a single array holding the **entire file** on the heap. Under concurrent uploads, memory usage grows roughly as:

```text
concurrent uploads × size per file
```

`setBinaryStream` passes an input stream, avoiding forcing full `byte[]` materialization at the application layer. However, drivers may buffer internally; do not assume every driver is zero-copy or RAM-free.

### 14.2. Length and InputStream

Modern JDBC provides `setBinaryStream(index, stream, long length)`. When the exact size is known, pass the matching length. If stream length is unknown upfront, other overloads exist, though driver support must be checked.

Never declare a length smaller than the actual data or larger than the readable bytes; this can cause truncated writes, errors, or hangs waiting for data.

### 14.3. Empty Files and NULL Are Different

- `byte[0]` or a 0-byte stream: **empty binary**.
- SQL `NULL`: no binary value.

If an attachment is required, use `NOT NULL` and enforce `size > 0` per policy. Do not use `NULL` to represent an empty file unless specified by contract.

## 15. Reading Large Binary Data with `getBinaryStream`

No need to call `getBytes` for large files:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.util.UUID;

public void downloadAttachment(
        Connection connection,
        UUID attachmentId,
        Path destination) throws Exception {

    String sql = """
        SELECT content
        FROM app_attachments
        WHERE attachment_id = ?
        """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setObject(1, attachmentId);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                throw new IllegalArgumentException("Attachment not found");
            }

            try (InputStream input = result.getBinaryStream("content")) {
                if (input == null) {
                    throw new IllegalStateException("Attachment content is NULL");
                }

                Files.copy(input, destination);
            }
        }
    }
}
```

### 15.1. Stream Lifecycle Is Tied to Result/Driver

Read the stream **before closing `ResultSet` and `Statement`**. Many drivers do not guarantee a stream remains readable after the result set or connection closes.

Closing order in the example:

```text
InputStream
    ↓ close
ResultSet
    ↓ close
PreparedStatement
    ↓ close
Connection (if the method owns the connection)
```

`try-with-resources` closes resources in reverse declaration order.

### 15.2. Do Not Load Everything Into Heap Unnecessarily

```java
byte[] allBytes = result.getBytes("content");
```

is convenient for small files, but allocates an array holding the entire payload. For large files, high download concurrency, or chunked processing, `getBinaryStream` is better suited.

### 15.3. Validate Paths and File Writes

The example above assumes `destination` is safely constructed by the application. In real applications:

- Never derive filesystem paths blindly from user-supplied filenames.
- Prevent path traversal (`../`).
- Write to a temporary location and rename upon completion if partial files must be avoided.
- Verify checksums/sizes where appropriate.
- Close streams on error.

## 16. Large Text: `TEXT`, CLOB, and `Reader`

For large text payloads, use `TEXT` (PostgreSQL), `CLOB`, or an equivalent text type:

```sql
CREATE TABLE app_document_text (
    document_id UUID PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL
);
```

### 16.1. Writing Text with `setString`

For moderately sized text:

```java
statement.setString(1, body);
```

is clear and sufficient.

### 16.2. Writing Large Text with `setCharacterStream`

```java
try (java.io.Reader reader =
        Files.newBufferedReader(path, java.nio.charset.StandardCharsets.UTF_8);
     PreparedStatement statement = connection.prepareStatement("""
        INSERT INTO app_document_text (document_id, title, body)
        VALUES (?, ?, ?)
        """)) {

    statement.setObject(1, documentId);
    statement.setString(2, title);
    statement.setCharacterStream(3, reader);
    statement.executeUpdate();
}
```

**Note:** `Files.size(path)` returns **bytes**, whereas `setCharacterStream` length overloads expect **character count**. Never pass byte length as character length for multi-byte UTF-8 text.

If length must be passed, compute the exact character count per API/driver contract, or use the length-less overload if supported by the driver. More simply, if reading via `Reader` without needing length:

```java
statement.setCharacterStream(3, reader);
```

### 16.3. Reading Large Text with `getCharacterStream`

```java
try (PreparedStatement statement = connection.prepareStatement("""
        SELECT body
        FROM app_document_text
        WHERE document_id = ?
        """)) {

    statement.setObject(1, documentId);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            try (java.io.Reader reader =
                    result.getCharacterStream("body")) {
                if (reader != null) {
                    try (var writer = Files.newBufferedWriter(
                            destination,
                            java.nio.charset.StandardCharsets.UTF_8)) {
                        char[] buffer = new char[8192];
                        int count;
                        while ((count = reader.read(buffer)) != -1) {
                            writer.write(buffer, 0, count);
                        }
                    }
                }
            }
        }
    }
}
```

`Reader` reads characters, while `InputStream` reads bytes. Use the right abstraction to avoid broken manual decoding/encoding.

### 16.4. `CLOB` and `TEXT` Are Not Always Used Identically

PostgreSQL `TEXT` is a character string type; JDBC drivers may expose it via `String`/`Reader`. Other DBMSs have dedicated LOB types and `Clob`/`NClob` APIs. Use what your driver supports rather than assuming every `TEXT` column must call `getClob`.

## 17. `Blob`, `Clob`, and Freeing LOBs

JDBC defines `Blob` and `Clob` interfaces for LOB data:

```java
Blob blob = result.getBlob("content");
```

or:

```java
Clob clob = result.getClob("body");
```

After use, you may need to call:

```java
blob.free();
clob.free();
```

### 17.1. Example Reading a Blob

```java
try (PreparedStatement statement = connection.prepareStatement("""
        SELECT content
        FROM app_blob_files
        WHERE file_id = ?
        """)) {

    statement.setObject(1, fileId);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            Blob blob = result.getBlob("content");
            if (blob != null) {
                try {
                    try (InputStream input = blob.getBinaryStream()) {
                        Files.copy(input, destination);
                    }
                } finally {
                    blob.free();
                }
            }
        }
    }
}
```

### 17.2. `Blob` Does Not Automatically Guarantee Full Streaming

Drivers may still buffer, stage temporary data, or implement custom handling. To control memory, consult driver documentation and test with realistic file sizes. Using `getBinaryStream` expresses streaming intent better than `getBytes`.

### 17.3. `free()` Differs from `close()`

`Blob`/`Clob` are JDBC interfaces with a `free()` method to release underlying LOB resources. Streams obtained from a LOB have their own `close()`. Close streams and free LOBs in the order expected by your driver.

## 18. `fetchSize` for Many Rows vs. Streaming One Large Column

Suppose a query returns 5 million records, each with 4 small columns. The core problem is **many rows**.

```java
statement.setFetchSize(500);
```

can help the driver fetch rows in batches under supported conditions.

Conversely, a single row with a 500 MB `content BYTEA` column is **one large value**. `fetchSize=500` does not split that value into 500 chunks. You must read the column stream (`getBinaryStream`) or use an appropriate Large Object API.

| Problem | Mechanism to examine |
|---|---|
| Millions of small rows | `fetchSize`, cursor/server-side fetching, paging |
| One row with a large BLOB | `getBinaryStream`, `setBinaryStream`, LOB API |
| One row with a large CLOB | `getCharacterStream`, `setCharacterStream`, `Clob` |
| Many large BLOBs across many rows | Combine batch fetching and per-value streaming with tight resource management |

## 19. Streaming a ResultSet with PostgreSQL JDBC

With pgJDBC, a common setup to enable server-side cursor/batched fetching is:

- Disable autocommit (`connection.setAutoCommit(false)`).
- Use `TYPE_FORWARD_ONLY`.
- Use `CONCUR_READ_ONLY` when read-only.
- Call `setFetchSize(n)` with `n > 0`.
- Keep the connection/transaction alive while iterating the entire result set.

Example:

```java
String sql = """
    SELECT invoice_id, amount
    FROM app_invoice_amounts
    ORDER BY invoice_id
    """;

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        try (PreparedStatement statement = connection.prepareStatement(
                sql,
                ResultSet.TYPE_FORWARD_ONLY,
                ResultSet.CONCUR_READ_ONLY)) {

            statement.setFetchSize(500);

            try (ResultSet result = statement.executeQuery()) {
                while (result.next()) {
                    long id = result.getLong("invoice_id");
                    BigDecimal amount = result.getBigDecimal("amount");
                    processInvoice(id, amount);
                }
            }
        }

        connection.commit();
    } catch (Exception failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

### 19.1. `fetchSize` Is Not `LIMIT`

`setFetchSize(500)` is a JDBC driver fetch hint/configuration; it does not rewrite SQL to `LIMIT 500`, does not cap total rows processed, and does not alter filter predicates.

### 19.2. Long Transactions Have Costs

To continue fetching across batches via a server-side cursor, the transaction must stay alive. For huge result sets, this holds snapshots and connections longer. Avoid slow processing or calling external services inside an open transaction unless necessary.

### 19.3. Compatibility with Other Drivers

MySQL/SQL Server/Oracle drivers have different fetch, streaming, and configuration mechanisms. Never copy pgJDBC settings blindly to other drivers. Check driver docs and verify with metrics and memory profiling.

## 20. Transactions, Autocommit, and Connection Pools

By default, JDBC typically opens connections with `autoCommit=true`. Each statement commits automatically per driver/database rules.

### 20.1. Transactions Coordinate Multi-Type Writes Together

For example, recording an invoice with amount, date, UUID, and metadata:

```java
connection.setAutoCommit(false);

try {
    // Insert invoice (UUID, BigDecimal, LocalDate...)
    // Insert attachment metadata...
    // Insert audit row...

    connection.commit();
} catch (Exception e) {
    connection.rollback();
    throw e;
}
```

A transaction guarantees SQL writes commit or roll back together. However, if the application uploads a file to external object storage, an SQL transaction **does not automatically roll back the object**. You need sagas/outboxes or explicit cleanup/retry workflows.

### 20.2. Returning Connections to the Pool

In a connection pool, `connection.close()` normally returns the logical connection to the pool. Before returning it:

- Ensure the transaction has committed or rolled back.
- Close statements/result sets/streams/LOBs.
- Do not retain cursors or streams tied to the connection.
- Ensure the connection is not left in an unexpected isolation level, schema, time zone, or autocommit state; pools/frameworks often reset some properties, but never rely on unguaranteed resets.

### 20.3. Do Not Mutate Session Time Zone Casually on Pooled Connections

If one request runs:

```sql
SET TIME ZONE 'Asia/Ho_Chi_Minh';
```

and the connection returns to the pool without properly resetting session state, subsequent requests can inherit an unexpected time zone. Better options:

- Configure a standard time zone for the pool/database.
- Pass explicit offsets/zones in parameters.
- Reset session state if the application truly must change it.

## 21. Comprehensive Practice Table Design

The PostgreSQL table below illustrates these data types in an application:

```sql
CREATE TABLE app_media_records (
    record_id UUID PRIMARY KEY,
    amount NUMERIC(19, 4) NOT NULL
        CHECK (amount >= 0),
    business_date DATE,
    local_start_time TIME,
    scheduled_local TIMESTAMP,
    occurred_at TIMESTAMPTZ,
    zone_id TEXT,
    file_name TEXT,
    content_type TEXT,
    content BYTEA,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

### 21.1. Column Meanings

| Column | SQL type | Java |
|---|---|---|
| `record_id` | `UUID` | `UUID` |
| `amount` | `NUMERIC(19,4)` | `BigDecimal` |
| `business_date` | `DATE` | `LocalDate` |
| `local_start_time` | `TIME` | `LocalTime` |
| `scheduled_local` | `TIMESTAMP` | `LocalDateTime` |
| `occurred_at` | `TIMESTAMPTZ` | `OffsetDateTime` or `Instant` via matching mapping |
| `zone_id` | `TEXT` | `ZoneId`/`String` |
| `content` | `BYTEA` | `InputStream`/`byte[]` |
| `description` | `TEXT` | `String`/`Reader` |
| `created_at` | `TIMESTAMPTZ` | `OffsetDateTime`/`Instant` |

### 21.2. Why Have Both `scheduled_local` and `occurred_at`?

A record can have both an intended schedule on a local wall clock and an actual instant when it occurred. They have **different semantics** and need separate types. Avoid converting everything to `TIMESTAMP` or everything to `TIMESTAMPTZ` merely to simplify mapping.

### 21.3. Not Every Column Should Be Nullable

`business_date` and `occurred_at` can be null if business rules allow them to be initially unset. `amount`/`record_id` are required. Use `NOT NULL`/`CHECK` per contract so the database protects data, while validating in the application to return clear errors.

## 22. Java Domain Model and Repository Mapping

A Java record can represent the domain model:

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.OffsetDateTime;
import java.util.UUID;

public record MediaRecord(
    UUID recordId,
    BigDecimal amount,
    LocalDate businessDate,
    LocalTime localStartTime,
    LocalDateTime scheduledLocal,
    OffsetDateTime occurredAt,
    String zoneId,
    String fileName,
    String contentType
) {}
```

### 22.1. Mapping a Row

```java
private MediaRecord mapRow(ResultSet result) throws SQLException {
    return new MediaRecord(
        result.getObject("record_id", UUID.class),
        result.getBigDecimal("amount"),
        result.getObject("business_date", LocalDate.class),
        result.getObject("local_start_time", LocalTime.class),
        result.getObject("scheduled_local", LocalDateTime.class),
        result.getObject("occurred_at", OffsetDateTime.class),
        result.getString("zone_id"),
        result.getString("file_name"),
        result.getString("content_type")
    );
}
```

### 22.2. Nullable Fields

Getters returning reference types can return `null`. If the domain forbids a `null` `businessDate`, check it and raise a contextual data error instead of letting `null` propagate across layers.

```java
LocalDate businessDate =
    result.getObject("business_date", LocalDate.class);

if (businessDate == null) {
    throw new SQLException("business_date is required");
}
```

### 22.3. Do Not Turn Every SQL Type Into String

A repository pattern like:

```java
String amount = result.getString("amount");
String occurredAt = result.getString("occurred_at");
String recordId = result.getString("record_id");
```

may look convenient for display, yet destroys type contracts in the domain, invites inconsistent re-parsing, and couples calculations/comparisons to formatting.

Map to proper Java types **right at the persistence boundary**.

## 23. Batch Inserts with Typed Data

When inserting many small records, use JDBC batching instead of executing row by row:

```java
String sql = """
    INSERT INTO app_invoice_amounts
        (invoice_id, currency_code, amount)
    VALUES (?, ?, ?)
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (InvoiceAmount item : items) {
        statement.setLong(1, item.invoiceId());
        statement.setString(2, item.currencyCode());
        statement.setBigDecimal(3, item.amount());
        statement.addBatch();
    }

    int[] counts = statement.executeBatch();
}
```

### 23.1. Batches and Transactions

Batching efficiently sends multiple executions of a statement, but does not automatically define the business transaction. If all-or-nothing is required, still manage the transaction:

```java
connection.setAutoCommit(false);
try {
    // addBatch / executeBatch
    connection.commit();
} catch (SQLException e) {
    connection.rollback();
    throw e;
}
```

### 23.2. Batches May Need Chunking

An enormous batch can pressure driver memory, packet sizes, transactions, and WAL/redo logs. Pick batch sizes experimentally—such as a few hundred or a few thousand rows—based on driver and row size.

### 23.3. Never Blindly Batch Huge BLOBs

If each row carries a large file, a batch may hold many streams/values concurrently. You may need to write per file or in small groups, managing streams and transactions appropriately.

## 24. Handling SQL NULL Properly for These Types

SQL `NULL` is not `0`, an empty string, a sentinel date, or an all-zero UUID.

### 24.1. Writing NULL with JDBC

```java
statement.setNull(1, java.sql.Types.NUMERIC);
statement.setNull(2, java.sql.Types.DATE);
statement.setNull(3, java.sql.Types.TIMESTAMP_WITH_TIMEZONE);
statement.setNull(4, java.sql.Types.OTHER); // For UUID depending on driver/database.
statement.setNull(5, java.sql.Types.BLOB);
```

`Types.OTHER` for UUID may be needed with PostgreSQL JDBC depending on the driver; if the driver supports `setObject(index, null, sqlType)` cleanly, use explicit mapping. Classic JDBC lacks a dedicated `Types.UUID` constant.

### 24.2. Reading Nullable `BigDecimal`, `UUID`, and Date/Time

```java
BigDecimal amount = result.getBigDecimal("amount");
UUID externalId = result.getObject("external_id", UUID.class);
LocalDate dueDate = result.getObject("due_date", LocalDate.class);
OffsetDateTime occurredAt =
    result.getObject("occurred_at", OffsetDateTime.class);
```

Values can be Java `null` on SQL `NULL`.

### 24.3. `wasNull()` with Primitive Types

```java
long optionalId = result.getLong("optional_id");
boolean isNull = result.wasNull();
```

Call `wasNull()` immediately after the corresponding primitive getter; calling another getter beforehand switches the status to that newly read column.

## 25. Schema Verification and Round-Trip Testing

Correct mapping is not just one-way writing. Verify the full **round-trip**:

```text
Java value
   │ setObject / setBigDecimal / stream
   ▼
SQL storage
   │ getObject / getBigDecimal / stream
   ▼
Restored Java value
```

### 25.1. Decimal Round-Trip

Verify:

- Are values numerically equal (`compareTo == 0`)?
- Does scale after reading match expectations?
- Is there unexpected rounding or overflow?
- Are negative, zero, and null values handled properly?

### 25.2. Date/Time Round-Trip

Verify:

- `LocalDate` does not shift calendar days.
- `LocalTime` does not receive an implicit zone.
- `LocalDateTime` preserves exact wall-clock values.
- `OffsetDateTime` restores the same instant (`toInstant()` matches), even if PostgreSQL does not retain the original offset.
- Fractional second precision matches column limits.

### 25.3. UUID Round-Trip

Compare:

```java
originalUuid.equals(restoredUuid)
```

If stored in binary, verify fixed UUID test vectors and byte sequences across every language/driver.

### 25.4. Binary Round-Trip

Compare:

- Byte count.
- SHA-256 checksum.
- Content type/metadata.
- Ability to read the stream while the result set remains open.
- Behavior with empty files and large files.

Do not merely check "insert returned 1 row" and conclude the file is uncorrupted.

## 26. Testing Against Real PostgreSQL

Several mappings depend on the driver. Unit tests mocking `ResultSet` alone cannot catch:

- Driver returning `OffsetDateTime` in UTC.
- PostgreSQL `NUMERIC(p,s)` rounding or overflow.
- Incompatible UUID mapping.
- Fetch size failing to create a server-side cursor due to autocommit.
- BLOB stream closing when `ResultSet` closes.
- Session time zone changing `timestamptz` display output.

### 26.1. Minimum Integration Tests

A test suite should:

1. Create a temporary schema or dedicated test database.
2. Write `BigDecimal("123.4500")`, read back, and verify precision/scale per contract.
3. Write `LocalDate`, `LocalDateTime`, and non-UTC `OffsetDateTime`.
4. Change session `TimeZone` and confirm the instant stays unchanged.
5. Write/read fixed UUIDs.
6. Stream-upload and stream-download large binaries and compare checksums.
7. Test SQL `NULL` separately from `0`.
8. Verify connections/transactions/streams close cleanly on exception.

### 26.2. Checking Session Time Zone

PostgreSQL example:

```sql
SHOW TIME ZONE;

SELECT
    TIMESTAMPTZ '2026-11-14 09:30:00+07' AS event_time,
    TIMESTAMPTZ '2026-11-14 09:30:00+07'
        AT TIME ZONE 'UTC' AS utc_local_time;
```

`event_time` displays in the session's time zone; `AT TIME ZONE 'UTC'` returns the corresponding UTC local timestamp.

### 26.3. Inspecting JDBC Metadata

JDBC provides `DatabaseMetaData` and `ResultSetMetaData` to inspect driver/database behavior:

```java
var metadata = connection.getMetaData();
System.out.println(metadata.getDatabaseProductName());
System.out.println(metadata.getDatabaseProductVersion());
System.out.println(metadata.getDriverName());
System.out.println(metadata.getDriverVersion());
```

This is useful when mapping behavior differs between dev and production environments.

## 27. Driver Differences to Remember

| Scenario | PostgreSQL JDBC | Other DBMS Drivers |
|---|---|---|
| `NUMERIC` ↔ `BigDecimal` | Standard support, generally stable | Usually supported, check precision/scale |
| `DATE` ↔ `LocalDate` | JDBC 4.2 supported | Depends on driver/version |
| `TIMESTAMP` ↔ `LocalDateTime` | Supported | Depends on driver |
| `TIMESTAMPTZ` ↔ `OffsetDateTime` | Supported; returned values normalized to UTC | Type names and behavior differ |
| UUID | Native PostgreSQL `uuid` ↔ `UUID` | May require String/BINARY/RAW |
| Large binary | `BYTEA` or Large Object API | Dedicated BLOB/VARBINARY/LOB |
| Server-side fetch | Positive fetch size and matching transaction | Configuration can differ completely |

### 27.1. Do Not Test on H2 and Extrapolate to PostgreSQL

In-memory databases are handy for logic tests, but cannot replace integration tests for verifying:

- `TIMESTAMPTZ` and time zones.
- Native UUID types.
- BLOB/LOBs and streams.
- Numeric precision.
- Fetch sizes / server cursors.

### 27.2. Driver Version Is Part of the Deployment Contract

Pin JDBC driver versions in dependency management. A driver upgrade can alter type conversions, time-zone behavior, or buffering. Run round-trip tests before major upgrades.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `double` for money | Cumulative decimal error | `BigDecimal` + SQL `NUMERIC` |
| `new BigDecimal(0.1)` | Injects binary error into decimal | `new BigDecimal("0.1")` |
| Forgetting to reassign `add` | Total remains unchanged | `total = total.add(value)` |
| Using `equals` across different scales | `1.0` != `1.00` | `compareTo` for numeric equality |
| Unspecified default rounding | Violates financial rules | Specify `RoundingMode` |
| Relying solely on `NUMERIC(p,s)` | Unintended rounding/overflow | Validate precision, scale, range |
| Using `getDouble` for `NUMERIC` | Loss of precision | `getBigDecimal` |
| Using `LocalDateTime` for global instants | Missing instant/zone | `OffsetDateTime`/`Instant` + `TIMESTAMPTZ` |
| Assuming `TIMESTAMPTZ` stores zone name | Loses zone ID | Store `ZoneId` separately if needed |
| Using `TIMESTAMP` instead of `TIMESTAMPTZ` casually | Wrong time interpretation | Choose by wall-clock vs. instant |
| Relying on JVM time zone | Results differ across environments | Explicit zone, configure session |
| Casting `TIMESTAMPTZ` to date without zone | Report date shifts | Specify time zone first |
| Using `double`/`long` for timestamps without units | Off by factor of 1000 | Document seconds/milliseconds |
| Reading UUID as `String` arbitrarily | Parse/format errors | Native `UUID` or canonical format |
| Storing binary UUID without byte-order agreement | Services read different UUIDs | Standardize encoding and test vectors |
| Using UUID as authorization | Unauthorized access | Enforce independent access checks |
| `readAllBytes()` on large files | Heap spikes | `InputStream`/streaming |
| `getBytes()` on huge BLOBs | Huge array allocation | `getBinaryStream()` |
| Closing `ResultSet` before finishing stream | Stream fails or closes | Read stream within `ResultSet` scope |
| Forgetting `Blob.free()` / closing streams | Resource leaks | Explicit lifecycle management |
| Reading PDF with `Reader` | Charset corrupts bytes | Use binary stream |
| Using `fetchSize` to stream a BLOB | Confuses two mechanisms | Batch fetch for rows; stream for one value |
| Assuming `setFetchSize` always creates a cursor | Driver may buffer all rows | Verify driver/autocommit/fetch conditions |
| Holding transactions during slow API calls | Holds connections/snapshots/locks | Short batches, decouple side effects |
| Closing connection without commit/rollback | Pool receives dirty state | End transactions explicitly |
| Testing only with mocks | Misses driver differences | Integration tests against real DB |

## 29. Self-Practice Exercises

The following exercises use PostgreSQL, JDBC, and Java. SQL schema items can be run on a separate test database; Java snippets are standalone excerpts requiring a valid `Connection` and corresponding JDBC driver.

### Exercise 1 — Choose Money Types

A column stores selling prices with up to 10 digits before the decimal point and 2 digits after. Choose the appropriate SQL and Java types.

### Exercise 2 — Why Not Use double?

Explain why `new BigDecimal(0.1)` can differ from `new BigDecimal("0.1")`. Write the proper initialization for API input `"19.95"`.

### Exercise 3 — Precision and Scale

How many digits before the decimal point does `NUMERIC(12,2)` allow at most? Does `9999999999.99` fit?

### Exercise 4 — Rounding

For `10.245`, compare `HALF_UP` and `HALF_EVEN` at scale 2. When is `UNNECESSARY` used?

### Exercise 5 — Comparing BigDecimal

What does `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` return? Which method checks numeric equality?

### Exercise 6 — JDBC Money

Write two lines of JDBC to write and read a `NUMERIC` column with the proper Java type.

### Exercise 7 — SQL NULL and Zero

A `discount_amount` column is nullable. Distinguish SQL `NULL` from `0.00` when reading via `getBigDecimal`.

### Exercise 8 — Choose Date/Time Types

Choose Java and SQL types for:

1. Date of birth.
2. Store opening hour.
3. Appointment at 09:00 without a known zone yet.
4. Payment timestamp occurring globally.

### Exercise 9 — `TIMESTAMP` vs. `TIMESTAMPTZ`

How do the two types differ in PostgreSQL? Why does `TIMESTAMPTZ` not retain the name `Asia/Ho_Chi_Minh`?

### Exercise 10 — JDBC 4.2

Write `setObject` and `getObject` mappings for `LocalDate`, `LocalTime`, `LocalDateTime`, and `OffsetDateTime`.

### Exercise 11 — Instant

A domain application uses `Instant`. Write a bridge via `java.sql.Timestamp` and note what to watch out for regarding the target SQL type.

### Exercise 12 — Time Zone

A report needs transactions in November 2026 in Vietnam time. Write a half-open range condition for `occurred_at TIMESTAMPTZ`.

### Exercise 13 — DST

Why might storing only `LocalDateTime` for an appointment in a DST region be insufficient? State the meaning of gap and overlap.

### Exercise 14 — UUID

Write SQL to create a PostgreSQL table with a UUID primary key and Java to insert a UUID using `setObject`.

### Exercise 15 — Binary UUID

If MySQL stores UUIDs as `BINARY(16)`, why must services agree on byte order? State the risk if one service uses a different rule.

### Exercise 16 — Storing Binary Files

Distinguish `BYTEA` from PostgreSQL Large Objects (OID). When deleting a row referencing an OID, what must be managed?

### Exercise 17 — `setBytes` vs. `setBinaryStream`

A 150 MB file must be uploaded. Why can `Files.readAllBytes` pressure the heap? Write the streaming upload approach.

### Exercise 18 — Reading BLOBs

Write a JDBC skeleton reading a binary column to a file with `getBinaryStream`. Why must the stream be read before closing `ResultSet`?

### Exercise 19 — Large Text

Distinguish `InputStream` and `Reader`. When writing UTF-8 text via `setCharacterStream`, why can you not pass `Files.size()` (bytes) as character length?

### Exercise 20 — `Blob.free`

How does `Blob.free()` differ from `InputStream.close()`? When using `getBlob`, must both be managed?

### Exercise 21 — Fetch Size

A query returns 5 million small rows. What does `setFetchSize(500)` help with? Why is it not `LIMIT 500`?

### Exercise 22 — One Large BLOB

One row contains a 500 MB BLOB. Does `setFetchSize(500)` split that BLOB into 500 parts? Which API is needed?

### Exercise 23 — pgJDBC Server-Side Fetch

List the common conditions for pgJDBC to use cursor-based fetching with a positive fetch size.

### Exercise 24 — Connection Pool

Why must a connection not be returned to the pool while still reading a stream from `ResultSet`? Why must you commit/roll back before returning it?

### Exercise 25 — Round-Trip Testing

Propose round-trip checks for `BigDecimal`, `OffsetDateTime`, `UUID`, and binary. Is checking only the inserted row count sufficient?

### Exercise 26 — Schema Design

Design a PostgreSQL table storing a UUID ID, `NUMERIC` money, business date, event instant, zone name, and attachment. Explain each column type.

### Exercise 27 — External Object Storage

The application uploads a file to object storage and then inserts SQL metadata. If the upload succeeds but SQL rolls back, what process is needed? Why does the DB transaction not delete the object automatically?

### Exercise 28 — Find the Mapping Bug

A repository calls `getString("amount")`, parses with `Double.parseDouble`, and then constructs `BigDecimal` from `double`. Identify the risks and rewrite it.

<details>
<summary>Answer Key and Solutions</summary>

**Exercise 1:** SQL `NUMERIC(12,2)`/`DECIMAL(12,2)`; Java `BigDecimal`. 12 total digits, 2 decimal digits.

**Exercise 2:** `double` is binary floating-point so 0.1 cannot be represented exactly. Use `new BigDecimal("19.95")`.

**Exercise 3:** 10 digits before the decimal point. `9999999999.99` fits exactly at the limit of `NUMERIC(12,2)`.

**Exercise 4:** `HALF_UP` yields `10.25`, `HALF_EVEN` yields `10.24`. `UNNECESSARY` is used when any rounding must be rejected.

**Exercise 5:** `equals` returns `false`; `compareTo(...) == 0` checks numeric equality.

**Exercise 6:**

```java
statement.setBigDecimal(1, new BigDecimal("125.75"));
BigDecimal amount = result.getBigDecimal("amount");
```

**Exercise 7:** `getBigDecimal` returns Java `null` for SQL `NULL`; it returns `BigDecimal.ZERO` or an actual 0 value for `0.00`. Do not automatically turn `null` into zero.

**Exercise 8:**

| Semantics | Java | SQL |
|---|---|---|
| Date of birth | `LocalDate` | `DATE` |
| Opening hour | `LocalTime` | `TIME` |
| Unzoned appointment | `LocalDateTime` | `TIMESTAMP` |
| Actual payment | `Instant`/`OffsetDateTime` | `TIMESTAMPTZ` |

If the appointment requires a specific region, store `ZoneId` as well.

**Exercise 9:** `TIMESTAMP` has no time zone; `TIMESTAMPTZ` represents an instant and displays per session time zone. PostgreSQL normalizes the instant and does not retain the original zone ID.

**Exercise 10:**

```java
statement.setObject(1, localDate);
statement.setObject(2, localTime);
statement.setObject(3, localDateTime);
statement.setObject(4, offsetDateTime);

LocalDate d = result.getObject(1, LocalDate.class);
LocalTime t = result.getObject(2, LocalTime.class);
LocalDateTime dt = result.getObject(3, LocalDateTime.class);
OffsetDateTime odt = result.getObject(4, OffsetDateTime.class);
```

The driver must support these mappings.

**Exercise 11:**

```java
Timestamp sqlTimestamp = Timestamp.from(instant);
Instant restored = sqlTimestamp.toInstant();
```

You must know whether the target column is `TIMESTAMPTZ` or `TIMESTAMP` and understand time-zone/driver behavior.

**Exercise 12:**

```sql
WHERE occurred_at >=
      TIMESTAMP '2026-11-01 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
  AND occurred_at <
      TIMESTAMP '2026-12-01 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
```

**Exercise 13:** A DST gap is a local time that does not exist; an overlap is a local time occurring twice. `ZoneId`/rules are needed to determine the instant.

**Exercise 14:**

```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    title TEXT NOT NULL
);
```

```java
statement.setObject(1, UUID.randomUUID());
```

**Exercise 15:** A binary UUID is 16 bytes; differing byte order turns the same UUID string into different 16-byte sequences, causing services to read different IDs or fail lookups. A single canonical encoding and test vector are needed.

**Exercise 16:** `BYTEA` holds bytes directly in an SQL value. Large Objects are referenced by OID and managed via a separate API; deleting the row does not automatically delete the LO, requiring `lo_unlink`/cleanup.

**Exercise 17:**

```java
try (InputStream input = Files.newInputStream(path);
     PreparedStatement statement = connection.prepareStatement(
         "INSERT INTO app_attachments (...) VALUES (...)")) {
    statement.setBinaryStream(1, input, Files.size(path));
    statement.executeUpdate();
}
```

`readAllBytes` allocates a 150 MB array per concurrent upload, easily pressuring heap/GC.

**Exercise 18:**

```java
try (ResultSet rs = statement.executeQuery()) {
    if (rs.next()) {
        try (InputStream in = rs.getBinaryStream("content")) {
            Files.copy(in, destination);
        }
    }
}
```

The stream may depend on the `ResultSet`/statement/connection; closing the result set early can prevent reading the rest of the stream.

**Exercise 19:** `InputStream` reads bytes; `Reader` reads characters. UTF-8 characters vary from 1–4 bytes, so byte length does not equal character count.

**Exercise 20:** `InputStream.close()` closes the read stream; `Blob.free()` releases LOB resources. When using `getBlob`, both closing the stream and calling `free` are usually required per driver contract.

**Exercise 21:** `fetchSize` hints how many rows the driver fetches per batch, avoiding buffering all rows at once when supported. It does not add `LIMIT` and does not reduce total rows returned.

**Exercise 22:** No. Fetch size batches rows; a single BLOB is one value. Use `getBinaryStream`/`setBinaryStream` or the appropriate Large Object API.

**Exercise 23:** With pgJDBC, you normally need `autoCommit=false`, a forward-only/read-only result set, a positive fetch size, and an open connection/transaction while reading.

**Exercise 24:** Streams depend on the result set/statement/connection; returning the connection to the pool may close or reuse it before reading finishes. You must end the transaction explicitly so the connection is not left in an unfinished state.

**Exercise 25:** For decimals compare `compareTo` and scale; for timestamps compare `Instant` and precision; for UUIDs compare `equals`; for binaries compare size and checksum. Insert row count alone does not verify content or type round-trips.

**Exercise 26:**

```sql
CREATE TABLE media_records (
    record_id UUID PRIMARY KEY,
    amount NUMERIC(19,4) NOT NULL,
    business_date DATE,
    occurred_at TIMESTAMPTZ,
    zone_id TEXT,
    content BYTEA
);
```

Java uses `UUID`, `BigDecimal`, `LocalDate`, `OffsetDateTime`/`Instant`, `ZoneId`/`String`, and `InputStream`.

**Exercise 27:** Cleanup/retry or outbox/saga logic is required to delete orphan objects if SQL fails; database transactions only manage changes inside the database and do not roll back external object storage.

**Exercise 28:** Risks: converting through `double` loses precision, repetitive text parsing depends on locale/formatting, and `BigDecimal` from `double` retains binary approximation error. Rewrite:

```java
BigDecimal amount = result.getBigDecimal("amount");
```

and write using `setBigDecimal`.

</details>

## 30. Type Selection and Mapping Checklist

Before deploying a new column or repository, confirm:

1. **Business semantics:** money, measurement, calendar date, local time, instant, ID, binary, or text?
2. **SQL type:** `NUMERIC(p,s)`, `DATE`, `TIMESTAMP`, `TIMESTAMPTZ`, `UUID`, `BYTEA`, `BLOB`, `TEXT`, or `CLOB`?
3. **Java type:** `BigDecimal`, `LocalDate`, `LocalTime`, `LocalDateTime`, `OffsetDateTime`, `Instant`, `UUID`, `InputStream`, `Reader`?
4. **Precision and scale:** limits, rounding, rejecting, or accepting extra fractional digits?
5. **Time zone:** local wall-clock or instant? Must `ZoneId` be preserved?
6. **Driver:** does your version support JDBC 4.2 mappings and needed LOB types?
7. **NULL:** how does SQL `NULL` differ from zero, empty string, empty bytes, and default values?
8. **Size:** how large can data grow? Use byte array/String or streaming?
9. **Lifecycle:** who closes `ResultSet`, streams, `Blob`/`Clob`, statements, transactions, and connections?
10. **Concurrency:** how long are transactions/snapshots/locks held?
11. **External consistency:** are there side effects in object storage, messages, or emails?
12. **Round-trip:** have edge cases and the real driver version been tested?

### 30.1. Five Rules to Remember

- **Money:** `NUMERIC` ↔ `BigDecimal`, construct from strings, and choose rounding modes explicitly.
- **Date/Time:** `LocalDate` for dates, `LocalDateTime` for unzoned wall-clock, `OffsetDateTime`/`Instant` for instants; `TIMESTAMPTZ` does not store original zone names.
- **UUID:** use `UUID` and native types where available; for binary/text, standardize format and byte order.
- **Large data:** use byte streams for binary and character streams for text; avoid materializing whole large files on the heap.
- **Many rows:** `fetchSize`/server-side cursors are a different mechanism from streaming a single LOB column.

## 31. Conclusion

Mapping decimals, date/time, UUIDs, and large data is about defining **data type boundaries** between Java, the JDBC driver, and the SQL database.

```text
BigDecimal
   ↕ setBigDecimal / getBigDecimal
NUMERIC / DECIMAL

LocalDate / LocalTime / LocalDateTime
   ↕ setObject / getObject
DATE / TIME / TIMESTAMP

OffsetDateTime / Instant
   ↕ appropriate JDBC 4.2 mapping
TIMESTAMP WITH TIME ZONE

UUID
   ↕ setObject / getObject
Native UUID or standardized binary/text mapping

InputStream / Reader
   ↕ setBinaryStream / getBinaryStream
BYTEA / BLOB / TEXT / CLOB
```

Keep four principles in mind:

1. **Do not sacrifice precision:** money uses `BigDecimal`/`NUMERIC`, with explicit scale and rounding rules.
2. **Do not lose time semantics:** distinguish dates, local times, and instants; time zones must be defined by contract.
3. **Do not make identifiers ambiguous:** UUIDs require one consistent mapping across all services and databases.
4. **Do not hold large data in memory unnecessarily:** use the right stream type and manage transactions and resources by lifecycle.

Good mapping does more than make an `INSERT` succeed. It preserves **value, precision, temporal meaning, identity, and content** as data travels from the application into the database and back.
