# Simple, Composite, Multivalued, and Derived Attributes

When starting database design, we often receive business descriptions like: "Each learner has an ID, full name, address, multiple phone numbers, and age; each order has a total amount." If you treat every item in that sentence as **one column** in **one table**, the design quickly runs into trouble: addresses need filtering by city, phone numbers can exceed one, and age and order totals change with their source data.

In the **Entity–Relationship (ER)** model, an attribute describes a characteristic of an entity or a relationship. Classifying attributes helps answer key questions before writing SQL:

- Can the attribute be divided into sub-components with independent meaning?
- Does each entity have **one** or **many** values for this attribute?
- Is the value supplied/stored independently, or **computed from other data**?
- To protect correctness and query efficiently, how should the data translate into columns, tables, or expressions?

This lesson belongs to the **Entity Modeling** chapter of **DATABASE_FUNDAMENTALS**. It places attribute identification within the broader context of DBMSs, relational and non-relational models, table structure, keys, integrity constraints, normalization, SQL, transactions, concurrency, indexing, and data operations. Practical examples use **PostgreSQL**, though **ER concepts** do not depend solely on PostgreSQL.

## 1. Entities and Attributes: Distinguish Before Classifying

An **entity** is an object or occurrence identifiable within the business scope: learner, course, order, order line. An **entity type** describes a collection of entities of the same kind; each specific entity instance holds its own attribute values.

Example entity type **Learner**:

| Business Attribute | Illustrative Value |
| --- | --- |
| Learner ID | `1001` |
| Display name | `"An"` |
| Date of birth | `2003-10-20` |
| Contact address | No. 12, Ward X, Hanoi, postal code… |
| Contact phone numbers | `+84901234567` and `+84987654321` |
| Age at inquiry date | Computed from date of birth and reference date |

Six rows look like six "attributes," yet their structures differ. `learner_id` is a single value; address has multiple parts; phone numbers can have multiple values; age depends on the time of calculation.

In ER modeling, an **attribute** is not strictly synonymous with a **SQL column**:

- One conceptual attribute can map to **multiple columns**.
- An attribute with multiple values can map to **a related child table**.
- A derived attribute may **require no stored column**.
- Storing an attribute as a JSON/array column in a particular DBMS **does not change** the conceptual question of whether it is simple, composite, or multivalued.

### The Four Types to Learn

| Type | Identifying Question | Example |
| --- | --- | --- |
| **Simple attribute** | For the current model's needs, must it be decomposed into smaller meaningful parts? | `learner_id`, `date_of_birth` |
| **Composite attribute** | Does it have sub-components with distinct business meaning? | `address = (street, ward, city, postal_code)` |
| **Multivalued attribute** | Can one entity have **multiple values** for this attribute? | Multiple phone numbers, multiple skills |
| **Derived attribute** | Can its value be calculated from one or more other attributes/relationships? | Age from birth date and current date, order total from order lines |

**These classification axes are not mutually exclusive.** An attribute can be both composite and multivalued: "shipping addresses" is a **set of multiple addresses**, and each address consists of street, city, etc. A derived value can also return a structure or a set of values if the business defines it that way. Do not treat the four names as four fixed SQL data types.

## 2. Simple Attributes: "Simple" Depends on Usage

A **simple attribute** is an attribute treated as a single unit requiring no further decomposition within **the conceptual model under consideration**.

For example:

- `learner_id`: identifier treated as a single value.
- `date_of_birth`: a date using the DBMS date type.
- `is_active`: a defined true/false status.
- `course_code`: course code used as an indivisible value.

Strings still contain multiple characters, and a date has day–month–year, yet that **does not automatically make them composite attributes**. If the system only compares, stores, validates, or displays a code as a complete unit, the model can treat it as simple.

For example, `date_of_birth` in PostgreSQL should use type `DATE` because the DBMS handles calendar validation, sorting, and date arithmetic. There is no need to split it into `birth_day`, `birth_month`, and `birth_year` just because a date has three parts. Conversely, if the business genuinely has "only birth month and year are known, not the day," the data model may need to change to represent **partial precision** honestly.

### "Simple" Does Not Mean "Single-Valued"

Two separate questions:

1. **Simple or composite?** Does a single value need to be split into meaningful components?
2. **Single-valued or multivalued?** How many values of the attribute correspond to one entity?

A phone number can be viewed as a **simple attribute** (no need to split country code, area code, and subscriber number in a given model), yet **a learner's set of phone numbers** remains a **multivalued attribute**.

| Scenario | Value Structure | Value Multiplicity |
| --- | --- | --- |
| One learner ID | Simple | Single-valued |
| One current address, needing city separated | Composite | Single-valued in this model |
| Multiple phone numbers, each handled as a whole | Simple | Multivalued |
| Multiple shipping addresses, each having sub-parts | Composite | Multivalued |

Classification must be driven by **the questions the system needs to answer**. There is no universal list of simple attributes for all applications.

## 3. Composite Attributes: One Value with Multiple Meaningful Components

A **composite attribute** is an attribute that can be broken down into sub-attributes with independent business meaning.

Example contact address:

```text
address
├── street_address  : house number, street name
├── ward            : ward/commune
├── city            : province/city
└── postal_code     : postal code, if applicable
```

A record has one address, yet when searching learners by city, the system needs `city` separately. When printing mailing labels, the system can assemble the relevant parts into one or more lines.

### 3.1. Why Not Always Store an Address as One String?

Suppose you store:

```text
"12 Nguyễn Trãi, phường X, Hà Nội, 100000"
```

A query finding "all learners in Hanoi" would have to rely on string matching or text parsing; this easily fails on spelling variations, punctuation, component order, or changing administrative codes. If the business filters by locality, consider storing searchable parts as clearly structured columns.

However, **not every address must be split into exactly four parts**. Addresses across countries have different structures; in some places house number/street name does not apply. The model must follow system scope, extensibility, and specific validation rules.

