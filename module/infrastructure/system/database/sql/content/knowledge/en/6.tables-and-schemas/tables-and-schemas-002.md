# Declaring Columns, Data Types, and Default Values in SQL

When designing a SQL table, naming the table is only the first step. The designer must also determine **which columns the table contains, what kind of data each column accepts, whether it can be left empty, and how the database handles it if the application omits a value**. These choices form an essential part of the *schema*, determining how valid data is stored and having a long-term impact on queries, APIs, performance, and application upgradability.

This lesson explains how to declare columns in `CREATE TABLE` and `ALTER TABLE`, choose appropriate data types, use `NULL`/`NOT NULL`, declare `DEFAULT`, distinguish default values from computed or auto-generated values, and then apply them to a sales model. The main practical examples use **PostgreSQL**; comparison sections highlight differences in MySQL, SQL Server, and Oracle Database.

## 1. Tables and columns belong to the data schema

In a relational database, a **table** stores a collection of **rows**, while a **column** describes an attribute of an entity. For example, the `san_pham` table might contain the product name, price, stock quantity, and creation timestamp.

~~~text
san_pham
┌────┬──────────────┬───────────┬─────────┬───────────┐
│ id │ ten          │ gia       │ ton_kho │ dang_ban  │
├────┼──────────────┼───────────┼─────────┼───────────┤
│  1 │ Keyboard     │ 450000.00 │      12 │ true      │
│  2 │ Mouse        │ 250000.00 │      20 │ true      │
└────┴──────────────┴───────────┴─────────┴───────────┘
~~~

At the schema level, each column needs to answer these questions:

| Question | Example answer | Related SQL construct |
| --- | --- | --- |
| What is the column's name? | `gia` | Column identifier |
| What type of value is stored? | Exact decimal number | `NUMERIC(12, 2)` |
| Is it required? | Yes | `NOT NULL` |
| Which values are allowed? | Non-negative | `CHECK (gia >= 0)` |
| What if omitted on insert? | No default | No `DEFAULT` declared |
| Does the column identify the row? | `id` is the primary key | `PRIMARY KEY` |
| Is the value auto-generated? | ID from sequence/identity | `GENERATED ... AS IDENTITY` |

A typical **column declaration** has the general form:

~~~sql
ten_cot kieu_du_lieu
    [DEFAULT bieu_thuc]
    [rang_buoc_cot ...]
~~~

The `[...]` notation here indicates **optional** syntax in documentation, not square brackets to type in a SQL statement. The exact order and options depend on the DBMS and constraint type. Some constraints can be declared at the column level or at the table level, especially when they involve multiple columns.

## 2. Declaring columns with CREATE TABLE

PostgreSQL example:

~~~sql
CREATE TABLE san_pham (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten VARCHAR(150) NOT NULL,
    gia NUMERIC(12, 2) NOT NULL CHECK (gia >= 0),
    ton_kho INTEGER NOT NULL DEFAULT 0 CHECK (ton_kho >= 0),
    dang_ban BOOLEAN NOT NULL DEFAULT TRUE,
    ngay_tao TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ghi_chu TEXT
);
~~~

Line-by-line breakdown:

- `id BIGINT ... PRIMARY KEY`: identifying key of large integer type, with values assigned by PostgreSQL's identity mechanism; a primary key cannot be `NULL` and must be unique.
- `ten VARCHAR(150) NOT NULL`: product name is a string with a maximum length of 150 characters under PostgreSQL's type semantics and must have a non-`NULL` value.
- `gia NUMERIC(12, 2) NOT NULL CHECK (gia >= 0)`: price has at most 12 total digits, including 2 digits after the decimal point; price must be non-negative.
- `ton_kho INTEGER NOT NULL DEFAULT 0`: if an insert statement omits this column, the DBMS uses the default value `0`; the constraint also prevents negative numbers.
- `dang_ban BOOLEAN NOT NULL DEFAULT TRUE`: new products default to active/for-sale status.
- `ngay_tao TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP`: records the default timestamp from PostgreSQL's transaction clock.
- `ghi_chu TEXT`: neither `NOT NULL` nor `DEFAULT` is declared, so it can accept `NULL` by default.

`PRIMARY KEY`, `NOT NULL`, and `CHECK` are **constraints** that protect data validity. `DEFAULT` is a **rule that supplies a value when the column is omitted or the default is requested**. These are two distinct roles and are often combined.

### 2.1. Column identifiers and naming conventions

To minimize dependence on identifier quoting across DBMSs, use lowercase, ASCII-only names with words separated by `_`: `ngay_tao`, `so_luong`, `gia_ban`. Avoid keywords such as `ORDER` or `GROUP`, avoid spaces, and avoid misleading names. PostgreSQL folds unquoted identifiers to lowercase; Oracle typically folds them to uppercase; SQL Server and MySQL have additional rules depending on configuration. Using `snake_case` reduces mistakes across handwritten SQL, migrations, and ORMs.

### 2.2. Choosing which columns to store, not just their types

Good design distinguishes **source data to store** from **values that can be computed from other data**. For example, `so_luong`, `don_gia`, and `thanh_tien` have a multiplicative relationship; if you always store all three without a mechanism to guarantee consistency, they can diverge after an update. A computed/generated column or a query expression is sometimes better than a regular column. Section 8 distinguishes these clearly from `DEFAULT`.

