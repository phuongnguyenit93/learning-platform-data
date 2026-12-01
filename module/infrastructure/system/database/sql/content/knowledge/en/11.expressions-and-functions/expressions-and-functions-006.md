# UPPER, LOWER, Character Length, and Byte Length in SQL

> **Module:** Database SQL  
> **Chapter:** Expressions and Functions  
> **Focus:** Learn how to convert letter case using **UPPER** and **LOWER**; distinguish **character length** from **byte length**, especially when working with Vietnamese and Unicode; and choose the right function for each DBMS and business requirement.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the values returned by **UPPER(...)** and **LOWER(...)**, and distinguish case-conversion expressions from modifying stored data.
- Use UPPER/LOWER in **SELECT**, **WHERE**, **ORDER BY**, **GROUP BY**, and data-classification queries, while recognizing limitations imposed by **collation**, character sets, and language rules.
- Distinguish **bytes**, **Unicode characters/code points**, **UTF-16 code units**, and **displayed characters (grapheme clusters)**.
- Use **CHAR_LENGTH/CHARACTER_LENGTH**, **OCTET_LENGTH**, **LENGTH**, **LEN**, **DATALENGTH**, and **LENGTHB** in the right DBMS context.
- Predict why a Vietnamese string has fewer characters than its UTF-8 byte count.
- Handle **NULL**, empty strings, trailing spaces, combining marks, and emojis when measuring length.
- Write text-length checks and storage-limit conditions without confusing **character counts** with **byte counts**.
- Recognize the impact of functions on columns for indexes, performance, and input validation in Java/JDBC applications.

## 2. Why Do These String Operations Matter?

In an application, text data appears in customer names, emails, product codes, display labels, notes, addresses, and many other fields. Common needs include:

1. Displaying product codes in uppercase: **abc-001** → **ABC-001**.
2. Searching names or emails case-insensitively.
3. Checking whether a name field exceeds a UI character limit.
4. Checking byte size before sending a string over a protocol, into a file, or into a byte-limited column.
5. Finding records that contain only whitespace or have no data yet.
6. Computing content length statistics, such as identifying labels that are too long for the screen.

Two groups of operations are used constantly:

- **Case transformation:** UPPER, LOWER.
- **Length measurement:** by character count or byte count.

They look simple but easily cause bugs with Unicode. For example, the UTF-8 encoded string **'Café'** typically has **4 Unicode characters** but **5 bytes**, because the character **é** takes two bytes. If you only check character count while a system enforces a byte limit, the application may accept data that does not fit the required size.

## 3. How Do UPPER and LOWER Work?

### 3.1. UPPER: Convert Lowercase to Uppercase

Common SQL syntax:

~~~sql
UPPER(bieu_thuc_chuoi)
~~~

Example:

~~~sql
SELECT UPPER('sql basic') AS chu_hoa;
~~~

Expected result:

| chu_hoa |
|---|
| SQL BASIC |

The UPPER function takes a text expression and returns an uppercase version according to the rules of the DBMS, character set, and collation involved.

Practical example:

~~~sql
SELECT
    ma_san_pham,
    UPPER(ma_san_pham) AS ma_chu_hoa
FROM san_pham;
~~~

If the source code is **'sp-a01'**, the output column **ma_chu_hoa** will be **'SP-A01'** under standard Latin casing rules.

**UPPER in SELECT does not modify stored values.** To persist uppercase codes in a table, you need an explicit write operation such as UPDATE or a normalization rule at INSERT time.

### 3.2. LOWER: Convert Uppercase to Lowercase

Syntax:

~~~sql
LOWER(bieu_thuc_chuoi)
~~~

Example:

~~~sql
SELECT LOWER('SQL BASIC') AS chu_thuong;
~~~

Result:

| chu_thuong |
|---|
| sql basic |

Using it on a table column:

~~~sql
SELECT
    email,
    LOWER(email) AS email_chu_thuong
FROM nguoi_dung;
~~~

If email is **'LINH@EXAMPLE.COM'**, the result will be **'linh@example.com'** under standard Latin casing rules.

**Note:** LOWER only changes letter case. It does not remove diacritics, trim spaces, strip special characters, or guarantee two strings are equal under business rules.

### 3.3. Both Functions Are Often Used in Larger Expressions

~~~sql
SELECT
    ma_nguoi_dung,
    UPPER(ten_hien_thi) AS ten_in_hoa,
    LOWER(email) AS email_chu_thuong
FROM nguoi_dung;
~~~

They can be nested with other functions:

~~~sql
SELECT
    ma_nguoi_dung,
    LOWER(TRIM(email)) AS email_da_chuan_hoa_hien_thi
FROM nguoi_dung;
~~~

**TRIM** typically removes leading/trailing spaces per the DBMS's rules; **LOWER** converts uppercase letters to lowercase. The expression is computed at query time and does not mean the email was modified in the table.

The name **email_da_chuan_hoa_hien_thi** in this example is merely an **output column alias**. Normalizing emails for use as identifiers in a production system requires a much clearer policy; you cannot assume LOWER/TRIM alone is sufficient.

## 4. Sample Dataset

Suppose we have a table **nguoi_dung**:

| ma_nguoi_dung | ten_hien_thi | email |
|---:|---|---|
| 1 | An | An@Example.com |
| 2 | Bình | binh@example.com |
| 3 | LINH | LINH@EXAMPLE.COM |
| 4 | Café | cafe@example.com |
| 5 | Cafe + combining acute accent on e | cafe@example.net |
| 6 | 😊 | emoji@example.com |
| 7 | NULL | NULL |
| 8 | Empty string | empty@example.com |
| 9 | AB + one trailing space | space@example.com |

To avoid ambiguity in the presentation table:

- Row **5** is a Unicode string consisting of code points **C**, **a**, **f**, **e**, followed by **combining acute accent U+0301**, commonly rendered as **Café**. It looks nearly identical to **Café** in row 4, but does not share the same code point sequence.
- Row **8** holds **''** (zero-length string) in ten_hien_thi, assuming the DBMS distinguishes empty strings from NULL.
- Row **9** holds three characters **'AB '**: A, B, and one trailing space.
- Row **7** holds NULL, not the four-letter string N-U-L-L.

The byte-length examples below assume **UTF-8 encoded strings**, which is not a universal rule for every database.

### 4.1. Viewing Uppercase and Lowercase Results

~~~sql
SELECT
    ma_nguoi_dung,
    ten_hien_thi,
    UPPER(ten_hien_thi) AS ten_hoa,
    LOWER(ten_hien_thi) AS ten_thuong
FROM nguoi_dung
ORDER BY ma_nguoi_dung;
~~~

Simple Latin rows yield intuitive results:

| Data | UPPER | LOWER |
|---|---|---|
| 'An' | 'AN' | 'an' |
| 'LINH' | 'LINH' | 'linh' |
| 'Café' | Commonly 'CAFÉ' | Commonly 'café' |
| 'AB ' | 'AB ' | 'ab ' |
| NULL | NULL | NULL |

For special Unicode characters, accented letters, and language-specific rules, exact results can depend on the DBMS, collation, and Unicode library. Do not treat this table as a guarantee that all DBMSs apply identical case mappings.

## 5. Using UPPER and LOWER in WHERE Clauses

A common requirement is searching for names case-insensitively.

For example, if the user enters **'linh'**:

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE LOWER(ten_hien_thi) = 'linh';
~~~

In the sample dataset, row **3** with name **LINH** is selected under standard Latin rules.

You can also convert both sides:

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE LOWER(ten_hien_thi) = LOWER(?);
~~~

The **?** is a parameter placeholder in JDBC syntax. When binding **'LiNh'**, both sides are lowercased before comparison.

### 5.1. Does Converting Both Sides Really Mean "Case-Insensitive" in Every Language?

You cannot make that claim for all text.

UPPER/LOWER use case-mapping rules defined by the DBMS and collation. They are **not necessarily equivalent** to language-specific case-insensitive comparison. Examples include:

- Turkish **I/i** and dotted/dotless variants.
- Accented vs. unaccented letters like **'a'** vs. **'á'**.
- Characters with multiple Unicode representations (precomposed vs. combining characters).
- Characters whose case conversion produces **multiple code points** or changes representation length.

