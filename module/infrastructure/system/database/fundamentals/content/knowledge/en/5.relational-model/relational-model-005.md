# Atomicity of Values Relative to the Chosen Domain

In the relational model, data is organized into **relations** (typically implemented as tables), where each tuple (*tuple*, close to a row in SQL) holds values for **attributes** (close to columns). A fundamental principle is: **at the intersection of a tuple and an attribute, there must be a single value belonging to the domain specified for that attribute**.

That principle is often explained using the phrase **atomicity of values**. A common point of confusion is that "atomic" **does not mean the data cannot be split into characters, bytes, or smaller components in every situation**. A date can be split into year–month–day; a person's name consists of multiple words; a coordinate consists of latitude and longitude. The right question to ask is: **for the data domain and business operations under consideration, is that value treated as a single unit?**

This lesson belongs to the **Relational Model** section of database fundamentals. Properly understanding atomicity helps design tables, choose data types and constraints, write SQL, evaluate indexes, and normalize data. The examples use standard relational SQL; syntax and data type details may vary across database management systems (DBMS).

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain **domain**, **attribute**, and a single value inside a data tuple.
- Recognize multi-valued data stuffed into one column and repeating attribute groups that hinder storage, searching, or updating.
- Distinguish a single value consisting of meaningful components from a column storing **multiple values of the same kind**.
- Decide when to keep a value as a single unit and when to split it into another attribute or another relation table.
- Distinguish **value atomicity** in the relational model from **ACID transaction Atomicity**.

## 2. The Domain Decides What a Value Means

### 2.1. What Is a Domain?

A **domain** is the set of valid values an attribute can take, along with its interpretation and appropriate operations. In database design, a domain is not merely a declared data type name; it also carries **business semantics**.

For example, in a customer management system:

| Attribute | Intended data domain | Example single value | Important rule |
|---|---|---|---|
| `customer_id` | Customer identifier | `1001` | Each customer has a unique ID. |
| `full_name` | String representing full name | `Nguyễn Thị Minh Anh` | Used to display names per system rules. |
| `birth_date` | One calendar date | `2002-04-16` | Valid date; not a list of dates. |
| `email` | One email address | `minh@example.org` | Each cell represents one address, if the domain is defined that way. |
| `phone_number` | One phone number as text | `0901234567` | Preserves leading zero and international prefix if present. |

Choosing `VARCHAR` for `phone_number` only specifies storage type at the SQL level. If the business requirement is **one phone number per phone record**, the content `0901234567; 0912345678` does not fit the chosen domain, even though the DBMS can easily store that string.

Conversely, for a `notes` column whose domain is a **note paragraph**, the content `Call number A; if unavailable, call number B` is still **one text value** matching the intended meaning of the attribute. Decide based on data purpose, not by merely counting commas or semicolons.

### 2.2. How Does a Relation View Data?

A relation schema can be pictured as follows:

```text
CUSTOMERS(
    customer_id : CustomerId,
    full_name   : PersonName,
    birth_date  : CalendarDate
)
```

For each row, `customer_id` takes **one value from the `CustomerId` domain**, `full_name` takes **one value from the `PersonName` domain**, and `birth_date` takes **one value from the `CalendarDate` domain**.

In general notation, if attribute `A` is associated with domain `D`, then the value of `A` in every tuple must belong to `D`. The word "one" here refers to **the unit of data represented by the attribute**, not the memory size used to encode the value.

For instance, a DBMS may store a date as a number or another internal format; an application may read the year or month separately. That does not alter the fact that **a `DATE` value is still one date** according to the chosen domain.

### 2.3. "Atomic" Is Relative to Usage

Consider the date `2026-12-15`:

- If `birth_date` represents **one birth date**, the value `2026-12-15` is one meaningful unit. Programs can still extract the birth year for statistics.
- If a cell holds `2026-12-15, 2026-12-16` because it is used to store **two separate appointment dates**, those are two business values packed into one field.
- If a date is stored as `15/12/2026` in a text string, it can still represent a single date, yet the `DATE` type is usually much better for validity checking, comparisons, and date-interval math.

Therefore, two separate questions are:

1. **How many business values does the attribute represent?**
2. **Does the chosen data type match the meaning and operations of that value?**

A column containing just a single string does not automatically mean good design; a value with multiple components is not automatically wrong.

