# Unicode, Character Sets, and String Collation Rules

A store saves a customer's name as **"Nguyễn Thị Hòa"**, yet searching **"Nguyen Thi Hoa"** returns no results. Another table allows two accounts whose names look identical; in a new system, those two names collide as duplicates. When exporting to CSV, **"Tiếng Việt"** turns into garbled characters.

These three symptoms stem from different layers of text processing: **Unicode defines characters**, **character sets and encodings define how characters become bytes**, and **collation governs how strings are compared or sorted in a given context**. In addition, **Unicode normalization** determines whether two visually identical strings share the same sequence of characters.

Understanding these layers helps you choose text data types, design keys and unique constraints, write SQL queries, build search indexes, import/export data, and operate databases reliably with Vietnamese and many other languages.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **character**, **Unicode code point**, **code unit**, **byte**, and **user-perceived character**.
- Explain the roles of Unicode, UTF-8, UTF-16, charset, and collation.
- Recognize two Unicode forms that look identical and know when to apply **NFC/NFD**.
- Predict how case-sensitive/insensitive, accent-sensitive/insensitive, and language-specific collations affect `WHERE`, `ORDER BY`, `UNIQUE`, and indexes.
- Choose storage and comparison policies for display names, account codes, business codes, and externally imported data.
- Propose safe steps to fix garbled Vietnamese text, wrong sort orders, and collation changes without corrupting existing data.

## 2. Running Scenario: A Multilingual Customer System

Suppose a retail application has these fields:

| Field | Example Data | Business Requirement |
|---|---|---|
| `display_name` | `Nguyễn Thị Hòa` | Display the user's supplied name accurately. |
| `account_code` | `KH-001-A` | Exact identifier, unique under code policy. |
| `search_name` (if used) | Search-friendly form of the name | Enable convenient lookup under chosen policy. |
| `notes` | `Giao hàng sau 18 giờ – gọi trước.` | Preserve exact content and punctuation. |

Users expect four distinct operations:

1. **Storage:** letters `Đ`, `ă`, `ơ`, and emojis must store and round-trip intact.
2. **Search:** should typing `hoa` match `Hòa`? Should `Nguyen` match `Nguyễn`?
3. **Comparison:** are `KH-001-A` and `kh-001-a` considered the same code?
4. **Sorting:** should name lists follow Vietnamese alphabetical order or numeric character codes?

All four requirements cannot be solved by simply saying "pick UTF-8." UTF-8 handles **encoding**, whereas **equality, search, and sorting** also depend on collation and application rules.

## 3. Four Conceptual Layers to Distinguish

| Layer | Question Answered | Example |
|---|---|---|
| **Unicode** | "Which character/code point are we referring to?" | Letter `đ` has code point `U+0111`. |
| **Character encoding** | "How do code point sequences become storage/transmission units?" | UTF-8 encodes `đ` using two bytes. |
| **Unicode normalization** | "Which canonical form do equivalent Unicode representations map to?" | `é` has a precomposed form and `e` + combining acute accent. |
| **Collation** | "By what rules do two strings compare, match, or sort?" | `Hòa` and `Hoa` may be distinct or equivalent depending on comparison rules. |

These four layers interact but never replace one another. **Correct encoding does not guarantee correct collation; correct collation cannot repair bytes already decoded with the wrong encoding.**

### 3.1. Characters, Code Points, and Bytes

Unicode assigns a **code point** to each character. Code points are usually written as `U+XXXX`, for example:

| Character | Code Point | UTF-8 (Bytes) |
|---|---|---:|
| `A` | `U+0041` | 1 |
| `đ` | `U+0111` | 2 |
| `ắ` | `U+1EAF` | 3 |
| `😀` | `U+1F600` | 4 |

This table uses **single-code-point precomposed characters**. A displayed **"é"** can also be formed from **two code points**: `U+0065` (letter `e`) and `U+0301` (combining acute accent), even though a reader sees one accented letter.

