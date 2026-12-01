# CONCAT, String Concatenation, and NULL Behavior

In SQL, **string concatenation** is the operation of joining text fragments into a new text value. For example, from the family name **Nguyễn**, middle name **Văn**, and given name **An**, we can combine them into **Nguyễn Văn An**. Similarly, a reporting query can combine an order code, status, address, quantity, or message into a readable string.

Problems arise when **one of the components is missing (NULL)**. Some concatenation operators turn the entire result into NULL; some functions **skip NULL components** and keep the remaining parts. Moreover, an **empty string** does not necessarily mean the same thing as NULL. This handling also **varies across SQL DBMSs**, so the same **CONCAT** keyword or concatenation operator can yield different results.

This lesson is part of the **Expressions and Functions** chapter of the **Database SQL** module. The primary hands-on section uses **PostgreSQL 15 or later** with standalone temporary tables. The comparison section introduces typical behavior in **MySQL 8.0**, **SQL Server**, **SQLite**, and **Oracle Database** so you know when to adapt your syntax.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **NULL**, an **empty string**, and a **whitespace-only string**.
2. Concatenate strings using the **||** operator and the **CONCAT** function in PostgreSQL.
3. Predict results when arguments contain NULL and explain differences across DBMSs.
4. Use **CONCAT_WS** to join multiple components with a separator.
5. Combine **COALESCE**, **NULLIF**, and **TRIM** to handle missing data and whitespace.
6. Build full names, addresses, display labels, and messages with clear NULL rules.
7. Recognize the impacts on **WHERE**, **COUNT**, **GROUP BY**, indexes, and dialect migration.
8. Avoid pitfalls such as concatenating multi-column keys into ambiguous strings or using string concatenation to dynamically assemble SQL from user input.

## 2. NULL, Empty String, and Whitespace: Three Distinct Cases

Before using CONCAT, distinguish the input data:

| Value | Meaning | In PostgreSQL |
| --- | --- | --- |
| **NULL** | No value or unknown value | Not equal to any regular string |
| **''** | Text string of length 0 | A valid text value, distinct from NULL |
| **' '** | String containing one space | Length 1, distinct from empty string |
| **'NULL'** | The four letters N, U, L, L | A literal text string, not SQL NULL |

Run in PostgreSQL:

~~~sql
SELECT
    NULL::TEXT IS NULL            AS missing_value,
    ''::TEXT IS NULL              AS empty_is_null,
    LENGTH(''::TEXT)              AS empty_length,
    LENGTH(' '::TEXT)             AS one_space_length,
    'NULL'::TEXT IS NULL          AS literal_null_is_missing;
~~~

The results are **TRUE**, **FALSE**, **0**, **1**, and **FALSE**, respectively.

The two predicates below are **not equivalent**:

~~~sql
WHERE middle_name IS NULL
~~~

~~~sql
WHERE middle_name = ''
~~~

The first searches for **missing values**; the second searches for **existing strings with zero characters**. To match both cases, write:

~~~sql
WHERE middle_name IS NULL OR middle_name = ''
~~~

If data contains space-only strings like **'   '**, you can normalize them first with **TRIM**. However, deciding whether whitespace counts as "missing data" or valid content must follow application requirements.

> Dialect note: **Oracle Database** has a different rule for empty strings in standard character types: a zero-length string is currently generally treated as NULL. Therefore, do not apply PostgreSQL's distinction between NULL and '' verbatim to Oracle.

## 3. Preparing Practice Data

Create the temporary table **concat_demo_people** in a PostgreSQL session. Some people are missing a family or middle name, have an empty middle name, or lack all name parts. These cases let us observe concatenation outcomes.

~~~sql
CREATE TEMP TABLE concat_demo_people (
    person_id   INTEGER PRIMARY KEY,
    family_name TEXT,
    middle_name TEXT,
    given_name  TEXT,
    city        TEXT,
    district    TEXT,
    phone       TEXT
);

INSERT INTO concat_demo_people
    (person_id, family_name, middle_name, given_name,
     city, district, phone)
VALUES
    (1, 'Nguyễn', NULL,  'An',   'Hà Nội',          'Ba Đình',  '0900000001'),
    (2, 'Trần',   'Văn', 'Bình', 'Đà Nẵng',         NULL,       NULL),
    (3, NULL,     NULL,  'Chi',  'Huế',             'Phú Hội',  NULL),
    (4, 'Phạm',   '',    'Mai',  NULL,              'Quận 1',  ''),
    (5, NULL,     NULL,  NULL,   NULL,              NULL,      NULL),
    (6, 'Đỗ',    'Thị', 'Linh', 'TP. Hồ Chí Minh', 'Quận 3',  NULL),
    (7, 'Võ',     NULL,  'Hải',  'Huế',             '',         ' ');
~~~

Inspect the input:

~~~sql
SELECT person_id, family_name, middle_name, given_name,
       city, district, phone
FROM concat_demo_people
ORDER BY person_id;
~~~

Notable cases:

- **Person 1** is missing a middle name, but has a family name and given name.
- **Person 3** is missing both family name and middle name.
- **Person 4** has middle_name = **''** and city = NULL.
- **Person 5** is missing all name components.
- **Person 7** has district = **''** and phone containing only a single space.

A **temporary table** exists only for the current connection session; when the session closes, the table disappears. If you re-run the CREATE TABLE section in the same session, PostgreSQL reports that the table already exists. Use a new session or explicitly drop the temporary table before recreating it.