## 3. Connection to First Normal Form (1NF)

**First Normal Form (1NF)** is commonly introduced in introductory relational databases with the rule: **each cell contains a single value from the column's domain; avoid repeating groups and avoid stuffing a list of business values into one cell**.

In practice, this rule helps produce tables that are easy to query, update, and constrain.

### 3.1. Unsuitable Example: Multiple Phone Numbers in One Cell

Suppose the `customers` table is structured as:

| customer_id | full_name | phone_numbers |
|---|---|---|
| 1001 | Nguyễn Minh Anh | `0901234567, 0912345678` |
| 1002 | Trần Quốc Bảo | `0987654321` |

Problems arise because `phone_numbers` is **serving as a list of multiple phone numbers**, while business operations need to look up, change, and verify **each individual number**.

For instance, to find a customer by `0912345678`, an application might have to split strings or use fuzzy pattern matching:

```sql
-- Poor design example: may accidentally match wrong numbers or formats.
SELECT customer_id, full_name
FROM customers
WHERE phone_numbers LIKE '%0912345678%';
```

A `LIKE` string search can be slow, return wrong matches when delimiters are inconsistent, and struggle to use an index for exact phone lookup. Deleting one phone number also requires editing part of a string, risking accidental deletion or leftover delimiters.

**Terminology note:** at the storage-type level, a comma-separated string is still a single `VARCHAR` value. However, if the column is meant to represent **individual phone numbers**, that is multi-valued data mismatched with the domain semantics and relational design goals. Textbooks on 1NF commonly use this exact scenario to illustrate how **not** to structure operational data.

### 3.2. Another Awkward Approach: Repeating Columns `phone_1`, `phone_2`

| customer_id | full_name | phone_1 | phone_2 | phone_3 |
|---|---|---|---|---|
| 1001 | Nguyễn Minh Anh | `0901234567` | `0912345678` | *(empty)* |
| 1002 | Trần Quốc Bảo | `0987654321` | *(empty)* | *(empty)* |

Each cell here can hold **one** value, yet the design still runs into problems:

- Hardcodes a maximum number of phone numbers per customer.
- Adding a fourth phone number requires a schema change.
- Searching for a phone number requires checking multiple columns.
- Difficult to represent per-number attributes, such as `phone_type`, verification timestamp, or priority order.

Distinguish carefully: **the presence of `phone_1`, `phone_2` columns does not automatically prove a violation of the formal 1NF definition in every textbook**, because each column can still be single-valued. Nevertheless, this is a **semantically repeating group of attributes**, a strong signal that a child relation should be created if the item count varies per customer.

### 3.3. Relational Design: One Row per Phone Number

Split the data into two relations:

**`customers` — one row per customer**

| customer_id | full_name |
|---|---|
| 1001 | Nguyễn Minh Anh |
| 1002 | Trần Quốc Bảo |

**`customer_phones` — one row per customer phone number**

| customer_id | phone_number | phone_type |
|---|---|---|
| 1001 | 0901234567 | mobile |
| 1001 | 0912345678 | work |
| 1002 | 0987654321 | mobile |

Entity-relationship diagram:

```mermaid
erDiagram
    CUSTOMERS ||--o{ CUSTOMER_PHONES : "has"
    CUSTOMERS {
        bigint customer_id PK
        string full_name
    }
    CUSTOMER_PHONES {
        bigint customer_id PK,FK
        string phone_number PK
        string phone_type
    }
```

In this design:

- `customers.customer_id` is the **primary key** identifying a customer.
- `customer_phones.customer_id` is a **foreign key** linking each phone number to its customer.
- The pair `(customer_id, phone_number)` can be a **composite primary key** if business rules allow each number to appear only once per customer.
- A customer can have 0, 1, or many numbers; adding a phone number requires no extra columns.

**A row does not necessarily correspond to a person.** In the phone numbers table, each row corresponds to **an association between a customer and a phone number**. Deciding "what does each row represent" is a core step in relational modeling.

## 4. Turning the Design into SQL Tables and Queries

### 4.1. Declaring Tables, Domains, and Constraints

Illustrative SQL example:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    birth_date DATE
);