In UTF-8, Unicode code points are encoded into variable-length byte sequences. In UTF-16, many common code points use one **16-bit code unit**, while code points outside the Basic Multilingual Plane—such as many emojis—require a **surrogate pair** of two 16-bit code units. UTF-16 also involves **byte order** when serialized as bytes, usually denoted UTF-16LE or UTF-16BE.

**Never equate "a visible letter," "a code point," "a code unit," and "a byte."** All four counts can differ.

### 3.2. User-Perceived Characters (Grapheme Clusters)

A single unit a user perceives when typing or pressing backspace can consist of multiple code points; the standard term is **grapheme cluster**. For instance, a letter with combining diacritics or a multi-code-point emoji renders as a single visual unit.

This affects:

- **Length limits:** "max 50 characters" must clarify whether that means 50 bytes, code points, grapheme clusters, or whatever unit the DBMS counts.
- **Substring/truncation:** slicing between a base character and a combining mark breaks rendering.
- **Cursor movement / deletion:** do not assume deleting one visual character removes one byte.
- **Search:** byte order and count do not describe what users consider "one letter."

Length functions across DBMSs may count **bytes** or **system-defined characters**. Even a "character count" function does not necessarily count grapheme clusters. Check DBMS/driver docs before enforcing business rules via string lengths.

## 4. Unicode, Charsets, and Character Encodings

### 4.1. Unicode Is a Character Set Standard; UTF-8 Is an Encoding

**Unicode** defines the code point space and text-processing rules. **UTF-8** is one encoding that maps Unicode code points to bytes. **UTF-16** is another encoding. Two byte sequences in UTF-8 and UTF-16 can represent the **exact same Unicode string**.

Some DBMSs use **character set (charset)** to refer to the supported character repertoire and encoding for a column or connection. Charset names may correspond to UTF-8 or legacy encodings depending on the product. Therefore, **never infer real configuration from a field name**; inspect product docs and runtime settings.

Common examples:

- In PostgreSQL, a database with `server_encoding = UTF8` stores text in UTF-8 on the server, while `client_encoding` controls transcoding over the client connection.
- In MySQL 8.x, the `utf8mb4` charset stores Unicode as UTF-8 up to four bytes per code point. The legacy `utf8`/`utf8mb3` charset name can refer to a 3-byte-capped variant incapable of storing characters like many emojis; verify your specific version and configuration.
- In SQL Server, `NVARCHAR` stores Unicode via UTF-16; newer versions/collations also support UTF-8 in `VARCHAR`. Never assume all DBMSs use the same column type for Unicode.

When discussing type choices, specify the **DBMS, version, encoding, and column type**, rather than applying a single SQL rule across every engine.

### 4.2. Path of a String from Application to Database

```mermaid
flowchart LR
    U["User types: Nguyễn Thị Hòa"] --> A["Application holds Unicode string"]
    A --> D["Driver / connection protocol"]
    D --> E["Connection and DBMS encoding"]
    E --> S[("Text column in database")]
    S --> Q["Comparison / ORDER BY via collation"]
    Q --> R["Result returned to application"]
```

Failure points along the path:

- Application **reads UTF-8 bytes as another encoding**, corrupting the string at the start.
- A CSV file is UTF-8, yet the import tool assumes a different encoding.
- Driver or connection declares a mismatched encoding, causing bad transcoding or rejecting characters.
- Column type/charset cannot represent the expected characters.
- Data is stored cleanly, yet the chosen collation is wrong for comparison or sorting.

**Never try to fix an encoding bug by blindly changing collation.** Collation only governs how values compare or sort in the DBMS; it cannot undo bytes already misdecoded into wrong characters.

### 4.3. Why Does Vietnamese Text Get "Garbled"?

Suppose a file contains UTF-8 bytes for `Tiếng Việt`, yet a program decodes it using a single-byte encoding. The text renders as sequences like `Tiáº¿ng Viá»‡t`. This is **mojibake**—garbled characters caused by encoding/decoding mismatches.

Recovery should start from the **original source bytes**:

1. Identify which file, protocol, or column holds the corrupted data.
2. Determine the encoding **the writer** actually used and what **the reader** assumed.
3. Distinguish **data whose original bytes are still intact** from **data already mis-transcoded and overwritten**.
4. Test decoding/transcoding on a **copy of the data**, verify against known strings, and only then plan a validated repair.
5. Align encodings across subsequent import/export steps rather than applying temporary display hacks.

Never run bulk `REPLACE` commands on weird characters to "patch Vietnamese" before locating the root cause: blind replacements can destroy original data and corrupt previously intact strings.

## 5. Unicode Normalization: Same Appearance, Different Code Points

### 5.1. Why Are There Multiple Representations for the Same Character?

Unicode allows certain accented characters to be represented either as a **precomposed character** or as a **base character plus combining marks**.

Example:

| Form | Code Point Sequence | Rendering |
|---|---|---|
| Precomposed | `U+00E9` | `é` |
| Decomposed | `U+0065 U+0301` | `e` + combining acute, renders like `é` |
| Precomposed `ắ` | `U+1EAF` | `ắ` |
| Decomposed `ắ` | `U+0061 U+0306 U+0301` | `a` + combining breve + combining acute |

Canonically equivalent representations can **differ in code points and bytes**. Under naive byte comparison, they differ; with normalization or equivalence-aware collation, they can match.

### 5.2. NFC, NFD, NFKC, and NFKD

| Form | Core Meaning | Usage Notes |
|---|---|---|
| **NFD** | *Canonical Decomposition*. | Convenient for certain character and diacritic inspection tasks. |
| **NFC** | Canonical decomposition followed by canonical composition. | Popular choice for normalizing input text while preserving canonical equivalence. |
| **NFKD** | *Compatibility Decomposition*. | Can erase distinctions that carry business meaning. |
| **NFKC** | Compatibility decomposition followed by canonical composition. | Useful in some identifier/search rules, but evaluate semantic impact first. |

For instance, **NFKC** can transform compatibility characters like `①` into `1`. Thus, **do not apply NFKC blindly to every field just to "normalize Unicode."** Legal names, partner-issued codes, user input, and visually faithful strings have different requirements.

Unicode normalization is **not** accent stripping, lowercasing, or translation. NFC does not turn `Hòa` into `Hoa`, nor does it treat `An` and `an` as equal.

### 5.3. Normalization Policy in a System

A sound policy might include:

- Normalizing to **NFC** upon ingesting application-managed strings, before computing search keys or checking duplicates, if consistent with the data contract.
- Storing the **display** value per business needs; if needed, maintaining a **normalized lookup key** with documented derivation rules.
- Enforcing the same rule across UI, APIs, imports, batch jobs, and shared services.
- When changing policies on existing data, checking for collisions before rebuilding indexes or unique constraints.

**Note:** a DBMS or collation may handle certain equivalences during comparison, yet you cannot assume every DBMS normalizes content **on storage**. Distinguish **raw stored value**, **normalized form**, and **comparison rules**.

## 6. Collation: Rules for Comparing and Sorting Strings

### 6.1. What Does Collation Control?

**Collation** is the set of rules a DBMS uses to compare or sort strings. Across DBMSs, collation can affect:

- **Sort order** in `ORDER BY`.
- **Equality and ordering** in `=`, `<`, `>`, `DISTINCT`, or `GROUP BY`, depending on the DBMS and collation type.
- **Uniqueness (`UNIQUE`)** on text columns, when the DBMS applies collation semantics to duplicate detection.
- **Indexes** and index usability for string comparison queries.

Rules typically depend on **locale/language** and comparison strength levels. For instance, Vietnamese sorting may need to place `đ`, accented vowels, and tone marks in Vietnamese dictionary order rather than raw code point numerical order.

**There is no single "universal Unicode order" suitable for every language.** Code point or byte order differs from linguistic alphabetical order.

### 6.2. Case Sensitivity and Accent Sensitivity

Two common collation properties are:

- **Case-sensitive (CS):** distinguishes uppercase from lowercase; **case-insensitive (CI):** treats case variants as equivalent.
- **Accent-sensitive (AS):** distinguishes diacritics; **accent-insensitive (AI):** ignores certain diacritic differences during comparison.