## 4. String Concatenation with the || Operator

In PostgreSQL, the **||** operator joins two strings:

~~~sql
SELECT 'Database' || ' ' || 'SQL' AS course_name;
~~~

Result:

~~~text
Database SQL
~~~

The operator can be chained multiple times to join multiple parts. The space in the example above is a **separate string argument**; SQL does not insert whitespace automatically.

### 4.1. With NULL, the || Operator Returns NULL

~~~sql
SELECT
    'Hello ' || 'An'::TEXT            AS complete_text,
    'Hello ' || NULL::TEXT            AS missing_name,
    NULL::TEXT || ' Nguyễn'           AS missing_prefix;
~~~

In PostgreSQL, **complete_text = 'Hello An'**; the other two expressions evaluate to **NULL**.

If any component concatenated with **||** is NULL, the entire concatenated result becomes NULL:

~~~sql
SELECT
    family_name || ' ' || middle_name || ' ' || given_name
        AS full_name
FROM concat_demo_people
ORDER BY person_id;
~~~

For **Person 1**, middle_name = NULL so full_name = NULL, even though both family name and given name are present. This is usually **undesirable** when the goal is simply to display the available full name.

On the other hand, returning NULL can be **correct for business logic**. For example, if a valid code strictly requires both an area code and a subscriber number, missing either column should make the combined result missing as well, rather than producing an incomplete code that looks valid.

### 4.2. Using COALESCE with ||

**COALESCE(expression, fallback)** returns the first non-NULL argument. Missing components can be turned into empty strings:

~~~sql
SELECT
    person_id,
    COALESCE(family_name, '')
        || ' '
        || COALESCE(middle_name, '')
        || ' '
        || COALESCE(given_name, '') AS full_name
FROM concat_demo_people
ORDER BY person_id;
~~~

The results are **no longer NULL due to missing names**, but extra spaces easily appear:

- Person 1: **'Nguyễn  An'** — two spaces between family name and given name.
- Person 3: **'  Chi'** — two leading spaces.
- Person 5: **'  '** — two spaces, even with no name parts at all.

Replacing NULL with '' is a deliberate handling step, but **does not automatically solve the separator problem**. The next section uses CONCAT and CONCAT_WS to improve this.

## 5. The CONCAT Function in PostgreSQL

In PostgreSQL, **CONCAT(value1, value2, ...)** joins arguments in order, **ignores NULL arguments**, and converts non-string arguments to text when possible.

~~~sql
SELECT
    CONCAT('Database', ' ', 'SQL')        AS example_one,
    CONCAT('Hello ', NULL::TEXT)          AS example_two,
    CONCAT('A', NULL::TEXT, 'B')          AS example_three,
    CONCAT(NULL::TEXT, NULL::TEXT)        AS example_four;
~~~

PostgreSQL results:

| Expression | Result |
| --- | --- |
| CONCAT('Database', ' ', 'SQL') | **'Database SQL'** |
| CONCAT('Hello ', NULL) | **'Hello '** |
| CONCAT('A', NULL, 'B') | **'AB'** |
| CONCAT(NULL, NULL) | **''** — empty string |

This is an important point: **PostgreSQL's CONCAT handles NULL differently from the || operator**.

~~~sql
SELECT
    CONCAT('A', NULL::TEXT, 'B') AS with_concat,
    'A' || NULL::TEXT || 'B'     AS with_operator;
~~~

The results are **'AB'** and **NULL**. Same inputs, **different NULL semantics**.

### 5.1. CONCAT Does Not Automatically Insert Spaces or Commas

~~~sql
SELECT CONCAT('Nguyễn', 'Văn', 'An') AS full_name;
~~~

The result is **'NguyễnVănAn'**. To include spaces, you must supply them:

~~~sql
SELECT CONCAT('Nguyễn', ' ', 'Văn', ' ', 'An') AS full_name;
~~~

However, when the middle name is NULL, **explicitly written** spaces still remain:

~~~sql
SELECT CONCAT('Nguyễn', ' ', NULL::TEXT, ' ', 'An') AS full_name;
~~~

The result **'Nguyễn  An'** has two spaces. CONCAT skipped the **NULL argument**, but **did not skip the two ' ' arguments** on either side.

### 5.2. Concatenating Non-String Data

In PostgreSQL, CONCAT can convert numbers and many other value types to text:

~~~sql
SELECT
    CONCAT('Order #', 1001) AS order_label,
    CONCAT('Quantity: ', 3) AS quantity_label;
~~~

Results: **'Order #1001'** and **'Quantity: 3'**.

With the **|| operator**, pay attention to data types and cast explicitly if needed:

~~~sql
SELECT 'Order #' || 1001::TEXT AS order_label;
~~~

When displaying currency, times, or dates in a consistent format, use an appropriate **formatting function or CAST**. Do not rely solely on implicit conversion, because display formatting can vary by data type, session settings, and SQL dialect.

## 6. CONCAT_WS: Concatenating Strings with a Separator

The name **CONCAT_WS** stands for **CONCAT With Separator**. PostgreSQL syntax:

~~~sql
CONCAT_WS(separator, value1, value2, ...)
~~~

Where:

- **separator** is the delimiter string inserted **between retained arguments**.
- **value** arguments that are NULL are skipped.
- Empty strings **'' are still retained**, unless you explicitly convert them to NULL.
- If the **separator itself is NULL**, PostgreSQL returns **NULL**.

