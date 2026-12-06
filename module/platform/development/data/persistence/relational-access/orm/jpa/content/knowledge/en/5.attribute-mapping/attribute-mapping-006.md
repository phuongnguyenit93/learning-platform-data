# Mapping Strings, Unicode, and Length Limits in JPA

In applications using **Java Persistence API (JPA)**, `String` attributes commonly represent user names, addresses, titles, business codes, or text content. A declaration such as `@Column(length = 100)` looks simple, yet storage results depend on multiple layers: ORM mapping, SQL column type, Unicode encoding, database collation, and input validation rules.

An application can encounter seemingly contradictory situations:

- Vietnamese strings are stored properly in one environment yet turn into `?` marks in another.
- `String.length()` returns `2` for an emoji that users perceive as a single character.
- `@Column(length = 50)` is declared, yet an overly long value still reaches the database and gets rejected.
- Two visually identical strings have different lengths and may compare differently in queries.
- With the same JPA model, PostgreSQL, MySQL, and SQL Server handle lengths or string types differently.

This lesson explains how strings are mapped, clarifies Unicode and length concepts, and connects them into a consistent column and validation design.

## 1. Strings in Java, JPA, and the Database: Three Different Layers

The data flow can be visualized as follows:

~~~text
Java Application
   String displayName = "Nguyễn An 🌿"
          |
          v
JPA Entity Mapping
   @Column(name = "display_name", length = 120)
   private String displayName;
          |
          v
JPA Provider + JDBC Driver
   binds String parameter and sends to DB
          |
          v
Database Column
   e.g., VARCHAR(120) with appropriate charset/collation
          |
          v
Database Storage and Indexes
   actual bytes, comparison rules, column limits
~~~

Distinguishing responsibilities:

| Component | Primary Responsibility | What It Does Not Guarantee Alone |
|---|---|---|
| `String` in Java | Stores a sequence of UTF-16 code units and provides string APIs | Number of user-perceived characters equaling `length()` |
| JPA `@Column` | Maps property/field to a column; supplies metadata for schema generation | Automatically blocking every over-length string before SQL |
| Bean Validation, e.g., `@Size` | Constrains value size according to validator algorithm | Byte/collation limits of every DB |
| JDBC driver | Transmits values between Java and database | Fixing misconfigured database encodings |
| SQL types `VARCHAR`/`NVARCHAR`/`TEXT` | Defines storage and limits per DB | Identical length meaning across all DBMSs |
| Charset and collation | Character representation, comparison, sorting, sometimes affects `UNIQUE` | That all Unicode strings are always recognized identically |

Therefore, designing a text column properly requires answering simultaneously: **what characters can the data contain, what is the maximum length and in which unit, which type/charset does the database use, and by which rule will validation measure it?**

## 2. Basic `String` Mapping with `@Column`