Comparison results also depend on expression **collation**. Therefore, claiming "LOWER(x) = LOWER(y) definitely detects all linguistically equivalent strings" is an overstatement.

**Practical approach:** define whether search requirements are case-sensitive, accent-sensitive, and language-aware; then pick the appropriate **collation**, data type, Unicode normalization, or search mechanism. Test with the target DBMS and supported language dataset.

### 5.2. Comparing with UPPER

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE UPPER(ten_hien_thi) = UPPER(?);
~~~

This works similarly to LOWER for some needs. There is no universal rule that UPPER is "more correct" than LOWER or vice versa.

For business identifiers made solely of **ASCII A–Z, 0–9**, normalizing to uppercase is sometimes convenient:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE UPPER(ma_san_pham) = UPPER(?);
~~~

Even so, clearly specify whether codes are case-sensitive. For tokens, passwords, or security strings, **never arbitrarily transform case**, as doing so can destroy meaning or reduce keyspace entropy.

### 5.3. NULL Input Strings

~~~sql
SELECT ma_nguoi_dung
FROM nguoi_dung
WHERE LOWER(email) = LOWER(?);
~~~

If the email column or parameter is NULL, standard equality comparison with NULL does not evaluate to TRUE. To find users **without an email**, write:

~~~sql
SELECT ma_nguoi_dung
FROM nguoi_dung
WHERE email IS NULL;
~~~

UPPER(NULL) and LOWER(NULL) normally return NULL; they do not convert missing data into empty strings or default values.

### 5.4. UPPER/LOWER with LIKE

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE LOWER(ten_hien_thi) LIKE LOWER(?);
~~~

Suppose the bound pattern is **'lin%'**; the query matches names starting with the corresponding letters. However, LIKE wildcards **%** and **_** remain active wildcards and are not disabled by LOWER.

If a user wants to search for a **literal** percent sign, the application must escape wildcard characters per LIKE and DBMS syntax, in addition to parameterizing queries to prevent SQL injection.

**Remember:** matching accented letters, combining marks, and case in LIKE still depends on the DBMS's comparison rules.

## 6. LOWER/UPPER in ORDER BY, GROUP BY, and DISTINCT

### 6.1. Sorting by Transformed Case

~~~sql
SELECT
    ma_nguoi_dung,
    ten_hien_thi
FROM nguoi_dung
ORDER BY LOWER(ten_hien_thi), ma_nguoi_dung;
~~~

This query sorts by lowercased name, then by user ID. However, **character ordering is still determined by collation**. LOWER does not automatically produce standard Vietnamese dictionary order across all diacritic rules.

If two names become equal after LOWER, **ma_nguoi_dung** provides a tie-breaker for deterministic ordering when the table has a unique key.

The position of NULL in ORDER BY can vary across DBMSs. To put NULLs last:

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
ORDER BY
    CASE WHEN ten_hien_thi IS NULL THEN 1 ELSE 0 END,
    LOWER(ten_hien_thi),
    ma_nguoi_dung;
~~~

### 6.2. Grouping Case-Insensitively

~~~sql
SELECT
    LOWER(trang_thai) AS trang_thai_thuong,
    COUNT(*) AS so_ban_ghi
FROM don_hang
GROUP BY LOWER(trang_thai)
ORDER BY trang_thai_thuong;
~~~

If the table holds status values **'PAID'**, **'Paid'**, and **'paid'**, they can be grouped together after LOWER under standard Latin rules. However, if status is a business enum/code, a better practice is **enforcing canonical values on write** so repeated transformations are unnecessary in every query.

### 6.3. Counting Distinct Values After Case Conversion

~~~sql
SELECT COUNT(DISTINCT LOWER(email)) AS so_email_phan_biet
FROM nguoi_dung;
~~~

This example counts distinct email values after LOWER according to DBMS DISTINCT and collation rules. **COUNT(DISTINCT expr)** typically ignores NULL expr results.

Do not use this count to assert the number of unique user identities: emails also have their own normalization and verification rules that vary by mail provider and product policy.

## 7. Multiple Ways to Interpret String "Length"

Looking at the word **'Café'**, there are at least four different questions:

1. How many **bytes** does the string occupy when encoded for storage or transmission?
2. How many **Unicode code points** does the string contain?
3. How many **UTF-16 code units** does the string have?
4. How many **visual character clusters** (grapheme clusters) does the user see?

All four numbers may match for simple ASCII, yet diverge for accented Vietnamese, combining diacritics, and emojis.

### 7.1. What Is a Byte?

A **byte** is an 8-bit unit of data. In UTF-8 encoding:

- Basic ASCII characters like **A**, **0**, and spaces take **1 byte**.
- Many accented Latin letters like **é** and **à** take **2 bytes**.
- Many other characters, such as certain Vietnamese letters like **ộ**, take **3 bytes**.
- Many emojis like **😊** take **4 bytes**.

A 10-character string does not necessarily occupy only 10 bytes in UTF-8.

### 7.2. Unicode Code Points

A **Unicode code point** is an index in the Unicode character space. For example:

- **A** is U+0041.
- Precomposed **é** is U+00E9.
- Combining acute accent is U+0301.
- Emoji **😊** is U+1F60A.

**'Café'** written with **precomposed é** has 4 code points: C, a, f, é.

A nearly identical-looking form, **'Café'**, can have 5 code points: C, a, f, e, combining acute accent. Users still typically see 4 visual characters.

### 7.3. UTF-16 Code Units

UTF-16 encodes most common Unicode characters using **one 16-bit code unit**, whereas characters outside the Basic Multilingual Plane such as emoji **😊** require **two UTF-16 code units** (a surrogate pair).

This matters when comparing SQL with Java:

~~~java
String s = "😊";
System.out.println(s.length());            // 2 UTF-16 code units
System.out.println(s.codePointCount(0, s.length())); // 1 code point
~~~

**Java's String.length() does not return visual grapheme count.** It returns the number of UTF-16 code units.

### 7.4. Grapheme Clusters: What the User Sees

An emoji can consist of multiple code points joined by zero-width joiners and variation selectors. An accented character can consist of a base character plus combining marks. A user may see **one symbol** while the string contains **multiple code points**, multiple UTF-16 units, and multiple bytes.

For example, **'é'** made of **e + combining acute accent**:

- Code point count: **2**.
- Visual grapheme cluster count: typically **1**.
- Byte count in UTF-8: **3**.

Therefore, a UI "20 visible characters limit" cannot be mechanically translated to **CHAR_LENGTH(x) <= 20** across all DBMSs. A DBMS may measure characters in units that differ from the application's grapheme segmentation algorithm.

## 8. Functions for Measuring Character Length

In standard SQL, common function names are:

~~~sql
CHAR_LENGTH(bieu_thuc_chuoi)
~~~

or:

~~~sql
CHARACTER_LENGTH(bieu_thuc_chuoi)
~~~

For a character string, these functions express **character length** per DBMS semantics, distinct from the byte count required to encode the string.

Example:

~~~sql
SELECT
    CHAR_LENGTH('ABC') AS so_ky_tu,
    CHAR_LENGTH('AB ') AS so_ky_tu_co_khoang_trang;
~~~

In DBMSs supporting CHAR_LENGTH and counting trailing spaces normally:

| so_ky_tu | so_ky_tu_co_khoang_trang |
|---:|---:|
| 3 | 3 |

Do not equate every function named **LENGTH** with CHAR_LENGTH. The name LENGTH carries different meanings depending on dialect: MySQL measures bytes, while PostgreSQL and SQLite use LENGTH for character length of text strings in standard cases.

### 8.1. Measuring Column Length in a Table

~~~sql
SELECT
    ma_nguoi_dung,
    ten_hien_thi,
    CHAR_LENGTH(ten_hien_thi) AS so_ky_tu
FROM nguoi_dung;
~~~

When the DBMS supports CHAR_LENGTH, this query helps spot names exceeding a character limit.

For example, checking "name must not exceed 30 characters":

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE CHAR_LENGTH(ten_hien_thi) > 30;
~~~

This query finds rows **with non-NULL names** exceeding the limit per CHAR_LENGTH. For NULL names, CHAR_LENGTH(NULL) returns NULL, `NULL > 30` evaluates to UNKNOWN, and WHERE excludes the row. If you also need to catch NULL names, add **OR ten_hien_thi IS NULL** per business rules.

