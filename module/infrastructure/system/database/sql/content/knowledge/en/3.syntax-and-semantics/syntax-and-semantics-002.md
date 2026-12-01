# Naming Rules, Case Sensitivity, and Delimited Identifiers in SQL

When learning SQL, we often focus on commands like `CREATE TABLE`, `INSERT`, and `SELECT`. However, even in a simple statement, the database management system (DBMS) must distinguish **keywords**, **object names**, **data values**, and **syntactic symbols**. Naming choices also directly determine whether an SQL statement runs consistently across multiple DBMSs.

This lesson explains three closely related topics:

1. **Naming rules:** What limits and conventions should table, column, schema, index, and alias names follow?
2. **Case-sensitivity rules:** Are `SELECT`, `select`, `SanPham`, and `sanpham` always equivalent?
3. **Delimited/quoted identifiers:** When do you need to write `"Ten San Pham"` instead of `ten_san_pham`, and how do quotes affect a name?

The illustrative examples primarily use **PostgreSQL**. The comparison section highlights notable differences in MySQL, SQL Server, and Oracle. Syntax and object-name handling are **not completely uniform across DBMSs**, so you need to know which DBMS you are using before relying on a dialect-specific rule.

## 1. What Is an Identifier?

In SQL, an **identifier** is a name used to refer to an object or part of a statement, such as:

- Database, schema, table, view, and column names;
- Index, constraint, sequence, function, and procedure names;
- Role/user names depending on the DBMS;
- Temporary **aliases** assigned to tables, columns, or expressions in a query.

Example:

~~~sql
SELECT sp.ma_san_pham, sp.ten_san_pham
FROM san_pham AS sp
WHERE sp.gia > 100000;
~~~

Here:

| Component | Role |
| --- | --- |
| `SELECT`, `FROM`, `AS`, `WHERE` | **SQL keywords**, forming the statement structure. |
| `san_pham` | **Identifier** for the table. |
| `ma_san_pham`, `ten_san_pham`, `gia` | **Identifiers** for the columns. |
| `sp` | **Identifier** used as a table alias in the query. |
| `100000` | **Numeric value**, not an identifier. |
| `.`, `,`, `>` | **Symbols/operators**, not part of any name in this example. |

An identifier can be a designer-defined name (such as a table name) or a temporary name assigned by a statement (such as `sp`). Consistent naming makes SQL easier to read and reduces the risk of depending on DBMS-specific quoting syntax.

## 2. Regular Identifiers: Names Without Delimiters

A **regular (unquoted) identifier** is written directly without identifier quotes:

~~~sql
CREATE TABLE san_pham (
    ma_san_pham INTEGER PRIMARY KEY,
    ten_san_pham VARCHAR(100) NOT NULL,
    gia NUMERIC(12, 2) NOT NULL
);
~~~

The names `san_pham`, `ma_san_pham`, `ten_san_pham`, and `gia` are convenient to use because they:

- Start with a letter;
- Consist thereafter only of letters, digits, or underscores `_`;
- Contain no spaces;
- Do not collide with an SQL keyword active in that syntactic position;
- Do not require case sensitivity to identify the intended object.

### 2.1. A Pragmatic Set of Naming Rules

To create names that work reliably across multiple DBMSs and tools, you can adopt this convention:

~~~text
^[a-z][a-z0-9_]*$
~~~

This is a **project convention**, not a formal specification of all valid SQL names. It means: the first character is a lowercase ASCII letter `a`–`z`; subsequent characters are lowercase letters, digits, or `_`.