### 2.1. Entity Example

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", length = 120, nullable = false)
    private String displayName;

    @Column(name = "email", length = 254)
    private String email;

    protected Customer() {
        // No-arg constructor for JPA.
    }

    public Customer(String displayName, String email) {
        this.displayName = displayName;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
~~~

In this example:

- `@Column(name = "display_name")` declares the SQL column name for the Java attribute `displayName`.
- `length = 120` hints the string column size when the provider generates suitable DDL.
- `nullable = false` expresses a non-null requirement in column metadata.
- `email` omits `nullable = false`, so it defaults to allowing `NULL` in metadata.
- `@Id` defines the entity's identity and is independent of string length semantics.

If `length` is omitted, the default value of `@Column.length` in JPA is **255**. If `@Column` is omitted, the provider can still map a persistent `String` attribute under default rules.

### 2.2. What Does `length` Control?

~~~java
@Column(length = 120)
private String displayName;
~~~

During **schema generation**, the provider uses this metadata to choose a corresponding column type/length, such as some form of `VARCHAR(120)`. Actual SQL depends on the dialect, provider version, and database.

What `length` **does not automatically do**:

1. It does not call `String.substring(...)` to truncate long strings.
2. It does not replace validation at the UI/API and business layers.
3. It does not automatically resize existing columns when migrations/schema updates are not run.
4. It does not unify the meaning of "120 characters" across all DBMSs and charsets.
5. It does not automatically determine whether a Vietnamese string or emoji stores accurately.

If the actual database column is `VARCHAR(40)` while the entity declares `length = 120`, writes are still bound by the actual column limit. JPA mapping and schema must be kept synchronized via migrations or appropriate schema management mechanisms.

### 2.3. `nullable`, `unique`, and `columnDefinition`

| Attribute | Common Effect | Notes |
|---|---|---|
| `name` | Sets column name | Distinguishes Java field name from SQL column |
| `length` | Length metadata for string columns | Primarily meaningful in DDL; defaults to 255 |
| `nullable` | NULL constraint metadata | Does not replace `@NotNull` in Bean Validation |
| `unique` | Column UNIQUE metadata | DDL mechanism; comparisons are affected by DB collation |
| `columnDefinition` | Specifies SQL column definition fragment used when generating DDL | Dialect/DB-dependent, reduces portability |
| `insertable`/`updatable` | Indicates whether column participates in JPA-generated SQL INSERT/UPDATE | Does not determine data type or charset |

Example:

~~~java
@Column(name = "article_body", columnDefinition = "TEXT")
private String body;
~~~

`TEXT` is a type name supported by many DBs but not completely uniform across all systems. When using `columnDefinition`, the application is delegating part of the DDL decision directly to a specific database. If portability is needed, prefer standard mappings and manage schemas using environment-appropriate migrations.

## 3. What Is Unicode and Why Shouldn't You Count "Characters" by Intuition?

Unicode defines *code points* to represent characters, diacritics, emojis, and numerous text components worldwide. In modern Java applications, `String` exposes operations based on **UTF-16 code units**, while databases typically store text in UTF-8, UTF-16, or another encoding depending on the system.

These three counts can yield different results:

1. **Number of UTF-16 code units:** the value returned by `String.length()` in Java.
2. **Number of Unicode code points:** countable via `String.codePointCount(...)`.
3. **Number of grapheme clusters:** character clusters a user perceives as a single display unit, such as an accented letter or an emoji composed of multiple code points.

Additionally, there is the **byte count** after encoding a string into UTF-8 or another encoding. Byte length matters for storage, bandwidth, and index limits, and is not synonymous with display length.

### 3.1. Concrete Examples

| String | UTF-16 code units in Java | Unicode code points | What Users Typically See |
|---|---:|---:|---|
| `A` | 1 | 1 | One letter A |
| `é` (precomposed U+00E9) | 1 | 1 | One letter é |
| `e\u0301` (letter e + combining acute accent) | 2 | 2 | One letter é |
| `😀` | 2 | 1 | One emoji |
| `👍🏽` | 4 | 2 | One skin-toned emoji |

The `e\u0301` row in the table represents a string consisting of the letter `e` and the combining mark U+0301—two code points—even though when rendered it typically looks like one accented letter. The `👍🏽` emoji string consists of two code points outside the Basic Multilingual Plane and therefore totals four UTF-16 code units.

In Java:

~~~java
String a = "é";
String b = "e\u0301";
String emoji = "😀";
String tonedThumb = "👍🏽";

System.out.println(a.length()); // 1
System.out.println(b.length()); // 2

System.out.println(emoji.length()); // 2
System.out.println(emoji.codePointCount(0, emoji.length())); // 1

System.out.println(tonedThumb.length()); // 4
System.out.println(
    tonedThumb.codePointCount(0, tonedThumb.length())
); // 2
~~~

**Important rule:** Do not use `String.length()` and claim it equals the number of "user-visible characters". For display names or multilingual text, define the measurement unit clearly before designing limits.

### 3.2. Counting UTF-8 Bytes

~~~java
import java.nio.charset.StandardCharsets;

String text = "😀";
int javaLength = text.length(); // 2 UTF-16 code units
int codePoints = text.codePointCount(0, text.length()); // 1
int utf8Bytes = text.getBytes(StandardCharsets.UTF_8).length; // 4
~~~

A Unicode character can take one to four bytes in UTF-8 for valid code points. The byte length required for a column or index also depends on how the database stores it and DB-specific limits.

### 3.3. Grapheme Clusters Are Harder Than Code Points

A family emoji or an emoji joined by a Zero Width Joiner may consist of many code points yet render as a single glyph. Hence `codePointCount` is not equivalent to the number of visible characters either.

If a product requires "name up to 40 visible characters" or needs to bound message length by character clusters, choose a **Unicode-compliant grapheme segmenter** and specify the version/algorithm explicitly; libraries such as ICU4J may be suitable. Java's `BreakIterator` API also provides character segmentation, though exact behavior can vary across Java/Unicode versions and locales.

If the requirement is "up to 40 code points", `String.codePointCount(...)` matches the unit better than `String.length()`. If the database enforces a byte limit, check the encoded length in the corresponding encoding.

## 4. Charset, Encoding, and Collation: Three Non-Synonymous Concepts

### 4.1. Charset/Encoding

*Charset* is the character set or representation repertoire a system supports; *encoding* describes how characters are encoded into bytes (the terms are sometimes used interchangeably in DBMSs). UTF-8 and UTF-16 are two representations of Unicode.

Example UTF-8 bytes of a string:

~~~java
String vietnamese = "Tiếng Việt";
byte[] bytes = vietnamese.getBytes(StandardCharsets.UTF_8);
~~~

Do not assume that because Java uses `String`, every layer outside Java stores Unicode properly. If data is forced into an encoding that cannot represent a character, information may be replaced or rejected.

### 4.2. Collation

*Collation* defines how a database compares or sorts text, which can include case sensitivity, diacritic sensitivity, and language-specific rules.

For example, depending on collation:

- `"An"` and `"an"` may be considered equal in comparisons.
- `"a"` and `"á"` may be treated as identical in certain accent-insensitive comparisons.
- Vietnamese sorting may differ from byte order or code point order.
- A `UNIQUE` constraint on a text column may treat two values as duplicates according to the DB's comparison rules.

**Charset answers "which characters can be stored?"; collation answers "how are characters compared/sorted?"** Both affect behavior, yet neither is a single attribute of `@Column(length)`.

### 4.3. Unicode Normalization

Unicode allows some text to have multiple code point sequences that look visually identical. For instance:

~~~java
String composed = "\u00E9";  // é: one code point
String decomposed = "e\u0301"; // e + combining mark: two code points

System.out.println(composed.equals(decomposed)); // false
~~~

If consistent comparison under one Unicode form is needed, the application can normalize using `java.text.Normalizer`:

~~~java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
    decomposed, Normalizer.Form.NFC
);