## 3. Choosing the right data type for each column

A **data type** is a contract between the application and the database: the DBMS uses it to validate values, store, compare, compute, and support valid operations. Do not pick `VARCHAR` for every column just because any value can be serialized as text.

### 3.1. Common data type groups

| Group | PostgreSQL example types | Used for | Notes |
| --- | --- | --- | --- |
| Integer | `SMALLINT`, `INTEGER`, `BIGINT` | Quantities, sequence order, integer keys | Have upper/lower bounds; do not store meaningful digits like postal codes as integers. |
| Exact decimal | `NUMERIC(p,s)`, `DECIMAL(p,s)` | Money, rates needing clear rounding rules | `p` is precision, `s` is scale; currency unit/rate must be defined. |
| Approximate floating-point | `REAL`, `DOUBLE PRECISION` | Measurements, science, calculations with acceptable error | Do not use arbitrarily for money requiring decimal precision. |
| String | `CHAR(n)`, `VARCHAR(n)`, `TEXT` | Names, descriptions, text codes | Consider length limits, encoding, and collation. |
| Boolean | `BOOLEAN` | On/off, yes/no | Can hold `NULL` unless `NOT NULL`. |
| Date/time | `DATE`, `TIME`, `TIMESTAMP`, `TIMESTAMPTZ` | Birth dates, local times, event timestamps | Distinguish dates, times of day, and absolute points in time. |
| Binary | `BYTEA` | Files, digital signatures, hashes | Raw bytes, not Base64/hex character strings. |
| Identifier | `UUID` | Record IDs generated across multiple services | Differs from `VARCHAR(36)` and auto-increment keys. |
| Structured data | `JSONB`, `JSON` | Flexible structured attributes | Does not replace relational design for all cases. |
| Other | `INTERVAL`, array types, enums, user-defined types | Durations, specialized data | Depends on DBMS and application extensibility. |

Each DBMS has its own type system and rules. For instance, MySQL uses `DATETIME`/`TIMESTAMP` with different time zone behavior than PostgreSQL; SQL Server has `DATETIME2`, `DATETIMEOFFSET`; Oracle has `VARCHAR2`, `NUMBER`, `TIMESTAMP WITH TIME ZONE`. When writing cross-DBMS SQL, verify actual semantic equivalence rather than just swapping keyword names.

### 3.2. Integers: range matters more than habit

In PostgreSQL:

| Type | Storage size | Signed integer range |
| --- | --- | --- |
| `SMALLINT` | 2 bytes | −32,768 to 32,767 |
| `INTEGER` | 4 bytes | −2,147,483,648 to 2,147,483,647 |
| `BIGINT` | 8 bytes | −9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |

`INTEGER` is often sufficient for small quantities and counters; `BIGINT` fits when IDs or totals can grow very large. Out-of-range input is rejected rather than automatically widening an `INTEGER` column to `BIGINT`.

**Distinguish numbers from codes:** `ma_buu_chinh = '00123'` is a code with leading zeros, not a number for arithmetic. It should be stored as a string type instead of `INTEGER`. Likewise, phone numbers can have a `+` sign, leading zeros, and do not participate in arithmetic operations.

### 3.3. DECIMAL/NUMERIC for exact decimal values

~~~sql
gia NUMERIC(12, 2) NOT NULL
~~~

`NUMERIC(12,2)` allows **12 significant digits**, with **2 digits after the decimal point**; the integer part typically holds up to 10 digits for accepted values. For example, `1234567890.12` is within the limit; `12345678901.23` exceeds it. PostgreSQL rounds values with too many fractional digits according to `numeric` rules before checking whether the value fits the declared precision.

~~~sql
CREATE TABLE gia_tham_khao (
    id INTEGER PRIMARY KEY,
    gia NUMERIC(12, 2) NOT NULL CHECK (gia >= 0)
);

INSERT INTO gia_tham_khao (id, gia)
VALUES (1, 199000.50);
~~~

For multi-currency monetary calculations, you must define **units, decimal places, and business rounding rules**. Never assume every currency has two decimal places. `DOUBLE PRECISION` represents floating-point numbers in binary approximation; expressions like `0.1 + 0.2` may not have a binary value exactly equal to `0.3`.

### 3.4. VARCHAR, TEXT, and CHAR

- `VARCHAR(n)`: variable-length string with a maximum length `n`; useful when the business domain requires an explicit limit.
- `TEXT`: variable-length string within DBMS limits; suitable for descriptions and content without a fixed `n`.
- `CHAR(n)`: fixed-length character type with space-padding behavior; choose it only when you genuinely need those semantics.

~~~sql
ho_ten VARCHAR(150) NOT NULL,
mo_ta TEXT,
ma_quoc_gia CHAR(2)
~~~

In PostgreSQL, `VARCHAR(n)` measures length in **characters**, not simply UTF-8 bytes; actual storage depends on encoding. Other DBMSs may offer byte- vs. character-length semantics. Notably, SQL Server often needs `NVARCHAR` for familiar Unicode support, while Oracle distinguishes `BYTE`/`CHAR` length semantics for some types. Test with real Unicode/Vietnamese data rather than only ASCII strings.

### 3.5. BOOLEAN and three-valued logic

~~~sql
da_thanh_toan BOOLEAN NOT NULL DEFAULT FALSE
~~~