### 3.2. Another Example of a Composite Attribute

In a payment system, `money` can be viewed as a pair:

```text
amount = 120000.00
currency = "VND"
```

If the system supports multiple currencies, **monetary values may require both numeric amount and currency unit** to avoid mistakenly adding 100 USD to 100 VND. In that case `money` can be a composite attribute conceptually, mapping to `amount NUMERIC` and `currency CHAR(3)`.

Unlike the address example, this is a specific modeling choice. Do not confuse a composite attribute with a **composite primary key**: one is how an attribute's meaning is subdivided; the other is a set of one or more columns used to identify a row.

### 3.3. Composite Attributes Can Be Nested

For example:

```text
contact_information
├── address
│   ├── street
│   ├── city
│   └── postal_code
└── preferred_contact
    ├── channel
    └── time_window
```

There is no hard rule requiring stopping at one level. Every added level should serve **business meaning or querying needs**; avoid splitting into dozens of components the application never uses.

## 4. Multivalued Attributes: One Entity with Many Values of the Same Kind

A **multivalued attribute** arises when **one entity can be associated with multiple values** of the same characteristic.

Examples:

- A learner has **0, 1, or many phone numbers**.
- An instructor has **multiple specialties**.
- A product has **multiple images**.
- A profile has **multiple shipping addresses**.

If phone numbers are stored in a single string:

```text
learner_id | phone_numbers
-----------+--------------------------------
1001       | "+84901234567,+84987654321"
```

you encounter these drawbacks:

1. Finding a specific number requires splitting strings, handling commas, and normalizing formatting.
2. It is not easy to declare a uniqueness constraint **per number per learner**.
3. Updating one element may require reading, modifying, and rewriting the entire string.
4. Accompanying fields such as `phone_type`, `is_verified`, `verified_at` have no clean place to attach **per number**.
5. Foreign keys cannot easily reference an individual number as an independent row.

**The standard relational design** extracts the multivalued attribute into a **child table**:

```text
LEARNERS
learner_id | display_name
-----------+-------------
1001       | An

LEARNER_PHONES
learner_id | phone_e164   | phone_type
-----------+--------------+-----------
1001       | +84901234567 | mobile
1001       | +84987654321 | work
```

Now each number is a row that can be validated, updated, and queried individually. Composite key `(learner_id, phone_e164)` prevents the same number from being recorded twice for **the same learner**, while still allowing two learners to share a number if business rules permit.

### 4.1. Is "Multiple Values" Always a Many-to-Many Relationship?

Not necessarily. For **contact phone numbers**, we can model a child table because these are values owned by the learner, not necessarily independent entities. For **skills** with shared names and a standardized catalog, there may be a `skills` entity and a many-to-many `learner_skills` relationship; in that case the problem goes beyond storing a multivalued string.

Ask:

- Does each value have an **independent identifier/lifecycle**?
- Are there shared metadata and rules about the value itself?
- Do multiple entities need to reference the exact same value?
- Do we need to control uniqueness, status, or validity period of **the link**?

A multivalued list can become a child value table or a **separate entity + junction table** depending on semantics.

### 4.2. How Is "No Phone Number" Represented?

If a learner has not provided a number, **do not insert a `learner_phones` row with `phone_e164 = NULL`**. Simply have **zero child rows**.

The difference:

- `learners` still has one row for the learner.
- `learner_phones` has **0 related rows**.
- When aggregating, `COUNT` on child rows yields 0; a `LEFT JOIN` yields one result row with `NULL` in the right-side columns to preserve the learner.

Having zero related rows is not identical to a single-valued attribute holding SQL `NULL`. They are two ways of representing two different structures.

## 5. Derived Attributes: Values Computed Rather Than Entered Independently

A **derived attribute** is an attribute determined from other data according to a calculation rule.

Examples:

| Derived Attribute | Source Data | Rule |
| --- | --- | --- |
| Age at viewing time | Date of birth, evaluation date | Completed years per age convention |
| Order line total | Quantity, unit price at purchase | `quantity × unit_price` |
| Order total | Valid order lines | `SUM(line_total)` |
| Learner's phone count | Rows in `learner_phones` | `COUNT(*)` per learner |
| Completed lesson count | Progress records | Count matching completion condition |

Core principle: **do not ask users to enter or independently update a result that can be computed**. Storing `date_of_birth` while also allowing manual edits to `age_years` lets the two contradict each other after a birthday or data-entry error.

### 5.1. Age Does Not Depend Only on Date of Birth

We can write:

```text
age_years = f(date_of_birth, reference_date, birthday_rule)
```

where `reference_date` is the **date used for calculation**; if the evaluation date changes, age can change without `date_of_birth` changing at all. How Feb 29 birthdays are counted in non-leap years may depend on business/legal rules; specify this clearly if age determines eligibility or legal conditions.

In PostgreSQL, an illustrative expression for completed years at query time:

```sql
SELECT
    learner_id,
    display_name,
    date_of_birth,
    EXTRACT(YEAR FROM age(CURRENT_DATE, date_of_birth))::INTEGER
        AS age_years
FROM learners
ORDER BY learner_id;
```

`CURRENT_DATE` depends on query execution time (and session/time zone context), so this is a **dynamically derived** value; it does not necessarily need to be a stored column. If `date_of_birth IS NULL`, the expression yields `NULL` rather than guessing an age.

### 5.2. Order Line Total: Derived from the Same Row

If a table stores `quantity` and `unit_price`, the line total is:

```text
line_total = quantity × unit_price
```

We can compute it in a `SELECT`, or in some DBMSs declare a **generated/computed column**. This is convenient because the expression depends only on **columns in the same row** and not on the current date.

### 5.3. Order Total: Derived Across Multiple Rows

An order's total may be:

```text
order_total(order_id) = SUM(line_total across all lines belonging to order_id)
```