## 9. Functions for Measuring Byte Length

The standard SQL function name is typically:

~~~sql
OCTET_LENGTH(bieu_thuc)
~~~

An **octet** is a group of 8 bits, equivalent to a byte in modern usage. OCTET_LENGTH measures the number of octets in the DBMS's data representation for the input type.

Example in a UTF-8 database:

~~~sql
SELECT
    CHAR_LENGTH('Café') AS do_dai_ky_tu,
    OCTET_LENGTH('Café') AS do_dai_byte;
~~~

Expected results when the literal is a UTF-8 Unicode string with **precomposed é**:

| do_dai_ky_tu | do_dai_byte |
|---:|---:|
| 4 | 5 |

In UTF-8: C (1 byte) + a (1) + f (1) + é (2) = 5 bytes.

### 9.1. Comparison Examples in UTF-8

| String | Representation | Code Points | UTF-8 Bytes |
|---|---|---:|---:|
| **'SQL'** | ASCII | 3 | 3 |
| **'AB '** | ASCII, with trailing space | 3 | 3 |
| **'Café'** | Precomposed é | 4 | 5 |
| **'Café'** | e + combining acute accent | 5 | 6 |
| **'😊'** | Single emoji code point | 1 | 4 |
| **'Hà Nội'** | Precomposed à, ộ | 6 | 9 |
| **''** | Empty string | 0 | 0 |
| **NULL** | No value | N/A | N/A |

The numbers above reflect counts for **the exact code point sequences shown when encoded in UTF-8**. They do not guarantee a specific SQL function on every DBMS returns the exact "Code Points" column, since DBMSs have their own data types, encodings, collations, and length rules. In traditional Oracle, empty strings can also be treated as NULL.

### 9.2. Why Bytes Matter for Storage Limits

Suppose an API limits a name to **10 UTF-8 bytes**. The string **'Hà Nội'** has 6 code points and 9 UTF-8 bytes, so it fits within the limit; **'😊😊😊'** has 3 code points but 12 UTF-8 bytes, so it exceeds the limit.

A condition checking only **CHAR_LENGTH(ten) <= 10** will fail to catch three emojis taking 12 bytes. If the true requirement is **UTF-8 payload size**, measure bytes in the exact encoding the API expects; OCTET_LENGTH on a column matches UTF-8 byte count only if the column's internal representation is UTF-8.

### 9.3. Value Byte Length Differs from Physical Row Size

OCTET_LENGTH or an equivalent function measures **the encoded value representation length**. It does not equal the total physical storage footprint of a row in database files, which also involves:

- Row, column, and type headers/metadata.
- Compression and out-of-line/TOAST storage.
- Memory alignment, variable-length overhead, and indexes.
- Product-specific storage encoding.
- Transaction metadata or row version history.

If the goal is measuring table size or disk usage, use the DBMS's storage statistics tools rather than summing OCTET_LENGTH across a few columns and treating it as bytes on disk.

## 10. Distinguishing CHAR_LENGTH, LENGTH, OCTET_LENGTH, LEN, and DATALENGTH by DBMS

Function names vary significantly across DBMSs. The table below is a guide for common text string types.

| DBMS | Character Length | Byte Length | Notes |
|---|---|---|---|
| **PostgreSQL** | CHAR_LENGTH(), CHARACTER_LENGTH(), LENGTH() on text | OCTET_LENGTH() on text | Bytes depend on database encoding; UTF-8 databases give counts matching the table above |
| **MySQL** | CHAR_LENGTH(), CHARACTER_LENGTH() | LENGTH(), OCTET_LENGTH() | **LENGTH() counts bytes**, a frequent pitfall when coming from PostgreSQL |
| **SQL Server** | LEN() | DATALENGTH() | **LEN() excludes trailing spaces**, DATALENGTH measures bytes; UTF-16, UTF-8, and collation affect semantics |
| **Oracle Database** | LENGTH(), LENGTHC() per Oracle character rules | LENGTHB() | Also has LENGTH2()/LENGTH4(); data and character types affect details |
| **SQLite** | length() on TEXT values | octet_length() (since 3.43.0) or measure bytes via BLOB cast | On TEXT, length() has special rules for embedded NULs; SQLite uses dynamic typing |

**Never infer behavior from function name alone.** `LENGTH(ten)` may count characters in PostgreSQL while counting bytes in MySQL. That is why a statement that works in one DBMS can filter incorrectly in another while running without errors.

### 10.1. PostgreSQL: LENGTH and OCTET_LENGTH

PostgreSQL supports:

~~~sql
SELECT
    LENGTH('Café') AS do_dai_ky_tu,
    CHAR_LENGTH('Café') AS do_dai_ky_tu_2,
    OCTET_LENGTH('Café') AS do_dai_byte;
~~~

In a UTF-8 database with the literal as described, expected results are **4, 4, 5**.

Using on columns:

~~~sql
SELECT
    ma_nguoi_dung,
    LENGTH(ten_hien_thi) AS ky_tu,
    OCTET_LENGTH(ten_hien_thi) AS byte
FROM nguoi_dung;
~~~

When values use fixed-width **CHAR(n)**, blank-padding and cast rules can yield results different from TEXT/VARCHAR. Therefore, if trailing spaces matter, test against the exact column type.

### 10.2. MySQL: LENGTH Counts Bytes, CHAR_LENGTH Counts Characters

Common example in a database/column using **utf8mb4**:

~~~sql
SELECT
    CHAR_LENGTH('Café') AS ky_tu,
    LENGTH('Café') AS byte,
    OCTET_LENGTH('Café') AS byte_2;
~~~

When the literal is passed with an encoding supporting those characters, expected results are **4, 5, 5**.

Suppose you want to detect content longer than 20 characters:

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE CHAR_LENGTH(ten_hien_thi) > 20;
~~~

If you want to detect more than 20 bytes in the column's charset representation:

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE LENGTH(ten_hien_thi) > 20;
~~~

The two queries can return different row sets for Vietnamese text and emojis. If a column uses a non-UTF-8 charset, byte counts also differ. MySQL distinguishes charsets and collations; when testing, verify what the column and connection actually use.

### 10.3. SQL Server: LEN Differs from DATALENGTH

SQL Server commonly uses:

~~~sql
SELECT
    LEN('ABC') AS so_ky_tu,
    DATALENGTH('ABC') AS so_byte;
~~~

However, trailing spaces expose a critical difference:

~~~sql
SELECT
    LEN('AB ') AS do_dai_len,
    DATALENGTH('AB ') AS do_dai_byte;
~~~

In this example with an ordinary ASCII VARCHAR string, **LEN('AB ') = 2** because trailing spaces are ignored, while **DATALENGTH('AB ') = 3** because the space byte is counted.

With Unicode NVARCHAR:

~~~sql
SELECT
    LEN(N'AB ') AS do_dai_len,
    DATALENGTH(N'AB ') AS do_dai_byte;
~~~

In standard UTF-16 NVARCHAR representation, results are **2** and **6**. The **N** prefix makes the literal an NVARCHAR Unicode string, which is essential when storing Vietnamese characters or emojis in SQL Server.

**UTF-16 and collation note:** for non-BMP characters like emojis, LEN can count a **surrogate pair as one character** when using supplementary-character-aware (SC) collations, while other collations may count differently. `DATALENGTH(N'😊')` is typically **4 bytes** if stored as two UTF-16 units; that does not mean the emoji has four characters.

Additionally, **VARCHAR** under a UTF-8 collation in SQL Server has different byte lengths than single-byte VARCHAR or NVARCHAR. Never assume **DATALENGTH(x) / 2** always equals the character count of any Unicode string.

### 10.4. Oracle Database: LENGTH, LENGTHB, LENGTHC

Oracle provides multiple length functions:

~~~sql
SELECT
    LENGTH('Café') AS do_dai_ky_tu,
    LENGTHB('Café') AS do_dai_byte
FROM dual;
~~~

If the database uses **AL32UTF8**, and the literal is stored in precomposed form with an appropriate type, expected results are **4** and **5**.