| Name | Follows Recommended Convention | Notes |
| --- | --- | --- |
| `san_pham` | Yes | Short, descriptive, clearly separates words. |
| `don_hang_2026` | Yes | Digits after the first character are valid. |
| `maKhachHang` | No | Uses uppercase letters; `ma_khach_hang` can be chosen instead. |
| `2san_pham` | No | Starts with a digit; many DBMSs reject this when unquoted. |
| `ten san pham` | No | Contains spaces; requires a delimited identifier if kept. |
| `gia-ban` | No | The `-` character is typically parsed as subtraction. |
| `đơn_hàng` | No | Unicode characters may be supported by a DBMS, but reduce consistency across other tools/dialects. |
| `order` | Matches character pattern, but **should not be used** | `ORDER` is an SQL keyword; a character rule alone does not guarantee avoiding keyword conflicts. |

Some DBMSs support broader character sets, allowing names to start with underscores, Unicode characters, or special characters under specific conditions. Valid names also have **length limits** that vary by DBMS and sometimes by object type. Do not assume every name matching the pattern above is guaranteed valid in every DBMS: you must still avoid reserved keywords and system naming rules.

### 2.2. Avoid Using Keywords as Names

Consider intentionally naming a table `order`:

~~~sql
-- Avoid because ORDER is a syntactic keyword:
-- CREATE TABLE order (id INTEGER);

-- Use a clear, conflict-free name:
CREATE TABLE don_hang (
    ma_don_hang INTEGER PRIMARY KEY
);
~~~

Words like `SELECT`, `FROM`, `ORDER`, and `GROUP` have special syntactic roles. **Reserved keyword lists vary by DBMS and version**; some keywords are allowed as identifiers in one context and forbidden in another. For maintainability, prefer domain-descriptive names like `don_hang` and `nhom_san_pham` rather than relying on parser exceptions.

### 2.3. Distinguish Syntactic Validity from Clarity

`a1` and `tbl_001` may be syntactically valid, yet hard to understand. Good names accurately express their meaning:

~~~text
Unclear:  tbl1, data2, value, temp
Clearer:  khach_hang, chi_tiet_don_hang, tong_tien, ngay_tao
~~~

Choosing singular or plural table names (`san_pham` vs. `products`) can follow your team's convention; what matters is **consistency across the project**. Avoid overly short names, names whose meaning drifts over time, or spellings that are easily confused.

## 3. Case Sensitivity: Keywords and Identifiers Differ

### 3.1. SQL Keywords Are Generally Case-Insensitive

In common statements, the following forms have the same meaning:

~~~sql
SELECT ma_san_pham FROM san_pham;
select ma_san_pham from san_pham;
SeLeCt ma_san_pham FrOm san_pham;
~~~

Therefore, **uppercasing keywords** (`SELECT`, `FROM`, `WHERE`, `JOIN`) is a formatting convention to visually distinguish them from table and column names, not a requirement for SQL to execute.

A common style:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham
WHERE gia >= 100000
ORDER BY ten_san_pham;
~~~

### 3.2. For Identifiers, Each DBMS Has Its Own Normalization Rules

When encountering an **unquoted identifier**, a DBMS may fold that name to a canonical case before looking up the object:

- **PostgreSQL:** folds unquoted identifiers to **lowercase**.
- **Oracle Database:** folds unquoted identifiers to **uppercase**.
- **MySQL:** case sensitivity of **table and database names** depends on the operating system and `lower_case_table_names` setting; column names are generally case-insensitive.
- **SQL Server:** object name comparison typically depends on the applicable **collation**; some environments are case-sensitive, while others are not.

This leads to a key point to remember: **SQL keywords are generally case-insensitive, but do not generalize this behavior to all object names across all DBMSs**.

### 3.3. Concrete Example in PostgreSQL

~~~sql
CREATE TABLE KhachHang (
    MaKhachHang INTEGER PRIMARY KEY
);

-- PostgreSQL normalizes unquoted names to lowercase:
SELECT MaKhachHang FROM KhachHang;
SELECT makhachhang FROM khachhang;
SELECT MAKHACHHANG FROM KHACHHANG;
~~~

All three `SELECT` statements above reference the names stored in lowercase as `khachhang` and `makhachhang` in PostgreSQL. However:

~~~sql
-- In PostgreSQL, the names below preserve exact casing:
-- SELECT "MaKhachHang" FROM "KhachHang";
~~~

The commented-out statement will fail if only `CREATE TABLE KhachHang (...)` was run earlier, because `"KhachHang"` differs from `khachhang` and `"MaKhachHang"` differs from `makhachhang`.

Contrast this with Oracle: the unquoted identifier `KhachHang` is normally normalized to `KHACHHANG`. Thus, the equivalent double-quoted reference in Oracle must match the stored uppercase name, e.g., `"KHACHHANG"`; you cannot directly apply PostgreSQL's lowercase folding rule.

## 4. What Is a Delimited Identifier?

A **delimited identifier** is a name enclosed in identifier-quoting delimiters. Under standard SQL, that delimiter is the **double quote `"`**.

PostgreSQL example:

~~~sql
CREATE TABLE "Chi Tiet Don Hang" (
    "Ma Don Hang" INTEGER NOT NULL,
    "Ma San Pham" INTEGER NOT NULL,
    "So Luong" INTEGER NOT NULL
);

SELECT "Ma Don Hang", "So Luong"
FROM "Chi Tiet Don Hang"
WHERE "So Luong" > 0;
~~~

The table and column names are allowed to contain spaces because they are enclosed in double quotes. The delimiters are **syntax**, not counted as part of the name: the actual table name is `Chi Tiet Don Hang`, not a string with two `"` characters at the ends.

Delimited identifiers are typically used when:

1. A name contains spaces, punctuation, or characters not accepted in regular identifiers.
2. A name collides with an SQL keyword.
3. You want to preserve the declared casing of a name in a DBMS that supports case distinction.
4. You need to access legacy tables or columns named outside current conventions.

Do not use awkward names just because the DBMS allows quoting. Every time you write queries, create migrations, configure an ORM, or access data from external tools, names with special characters or mandatory exact casing can make code harder to maintain.

### 4.1. Double Quotes Can Create a Name Distinct from the Regular Name

In PostgreSQL, the following two tables **can coexist**:

~~~sql
CREATE TABLE san_pham (
    id INTEGER PRIMARY KEY
);

CREATE TABLE "San_Pham" (
    id INTEGER PRIMARY KEY
);

SELECT * FROM san_pham;     -- Table san_pham
SELECT * FROM "San_Pham";   -- Table San_Pham
~~~

`"San_Pham"` preserves the uppercase `S` and `P`, whereas unquoted `san_pham` is resolved in lowercase. Therefore:

~~~sql
SELECT * FROM San_Pham;     -- In PostgreSQL: table san_pham
SELECT * FROM "san_pham";   -- In PostgreSQL: also table san_pham
~~~

This scenario often misleads beginners into thinking there is a "random bug" when changing casing. In reality, the DBMS is applying two different name-resolution rules. The `CREATE TABLE` statements in this section are independent of the earlier example that created `san_pham`; run them in an empty schema or fresh test environment if practicing from scratch.

### 4.2. Quoting Keywords as Identifiers

~~~sql
CREATE TABLE "order" (
    "select" INTEGER,
    ghi_chu VARCHAR(200)
);

SELECT "select", ghi_chu
FROM "order";
~~~

This is valid in PostgreSQL when intentionally using names that match keywords. It **demonstrates the capability of delimiters**, not a naming recommendation. In a new application, `don_hang` and `ma_lua_chon` are much easier to work with.

### 4.3. Double-Quote Characters Inside a Name

In double-quoted identifier syntax, to include **an actual double quote inside a name**, write two consecutive double quotes:

~~~sql
CREATE TABLE "Bao ""Cao""" (
    id INTEGER PRIMARY KEY
);

SELECT id FROM "Bao ""Cao""";
~~~

The stored table name is `Bao "Cao"`. This is the escape technique for double quotes inside identifiers, distinct from escaping string literals.

Some characters remain restricted even with delimiters (such as the null character in object names on many DBMSs); length limits still apply.