Unlike line total, order total depends on **multiple related rows**. An ordinary PostgreSQL generated column **cannot directly reference subqueries/aggregates from another table** inside its generation expression. Common choices are:

- Compute the total with `SELECT ... GROUP BY` when needed.
- Create a **view** containing the aggregate query.
- Use a precomputed summary table / materialized view when read volume and load justify it, with explicit refresh and consistency policies.

Do not assume "derived attribute" means "must always be recomputed on read" or "must always be pre-stored." **Derivation describes logical origin; whether to persist the result is an implementation decision.**

## 6. Seeing Attribute Types on an ER Diagram

In classic **Chen ER** notation, standard symbols are:

- **Single oval:** regular attribute.
- **Parent oval connected to child ovals:** composite attribute.
- **Double oval:** multivalued attribute.
- **Dashed oval:** derived attribute.
- **Underlined attribute name:** key/identifier attribute under the corresponding diagram convention.

Not all ERD tools use Chen notation. Many tools use **Crow's Foot** or table notation: multivalued attributes are represented **via one-to-many relationships**, and derived attributes may be annotated or represented as views/generated columns.

The logical diagram below prioritizes **relationships between concepts** rather than trying to reproduce Chen ovals verbatim in Mermaid:

```mermaid
flowchart LR
    L["LEARNER"] --- ID(["learner_id: simple / identifier"])
    L --- N(["display_name: simple"])
    L --- DOB(["date_of_birth: simple"])
    L --- ADDR(["address: composite"])
    ADDR --- STREET(["street"])
    ADDR --- WARD(["ward"])
    ADDR --- CITY(["city"])
    ADDR --- POST(["postal_code"])
    L --- PHONES(["phone_numbers: multivalued"])
    L -. "derived from DOB + evaluation date" .-> AGE(["age_years: derived"])
```

Another ER diagram might **omit `age_years` as a stored column** while still documenting it as a business attribute so stakeholders agree on the calculation.

### Mapping from ER to SQL Design

```mermaid
flowchart TD
    ER["ER Model: LEARNER"] --> S["Simple attribute"]
    ER --> C["Composite attribute"]
    ER --> M["Multivalued attribute"]
    ER --> D["Derived attribute"]
    S --> SC["Appropriately typed column"]
    C --> CC["Component columns<br/>or dedicated structure when needed"]
    M --> MT["Child table with FK<br/>or junction table for independent entities"]
    D --> V["Query expression / VIEW<br/>or controlled materialized result"]
```

This is a **common mapping path**, not a mandatory rule for every database engine. RDBMSs have structured/array/JSON types; a NoSQL document can embed arrays or objects. Before choosing storage, evaluate **query patterns, constraints, element cardinality, concurrency, and analytical requirements**.

## 7. Hands-On Mapping from ER to PostgreSQL

We will implement a simple model consisting of:

- `learners`: one row per learner; simple attributes and address components.
- `learner_phones`: multiple phone-number rows per learner.
- `orders`: orders belonging to a learner.
- `order_items`: order lines, with line total as a derived attribute.

The commands below target **PostgreSQL 12+** in an empty practice environment without pre-existing tables of the same names.

### 7.1. Simple and Composite Attributes as Columns

```sql
CREATE TABLE learners (
    learner_id     BIGINT PRIMARY KEY,
    display_name   TEXT NOT NULL
                   CHECK (btrim(display_name) <> ''),
    date_of_birth  DATE,
    street_address TEXT,
    ward           TEXT,
    city           TEXT,
    postal_code    TEXT
);
```

Design decisions:

1. `learner_id` is a simple attribute used as the **primary key**. `PRIMARY KEY` enforces uniqueness and `NOT NULL`.
2. `display_name` is a single text field. We do not force splitting first/last name because the illustrative problem only needs **a complete display name**; name order and structure vary across cultures.
3. `date_of_birth` uses `DATE`, not a free-form string; allows `NULL` if birth date is unknown.
4. Conceptual attribute `address` is flattened into four **component columns** because filtering by city and handling postal codes are needed. `postal_code` uses `TEXT` so leading zeros are preserved and alphanumeric codes across countries are supported.
5. In this design, **a learner has at most one contact address** via these columns. If multiple addresses are needed, switch to the multivalued model shown later.

This is a relational mapping from the ER model; **a composite attribute does not have to become a JSON column**.

### 7.2. Multivalued Attributes as a Child Table

```sql
CREATE TABLE learner_phones (
    learner_id BIGINT NOT NULL
               REFERENCES learners(learner_id)
               ON DELETE CASCADE,
    phone_e164 TEXT NOT NULL,
    phone_type TEXT NOT NULL DEFAULT 'other'
               CHECK (phone_type IN ('mobile', 'home', 'work', 'other')),
    PRIMARY KEY (learner_id, phone_e164),
    CONSTRAINT phone_format_example
        CHECK (phone_e164 ~ '^\+[1-9][0-9]{1,14}$')
);
```

These constraints have clear roles:

- `learner_id` is a **foreign key** to `learners`; a phone number cannot be recorded for a nonexistent learner.
- Each pair `(learner_id, phone_e164)` must be unique. If a learner has two phone numbers, store two rows.
- `phone_type` is restricted to the chosen set of values.
- `phone_format_example` is an **illustrative syntax check** for strings roughly matching E.164 format; it does not prove the number actually exists, is verified, or belongs to the learner.
- `ON DELETE CASCADE` automatically deletes phone numbers when the learner row is deleted. This is a **business policy choice to evaluate**; systems requiring history retention may forbid deletion or handle data differently.

Having a composite key in the child table **does not mean the phone number attribute is composite**. It is simply an identification choice for **each phone value attached to a learner**.

### 7.3. Derived Attributes from Same-Row Columns