The functions **LENGTHC**, **LENGTH2**, and **LENGTH4** measure according to different character/Unicode definitions in Oracle. Choosing among them depends on whether you want *characters in the current character set*, *complete Unicode characters*, or *UCS2/UCS4 code units*, as well as argument type limits.

**Common trap:** traditional Oracle treats zero-length character strings as **NULL** in many contexts. Thus, an expression like:

~~~sql
SELECT LENGTH('') FROM dual;
~~~

can return NULL, unlike 0 in PostgreSQL/MySQL/SQLite for ordinary empty strings. Do not build logic assuming "an empty string always has length 0" if your application must support multiple DBMSs.

Also, when declaring **VARCHAR2(n BYTE)** vs. **VARCHAR2(n CHAR)**, Oracle distinguishes byte limits from character limits; check default length semantics and physical column limits against the DBMS version.

### 10.5. SQLite: length(TEXT) and octet_length()

SQLite provides **length(X)**:

~~~sql
SELECT
    length('Café') AS so_ky_tu;
~~~

For Unicode strings stored as TEXT, length() normally returns **4** for the precomposed representation.

Modern SQLite versions (starting **3.43.0**) include **octet_length()**:

~~~sql
SELECT
    length('Café') AS so_ky_tu,
    octet_length('Café') AS so_byte;
~~~

In a UTF-8 encoded database with the sample string, expected results are **4** and **5**.

To measure bytes on older SQLite versions or binary values, cast appropriately to BLOB and call **length()**:

~~~sql
SELECT length(CAST('Café' AS BLOB)) AS so_byte;
~~~

However, the byte count when casting to BLOB depends on the active internal encoding. SQLite can store text in UTF-8 or UTF-16 and uses dynamic value typing. When exact UTF-8 byte counts are needed for network transmission, encode to UTF-8 explicitly in the application layer or verify the encoding in the query.

Another often-missed edge case: for TEXT containing an **embedded NUL character U+0000**, SQLite's length(X) may stop counting at the first NUL. Do not rely on length(TEXT) as absolute proof of code point count if data can contain embedded NULs.

## 11. Interpreting Length in VARCHAR(n) and NVARCHAR(n)

A column definition like:

~~~sql
CREATE TABLE khach_hang (
    ma_khach_hang INTEGER PRIMARY KEY,
    ten VARCHAR(100)
);
~~~

looks familiar, yet **100 does not mean the same thing across all systems**.

| System/Type | What to Understand |
|---|---|
| PostgreSQL VARCHAR(n) | Enforces a limit in characters, not simply n UTF-8 bytes |
| MySQL VARCHAR(n) | n represents character count in the column's charset; max byte size also depends on charset and row-size limits |
| SQL Server VARCHAR(n) | n is byte count in the type definition; with UTF-8, it holds fewer than n Unicode characters when multi-byte characters appear |
| SQL Server NVARCHAR(n) | n is the count of **byte pairs** (UTF-16 code units); supplementary characters require two units |
| Oracle VARCHAR2(n BYTE/CHAR) | Explicitly distinguishes byte vs. character length semantics depending on syntax and settings |
| SQLite VARCHAR(n) | SQLite generally **does not enforce an n-character limit** solely from declaring VARCHAR(n) under its flexible typing model |

Therefore, input length validation should start with a precise question:

- Do you require **at most 100 user-visible characters**?
- At most **100 Unicode code points**?
- At most **100 UTF-16 code units**?
- At most **100 UTF-8 bytes**?
- Or simply that data **does not exceed the specific DBMS column size**?

Without defining the exact unit first, using LENGTH or CHAR_LENGTH can lead to wrong conclusions.

### 11.1. Do Not Substitute Display Filters for Constraints

~~~sql
SELECT ma_khach_hang, ten
FROM khach_hang
WHERE CHAR_LENGTH(ten) <= 100;
~~~

This query only **filters rows** already stored; it does not block oversized data from entering the table. To enforce limits, you may need:

- Properly sized column types.
- **NOT NULL**, **CHECK** constraints, or application-layer validation.
- Consistent Unicode normalization and length-counting rules.
- Testing on the exact DBMS and column types.

Example of a length-checking constraint on a supporting system:

~~~sql
CREATE TABLE mo_ta_ngan (
    ma INTEGER PRIMARY KEY,
    noi_dung VARCHAR(200) NOT NULL,
    CONSTRAINT ck_do_dai
        CHECK (CHAR_LENGTH(noi_dung) <= 100)
);
~~~

Adapt syntax to your DBMS. CHECK only works if the DBMS enforces check constraints; systems also differ in how they evaluate NULL, empty strings, and CHAR_LENGTH.

## 12. NULL, Empty Strings, and Whitespace: Three Essential Test Cases

### 12.1. UPPER/LOWER(NULL) and LENGTH(NULL)

For the string functions covered in this lesson, NULL input generally yields NULL output:

~~~sql
SELECT
    UPPER(NULL) AS gia_tri_hoa,
    LOWER(NULL) AS gia_tri_thuong,
    CHAR_LENGTH(NULL) AS so_ky_tu;
~~~

In DBMSs supporting the example syntax, all three expressions return NULL under standard semantics. **NULL does not have length 0**, because no value exists to measure.

To display a "not entered" fallback:

~~~sql
SELECT
    ma_nguoi_dung,
    COALESCE(ten_hien_thi, 'NOT_ENTERED') AS ten_hien_thi
FROM nguoi_dung;
~~~

**COALESCE** substitutes NULL for expression display; it does not make NULL and empty strings identical in the data model.

### 12.2. Empty Strings

In PostgreSQL, MySQL, and SQLite, for a standard empty text value:

~~~sql
SELECT CHAR_LENGTH('') AS so_ky_tu;
~~~

Expected result is **0** in DBMSs supporting CHAR_LENGTH. In traditional Oracle, however, empty strings may be treated as NULL. In SQL Server, `LEN('')` typically returns **0**.

To detect **both NULL and empty strings**, the condition can be:

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE ten_hien_thi IS NULL
   OR ten_hien_thi = '';
~~~

Exact behavior of the **= ''** branch depends on empty-string semantics in the target DBMS; always verify in your target environment. To detect only NULL, use **IS NULL**, never equality comparison.

### 12.3. Trailing Whitespace

The string **'AB '** contains three characters if the trailing space is counted. Different functions return different results:

| Case | Typical Result |
|---|---|
| PostgreSQL CHAR_LENGTH('AB ') on TEXT/VARCHAR | 3 |
| MySQL CHAR_LENGTH('AB ') | 3 |
| MySQL LENGTH('AB ') in ASCII/UTF-8 | 3 bytes |
| SQL Server LEN('AB ') | 2 |
| SQL Server DATALENGTH('AB ') on regular ASCII VARCHAR | 3 bytes |
| Oracle LENGTH('AB ') on VARCHAR2 data | 3 |
| SQLite length('AB ') on TEXT | 3 |

This is why **LEN** in SQL Server is not a drop-in equivalent for CHAR_LENGTH in queries where trailing spaces matter.

To find rows containing only spaces, you can use TRIM:

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE TRIM(ten_hien_thi) = '';
~~~

However, TRIM usually strips a specific whitespace character set and may miss some Unicode whitespace characters. On Oracle, empty-string results also need extra care. A "whitespace-only" requirement must specify which characters count as whitespace.

### 12.4. Calling TRIM Before Measuring Length

~~~sql
SELECT
    ma_nguoi_dung,
    ten_hien_thi,
    CHAR_LENGTH(ten_hien_thi) AS do_dai_goc,
    CHAR_LENGTH(TRIM(ten_hien_thi)) AS do_dai_sau_trim
FROM nguoi_dung;
~~~

For **'AB '** in a DBMS where CHAR_LENGTH counts trailing spaces, **do_dai_goc = 3**, **do_dai_sau_trim = 2**.

The two counts serve different needs:

- **Original length:** actual number of characters in the stored value.
- **Trimmed length:** length after explicitly stripping boundary spaces.

Never apply TRIM implicitly if leading/trailing spaces carry business meaning, such as in passwords or exact-match values.

## 13. Unicode Normalization: "Looking Identical" Does Not Guarantee Equal Length

These two strings can appear identical on screen:

- **Café**: precomposed **é** character.
- **Café**: **e** + combining acute accent.

In UTF-8:

| Form | Code Points | Bytes |
|---|---:|---:|
| C + a + f + é | 4 | 5 |
| C + a + f + e + U+0301 | 5 | 6 |

This difference has direct consequences:

1. **CHAR_LENGTH** can return 4 for the precomposed form but 5 for the decomposed form.
2. **OCTET_LENGTH** in UTF-8 returns 5 vs. 6.
3. Equality checks or UNIQUE constraints may treat the two forms differently depending on collation and normalization.
4. UPPER/LOWER may transform code points under different rules.
5. If Java validates length on the application side and SQL validates on the DB side, they may use different counting units.

### 13.1. What Are NFC and NFD?

Unicode defines normalization forms, including:

- **NFC:** generally prefers precomposed/combined forms where possible.
- **NFD:** generally decomposes characters into base characters and combining marks via canonical decomposition.

For instance, a representation with combining marks can be converted into a precomposed form under NFC where applicable. Normalization changes code point counts and byte counts without necessarily altering visual appearance.

Standard SQL does not provide a universal Unicode normalization function implemented identically across all DBMSs. If an application requires storing strings in a unified Unicode form, decide where normalization occurs and test with the exact tool, driver, charset, and collation.

### 13.2. Do Not Confuse Case Conversion with Stripping Diacritics

~~~sql
SELECT LOWER('Café') AS ket_qua;
~~~

The normal result is **café**, keeping the accent. LOWER is not a "strip Vietnamese diacritics" function.

Consider two distinct requirements:

- **Case-insensitive:** 'Café' and 'CAFÉ' should match.
- **Accent-insensitive:** 'Café' and 'Cafe' should match.

A system may support the first requirement without supporting the second by default. Choose the collation or dedicated search/normalization mechanism per business rules.

## 14. Emojis, Combining Characters, and UI Limits

Consider the following strings:

| Visual Value | Structure | What to Test |
|---|---|---|
| **😊** | Single non-BMP code point | 4 UTF-8 bytes, 2 UTF-16 code units |
| **é** | e + combining acute accent | 2 code points, typically 1 visual grapheme |
| ZWJ family emoji | Multiple code points | 1 visual icon spanning many bytes |
| Country flag via two regional indicators | Two code points | May render as a single flag |
| Character with variation selector | Base character + variation selector | Altered visual style with >1 code point |

If a requirement specifies "at most 10 **user-visible** characters", apply **grapheme segmentation** using a Unicode-aware tool rather than blindly relying on:

~~~sql
WHERE CHAR_LENGTH(ten_hien_thi) <= 10
~~~

That SQL expression measures one quantity defined by the DBMS. It can enforce "at most 10 DBMS characters", but does not prove compliance with "10 visual graphemes" across all scripts.

Likewise, never treat UTF-8 byte length as a measure of display width. Characters can occupy 1 or 2 terminal cells, vary in font width, or combine into emoji clusters. Storage length and visual layout width are separate problems.

## 15. Checking Length in WHERE

Suppose business rules state:

- Display name **must not be blank**.
- Display name has at most **30 characters** under the DBMS's accepted length metric.
- NULL is not a valid name.

Query to find rows needing inspection:

~~~sql
SELECT
    ma_nguoi_dung,
    ten_hien_thi
FROM nguoi_dung
WHERE ten_hien_thi IS NULL
   OR CHAR_LENGTH(TRIM(ten_hien_thi)) = 0
   OR CHAR_LENGTH(ten_hien_thi) > 30;
~~~

In environments distinguishing empty strings from NULL, this catches NULL, empty/space-only strings, and overly long strings. On Oracle, the post-TRIM check must be adapted for empty-string-as-NULL semantics. If special Unicode whitespace is present, default TRIM may miss it.

**Do not treat this query as final validation for all inputs.** If the system requires grapheme limits or allowed-character rules, add logic per business specifications.

### 15.1. Separating Missing Data from Overly Long Data

To avoid losing classification detail, use CASE:

~~~sql
SELECT
    ma_nguoi_dung,
    ten_hien_thi,
    CASE
        WHEN ten_hien_thi IS NULL THEN 'MISSING'
        WHEN CHAR_LENGTH(TRIM(ten_hien_thi)) = 0 THEN 'EMPTY'
        WHEN CHAR_LENGTH(ten_hien_thi) > 30 THEN 'TOO_LONG'
        ELSE 'VALID_LENGTH'
    END AS ket_qua
FROM nguoi_dung;
~~~

CASE states the reason clearly. On some DBMSs, the empty check needs adjustment; moreover, "valid length" does not mean valid against all naming rules.

### 15.2. Checking Byte Limits

Suppose an integration service accepts strings of at most **64 UTF-8 bytes**. In PostgreSQL with a UTF-8 database:

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE OCTET_LENGTH(ten_hien_thi) > 64;
~~~

In MySQL with a utf8mb4 column:

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE LENGTH(ten_hien_thi) > 64;
~~~

In SQL Server, **DATALENGTH** measures bytes per the column's type and encoding:

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE DATALENGTH(ten_hien_thi) > 64;
~~~

However, if **ten_hien_thi** is NVARCHAR, DATALENGTH typically measures UTF-16 bytes, **not** UTF-8 bytes sent over the wire. If the true limit is UTF-8, measure bytes after **UTF-8 encoding** in the application layer or using a verified DBMS transcoding function.

### 15.3. When Do Length Predicates Affect Performance?

~~~sql
SELECT ma_nguoi_dung
FROM nguoi_dung
WHERE CHAR_LENGTH(ten_hien_thi) > 30;
~~~

Calling a function on a column can prevent the DBMS from using a standard B-tree index on the column's raw values to jump directly to matching rows. If frequent filtering is needed:

- Consider a computed/generated column or **expression index / functional index** if supported by the DBMS.
- Consider validating/storing length intentionally on write if the dataset is huge and the business requires it.
- Do not add indexes based on guesswork; inspect execution plans, selectivity, query frequency, and write overhead.
- Keep measurements aligned with business rules and character encodings.

## 16. Functions on Columns and Case-Insensitive Search Performance

Consider the query:

~~~sql
SELECT ma_nguoi_dung, email
FROM nguoi_dung
WHERE LOWER(email) = LOWER(?);
~~~

If there is a regular index on **email**, wrapping the column in **LOWER(email)** can prevent direct use of that index, depending on optimizer and index type.

Common design options:

1. **Case-insensitive collation** on the column or comparison when requirements allow.
2. **Expression index / functional index** on LOWER(email) if supported by the DBMS.
3. **Computed/generated column** holding a normalized search key, indexed and kept in sync.
4. **Normalize on write** when business rules define a single canonical storage format, while retaining the raw value if display requires it.
5. A product-specific data type or feature designed for case-insensitive comparisons.

Conceptual expression index example in PostgreSQL:

~~~sql
CREATE INDEX idx_nguoi_dung_email_lower
ON nguoi_dung (LOWER(email));
~~~

Afterward, `WHERE LOWER(email) = LOWER(?)` can benefit from the matching index, though whether the optimizer picks it still depends on row count, statistics, and execution plan.

Across MySQL, SQL Server, Oracle, and SQLite, syntax and support for expression indexes or computed columns differ. Verify against your **version and dialect** before implementing.

### 16.1. Application-Layer Normalization Does Not Replace Uniqueness Constraints

If you want **emails to be unique regardless of case**, enforce appropriate data rules and constraints in the database. Merely running:

~~~sql
SELECT ma_nguoi_dung
FROM nguoi_dung
WHERE LOWER(email) = LOWER(?);
~~~

to check "does it exist yet?" before INSERT suffers from race conditions under concurrent requests. Guaranteeing uniqueness requires a **UNIQUE constraint/index** with matching normalization semantics, transactions, and conflict handling per the DBMS. Also understand your product's email identity policy before assuming all case-variant emails belong together.

## 17. Testing Length Boundary Cases

When enforcing a limit, prepare test inputs **just below**, **at**, and **just above** the threshold.

For example, a **10-character** limit via CHAR_LENGTH:

| Case | Example | Expected |
|---|---|---|
| 9 characters | 'ABCDEFGHI' | Valid |
| 10 characters | 'ABCDEFGHIJ' | Valid |
| 11 characters | 'ABCDEFGHIJK' | Invalid |
| 10 Vietnamese accented chars | 10-code-point string | Verify per DBMS |
| Emoji | Code point count differs from UTF-16 units | Confirm counting unit |
| Empty string | '' | Depends on empty-value rule |
| NULL | NULL | Depends on required-field rule |
| Trailing whitespace | 'ABC ' | Decide whether spaces count or get trimmed |

For a **10 UTF-8 byte** limit, a different test set is needed:

| String | Code Points | UTF-8 Bytes | Exceeds 10 Bytes? |
|---|---:|---:|---|
| 'ABCDEFGHIJ' | 10 | 10 | No |
| 'ABCDEFGHIJK' | 11 | 11 | Yes |
| '😊😊' | 2 | 8 | No |
| '😊😊😊' | 3 | 12 | Yes |
| 'Café' | 4 | 5 | No |
| 'Hà Nội' | 6 | 9 | No |

Test suites should target specific bugs: a string with few code points but many bytes catches **CHAR_LENGTH** misuse when a **byte limit** is required; combining marks expose differences between code points and graphemes.

### 17.1. A Dedicated Test for Trailing Spaces

Use the exact value **'AB '**:

- If checking length **including trailing spaces**, expected length is 3.
- Using SQL Server **LEN**, typical result is 2.
- If explicitly trimming first, result can be 2.
- With fixed-width CHAR, blank-padding rules can change the result.

Lock down the question upfront: do **trailing spaces in raw input** count toward the limit?

### 17.2. A Dedicated Test for Unicode Normalization

Create two values:

- One containing **precomposed é**.
- One containing **e + U+0301**.

Then check:

- Are they stored as the same string without explicit normalization?
- What does the DBMS character-length function return?
- What does the byte-length function return?
- Does UPPER/LOWER make them equal under `=`?
- Under a UNIQUE constraint, does the DBMS/collation treat them as duplicates?

Record test outcomes alongside **DBMS, version, charset, and collation**. Never assume two Unicode sequences are identical just because they look indistinguishable to the naked eye.

## 18. Length Functions for BLOBs and Binary Data

A **BLOB/BINARY/VARBINARY** column holds binary data, not necessarily text. When measuring an image file or data packet:

- Measure **byte count** of the binary payload.
- Never apply UPPER/LOWER to binary data as if it were text.
- Never interpret a BLOB's byte count as a character count without decoding with a specific charset.

In DBMSs with DATALENGTH or OCTET_LENGTH supporting binary types, you can read the value's byte count directly.

However, the **same LENGTH name** can behave differently depending on input type:

- In SQLite, **length(BLOB)** counts bytes, while **length(TEXT)** counts characters per SQLite's rules.
- In MySQL, **LENGTH(string)** counts bytes of the string in its character set.
- In SQL Server, **DATALENGTH(varbinary_col)** returns binary byte count.

Therefore, before comparing measurements, confirm whether the column is **TEXT** or **BLOB** and which type the function receives.

## 19. Converting Between Strings and Bytes in Java/JDBC

When a Java application interacts with SQL, remember **Java String.length()** is neither **UTF-8 byte length** nor always SQL character count.

Example:

~~~java
import java.nio.charset.StandardCharsets;

public class DoDaiChuoi {
    public static void main(String[] args) {
        String s1 = "Café";
        String s2 = "😊";

        System.out.println(s1.length()); // 4 UTF-16 units
        System.out.println(s1.codePointCount(0, s1.length())); // 4 code points
        System.out.println(s1.getBytes(StandardCharsets.UTF_8).length); // 5 bytes

        System.out.println(s2.length()); // 2 UTF-16 units
        System.out.println(s2.codePointCount(0, s2.length())); // 1 code point
        System.out.println(s2.getBytes(StandardCharsets.UTF_8).length); // 4 bytes
    }
}
~~~

These are three distinct measurements:

| Java | Returns |
|---|---|
| **s.length()** | Number of UTF-16 code units |
| **s.codePointCount(0, s.length())** | Number of Unicode code points in the range |
| **s.getBytes(UTF_8).length** | Byte count when encoded in UTF-8 |

**Never assume codePointCount equals user-visible characters.** A single grapheme can contain multiple code points.

### 19.1. Unicode Normalization in Java

If storing Unicode NFC is required, Java provides a standard API:

~~~java
import java.text.Normalizer;

String input = "Cafe\u0301";
String normalized = Normalizer.normalize(input, Normalizer.Form.NFC);
~~~

In the example, **input** has e + combining acute accent, while **normalized** uses precomposed é. Normalization should be an architectural decision applied consistently across all write paths and before length validation.

### 19.2. Case Conversion in Java Differs from SQL

In Java:

~~~java
import java.util.Locale;

String key = "ABC-123";
String lower = key.toLowerCase(Locale.ROOT);
String upper = key.toUpperCase(Locale.ROOT);
~~~

**Locale.ROOT** is generally appropriate for codes/symbols not tied to a natural language. When handling person names or localized text, choose an appropriate language policy.

Java's **toLowerCase/toUpperCase** is not guaranteed to match the **DBMS's LOWER/UPPER** for every Unicode character and version. Differences can stem from Unicode versions, locales, collations, or mapping algorithms.

If an application needs a stable search key across environments, define **one official normalization rule** and test end-to-end rather than assuming every layer behaves identically.

### 19.3. Passing Values with PreparedStatement