System.out.println(composed.equals(normalized)); // true
~~~

Common normalization forms include NFC/NFD (canonical) and NFKC/NFKD (compatibility). **Do not apply NFKC or alter text representation by default** for every case: compatibility normalization can erase distinctions the application intends to preserve. For identifiers, display names, search, or digitally signed text, normalization rules must be decided according to business intent.

Even if two strings look identical, whether `=` or `UNIQUE` treats them as equal still depends on the DB, collation, and storage; do not assume the database automatically normalizes Unicode for the application.

## 5. Length Limits in Common Database Systems

The JPA annotation line:

~~~java
@Column(length = 120)
private String displayName;
~~~

may be translated by the provider into different SQL types depending on the dialect. The meaning of `120` depends on the actual column type.

### 5.1. PostgreSQL

Example:

~~~sql
CREATE TABLE customer (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);
~~~

In PostgreSQL, `VARCHAR(n)` enforces the limit by **number of characters**, not UTF-8 bytes. On a UTF-8 database, an emoji may take multiple bytes without necessarily counting as multiple "characters" as PostgreSQL counts them. A grapheme cluster can still contain multiple code points.

PostgreSQL also has `TEXT` for variable-length strings and `CHAR(n)` with blank padding. `VARCHAR(n)` does not automatically guarantee limits by "user-perceived characters".

When inspecting:

~~~sql
SELECT
    char_length('😀') AS character_count,
    octet_length('😀') AS byte_count;
~~~

On a UTF-8 PostgreSQL database, the illustrative result is `1` character and `4` bytes. For strings combining multiple code points, `char_length` counts characters at the DB's representation level, not an arbitrary grapheme counter.

### 5.2. MySQL

Example on MySQL 8 with full Unicode:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    display_name VARCHAR(120)
        CHARACTER SET utf8mb4
        COLLATE utf8mb4_0900_ai_ci
        NOT NULL
);
~~~

With `utf8mb4`, MySQL can represent Unicode characters including emojis with code points outside the BMP. In MySQL, `VARCHAR(120)` limits by character count per column type semantics, yet actual byte storage can be significantly higher; row/index limits and configuration can impose additional constraints.

Practical points:

- `utf8mb4` is usually the safe choice for full Unicode in MySQL.
- The legacy `utf8` name in some MySQL versions/configurations may only support 3 bytes (`utf8mb3`); do not use it if full emoji support is needed.
- `utf8mb4_0900_ai_ci` is an example MySQL 8 collation that is accent-insensitive and case-insensitive by its name and rules; choose collation according to business needs.
- Column, table, database, and connection charsets can interact; verify actual behavior rather than reading JPA configuration files alone.

Length measurement example:

~~~sql
SELECT
    CHAR_LENGTH('😀') AS character_count,
    LENGTH('😀') AS byte_count;
~~~

In a MySQL context with the string processed as `utf8mb4`, the corresponding values are typically `1` character and `4` bytes.

### 5.3. SQL Server

SQL Server has types such as `VARCHAR(n)` and `NVARCHAR(n)` with Unicode/encoding behavior depending on configuration. When storing multilingual Unicode text, `NVARCHAR` is a common choice:

~~~sql
CREATE TABLE dbo.customer (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    display_name NVARCHAR(120) NOT NULL
);
~~~

In SQL Server, the parameter `n` in `NVARCHAR(n)` indicates the **number of byte-pairs**, up to `2n` bytes for the value; it is **not always the number of Unicode code points**. Supplementary characters such as emojis can occupy two byte-pairs (corresponding to a UTF-16 surrogate pair), so `NVARCHAR(120)` is not guaranteed to hold 120 non-BMP emojis.

When writing Unicode literals in T-SQL, the `N` prefix is often critical:

~~~sql
INSERT INTO dbo.customer(display_name)
VALUES (N'Nguyễn An 😀');
~~~

With collations/types supporting UTF-8 on `VARCHAR`, behavior can also differ. Therefore, you must know the exact column type and collation before concluding how Unicode is stored.

### 5.4. Oracle Database

In Oracle, `VARCHAR2` length can carry **BYTE** or **CHAR** semantics:

~~~sql
display_name VARCHAR2(120 CHAR)
~~~

This configuration requests a character-based limit under Oracle's mechanism, rather than `VARCHAR2(120 BYTE)`. Oracle also has national character types such as `NVARCHAR2`, with their own support and limits.

Do not copy `columnDefinition = "VARCHAR2(120 CHAR)"` into a project using PostgreSQL or SQL Server. That is vendor-tied SQL. When supporting multiple DBs, control schemas per dialect/migration.

### 5.5. Brief Comparison

| DBMS / Column Type | Length Unit to Watch | Notes |
|---|---|---|
| PostgreSQL `VARCHAR(n)` | Characters per PostgreSQL semantics | UTF-8 data can occupy multiple bytes; does not count graphemes |
| MySQL `VARCHAR(n)` with `utf8mb4` | Characters per MySQL semantics | Has byte storage limits and affects index sizing |
| SQL Server `NVARCHAR(n)` | Byte-pairs, up to `2n` bytes | Non-BMP emojis typically use two byte-pairs |
| Oracle `VARCHAR2(n BYTE)` | Bytes | Multi-byte characters reduce capacity below `n` characters |
| Oracle `VARCHAR2(n CHAR)` | Characters per Oracle semantics | Still subject to DB byte/type limits |
| Java `String.length()` | UTF-16 code units | Not equivalent to code points or graphemes |

The table covers length units at a conceptual level. Each DBMS also has its own row/index/value limits, charsets, versions, and configuration modes.

## 6. Mapping Unicode in JPA: Are Special Annotations Needed?

### 6.1. Standard JPA Typically Uses `String` and `@Column`

With properly configured UTF-8 PostgreSQL or `utf8mb4` MySQL, an application can map:

~~~java
@Column(name = "full_name", length = 150, nullable = false)
private String fullName;
~~~

`String` in Java represents Unicode; the JPA provider and JDBC driver are responsible for passing data to the DB according to connection capabilities and column type. **No single standard JPA annotation can fix every misconfigured database charset.**

If Vietnamese characters or emojis corrupt upon reading back, check input data, JDBC driver, column type, connection charset, and database configuration together.

### 6.2. Hibernate `@Nationalized` Is a Provider Utility

In environments using Hibernate, you may encounter:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import org.hibernate.annotations.Nationalized;

@Entity
public class LocalizedMessage {

    @Id
    private Long id;

    @Nationalized
    @Column(name = "message_text", length = 200)
    private String text;
}
~~~

`@Nationalized` is a **Hibernate-specific annotation**, not part of standard `jakarta.persistence`. It directs mapping to "nationalized" string types when the dialect/database distinguishes this group of types, such as `NCHAR`/`NVARCHAR` types in certain systems.

- On SQL Server, distinguishing `VARCHAR` and `NVARCHAR` can be especially notable.
- On UTF-8 PostgreSQL, a separate nationalized type is generally unnecessary for Unicode representation.
- When switching from Hibernate to EclipseLink or another provider, vendor-specific annotations like this must be reviewed.

Using `@Nationalized` does not replace picking the right charset/collation or checking actual column limits.

### 6.3. Do Not Confuse `@Column(length)` with `@Nationalized`

`length` describes the column length limit; `@Nationalized` (if supported by the provider) affects the string mapping type. These two attributes solve two separate problems:

~~~java
@Nationalized
@Column(length = 120)
private String displayName;
~~~

This snippet does not mean "always exactly 120 Unicode graphemes on every DB". The chosen SQL type, length unit, and byte limits still depend on the database.

## 7. Validation: `@Column(length)` Differs from `@Size(max)`