```sql
CREATE TABLE orders (
    order_id     BIGINT PRIMARY KEY,
    learner_id   BIGINT NOT NULL
                 REFERENCES learners(learner_id),
    ordered_on   DATE NOT NULL
);

CREATE TABLE order_items (
    order_id   BIGINT NOT NULL
               REFERENCES orders(order_id)
               ON DELETE CASCADE,
    line_no    INTEGER NOT NULL CHECK (line_no > 0),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(18, 2)
               GENERATED ALWAYS AS (quantity * unit_price) STORED,
    PRIMARY KEY (order_id, line_no)
);
```

`line_total` originates from `quantity × unit_price`, so in ER terms it is a **derived attribute**. In the PostgreSQL example, we choose to store the DBMS-computed value using a **stored generated column**:

- Applications cannot insert or update an arbitrary `line_total` that disagrees with the formula.
- When `quantity` or `unit_price` changes via a valid write, the DBMS recalculates `line_total` accordingly.
- The expression references only columns in the same row and uses operations valid for generated columns.
- `NUMERIC` performs fixed-point decimal arithmetic per numeric type rules; avoid binary floating-point `FLOAT` for business monetary amounts requiring exact decimal precision.

**Note:** a generated column is an **implementation choice**, not the definition of every derived attribute. Newer PostgreSQL versions have additional options and specific rules; this example picks `STORED` for visibility. If pricing formulas also involve discounts, taxes, or exchange rates, data sources, effective times, and rounding rules must be modeled explicitly.

### 7.4. Inserting Sample Data

```sql
INSERT INTO learners (
    learner_id, display_name, date_of_birth,
    street_address, ward, city, postal_code
) VALUES
    (1001, 'An', DATE '2003-10-20',
     '12 Nguyễn Trãi', 'Phường X', 'Hà Nội', '100000'),
    (1002, 'Bình', NULL, NULL, NULL, NULL, NULL);

INSERT INTO learner_phones (learner_id, phone_e164, phone_type)
VALUES
    (1001, '+84901234567', 'mobile'),
    (1001, '+84987654321', 'work');

INSERT INTO orders (order_id, learner_id, ordered_on)
VALUES
    (501, 1001, DATE '2026-12-01'),
    (502, 1002, DATE '2026-12-03');

INSERT INTO order_items (
    order_id, line_no, quantity, unit_price
) VALUES
    (501, 1, 2, 100000.00),
    (501, 2, 1,  50000.00),
    (502, 1, 3,  40000.00);
```

We have:

| Learner | Date of Birth | Phone Numbers | Address |
| --- | --- | ---: | --- |
| An (1001) | 2003-10-20 | 2 | Address components provided |
| Bình (1002) | `NULL` | 0 | Not provided |

Order data:

| Order | Line | Quantity | Unit Price | Computed `line_total` |
| ---: | ---: | ---: | ---: | ---: |
| 501 | 1 | 2 | 100.000 | 200.000 |
| 501 | 2 | 1 | 50.000 | 50.000 |
| 502 | 1 | 3 | 40.000 | 120.000 |

When running `INSERT`, the application **does not pass `line_total`** because the DBMS computes it from the declared expression.

## 8. Querying Data According to Each Attribute Type's Nature

### 8.1. Simple Attributes: Selecting Columns Directly

```sql
SELECT learner_id, display_name, date_of_birth
FROM learners
ORDER BY learner_id;
```

Each row returns a tuple of the three columns; `date_of_birth` may be `NULL`. Column constraints enforce declared rules rather than unilaterally deciding what information is required for every business scenario.

### 8.2. Composite Attributes: Querying Meaningful Components

```sql
SELECT learner_id, display_name, street_address, city, postal_code
FROM learners
WHERE city = 'Hà Nội'
ORDER BY learner_id;
```

The query finds An using the separate `city` column. To display a formatted full address, the application can combine the parts and handle missing fields:

```sql
SELECT
    learner_id,
    concat_ws(', ', street_address, ward, city, postal_code)
        AS address_display
FROM learners
ORDER BY learner_id;
```

PostgreSQL's `concat_ws` skips SQL `NULL` arguments and joins present parts with commas. However, it does not validate geographic accuracy or automatically order address components for every country. Do not use this display string as a **unique identifier** for an address.

### 8.3. Multivalued Attributes: One-to-Many Rows via `JOIN`

```sql
SELECT
    l.learner_id,
    l.display_name,
    p.phone_e164,
    p.phone_type
FROM learners AS l
LEFT JOIN learner_phones AS p
    ON p.learner_id = l.learner_id
ORDER BY l.learner_id, p.phone_e164;
```

From the sample data, An appears in **two result rows** because she has two numbers; Bình still appears thanks to `LEFT JOIN`, with `NULL` in the phone columns.

An appearing twice **does not mean there are two rows for An in `learners`**. It is the effect of joining a one-to-many relationship. If the application expects "one row per learner," choose aggregation or a different presentation approach.

### 8.4. Counting Multivalued Values

```sql
SELECT
    l.learner_id,
    l.display_name,
    COUNT(p.phone_e164) AS phone_count
FROM learners AS l
LEFT JOIN learner_phones AS p
    ON p.learner_id = l.learner_id
GROUP BY l.learner_id, l.display_name
ORDER BY l.learner_id;
```

Result:

| `learner_id` | `display_name` | `phone_count` |
| ---: | --- | ---: |
| 1001 | An | 2 |
| 1002 | Bình | 0 |

**Do not blindly use `COUNT(*)` in this query**: after `LEFT JOIN`, Bình has one result row padded with `NULL` on the right side; `COUNT(*)` would count that row as 1. `COUNT(p.phone_e164)` counts only non-`NULL` phone numbers, accurately reflecting child records.

### 8.5. Age Derived at Read Time

```sql
SELECT
    learner_id,
    display_name,
    date_of_birth,
    EXTRACT(YEAR FROM age(CURRENT_DATE, date_of_birth))::INTEGER
        AS age_years
FROM learners
ORDER BY learner_id;
```