## 5. Do Not Confuse Identifier Quotes with String Literal Quotes

In standard SQL:

- **`'...'` (single quotes):** denote a string literal, such as `'Ban phim'`.
- **`"..."` (double quotes in standard SQL):** denote an identifier, such as `"Ten San Pham"`.
- **Unquoted:** a regular identifier or keyword, depending on syntactic position.

PostgreSQL example:

~~~sql
CREATE TABLE san_pham (
    id INTEGER PRIMARY KEY,
    ten_san_pham VARCHAR(100) NOT NULL
);

INSERT INTO san_pham (id, ten_san_pham)
VALUES (1, 'Ban phim');

SELECT ten_san_pham FROM san_pham;
-- Reads the value of column ten_san_pham: Ban phim.

SELECT "ten_san_pham" FROM san_pham;
-- Also reads column ten_san_pham (matches PostgreSQL lowercase spelling).

SELECT 'ten_san_pham' FROM san_pham;
-- Returns the constant string 'ten_san_pham' on every row, without reading the column.
~~~

Common mistake:

~~~sql
-- Wrong if you intend to read a column:
SELECT 'gia' FROM san_pham;

-- Correct when reading a column named gia:
-- SELECT gia FROM san_pham;  -- requires column gia to exist in the table
~~~

**Dialect note:** By default, MySQL often treats double quotes as string literal quotes unless `ANSI_QUOTES` mode is enabled; when `ANSI_QUOTES` is enabled, double quotes are interpreted as identifier delimiters. Therefore, you cannot copy every double-quoted statement from PostgreSQL to MySQL while ignoring SQL mode configuration.

## 6. Delimiters Differ Across DBMSs

| DBMS | Common Identifier Quoting Form | Key Characteristics to Remember |
| --- | --- | --- |
| **PostgreSQL** | `"ten_bang"` | Unquoted names are folded to lowercase; quoted names preserve casing and must be referenced exactly. |
| **Oracle Database** | `"TEN_BANG"` | Unquoted names are folded to uppercase; quoted names can preserve casing and special characters. |
| **MySQL** | ``ten_bang`` (*backticks*) | Double quotes act as identifier delimiters when `ANSI_QUOTES` is enabled. Case sensitivity of table/database names depends on OS and configuration. |
| **SQL Server** | `[ten_bang]` or `"ten_bang"` | Brackets `[]` are common in T-SQL; double quotes act as delimiters when `QUOTED_IDENTIFIER` is ON. Name case sensitivity typically depends on collation. |

Corresponding examples for a table name with a space:

~~~sql
-- PostgreSQL, Oracle, and SQL Server with QUOTED_IDENTIFIER ON:
SELECT * FROM "Danh Muc";

-- MySQL:
SELECT * FROM `Danh Muc`;

-- SQL Server:
SELECT * FROM [Danh Muc];
~~~