Example of **comparison intent** (not guaranteed identical across every DBMS):

| Two Strings | Case- and Accent-Sensitive | Case-Insensitive | Accent-Insensitive |
|---|---|---|---|
| `An` – `an` | Different | May match | Still different if case-sensitive |
| `Hoa` – `Hòa` | Different | Still different if accent-sensitive | May match |
| `Hòa` – `hòa` | Different | May match | Depends on case-sensitivity rules |
| `đ` – `d` | Different | Usually still different under case folding alone | Depends on language and specific collation rules |
| Precomposed `é` – `e` + combining acute | Different under raw code-point comparison | Insufficient to conclude | May match if collation supports canonical equivalence |

Labels like `CI`/`AI` appear in many DBMS collation names, yet **never predict every character pair from the suffix alone**. For example, whether `đ` vs. `d` are distinct or equivalent depends on language and collation rules. With Vietnamese data, always test representative accented pairs rather than assuming "accent-insensitive" strips every stroke and mark.

### 6.3. Binary Comparison vs. Linguistic Comparison

Two common approaches:

1. **Binary or code-point order comparison:** emphasizes exact representation differences; suitable for identifiers that must strictly separate character variants under system rules. Exact "binary collation" mechanics vary by DBMS and are not strictly identical to raw byte-by-byte equality in every context.
2. **Linguistic collation:** follows language or Unicode Collation Algorithm ordering and strength levels. Appropriate for display name lists or language-aware search.

For `display_name`, a linguistic collation yields sensible sorting. For `account_code`, the business may require exact code identity independent of human letter perception. **Never assign one blanket collation to every column without checking semantics.**

### 6.4. Collation Scope

Depending on the DBMS, collation can be set or inherited at the **server, database, schema, table, column, query expression, or connection** level. Precedence and override capabilities vary by engine.

For instance, two `VARCHAR` columns can use different collations:

- `display_name`: sorted/searched linguistically, possibly case-insensitive.
- `account_code`: compared as an identifier using verified strict matching rules.

Collation can also be overridden inside an `ORDER BY` clause; however, changing collation at query time can prevent using existing indexes and affect pagination results. Benchmark before using it on large datasets.

## 7. SQL Examples in Specific DBMSs

**SQL has no completely uniform syntax for charset and collation across products.** Examples below specify the DBMS to avoid false portability assumptions.

### 7.1. MySQL 8.x: Column-Level Charset and Collation

Illustrative example:

```sql
-- MySQL 8.x
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,

    display_name VARCHAR(160)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci
        NOT NULL,

    account_code VARCHAR(48)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_bin
        NOT NULL,

    UNIQUE KEY uq_customers_account_code (account_code)
);
```

Analysis:

- `utf8mb4` supports storing full UTF-8 Unicode strings, including characters outside the BMP such as many emojis.
- `utf8mb4_0900_ai_ci` is a MySQL 8 collation implementing accent-insensitive and case-insensitive rules based on its supported Unicode Collation Algorithm. Helpful for **name search**, though it does not guarantee Vietnamese-specific sort rules unless a matching locale collation is selected.
- `utf8mb4_bin` uses MySQL's binary charset comparison semantics, applied here to **distinguish technical codes strictly**. Still watch trailing spaces, normalization, and collation version nuances; do not treat it as an absolute byte comparator in every edge case.
- `UNIQUE` prevents duplicate `account_code` values under **the active collation's comparison semantics**. If visually identical encodings must also be blocked, define normalization and allowed-character policies in the application.

Sample data:

```sql
INSERT INTO customers (customer_id, display_name, account_code)
VALUES
    (1, 'Nguyễn Thị Hòa', 'KH-001-A'),
    (2, 'Nguyen Thi Hoa', 'KH-001-a');

SELECT customer_id, display_name
FROM customers
ORDER BY display_name;
```

`KH-001-A` and `KH-001-a` can coexist because case differs under the chosen code collation. **If the business treats them as identical**, update the identifier policy before going live instead of hoping the DBMS guesses your intent.