`BOOLEAN` normally represents `TRUE` and `FALSE`, but the column **can hold `NULL`** if `NOT NULL` is not declared. `NULL` means **unknown/missing value**, not identical to `FALSE`. The query:

~~~sql
SELECT *
FROM don_hang
WHERE da_thanh_toan = FALSE;
~~~

selects only rows that actually have the value `FALSE`, excluding rows with `NULL`. In PostgreSQL you can check `IS NULL`, `IS TRUE`, `IS FALSE`, or use `COALESCE` when business rules specify how to handle unknown values.

### 3.6. Date and time: picking the right temporal type

| PostgreSQL type | Common meaning | Application example |
| --- | --- | --- |
| `DATE` | Calendar date, no time of day | Birth date, due date |
| `TIME` | Time of day, without a date | Expected opening hour |
| `TIMESTAMP WITHOUT TIME ZONE` | Calendar date and time, carrying no time zone info | Fixed local schedule when a separate timezone convention exists |
| `TIMESTAMP WITH TIME ZONE` / `TIMESTAMPTZ` | Point on the timeline, displayed in the session's time zone | Order creation time, system events |

PostgreSQL stores `TIMESTAMPTZ` as an absolute point in time and converts on input/output based on time zone; it **does not store the original time zone name label** such as `Asia/Ho_Chi_Minh` inside each value. If the business needs to retain the user's original time zone, store that time zone information in a separate column.

Example:

~~~sql
ngay_giao_du_kien DATE,
ngay_tao TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
~~~

A `DATE` column can default to `CURRENT_DATE` if you want the current date per DBMS session rules; a column recording an event timestamp typically uses `CURRENT_TIMESTAMP` or a timestamp supplied by the application according to the chosen contract.

## 4. NULL, NOT NULL, and related constraints

**`NULL` represents the absence or unknown state of a value**, not the number `0`, empty string `''`, or `FALSE`.

~~~sql
CREATE TABLE khach_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten VARCHAR(150) NOT NULL,
    email VARCHAR(255),
    ngay_dang_ky DATE NOT NULL DEFAULT CURRENT_DATE
);
~~~

In the table above, `ho_ten` must have a non-`NULL` value; `email` can be unknown; `ngay_dang_ky` defaults to the current date when omitted.

`NOT NULL` only prevents `NULL`; it **does not automatically prevent empty or whitespace-only strings** in PostgreSQL:

~~~sql
-- In PostgreSQL, an empty string is not NULL:
INSERT INTO khach_hang (ho_ten)
VALUES ('');
~~~

To require non-empty text, add a business constraint:

~~~sql
ALTER TABLE khach_hang
ADD CONSTRAINT ck_khach_hang_ho_ten
CHECK (length(btrim(ho_ten)) > 0);
~~~

A `CHECK` condition is evaluated against row values on insert or update; in SQL generally, `CHECK` does not replace `NOT NULL` because an expression evaluating to `UNKNOWN` due to `NULL` is treated as not violating `CHECK`. On Oracle, zero-length character strings are typically treated as `NULL` for current string types, so do not extrapolate PostgreSQL rules directly to Oracle.

Constraints play complementary roles:

| Constraint | Function | Example |
| --- | --- | --- |
| `NOT NULL` | Requires a value | `ten TEXT NOT NULL` |
| `CHECK` | Condition true per row | `CHECK (so_luong > 0)` |
| `UNIQUE` | Prevents duplicate value combinations per DBMS rules | `UNIQUE (email)` |
| `PRIMARY KEY` | Unique identifier, not `NULL` | `id BIGINT PRIMARY KEY` |
| `FOREIGN KEY` | Enforces referential relationship | `REFERENCES khach_hang(id)` |
| `DEFAULT` | Supplies a value when requested/omitted | `DEFAULT CURRENT_DATE` |

**`DEFAULT` is not a uniqueness or validity constraint**: if you declare `gia NUMERIC DEFAULT -10` without `CHECK`, the database can still store `-10`. Likewise, a default value does not force the application to always use that value.

## 5. When does DEFAULT take effect?

`DEFAULT` defines **an expression to supply a value for a column when an `INSERT` omits that column or the statement explicitly requests the `DEFAULT` keyword**. In PostgreSQL, if a column has no explicit default, its effective default is normally `NULL` (except for special mechanisms like identity/generated columns).

Consider the table:

~~~sql
CREATE TABLE don_hang_mau (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mo_ta TEXT NOT NULL,
    so_luong INTEGER NOT NULL DEFAULT 1 CHECK (so_luong > 0),
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'MOI',
    ghi_chu TEXT,
    ngay_tao TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

### 5.1. Omitting columns in INSERT

~~~sql
INSERT INTO don_hang_mau (mo_ta)
VALUES ('Test order')
RETURNING id, so_luong, trang_thai, ghi_chu, ngay_tao;
~~~

Assuming this is the first record, the returned values will be **similar to**:

| id | so_luong | trang_thai | ghi_chu | ngay_tao |
| --- | --- | --- | --- | --- |
| Assigned identity value | 1 | `MOI` | `NULL` | Default timestamp at execution |

Do not assume IDs always start at 1 in a table that already has data or after a sequence change. Columns with `DEFAULT` receive their default values; `ghi_chu` has no `DEFAULT` so it receives `NULL`; `mo_ta` must be supplied because it has no default value and is `NOT NULL`.

### 5.2. Explicitly requesting DEFAULT

~~~sql
INSERT INTO don_hang_mau (mo_ta, so_luong, trang_thai)
VALUES ('Second order', DEFAULT, DEFAULT);
~~~

Here `DEFAULT` is a SQL keyword, **not the string** `'DEFAULT'`. The statement tells the DBMS to use `1` for `so_luong` and `'MOI'` for `trang_thai`.

In PostgreSQL, you can also explicitly reset a column to its default value during an update:

~~~sql
UPDATE don_hang_mau
SET trang_thai = DEFAULT
WHERE id = 1;
~~~

`UPDATE ... SET col = DEFAULT` is an **explicit** action; the database does not automatically reapply `DEFAULT` to other columns on every update. For instance, updating `so_luong` does not automatically change `ngay_tao` without a trigger, application logic, or another mechanism.

### 5.3. Passing NULL explicitly vs. omitting the column

~~~sql
-- Omitting ghi_chu: PostgreSQL uses the effective default NULL.
INSERT INTO don_hang_mau (mo_ta)
VALUES ('No note');

-- Passing NULL explicitly for ghi_chu: still valid because the column allows NULL.
INSERT INTO don_hang_mau (mo_ta, ghi_chu)
VALUES ('Unknown note', NULL);

-- Passing NULL explicitly for so_luong violates NOT NULL:
-- INSERT INTO don_hang_mau (mo_ta, so_luong)
-- VALUES ('Invalid order', NULL);
~~~

**`DEFAULT 1` does not turn an explicitly passed `NULL` into `1` in PostgreSQL.** A common bug is an application sending every column in every payload, filling missing fields with `NULL`, and expecting the DB to apply defaults. With that pattern, the application must omit the column, pass the `DEFAULT` keyword in SQL where appropriate, or resolve the value at the application layer.

Some DBMSs have SQL modes and exceptions with different handling; always clarify the DBMS and configuration when discussing `DEFAULT` with `NULL`.

### 5.4. Types of default expressions

| Purpose | PostgreSQL example | Meaning |
| --- | --- | --- |
| Constant | `DEFAULT 0` | Default number |
| Boolean value | `DEFAULT FALSE` | Default flag |
| String | `DEFAULT 'MOI'` | Business status |
| Current date | `DEFAULT CURRENT_DATE` | Date based on session and DB rules |
| Timestamp | `DEFAULT CURRENT_TIMESTAMP` | Transaction-bound timestamp in PostgreSQL |
| Random UUID | `DEFAULT gen_random_uuid()` | Generates a UUID identifier whenever default is used |
| Function result | `DEFAULT lower('ABC')` | Evaluates an expression for the default value, when allowed |

PostgreSQL allows many default expressions, but **a column's `DEFAULT` expression cannot directly reference another column in the same row**:

~~~sql
-- NOT valid as a DEFAULT in PostgreSQL:
-- thanh_tien NUMERIC(14, 2) DEFAULT (so_luong * don_gia)
~~~

To compute `thanh_tien` from `so_luong` and `don_gia`, use a suitable generated column, compute it in queries, or use controlled business logic.

### 5.5. Constant defaults vs. evaluated default expressions

~~~sql
CREATE TABLE nhat_ky_su_kien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    loai_su_kien TEXT NOT NULL DEFAULT 'TAO',
    thoi_diem TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

- `'TAO'` is a **constant**: every use of the default produces the same value.
- `CURRENT_TIMESTAMP` is a **temporal expression**: the value is evaluated according to the DBMS's time rules when the statement uses the default.

In PostgreSQL, `CURRENT_TIMESTAMP` holds the start time of the **current transaction**; multiple rows inserted within the same transaction can receive the exact same timestamp. If you need the actual wall-clock time at each call, PostgreSQL provides `clock_timestamp()`, though you should weigh business semantics, precision, and clock synchronization between DB and application.

**Do not use timestamp defaults as a substitute for every business date/time**: `ngay_dat_hang`, `ngay_giao_du_kien`, and `ngay_tao` have different meanings. `CURRENT_TIMESTAMP` as a default usually fits the DB record creation time; customer-selected dates must be explicitly passed or computed by specific rules.

## 6. DEFAULT and IDENTITY / AUTO_INCREMENT / SEQUENCE

A primary key column may need an **auto-generated value**. A constant default like `DEFAULT 1` does not work for a primary key, because every row omitting the column would try to use the same ID and collide. DBMSs provide distinct generation mechanisms.

### 6.1. PostgreSQL: GENERATED AS IDENTITY

~~~sql
CREATE TABLE phieu_nhap (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ghi_chu TEXT
);

INSERT INTO phieu_nhap (ghi_chu)
VALUES ('Batch 1 import')
RETURNING id;
~~~

`GENERATED ALWAYS AS IDENTITY` requires PostgreSQL to generate values via the identity mechanism unless overridden specially; directly inserting an explicit ID is normally rejected. With `GENERATED BY DEFAULT AS IDENTITY`, the DBMS generates a value if the column is omitted while still allowing explicit IDs in statements. Choose the mode according to your key management policy.

Number generators/sequences can **skip numbers** when transactions roll back, due to caching, manual changes, or concurrent sessions. Therefore **auto-increment IDs do not guarantee zero gaps or strict commit order**. Numeric IDs are usually technical identifiers and should not be treated as legally sequential invoice numbers.

### 6.2. UUID using a default function

~~~sql
CREATE TABLE tai_lieu (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ten TEXT NOT NULL
);

INSERT INTO tai_lieu (ten)
VALUES ('Document A')
RETURNING id;
~~~

In modern PostgreSQL, `gen_random_uuid()` generates random UUIDs, typically UUIDv4. Older PostgreSQL versions may require an extension or another mechanism for this function. `DEFAULT gen_random_uuid()` is a **key-generating default expression**, distinct from `GENERATED ... AS IDENTITY` syntax used for integer keys. Both should be paired with `PRIMARY KEY` or `UNIQUE` so the database enforces uniqueness.

## 7. Practical design: declaring columns for orders

A sales model needs at minimum customers, products, and orders. The following example focuses on **types, nullability, and defaults**, while adding a few basic constraints:

~~~sql
CREATE TABLE khach_hang_demo (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten VARCHAR(150) NOT NULL,
    email VARCHAR(255),
    ngay_dang_ky DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE san_pham_demo (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten VARCHAR(150) NOT NULL,
    gia NUMERIC(12, 2) NOT NULL CHECK (gia >= 0),
    ton_kho INTEGER NOT NULL DEFAULT 0 CHECK (ton_kho >= 0),
    dang_ban BOOLEAN NOT NULL DEFAULT TRUE,
    ngay_tao TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE don_hang_demo (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL REFERENCES khach_hang_demo(id),
    thoi_diem_dat TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'MOI',
    ghi_chu TEXT,
    CONSTRAINT ck_don_hang_trang_thai
        CHECK (trang_thai IN ('MOI', 'DA_XAC_NHAN', 'DA_HUY'))
);
~~~

Each `id` column is numbered independently per table; `khach_hang_id` is a foreign key that must reference an existing customer. `trang_thai` defaults to `'MOI'`, while `CHECK` still rejects values outside the allowed set even when passed explicitly by the application.

### 7.1. Inserting data using defaults

~~~sql
INSERT INTO khach_hang_demo (ho_ten, email)
VALUES ('Nguyen Van An', 'an@example.com')
RETURNING id, ngay_dang_ky;

INSERT INTO san_pham_demo (ten, gia)
VALUES ('Mechanical keyboard', 750000.00)
RETURNING id, ton_kho, dang_ban, ngay_tao;
~~~

In the second statement, because `ton_kho`, `dang_ban`, and `ngay_tao` are omitted, PostgreSQL uses `0`, `TRUE`, and the current timestamp according to `CURRENT_TIMESTAMP` rules respectively.

Create an order referencing the inserted customer:

~~~sql
-- Illustrative when khach_hang_demo.id = 1 is known.
-- In a real application, obtain the actual ID from RETURNING.
INSERT INTO don_hang_demo (khach_hang_id, ghi_chu)
VALUES (1, 'Deliver during business hours')
RETURNING id, thoi_diem_dat, trang_thai;
~~~

If ID `1` does not exist in the customer table, the foreign key will reject the statement. **A default value cannot invent a valid customer to substitute for a missing foreign key.** Obtain the actual ID from `RETURNING` or verified application data.

### 7.2. Invalid inputs are still rejected by constraints

~~~sql
-- Status outside the allowed set -> violates CHECK:
-- INSERT INTO don_hang_demo (khach_hang_id, trang_thai)
-- VALUES (1, 'KHONG_XAC_DINH');

-- Omitting gia -> effective NULL on a NOT NULL column -> error:
-- INSERT INTO san_pham_demo (ten)
-- VALUES ('Product missing price');

-- Passing ton_kho = -1 -> violates CHECK:
-- INSERT INTO san_pham_demo (ten, gia, ton_kho)
-- VALUES ('Invalid product', 10000, -1);

-- Passing ton_kho = NULL -> violates NOT NULL even though column has DEFAULT 0:
-- INSERT INTO san_pham_demo (ten, gia, ton_kho)
-- VALUES ('Invalid product', 10000, NULL);
~~~

Key point: **`DEFAULT` lets the application omit a sensible value; constraints determine what data is allowed to exist**. Do not conflate these two responsibilities.

### 7.3. Having a default does not mean "the value is always right"

`ton_kho DEFAULT 0` makes sense if a new product starts with no stock. However, `gia DEFAULT 0` could be a poor choice if a missing price should raise an error. When setting a default, ask:

1. Is that value a **valid initial state in the business domain**?
2. Should forgetting to pass the value be handled automatically, or should it fail loudly to prevent bad data?
3. Do you need to distinguish **unknown**, **not entered yet**, and **actual value 0/false**?
4. Should the default be fixed in the schema, or can it vary by configuration, time, or business context?

For example, `so_luong DEFAULT 1` might make sense when an order usually requests one item, or it might mask a bug if the API is supposed to force the user to choose a quantity. Using `DEFAULT` is a data design decision, not a trick to make every `INSERT` succeed.

## 8. How DEFAULT differs from generated columns, triggers, and application values

Three techniques are frequently confused:

| Technique | When created/updated? | Best suited for |
| --- | --- | --- |
| **DEFAULT** | When a write operation requests the default, typically when `INSERT` omits the column | Initial status, default quantity, creation timestamp |
| **Generated/computed column** | DB computes from an expression based on other columns per DBMS rules | Line totals, derived attributes |
| **Trigger** | DB executes automatic logic on `INSERT`/`UPDATE`/`DELETE` events | Auditing or specialized rules needing logic beyond DEFAULT |
| **Application-supplied value** | Application decides before writing | Values tied to user actions or service rules |

### 8.1. Columns computed from other columns

PostgreSQL example with a **generated stored column**:

~~~sql
CREATE TABLE chi_tiet_don_hang_demo (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia NUMERIC(12, 2) NOT NULL CHECK (don_gia >= 0),
    thanh_tien NUMERIC(14, 2)
        GENERATED ALWAYS AS (so_luong * don_gia) STORED
);

INSERT INTO chi_tiet_don_hang_demo (so_luong, don_gia)
VALUES (2, 125000.00);

SELECT so_luong, don_gia, thanh_tien
FROM chi_tiet_don_hang_demo;
~~~

As a result, `thanh_tien` is computed as `250000.00` from the columns in the same row. In PostgreSQL, a generated column expression must satisfy immutability and referencing restrictions; it cannot arbitrarily call any function or reference other rows.

The fundamental difference:

- `DEFAULT 0` on `thanh_tien` only fills `0` when the column is omitted; it **does not recalculate** when `so_luong` or `don_gia` changes.
- `GENERATED ALWAYS AS (so_luong * don_gia) STORED` forces the DB to compute the expression whenever source data is written or modified.
- If pricing involves discounts, taxes, rounding rules, or complex price history, a simple multiplication expression alone may not meet business requirements.

### 8.2. created_at and updated_at columns

A common pattern:

~~~sql
CREATE TABLE ghi_chu_demo (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    noi_dung TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Both columns receive defaults on row insertion. However, when running:

~~~sql
UPDATE ghi_chu_demo
SET noi_dung = 'New content'
WHERE id = 1;
~~~

`updated_at` **does not update automatically just because it has `DEFAULT CURRENT_TIMESTAMP`**. In PostgreSQL, to update the modification time, explicitly set `updated_at = CURRENT_TIMESTAMP` in the `UPDATE` statement, use a trigger, or manage it in the ORM/application. MySQL has `ON UPDATE CURRENT_TIMESTAMP` syntax for supported column types; that syntax does not apply directly to PostgreSQL.

## 9. Altering columns and defaults after table creation

Schemas change as business requirements evolve. SQL supports `ALTER TABLE`, but remember that **changing a default for future operations does not necessarily change existing data**.

### 9.1. Adding a column with a default

~~~sql
ALTER TABLE san_pham_demo
ADD COLUMN can_kiem_duyet BOOLEAN NOT NULL DEFAULT FALSE;
~~~

In PostgreSQL, this adds a required column defaulting to `FALSE`. Existing rows will see the default value consistent with add-column semantics; modern PostgreSQL optimizes many constant defaults. Modification cost still depends on the default expression, version, and table size.

When adding a `NOT NULL` column **without a default** to a table that already has rows, the DBMS usually cannot invent a valid value for existing rows. A controlled rollout looks like:

~~~sql
-- Phase 1: add a nullable column.
ALTER TABLE san_pham_demo
ADD COLUMN ma_noi_bo VARCHAR(50);

-- Phase 2: populate valid real data for all existing rows.
-- This step depends on business rules and existing data.

-- Phase 3: after ensuring no NULLs remain:
-- ALTER TABLE san_pham_demo
-- ALTER COLUMN ma_noi_bo SET NOT NULL;
~~~

Do not blindly backfill a dummy string like `'unknown'` into every row if the internal code column must be unique or carry real business meaning. Choose a backfill strategy suited to the source data.

### 9.2. Changing the default for future inserts

~~~sql
ALTER TABLE san_pham_demo
ALTER COLUMN dang_ban SET DEFAULT FALSE;
~~~

After this statement, a **new** product that omits `dang_ban` will default to `FALSE`. Products already stored with `TRUE` keep `TRUE`: changing `DEFAULT` does not run an `UPDATE` across existing records.

To change existing rows, issue a separate DML statement with explicit conditions:

~~~sql
-- Illustrative only: updating all rows requires deliberate business intent.
-- UPDATE san_pham_demo SET dang_ban = FALSE;
~~~

Dropping a default:

~~~sql
ALTER TABLE san_pham_demo
ALTER COLUMN dang_ban DROP DEFAULT;
~~~

`dang_ban` is still `NOT NULL`; if an `INSERT` omits the column and no other value-generation mechanism exists, it will be rejected because the effective default is `NULL` while the constraint forbids `NULL`.

### 9.3. Changing data types

~~~sql
-- Example widening ten from VARCHAR(150) to VARCHAR(250).
ALTER TABLE san_pham_demo
ALTER COLUMN ten TYPE VARCHAR(250);
~~~

Widening a string limit is usually simpler than narrowing it. For incompatible conversions, PostgreSQL may require a `USING` clause, such as converting a valid string column to numeric. Before changing a type, check existing data, indexes, constraints, views, reading/writing applications, and the risk of table locks or table rewrites. `ALTER COLUMN TYPE` syntax differs across DBMSs.

### 9.4. Inspecting schema metadata

In PostgreSQL, you can read column details from `information_schema.columns`:

~~~sql
SELECT
    column_name,
    data_type,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    is_nullable,
    column_default,
    is_identity
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'san_pham_demo'
ORDER BY ordinal_position;
~~~

This query lets you verify column definitions from metadata instead of guessing from sample rows. Some attributes may be represented in DBMS-specific ways; in PostgreSQL, full identity configuration, generated column expressions, or custom options may require checking system catalogs or `\d` in `psql`.

## 10. Differences across PostgreSQL, MySQL, SQL Server, and Oracle

The concepts of **data types, `NULL`, constraints, and defaults** exist in many DBMSs, but the exact syntax is not completely equivalent.

| Need | PostgreSQL | MySQL | SQL Server | Oracle |
| --- | --- | --- | --- | --- |
| General Unicode string | `VARCHAR(n)`, `TEXT` with appropriate encoding | `VARCHAR(n)` with appropriate character set, commonly `utf8mb4` | `NVARCHAR(n)`; `VARCHAR` types with UTF-8 collation depend on config/version | `VARCHAR2(n)` with appropriate character settings, or `NVARCHAR2` |
| Exact decimal | `NUMERIC(p,s)` | `DECIMAL(p,s)` | `DECIMAL(p,s)` | `NUMBER(p,s)` |
| Timestamp with time zone semantics | `TIMESTAMPTZ` | `TIMESTAMP` with its own timezone conversion mechanism | `DATETIMEOFFSET` when offset is needed; `DATETIME2` for local datetime | `TIMESTAMP WITH TIME ZONE` |
| Auto-generated numeric ID | `GENERATED ... AS IDENTITY` | `AUTO_INCREMENT` | `IDENTITY(seed, increment)` | `GENERATED ... AS IDENTITY` |
| Timestamp default | `DEFAULT CURRENT_TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` on supported columns | `DEFAULT SYSUTCDATETIME()` or suitable function | `DEFAULT SYSTIMESTAMP` |
| Alter default | `ALTER COLUMN ... SET DEFAULT` | `ALTER COLUMN ... SET DEFAULT` or modify column definition, depending on version/feature | Usually managed via a **DEFAULT constraint** | `MODIFY (cot DEFAULT ...)` |

Minimal illustrative examples for each system:

**PostgreSQL**

~~~sql
CREATE TABLE phieu_pg (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    trang_thai TEXT NOT NULL DEFAULT 'MOI',
    ngay_tao TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

**MySQL 8.0**

~~~sql
CREATE TABLE phieu_mysql (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'MOI',
    ngay_tao TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

**SQL Server**

~~~sql
CREATE TABLE dbo.phieu_sqlserver (
    id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY,
    trang_thai NVARCHAR(20) NOT NULL
        CONSTRAINT df_phieu_trang_thai DEFAULT N'MOI',
    ngay_tao DATETIME2(3) NOT NULL
        CONSTRAINT df_phieu_ngay_tao DEFAULT SYSUTCDATETIME()
);
~~~

**Oracle Database**

~~~sql
CREATE TABLE phieu_oracle (
    id NUMBER(19) GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    trang_thai VARCHAR2(20) DEFAULT 'MOI' NOT NULL,
    ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL
);
~~~

All four aim for three columns: auto-generated ID, default status, and creation timestamp; however, **that does not mean temporal behavior, string types, and number generation mechanisms are identical**. When designing for multiple platforms, test with migrations against the real DBMS version.

### 10.1. Some error-prone differences

- **SQL Server:** `DEFAULT` is typically managed as a constraint; changing a default may require locating and dropping the existing constraint attached to the column before creating a new one. `IDENTITY` syntax differs from PostgreSQL.
- **MySQL:** SQL modes such as strict mode affect how missing/invalid values are handled; certain expression defaults are only supported in specific versions. `TIMESTAMP` and `DATETIME` differ in time zone behavior.
- **Oracle:** empty character strings may be treated as `NULL`; many data types and defaults differ from PostgreSQL. `NUMBER` has its own precision/scale declaration and handling rules.
- **PostgreSQL:** `TIMESTAMPTZ` and `TIMESTAMP` have different meanings; `DEFAULT CURRENT_TIMESTAMP` does not auto-update on `UPDATE`; `IDENTITY` differs from `DEFAULT nextval(...)` used by the older `SERIAL` type.

## 11. Common mistakes when declaring columns

| Error-prone practice | Why it causes problems | Better approach |
| --- | --- | --- |
| Using `VARCHAR` for prices | Arithmetic/sorting may become string operations or require casting | `NUMERIC/DECIMAL` with appropriate precision/scale |
| Using `DOUBLE PRECISION` for all monetary math | Binary floating-point has representation error | Choose exact decimal types and rounding rules |
| Storing phone numbers, postal codes as `INTEGER` | Loses leading zeros, cannot keep `+` | Use string types and validate formatting |
| Giving every column `DEFAULT ''` or `DEFAULT 0` | Hides missing data and distorts semantics | Set defaults only when truly valid |
| `DEFAULT` without `NOT NULL` | Applications can still pass `NULL` in many DBMSs | Add `NOT NULL` if the column is required |
| Assuming `DEFAULT NOW()` updates on row edit | Defaults do not re-run automatically on every UPDATE | Use update logic or an appropriate trigger |
| Defining `DEFAULT` computed from another column | Many DBMSs forbid default expressions referencing same-row columns | Use a generated column or compute at write time |
| Changing `DEFAULT` and expecting old rows to change | `SET DEFAULT` normally affects subsequent writes | Backfill with conditional DML if needed |
| Narrowing types/columns on large tables without checking | Values may be rejected, tables locked/rewritten, impacting services | Audit data and plan a controlled migration |
| Treating `NOT NULL` as enough to validate non-empty strings | Empty strings or whitespace can still pass | Add `CHECK` or business validation |
| Ignoring dialect differences | Same type name or keyword can behave differently | Verify against the real DBMS version and configuration |

## 12. Practice exercises

### Exercise 1: Design an employee table

Requirements for `nhan_vien`: auto-generated ID, required full name, non-negative salary with two decimal places, active employment status defaulting to `TRUE`, hire date defaulting to the current date, optional notes.

**A PostgreSQL solution:**

~~~sql
CREATE TABLE nhan_vien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten VARCHAR(150) NOT NULL,
    luong NUMERIC(14, 2) NOT NULL CHECK (luong >= 0),
    dang_lam_viec BOOLEAN NOT NULL DEFAULT TRUE,
    ngay_vao_lam DATE NOT NULL DEFAULT CURRENT_DATE,
    ghi_chu TEXT
);
~~~

To create a new employee, the application must pass at least `ho_ten` and `luong`, and may omit ID, active status, and hire date when appropriate for the business flow.

### Exercise 2: Predict the result of DEFAULT

Given:

~~~sql
CREATE TABLE vi_du_default (
    id INTEGER PRIMARY KEY,
    so_luong INTEGER NOT NULL DEFAULT 5,
    ghi_chu TEXT
);

INSERT INTO vi_du_default (id) VALUES (1);
INSERT INTO vi_du_default (id, so_luong) VALUES (2, 8);
-- INSERT INTO vi_du_default (id, so_luong) VALUES (3, NULL);
~~~

**Answer:** Row `id = 1` receives `so_luong = 5`, `ghi_chu = NULL`; row `id = 2` receives `so_luong = 8`; the commented insert for `id = 3` will be rejected due to `NOT NULL`, even though the column has `DEFAULT 5`.

### Exercise 3: Changing a default

A table already has many rows with `trang_thai = 'MOI'`. An administrator runs:

~~~sql
ALTER TABLE don_hang_mau
ALTER COLUMN trang_thai SET DEFAULT 'CHO_XAC_NHAN';
~~~

Do existing rows automatically change to `CHO_XAC_NHAN`?

**Answer:** No. The new default applies when subsequent write operations request the default; stored values do not change automatically. Separate DML is needed to update existing rows, and you must also consider any `CHECK` constraint if the table restricts allowed statuses.

### Exercise 4: Creation and update timestamps

A stakeholder wants the `ngay_sua` column to update automatically whenever a row is modified. Is declaring `ngay_sua TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP` enough?

**Answer:** Not in PostgreSQL. `DEFAULT` normally fills a value when `INSERT` omits the column and does not run automatically on every `UPDATE`. The application must update the column explicitly, or you must use a trigger or an equivalent DBMS mechanism.

### Exercise 5: Record with price computed from quantity

You are asked to design `thanh_tien` so that it always equals `so_luong * don_gia` in PostgreSQL. Does `DEFAULT 0` achieve this?

**Answer:** No. You can use a **generated column**:

~~~sql
CREATE TABLE dong_hang_bai_tap (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia NUMERIC(12, 2) NOT NULL CHECK (don_gia >= 0),
    thanh_tien NUMERIC(14, 2)
        GENERATED ALWAYS AS (so_luong * don_gia) STORED
);
~~~

Here the DB computes `thanh_tien` from the two source columns via the generated column mechanism; `DEFAULT 0` only fills an initial constant and does not maintain the formula when data changes.

### Exercise 6: Choose types for each attribute

Choose appropriate PostgreSQL types for these columns: `ma_buu_chinh` (has leading zeros), `so_tien` (requires exact two decimal places per business rules), `thoi_diem_gui` (a point on the timeline), `da_xu_ly` (true/false), `tai_lieu` (PDF bytes).

**Suggested answer:** `VARCHAR` for postal codes, `NUMERIC(p,2)` for monetary amounts, `TIMESTAMPTZ` for timestamps, `BOOLEAN` for status flags, and `BYTEA` for PDF binary content. Add `NOT NULL`, `DEFAULT`, and `CHECK` according to specific business rules.

## 13. Takeaways for reading and designing a column declaration

When encountering a declaration like:

~~~sql
so_luong INTEGER NOT NULL DEFAULT 1 CHECK (so_luong > 0)
~~~

read it in four layers of meaning: the **column name** is `so_luong`; the **data type** is integer `INTEGER`; a **value is required** due to `NOT NULL`; if inserted while **omitting the column**, it takes the default `1`, and every stored value must be **greater than 0** due to `CHECK`. These are distinct mechanisms working together to protect one attribute.

Good column declaration starts from the meaning of the data: number or code; point in time or calendar date; potentially unknown or required; whether a default value is genuinely valid; whether the value should be generated once or recomputed from other columns. From those decisions, choices around `CREATE TABLE`, data types, `NOT NULL`, `DEFAULT`, constraints, and migrations become well-grounded and consistent.