An's age depends on the date the query runs. Bình's age is `NULL` because date of birth is missing. **Do not default age to 0** or a dummy value just to avoid `NULL`; when date of birth is missing, there is insufficient data to compute it.

### 8.6. Order Total Derived Across Multiple Order Lines

```sql
SELECT
    o.order_id,
    SUM(oi.line_total) AS order_total
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Result:

| `order_id` | `order_total` |
| ---: | ---: |
| 501 | 250.000 |
| 502 | 120.000 |

Here, `order_total` is a **derived result** of `GROUP BY`. We did not create an `order_total` column in `orders`; it exists only in the query output.

To include orders without lines yet, use `LEFT JOIN` and define clearly what total applies when there are no lines. For example, `COALESCE(SUM(oi.line_total), 0)` specifies that an empty order's total is 0 for a reporting screen; that is a **business rule**, not a universal truth that every sum in SQL defaults to 0.

## 9. Views for Derived Attributes and Reuse

If multiple APIs need a learner's phone count and age, the expressions can be placed in a **view**. A standard PostgreSQL view stores **the query definition**, not a separate table holding precomputed results.

```sql
CREATE VIEW learner_summary AS
SELECT
    l.learner_id,
    l.display_name,
    EXTRACT(YEAR FROM age(CURRENT_DATE, l.date_of_birth))::INTEGER
        AS age_years,
    COALESCE(p.phone_count, 0) AS phone_count
FROM learners AS l
LEFT JOIN (
    SELECT learner_id, COUNT(*) AS phone_count
    FROM learner_phones
    GROUP BY learner_id
) AS p
    ON p.learner_id = l.learner_id;
```

Reusing it:

```sql
SELECT learner_id, display_name, age_years, phone_count
FROM learner_summary
ORDER BY learner_id;
```

`age_years` and `phone_count` are both derived values, yet **their derivation sources differ**: age depends on birth date and query execution time; phone count aggregates related child rows.

### Why Not Persist `age_years` with a Generated Column?

In PostgreSQL, generated column expressions have restrictions, including immutability requirements; `CURRENT_DATE` changes over time and is therefore **unsuitable** for direct use in a stored generated column expression. Moreover, age becomes stale on birthdays even when no writes touch the row.

Therefore:

- `line_total`: can be automatically computed and stored because it depends only on columns **in the same row** with an eligible expression.
- `age_years`: should normally be computed at read time for a specified evaluation date.
- `phone_count` and `order_total`: depend on **multiple rows**, so they typically use aggregate queries, views, or a dedicated summary-maintenance mechanism if needed.

### Materialized Views and Potentially Stale Data

A **materialized view** can persist computed results for fast reads, but that does not mean data updates immediately after every `INSERT`/`DELETE`. In PostgreSQL, refreshes must be managed via an appropriate strategy.

If an application uses order totals for billing, reconciliation, or payment status decisions, evaluate **the required freshness/consistency and when order lines are mutated**. Never use a potentially stale summary as the source of truth for financial transactions without suitable controls.

## 10. Combining Composite and Multivalued Attributes: Multiple Shipping Addresses

Suppose a learner can have **multiple shipping addresses**, and each address has parts:

```text
delivery_addresses (multivalued)
├── address 1 (composite)
│   ├── street
│   ├── city
│   └── postal_code
└── address 2 (composite)
    ├── street
    ├── city
    └── postal_code
```

If the initial model used `street_address`, `city`, `postal_code` on `learners`, it could represent only **one group of components**. When the requirement for multiple addresses arrives, one relational modeling option is:

```sql
CREATE TABLE learner_delivery_addresses (
    address_id BIGINT PRIMARY KEY,
    learner_id BIGINT NOT NULL
               REFERENCES learners(learner_id),
    label      TEXT NOT NULL,
    street     TEXT NOT NULL,
    city       TEXT NOT NULL,
    postal_code TEXT,
    CONSTRAINT address_label_not_blank
        CHECK (btrim(label) <> ''),
    CONSTRAINT address_city_not_blank
        CHECK (btrim(city) <> '')
);