Inspect connection/DBMS settings with:

```sql
-- MySQL 8.x: inspect charset and collation variables
SHOW VARIABLES LIKE 'character_set_%';
SHOW VARIABLES LIKE 'collation_%';
```

Analyze the output for the **active connection**. Do not read server defaults alone and conclude every client, import file, and column matches.

### 7.2. PostgreSQL: Environment Encoding and Collation

Check encodings:

```sql
-- PostgreSQL
SHOW server_encoding;
SHOW client_encoding;
```

PostgreSQL supports specifying collation per column or query expression. **Syntax pattern** example:

```sql
-- PostgreSQL: replace <ten_collation> with a real collation
-- verified to exist on your system, such as an ICU collation
-- for the target locale when installed.
SELECT display_name
FROM customers
ORDER BY display_name COLLATE "<ten_collation>";
```

This snippet **cannot run verbatim**: `<ten_collation>` is a placeholder and double quotes identify the collation name. PostgreSQL offers OS-provided and (where supported) ICU collations; verify exact names and semantics on the target instance. List available collations with:

```sql
-- PostgreSQL
SELECT collname, collprovider
FROM pg_collation
ORDER BY collname;
```

In many DBMSs, deterministic vs. nondeterministic collations handle Unicode canonical equivalence differently. **Never assume `=` treats two differently encoded Unicode byte sequences as equal simply because they render alike.** Test queries against real data and configuration.

### 7.3. Generic Queries Whose Outcomes Cannot Be Deduced from SQL Alone

Consider these generic statements:

```sql
SELECT customer_id, display_name
FROM customers
WHERE display_name = :name_input;

SELECT customer_id, display_name
FROM customers
ORDER BY display_name;

CREATE UNIQUE INDEX uq_users_login_name
ON users (login_name);
```

These SQL statements look identical across DBMSs, yet:

- `=` may be sensitive or insensitive to case, accents, and certain character differences.
- `ORDER BY` can produce different orderings across collations/locales.
- `UNIQUE` may reject two names as duplicates in one engine while allowing both in another.

For login keys, **defining the "duplicate" policy matters more than relying on technical defaults**. If `Anh` and `anh` must be one login, define case-folding, normalization, and uniqueness rules explicitly, enforced at the database level to stay safe under concurrent sign-ups.

## 8. Impact on Keys, Constraints, Indexes, and Queries

### 8.1. Display Columns and Identifier Columns Serve Different Roles

A user's name can contain accents, spaces, and spelling variations. A display name **should not default to being a primary key**. A standard design is:

```text
customers
  customer_id        -> stable primary key
  display_name       -> user-supplied name
  account_code       -> business identifier if needed
  search_name        -> derived search key if business requires it
```

- `customer_id` is a stable identifier typically referenced by foreign keys.
- `display_name` is preserved faithfully for display and may change.
- `account_code` has strict rules on case, accents, format, normalization, and uniqueness.
- `search_name`, if used, needs a **consistent generation algorithm** across all write paths, a backfill plan when the algorithm changes, and must never be treated as source-of-truth data.

To guard against duplicate logins, checking via `SELECT` beforehand is **insufficient under concurrency**: two processes may both observe the name as available and both insert. Use a unique constraint or equivalent transactional enforcement matching the comparison rules.

### 8.2. Changing Collation Can Alter `UNIQUE` Results

Suppose a table once allowed `Hoa` and `Hòa` as distinct values. Switching to an accent-insensitive collation can make **both values equivalent** under the new rules. Creating or rebuilding a `UNIQUE` index will then fail due to existing conflicts.

Similarly, switching from case-sensitive to case-insensitive can turn `An` and `an` into duplicates. Migrations must **detect and resolve conflicts** before enforcing the new constraint.

### 8.3. Indexes Are Not Independent of Collation

A B-tree index on strings relies on a **comparison order**. Overriding collation in a query, wrapping the column in `LOWER()`, or transforming it with another expression can prevent the DBMS from **using the existing index for that query**, depending on product and execution plan.