Example:

~~~sql
SELECT
    CONCAT_WS(' ', 'Nguyễn', 'Văn', 'An') AS full_one,
    CONCAT_WS(' ', 'Nguyễn', NULL::TEXT, 'An') AS full_two,
    CONCAT_WS(' / ', 'A', NULL::TEXT, 'C') AS joined_three;
~~~

Results:

| full_one | full_two | joined_three |
| --- | --- | --- |
| Nguyễn Văn An | Nguyễn An | A / C |

### 6.1. CONCAT_WS Avoids Extra Separators Caused by NULL

Applying it to the table:

~~~sql
SELECT
    person_id,
    CONCAT_WS(' ', family_name, middle_name, given_name) AS full_name
FROM concat_demo_people
ORDER BY person_id;
~~~

Expected results:

| person_id | full_name |
| ---: | --- |
| 1 | Nguyễn An |
| 2 | Trần Văn Bình |
| 3 | Chi |
| 4 | Phạm  Mai |
| 5 | '' (empty string) |
| 6 | Đỗ Thị Linh |
| 7 | Võ Hải |

NULL values for Persons 1 and 3 are resolved, but **Person 4 still has two spaces**, because their middle_name is **''**, not NULL. Person 5 has no elements to join, so CONCAT_WS returns an empty string.

### 6.2. CONCAT_WS Does Not Automatically Drop Empty Strings

~~~sql
SELECT
    CONCAT_WS(' | ', 'A', NULL::TEXT, 'C') AS skip_null,
    CONCAT_WS(' | ', 'A', ''::TEXT, 'C')   AS keep_empty,
    CONCAT_WS(' | ', NULL::TEXT, NULL::TEXT) AS all_missing,
    CONCAT_WS(NULL::TEXT, 'A', 'C') AS missing_separator;
~~~

In PostgreSQL:

| Expression | Result |
| --- | --- |
| CONCAT_WS(' | ', 'A', NULL, 'C') | **'A | C'** |
| CONCAT_WS(' | ', 'A', '', 'C') | **'A |  | C'** |
| CONCAT_WS(' | ', NULL, NULL) | **''** |
| CONCAT_WS(NULL, 'A', 'C') | **NULL** |

Distinguishing a **NULL component** from a **NULL separator** is essential when passing separators from variables or table columns.

## 7. Combining TRIM and NULLIF to Clean Components

In real data, a "no middle name" field might be stored as NULL, '', or '   '. If display requirements treat **empty and whitespace-only strings** as missing components, normalize them:

~~~sql
NULLIF(TRIM(middle_name), '')
~~~

Step-by-step meaning:

1. **TRIM(middle_name)** strips leading and trailing spaces according to PostgreSQL's default rules.
2. If the string becomes **''** after TRIM, **NULLIF(..., '')** returns **NULL**.
3. If it was NULL from the start, TRIM and NULLIF continue to return NULL.
4. CONCAT_WS will **skip** that NULL component when inserting separators.

Example:

~~~sql
SELECT
    NULLIF(TRIM(' Văn '), '') AS cleaned_name,
    NULLIF(TRIM('   '), '')   AS cleaned_spaces,
    NULLIF(TRIM(''), '')      AS cleaned_empty;
~~~

The results are **'Văn'**, **NULL**, and **NULL**.

### 7.1. Full Name Formula Without Extra Whitespace

~~~sql
SELECT
    person_id,
    CONCAT_WS(
        ' ',
        NULLIF(TRIM(family_name), ''),
        NULLIF(TRIM(middle_name), ''),
        NULLIF(TRIM(given_name), '')
    ) AS full_name
FROM concat_demo_people
ORDER BY person_id;
~~~

Results:

| person_id | Normalized full_name |
| ---: | --- |
| 1 | Nguyễn An |
| 2 | Trần Văn Bình |
| 3 | Chi |
| 4 | Phạm Mai |
| 5 | '' (empty string) |
| 6 | Đỗ Thị Linh |
| 7 | Võ Hải |

If you want Person 5 to have **full_name = NULL** instead of '', wrap the final result in NULLIF:

~~~sql
SELECT
    person_id,
    NULLIF(
        CONCAT_WS(
            ' ',
            NULLIF(TRIM(family_name), ''),
            NULLIF(TRIM(middle_name), ''),
            NULLIF(TRIM(given_name), '')
        ),
        ''
    ) AS full_name
FROM concat_demo_people
ORDER BY person_id;
~~~

With this approach, Person 5 receives **NULL**; the remaining names stay unchanged. Each NULL-handling step ties to a clear rule: **skip missing name parts**, **remove meaningless whitespace**, and **treat an entirely missing name as NULL**.

> Default TRIM is not a normalizer for all Unicode whitespace characters, such as all forms of non-breaking spaces. If data contains special characters, establish a cleaning method suited to your DBMS and application.

## 8. Displaying Missing Values: Skip, Replace, or Keep NULL?

A missing field should not always simply be skipped. Choose one of the following policies:

| Need | Suggested PostgreSQL Formula | If Component Is NULL |
| --- | --- | --- |
| Join available part | CONCAT('Family name: ', family_name) | Keeps prefix, omits name part |
| Require all parts | family_name || ' ' || given_name | Entire result is NULL |
| Join with separator, skip missing | CONCAT_WS(' ', family_name, given_name) | Keeps remaining parts without extra spaces from NULL |
| Replace missing with readable label | CONCAT('Phone: ', COALESCE(phone, '(none)')) | Displays '(none)' |
| Show label only if data exists | CASE WHEN phone IS NULL THEN NULL ELSE CONCAT('Phone: ', phone) END | Returns NULL |
| Treat empty string as missing | NULLIF(TRIM(phone), '') | NULL when empty or spaces only |

### 8.1. Phone Label Example

~~~sql
SELECT
    person_id,
    CONCAT(
        'Phone: ',
        COALESCE(NULLIF(TRIM(phone), ''), '(not provided)')
    ) AS phone_label
FROM concat_demo_people
ORDER BY person_id;
~~~

For Persons 2, 3, 5, 6, and 7, the label displays **'Phone: (not provided)'**. Person 4 with phone = '' also receives this label. Person 1 has a real phone number, so the label displays it.

Note: **COALESCE** does not strip empty strings on its own. If you only write **COALESCE(phone, '(not provided)')**, Person 4 with phone = '' is still considered non-NULL; the result is just 'Phone: '.

### 8.2. Avoiding Empty-Content Labels

In PostgreSQL, **CONCAT('Phone: ', NULL)** produces **'Phone: '**. This may be an undesirable display. If you only want to show the label when a phone number is present:

~~~sql
SELECT
    person_id,
    CASE
        WHEN NULLIF(TRIM(phone), '') IS NULL THEN NULL
        ELSE CONCAT('Phone: ', TRIM(phone))
    END AS phone_label
FROM concat_demo_people
ORDER BY person_id;
~~~

When phone is missing or empty, **phone_label = NULL**, while Person 1 gets a value like **'Phone: 0900000001'**. Using **CASE** fits when display policy is more complex than simply joining components.

## 9. Concatenating Multi-Part Addresses

Suppose a short address consists of **district** and **city**. We want a comma and space **only when both components have data**.

~~~sql
SELECT
    person_id,
    CONCAT_WS(
        ', ',
        NULLIF(TRIM(district), ''),
        NULLIF(TRIM(city), '')
    ) AS short_address
FROM concat_demo_people
ORDER BY person_id;
~~~

Typical results:

| person_id | short_address |
| ---: | --- |
| 1 | Ba Đình, Hà Nội |
| 2 | Đà Nẵng |
| 3 | Phú Hội, Huế |
| 4 | Quận 1 |
| 5 | '' |
| 6 | Quận 3, TP. Hồ Chí Minh |
| 7 | Huế |

Person 4 has city = NULL and district = 'Quận 1', so the result is just **'Quận 1'** without a trailing comma. Person 7 has district = '', normalized to NULL, leaving only **'Huế'**.

If the delivery workflow strictly requires both district and city, do not use this concatenated string to assume the address is **eligible for delivery**. Validate independently:

~~~sql
SELECT person_id
FROM concat_demo_people
WHERE NULLIF(TRIM(district), '') IS NOT NULL
  AND NULLIF(TRIM(city), '') IS NOT NULL
ORDER BY person_id;
~~~

The query above selects only people with **both components**. A **readable display string** and **complete data for business processing** are two separate requirements.

## 10. Concatenating Numbers, Dates, and Formatted Values

In reports, we often combine text with order IDs, quantities, monetary amounts, or dates. Pay attention to how non-text data types convert to text.

### 10.1. Concatenating IDs and Quantities

~~~sql
SELECT
    CONCAT('Customer #', person_id) AS customer_label
FROM concat_demo_people
ORDER BY person_id;
~~~

Results look like **'Customer #1'**, **'Customer #2'**, ... In PostgreSQL, CONCAT can convert numeric values to text.

For explicit typing when using ||:

~~~sql
SELECT
    'Customer #' || person_id::TEXT AS customer_label
FROM concat_demo_people
ORDER BY person_id;
~~~

When converting numeric codes to text, ensure **identifiers do not have leading zeros stripped because they were stored as numbers**. For example, code '0012' and number 12 may not be equivalent in business terms; if leading zeros matter, design code columns as strings from the start.

### 10.2. Formatting Dates

In PostgreSQL:

~~~sql
SELECT CONCAT(
    'Order date: ',
    TO_CHAR(DATE '2026-05-20', 'DD/MM/YYYY')
) AS order_date_label;
~~~

Result: **'Order date: 20/05/2026'**.

If you simply pass a DATE to CONCAT and rely on default type conversion, the representation may differ from user expectations or depend on configuration. **TO_CHAR** makes the desired format explicit in PostgreSQL; other systems have different functions and syntax.

### 10.3. Formatting Currency

~~~sql
SELECT
    CONCAT(
        'Amount: ',
        TO_CHAR(250000::NUMERIC, 'FM999,999,999'),
        ' VND'
    ) AS amount_label;
~~~

Under this example's formatting specification, the expected result is **'Amount: 250,000 VND'**. Separators and locale settings can affect number rendering on other systems; internationalized applications usually format currency in the presentation layer.

**Do not store monetary amounts as strings already concatenated with units** if you still need SUM, AVG, or numeric ORDER BY. Keep monetary data in **NUMERIC/DECIMAL** columns, and build display labels at query time or in the application.

## 11. Comparing CONCAT and String Concatenation Across SQL Dialects

The same SQL statement can produce different results depending on the **DBMS**. Here is a key comparison table:

| DBMS | Common String Concatenation | CONCAT('A', NULL, 'B') | Operator Concatenation with NULL | Join with Separator Function |
| --- | --- | --- | --- | --- |
| **PostgreSQL 15+** | **||**, CONCAT | **'AB'**; skips NULL | **||** returns NULL | **CONCAT_WS** skips NULL components |
| **MySQL 8.0** | **CONCAT** | **NULL** if any argument is NULL | **||** defaults to logical OR, not string concatenation | **CONCAT_WS** skips NULL components |
| **SQL Server (modern)** | **CONCAT**, **+** operator | **'AB'**; treats NULL as empty string | **+** returns NULL when joining with NULL under modern rules | **CONCAT_WS** available since SQL Server 2017 |
| **SQLite 3.44+** | **||**, CONCAT | **'AB'**; skips NULL | **||** returns NULL | **CONCAT_WS** in supported versions |
| **Oracle Database** | **||**, two-argument CONCAT | **Invalid** with three arguments in CONCAT | **||** has specific NULL semantics: joining a non-NULL value with NULL can retain the non-NULL part | Do not assume CONCAT_WS exists like in PostgreSQL |

**Version notes:** SQLite added **concat()** and **concat_ws()** in newer versions starting at **3.44.0**; older versions mainly use **||**, **COALESCE**, or extensions. MySQL has a special SQL mode **PIPES_AS_CONCAT** that makes **||** act as string concatenation; do not rely on this mode when writing portable SQL. For SQL Server, verify concatenation syntax and behavior against the actual version, especially when migrating legacy code using the **+** operator.

### 11.1. PostgreSQL: CONCAT Skips NULL, || Propagates NULL

~~~sql
SELECT
    CONCAT('A', NULL::TEXT, 'B') AS via_function,
    'A' || NULL::TEXT || 'B'     AS via_operator;
~~~

Results: **via_function = 'AB'**, **via_operator = NULL**.

### 11.2. MySQL 8.0: CONCAT Returns NULL if Any Argument Is NULL

~~~sql
SELECT
    CONCAT('A', NULL, 'B') AS via_function,
    CONCAT_WS('-', 'A', NULL, 'B') AS via_separator;
~~~

MySQL results: **via_function = NULL**, **via_separator = 'A-B'**.

To explicitly replace NULL with an empty string:

~~~sql
SELECT CONCAT('A', COALESCE(NULL, ''), 'B') AS text_value;
~~~

Result: **'AB'**. This is one reason why, when porting queries from PostgreSQL to MySQL, you must audit every **CONCAT** call involving nullable columns.

### 11.3. SQL Server: CONCAT and the + Operator

~~~sql
SELECT
    CONCAT('A', CAST(NULL AS VARCHAR(20)), 'B') AS via_function,
    'A' + CAST(NULL AS VARCHAR(20)) + 'B'       AS via_operator,
    CONCAT_WS('-', 'A', CAST(NULL AS VARCHAR(20)), 'B')
        AS via_separator;
~~~

In modern SQL Server, the results are **'AB'**, **NULL**, and **'A-B'**, respectively. The **+** operator can concatenate strings, but it is also the numeric addition operator; watch **data types** to avoid accidental numeric addition or type-conversion errors.

In SQL Server 2017 and later, **CONCAT_NULL_YIELDS_NULL** is always ON under supported behavior; do not design new statements around turning this setting off as seen in very old code.

### 11.4. SQLite: || and CONCAT Differ

In SQLite **3.44.0 and later**:

~~~sql
SELECT
    concat('A', NULL, 'B') AS via_function,
    'A' || NULL || 'B'     AS via_operator,
    concat_ws('-', 'A', NULL, 'B') AS via_separator;
~~~

The results are **'AB'**, **NULL**, and **'A-B'**, respectively.

If using an older SQLite build without concat functions, you can use:

~~~sql
SELECT 'A' || COALESCE(NULL, '') || 'B' AS text_value;
~~~

However, joining with optional separators is more complex than CONCAT_WS; it usually requires CASE or data normalization.

### 11.5. Oracle: Empty Strings and NULL Have Special Rules

In Oracle Database, the standard **CONCAT** function takes **two arguments**:

~~~sql
SELECT CONCAT('A', 'B') AS text_value
FROM dual;
~~~

To join multiple components, **||** is commonly used:

~~~sql
SELECT 'A' || NULL || 'B' AS text_value
FROM dual;
~~~

In current Oracle behavior, the result is **'AB'**; a NULL on one side does not necessarily turn the whole || expression into NULL as in PostgreSQL. Additionally, Oracle typically treats an empty string **''** as **NULL** in standard string types. This is a major difference when migrating queries using CONCAT/||, COALESCE, or empty-string checks.

### There Is No Single CONCAT Rule Across All SQL Dialects

Therefore, when reading a statement from another project, identify the **DBMS name and version** before predicting the output:

~~~sql
CONCAT('A', nullable_column, 'B')
~~~

On PostgreSQL, the result still includes A and B when nullable_column is NULL. On MySQL, the entire result can become NULL. Behavior cannot be inferred from the function name alone.

## 12. CONCAT and WHERE Conditions

String concatenation is not just for display; sometimes queries filter or compare using the concatenated result. In such cases, **NULL policy becomes part of the WHERE predicate**.

PostgreSQL example:

~~~sql
SELECT person_id
FROM concat_demo_people
WHERE family_name || ' ' || given_name = 'Nguyễn An';
~~~

The query selects **Person 1** because both family_name and given_name have values. However:

~~~sql
SELECT person_id
FROM concat_demo_people
WHERE family_name || ' ' || middle_name || ' ' || given_name
      = 'Nguyễn An';
~~~

does not select Person 1 because middle_name = NULL turns the entire **||** expression into NULL, comparing with 'Nguyễn An' yields UNKNOWN, and WHERE keeps only TRUE.

To skip missing components:

~~~sql
SELECT person_id
FROM concat_demo_people
WHERE CONCAT_WS(
    ' ',
    NULLIF(TRIM(family_name), ''),
    NULLIF(TRIM(middle_name), ''),
    NULLIF(TRIM(given_name), '')
) = 'Nguyễn An';
~~~

This query selects Person 1.

**However, when the goal is filtering by an individual field**, such as family_name = 'Nguyễn', prefer comparing the **source column directly** whenever possible. Wrapping a column inside a function in WHERE can prevent a regular index on that column from being used effectively.

### 12.1. CONCAT Can Produce an Empty String When All Columns Are NULL

~~~sql
SELECT person_id
FROM concat_demo_people
WHERE CONCAT_WS(' ', family_name, middle_name, given_name) = '';
~~~

In PostgreSQL, the result can include **Person 5**, even though they have no name components at all. If the application treats empty strings as "no name", clarify with NULLIF:

~~~sql
SELECT person_id
FROM concat_demo_people
WHERE NULLIF(
    CONCAT_WS(' ', family_name, middle_name, given_name),
    ''
) IS NULL;
~~~

This prevents confusing a function-generated empty string with real name data.

## 13. String Concatenation with COUNT, GROUP BY, and DISTINCT

Aggregate functions and deduplication have their own NULL handling. When a concatenation expression **turns NULL into an empty string**, counts and groups can change.

In PostgreSQL:

~~~sql
SELECT
    COUNT(*) AS all_people,
    COUNT(family_name) AS known_family_names,
    COUNT(CONCAT(family_name, given_name)) AS concat_count,
    COUNT(family_name || given_name) AS operator_count
FROM concat_demo_people;
~~~

With the sample table:

| all_people | known_family_names | concat_count | operator_count |
| ---: | ---: | ---: | ---: |
| 7 | 5 | 7 | 5 |

Explanation:

- **COUNT(*)** counts all seven people.
- **COUNT(family_name)** skips the two rows with family_name = NULL (Persons 3 and 5), leaving **5**.
- **COUNT(CONCAT(family_name, given_name)) = 7** because PostgreSQL's CONCAT returns an empty string (not NULL) even when all arguments are NULL.
- **COUNT(family_name || given_name) = 5** because the result is NULL when either component is missing.

To count only people with a **non-empty display name**, combine with NULLIF:

~~~sql
SELECT COUNT(
    NULLIF(
        CONCAT_WS(
            ' ',
            NULLIF(TRIM(family_name), ''),
            NULLIF(TRIM(middle_name), ''),
            NULLIF(TRIM(given_name), '')
        ),
        ''
    )
) AS people_with_display_name
FROM concat_demo_people;
~~~

Result: **6**, because Person 5 has no name components.

### 13.1. GROUP BY on Concatenated Strings Can Merge Distinct Cases

~~~sql
SELECT
    CONCAT_WS(', ',
        NULLIF(TRIM(district), ''),
        NULLIF(TRIM(city), '')
    ) AS short_address,
    COUNT(*) AS people_count
FROM concat_demo_people
GROUP BY 1
ORDER BY people_count DESC, short_address;
~~~

Rows with different source components that combine into the **same display string** are grouped together. This can be useful for display reports, but can also blur distinctions between different underlying cases.

**Do not use concatenated names or concatenated addresses as unique identifiers** when source components may collide or be missing.

## 14. STRING_AGG Differs from CONCAT

**CONCAT** and **CONCAT_WS** join values **within the same row or expression**. To join data **across multiple rows** into one string, PostgreSQL provides **STRING_AGG**.

Example joining the display names of all people who have a name:

~~~sql
WITH names AS (
    SELECT
        person_id,
        NULLIF(
            CONCAT_WS(
                ' ',
                NULLIF(TRIM(family_name), ''),
                NULLIF(TRIM(middle_name), ''),
                NULLIF(TRIM(given_name), '')
            ),
            ''
        ) AS full_name
    FROM concat_demo_people
)
SELECT STRING_AGG(full_name, '; ' ORDER BY person_id) AS name_list
FROM names;
~~~

In PostgreSQL, **STRING_AGG** ignores NULL input values; thus Person 5 does not contribute an empty string to the list. The ordered result list is:

~~~text
Nguyễn An; Trần Văn Bình; Chi; Phạm Mai; Đỗ Thị Linh; Võ Hải
~~~

**STRING_AGG** is a multi-row aggregate function, whereas **CONCAT_WS** joins multiple arguments. Other DBMSs may use names like **GROUP_CONCAT** or **LISTAGG** with their own syntax and ordering rules. Do not use CONCAT as a substitute for multi-row aggregation.

## 15. Avoid Concatenating Multi-Column Keys into Ambiguous Strings

A dangerous mistake is building a "composite key" by concatenating values without unambiguous encoding or structure:

~~~sql
SELECT
    CONCAT('ab', 'c') AS key_one,
    CONCAT('a', 'bc') AS key_two;
~~~

Both produce **'abc'**, even though the two original pairs differ. Adding a separator does not always solve this completely:

~~~sql
SELECT
    CONCAT_WS('|', 'a|b', 'c') AS key_one,
    CONCAT_WS('|', 'a', 'b|c') AS key_two;
~~~

Both can become **'a|b|c'** because the data itself contains the separator character. NULL and '' can also collapse into the same value when using a NULL-skipping CONCAT.

When you need to uniquely identify a **pair (customer_id, order_date)** or **(order_id, product_id)**, use the original columns:

~~~sql
-- Illustrates composite key comparison on systems supporting row values:
WHERE (order_id, product_id) = (1001, 102)
~~~

Or use:

~~~sql
WHERE order_id = 1001 AND product_id = 102
~~~

And during table design, use **PRIMARY KEY (order_id, product_id)** or **UNIQUE** on the exact column combination. Only use a derived string key if you have unambiguous encoding, explicit NULL handling, and proper uniqueness enforcement.

## 16. Performance and Indexing Considerations

String concatenation functions can be evaluated per row during SELECT, WHERE, or ORDER BY. For small datasets, the cost is usually negligible; for large tables or repeated expressions, evaluate carefully.

### 16.1. Filter on Source Columns When Possible

If you want to find people with family name Nguyễn:

~~~sql
SELECT person_id
FROM concat_demo_people
WHERE family_name = 'Nguyễn';
~~~

This condition expresses the exact field being searched and can be supported by an appropriate index on **family_name**. In contrast, the condition:

~~~sql
WHERE CONCAT_WS(' ', family_name, given_name) = 'Nguyễn An'
~~~

must evaluate a **concatenated expression**, which may not directly leverage a standard index on family_name. If the application frequently searches by full name, consider an **expression index**, a normalized search column, or a text-search strategy depending on the DBMS.

### 16.2. Not Every Expression Can Be Used in a Generated Column or Expression Index

In PostgreSQL, expressions for **generated columns** and **expression indexes** require functions to be **IMMUTABLE**. **CONCAT/CONCAT_WS** in PostgreSQL are not marked IMMUTABLE, because converting some data types to text can depend on settings; therefore **you cannot blindly use them directly** in expressions requiring IMMUTABLE.

When creating a searchable field in the schema, verify the **source column types, functions used, and PostgreSQL version rules**. A pure text formula using appropriate operators and functions may be an alternative, or the application update workflow can maintain a normalized column when required by business logic.

### 16.3. Portability and Inspecting Execution Plans

In MySQL, SQL Server, SQLite, and PostgreSQL, indexes on expressions or computed columns have different syntax and constraints. Optimization cannot be decided from the CONCAT function name alone. For critical queries, inspect **EXPLAIN** or the corresponding execution plan on **real data and the target DBMS**.

## 17. Never Use CONCAT to Assemble SQL Statements from User Input

CONCAT only produces **text values**. Using it to build dynamic SQL from untrusted input can introduce quoting errors or **SQL injection** vulnerabilities.

Conceptual example **never to use** in an application:

~~~text
sql = "SELECT * FROM customers WHERE email = '" + userInput + "'"
~~~

Instead of concatenating input into a query string, applications should use **prepared statements / parameterized queries**:

~~~sql
SELECT *
FROM customers
WHERE email = ?;
~~~

The **?** placeholder is common in JDBC and many libraries; PostgreSQL across other interfaces may use **$1** or framework binding syntax. The goal is for the **driver to pass values separately from SQL structure**, without manually adding quotes and concatenating strings.

This does not prevent using CONCAT **inside a valid query** to generate display labels. Just never confuse "concatenating data" with "constructing executable SQL code".

## 18. Common Pitfalls

| Symptom or Misconception | Cause | Fix |
| --- | --- | --- |
| Joining a name with || yields NULL even when family and given names exist | One component in the chain is NULL | Use CONCAT_WS or COALESCE per display rules |
| CONCAT produces two consecutive spaces | Fixed space arguments were placed around a NULL component | Use CONCAT_WS so separators appear only between kept parts |
| CONCAT_WS still creates extra separators | Component is '' instead of NULL | Use NULLIF(TRIM(col), '') before joining |
| CONCAT_WS returns '' when all values are NULL | Function skips all NULL components | Wrap result with NULLIF(..., '') if NULL is desired |
| CONCAT returns NULL in MySQL while PostgreSQL returns text | NULL behavior differs by dialect | Use CONCAT_WS or COALESCE; verify on target DBMS |
| Using || in MySQL fails to concatenate strings | || defaults to logical OR in default mode | Use CONCAT/CONCAT_WS |
| Using + in PostgreSQL to join text | PostgreSQL uses || for string concatenation | Use || or CONCAT |
| COUNT(CONCAT(...)) is unexpectedly high | Function can return '' instead of NULL | Define what counts as "present"; consider NULLIF |
| Result is just 'Phone: ' | CONCAT skipped NULL phone but kept the prefix | Use CASE or COALESCE with a missing-data label |
| Concatenating dates produces unexpected format | Implicit date-to-string conversion uses default format | Use the dialect's formatting function |
| Two different key pairs produce the same string | Unencoded concatenation, unsafe separator | Keep composite keys as original columns |
| Queries filtering on concatenated strings are slow | Expression in WHERE may bypass column indexes | Filter on source columns; consider specialized indexes |
| Trying to use CONCAT_WS in a PostgreSQL generated column | Function does not meet IMMUTABLE requirement | Design an appropriate formula or alternative |
| Concatenating user input into dynamic SQL | Syntax bugs and SQL injection risk | Use parameterized queries |