~~~java
String sql = """
    SELECT ma_nguoi_dung, email
    FROM nguoi_dung
    WHERE LOWER(email) = LOWER(?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "LINH@EXAMPLE.COM");

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getInt("ma_nguoi_dung"));
        }
    }
}
~~~

**PreparedStatement** passes parameters as values, reducing SQL injection risk and quoting bugs. It does not automatically resolve collation, character length, or Unicode normalization differences. If a parameter can be NULL, distinguish "do not filter" from "search for NULL values".

## 20. Real-World Application Scenarios

### 20.1. Normalizing Product Codes on Display

Suppose product codes are stored as **'abc-001'** while the UI requires uppercase display:

~~~sql
SELECT
    ma_san_pham,
    UPPER(ma_san_pham) AS ma_hien_thi,
    ten_san_pham
FROM san_pham;
~~~

Advantage: no need to modify the stored code in the table. However, if product codes are case-sensitive integration keys, displaying them via UPPER can mislead users into conflating distinct codes. Define valid character sets and case sensitivity upfront.

### 20.2. Finding Names Too Long for the UI

Suppose the UI allocates space for names up to 30 DBMS characters:

~~~sql
SELECT
    ma_nguoi_dung,
    ten_hien_thi,
    CHAR_LENGTH(ten_hien_thi) AS do_dai
FROM nguoi_dung
WHERE CHAR_LENGTH(ten_hien_thi) > 30;
~~~

This list helps administrators spot data that may need shortening. However, **actual rendered width on screen** also depends on font, variable-width glyphs, emojis, and wrapping. Thirty "W" characters render much wider than thirty "i" characters.

### 20.3. Checking Byte Limits for an API

Suppose a system accepts filenames up to **255 UTF-8 bytes**. In the Java layer:

~~~java
import java.nio.charset.StandardCharsets;

boolean valid = fileName.getBytes(StandardCharsets.UTF_8).length <= 255;
~~~

In SQL, if the column stores UTF-8 and OCTET_LENGTH measures UTF-8 bytes:

~~~sql
SELECT ma_tai_lieu, ten_file
FROM tai_lieu
WHERE OCTET_LENGTH(ten_file) > 255;
~~~

If the DBMS stores UTF-16 or another charset, transcode/measure in the appropriate layer; DATALENGTH on NVARCHAR does not directly reflect the UTF-8 byte count the API will receive.

Beyond byte count, filenames face forbidden characters, reserved names, path rules, and target-system Unicode normalization. Measuring byte length is only one part of validation.

### 20.4. Filtering Anomalous Data Before Migrating DBMSs

When migrating from PostgreSQL to MySQL, an old query:

~~~sql
SELECT ma_nguoi_dung
FROM nguoi_dung
WHERE LENGTH(ten_hien_thi) > 50;
~~~

checks character length on PostgreSQL text. Ported verbatim to MySQL, **LENGTH** switches to measuring bytes. A Vietnamese name with 40 characters but 65 UTF-8 bytes will match in MySQL while not matching in PostgreSQL.

To preserve the "more than 50 characters" meaning in MySQL, use:

~~~sql
SELECT ma_nguoi_dung
FROM nguoi_dung
WHERE CHAR_LENGTH(ten_hien_thi) > 50;
~~~

This is a classic example of a **migration bug where syntax remains valid while semantics change**. An ASCII-only test dataset will not catch it because in UTF-8, ASCII character count equals byte count.

### 20.5. Finding Strings Without Meaningful Content

Suppose a display name may be NULL, empty, or space-only:

~~~sql
SELECT
    ma_nguoi_dung,
    ten_hien_thi
FROM nguoi_dung
WHERE ten_hien_thi IS NULL
   OR CHAR_LENGTH(TRIM(ten_hien_thi)) = 0;
~~~

This illustrates the pattern for DBMSs supporting CHAR_LENGTH and distinguishing empty strings. If using Oracle or needing to detect non-default Unicode whitespace, adjust the condition. In production, explicitly define which characters count as "no content".

## 21. Test Checklist: Characters, Bytes, NULL, and Case Conversion

A good test suite pairs **concrete inputs** with **expected measurement units**.

| Case | Value | What to Verify |
|---|---|---|
| ASCII | 'ABC' | Both character count and UTF-8 byte count are 3 |
| Precomposed accented letter | 'Café' | 4 code points, 5 UTF-8 bytes |
| Combining mark | 'Café' | 5 code points, 6 UTF-8 bytes |
| Emoji | '😊' | 1 code point, 4 UTF-8 bytes, 2 UTF-16 units |
| Trailing space | 'AB ' | LEN (SQL Server) and CHAR_LENGTH can differ |
| Empty | '' | 0 in many DBMSs; Oracle has special empty-string semantics |
| Missing data | NULL | String functions typically return NULL |
| Uppercase | 'LINH' | LOWER returns 'linh' in standard Latin |
| Lowercase | 'linh' | UPPER returns 'LINH' in standard Latin |
| Vietnamese diacritics | 'Hà Nội' | Must test with proper charset/collation |
| Embedded NUL | TEXT containing U+0000 | SQLite length(TEXT) has special counting limits |
| Very long names | 100, 101 characters | Distinguish >=, > and input bounds |

When testing across multiple DBMSs, also record:

- **DBMS version**.
- Database and column **encoding/charset**.
- **Collation** applied to expressions.
- **Column type**: VARCHAR, CHAR, NVARCHAR, TEXT, BLOB, etc.
- **How strings are loaded** via driver; whether Unicode prefixes or bind parameters are used.
- **Expected semantics**: code points, graphemes, UTF-16 units, or bytes in which encoding.

You cannot rely solely on screenshots of displayed output to prove two Unicode sequences are identical: precomposed and combining-mark strings often render identically.

## 22. Common Bugs and Misconceptions

| Misconception or Bug | Why It Is Wrong or Misleading | Fix |
|---|---|---|
| "UPPER/LOWER will strip Vietnamese diacritics." | They primarily change letter case | Separate case-insensitivity from accent-insensitivity |
| "LOWER produces the same string on every DBMS." | Unicode, locale, collation, and versions can differ | Define normalization rules and test |
| "Calling UPPER in SELECT modifies the stored data." | SELECT only computes output expressions | Use write-time rules if canonical storage is desired |
| "LENGTH always returns character count." | MySQL LENGTH counts bytes; PostgreSQL LENGTH(text) usually counts characters | Choose the right function for your DBMS |
| "One Unicode character always equals one byte." | UTF-8 uses 1–4 bytes per code point | Measure OCTET_LENGTH/bytes in the target encoding |
| "Java String.length() equals visible characters." | Java counts UTF-16 code units; graphemes can span multiple code points | Use the measurement matching your goal |
| "An emoji always has length 1 in every system." | Multi-code-point emojis exist; UTF-16 uses surrogate pairs | Check code points, graphemes, and bytes |
| "LEN('AB ') = 3 in SQL Server." | LEN typically ignores trailing spaces | Use a function suited to your unit and space handling |
| "Empty strings always behave like NULL." | Many DBMSs distinguish them; Oracle is an exception | Test NULL and '' separately |
| "CHAR_LENGTH <= 50 proves it fits in a 50-byte column." | Unicode characters can take multiple bytes | Check byte count in the target encoding |
| "DATALENGTH(NVARCHAR) equals UTF-8 bytes." | SQL Server NVARCHAR typically uses UTF-16 | Measure after converting to UTF-8 if UTF-8 is required |
| "Two visually identical strings must have the same length." | Unicode allows multiple representations | Check NFC/NFD and code point sequences |
| "LOWER(x) = LOWER(?) always uses a normal index on x." | Functions on columns can block direct index use | Check query plan, collation, or expression indexes |
| "UPPER(email) before INSERT prevents duplicate emails." | Has semantic gaps and race conditions | Use UNIQUE constraints/indexes matching normalization rules |
| "Trailing spaces do not matter." | Affects length, comparisons, and integration protocols | Decide keep vs. trim and test boundaries |
| "DATALENGTH equals disk usage." | Row storage includes metadata, compression, indexes | Use DBMS storage statistics tools |
| "Every visible character has fixed display width." | Fonts, graphemes, emojis, and layout vary | Measure in the UI when layout is the goal |

## 23. Self-Practice Exercises

### Exercise 1 — Case Conversion in SELECT

Table **san_pham** has code **'sp-a01'**. Write a SQL query returning the product code in uppercase without altering the stored column.

<details>
<summary>Suggested answer</summary>

~~~sql
SELECT ma_san_pham, UPPER(ma_san_pham) AS ma_hien_thi
FROM san_pham;
~~~

For the given data, ma_hien_thi is **SP-A01**. SELECT does not modify stored values.

</details>

### Exercise 2 — Case-Insensitive Lookup

Write a condition to find rows where ten_hien_thi matches **LINH**, **Linh**, or **linh** under standard Latin rules.

<details>
<summary>Suggested answer</summary>

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE LOWER(ten_hien_thi) = LOWER(?);
~~~

Bind parameter **'linh'**. Verify results under your target collation/DBMS; if specialized casing rules apply, choose an appropriate collation.

</details>

### Exercise 3 — Characters vs. Bytes

Assume UTF-8 encoding. How many code points and how many bytes does **'Café'** (using precomposed é) have?

<details>
<summary>Suggested answer</summary>

**4 code points** and **5 UTF-8 bytes**. The three ASCII letters C, a, f use one byte each; precomposed é uses two bytes.

</details>

### Exercise 4 — Two Visually Similar Unicode Forms

String 1 consists of **C + a + f + é**. String 2 consists of **C + a + f + e + U+0301**. Are their character lengths and UTF-8 byte lengths the same?

<details>
<summary>Suggested answer</summary>

No. Form 1 has 4 code points and 5 UTF-8 bytes. Form 2 has 5 code points and 6 UTF-8 bytes. They may look nearly identical on screen and can be normalized into a common form under appropriate rules.

</details>

### Exercise 5 — Porting SQL from PostgreSQL to MySQL

In PostgreSQL, the query:

~~~sql
SELECT ma_nguoi_dung
FROM nguoi_dung
WHERE LENGTH(ten_hien_thi) > 30;
~~~

finds names longer than 30 characters. When migrating to MySQL, what function should replace LENGTH?

<details>
<summary>Suggested answer</summary>

~~~sql
SELECT ma_nguoi_dung
FROM nguoi_dung
WHERE CHAR_LENGTH(ten_hien_thi) > 30;
~~~

MySQL LENGTH typically counts bytes; CHAR_LENGTH counts characters under MySQL rules.

</details>

### Exercise 6 — LEN and Trailing Whitespace

In SQL Server, do **LEN('AB ')** and **DATALENGTH('AB ')** return the same result when the literal is a regular ASCII VARCHAR?

<details>
<summary>Suggested answer</summary>

No. **LEN('AB ') typically returns 2** because it ignores trailing spaces; **DATALENGTH('AB ') returns 3 bytes**.

</details>

### Exercise 7 — Emoji and Java String

For a Java String containing **'😊'**, what are these values?

- s.length()
- s.codePointCount(0, s.length())
- s.getBytes(StandardCharsets.UTF_8).length

<details>
<summary>Suggested answer</summary>

**2**, **1**, and **4**, respectively. This emoji needs two UTF-16 code units, is one Unicode code point, and uses four bytes in UTF-8.

</details>

### Exercise 8 — API Byte Constraint

An API limits filenames to 10 UTF-8 bytes. Between **'ABCDEFGHIJ'** and **'😊😊😊'**, which exceeds the limit? Why is `CHAR_LENGTH <= 10` insufficient?

<details>
<summary>Suggested answer</summary>

'ABCDEFGHIJ' has 10 UTF-8 bytes and fits. '😊😊😊' has 12 UTF-8 bytes and exceeds the limit despite having only three code points. CHAR_LENGTH measures characters, not UTF-8 bytes directly.

</details>

### Exercise 9 — NULL

If ten_hien_thi = NULL, which condition matches that row?

~~~sql
-- A
WHERE LOWER(ten_hien_thi) = ''

-- B
WHERE CHAR_LENGTH(ten_hien_thi) = 0

-- C
WHERE ten_hien_thi IS NULL
~~~

<details>
<summary>Suggested answer</summary>

**C**. LOWER(NULL) and CHAR_LENGTH(NULL) typically return NULL; `=` comparison with NULL evaluates to UNKNOWN, so WHERE excludes the row. Use IS NULL to match missing values.

</details>

### Exercise 10 — Checking a String After TRIM

A table has ten_hien_thi = **'  LINH  '**. Write an expression to obtain the lowercase form without leading or trailing spaces.

<details>
<summary>Suggested answer</summary>

~~~sql
SELECT LOWER(TRIM(ten_hien_thi)) AS ten_da_chuan_hoa
FROM nguoi_dung;
~~~

The typical result is **'linh'**. Default TRIM rules do not necessarily cover every Unicode whitespace character.

</details>

### Exercise 11 — Finding Records Longer Than 50 Characters or Missing a Name

Write a WHERE clause to find names longer than 50 characters **or** NULL in a DBMS supporting CHAR_LENGTH.

<details>
<summary>Suggested answer</summary>

~~~sql
SELECT ma_nguoi_dung, ten_hien_thi
FROM nguoi_dung
WHERE CHAR_LENGTH(ten_hien_thi) > 50
   OR ten_hien_thi IS NULL;
~~~

The two branches separate exceeding the length limit from missing data.

</details>

### Exercise 12 — Why Might Search Be Slow?

A query has **WHERE LOWER(email) = LOWER(?)**; the table has a regular index on email and millions of rows. Name two improvement strategies to consider.

<details>
<summary>Suggested answer</summary>

You can use a **case-insensitive collation** matching business rules, or create an **expression/functional index** on LOWER(email) if supported by the DBMS. Another option is an indexed computed/generated search key. Inspect execution plans on real data; no option can be assumed faster without testing.

</details>

### Exercise 13 — Empty Strings in Oracle

Why should you not assume **LENGTH('') = 0** if an application must run on Oracle Database?

<details>
<summary>Suggested answer</summary>

Traditional Oracle treats empty strings as NULL in many contexts. Thus LENGTH('') can return NULL. Check the exact product, version, and data type.

</details>

### Exercise 14 — Representation Bytes vs. Disk Bytes

A column has OCTET_LENGTH = 100. Can you conclude the row containing that column uses exactly 100 bytes on disk?

<details>
<summary>Suggested answer</summary>

No. OCTET_LENGTH measures encoded value bytes per the function/DBMS; disk usage also depends on row metadata, alignment, compression, out-of-line storage, indexes, and many other factors.

</details>

## 24. Function Selection Workflow in Real Projects

When given requirements involving UPPER, LOWER, or length measurement, follow these steps:

### Step 1 — State the Goal Clearly

- Do you need **uppercase/lowercase display** or **case-insensitive matching**?
- Should **diacritics be preserved or ignored**?
- Should length be measured in **code points**, **graphemes**, **UTF-16 units**, or **bytes**?
- If bytes, **bytes in which encoding**?

### Step 2 — Identify Column Types and DBMS

Check **VARCHAR, NVARCHAR, CHAR, TEXT, or BLOB**, along with charset, collation, version, and configuration. Never carry assumptions verbatim from MySQL to PostgreSQL or from SQL Server to Oracle.

### Step 3 — Pick the Matching Functions

- UPPER/LOWER for DBMS-defined case conversion.
- CHAR_LENGTH/CHARACTER_LENGTH or equivalent character-counting function.
- OCTET_LENGTH/LENGTHB/DATALENGTH or equivalent byte-counting function when bytes are required.
- TRIM, COALESCE, CASE if business rules require whitespace or NULL handling.
- Application-layer Unicode tools if normalization or visual grapheme counts are required.

### Step 4 — Test with Fault-Revealing Inputs

Test at least **ASCII, accented Vietnamese, emojis, combining-mark Unicode forms, empty strings, NULL, leading/trailing spaces, and boundary lengths**. An ASCII-only test suite cannot prove you used the right character/byte measurement.

### Step 5 — Check Data and Performance Impacts

UPPER/LOWER in SELECT only transforms output; using them in WHERE can affect index usage. If planning a normalized column and UNIQUE constraint, verify business policy, write rules, and concurrency. When checking storage size, distinguish encoded string size from physical database file size.

## 25. Final Takeaways

1. **UPPER** converts text toward uppercase and **LOWER** toward lowercase; used in SELECT, they **do not modify stored data**.
2. Case conversion **does not strip diacritics**, perform Unicode normalization, or implement full linguistic matching. **Collation** and DBMS version can alter results.
3. **Character count** and **byte count** are distinct metrics. In UTF-8, ASCII uses 1 byte, many accented characters use 2–3 bytes, and emojis can use 4 bytes.
4. **One user-visible character** can span multiple Unicode code points; **Java String.length()** counts UTF-16 code units, not UTF-8 bytes or graphemes.
5. **PostgreSQL LENGTH(text)** usually counts characters; **MySQL LENGTH(text)** counts bytes; **SQL Server LEN** ignores trailing spaces; **DATALENGTH** counts bytes by string type; **Oracle LENGTHB** counts bytes; **SQLite length(TEXT)** has its own rules.
6. **CHAR_LENGTH/CHARACTER_LENGTH** and **OCTET_LENGTH** express intent more clearly where supported, though column type, charset, and implementation details still matter.
7. **NULL does not have length 0**. String functions on NULL generally return NULL; use **IS NULL** to test for missing values.
8. **VARCHAR(n)** limits do not always share the same unit across DBMSs. If an API enforces a byte limit, measure in the **encoding the API uses**, not solely character count or column size.
9. Functions in WHERE like **LOWER(email)** can affect indexing; evaluate collations, expression indexes, or normalized search keys based on real workload needs.
10. For international and Vietnamese data, test **diacritics, Unicode normalization, emojis, empty strings, and trailing spaces** before deploying length or search rules.

### Reference Documentation for Implementation

To verify function names, type support, and version-specific behavior, consult official documentation under **string functions**, **character sets**, **collation**, **Unicode**, **length semantics**, and **index expressions**:

- **PostgreSQL Documentation:** *String Functions and Operators*, *Character Types*, *Collation Support*.
- **MySQL Reference Manual:** *String Functions and Operators*, *Character Sets and Collations*, *String Data Types*.
- **Microsoft Learn — Transact-SQL:** *UPPER*, *LOWER*, *LEN*, *DATALENGTH*, *Collation and Unicode Support*.
- **Oracle Database SQL Language Reference:** *UPPER*, *LOWER*, *LENGTH*, *LENGTHB*, *LENGTHC*, *LENGTH2*, *LENGTH4*, *Data Type Comparison Rules*.
- **SQLite Documentation:** *Core Functions*, *Datatypes In SQLite*, *The SQLite Expression Language*, *Collation*.

In any production system, the most important question is always **"which unit am I measuring or converting, under which rules and character encoding?"** Answering that question before choosing a function prevents most bugs involving letter case and text length.
