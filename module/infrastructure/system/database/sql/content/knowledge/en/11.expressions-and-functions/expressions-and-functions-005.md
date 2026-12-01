# SUBSTRING, TRIM, REPLACE, and Text Normalization in SQL

Text data in relational databases often arrives from many sources: signup forms, CSV files, APIs, manual entry, or legacy systems. The same customer name might be entered as `'Nguyen Van An'`, `'  Nguyen Van An  '`, or `'Nguyen   Van An'`. An item code might include hyphens `-` for readability while a reconciliation system uses only letters and digits. If you compare strings directly without understanding how they are processed, search, reporting, and duplicate-detection queries can yield unexpected results.

In SQL, three very common function groups are:

- **`SUBSTRING` / `SUBSTR`:** extracts a portion of text by position and length.
- **`TRIM` / `LTRIM` / `RTRIM`:** strips characters from the start or end of a string, usually whitespace.
- **`REPLACE`:** replaces occurrences of a substring within text with another string.

Combining these functions with `LOWER`, `UPPER`, `CHAR_LENGTH`, `POSITION`, regular expressions, and Unicode rules forms a **text normalization pipeline**. However, a cleaning step that makes sense for product codes may not suit person names, emails, or addresses: you must define **business intent** before altering data.

This lesson uses **PostgreSQL** as the primary SQL dialect for consistent hands-on examples. The comparison section at the end highlights syntax and behavior differences to watch for in MySQL, SQL Server, and Oracle Database.

## 1. How Is Text Processed in SQL?

A **character string** (*string*) is a sequence of characters, such as `'Mechanical keyboard'`. Strings can contain spaces, digits, punctuation, Unicode characters, or even control characters depending on the data type and DBMS. In SQL, string literals are written in **single quotes**:

~~~sql
SELECT
    'Mechanical keyboard' AS ten_san_pham,
    'SP-001-A' AS ma_san_pham;
~~~

Double quotes serve a different purpose in standard SQL: quoting **identifiers** (table/column names), such as `"Customer Name"`. Do not use double quotes to represent text strings when writing SQL under PostgreSQL rules.

Distinguish the following:

| Value | Meaning | Processing Consequence |
| --- | --- | --- |
| `'ABC'` | String with three basic Latin characters | Can be sliced by character position |
| `' ABC '` | Has one space on each end | Standard `TRIM` reduces it to `'ABC'` |
| `'A  B'` | Has two spaces **in the middle** | `TRIM` does not collapse internal spaces |
| `''` | Empty string in PostgreSQL | Not `NULL` |
| `NULL` | Missing/unknown value | Not the four-letter string `'NULL'` |
| `'Tiếng Việt'` | Unicode string | Character count does not necessarily equal UTF-8 byte count |

Most standard string functions return `NULL` when the input text argument is `NULL`. A normalization expression used for data matching must explicitly decide whether to **preserve `NULL`** or **substitute another value**, because the two behaviors carry different business meanings.

### 1.1. Character Length Differs from Byte Length

In PostgreSQL with UTF-8 encoding:

~~~sql
SELECT
    char_length('SQL') AS so_ky_tu,
    octet_length('SQL') AS so_byte;
~~~

Both are `3` for the ASCII string `SQL`. However, Vietnamese characters often occupy multiple UTF-8 bytes:

~~~sql
SELECT
    char_length('Đ') AS so_ky_tu,
    octet_length('Đ') AS so_byte;
~~~

For the letter `Đ` in standard Unicode representation, `char_length` is `1` while `octet_length` is `2`. `SUBSTRING` on **text types** in PostgreSQL operates on character positions, not byte offsets of the encoded string. When processing raw bytes of files or protocols, use binary types and binary functions.

A deeper point: **characters counted in a Unicode string** do not always match "one character visible to the human eye." Accented letters can be a precomposed code point or a base letter plus combining mark; complex emojis can consist of multiple code points. Therefore, do not rely on DBMS character-based `SUBSTRING` as a complete replacement for a UI **grapheme cluster** processor.

## 2. SUBSTRING: Extracting Part of a Text String

`SUBSTRING` takes a string expression, a starting position, and usually a length to extract. Standard-style syntax in PostgreSQL:

~~~sql
SUBSTRING(chuoi FROM vi_tri FOR do_dai)
~~~

Example:

~~~sql
SELECT
    SUBSTRING('ABCDEFG' FROM 2 FOR 3) AS doan_1,
    SUBSTRING('ABCDEFG' FROM 5) AS doan_2;
~~~

Results:

| doan_1 | doan_2 |
| --- | --- |
| `BCD` | `EFG` |

In PostgreSQL, **character positions start at 1**: `A` is at position 1, `B` is at position 2. Length `3` means extracting three characters. Without `FOR`, the query extracts from the starting position to the end of the string.

### 2.1. Boundary Cases

~~~sql
SELECT
    SUBSTRING('ABCDE' FROM 1 FOR 2) AS hai_ky_tu_dau,
    SUBSTRING('ABCDE' FROM 4 FOR 99) AS vuot_dai,
    SUBSTRING('ABCDE' FROM 3 FOR 0) AS do_dai_khong;
~~~

In PostgreSQL:

- `hai_ky_tu_dau` is `'AB'`;
- `vuot_dai` is `'DE'` because the string ends before reaching 99 characters;
- `do_dai_khong` is `''`, an empty string.

Do not assume negative positions, position 0, or negative lengths behave **the same way across DBMSs**. When designing slicing logic, use positive positions and validate lengths; if you need to slice from the end of a string, use a dedicated function such as `RIGHT` (if supported by the DBMS) or a tested formula.

