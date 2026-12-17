# Domains and Relation Schemas

When designing a sales database, we may know that an order consists of an **order ID**, **customer ID**, **creation date**, **total amount**, and **status**. However, simply naming columns is not enough: can the order ID be negative? Can the total amount contain text? Which values is the status allowed to take? How do these columns form a shared structure for orders?

In the **relational model**, two concepts address the foundation of those questions:

- **Domain:** the set of valid values an attribute can take.
- **Relation schema:** the structural description of a relation, comprising the relation name, attributes and their corresponding domains, along with defined constraints.

This lesson belongs to the **Relational Model** chapter in the **DATABASE_FUNDAMENTALS** module. It serves as the foundation for learning how to organize tables, define keys and integrity constraints, normalize data, write SQL, use indexes, and evaluate relational or non-relational data storage options.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain domain, attribute, tuple, relation, and relation schema using basic terminology and notation.
2. Distinguish a domain from a **data type**, the set of **currently appearing** values, primary keys, and foreign keys.
3. Distinguish a relation schema from a **relation instance** (data at a point in time) and from a database schema comprising multiple relations.
4. Correctly identify constraint types: domain constraints, row-level constraints, key uniqueness, or inter-table references.
5. Translate a conceptual schema into PostgreSQL statements with appropriate data types, custom domains, and constraints.

## 2. Reviewing the Components of the Relational Model

In the relational model, data is represented as **relations**. When implemented in a relational database management system (RDBMS), a relation is typically presented as a **table**.

| Concept | Meaning | Illustration |
|---|---|---|
| **Relation** | A set of tuples satisfying a schema. | The `DON_HANG` relation. |
| **Attribute** | The name of a characteristic stored for each tuple. | `MaDon`, `TongTien`, `TrangThai`. |
| **Domain** | The set of valid values for an attribute. | `TongTien` is a non-negative monetary amount. |
| **Tuple** | A logical record assigning values to attributes. | An order with ID `5001`. |
| **Relation schema** | Definition of the relation name, attributes, domains, and constraints. | `DON_HANG(MaDon, MaKH, NgayTao, TongTien, TrangThai)`. |
| **Relation instance** | Tuples currently existing at a point in time, conforming to the schema. | The set of orders currently stored today. |

Two easily confused terms are **schema** and **instance**. The schema answers *"what form must each record take?"*; the instance answers *"which records currently exist?"*. Adding an order changes the instance, though it typically does not change the schema.

At the theoretical level, a relation is a **set**, so there are no two identical tuples, and tuple order or attribute order carries no logical meaning. Practical SQL has some differences: tables or query results can contain duplicate rows if no constraint is set, and `SELECT` results have no guaranteed order without `ORDER BY`.

## 3. What Is a Domain?

The **domain** of an attribute is the set of values considered valid according to the meaning and rules of that attribute. The notation `D(A)` or `Dom(A)` is commonly used to denote the domain of attribute `A`.

Example for an ordering system:

| Attribute | Intended domain | Valid value | Invalid value |
|---|---|---|---|
| `MaDon` | Positive integer within the allowed identifier range. | `5001` | `-3`, `"don-moi"` |
| `MaKH` | Positive integer identifying a customer. | `101` | `0` |
| `TongTien` | Non-negative decimal number with unit and precision conventions. | `349000.00` | `-100.00`, `"ba trăm"` |
| `TrangThai` | One of `MOI`, `DA_THANH_TOAN`, `HUY`. | `MOI` | `"BAT_KY"` |
| `NgayTao` | Valid timestamp in the chosen time system. | `2026-12-01 09:30:00+07` | `"ngày hôm qua"` when the field requires a timestamp |

Importantly, a domain does not just describe **representation format**; it also reflects **business rules**. The `INTEGER` type allows negative numbers, yet the domain of `MaKH` may only allow positive numbers. The `VARCHAR` type allows many character strings, yet the `TrangThai` domain consists only of three recognized values.