### 7.1. Why Input Validation Is Needed

Suppose the database has a `VARCHAR(100)` column and a request sends a longer string. If the application only has:

~~~java
@Column(length = 100)
private String title;
~~~

the provider may send SQL and the database returns an error when the value does not fit the column. `@Column(length)` is not a mandatory input validator running before every setter or write statement.

With Jakarta Bean Validation, you can also declare:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

@Entity
public class Article {

    @Id
    private Long id;

    @NotBlank
    @Size(max = 100)
    @Column(name = "title", length = 100, nullable = false)
    private String title;
}
~~~

In this example:

- `@Column(length = 100)` provides mapping/DDL metadata.
- `@Size(max = 100)` instructs the validator to check the `CharSequence` length.
- `@NotBlank` requires the string to be non-`null` and contain at least one non-whitespace character per validator rules.
- `nullable = false` expresses the schema requirement, not a substitute for Bean Validation.

**Important:** Bean Validation uses `CharSequence.length()` when checking string size; for Java `String`, that is the count of UTF-16 code units. Therefore `@Size(max = 100)` does not necessarily match a limit of 100 code points, 100 graphemes, or 100 database bytes.

Integrating validation into the JPA lifecycle also depends on whether a Bean Validation provider, validation mode, and deployment environment are present. At the API layer, validation can be triggered explicitly (e.g., `@Valid` in Spring MVC) to fail fast, though understand that is a framework/validator mechanism.

### 7.2. Cases Where `@Size(max)` and Database Length Diverge

Suppose a `VARCHAR(10)` column on UTF-8 PostgreSQL can hold 10 standalone emojis (assuming each emoji is one code point). Yet 10 `😀` emojis have `String.length() == 20` because each emoji takes two UTF-16 code units. `@Size(max = 10)` will reject the value even though the PostgreSQL column's character limit would allow it.

In the opposite direction: a column capped at **10 bytes** cannot hold 10 accented Vietnamese characters in UTF-8, even though Java `String.length()` returns `10`. Checking UTF-16 code units is not enough to protect a byte limit.

Hence, never deduce that putting the same number `max = 100` on every layer guarantees consistency.

### 7.3. If Business Rules Limit Code Points

Suppose business rules require a name to have at most 40 **Unicode code points**:

~~~java
public final class UnicodeLimits {

    private UnicodeLimits() {
    }

    public static void requireMaxCodePoints(
            String value, int max, String field) {

        if (value == null) {
            throw new IllegalArgumentException(
                field + " must not be null"
            );
        }

        int count = value.codePointCount(0, value.length());
        if (count > max) {
            throw new IllegalArgumentException(
                field + " exceeds " + max + " Unicode code points"
            );
        }
    }
}
~~~

Usage:

~~~java
UnicodeLimits.requireMaxCodePoints(name, 40, "name");
~~~

If bounding by grapheme clusters, use an appropriate grapheme counter instead of `codePointCount`. If bounding by bytes, encode and count bytes accordingly; also handle invalid Unicode input if the input source might contain unpaired surrogates.

### 7.4. If Business Rules Limit UTF-8 Bytes

~~~java
import java.nio.charset.StandardCharsets;

public static void requireMaxUtf8Bytes(
        String value, int maxBytes) {

    if (value == null) {
        throw new IllegalArgumentException("value is null");
    }

    int bytes = value.getBytes(StandardCharsets.UTF_8).length;
    if (bytes > maxBytes) {
        throw new IllegalArgumentException(
            "Text exceeds " + maxBytes + " UTF-8 bytes"
        );
    }
}
~~~

This is strictly a UTF-8 byte check in the application. It is suitable when the data contract specifically mandates a UTF-8 byte limit; do not use it directly to estimate SQL Server `NVARCHAR` capacity or column types with different storage encodings.

### 7.5. A Practical Limit-Design Policy

State clearly in both API and database specifications:

- **Business limit:** e.g., "display name at most 40 Unicode code points."
- **Storage limit:** column type, charset, collation, actual post-migration size.
- **Application-side validation:** length-measuring algorithm matching the business requirement.
- **Error handling:** clear error codes when input is too long; do not silently truncate data.
- **Production observability:** log SQL truncation or data validation errors safely without exposing sensitive data.

Keep the database constraint as the final safeguard; application-layer validation helps return meaningful errors to users.

## 8. Long Strings: `VARCHAR`, `TEXT`, `@Lob`, and `CLOB`

Not every string fits `VARCHAR(255)`. Article bodies, long product descriptions, or HTML documents may require large text storage types.

### 8.1. `@Lob` for `String`