### 2.2. Slicing Fixed-Format Codes

Suppose product codes always follow the format `SP-2026-0007`:

~~~sql
SELECT
    SUBSTRING('SP-2026-0007' FROM 1 FOR 2) AS loai,
    SUBSTRING('SP-2026-0007' FROM 4 FOR 4) AS nam,
    SUBSTRING('SP-2026-0007' FROM 9 FOR 4) AS so_thu_tu;
~~~

The results are `SP`, `2026`, and `0007`, respectively. Using fixed positions **only works when the format is guaranteed**. If data contains codes like `SP-26-7` or a different delimiter, positional slicing returns the wrong substring without necessarily raising a SQL error.

When codes have variable formats, use appropriate parsing rules—such as finding delimiter positions with `POSITION`, using `SPLIT_PART` in PostgreSQL, or regular expression functions. For critical identifiers, enforce the format on write.

### 2.3. Combining with POSITION When the Index Is Unknown Ahead of Time

For example, extracting the part before the `@` character:

~~~sql
SELECT
    SUBSTRING('an@example.com' FROM 1
        FOR POSITION('@' IN 'an@example.com') - 1
    ) AS phan_truoc_a_cong;
~~~

The result is `an`. `POSITION('@' IN chuoi)` in PostgreSQL returns the first occurrence index of `@`, or `0` if not found. Therefore, **check that the delimiter exists before subtracting 1**:

~~~sql
SELECT
    CASE
        WHEN POSITION('@' IN email) > 0
            THEN SUBSTRING(email FROM 1
                FOR POSITION('@' IN email) - 1)
        ELSE NULL
    END AS phan_truoc_a_cong
FROM (VALUES
    ('an@example.com'),
    ('input_without_at_sign'),
    (NULL)
) AS v(email);
~~~

`CASE` here makes it explicit that a string without `@` does not produce a valid split. This is merely **splitting on a delimiter**, not proving the input is a standards-compliant email address.

## 3. TRIM: Removing Characters from Both Ends of a String

`TRIM` is used to strip unwanted characters from the **start and/or end** of a string. By default, the most common form strips regular spaces:

~~~sql
SELECT
    TRIM('   Keyboard   ') AS ca_hai_dau;
~~~

The result is `'Keyboard'`.

There are three directional options:

~~~sql
SELECT
    TRIM(LEADING  FROM '   SQL   ') AS bo_dau,
    TRIM(TRAILING FROM '   SQL   ') AS bo_cuoi,
    TRIM(BOTH     FROM '   SQL   ') AS bo_hai_dau;
~~~

In PostgreSQL:

| Expression | Result | Explanation |
| --- | --- | --- |
| `TRIM(LEADING FROM '   SQL   ')` | `'SQL   '` | Strips leading whitespace |
| `TRIM(TRAILING FROM '   SQL   ')` | `'   SQL'` | Strips trailing whitespace |
| `TRIM(BOTH FROM '   SQL   ')` | `'SQL'` | Strips both ends |

The corresponding PostgreSQL-specific functions are `ltrim(text)`, `rtrim(text)`, and `btrim(text)`. Names and default behaviors of vendor-specific functions can vary across DBMSs; standard `TRIM` syntax is generally more portable.

### 3.1. TRIM Does Not Remove Whitespace in the Middle

~~~sql
SELECT
    TRIM('  Nguyen   Van   An  ') AS ho_ten_da_trim;
~~~

The result is `'Nguyen   Van   An'`. The three spaces between words remain. If **a single space between words** is required, an additional step is needed; `TRIM` alone cannot do it.

### 3.2. Specifying Characters to Strip

PostgreSQL supports:

~~~sql
SELECT
    TRIM(BOTH '-' FROM '---SP-001---') AS ma_da_trim;
~~~

The result is `'SP-001'`. The `-` **in the middle** is preserved because `TRIM` only removes boundary characters.

PostgreSQL also supports `btrim(text, characters)`:

~~~sql
SELECT
    btrim('..--ABC--..', '.-') AS ket_qua;
~~~

The result is `'ABC'`. Here the `'.-'` argument of **PostgreSQL `btrim`** is a **character set**, meaning every `.` or `-` at either end is removed until a different character is encountered. It does not require matching the literal sequence `'.-'` at the boundary.

**Do not generalize the "character set" mechanism to every DBMS.** For example, MySQL supports `TRIM(BOTH remstr FROM str)`, where `remstr` is treated as a **substring to be repeatedly removed at the ends**. With multi-character strings, results can differ from PostgreSQL's `btrim`.

### 3.3. Spaces, Tabs, Newlines, and Unicode

By default, `TRIM` is not a universal tool for deleting every character a human perceives as whitespace. Source data may contain:

- Regular space `U+0020`;
- Tab `U+0009`, newline `U+000A`, carriage return `U+000D`;
- Non-breaking space (*no-break space*, `U+00A0`);
- Other Unicode whitespace characters.

PostgreSQL example when exact characters to strip are known:

~~~sql
SELECT
    btrim(E'\t  Keyboard  \n', E' \t\n\r') AS ket_qua;
~~~

The result is `'Keyboard'`: the second argument lists the boundary characters to remove. If the data contains NBSP, the list must be designed accordingly rather than assuming default `TRIM` will strip it.

**Note:** `TRIM` is useful for cleaning single-line text, but stripping tabs/newlines can **destroy formatting information** in multi-line content. Distinguish name/code columns from free-form text columns.

## 4. REPLACE: Replacing Substrings

`REPLACE` substitutes occurrences of **a substring** with another string. In PostgreSQL, syntax:

~~~sql
REPLACE(chuoi_nguon, chuoi_can_thay, chuoi_thay_the)
~~~

Example:

~~~sql
SELECT
    REPLACE('SP-2026-0007', '-', '') AS ma_khong_gach,
    REPLACE('A_B_C', '_', '-') AS ma_doi_dau;
~~~

Results:

| ma_khong_gach | ma_doi_dau |
| --- | --- |
| `SP20260007` | `A-B-C` |

`REPLACE` handles **all occurrences of the substring**, not just the first one. It is commonly useful for stripping delimiters, changing punctuation conventions, or fixing a known text snippet.

### 4.1. REPLACE Differs from TRIM

~~~sql
SELECT
    TRIM(BOTH '-' FROM '--A-B--') AS trim_ket_qua,
    REPLACE('--A-B--', '-', '') AS replace_ket_qua;
~~~

Results:

| trim_ket_qua | replace_ket_qua |
| --- | --- |
| `A-B` | `AB` |

`TRIM` only removes `-` from both ends. `REPLACE` removes **every** `-` in the string. If `-` is a meaningful part of a code, `REPLACE` can cause collisions: `AB-12` and `A-B12` both become `AB12`. Determine beforehand whether removing delimiters is permitted by business rules.

### 4.2. REPLACE Does Not Understand Regular Expressions

~~~sql
SELECT
    REPLACE('A   B', ' ', '') AS xoa_dau_cach,
    REPLACE('A   B', '  ', ' ') AS thay_hai_dau;
~~~

The first expression deletes **all** spaces, returning `AB`. The second only replaces occurrences of **two consecutive spaces**, without understanding "one or more spaces." To replace **any run of consecutive whitespace** with a single space, use an appropriate regex function such as `regexp_replace` in PostgreSQL.

`REPLACE` also differs from smart find-and-replace tools: it does not automatically handle case variations, Vietnamese diacritics, or Unicode normalization as business rules. When normalization across broad character sets is needed, define explicit processing steps.

### 4.3. Nested REPLACE: Executes in Order

~~~sql
SELECT
    REPLACE(
        REPLACE('AB--CD  EF', '--', '-'),
        '  ', ' '
    ) AS ket_qua;
~~~

The result is `'AB-CD EF'`. The inner function evaluates first, and the outer function processes its output. With multiple cleaning rules, **order can change the outcome**. Do not stack many nested `REPLACE` calls without documenting their order and edge cases.

## 5. Creating the Practice Dataset

The following examples use a temporary table in PostgreSQL, allowing you to inspect source data alongside normalized outputs without modifying production records:

~~~sql
CREATE TEMP TABLE lien_he_mau (
    id INTEGER PRIMARY KEY,
    ho_ten TEXT,
    email TEXT,
    ma_khach_hang TEXT,
    ghi_chu TEXT
);

INSERT INTO lien_he_mau
    (id, ho_ten, email, ma_khach_hang, ghi_chu)
VALUES
    (1, '  Nguyen Van An  ', '  AN@example.com  ', 'KH-001', '  New customer  '),
    (2, 'Nguyen   Van   An', 'an@example.com', 'KH001', NULL),
    (3, '  Tran Thi Binh',  'BINH@EXAMPLE.COM', 'KH-002', '  Call back'),
    (4, 'Le Minh Chi  ',     NULL, 'KH-003', 'Awaiting reply  '),
    (5, '',                 '   ', 'KH-004', ''),
    (6, NULL,               NULL, 'KH-005', NULL);
~~~

In this table:

- Row 1 has leading and trailing spaces in the name and email;
- Row 2 has multiple spaces **between** words in the name;
- Emails in rows 1 and 2 look like the same address after trimming boundary spaces and normalizing case under the example rule;
- Row 5 has an empty string for the name and three spaces for email;
- Row 6 genuinely has `NULL`.

This dataset is intentionally messy to illustrate queries. Do not conclude that the two customers in rows 1 and 2 are **the same person** solely because their normalized name or email matches; merging records requires separate identity rules and business decisions.

## 6. Combining SUBSTRING, TRIM, and REPLACE on Real Columns

### 6.1. Stripping Leading and Trailing Whitespace

~~~sql
SELECT
    id,
    ho_ten AS ten_goc,
    TRIM(ho_ten) AS ten_da_trim,
    email AS email_goc,
    TRIM(email) AS email_da_trim
FROM lien_he_mau
ORDER BY id;
~~~

For row 1, `TRIM(ho_ten)` returns `'Nguyen Van An'`; `TRIM(email)` returns `'AN@example.com'`. For row 2, `TRIM(ho_ten)` remains `'Nguyen   Van   An'` because the extra spaces are internal. Row 5 has `ho_ten = ''` and `email = '   '`; after `TRIM`, both become `''`, **distinct from `NULL` in PostgreSQL**.

### 6.2. Removing Delimiters in Codes

~~~sql
SELECT
    id,
    ma_khach_hang AS ma_goc,
    REPLACE(ma_khach_hang, '-', '') AS ma_khong_dau
FROM lien_he_mau
ORDER BY id;
~~~

After replacement, both `'KH-001'` and `'KH001'` become `'KH001'`. For codes where `-` is purely visual formatting, this can serve as a **reconciliation key**. However, for systems where `KH-001` and `KH001` mean different things, replacement causes a **collision**.

### 6.3. Extracting Only the Code Prefix

If customer codes always start with two letters:

~~~sql
SELECT
    ma_khach_hang,
    SUBSTRING(ma_khach_hang FROM 1 FOR 2) AS tien_to