CREATE INDEX idx_addresses_by_learner
ON learner_delivery_addresses (learner_id);
```

This design allows multiple addresses per learner, each with an identifier, friendly label, and components. The foreign key prevents pointing to a nonexistent learner; the index speeds up fetching a learner's address list.

If each learner may have **at most one default address**, model `is_default` with an appropriate conditional unique constraint, or model `default_address_id` in a way that guarantees it references the same learner. **A standalone boolean `is_default` column does not prevent two rows from both being marked default.**

### Value vs. Dedicated Entity?

Shipping addresses often acquire:

- Their own ID or reference code.
- Status (verified / unverified).
- Validity periods and history.
- Recipient details and delivery instructions.
- Being referenced by orders or snapshotted at order placement.

When these requirements appear, modeling each address as an **entity with its own lifecycle** is usually clearer than treating it solely as a multivalued string.

## 11. Comparing Storage Options for Multivalued Attributes: Child Table, Array, and JSON

PostgreSQL and some DBMSs provide `ARRAY` or JSON types. For example, instead of `learner_phones`, you could store:

```text
phones = ["+84901234567", "+84987654321"]
```

This can be convenient when always reading/writing **a small complete list** together with its parent entity. However, analyze the trade-offs:

| Criterion | Child Table `learner_phones` | Array / JSON List Column |
| --- | --- | --- |
| Extra per-number fields (`phone_type`, verified, active dates) | Easy to represent as columns per row | Must design nested objects and internal validation |
| Preventing duplicate numbers per learner | Composite key `(learner_id, phone_e164)` | Requires custom logic/constraints, DBMS-dependent |
| Finding who owns a phone number | Can index `phone_e164` directly | Requires specialized operators/indexes, DBMS-dependent |
| Linking a number to other entities | Relations / FK columns straightforward | FKs to individual array elements are usually hard or unavailable |
| Adding/removing one number | Operates on a single row | May rewrite the whole column value depending on storage engine |
| Reading a small list alongside learner | Requires a `JOIN` or second query | Can read in a single row |
| Controlling very large lists | Easier to paginate and manage separately | Large arrays/documents carry size limits and update costs |

There is no rule saying "arrays/JSON are always wrong" or "child tables are always faster." Yet in relational fundamentals, **a child table is the natural mapping for multivalued attributes when keys, constraints, per-element queries, and independent updates are needed**.

### 1NF and the Word "Atomic"

**First Normal Form (1NF)** is commonly taught as each cell holding a value matching the attribute's domain, rather than storing repeating lists in a single text column. In relational database practice, extracting multivalued attributes into child tables avoids repeating groups and awkward string manipulation.

However, **"atomic" depends on the model and defined value domain**: modern DBMSs offer structured types like arrays/JSON, and 1NF has nuanced interpretations across database literature. Therefore, do not mechanically claim that *every JSON column violates 1NF*. Evaluate the more practical question: **do we need to manage each element as a value with its own keys, constraints, and queries?**

## 12. Integrity Constraints: Attribute Type Shapes Protection Strategy

Classifying attributes does not stop at drawing diagrams. It guides where constraints belong:

| Type | What Needs Checking | Protection Examples |
| --- | --- | --- |
| Simple | Type, value domain, requiredness, uniqueness | `DATE`, `NOT NULL`, `CHECK`, `PRIMARY KEY` |
| Composite | Which parts may be absent, cross-part rules | `city NOT NULL` when an address is provided, country-specific postal checks |
| Multivalued | Element count, duplicate values, FK to owner | Child table, `PRIMARY KEY (learner_id, phone_e164)`, `FOREIGN KEY` |
| Derived | Formula correctness, calculation timing, source mutations | `SELECT`, generated column, view, or controlled summary maintenance |

### 12.1. Requiredness Can Depend on a Group of Attributes

In `learners`, all four address columns allow `NULL` because a learner might not have provided an address. If the rule is "if an address is entered, `street_address` and `city` must be present," add an appropriate constraint, such as:

```sql
-- Illustrates the rule tied to the existing model.
ALTER TABLE learners
ADD CONSTRAINT address_requires_city_and_street
CHECK (
    (
        street_address IS NULL
        AND ward IS NULL
        AND city IS NULL
        AND postal_code IS NULL
    )
    OR
    (
        street_address IS NOT NULL
        AND city IS NOT NULL
        AND btrim(street_address) <> ''
        AND btrim(city) <> ''
    )
);
```

This condition allows **the entire address to be absent**, or requires both street and city whenever any address component appears. `ward` and `postal_code` remain optional in the address-present branch.

This is only an **example rule**, not a legally valid address structure for every country. Before applying it to an existing production table, check existing rows for violations and align with application validation.

### 12.2. Constraints on Derived Data

If `line_total` is stored as a generated column, the application cannot insert a total that violates the formula. Yet that alone does not ensure all **tax, discount, refund, or balance** rules are accurate. Those values may require clearer calculation rules and transactions coordinating across multiple tables.

If an **order total** is maintained manually by application code, an edit to an order line might forget to update the total. That causes an **update anomaly**, one of the key reasons to consider storing only base data and deriving on read, or using a reliable summary-maintenance mechanism.

### 12.3. Concurrent Operations on Multivalued Values

With `learner_phones`, two requests adding the same phone number for the same learner can arrive concurrently. Primary key `(learner_id, phone_e164)` gives the DBMS a **uniqueness** constraint to arbitrate; checking "not yet present" in the application before inserting is insufficient because both transactions can observe it missing simultaneously.

A rule like "at most three phone numbers per learner" is a **multi-row counting constraint**. It cannot be enforced by a single-row `CHECK`. You need transaction/locking design or appropriate coordination, plus concurrency tests. Integrity constraints on multivalued data can span **the whole set of child rows**, not just one cell.

## 13. Keys and Indexes: Do Not Confuse Attribute Structure with Keys

### 13.1. A Simple Attribute Can Be a Key, Though Not Always

`learner_id` is chosen as primary key because it uniquely identifies each learner. `display_name` is also a simple attribute, yet multiple people can share a name, so it is unsuitable as a primary key.

### 13.2. A Composite Attribute Does Not Automatically Make a Composite Key

An address having four components does not imply `(street, ward, city, postal_code)` is unique. Two learners can live at the same address. A composite key is an **identification** decision that must rest on entity uniqueness rules, not on whether an attribute has multiple parts.

### 13.3. Tables for Multivalued Attributes Need Appropriate Keys

`learner_phones` uses `PRIMARY KEY (learner_id, phone_e164)` to prevent duplicate numbers for the same learner. If each number can appear multiple times across an effective-date history, use a surrogate row key `phone_record_id` paired with non-overlapping period constraints or history policies; change the key only when business rules demand it.

### 13.4. Derived Attributes Do Not Automatically Get Indexes

`age_years` in the view depends on current time; a regular B-tree index on a manually stored age column would require periodic updates whenever ages change. If queries frequently filter by age bracket, translate the filter into a **date-of-birth range** computed from the reference date, or use precomputed solutions with scheduled refreshes and proper validation. Boundary comparison rules must be explicit, especially for Feb 29 birthdays.

Examples of creating indexes for searching by city or phone number:

```sql
CREATE INDEX idx_learners_city
ON learners (city);