Standard JPA provides `@Lob` to mark large data:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Lob;

@Entity
public class Article {

    @Id
    private Long id;

    @Column(name = "title", length = 160, nullable = false)
    private String title;

    @Lob
    @Column(name = "body")
    private String body;
}
~~~

With `String`, `@Lob` usually indicates a **character large object (CLOB)** mapping. The generated SQL type, how the JDBC driver handles CLOBs, and actual storage mechanics depend on the provider/dialect/database.

Distinguish:

- `String` + `@Column(length = 200)`: short string with a defined column length.
- `String` + `@Lob`: potentially large character content, mapped as a LOB type.
- `String` + `@Column(columnDefinition = "TEXT")`: requests a specific `TEXT` DDL type; DB-dependent.
- `byte[]` + `@Lob`: large binary data, BLOB semantics rather than text.

Avoid automatically applying `@Lob` to every "somewhat long" string. LOB types may have different querying, streaming, transaction, fetching, and indexing characteristics than regular `VARCHAR`/`TEXT`.

### 8.2. Examples of Different Column Types

PostgreSQL can use:

~~~sql
CREATE TABLE article (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(160) NOT NULL,
    body TEXT
);
~~~

MySQL has `TEXT`, `MEDIUMTEXT`, and `LONGTEXT` with their own limits and requirements. SQL Server commonly uses `NVARCHAR(MAX)` for long Unicode strings. Oracle has `CLOB` and `NCLOB`.

JPA can map large strings in a dialect-appropriate way, though if a specific physical type is required, use migrations and verify the mapping against the target provider.

### 8.3. Performance Considerations When Working with Long Text

- Avoid reading large content when a screen only needs titles and a few metadata fields.
- Hints like `@Basic(fetch = FetchType.LAZY)` on basic attributes can depend on provider support/bytecode enhancement; do not assume they always defer loading large `String`s.
- Full-text search queries usually need a full-text index or dedicated search service, rather than `LIKE '%keyword%'` on a large column.
- Be mindful of memory limits, streaming, SQL logging, and payload sizes when handling multi-megabyte text data.

## 9. Step-by-Step Design of a String Attribute from Business Requirements

Suppose an e-commerce application has a "Product Name" field allowing Vietnamese, Japanese, and emojis; business rules require no more than 80 **Unicode code points**.

### Step 1: Define the Data Contract

For example:

- String must not be empty or whitespace-only.
- Display limit in code points: 80.
- Accepts Unicode, including non-BMP emojis.
- Explicitly define whether or not NFC normalization is applied at input ingestion.
- Case-insensitive search using a collation suited to the requirements.

Each decision must be stated independently: a code point limit does not automatically set collation, and charset does not automatically determine normalization.

### Step 2: Choose Column Type and Charset

If using PostgreSQL with a UTF8 database encoding:

~~~sql
CREATE TABLE product (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_name VARCHAR(80) NOT NULL
);
~~~

With PostgreSQL, a character-based `VARCHAR(80)` limit aligns closer to code point limits than Java's `String.length()`. However, if the application needs to count graphemes or apply custom normalization, additional design/validation is required. Also keep byte limits in mind elsewhere in the architecture.

If migrating to SQL Server, `NVARCHAR(80)` is not strictly equivalent to "80 code points" when containing non-BMP emojis. You may choose a wider storage size as needed while still enforcing the business limit via validation.

### Step 3: Declare the Entity Consistently