FROM lien_he_mau;
~~~

With the sample data, the prefix is `KH`. However, if codes can be `K-001` or `VIP-001`, slicing the first two characters no longer corresponds to extracting the **customer group**. Use fixed-position `SUBSTRING` only when code structure is strictly controlled.

### 6.4. Building Multi-Step Matching Keys

In PostgreSQL:

~~~sql
SELECT
    id,
    email,
    lower(btrim(email)) AS email_khoa_so_khop,
    replace(btrim(ma_khach_hang), '-', '') AS ma_khoa_so_khop
FROM lien_he_mau
ORDER BY id;
~~~

Here `btrim` strips boundary spaces, `lower` folds uppercase characters according to DBMS/collation rules, and `replace` removes `-` from the code. `NULL` values remain `NULL` unless handled separately.

A **matching key** is a technical representation for finding similar values; it is not necessarily what should be shown to users. Preserve original raw data when auditing, tracing, or recovery is required.

## 7. Normalizing Internal Whitespace in Text

`TRIM` only operates at the boundaries. To collapse consecutive internal whitespace runs into a single space, PostgreSQL provides `regexp_replace`:

~~~sql
SELECT
    regexp_replace(
        btrim('  Nguyen   Van   An  '),
        '[[:space:]]+',
        ' ',
        'g'
    ) AS ho_ten;
~~~

The result is `'Nguyen Van An'`. Key components:

- `btrim(...)`: removes regular spaces from both ends;
- `[[:space:]]+`: regular expression matching one or more characters in the whitespace class per PostgreSQL's regex/collation rules;
- `' '`: replaces the matched run with a single space;
- `'g'`: replaces **all matches**, not just the first.

The example above works well for short names where whitespace normalization is allowed. However, for multi-line addresses, descriptions, or preformatted text, turning all tabs/newlines into spaces **destroys structure**.

### 7.1. Distinguishing ASCII and Unicode Whitespace

The `[[:space:]]` regex class is not guaranteed to be interpreted identically across every application/DBMS for **all Unicode whitespace characters**. If data sources contain NBSP (`U+00A0`), zero-width spaces, or rare control characters, define which characters count as whitespace in business logic and test with the exact encoding/collation configuration.

When replacing a specific character, `REPLACE` is often clearer than regex. For instance, PostgreSQL can replace tabs with spaces:

~~~sql
SELECT REPLACE(E'An\tBinh', E'\t', ' ') AS sau_thay;
~~~

If data has **many kinds of whitespace**, a pipeline explicitly specifying accepted character classes is easier to control than assuming default `TRIM` cleans everything.

### 7.2. Common Processing Order

For a **person name field** when business rules permit collapsing whitespace:

~~~sql
SELECT
    id,
    ho_ten,
    NULLIF(
        regexp_replace(btrim(ho_ten), '[[:space:]]+', ' ', 'g'),
        ''
    ) AS ho_ten_chuan_hoa
FROM lien_he_mau
ORDER BY id;
~~~

Meaning:

1. `btrim` removes leading and trailing spaces;
2. `regexp_replace` collapses internal whitespace runs;
3. `NULLIF(..., '')` converts **empty strings after cleaning** to `NULL`, if application rules treat blank names as "missing".

`NULLIF` should only be used once it is agreed that an empty string and missing data carry the same meaning. Some domains must distinguish "user entered an empty string" from "never entered".

## 8. LOWER, UPPER, and Case Normalization

`LOWER` converts text to lowercase and `UPPER` converts text to uppercase per DBMS/collation rules. These transformations are commonly paired with `TRIM` for case-insensitive matching:

~~~sql
SELECT
    lower('SQL Server') AS chu_thuong,
    upper('postgresql') AS chu_hoa;
~~~

Illustrative results for basic Latin letters are `'sql server'` and `'POSTGRESQL'`.

### 8.1. Normalizing Values for Matching

~~~sql
SELECT
    id,
    email,
    lower(btrim(email)) AS email_doi_chieu
FROM lien_he_mau
WHERE lower(btrim(email)) = 'an@example.com'
ORDER BY id;
~~~

Under the simple matching rule in this example and sample data, matching IDs are `1` and `2`. For real emails, however, the **domain part** is case-insensitive, whereas normalization rules for the local-part and variants like `+` tags or dots must follow account/provider rules. Do not blindly strip `+` tags, drop dots, or merge every seemingly similar address.

### 8.2. Casing Depends on Language and Collation

Case mapping is not always a simple 26-letter ASCII substitution. Languages with special characters, such as Turkish `I`/`i`, can be affected by locale/collation. Never assume `LOWER` across every DBMS and configuration produces the exact same byte sequence for all Unicode text.

If an application needs user-level case-insensitive comparison, explicitly define:

- Column/query collation and locale;
- Rules for casing, diacritics, and Unicode matching;
- How both **stored data** and **query parameters** are normalized;
- How uniqueness constraints are enforced on the normalized representation.

In PostgreSQL, you can consider an **expression index** on `lower(...)` or the `citext` extension type where appropriate. Those choices do not automatically solve all Unicode or business identity issues.

### 8.3. Unicode Normalization: Visually Identical Strings Can Differ in Bytes

An accented character can be represented in multiple ways in Unicode. For example, `é` can be:

- **NFC:** a single precomposed code point `U+00E9`;
- **NFD:** `U+0065` (letter `e`) plus `U+0301` (combining acute accent).

Two strings may look identical yet have different code point sequences and byte counts. In PostgreSQL with UTF-8 encoding, `normalize(text, NFC)` can be used when Unicode normalization is needed:

~~~sql
SELECT
    normalize(U&'\0065\0301', NFC) = U&'\00E9'
        AS hai_cach_bieu_dien_tuong_duong;
~~~

The result is `TRUE` for the Unicode representations shown. PostgreSQL's `U&'...'` syntax builds strings from Unicode escapes, avoiding dependence on how a text editor auto-normalizes characters.

Unicode normalization **is not the same** as lowercasing, stripping accents, or ASCII transliteration. In particular, **NFD/NFC does not mean "remove Vietnamese diacritics"**. If a system needs accent-insensitive search, examine collations, search engines, or dedicated mechanisms while keeping original names for display.

## 9. Designing an Intentional Normalization Pipeline

There is no single formula suitable for person names, product codes, emails, addresses, and free-form content. Clearly separate:

- **Raw/display value:** stored or shown to preserve the user's original intent;
- **Normalized/canonical value:** used for comparison, search, filtering, or reconciliation under defined rules;
- **Business rules:** define permitted transformations, blank handling, uniqueness scope, and normalization version.

### 9.1. Example: Normalizing Product Codes

Suppose **business convention** states that product codes are case-insensitive and hyphens `-` are purely for display. We can build a matching key:

~~~sql
SELECT
    ma_khach_hang AS ma_goc,
    upper(replace(btrim(ma_khach_hang), '-', '')) AS ma_so_khop
FROM lien_he_mau
ORDER BY id;
~~~

Under that convention, `'KH-001'` and `'KH001'` produce the same key. This is **correct only when hyphens genuinely carry no meaning**. If `-` separates category code from warehouse code, deleting it loses information and creates false collisions.

A cautious approach is storing both `ma_goc` and `ma_chuan_hoa` (if needed), while adding constraints or generated expressions so the two values cannot drift out of sync. Do not let each service invent its own normalization rules.

### 9.2. Example: Email for Matching

With a simple policy accepted by the application:

~~~sql
SELECT
    id,
    NULLIF(lower(btrim(email)), '') AS email_key
FROM lien_he_mau
ORDER BY id;
~~~

`email_key` for rows 1 and 2 both become `'an@example.com'`. Row 5 becomes `NULL` because trimming leaves an empty string. Row 6 stays `NULL`.

This is an **illustrative normalization rule**, not a full email syntax validator, nor proof that two customers are the same person. If email is used for login, the system must also handle email ownership verification, duplicate registration, and email change policies.

### 9.3. Example: Normalizing Display Names

~~~sql
SELECT
    id,
    ho_ten AS ten_goc,
    NULLIF(
        regexp_replace(btrim(ho_ten), '[[:space:]]+', ' ', 'g'),
        ''
    ) AS ten_hien_thi_goi_y
FROM lien_he_mau
ORDER BY id;
~~~

Whitespace cleaning is useful for names in many applications. Still, do not **strip diacritics**, force title-casing on every word, or reorder family/given names when the requirement is only removing extra whitespace. Person names follow diverse linguistic conventions and valid spellings; applications should let users confirm their final display name.

### 9.4. Keep Transformations Repeatable

A good normalization pipeline is usually **idempotent**: running it again on already-normalized data produces no further changes, as with standard `btrim` and whitespace collapsing. For replacements that can create new substrings matching in a subsequent pass, this property no longer holds automatically. When normalizing data in batches or syncing repeatedly, specify transformations and stopping conditions clearly.

Do not treat stable results on a handful of samples as proof that a custom pipeline handles every language or Unicode input. The supported input domain must be explicitly designed.

## 10. NULL, Empty Strings, and Whitespace-Only Strings

This is a particularly common source of confusion during data entry:

~~~sql
SELECT
    TRIM(NULL::text) AS trim_null,
    TRIM('') AS trim_rong,
    TRIM('   ') AS trim_chi_co_khoang_trang;
~~~

In PostgreSQL:

| Input | After TRIM | Meaning |
| --- | --- | --- |
| `NULL` | `NULL` | Still no data |
| `''` | `''` | Empty string |
| `'   '` | `''` | No characters left after stripping boundary spaces |

To treat any post-trim empty string as `NULL`:

~~~sql
SELECT NULLIF(TRIM('   '), '') AS ket_qua;
~~~

The result is `NULL`. To replace `NULL` with a default display string, use `COALESCE`:

~~~sql
SELECT COALESCE(NULLIF(TRIM('   '), ''), '(not provided)') AS hien_thi;
~~~

The result is `'(not provided)'`. However, **do not store this fallback string as raw source data** if business logic needs to distinguish genuinely missing values.

In **Oracle**, empty character strings `''` are usually treated as `NULL` in standard string types. Therefore, transformations and constraints can behave differently from PostgreSQL, especially when application input contains empty strings. When migrating an ingestion pipeline across DBMSs, test this behavior rather than assuming `''` always exists as a zero-length string.

## 11. Normalizing at Query Time vs. Normalizing on Write

Two strategies are common:

**Strategy A — Normalize on read:** keep raw data and evaluate expressions in `SELECT`, `WHERE`, `JOIN`, and `GROUP BY`.

~~~sql
SELECT id, email
FROM lien_he_mau
WHERE lower(btrim(email)) = 'an@example.com';
~~~

**Strategy B — Normalize on write:** the application or database computes a consistent normalized column, stores it, or creates a generated column / expression index. Subsequent queries use the normalized key.

Both strategies have trade-offs:

| Criterion | Normalize on Read | Normalize on Write / Dedicated Column or Index |
| --- | --- | --- |
| Preserving raw data | Easy to preserve without `UPDATE` | Store raw value separately when needed |
| Initial implementation | Often quick, single expression in queries | Requires schema/migration or update rules |
| Consistency | Can diverge if queries write different formulas | Centralized into one rule |
| Performance | Functions on columns can hinder normal indexes | Can support indexing on the normalized key |
| Changing policy | Update read expressions; audit all usages | May require backfill/recalculation or index rebuild |

### 11.1. Finding Duplicates After Normalization

With the sample data, find email keys appearing multiple times:

~~~sql
SELECT
    lower(btrim(email)) AS email_key,
    COUNT(*) AS so_hang,
    array_agg(id ORDER BY id) AS danh_sach_id
FROM lien_he_mau
WHERE email IS NOT NULL
  AND btrim(email) <> ''
GROUP BY lower(btrim(email))
HAVING COUNT(*) > 1
ORDER BY email_key;
~~~

In PostgreSQL, the query finds key `an@example.com` on rows `1` and `2`. `array_agg` is a PostgreSQL aggregate function displaying IDs in the same group; other DBMSs have their own list-aggregation functions. **Rows sharing a matching key** are a signal for review, not an instruction to automatically delete or merge customers.

### 11.2. UNIQUE Index on a Normalized Expression

If business rules require entered emails to be unique by `lower(btrim(email))`, PostgreSQL supports:

~~~sql
CREATE TABLE tai_khoan_thu (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT
);

CREATE UNIQUE INDEX ux_tai_khoan_email_key
ON tai_khoan_thu (lower(btrim(email)))
WHERE email IS NOT NULL
  AND btrim(email) <> '';
~~~

This index enforces uniqueness on the **normalized expression value** for rows with non-empty emails per the condition. It is not an email syntax check and does not require the column to be non-null. To forbid blank or whitespace-only emails, add an appropriate `CHECK` constraint or validation.

**Note:** `lien_he_mau` already contains two duplicate emails after normalization. Creating a similar unique index directly on that table would be rejected until the data is resolved. Never delete a record just to satisfy an index without a business merge rule.

### 11.3. Functions on Columns and Index Usage

With a standard B-tree index on `email`, the predicate:

~~~sql
WHERE lower(btrim(email)) = 'an@example.com'
~~~

may not utilize the index on the raw column the way `email = ...` does. PostgreSQL can support an **expression index** on `lower(btrim(email))` when needed by the workload. However, having an index does not guarantee the optimizer will always pick it; the decision also depends on table size, data distribution, statistics, collation, and selectivity.

To check:

~~~sql
EXPLAIN
SELECT id
FROM tai_khoan_thu
WHERE lower(btrim(email)) = 'an@example.com';
~~~

`EXPLAIN` shows the estimated plan. On large production tables, you can inspect `EXPLAIN ANALYZE` in an appropriate environment; `ANALYZE` **actually executes the query**, so do not run it casually on data-modifying statements.

## 12. Updating Legacy Data: Controlled Cleaning

When stored data must be fixed, `UPDATE` can be combined with string functions. On the practice table:

~~~sql
BEGIN;

UPDATE lien_he_mau
SET ho_ten = NULLIF(
    regexp_replace(btrim(ho_ten), '[[:space:]]+', ' ', 'g'),
    ''
)
WHERE ho_ten IS NOT NULL;

SELECT id, ho_ten
FROM lien_he_mau
ORDER BY id;

ROLLBACK;
~~~

This example opens a transaction, updates temporary data, inspects the output, and then runs **`ROLLBACK`** to undo the demonstration. When cleaning real data, decide whether to commit, how raw data is backed up, and which downstream systems still depend on the old format.

### 12.1. Do Not Turn Cleaning into Data Destruction

A replacement like `REPLACE(so_dien_thoai, '0', '')` can wipe out essential digits. Similarly:

- Removing all punctuation from person names can turn a valid name into another name.
- Stripping Vietnamese diacritics loses spelling accuracy and creates name collisions.
- Changing casing without considering locale may fail to preserve proper-noun semantics.
- Removing `+` signs in emails can alter the address the user intended.
- Truncating with `SUBSTRING(... FOR 10)` can lose data when inputs are longer than expected.

Before a bulk update, preview the raw column alongside the transformed column:

~~~sql
SELECT
    id,
    ma_khach_hang AS ma_goc,
    upper(replace(btrim(ma_khach_hang), '-', '')) AS ma_sau_chuan_hoa
FROM lien_he_mau
ORDER BY id;
~~~

If multiple original values map to **the same key** after normalization, define conflict resolution before applying a `UNIQUE` constraint or overwriting original codes.

## 13. Differences Across PostgreSQL, MySQL, SQL Server, and Oracle

The concepts of slicing strings, trimming ends, and replacing substrings are universal, but syntax and edge cases differ:

| Purpose | PostgreSQL | MySQL | SQL Server | Oracle Database |
| --- | --- | --- | --- | --- |
| Slice string | `SUBSTRING(s FROM p FOR n)` or `substring(s, p, n)` | `SUBSTRING(s, p, n)`, `SUBSTR(s,p,n)` | `SUBSTRING(s, p, n)` | `SUBSTR(s, p, n)` |
| Trim both ends | `TRIM(s)`, `btrim(s)` | `TRIM(s)` | `TRIM(s)` in supported versions | `TRIM(s)` |
| Trim start/end | `ltrim(s)`, `rtrim(s)` | `LTRIM(s)`, `RTRIM(s)` | `LTRIM(s)`, `RTRIM(s)` | `LTRIM(s)`, `RTRIM(s)` |
| Replace substring | `REPLACE(s, old, new)` | `REPLACE(s, old, new)` | `REPLACE(s, old, new)` | `REPLACE(s, old, new)` |
| Lower/Upper case | `LOWER(s)`, `UPPER(s)` | `LOWER(s)`, `UPPER(s)` | `LOWER(s)`, `UPPER(s)` | `LOWER(s)`, `UPPER(s)` |
| String length | `char_length(s)` | `CHAR_LENGTH(s)` | `LEN(s)` (special behavior with trailing spaces) | `LENGTH(s)` |
| Regex replace | `regexp_replace(s, pattern, repl, 'g')` | `REGEXP_REPLACE` in MySQL 8.0+ | No direct universal built-in regex replace across all versions; check version features | `REGEXP_REPLACE` |