### 3.1. Describing a Domain Using Set Notation

With the set of integers \(\mathbb{Z}\):

\[
D_{\text{MaKH}}=\{n\in\mathbb{Z}\mid n>0\}
\]

The total amount domain can be specified as non-negative monetary values representable with up to two decimal places and within a storage limit:

\[
D_{\text{TongTien}}=\{x\mid x\geq 0,\ x\text{ has at most 2 decimal digits and fits the chosen type}\}
\]

For status:

\[
D_{\text{TrangThai}}=
\{\text{MOI},\ \text{DA\_THANH\_TOAN},\ \text{HUY}\}
\]

These domains are only **conceptual specifications**. During implementation, concrete data types must be chosen—such as `BIGINT`, `NUMERIC(14,2)`, or `VARCHAR(15)`—along with check conditions. Using `NUMERIC(14,2)` to represent monetary amounts with two decimal places does not replace the rule specifying the **currency unit**; a multi-currency system needs a currency code field and corresponding calculation rules.

### 3.2. How Does a Domain Differ from a Data Type?

A **data type** specifies the representation and basic operations supported by the DBMS, such as integer, decimal, text, date/time, or Boolean. A **domain** is the set of values allowed for **the role of an attribute**. A domain can use a data type as its base and narrow it down with constraints.

For example:

- `BIGINT` allows negative numbers, zero, and positive numbers within the type's range; the `MaKH` domain allows only positive numbers.
- `NUMERIC(14,2)` can store negative values; the `TongTien` domain adds the condition `>= 0`.
- `VARCHAR(15)` can store many strings; the `TrangThai` domain restricts them to the valid status set.

Two attributes can share the same data type yet belong to **different business domains**. For example, `MaKH` and `MaDon` are both positive integers but represent two distinct identifier types; they should not automatically be treated as interchangeable values. Conversely, two attributes that truly share the same meaning, such as `DON_HANG.MaKH` and `KHACH_HANG.MaKH`, need compatible definitions so they can be linked.

### 3.3. A Domain Differs from the Set of Currently Existing Values

Suppose the valid status domain is `{MOI, DA_THANH_TOAN, HUY}` but the system currently has no canceled orders. Then:

- The **domain** of `TrangThai` still contains `HUY`.
- The **set of currently appearing values** in the data might only be `{MOI, DA_THANH_TOAN}`.

Never infer the valid domain merely by looking at a few sample data rows. Rare values, values that have not yet occurred, or values added in the future may be missed.

## 4. Relation Schema

A relation schema describes the **relation name** and the set of **named, domain-typed attributes**. Common notation:

\[
R(A_1, A_2, \ldots, A_n)
\]

To display domains as well, it can be annotated as:

\[
R(A_1:D_1,\ A_2:D_2,\ldots,A_n:D_n)
\]

Where:

- `R` is the relation name.
- `A_i` is the name of the `i`-th attribute; attribute names within the same relation must be distinct.
- `D_i` is the domain of `A_i`.
- `n` is the **degree/arity** of the relation, i.e., the number of attributes.

Example of an order management schema:

~~~text
KHACH_HANG(
    MaKH:       D_MaKH,
    HoTen:      D_HoTen,
    Email:      D_Email
)

DON_HANG(
    MaDon:      D_MaDon,
    MaKH:       D_MaKH,
    NgayTao:    D_NgayTao,
    TongTien:   D_TongTien,
    TrangThai:  D_TrangThai
)
~~~

The `KHACH_HANG` schema has **3 attributes**; `DON_HANG` has **5 attributes**. The notation above is a **logical model**, not yet SQL syntax for creating tables.

When describing it more completely, we also record **constraints**: `KHACH_HANG.MaKH` is the primary key; `DON_HANG.MaDon` is the primary key; `DON_HANG.MaKH` is a foreign key referencing `KHACH_HANG.MaKH`. These are rules on a relation or across relations, going beyond specifying domains for individual attributes.