You may need:

- An index matching the query's **actual collation**.
- An expression index or generated column for a **normalized search key** if supported.
- Specialized full-text indexes or search engines when handling accents, tokenization, typos, or fuzzy matching.
- Before-and-after query plan inspection (`EXPLAIN` or equivalent).

**Collation is not full-text search.** Collation defines how strings compare, whereas typo tolerance, word tokenization within paragraphs, autocomplete, or custom accent-folding typically belong in a dedicated search layer.

### 8.4. Collation Version Upgrades

Some DBMSs rely on OS or ICU collation libraries. Upgrading the DBMS, OS, or ICU can alter character ordering rules. That can invalidate **existing indexes**, change comparison results, or shift pagination.

For databases undergoing upgrades, operations teams must monitor collation version warnings and rebuild affected indexes/metadata per DBMS documentation. **Never change collations in production without testing data and preparing a rollback plan.**

## 9. Vietnamese-Specific Scenarios Requiring Explicit Decisions

### 9.1. Is Accent-Insensitive Name Search Always Right?

A customer named `Hòa` may want to be found when someone types `Hoa`. For **user-facing search**, accent-insensitive matching is helpful. However, `Hoa` and `Hòa` are **not the same legal name**; using accent-insensitive comparison to merge identities or enforce unique names introduces business bugs.

Separate these concerns:

- **Display and source storage:** preserve the supplied name verbatim.
- **Search:** optionally allow accent-insensitive queries with relevance ranking.
- **Identity:** rely on stable codes or verified attributes rather than guessing names are identical.

### 9.2. Case Folding and Language Rules

Not every lowercase conversion is one-to-one across languages. For instance, Turkish `I`/`i` rules differ from English case mapping. **Case folding** for case-insensitive matching differs from display lowercasing.

In multilingual systems, pick locales and algorithms scoped to requirements rather than assuming the server's default locale fits all users.

### 9.3. Visually Similar Characters That Are Not Equal

Characters from different scripts can look nearly identical, such as **Latin `A`** and **Cyrillic `А`**. NFC normalization **does not merge homoglyphs**. This poses a security/spoofing risk when display names act as usernames, URLs, or privileged codes.

For sensitive identifiers, enforce allowed-character policies, duplicate checks, visual verification, and dedicated validation. Do not arbitrarily substitute "lookalike" characters automatically if doing so corrupts legitimate names.

### 9.4. Data from CSV, APIs, and Legacy Applications

An ingestion pipeline typically spans multiple configuration points:

```text
External file / API
   -> identify encoding and format
   -> decode into Unicode strings
   -> validate data and normalization policy
   -> transmit via driver / connection
   -> store in column with chosen charset and collation
   -> query, sort, export data
```

If legacy data uses another encoding, run a **planned one-time encoding migration** and verify outputs. You cannot simply "turn on UTF-8" at the database layer and expect old files to turn into valid Unicode automatically.

## 10. Process for Choosing String Policies in a System

For each category of text attributes, follow these steps:

1. **Define semantics:** is it a display name, free text, technical code, business code, address, or login key?
2. **Ensure character support:** which languages/symbols can appear? Column types, DBMS charset, drivers, and import files must all support them.
3. **Define normalization:** normalize to NFC on ingest and when building search keys? Must the original form be preserved?
4. **Define equality:** are `An` and `an` equal? Are `Hoa` and `Hòa` equal? Are precomposed and decomposed Unicode strings equal?
5. **Choose collation per operation:** which language order for sorting, accent sensitivity for search, and strictness for identifiers?
6. **Choose constraints and indexes:** PK/FK, `UNIQUE`, query predicates, matching indexes, and how invalid input errors are reported.
7. **Test and operate:** run multilingual test suites, inspect execution plans, test CSV transcoding, and plan migrations and collation version upgrades.

### Minimum Test Dataset