In the code block above, the two ``` symbols represent **backticks**, not single quotes. When executing in MySQL, enter actual backticks around the name:

~~~text
Name with space: Danh Muc
MySQL:           `Danh Muc`
~~~

Distinguish **delimiter syntax** from **name-comparison rules**. Using double quotes does not mean every DBMS will compare case identically to PostgreSQL; in SQL Server, a collation may treat identifiers differing only in case as equivalent.

### 6.1. Why You Should Not Extrapolate from One DBMS to Another

- In PostgreSQL, `CREATE TABLE Demo (...)` creates the lowercase name `demo`, while `CREATE TABLE "Demo" (...)` creates `Demo`.
- In Oracle, `CREATE TABLE Demo (...)` creates the normalized name `DEMO`, which differs from the quoted name `"Demo"`.
- In MySQL, two tables differing only in case may coexist or collide depending on environment configuration. Moving data from a development machine to deployment can expose name conflicts.
- In SQL Server, collation choice affects name comparison depending on context; never assume all environments are case-insensitive.

For projects that may migrate across DBMSs, using **lowercase ASCII `snake_case` names, avoiding keywords, and avoiding characters that require quoting** reduces dialect-dependent edge cases.

## 7. Qualified Names, Dots, and Aliases

A dotted name in SQL syntax usually represents an **object path**, for example:

~~~sql
SELECT sp.ten_san_pham
FROM public.san_pham AS sp;
~~~

In PostgreSQL, `public.san_pham` consists of two identifiers: the schema `public` and the table `san_pham`. `sp.ten_san_pham` consists of the table alias `sp` and the column `ten_san_pham`. Here, the dot separates components; **it is not part of a single identifier**.

When quoting is needed, quote each component individually:

~~~sql
-- Create a table in the public schema with a space in its name:
CREATE TABLE public."San Pham" (
    "Ma San Pham" INTEGER PRIMARY KEY
);

-- Both schema and table can be quoted separately:
SELECT "Ma San Pham"
FROM "public"."San Pham";
~~~

The following two forms are **not equivalent**:

~~~sql
FROM "public"."San Pham"  -- Schema public, table San Pham.
FROM "public.San Pham"    -- A single identifier containing a dot.
~~~

The second line, if used in a complete query, looks for a single object literally named `public.San Pham` in the searched schema; it does not split into schema and table. Placing quotes in the right positions matters when generating SQL programmatically.

### 7.1. Column Aliases for Friendly Display Labels

Actual table and column names should remain stable and code-friendly. When you need labels with spaces, accented characters, or polished formatting for reports, use **quoted aliases** in the query:

~~~sql
SELECT
    sp.ten_san_pham AS "Product Name",
    sp.gia AS "Sale Price"
FROM san_pham AS sp
ORDER BY sp.gia DESC;
~~~

Benefit: the schema keeps `ten_san_pham` and `gia`, while the query output displays the labels `Product Name` and `Sale Price`. An alias only affects the **column name of the query result**; it does not rename the physical column in the table.

In some ORMs, BI tools, or applications, result column names produced by aliases may be used as keys to access data. Therefore, coordinate display aliases versus technical API names to avoid accidentally breaking data contracts when changing labels.

## 8. A Sample Naming Convention for Projects

For a new SQL database project, a team can agree on the following convention table. These are **design recommendations**, not mandatory SQL syntax rules:

| Object | Convention | Example |
| --- | --- | --- |
| Schema | Lowercase, concise, reflecting the business domain | `ban_hang` |
| Table | Noun describing the entity, `snake_case` | `san_pham`, `don_hang`, `chi_tiet_don_hang` |
| Column | Meaningful description, `snake_case` | `ma_san_pham`, `so_luong`, `ngay_tao` |
| Primary key | One consistent style across the project | `id` or `ma_san_pham` |
| Foreign key | Clearly identifies the referenced entity | `san_pham_id` |
| Index | Prefix indicating purpose, keeping length within limits | `idx_san_pham_ten` |
| Unique constraint | Prefix `uq_` plus relevant columns | `uq_khach_hang_email` |
| Named foreign key | Prefix `fk_` plus relationship | `fk_don_hang_khach_hang` |
| Table alias | Short yet clear in context | `sp`, `dh`, `ct` |
| SQL keywords | Uppercase to distinguish from identifiers | `SELECT`, `JOIN`, `WHERE` |

Combined example:

~~~sql
CREATE TABLE khach_hang (
    id INTEGER PRIMARY KEY,
    ho_ten VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL,
    CONSTRAINT uq_khach_hang_email UNIQUE (email)
);

CREATE TABLE don_hang (
    id INTEGER PRIMARY KEY,
    khach_hang_id INTEGER NOT NULL,
    ngay_tao DATE NOT NULL,
    CONSTRAINT fk_don_hang_khach_hang
        FOREIGN KEY (khach_hang_id) REFERENCES khach_hang(id)
);

SELECT
    dh.id AS ma_don_hang,
    kh.ho_ten AS ten_khach_hang,
    dh.ngay_tao
FROM don_hang AS dh
JOIN khach_hang AS kh
    ON kh.id = dh.khach_hang_id
ORDER BY dh.ngay_tao DESC, dh.id DESC;
~~~

All identifiers in the example are lowercase, use underscores, and avoid keywords. Thus, no extra delimiters are needed, the query is easy to read, and issues caused by case-folding differences are minimized.

## 9. Practical Impact When Renaming, Switching DBMSs, and Building Dynamic SQL

### 9.1. Names Are Part of the Contract Between Components

Table and column names can appear simultaneously in:

- Migration files and operational scripts;
- Entity/ORM mappings, repository SQL queries, and stored procedures;
- Views, triggers, reports, and BI tools;
- Application queries, data ingestion jobs, and integration pipelines.

When renaming `"KhachHang"` to `khach_hang`, the impact is not limited to SQL syntax—it also affects programs referencing the exact old name. A rename command like `ALTER TABLE ... RENAME TO ...` also has DBMS-specific syntax and consequences; evaluate dependent constraints, versioned deployments, and consumer scope before executing it.

### 9.2. ORMs and SQL Generators May Add Delimiters Automatically

An ORM may generate statements from class/property names or according to a naming strategy. For example, a property `productName` might map to `product_name`, `PRODUCT_NAME`, or a quoted exact-case name depending on configuration.

If the actual database contains column `product_name` but the ORM generates `"productName"` on PostgreSQL, the query looks for a column literally named `productName` and may fail. Hence, naming rules across migrations, ORMs, hand-written SQL, and reporting tools must align.

### 9.3. Identifier Quoting Does Not Replace Parameterized Queries

Queries have two types of inputs that require different handling:

**Data values** should be passed using driver or ORM parameters:

~~~sql
-- Illustrating a JDBC/PreparedStatement-style placeholder:
SELECT id, ten_san_pham
FROM san_pham
WHERE ten_san_pham = ?;
~~~

The application binds user input to `?` instead of concatenating data directly into the SQL string. This separates data from statement syntax and reduces SQL injection risk.

**Table or column names** generally cannot be passed through the same placeholder meant for values:

~~~sql
-- Not interpreted as binding a dynamic table name via placeholder:
-- SELECT * FROM ?;
~~~

When you genuinely must choose a column or table name dynamically, the application should **restrict it to an allowlist of permitted names**, then apply the identifier-quoting helper provided by the DBMS driver or library. Never concatenate arbitrary input to construct an identifier, even if you intend to wrap it in double quotes. Quoting enforces identifier syntax, whereas validating input against an allowlist controls which objects the user may access.

### 9.4. Several Risks to Distinguish

| Scenario | Root Cause | Resolution |
| --- | --- | --- |
| PostgreSQL reports `"TenKhachHang"` not found | The column was originally created unquoted and folded to `tenkhachhang`. | Reference the actual name or update the schema/mapping in a controlled manner. |
| MySQL works on a dev machine but fails on table names when deployed | `lower_case_table_names` setting and OS filesystem rules differ. | Use consistent naming, verify settings, and test environment migrations. |
| SQL Server encounters a name with spaces | The query does not quote the name using T-SQL syntax. | Use `[Ten Cot]` or double quotes when the corresponding setting allows. |
| Query returns the text `gia` instead of the sale price | `'gia'` was written as a string literal. | Use `gia` or a properly quoted identifier. |
| An ORM generates column names different from migrations | The two use different naming/quoting strategies. | Align mappings, physical names, and conventions. |
| Dynamic table name gets manipulated | User input was concatenated into SQL syntax. | Use an allowlist, least privilege, and DBMS-appropriate identifier quoting. |

## 10. Reinforcement Exercises

The questions below assume **PostgreSQL** unless stated otherwise. Predict the outcome first, then compare with the explanation.

### Exercise 1: Keywords and Names

Which three statements reference the same table and column if the table was created with:

~~~sql
CREATE TABLE HoaDon (
    MaHoaDon INTEGER
);
~~~

Queries:

~~~sql
-- A
SELECT MaHoaDon FROM HoaDon;

-- B
select mahoadon from hoadon;

-- C
SELECT "MaHoaDon" FROM "HoaDon";

-- D
SELECT "mahoadon" FROM "hoadon";
~~~

**Answer:** A, B, and D all reference table `hoadon` and column `mahoadon` in PostgreSQL. C references exact mixed-case names and therefore cannot find the objects that were created unquoted.

### Exercise 2: Single Quotes or Double Quotes?

Suppose table `khach_hang` has a column `ho_ten`. How do these two statements differ?

~~~sql
SELECT 'ho_ten' FROM khach_hang;
SELECT "ho_ten" FROM khach_hang;
~~~

**Answer:** The first returns the string literal `ho_ten` for every result row. The second reads the actual values of column `ho_ten`. In PostgreSQL, double quotes preserve the exact quoted column name.

### Exercise 3: Naming with Spaces

To query a table literally named `Bao Cao Thang` and column `Tong Tien` in PostgreSQL, use:

~~~sql
SELECT "Tong Tien"
FROM "Bao Cao Thang";
~~~

**Explanation:** Both the column name and table name contain spaces, so each entire identifier must be enclosed in double quotes. If the table resides in schema `reporting`, write `reporting."Bao Cao Thang"` or `"reporting"."Bao Cao Thang"`.

### Exercise 4: Convention for a New Table

Propose unquoted names for the table "Order Details", column "Product ID", and "Quantity". One option:

~~~sql
CREATE TABLE chi_tiet_don_hang (
    ma_san_pham INTEGER NOT NULL,
    so_luong INTEGER NOT NULL
);
~~~

**Explanation:** Using `snake_case`, lowercase ASCII, and meaningful names makes code readable, easy to type, and convenient for migrations and tooling. A real table would also need keys and constraints based on business requirements; this exercise focuses strictly on naming rules.

### Exercise 5: Migrating Between Two DBMSs

A team creates table `"KhachHang"` in PostgreSQL and then writes application code referencing unquoted `KhachHang`. What is the issue?

**Answer:** PostgreSQL folds unquoted `KhachHang` to `khachhang`, which does not match the exact-case table `"KhachHang"`. The application must reference `"KhachHang"` exactly, or redesign physical names and mappings consistently. If migrating to Oracle, unquoted name folding goes to uppercase, so behavior must be re-verified rather than assuming both DBMSs act alike.

## 11. Takeaways for Writing Reliable SQL

| Topic | Core Rule |
| --- | --- |
| **Keywords** | Usually case-insensitive; writing `SELECT`, `FROM`, `WHERE` in uppercase is a readability convention. |
| **Regular identifiers** | Prefer meaningful, lowercase `snake_case` names, avoiding spaces, special characters, and reserved keywords. |
| **Delimited identifiers** | Standard SQL double quotes can allow special characters and preserve casing; use the exact DBMS syntax. |
| **Case folding** | PostgreSQL folds unquoted names to lowercase; Oracle folds to uppercase; MySQL and SQL Server depend on configuration and context. |
| **Single quotes** | Used for string literals like `'Ban phim'`; do not confuse with table/column identifier quoting. |
| **Dotted names** | `schema.table` consists of two identifiers; when quoting, place delimiters around each needed component. |
| **Maintainability** | Keep conventions consistent across hand-written SQL, migrations, ORMs, reports, and deployment environments. |

Even from a small statement like `SELECT ten_san_pham FROM san_pham`, we can see that **distinguishing keywords, identifiers, and values**, along with **case-folding rules** and **proper use of delimiters**, determines how a DBMS resolves object names. Mastering these rules prevents "table/column not found" errors, keeps SQL maintainable, and reduces risk when switching tools or DBMSs.