### 4.1. Relation Instance

The notation `r(R)` represents an **instance** of schema `R`: the set of tuples existing at a point in time.

Example instance of `KHACH_HANG`:

| MaKH | HoTen | Email |
|---:|---|---|
| 101 | Nguyễn An | an@example.test |
| 102 | Trần Bình | binh@example.test |

Example instance of `DON_HANG`:

| MaDon | MaKH | NgayTao | TongTien | TrangThai |
|---:|---:|---|---:|---|
| 5001 | 101 | 2026-12-01 09:30:00+07 | 349000.00 | MOI |
| 5002 | 102 | 2026-12-01 11:15:00+07 | 120000.00 | DA_THANH_TOAN |
| 5003 | 101 | 2026-12-02 08:00:00+07 | 75000.00 | HUY |

At the illustrated time, the **cardinality** of the `KHACH_HANG` instance is **2 tuples**, and of `DON_HANG` is **3 tuples**. The degree of each relation remains 3 and 5, respectively. Adding a valid order increases the cardinality of `DON_HANG`, while **the degree and schema remain unchanged**.

### 4.2. Formal Definition of a Relation Instance

Given a schema with attributes `A1, A2, ..., An` and corresponding domains `D1, D2, ..., Dn`, each valid tuple takes one value from each domain. If we fix an attribute ordering to write tuples, we have:

\[
r(R)\ \subseteq\ D_1\times D_2\times\cdots\times D_n
\]

The `×` symbol denotes the **Cartesian product**: the set of all possible value combinations drawn from the domains. A relation instance contains only **a subset** of those combinations, since most combinations do not actually exist or do not satisfy additional constraints.

As a simplified example, let:

\[
D_{\text{TrangThai}}=\{\text{MOI},\text{HUY}\},\quad
D_{\text{UuTien}}=\{1,2\}
\]

The Cartesian product has four pairs:

\[
\{(\text{MOI},1),(\text{MOI},2),(\text{HUY},1),(\text{HUY},2)\}
\]

A relation at the current time might only contain `(MOI, 1)` and `(HUY, 2)`. In the relational model, each tuple is best understood as a **mapping from attribute names to values**; the ordered-pair or sequence form here is merely a representational convention.

Note: the condition `r(R) ⊆ D1 × ... × Dn` checks only **domain validity**; it does not yet address key uniqueness or foreign key relationships. Those rules further restrict the set of permitted instances.

### 4.3. Relation Schema vs. Database Schema

A **relation schema** describes *one* relation, e.g., `DON_HANG(...)`. A **relational database schema** brings together *multiple* relation schemas along with the constraints among them:

~~~text
SCHEMA_BAN_HANG = {
    KHACH_HANG(MaKH, HoTen, Email),
    DON_HANG(MaDon, MaKH, NgayTao, TongTien, TrangThai)
}

Related constraints:
    KHACH_HANG.MaKH      is primary key
    DON_HANG.MaDon       is primary key
    DON_HANG.MaKH        references KHACH_HANG.MaKH
~~~

Conceptual diagram:

~~~mermaid
erDiagram
    KHACH_HANG ||--o{ DON_HANG : "has orders"
    KHACH_HANG {
        bigint MaKH PK
        varchar HoTen
        varchar Email
    }
    DON_HANG {
        bigint MaDon PK
        bigint MaKH FK
        timestamptz NgayTao
        numeric TongTien
        varchar TrangThai
    }
~~~

Table names, column names, and referential relationships belong to the **logical structure**. Selecting data files, storage pages, B-tree indexes, or partitioning strategies pertains more to the **physical structure**; they do not replace designing domains and the logical schema.

## 5. Domain Constraints and Other Integrity Constraints

A proper design must distinguish restrictions **on a single value** from restrictions **on a record, a set of records, or multiple relations**.

| Constraint type | Example | Scope to check |
|---|---|---|
| **Domain / type** | `TongTien >= 0`; `TrangThai` only accepts `MOI`, `DA_THANH_TOAN`, `HUY`. | Value of one attribute. |
| **Non-null** | `DON_HANG.MaKH` must have a value. | One attribute per row; in SQL, use `NOT NULL`. |
| **Row/tuple constraint** | `NgayThanhToan` must be present if status is paid. | Relationship between multiple attributes in a single row. |
| **Key / uniqueness** | No two orders may share the same `MaDon`. | Multiple rows of the same relation. |
| **Referential integrity** | Every `DON_HANG.MaKH` must point to a real customer. | Relationship between two tables via foreign key. |
| **Cross-table business rules** | Order total must match the sum of detail lines after applying pricing rules. | Multiple records, potentially across multiple tables and points in time. |

**Sharing a domain does not imply a foreign key.** Two columns both of type `BIGINT` and both positive can still contain unrelated identifiers. Only declaring a foreign key or equivalent checking mechanism enforces the referential rule at the DBMS layer.

**Valid domains also do not automatically enforce state transition rules.** Even if both `MOI` and `DA_THANH_TOAN` belong to the domain, transitioning `DA_THANH_TOAN → MOI` may still need to be forbidden by business rules. Rules governing **transitions over time** require additional logic and appropriate transaction control.

## 6. Implementing Domains and Schemas in SQL

SQL is a declarative language commonly used to turn a relational design into structures managed by an RDBMS. Some DBMSs provide `CREATE DOMAIN` to define reusable domains; others may use data types combined with `CHECK` or equivalent features. The examples below use **PostgreSQL**.

### 6.1. Creating Reusable Domains Across Multiple Attributes

~~~sql
CREATE DOMAIN ma_khach_hop_le AS BIGINT
    CONSTRAINT ma_khach_duong CHECK (VALUE > 0);

CREATE DOMAIN so_tien_khong_am AS NUMERIC(14, 2)
    CONSTRAINT so_tien_hop_le CHECK (VALUE >= 0);

CREATE DOMAIN trang_thai_don AS VARCHAR(15)
    CONSTRAINT trang_thai_hop_le
    CHECK (VALUE IN ('MOI', 'DA_THANH_TOAN', 'HUY'));
~~~

In PostgreSQL, `VALUE` inside a `CREATE DOMAIN ... CHECK` expression represents the value being checked. A domain has a **base data type** and **validity rules**. The definitions above are illustrative only and do not automatically cover all business requirements such as currency codes, state transitions, or verifying that an email address actually exists.

### 6.2. Creating Tables from the Relation Schema

~~~sql
CREATE TABLE khach_hang (
    ma_kh   ma_khach_hop_le PRIMARY KEY,
    ho_ten  VARCHAR(100) NOT NULL
            CHECK (BTRIM(ho_ten) <> ''),
    email   VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE don_hang (
    ma_don     BIGINT PRIMARY KEY CHECK (ma_don > 0),
    ma_kh      ma_khach_hop_le NOT NULL,
    ngay_tao   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    tong_tien  so_tien_khong_am NOT NULL,
    trang_thai trang_thai_don NOT NULL DEFAULT 'MOI',
    CONSTRAINT fk_don_hang_khach
        FOREIGN KEY (ma_kh) REFERENCES khach_hang(ma_kh)
);
~~~

How to read the `don_hang` table:

- `ma_don`: large positive integer, **unique** thanks to `PRIMARY KEY`.
- `ma_kh`: valid according to the customer domain, required, and must reference an existing customer.
- `ngay_tao`: timezone-aware timestamp type in PostgreSQL; defaults to write time if omitted, does not allow `NULL`.
- `tong_tien`: non-negative decimal within the chosen type's precision and range.
- `trang_thai`: one of the three status codes; defaults to `MOI` if omitted on insert.

`CHECK (BTRIM(ho_ten) <> '')` merely illustrates rejecting empty or standard space-only strings; `UNIQUE(email)` ensures uniqueness of the email string per DBMS comparison rules and does **not** prove the email address can receive mail. Those are two different kinds of rules.

> **Note on `NULL`:** `CHECK` expressions in SQL generally accept **TRUE or UNKNOWN**, so `VALUE > 0` by itself does not block `NULL`. This lesson uses `PRIMARY KEY` or `NOT NULL` on required columns to state the requirement explicitly. `NULL` in SQL is a marker indicating a missing, unknown, or inapplicable value depending on context, and must not be understood as a regular value in a mathematical domain.

### 6.3. Inserting Valid Data

~~~sql
INSERT INTO khach_hang (ma_kh, ho_ten, email)
VALUES
    (101, 'Nguyen An', 'an@example.test'),
    (102, 'Tran Binh', 'binh@example.test');

INSERT INTO don_hang (ma_don, ma_kh, ngay_tao, tong_tien, trang_thai)
VALUES
    (5001, 101, '2026-12-01 09:30:00+07', 349000.00, 'MOI'),
    (5002, 102, '2026-12-01 11:15:00+07', 120000.00, 'DA_THANH_TOAN');
~~~

The two rows of `don_hang` form a valid instance at this moment. The database can grow to millions of rows while still using the same schema.

### 6.4. Data Violating Domains and Constraints

The statements below are **standalone error examples**; if testing them, run each statement individually and observe the message. Do not run them as part of a successful data load step.

**Example 1 – Amount domain violation:**

~~~sql
INSERT INTO don_hang (ma_don, ma_kh, tong_tien)
VALUES (5003, 101, -50.00);
~~~

The value `-50.00` belongs to the base numeric type, but **does not belong to the `so_tien_khong_am` domain**, so it is rejected by `CHECK (VALUE >= 0)`.

**Example 2 – Status domain violation:**

~~~sql
INSERT INTO don_hang (ma_don, ma_kh, tong_tien, trang_thai)
VALUES (5004, 101, 20000.00, 'CHO_XU_LY');
~~~

The string `CHO_XU_LY` has a matching text type, yet **does not belong to the defined status domain**.

**Example 3 – Referential integrity violation:**

~~~sql
INSERT INTO don_hang (ma_don, ma_kh, tong_tien)
VALUES (5005, 999, 20000.00);
~~~

The value `999` is a positive integer, so it is **domain-valid** for `ma_kh`. However, if customer `999` does not exist, the statement violates the **foreign key**. This illustrates that domain checking and referential checking perform two different tasks.

**Example 4 – Primary key violation:**

~~~sql
INSERT INTO don_hang (ma_don, ma_kh, tong_tien)
VALUES (5001, 101, 10000.00);
~~~

Order ID `5001` is valid in type and positivity, but already exists, so it is rejected for **duplicate primary key**.

### 6.5. Querying Against the Defined Structure

~~~sql
SELECT d.ma_don, k.ho_ten, d.tong_tien, d.trang_thai
FROM don_hang AS d
JOIN khach_hang AS k ON k.ma_kh = d.ma_kh
WHERE d.tong_tien >= 100000.00
  AND d.trang_thai = 'MOI'
ORDER BY d.ngay_tao DESC;
~~~

The query leverages **attribute names**, **comparable domains**, and the **foreign key relationship**. Only using `ORDER BY` establishes an order for the returned result; a logical relation has no inherent record order.

## 7. Design Considerations for Domains

### 7.1. Do Not Choose Domains That Are Too Broad or Too Narrow

If `TrangThai` is an unconstrained string without checks, values like `MOI`, `moi`, and `NEW` can get mixed up and break reports. Conversely, hardcoding a status list when business rules change rapidly means every added status may require modifying the schema or application code.

Solutions depend on the situation:

- **Small, stable** status list: `CHECK` or an enum type may fit.
- **Frequently administered** value list: a lookup/reference table with a foreign key allows more structured management of status codes and descriptive metadata.
- Values needing **contextual** semantics: combine domain checks with row constraints, transaction controls, or application logic.

### 7.2. Specify Units, Precision, and Representation

A schema with `TongTien NUMERIC(14,2)` still does not specify the currency unit. In a multi-currency system, you need `MaTienTe` and a rule prohibiting direct addition of two amounts in different currencies.

For time, clearly specify whether the column represents an **absolute instant** or **local date/time**, along with timezone handling. For postal codes or phone numbers, **strings** are generally preferable to integers because leading zeros and characters like `+` can matter.

Fixed-precision decimal types may round inputs exceeding the number of fractional digits. If business rules require **rejecting** data with incorrect precision rather than rounding, design an appropriate input validation step before casting.

### 7.3. Decide How to Represent Missing Values

In the classical relational model, tuples are described using values from defined domains. In SQL, `NULL` introduces special cases: comparisons with `NULL` usually yield **UNKNOWN**, not TRUE or FALSE. Example:

~~~sql
-- Hypothetical example only, for an email column that allows NULL:
SELECT *
FROM khach_hang
WHERE email IS NULL;
~~~

In the schema from Section 6, `email` is `NOT NULL`, so this illustrative query would find no rows. If a design allows missing data, use `IS NULL` / `IS NOT NULL` rather than `= NULL`, and clearly define the meaning of `NULL` for each attribute.

Avoid using sentinel values such as `-1`, `0`, or `"UNKNOWN"` just to dodge `NULL` if those values could be confused with valid data. This decision must remain consistent across the DBMS, input UI, and reporting.

### 7.4. Single-Valued Attributes and Atomicity

In the introductory relational model, each cell represents **one value of the attribute from the defined domain**. For instance, do not store multiple product IDs as `"11,14,20"` in a single `MaSanPham` cell and expect the DBMS to understand them as three distinct foreign references. If an order has multiple products, a `CHI_TIET_DON_HANG(MaDon, MaSanPham, SoLuong)` table usually enables proper keys, foreign keys, and queries.

The concept of "atomic" depends on **intended usage**: a full address can be a single text value for printing mailing labels, but if you need to filter by province, district, or postal code, it may need to be split into separate attributes. This lays the groundwork for studying normalization and proper schema design.

## 8. Schema Changes and Impact on Data

A schema can evolve with business requirements—for example, adding a currency code attribute, expanding the order status set, or changing an attribute's domain. During design or migration, distinguish:

| Change | Impacts schema? | What to check |
|---|---|---|
| Adding a valid order | No | New data satisfies domains, keys, and references. |
| Adding column `MaTienTe` | Yes | Type, default value, `NULL` for existing data, and applications reading/writing. |
| Adding status `HOAN_TIEN` to allowed set | Possibly yes | `CHECK`/domain constraints or lookup tables, business logic, and reports. |
| Changing `TongTien` from text to numeric | Yes | Whether legacy data is convertible, units, decimal separators, rounding, and error cases. |
| Creating an index on `NgayTao` | Usually does not change logical relation schema | Read/write cost, storage, query plans, and index build time. |

Changing a domain or type can render existing records invalid. Before applying changes, measure affected records, determine a remediation plan, verify application compatibility, and prepare a rollback strategy if the migration fails.

## 9. Common Conceptual Mistakes

| Misconception | Correct understanding |
|---|---|
| "Both columns are `INTEGER`, so they have the same meaning." | Having the same data type does not prove the business domain or role is the same. |
| "A positive `MaKH` column definitely points to an existing customer." | Positivity checks only the domain; a foreign key is needed to check references. |
| "`TrangThai` has no `HUY` yet, so `HUY` is not in the domain." | The domain is the permitted set, independent of the values currently appearing. |
| "A relation with 5 attributes and 20 rows has degree 20." | **Degree = 5**, **cardinality = 20** at the point in time under consideration. |
| "Inserting a row changes the schema." | Inserting a row changes the **instance**; changing attributes/types/constraints changes the schema. |
| "`CHECK (x > 0)` automatically rejects `NULL`." | In SQL, `CHECK` accepts UNKNOWN; `NOT NULL` is needed if a value is required. |
| "SQL results always preserve the order in which rows were inserted." | Without `ORDER BY`, result order is not guaranteed. |

## 10. Practice and Self-Assessment

### Exercise 1. Identifying Domains

Given the relation:

~~~text
NHAN_VIEN(MaNV, HoTen, NgayVaoLam, LuongCoBan, TrangThai)
~~~

Propose domains for `MaNV`, `LuongCoBan`, and `TrangThai`. Distinguish which rules are domain rules and which rule requires `MaNV` to have no duplicates.

**Hint:** `MaNV` could be a character code following a convention or a positive integer; `LuongCoBan` is a non-negative monetary amount in an agreed currency unit; `TrangThai` belongs to a business-defined set of status codes. **Non-duplication of employee IDs** is a key/uniqueness constraint, not merely a domain constraint.

### Exercise 2. Degree and Cardinality

The relation `DON_HANG(MaDon, MaKH, NgayTao, TongTien, TrangThai)` currently has 2,000 records. After inserting 50 valid rows, do the schema and degree change? What is the cardinality?

**Answer:** Degree remains **5**; the schema is unchanged; assuming no deletions or concurrent modifications, cardinality is **2,050**.

### Exercise 3. Identifying Violation Types

With the constraints from Section 6, identify what each scenario violates:

1. Inserting an order with `tong_tien = -100`.
2. Inserting an order with `ma_kh = 999` even though customer 999 does not exist.
3. Inserting an order with `ma_don = 5001` when that ID already exists.
4. Inserting an order with `trang_thai = 'CHUA_RO'`.

**Answer:** Respectively: **amount domain**, **foreign key**, **primary key**, and **status domain**.

### Exercise 4. Distinguishing Domain, Schema, and Instance

Suppose `KHACH_HANG.Email` currently holds three distinct addresses. Then a new address is inserted. Indicate:

- Does the domain of `Email` necessarily change?
- Does the `KHACH_HANG` schema change?
- What definitely changes if the insert succeeds?

**Answer:** The domain does not necessarily change, and the schema does not change; the relation instance changes due to the new tuple. The set of currently appearing values also changes if that email did not already exist.

### Exercise 5. Practical Design

An application stores `OrderID`, `CustomerID`, `Quantity`, and `UnitPrice`. List the domains and at least two constraints beyond domain scope. Then explain why you should not choose `FLOAT` for unit price merely for convenience when entering monetary amounts.

**Hint:** Order ID/customer ID have valid identifier sets, quantity is a positive integer, unit price is a non-negative decimal with a clear unit; primary key and foreign key are two non-domain constraints. For currency, an exact decimal type like `NUMERIC(p,s)` is generally preferable to binary floating-point numbers because financial calculations require consistent rounding and representation rules.

## 11. Key Takeaways

1. A **domain** describes the valid values for an attribute; a domain can be narrower than the underlying data type and differs from the set of currently existing values.
2. A **relation schema** specifies the relation name, attributes, and corresponding domains; a **relation instance** is the set of tuples currently conforming to the schema.
3. **Degree** is the number of attributes; **cardinality** is the number of tuples at a point in time.
4. **Domain, key, foreign key, and cross-attribute business constraints** solve different problems and must be combined to ensure integrity.
5. When translating a model to SQL, choose **data types**, **CHECK/domain**, **NOT NULL**, **PRIMARY KEY**, **UNIQUE**, and **FOREIGN KEY** based on real-world rules, while clearly defining how to handle `NULL` and future schema changes.