| Test Group | Pair to Test | Goal |
|---|---|---|
| Case | `An` / `an` | Verify case-sensitivity policy. |
| Vietnamese tones/accents | `Hoa` / `Hòa` | Verify accent-sensitivity policy. |
| Vietnamese letters | `d` / `đ` | Verify linguistic rules rather than generic guesses. |
| Unicode equivalence | `U+00E9` / `U+0065 U+0301` | Verify normalization and comparison semantics. |
| Multi-byte characters | `ắ` / `😀` | Verify storage, round-trip, and length caps. |
| Whitespace | `ABC` / `ABC ` | Verify trim/padding policies and uniqueness. |
| Homoglyphs | Latin `A` / Cyrillic `А` | Verify identifier safety. |
| Multilingual case | `I` / `i` / `İ` / `ı` | Verify locale-specific case rules. |

**Expected outcomes must be defined per field.** Display names might accept all inputs, whereas account codes might reject certain characters or merge post-normalization forms. Only then configure the DBMS to enforce the rules.

## 11. Scenario Self-Checks

**Scenario 1 — Garbled Vietnamese after file import.** A CSV looks fine in an editor yet imports as `Nguyá»…n`. Will changing the column's collation to Vietnamese fix it?

**Hint:** Unlikely, and usually no. First inspect the CSV's raw bytes, its actual file encoding, the import tool, and the connection settings. Collation handles comparison/sorting, not repairing misdecoded bytes.

**Scenario 2 — Visually identical names pass `UNIQUE`.** Two names contain precomposed `é` and `e` + combining acute. Why might a system consider them distinct?

**Hint:** They have different code point/byte sequences; the collation or DBMS comparison may preserve that distinction. Define an NFC normalization policy and verify collation semantics rather than trusting visual rendering.

**Scenario 3 — Collation change breaks migration.** A `users` table has logins `Minh` and `minh`. Switching to a case-insensitive collation fails when creating the unique index. What should be done?

**Hint:** Identify conflicting pairs under the new rule, define a controlled rename or account-merge policy, protect foreign keys and related data, and only then convert and rebuild constraints.

**Scenario 4 — Character lengths.** An app caps display names at 10 "characters" by slicing 10 UTF-8 bytes. Why can this corrupt Vietnamese names?

**Hint:** Accented Vietnamese letters can span multiple bytes, and one visual letter may span multiple code points. Byte slicing can cut mid-sequence or split a combining mark. Define the desired length unit and use a Unicode-aware library.

**Scenario 5 — Accent-insensitive search.** Users search `Hoa` expecting both `Hòa` and `Hoa`, while the system must preserve exact legal names. Should a single column serve both without distinction?

**Hint:** Separate **raw storage**, **user-friendly search**, and **identity**. Collation or a derived search key can assist lookup, but never use accent-stripped matching to treat two individuals as one.

**Scenario 6 — Query optimization.** Changing `WHERE name = :value` to `WHERE LOWER(name) = LOWER(:value)` noticeably slows the query. What are the likely causes?

**Hint:** Wrapping the column in a function can prevent the original index from being used; inspect the execution plan and consider an appropriate collation, expression index, or derived column supported by the DBMS. Also, `LOWER()` alone does not resolve accents or Unicode normalization.

**Scenario 7 — Protecting account codes.** Policy says `KH-01-A` and `kh-01-a` are duplicates, whereas display names `An` and `an` can belong to different people. Can both fields share the same rule?

**Hint:** No. Define equality from **each attribute's semantics**—use a normalized code key or matching collation/constraint for account codes, while keeping display names as user-supplied data.

## Summary

**Unicode** provides the code point space; **UTF-8 and UTF-16** define how code points become code units and bytes; **normalization** resolves canonically equivalent Unicode forms; and **collation** governs string comparison and sorting under selected rules. These layers work together, yet each solves a distinct problem.

In relational database design, text column types and collation choices directly impact **unique keys, integrity constraints, SQL predicates, indexes, search, import/export, and schema changes**. For Vietnamese data, test accented/unaccented pairs, case variants, and Unicode-equivalent forms on **your exact DBMS and version**. The best rules derive from **each field's business semantics**, enforced consistently from application to database and verified before production.