### 13.1. SUBSTRING and SUBSTR Are Not Always Identical

In PostgreSQL:

~~~sql
SELECT SUBSTRING('ABCDEFG' FROM 2 FOR 3);
-- BCD
~~~

In MySQL:

~~~sql
SELECT SUBSTRING('ABCDEFG', 2, 3);
-- BCD
~~~

In SQL Server:

~~~sql
SELECT SUBSTRING('ABCDEFG', 2, 3);
-- BCD
~~~

In Oracle:

~~~sql
SELECT SUBSTR('ABCDEFG', 2, 3) FROM dual;
-- BCD
~~~

These examples use **1-based positive positions**. However, negative positions, position 0, and invalid lengths are interpreted differently by DBMSs: MySQL and Oracle can count from the end of the string with negative indices in `SUBSTRING`/`SUBSTR` respectively; do not treat negative-index slicing as a universal SQL rule.

### 13.2. TRIM with Multi-Character Removal Strings

PostgreSQL:

~~~sql
SELECT btrim('..--ABC--..', '.-');
-- ABC
~~~

`btrim` treats `'.-'` as a set of characters to strip from the ends. In MySQL, the form:

~~~sql
SELECT TRIM(BOTH '.-' FROM '.-ABC-.');
~~~

strips the **exact substring `'.-'`** from both ends when matched as a unit, not arbitrary combinations of either character. Thus, if you want "strip any character in a set", implement it using the target DBMS's appropriate function and syntax.

### 13.3. Oracle and Empty Strings

In PostgreSQL, `REPLACE('ABC', 'A', '')` returns `'BC'`; `TRIM('   ')` returns `''`, an empty string. In Oracle, **empty strings in many character data types are treated as `NULL`**, so results and empty/missing semantics must be checked separately when migrating applications between the two DBMSs.

### 13.4. SQL Server and String Length

`LEN` in SQL Server **excludes trailing spaces** from character strings in typical usage; that is different from asking **how many bytes** or **how many characters are actually stored**. For Unicode data, `NVARCHAR` and collation also affect how length, surrogate pairs, and string function positions are interpreted. Never treat `LEN` as a mechanical substitute for PostgreSQL's `octet_length`.

### 13.5. Encoding and Collation Are Part of Semantics

A `LOWER` statement or `DISTINCT` match after `REPLACE` can yield different results across two environments even with identical SQL text. Causes can include collation, locale, Unicode normalization, comparison library versions, or string configuration. For fields used to build unique keys, define both **normalization rules** and **how the database compares results**.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`SUBSTRING` counts bytes so Vietnamese letters get split mid-byte." | On PostgreSQL text strings, positions count characters; however, one visible glyph can span multiple Unicode code points. |
| "The first position in SUBSTRING is 0." | In standard/PostgreSQL examples with positive positions, the first character is at position `1`. |
| "`TRIM` deletes all whitespace in a string." | It processes characters at the **boundaries**; spaces between words remain. |
| "Default TRIM removes all Unicode whitespace." | Defaults and supported character sets vary by DBMS/configuration; specify explicitly when special characters matter. |
| "`REPLACE` only replaces the first match." | Standard `REPLACE` replaces **all occurrences** of the target substring. |
| "`REPLACE(s,'-','')` equals `TRIM(BOTH '-' FROM s)`." | REPLACE removes hyphens in the middle too; TRIM only removes them at both ends. |
| "`REPLACE` treats `[0-9]+` as regex." | REPLACE searches for a **literal substring**; use regex functions when pattern matching is needed. |
| "`LOWER` solves all Vietnamese and multilingual casing cases." | Casing rules, Unicode, and collation must be explicitly defined. |
| "`NULL` equals `''` in every DBMS." | PostgreSQL distinguishes them; Oracle has special empty-string handling. |
| "Equal normalized emails prove two rows are the same customer." | It only proves two **matching keys** are equal under the chosen rule. |
| "A function on a column always uses an existing index on `email`." | Expressions on columns may require an expression index or a stored normalized key. |
| "Normalization should always overwrite raw data." | Consider business goals, data-loss risk, recoverability, and collision handling first. |

## 15. Practice Exercises with Solutions

The following exercises use PostgreSQL syntax. When working through them, predict the result and explain **why** the transformation is right or wrong for the stated goal.

### Exercise 1: Extracting Part of a Code

~~~sql
SELECT SUBSTRING('HD-2026-0451' FROM 4 FOR 4) AS nam;
~~~

**Answer:** `'2026'`. Position 1 is the start; characters 4–7 form the year segment. If codes do not have a fixed structure, fixed-position slicing is no longer reliable.

### Exercise 2: TRIM or REPLACE?

~~~sql
SELECT
    TRIM(BOTH '-' FROM '--AB-CD--') AS a,
    REPLACE('--AB-CD--', '-', '') AS b;
~~~

**Answer:** `a = 'AB-CD'`; `b = 'ABCD'`. TRIM preserves the `-` in the middle, whereas REPLACE removes all hyphens.