CREATE TABLE customer_phones (
    customer_id BIGINT NOT NULL,
    phone_number VARCHAR(20) NOT NULL,
    phone_type VARCHAR(20),

    PRIMARY KEY (customer_id, phone_number),
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

Analyzing each decision:

| Decision | Effect |
|---|---|
| `BIGINT` for `customer_id` | Integer identifier domain; primary key prevents two customers sharing an ID. |
| `VARCHAR(150)` for `full_name` | Stores name as one text value fitting current display needs. |
| `DATE` for `birth_date` | DBMS provides a date domain with type rules instead of handling dates manually as strings. |
| `VARCHAR(20)` for `phone_number` | Preserves leading zeros and `+` for international numbers; phone numbers are not quantities for arithmetic. |
| `PRIMARY KEY (customer_id, phone_number)` | Prevents repeating the same number for the same customer under the chosen rule. |
| `FOREIGN KEY (customer_id)` | Prevents creating phone records pointing to nonexistent customers, per DBMS foreign key checks. |

**A single value is not necessarily valid.** For example, `phone_number = 'abc'` is still a single string yet fails phone number requirements if the domain specifies only certain numeric formats. Beyond choosing types, the system must define **format validation rules, input normalization, and update permissions**. Regular expression syntax for checking phone numbers differs across DBMSs, so a non-portable `CHECK` pattern is omitted here.

`NOT NULL`, key constraints, and value validity rules serve different purposes. **Value atomicity does not replace integrity constraints**, nor do integrity constraints automatically make a multi-valued design easy to manage.

### 4.2. Recording Each Phone Number as a Row

```sql
INSERT INTO customers (customer_id, full_name, birth_date)
VALUES (1001, 'Nguyễn Minh Anh', DATE '2002-04-16');

INSERT INTO customer_phones (customer_id, phone_number, phone_type)
VALUES
    (1001, '0901234567', 'mobile'),
    (1001, '0912345678', 'work');
```

The literal syntax `DATE '2002-04-16'` is supported by many DBMSs; in production code, pass dates using **date-typed parameters** via the driver.

To look up a customer by an **exact phone number**:

```sql
SELECT c.customer_id, c.full_name, p.phone_number
FROM customers AS c
JOIN customer_phones AS p
    ON p.customer_id = c.customer_id
WHERE p.phone_number = :phone_number;
```

`:phone_number` represents a bound input parameter; placeholder syntax varies by library and DBMS. Use parameterized queries rather than directly concatenating user strings to reduce SQL injection risk.

If lookups by phone number are frequent, consider:

```sql
CREATE INDEX idx_customer_phones_phone
    ON customer_phones (phone_number);
```

This index serves queries filtering on `phone_number`. **Do not assume the composite primary key `(customer_id, phone_number)` is already optimal for queries filtering only on `phone_number`**, because index effectiveness depends on column order and the DBMS. Measure queries and inspect execution plans before adding extra indexes.

### 4.3. Updating and Deleting Specific Values

With the two-table structure, changing a phone type touches **one relevant row**:

```sql
UPDATE customer_phones
SET phone_type = 'mobile'
WHERE customer_id = 1001
  AND phone_number = '0912345678';
```

Deleting one number also requires no manual comma parsing:

```sql
DELETE FROM customer_phones
WHERE customer_id = 1001
  AND phone_number = '0901234567';
```

**The `WHERE` condition must be precise enough** for the intended scope. When deleting a specific customer's phone, filtering on `phone_number` alone could affect other customers if a number is shared and there is no system-wide uniqueness constraint.

Every `INSERT`, `UPDATE`, or `DELETE` statement also involves **transactions and concurrent access** when multiple users operate simultaneously. Single-value design clarifies access to individual items, yet **does not automatically resolve all write conflicts**.

## 5. When Is a Multi-Component Value Still Considered Atomic?

There is no rule saying "whenever you see two components, you must split into two columns." Base the decision on the **domain** and **usage**.

### 5.1. Full Names

Suppose a system only needs to print full names on invoices. `full_name = 'Nguyễn Thị Minh Anh'` can be a single value from the `PersonName` domain. Spaces between words do not turn a name into "multiple name values."

If the system needs to **search by given name**, **address users by salutation**, or format names appropriately across countries, the design may need separate attributes or a richer name structure.

However, never blindly split names on spaces, as naming conventions vary across languages and cultures. Splitting decisions must be confirmed with users against business rules.

### 5.2. Dates, Times, and Timestamps

`birth_date` usually represents **one calendar date**. Although year, month, or day can be extracted using DBMS functions, a `DATE` value is still considered one unit in the date domain.

For `created_at`, a timestamp is also one value. If the system needs time zones, absolute instants, and local display times, data types and conversion rules must be chosen carefully; **splitting into three columns for date, time, and timezone is not automatically a better normalization**.

### 5.3. Monetary Amounts and Currencies

A product price `250000` can be a single `NUMERIC` value when **the entire system uses VND only** and the currency unit is clearly defined.

If multiple currencies are supported, you typically need at least:

| amount | currency_code |
|---:|---|
| 250000.00 | VND |
| 12.50 | USD |

This pair of values together represents **one monetary amount in business terms**; using two columns `amount` and `currency_code` enables currency validation, filtering, and proper calculation. DBMSs with dedicated money or composite types may offer another representation. You cannot conclude one model is "more atomic" than another merely by counting columns.

### 5.4. Addresses and Coordinates

- `shipping_address_text` can be a single string if only needed to **print verbatim on shipping labels**.
- If filtering by province/city, postal code, or shipping zone is needed, a structured `province`, `postal_code`, `street_line` layout may fit better.
- A coordinate can be represented as **one spatial value** in the `POINT` domain of a DBMS supporting geospatial data, even though mathematically it has latitude and longitude components.
- Latitude and longitude can also be stored as two numeric columns when business needs and tooling require it, while ensuring they are used together as a consistent pair.

**The fact that a data type allows extracting internal components does not automatically invalidate atomicity of values in that domain.** What matters are the actual operations, constraints, and queries.

### 5.5. JSON, Arrays, and Composite Types

Some modern DBMSs allow columns containing **JSON**, **arrays**, or **composite types**. In those cases, separate two questions:

1. **At the type level:** a JSON value can be treated by the DBMS as **one value in a JSON domain**, even if its internal structure holds multiple properties or elements.
2. **At the business and modeling level:** if elements inside the JSON are multiple **entities with their own lifecycles, keys, constraints, and query requirements**, storing everything as one blob can be harder to manage than splitting into tables.

For instance, a `preferences_json` column storing UI settings that is always read and written as a single unit can make sense. By contrast, using a customer's `orders_json` column to pack many orders that need lookup, status updates, joins with payments, and foreign keys usually makes integrity hard to control.

In introductory 1NF teaching, the rule **"one single value per cell"** is commonly used to prevent repeating lists. At modern theoretical and implementation levels, **value atomicity depends on the domain and permitted operations**; therefore, do not claim unconditionally that "any JSON or array violates 1NF" without specifying the definition and usage being applied.

## 6. Two Different Problems: Splitting Components vs. Splitting Value Sets

The following examples help guide design decisions:

| Initial data | Problem type | How to evaluate |
|---|---|---|
| `full_name = 'Nguyễn Minh Anh'` | **One object with potentially interesting components** | Keep one column if display-only; consider extra attributes if individual parts must be processed. |
| `birth_date = 2002-04-16` | **One date with calendar components** | Typically use `DATE`; no need for three columns (year, month, day) just for 1NF. |
| `phones = '090...;091...'` | **Two values of the same kind in one cell** | Split into multiple rows in `customer_phones` when each number has its own meaning/lifecycle. |
| `skill_1`, `skill_2`, `skill_3` | **Ordered repeating column group** | Use an `employee_skills` table if each employee has a variable number of skills. |
| `location = POINT(10.8, 106.6)` | **One structured spatial domain value** | Can keep `POINT` type if supported by DBMS and queries. |
| `tags = ['sql','database']` | **A set of tags attached to a record** | Consider a junction table if tag constraints, search, counting, and separate lifecycle management are needed. |

A helpful litmus test: ask **"tomorrow, will users need to add, delete, edit, look up, or validate each element of this set as an independent unit?"** If yes, that is a strong sign to separate elements into **individual rows** with appropriate keys and constraints.

Conversely, **decomposing a single value** like a date into year–month–day merely because it has multiple parts can increase complexity and create opportunities to store invalid dates.

## 7. Connections to Keys, Normalization, SQL, and Integrity

### 7.1. Single-Valued Design Clarifies Keys

In `customer_phones`, each row represents one phone number linked to one customer. This decision enables the composite key `(customer_id, phone_number)`, establishes a one-to-many relationship per customer, and allows declaring a foreign key back to `customers`.

If all numbers are merged into one string, the DBMS cannot easily use key constraints to prevent the same phone number from appearing twice in one customer's list; the application would have to parse and compare strings manually.

**Atomicity is a prerequisite for identifying the right data unit to constrain**, though by itself it is not enough to define keys, relationships, or business integrity.

### 7.2. 1NF Does Not Mean Normalization Is Complete

A table with **one value per cell** can still contain data redundancy. Consider a course registration table:

| student_id | section_id | student_name | section_title |
|---|---|---|---|
| 101 | CSDL01 | Nguyễn Minh Anh | Cơ sở dữ liệu |
| 101 | CTDL01 | Nguyễn Minh Anh | Cấu trúc dữ liệu |
| 102 | CSDL01 | Trần Quốc Bảo | Cơ sở dữ liệu |

Each cell here is a single value. Yet student names and course titles are **repeated** across multiple enrollments. Updating a student's name or class title may require updating multiple rows.

This is a question of **functional dependencies**, keys, and higher normal forms such as **2NF and 3NF**; it cannot be fixed merely by checking whether a cell contains a comma.

Data can be decomposed into:

- `students(student_id, student_name)`
- `sections(section_id, section_title)`
- `enrollments(student_id, section_id, ...)`

Splitting tables must rest on **dependency and business rules**. For example, if a course section's title changes by semester, corresponding history must be modeled; do not infer splits solely from column names.

### 7.3. Single Values Benefit Querying and Indexing

When `phone_number` is managed as one value in its own row, `WHERE phone_number = :value` clearly targets the entity being sought. The DBMS can build an appropriate index and use statistics to choose an execution plan.

When multiple numbers are packed into one string, applications tend to rely on substring searches, query-time string splitting, or table scans; filtering, counting, and updating individual numbers become hard to control. However, **this does not mean every composite value makes queries slow**: DBMSs can support specialized indexes for JSON, arrays, or spatial data. Performance must be verified against actual query patterns and technology.

### 7.4. Single-Valued Does Not Mean Atomic Transaction

Two concepts share the word "atomicity" yet answer two completely different questions:

| Aspect | Value **atomicity** | ACID transaction **Atomicity** |
|---|---|---|
| Focus | How many values from its domain does an attribute hold? | Are multiple update operations committed as a single unit? |
| Level | Data model, attributes, domains, records | Transactions consisting of read/write statements coordinated by the DBMS |
| Example | Each `customer_phones` row stores one phone number | Creating an order and deducting inventory either both succeed or both roll back |
| Primary mechanism | Schema design, data types, keys, and constraints | `BEGIN`, `COMMIT`, `ROLLBACK`, and DBMS transaction machinery |

A table with perfectly atomic single values can still end up wrong when two concurrent transactions update without proper control. Conversely, a successful ACID transaction can still write a **poor data design**, such as a cell containing a hard-to-query list of phone numbers. These two concerns must be addressed at different layers.

## 8. Process for Determining Atomicity in Practical Design

When evaluating an attribute, follow these six steps:

1. **State the attribute's meaning clearly:** "`phone_number` is one number belonging to a customer" differs from "`contact_note` is a contact instruction paragraph."
2. **Define the domain and valid values:** SQL type, range, format, missing-value handling, uniqueness rules if needed.
3. **Determine item multiplicity:** can one object have 0, 1, or many elements of this data kind?
4. **Ask about common operations:** is it necessary to search, modify, count, sort, verify, or assign permissions separately per element?
5. **Choose the appropriate storage unit:** one single-value column, multiple columns with distinct meanings, a multi-row child table, or a composite data type with proper support.
6. **Test real rules and queries:** can you add an item, delete the right item, prevent duplicates, index it, and update data without losing other information?

### Applied Example: Orders with Multiple Products

Suppose an orders table stores:

| order_id | product_ids |
|---|---|
| D001 | `SP01,SP05,SP10` |

Each code in the list represents **a separate product**. If quantity, unit price at sale time, discount, or return status per product is needed, that data would have to be stuffed into strings in ways that make integrity hard to enforce.

A more suitable design could be:

```text
orders(order_id, customer_id, created_at, ...)
order_items(order_id, line_no, product_id, quantity, unit_price_at_sale, ...)
```

Each `order_items` row is **one line item of the order** with key `(order_id, line_no)`. A product can appear across many orders, and if business rules allow, multiple lines of the same product can appear within one order with distinct properties. This design also preserves price at the time of sale rather than letting old orders change when current product prices change.

Enforce foreign keys, `quantity > 0`, and other validity rules via DBMS mechanisms where appropriate, and use transactions to protect multiple changes that must succeed together.

## 9. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Atomic means physically indivisible." | A value may have multiple bytes, words, or internal parts; what matters is **the domain and business operations**. |
| "A comma in a cell definitely violates 1NF." | Commas in notes or names are part of a string; problems arise when a cell represents **a set of separate values** needing management. |
| "Every person's name must be split into first and last name for 1NF." | `full_name` can still be a single value in a full-name domain; split only when business needs require it and reliable rules exist. |
| "Adding a `phone_2` column cleanly solves phone lists." | Each cell is single-valued, yet repeating columns are inflexible; a child relation usually fits better. |
| "A JSON column always violates 1NF." | Distinguish **a JSON value** per domain from **multiple business entities** inside it; evaluate based on goals and the definition used. |
| "A table in 1NF has no redundancy left." | 1NF is just the first step; functional dependencies and higher normal forms address many other forms of redundancy. |
| "Atomicity means `ROLLBACK` on statement error." | That is **ACID transaction atomicity**, distinct from atomicity of **attribute values**. |

## 10. Self-Check Exercises

**Scenario 1 — Multiple skills:** An `employees` table has a `skills` column storing `Java,SQL,Python`. The system needs to find employees who know SQL and attach proficiency level and assessment date to each skill. Should you keep that column or create another structure?

**Hint:** `skills` is a list of multiple skills with their own metadata; you can create `skills` and `employee_skills` with keys, relationships, and proficiency/assessment date attributes. Do not rely on `LIKE '%SQL%'` string searches to identify skills.

**Scenario 2 — Birth date:** Someone proposes replacing `birth_date DATE` with `birth_day`, `birth_month`, `birth_year`, arguing "a date has three components so it isn't atomic." Is that claim right?

**Hint:** No. `DATE` is a single value in the date domain; the DBMS can extract components when needed. Splitting columns should only be done if there is a specific business requirement and mechanisms ensuring valid dates.

**Scenario 3 — Address text:** An application initially prints shipping labels verbatim. Later the company wants to filter orders by province/city. What choice should be revisited?

**Hint:** The `address_text` domain fit the initial need, but the new query may require structured geographic attributes and validated data collection. Do not arbitrarily split free-form addresses on commas.

**Scenario 4 — Two identical phone numbers:** After splitting into `customer_phones` with key `(customer_id, phone_number)`, a customer adds an already existing number again. What happens?

**Hint:** The composite primary key prevents two rows with the same pair, provided data is normalized to one format. If `+84901234567` and `0901234567` are considered the same number, the system also needs proper normalization rules before storing or comparing.

**Scenario 5 — Order transaction:** An order has two product lines. Each `order_items` row already stores `quantity` and `unit_price_at_sale` as single values. If the application writes only the first line and then hits an error, does the design automatically guarantee a valid order?

**Hint:** No. A **transaction** or appropriate consistency workflow is required so all mandatory changes are recorded together or rolled back together. Column atomicity does not replace transaction atomicity.

**Scenario 6 — A configuration object:** Column `ui_preferences` stores JSON like `{"theme":"dark","density":"compact"}`. The application always loads and replaces the entire config as a single unit, never joining it with other tables. Is there enough evidence forcing a split into two tables?

**Hint:** Not yet. It can be treated as a single configuration value in a JSON domain. You should still evaluate validation, concurrent updates, indexing, and DBMS query capabilities; decide based on real needs, not merely from JSON braces.

## Summary

**Atomicity of values relative to the chosen domain** states that each attribute of a data tuple represents **one meaningful value within that attribute's domain**. A date, a full name, or a coordinate can be a valid single unit despite having internal components. Conversely, when a cell holds **a list of multiple business objects needing individual management**, the design should usually turn those objects into rows in an appropriate relation.

Understanding this principle helps select **attributes, data types, keys, constraints, queries, and indexes** suited to real needs. It lays the foundation for studying **First Normal Form**, higher normal forms, SQL, and transactions. Always start with the question: **"What does one value in this domain represent, and does the system need to operate on it as one unit or multiple independent units?"**