~~~java
@Entity
@Table(name = "product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "product_name", length = 80, nullable = false)
    private String name;

    protected Product() {
    }

    public Product(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
~~~

`length = 80` in the example matches the PostgreSQL schema target described above. If using multiple DBs, DDL configuration may differ; do not expect `@Column` metadata to validate business Unicode units.

### Step 4: Validate Input at the API/Service Layer

~~~java
public static String validateProductName(String rawName) {
    if (rawName == null || rawName.isBlank()) {
        throw new IllegalArgumentException(
            "Product name must not be blank"
        );
    }

    String name = rawName.strip();
    int codePoints = name.codePointCount(0, name.length());

    if (codePoints > 80) {
        throw new IllegalArgumentException(
            "Product name must not exceed 80 Unicode code points"
        );
    }

    return name;
}
~~~

This example deliberately uses `strip()` to remove leading/trailing whitespace per Java rules. For applications needing exact preservation of whitespace or specific scripts, review this policy; trimming/normalizing is a business decision, not a universal JPA requirement.

### Step 5: Save via JPA and Handle Database Errors

~~~java
@Transactional
public Product createProduct(String rawName) {
    String normalizedName = validateProductName(rawName);
    Product product = new Product(normalizedName);
    return entityManager.merge(product);
}
~~~

The snippet above illustrates a service call in an environment with a transaction manager such as Spring; for a new entity, the typical JPA operation is `entityManager.persist(product)`. A version using `persist` states intent more clearly:

~~~java
@Transactional
public Product createProduct(String rawName) {
    Product product = new Product(validateProductName(rawName));
    entityManager.persist(product);
    return product;
}
~~~

`@Transactional` is a transaction management annotation of an appropriate framework, not a core JPA annotation. In plain JPA applications using resource-local transactions, coordinate `EntityTransaction` accordingly.

Even after validation, the database can still reject data due to schema mismatch, other constraints, or configuration changes. The service should translate persistence errors into useful feedback while keeping transaction rollback intact when needed.

### Step 6: Track Schema Changes via Migrations

Do not simply change `@Column(length = 80)` and assume the actual table will update. For deployed schemas, create the corresponding migration.

PostgreSQL example:

~~~sql
ALTER TABLE product
    ALTER COLUMN product_name TYPE VARCHAR(80);
~~~

If shrinking the length, the statement may fail because existing data exceeds the limit. Audit existing data first, decide on a handling policy, and run the migration through an appropriate governance workflow. Do not silently truncate data just to make a migration pass without explicit requirements.

## 10. Issues with String Comparison, Search, and Indexing

### 10.1. `LIKE`, `LOWER`, and Collation

JPQL can query:

~~~java
List<Product> products = entityManager.createQuery(
    "SELECT p FROM Product p " +
    "WHERE LOWER(p.name) LIKE LOWER(:keyword)",
    Product.class
).setParameter("keyword", "%cà phê%")
 .getResultList();
~~~

However, Vietnamese search results still depend on how the DB handles `LOWER` and collation. The condition above does not automatically guarantee accent-insensitive matching or accurate keyword search across all locales. Wrapping a column in a function can also prevent using a standard index.

### 10.2. `UNIQUE` Constraints on Text

~~~java
@Column(name = "email", length = 254, unique = true)
private String email;
~~~

This is unique constraint metadata for schema generation. When the DB enforces `UNIQUE`, rules around case, accents, Unicode normalization, and trailing spaces can affect whether two values are treated as duplicates.

If business logic requires emails to be unique case-insensitively, explicitly define canonicalization, collation/index/constraint, and migration implementation. Do not assume `unique = true` enforces the same definition of "two identical strings" on every database.

### 10.3. Multi-Byte Strings and Indexes

With UTF-8, a single character can occupy multiple bytes. Indexes covering text columns must obey DB key/index size limits and storage configurations. For instance, changing a column from a 3-byte encoding to `utf8mb4` on MySQL can affect index capacity, especially on older versions/configurations.

Solutions may include adjusting prefix lengths/indexes, using suitable index types, or designing separate lookup keys; do not assume shrinking `@Column(length)` is the right fix in every case.

## 11. Common Issues and Identifying the Right Layer

| Symptom | Causes to Investigate | Resolution |
|---|---|---|
| Vietnamese turns into question marks when saved | Charset/driver/column type lacks full Unicode support or data was already corrupted | Check input, JDBC connection, DB charset, and column type; fix at the layer causing data loss |
| Emojis fail to save on MySQL | Charset/collation does not support non-BMP code points | Verify `utf8mb4` on column, table, DB, and connection |
| `@Column(length = 100)` yet DB reports value too long | Actual schema differs from metadata, or DB length unit differs from Java | Check actual DDL and length unit; synchronize migrations and validation |
| `@Size(max = 10)` rejects 10 single emojis | `String.length()` counts 20 UTF-16 units | Define limits in code points/graphemes and use an appropriate validator |
| Unexpected Vietnamese search/sort results | Collation or comparison functions do not match expectations | Choose collation and search rules per business needs |
| Two visually identical names remain unequal | Unicode normalization, diacritics, whitespace, or hidden characters | Define normalization policy and inspect code points |
| `UNIQUE` treats `An` and `an` as duplicates | Case-insensitive collation | Design appropriate identifier rules/collation/constraints |
| `@Lob` makes queries slow or uses excessive memory | Loading large text along with entity, suboptimal fetch strategy | Use targeted queries, projections, streaming, or suitable storage |
| Changed `length` yet DB did not change | JPA does not run migrations/schema updates | Apply standalone migrations and verify schema |
| `columnDefinition = "TEXT"` fails on new DB | Vendor-specific column definition SQL | Use standard mappings or dialect-specific migrations |
| Strings get truncated | Application or integration layer truncated; sometimes DB/driver has specific mode | Locate truncation point, avoid silent truncation, and report clear errors |

### When Debugging, Start from Real Data

Suppose a client sends `"👍🏽"` and hits a "value too long" error:

1. In Java, `String.length()` is 4; `codePointCount` is 2; displayed grapheme is typically 1.
2. In UTF-8, this string can take 8 bytes.
3. A `VARCHAR(3)` column on UTF-8 PostgreSQL may permit two code points; a `VARCHAR2(3 BYTE)` column on Oracle lacks enough bytes.
4. A SQL Server `NVARCHAR(3)` column may not hold two non-BMP characters because 4 byte-pairs are needed.
5. Diagnosing the error must be based on the actual column type/charset/validator, not merely reading annotations.

This case illustrates why a bare length number without a measurement unit can cause bugs when an application supports full Unicode.

## 12. Practice Exercises

### Exercise 1: Predict Java Lengths

Given the code:

~~~java
String first = "Á";
String second = "A\u0301";
String third = "😀";

System.out.println(first.length());
System.out.println(second.length());
System.out.println(third.length());
~~~

**Answer:** `1`, `2`, `2`. `first` contains one precomposed character, `second` contains the letter A with a combining accent, and `third` is a non-BMP code point represented by two UTF-16 code units.

### Exercise 2: Distinguish Mapping and Validation

~~~java
@Size(max = 60)
@Column(length = 60, nullable = false)
private String title;
~~~

**Question:** Can we guarantee that any string up to 60 Unicode code points will always be accepted across every DB?

**Answer:** No. `@Size` measures `CharSequence` length, usually UTF-16 units for `String`; actual column limits also depend on the DB and encoding. `nullable = false` relates to allowing `NULL`. If business rules specify "60 Unicode code points", validate by code points and ensure the schema supports that unit.

### Exercise 3: Choose String Type by DBMS

Requirement: store customer names with Vietnamese and emojis, up to 100 Unicode code points.

- **UTF-8 PostgreSQL:** can design `VARCHAR(100)`, while validating at the application layer per requirements and verifying the schema.
- **MySQL:** consider `VARCHAR(100)` with `utf8mb4`, pick an appropriate collation, and watch byte/index limits.
- **SQL Server:** consider `NVARCHAR` with enough storage length for non-BMP code points; do not equate `n` with code point count.
- **Oracle:** choose CHAR/BYTE semantics and an appropriate Unicode type, verifying physical limits.

No single `@Column(length = 100)` setting proves valid across all four platforms without examining storage and validation.

### Exercise 4: Spot the Configuration Mistake

A project uses Hibernate with UTF-8 PostgreSQL, and the `description` field is a short string; a developer adds `@Nationalized` thinking "JPA requires this annotation to save Vietnamese text."

**Commentary:** `@Nationalized` belongs to Hibernate, whereas a PostgreSQL column with an appropriate UTF-8 encoding can already store Vietnamese and emojis. A vendor annotation does not replace database configuration; if the requirement is simply short text, standard `String` and `@Column` work. Whether `@Nationalized` is needed should be based on the actual database/dialect.

### Exercise 5: Compare Normalization

~~~java
String x = "\u00E9";
String y = "e\u0301";

System.out.println(x.equals(y));
~~~

**Answer:** `false` because the two strings contain different sequences of UTF-16 code units. If business rules must treat them as equivalent, explicitly define a normalization step and apply it consistently at the right place in the system, rather than silently trusting the DB/JPA to normalize automatically.

## 13. Key Principles to Remember

1. **`String` is a Java type; `@Column` is mapping metadata; the actual SQL type determines database storage.**
2. **`@Column(length = n)` mainly guides DDL**, not automatic validation or string truncation.
3. **Unicode has multiple measurement units:** UTF-16 code units, code points, grapheme clusters, and bytes. Pick the right unit for the business requirement.
4. **Java `String.length()` does not count graphemes**; `codePointCount` counts code points and also does not count graphemes.
5. **Charset/encoding governs character representation; collation governs comparison/sorting.** Unicode normalization is a separate concern.
6. **Do not equate `VARCHAR(n)` across all DBs.** Pay special attention to SQL Server `NVARCHAR(n)`, Oracle BYTE/CHAR semantics, and MySQL `utf8mb4`.
7. **`@Nationalized` is a Hibernate extension; `@Lob` is a standard JPA annotation for large data.** Choose them based on needs and specific dialects.
8. **Combine business validation with database constraints**, manage schemas via migrations, and test with representative Unicode data before deployment.

Good string mapping design starts with the question "what characters are users allowed to enter and up to what length in which unit?", and only then moves to JPA annotations, SQL column types, and database configuration to preserve that data safely.