### Exercise 3: Internal Whitespace

~~~sql
SELECT TRIM('  Nguyen   Van  ') AS ket_qua;
~~~

**Answer:** `'Nguyen   Van'`; the three spaces between the two words remain. To collapse them, use `regexp_replace(btrim(...), '[[:space:]]+', ' ', 'g')`, but only if business rules allow internal whitespace normalization.

### Exercise 4: NULL and Empty Strings

~~~sql
SELECT
    TRIM(NULL::text) AS a,
    TRIM('  ') AS b,
    NULLIF(TRIM('  '), '') AS c;
~~~

**Answer in PostgreSQL:** `a = NULL`, `b = ''`, `c = NULL`. `NULLIF` explicitly converts empty strings into missing data when that is the desired policy.

### Exercise 5: Finding Emails by Normalized Key

Find rows whose email equals `an@example.com` after trimming leading/trailing spaces and converting to lowercase under the illustrative rule. Write the query.

**One solution:**

~~~sql
SELECT id, email
FROM lien_he_mau
WHERE lower(btrim(email)) = 'an@example.com'
ORDER BY id;
~~~

With the sample data, IDs `1` and `2` match. This matches on an expression without altering the stored raw email.

### Exercise 6: Detecting Potentially Colliding Codes

Which single value do `'KH-001'`, `'KH001'`, and `'K-H001'` all collapse into under:

~~~sql
SELECT upper(replace(btrim(ma), '-', '')) AS ma_key
FROM (VALUES
    ('KH-001'),
    ('KH001'),
    ('K-H001')
) AS v(ma);
~~~

**Answer:** All three become `'KH001'`. If hyphens carry business meaning, this is an **over-normalization collision**, not proof that the three original codes are equivalent.

### Exercise 7: Normalizing Names Without Deleting Raw Data

Display a whitespace-collapsed version of `ho_ten` while keeping the original column for reference. Write the SELECT statement.

**One solution:**

~~~sql
SELECT
    id,
    ho_ten AS ho_ten_goc,
    regexp_replace(btrim(ho_ten), '[[:space:]]+', ' ', 'g')
        AS ho_ten_hien_thi
FROM lien_he_mau
ORDER BY id;
~~~

This query only produces a **computed result column** without updating stored records. Add `NULLIF` if policy treats blank post-cleaning names as `NULL`.

### Exercise 8: Which Expression Handles Unicode Equivalence?

Two strings containing `é`—one precomposed and one using `e` plus a combining acute accent—can look identical while having different representations. Do `TRIM` or `LOWER` guarantee they end up in the same Unicode form?

**Answer:** No. `TRIM` strips boundary characters and `LOWER` handles casing; to convert to a single Unicode form, use `normalize(..., NFC)` in PostgreSQL with a supported encoding, or an equivalent Unicode library in the application. The normalization form and ordering must be consistent.

### Exercise 9: When to Use an Expression Index?

Suppose a large accounts table frequently runs:

~~~sql
WHERE lower(btrim(email)) = 'an@example.com'
~~~

**Suggested answer:** Consider an expression index on `lower(btrim(email))` or a dedicated normalized column maintained consistently. A standard index on `email` is not guaranteed to optimize this expression. Weigh write overhead, index size, and execution plans on real data.

### Exercise 10: Auditing Data Before an UPDATE

You are asked to normalize customer codes by removing all `-` characters and uppercasing. What must be checked before overwriting `ma_khach_hang`?

**Suggested answer:** Confirm hyphens carry no business meaning, preview raw codes alongside new codes, find **distinct codes that collide after normalization**, define how collisions are resolved, and ensure `UNIQUE` constraints and systems relying on the old format are updated before committing a write transaction. You can also store the normalized key separately and retain the raw code if traceability is needed.

## 16. Choosing the Right Function for the Requirement

| Requirement | Suitable Function/Technique | Key Considerations |
| --- | --- | --- |
| Extract 4 characters starting at position 3 | `SUBSTRING(s FROM 3 FOR 4)` | Positions are 1-based in PostgreSQL; verify string format |
| Remove leading/trailing spaces | `TRIM(s)` or `btrim(s)` | Does not remove internal spaces |
| Remove a boundary delimiter | `TRIM(BOTH '-' FROM s)` | Does not remove internal delimiters |
| Remove every `-` | `REPLACE(s, '-', '')` | May lose structure and cause collisions |
| Replace all occurrences of `abc` | `REPLACE(s, 'abc', 'xyz')` | Matches literal substring, not regex |
| Collapse internal whitespace runs | `regexp_replace(..., '[[:space:]]+', ' ', 'g')` | Check whitespace scope; preserves/affects newlines |
| Policy-based case-insensitive match | `LOWER`/`UPPER`, appropriate collation | Locale, Unicode, preserve raw data |
| Treat post-trim empty string as missing | `NULLIF(TRIM(s), '')` | Verify business semantics |
| Keep raw value while searching normalized form | Expressions in SELECT/WHERE, expression index/normalized column | Performance and consistent matching rules |
| Visually identical Unicode strings with different code points | Appropriate Unicode normalization | Not equivalent to stripping diacritics or transliteration |

**Key takeaway:** `SUBSTRING` extracts part of a string, `TRIM` strips boundary characters, and `REPLACE` substitutes every occurrence of a substring. They are text manipulation tools, **not validators of whether a person's name, product code, or email is valid**. Reliable normalization requires knowing input formats, business rules, `NULL`, and Unicode, while accounting for uniqueness constraints, recoverability, and query performance.