## 19. Practice Exercises

Use the **concat_demo_people** temporary table created in Section 3 with PostgreSQL:

1. Predict the results of **'A' || NULL::TEXT || 'B'**, **CONCAT('A', NULL::TEXT, 'B')**, and **CONCAT_WS('-', 'A', NULL::TEXT, 'B')**, then run SELECT to verify.
2. Use the **||** operator to join family_name, middle_name, and given_name with spaces. Which people receive NULL, and why?
3. Rewrite Exercise 2 using **CONCAT** while still passing spaces as arguments. What happens for Persons 1 and 3?
4. Use **CONCAT_WS(' ', ...)** to join the names. Explain why Person 4 can still show two spaces.
5. Combine **NULLIF(TRIM(col), '')** with CONCAT_WS to build names without extra spaces. For Person 5, decide whether the result should be NULL or '', and write the appropriate formula.
6. Create a result column **phone_label** showing the phone number if present; if missing or whitespace-only, display **'(not provided)'**.
7. Build **short_address** from district and city, separated by **', '**; avoid extra commas when one part is missing.
8. Count how many people have **at least one non-empty name component**. Do not count Person 5.
9. Use **STRING_AGG** to build a list of normalized full names, separated by a semicolon and space, ordered by person_id.
10. Compare the results of **CONCAT(NULL, NULL)** vs. **NULL::TEXT || NULL::TEXT** in PostgreSQL.
11. Write a statement joining text with a customer number to produce **'Customer #7'**. Do it both with CONCAT and with || using an explicit cast.
12. Given two pairs **('ab','c')** and **('a','bc')**, demonstrate why CONCAT is unsafe for creating unique composite keys, then suggest how to compare the two columns properly.
13. Write a query using **CASE**: if phone is missing or empty, phone_label = NULL; if present, phone_label starts with **'Phone: '**.
14. Port the expression **CONCAT('A', nullable_col, 'B')** from PostgreSQL to MySQL so that it **preserves A and B when nullable_col is NULL**.
15. In SQL Server, compare **CONCAT('A', NULL, 'B')** and **'A' + CAST(NULL AS VARCHAR(10)) + 'B'**.
16. Check which SQLite version you are using and choose how to concatenate strings with NULL: **concat()** if supported, or **|| + COALESCE** on older versions.
17. Explain why **COALESCE(phone, 'N/A')** does not handle phone = '', and why **NULLIF(TRIM(phone), '')** is useful.

## 20. Self-Check Questions

**Question 1:** In PostgreSQL, do **CONCAT('A', NULL, 'B')** and **'A' || NULL || 'B'** return the same result?

**Answer:** **No.** CONCAT skips NULL and returns **'AB'**; the || operator turns the entire string into **NULL**.

**Question 2:** Does CONCAT_WS skip empty strings?

**Answer:** **No.** It skips **NULL**, whereas **''** still participates in concatenation and can produce consecutive separators. Use **NULLIF(TRIM(x), '')** if empty strings should be treated as missing.

**Question 3:** In PostgreSQL, what does CONCAT(NULL, NULL) return?

**Answer:** **The empty string ''**, not NULL.

**Question 4:** Should two-part names with extra internal spaces be fixed by wrapping the final concatenated string in TRIM?

**Answer:** Outer TRIM only removes **leading and trailing** spaces and does not fix extra spaces **in the middle**. Clean each component individually and then use CONCAT_WS to join them.

**Question 5:** Why can using CONCAT(a, b) as a composite key be unsafe?

**Answer:** Two different combinations such as **('ab','c')** and **('a','bc')** both produce **'abc'**, causing collisions. Keep both columns as the composite key.

**Question 6:** Does MySQL 8.0 necessarily give the same result as PostgreSQL when running CONCAT('A', NULL, 'B')?

**Answer:** **No.** MySQL normally returns **NULL** if any CONCAT argument is NULL, whereas PostgreSQL skips NULL.

**Question 7:** When joining values from multiple rows into a single string, should you use CONCAT or STRING_AGG in PostgreSQL?

**Answer:** **STRING_AGG** aggregates multiple rows; CONCAT joins multiple arguments into a single expression per row.

## 21. Key Takeaways

**CONCAT and string concatenation do not share a single NULL rule across all SQL systems.** In PostgreSQL, **CONCAT skips NULL**, whereas **|| propagates NULL to the entire result**. **CONCAT_WS** inserts separators properly between non-NULL components, but **does not automatically drop empty strings**. Combining **TRIM**, **NULLIF**, and **COALESCE** gives you control over missing data, extra spaces, and fallback labels.

When using SQL across multiple DBMSs, check the **dialect and version** before porting statements: **MySQL CONCAT** can return NULL when any argument is NULL; **SQL Server CONCAT** skips NULL while the **+** operator has its own rules; **SQLite** depends on version function support; and **Oracle** has distinct behavior for empty strings and NULL.

Finally, keep structured data in **the proper columns and data types**. String concatenation is great for **display**, not a replacement for composite keys, validation on original columns, or parameterized queries.