CREATE INDEX idx_phones_phone_e164
ON learner_phones (phone_e164);
```

**Do not add an index for every attribute.** Indexes add write overhead and storage cost; verify with `EXPLAIN` and realistic data volumes that queries genuinely benefit.

## 14. Data Lifecycle and Model Evolution

A design may be reasonable initially yet need to evolve as the business grows.

### Scenario A: From One Phone Number to Many

**Initial design:** `learners.phone_e164` as a single-valued column.

**New requirement:** each person can have multiple numbers, each with verification status.

**Migration direction:** create `learner_phones`, migrate existing values into the child table, update read/write APIs, and add keys and constraints. Handle duplicate data, phone formatting, and partial-failure behavior during migration.

### Scenario B: From a Single-Line Address to Componentized Address

**Initial design:** `learners.address_text` storing the entire string.

**New requirement:** filter learners by city.

**Migration direction:** define address components, choose a strategy to parse and verify legacy data; do not blindly infer cities from free text if results can be wrong. You may keep the original string during transition for reconciliation.

### Scenario C: From Read-Time Order Totals to Precomputed Totals

**Initial design:** `SUM(order_items.line_total)` whenever needed.

**New requirement:** executive dashboards read totals very frequently across high row volumes with high query cost.

**Migration direction:** evaluate views, materialized views, or maintained summary tables; decide acceptable **staleness**, update strategy when lines change, post-incident reconciliation, and concurrent transaction handling.

Do not optimize by duplicating derived results before knowing actual costs. **Denormalization** for speed is an intentional trade-off; it introduces consistency-maintenance responsibilities that direct computation may not require.

## 15. From ER to NoSQL and Data Warehouses

Attribute classification is a **business modeling** tool independent of relational or non-relational engines.

In a document database, a learner can be represented as:

```json
{
  "learner_id": 1001,
  "display_name": "An",
  "date_of_birth": "2003-10-20",
  "address": {
    "street": "12 Nguyễn Trãi",
    "ward": "Phường X",
    "city": "Hà Nội",
    "postal_code": "100000"
  },
  "phones": [
    { "number": "+84901234567", "type": "mobile" },
    { "number": "+84987654321", "type": "work" }
  ]
}
```

In this structure:

- `address` is still a **composite attribute** in the ER sense.
- `phones` is still a **multivalued attribute** in the ER sense.
- `date_of_birth` remains base data, while age is typically **derived at read time**.
- Whether to also store `age_years` in the document still depends on **source of truth and consistency requirements**.

A document is not automatically better than relational tables. When phone numbers must be searched across many learners, carry independent verification attributes, or require FKs and per-element uniqueness, a relational layout can protect data more easily. Conversely, a small address object almost always read together with the profile may fit a nested structure in a system whose APIs and constraints support it.

In **data warehouses / OLAP**, derived metrics such as `order_total`, `monthly_revenue`, or completion counts may be computed according to **time snapshots, record scopes, and aggregation rules**. Metric definitions must be explicit, distinguishing point-in-time reporting results from the latest operational transaction data. Persisting a metric in a reporting table does not stop it from being logically derived.

## 16. Common Design Pitfalls

| Misconception | Why It Is Wrong or Incomplete | Better Approach |
| --- | --- | --- |
| "A simple attribute is an attribute with only one value." | Simple/composite and single-valued/multivalued are **two different dimensions**. | Ask separately about value multiplicity and internal value structure. |
| "An address must always be stored as one string." | May need to filter by city, postal code, or validate components. | Decompose according to query needs and geographic scope. |
| "If there are multiple phone numbers, add phone1, phone2, phone3." | Creates hard limits, repeating columns, and awkward search/counting/validation. | Child table or well-governed list model. |
| "Storing multiple numbers in one column makes deduplication easier." | Searching, editing, and validating individual numbers is usually harder. | Use child table keys when per-element integrity is needed. |
| "A composite attribute must have a composite primary key." | Attribute structure does not decide entity identity. | Choose keys based on entity uniqueness rules. |
| "Age is independent data because users can type their age." | Age depends on birth date and reference date, and quickly goes stale. | Store the reliable source and calculate relative to an evaluation date. |
| "Derived attributes must never be stored." | Can be persisted for optimization when synchronization is well-defined. | Separate logical origin from physical storage strategy. |
| "A generated column can compute any cross-table aggregate." | Many DBMSs restrict generated expressions to the current row. | Use queries/views or a suitable maintained-summary mechanism. |
| "Counting via `LEFT JOIN` only needs `COUNT(*)`." | Left rows with zero matches still produce one null-padded row. | Use `COUNT(p.phone_e164)` or count directly from the child table. |
| "JSON/ARRAY always violates 1NF." | Atomicity and domains in modern systems require contextual interpretation. | Evaluate element-level operations, constraints, and normalization needs. |
| "If someone has two addresses, one address has two sets of fields." | Must distinguish **one composite value** from **multiple composite values**. | Separate attributes along both structure and multiplicity. |
| "Every attribute needs an index." | Indexes carry costs and not every query benefits. | Design indexes for `WHERE`/`JOIN`/`ORDER BY` and measure with `EXPLAIN`. |

## 17. Classification and Design Exercises

### Exercise 1 — Classify Learner Attributes

Given the attributes:

```text
learner_id
display_name
date_of_birth
contact_address = (street, ward, city, postal_code)
phone_numbers = {phone_1, phone_2, ...}
age_years = age at evaluation date
```

Identify simple, composite, multivalued, and derived attributes. Does any attribute fall along **multiple classification axes**? If a learner has **multiple addresses**, how is `contact_addresses` classified?

**Hint:** `learner_id` and `date_of_birth` are typically simple; `contact_address` is composite; `phone_numbers` is multivalued; `age_years` is derived. Multiple addresses are a **multivalued attribute of composite values**.

### Exercise 2 — Spot Design Flaws in a Flat Table

An initial design:

```text
STUDENTS(
    learner_id,
    name,
    phone1,
    phone2,
    phone3,
    address_text,
    age_years
)
```

Identify at least four problems when requirements change: adding a fourth number, searching by city, learner passes a birthday, verifying individual phone numbers, counting valid numbers.

**Hint:** repeating phone columns / hard cap; hard to constrain individual numbers; `address_text` hard to filter by component; `age_years` goes stale; counting phones must inspect multiple columns and empty/null values.

### Exercise 3 — Populate Relational Tables Properly

Using the `learners` and `learner_phones` model from Section 7, write `INSERT` statements for learner 1003 with three phone numbers and an address in Da Nang. Then try re-inserting one of that learner's numbers and explain the error if the composite primary key rejects it.

**Criterion:** do not add `phone3` to `learners`; use child rows and understand the uniqueness scope of the key pair.

### Exercise 4 — Count Multivalued Values via `LEFT JOIN`

Write a query counting each learner's phone numbers, including learners with zero numbers. Compare `COUNT(*)` and `COUNT(p.phone_e164)` on the `LEFT JOIN` result.

**Answer on sample data:** An has 2 numbers, Bình has 0. Using `COUNT(p.phone_e164)` avoids counting Bình's null-padded join row.

### Exercise 5 — Distinguish Source vs. Derived Data

On `order_items`, write a query fetching `quantity`, `unit_price`, and `line_total`; then compute `order_total` grouped by `order_id`. Answer: are the two totals derived across **the same row** or **multiple rows**?

**Answer:** `line_total` is same-row and computed as a generated column in the example; `order_total` aggregates multiple rows of the same order via `SUM` and `GROUP BY`.

### Exercise 6 — Classify Temporal Attributes

An app records `date_of_birth`, `created_at`, `last_login_at`, and `account_age_days`. Which attributes are base data, and which are derived? Should `account_age_days` be stored statically or computed against a reference date?

**Hint:** the timestamps/dates are source data; "account age in days" is a calculation depending on `created_at` and the evaluation date. If daily reporting snapshots are needed, store **the reference date** alongside the result so context is not lost.

### Exercise 7 — Multiple Instructor Specialties

Instructors have multiple specialties; specialty names must be standardized across instructors, carry codes, and support renaming. Choose among:

- `teachers.skills_text` storing a string.
- `teacher_skills(teacher_id, skill_name)`.
- `skills(skill_id, skill_name)` and `teacher_skills(teacher_id, skill_id)` with foreign keys.

**Hint:** when specialties form a shared catalog with independent identity and lifecycle, **a `skills` entity + junction table** is usually better than repeating text. This is where an initial multivalued attribute evolves into a **many-to-many relationship**.

### Exercise 8 — Preventing Duplicates Under Concurrency

Two requests simultaneously add `+84901234567` for learner 1001. If both app handlers check "does not exist yet" and then insert, what happens? Which DBMS constraint protects uniqueness?

**Answer:** pre-checking in the application is vulnerable to a race condition; `PRIMARY KEY (learner_id, phone_e164)` blocks two rows with the same key pair. The application must handle conflict errors properly rather than relying solely on pre-checks.

### Exercise 9 — When Not to Persist a Derived Metric

The system must display a learner's completed lesson count. If `completed_count` is stored on the learner row, what happens when:

1. A lesson is newly marked completed?
2. A completed lesson has its completion revoked?
3. Two requests update progress concurrently?
4. Analytics needs the count as of **the end of last month**, not today?

**Hint:** you must define the progress source and calculation timing, update-maintenance logic on every state change, lost-update protection, reconciliation, and date-stamped snapshots if pre-storing totals for optimization.

### Exercise 10 — Designing an ER Diagram from Requirements

A vendor profile has:

- A unique vendor code.
- Legal name.
- Multiple contacts; each contact has full name, email, and role.
- One billing address consisting of multiple parts.
- Count of currently active contracts, derived from contract records.

Draw an annotated diagram showing:

1. Simple attributes and keys.
2. Composite attributes.
3. Multivalued attributes or separate related entities.
4. Derived attributes.
5. Relationships, FKs, and required `NOT NULL` constraints.

**Criterion:** active contract count must be computed per defined status/time-window rules; do not update an un-synchronized standalone counter independently. Contacts have multiple attributes and their own lifecycle, making a child entity/table appropriate.

## 18. Checklist from Business Analysis to Schema

Whenever encountering a new attribute, check:

- [ ] Which **entity** or **relationship** does this attribute belong to?
- [ ] Is it a simple value, or does it have components **requiring separate querying/validation**?
- [ ] Does each entity have **0, 1, or many** values for this attribute?
- [ ] Does each sub-value have an **independent** identity, status, or lifecycle?
- [ ] Is the value supplied/stored, or **derived** from other sources? What are the formula and reference time?
- [ ] If absent, should it be SQL `NULL`, zero related rows, or another business state?
- [ ] Which attributes need `NOT NULL`, `CHECK`, `UNIQUE`, `PRIMARY KEY`, or `FOREIGN KEY`?
- [ ] Does the table/column mapping avoid comma-separated strings and redundant updates?
- [ ] Do common queries filter by ID, city, phone number, or require multi-row aggregation?
- [ ] If derived data is persisted ahead of time, what are the update/reconciliation mechanism and acceptable staleness?
- [ ] Are there tests covering **zero**, **one**, **many** values, and **concurrent updates**?

## 19. Summary

**Simple attributes** are single values not needing further splitting for the model's purposes; **composite attributes** contain meaningful sub-components; **multivalued attributes** can hold multiple values for a single entity; **derived attributes** are calculated from other data. These concepts must be distinguished by **structure, multiplicity, and data origin**, not merely by whether they look like one or several columns.

When implementing in a relational model:

1. Simple attributes typically become appropriately typed columns.
2. Composite attributes can become component columns or dedicated structures when needed.
3. Multivalued attributes typically become child/junction tables to manage individual values and constraints.
4. Derived attributes can be computed via `SELECT`, views, or controlled materialized calculations when optimization is needed.

Above all, **do not let storage mechanics dictate business meaning**. Describe the data in ER terms first, establish constraints and access patterns, and only then choose tables, keys, data types, indexes, and computation strategies. Doing so keeps databases understandable, minimizes update anomalies, and preserves correctness as the system grows.
