# Querying JSON Paths and Distinguishing Missing Keys from JSON null

In a relational database, a JSON column often holds flexibly structured data: user profiles, configurations, order details, event payloads, API responses, or extension attributes. Unlike fixed SQL columns, **a JSON attribute can exist with a value, not exist at all, or exist with a `null` value**.

The following three payloads look very similar, yet they do not share the same meaning:

```json
{"profile": {"phone": "0901234567"}}
```

```json
{"profile": {"phone": null}}
```

```json
{"profile": {}}
```

The first case contains a phone number. The second case has **the `phone` key present** with a **JSON `null`** value. The third case **is missing the `phone` key**. And that does not even include the case where the entire column in the database is **SQL `NULL`**, or where the `phone` attribute contains the literal text string `"null"`.

A query that only extracts values as text can cause distinct cases **to collapse into SQL NULL**. If the application uses that result to decide "do not update," "clear the value," "keep the old value," or "entered but unverified," the mistake will corrupt business data.

> **Golden rule:** when you need to distinguish a **missing key** from a **key with JSON `null`**, do not read text with `->>` or `#>>` alone. Check **path/key existence** or preserve the JSON representation before converting to SQL types.

This lesson belongs to **Database SQL → Extended Data Types**. The primary hands-on section uses **PostgreSQL `jsonb`**, covering `->`, `->>`, `#>`, `#>>`, `?`, `jsonb_typeof`, JSONPath, and update operations. Later sections compare MySQL, SQL Server, SQLite, and Oracle, and cover data types, indexes, PATCH API correctness, and practice exercises.

## 1. Five states that must be named clearly

When reading an attribute in JSON, there are at least five scenarios:

| Scenario | Example | Business question |
| --- | --- | --- |
| **Key exists, has a value** | `{"phone":"0901"}` | What is the value? |
| **Key exists, holds JSON null** | `{"phone":null}` | Did the sender intentionally leave it blank/clear it/mark it unknown? |
| **Key does not exist** | `{}` | Did the sender omit this field? |
| **Entire SQL column is NULL** | `payload IS NULL` | Is there no JSON document in this row? |
| **Key holds string "null"** | `{"phone":"null"}` | These are four characters n-u-l-l, not null |

There are also additional values often confused with null/missing:

```json
{"count": 0, "active": false, "name": "", "tags": [], "options": {}}
```

`0`, `false`, empty string `""`, empty array `[]`, and empty object `{}` are all **present JSON values**. They are not equivalent to a missing key or JSON null.

### 1.1. Example: contact info update API

Suppose the system receives three requests:

```json
{"display_name": "An"}
```

```json
{"display_name": "An", "phone": null}
```

```json
{"display_name": "An", "phone": ""}
```

Depending on the API contract:

- **Missing `phone`:** may mean "keep the existing phone number unchanged."
- **`phone: null`:** may mean "clear the number," "not provided," or "mark as unknown."
- **`phone: ""`:** is an explicitly sent empty string; validation may reject it or store it as requested.

The database cannot guess business intent on its own. What it helps us do is **accurately identify the data state** so the application can enforce the contract.

### 1.2. SQL NULL is not JSON null

In PostgreSQL:

```sql
SELECT
    NULL::jsonb AS sql_null_document,
    'null'::jsonb AS json_null_document,
    '"null"'::jsonb AS json_string_null;
```

The three expressions are, respectively:

1. **SQL NULL** of type `jsonb`, meaning there is no SQL value for the column/expression.
2. **A JSON null value** stored inside a `jsonb` value that is **not SQL NULL**.
3. **A JSON string value** containing the four characters `null`.

Remember to distinguish three layers: **SQL value → JSON document → field/path inside JSON**.

## 2. PostgreSQL: how do json and jsonb differ?

PostgreSQL provides two primary types for storing JSON:

| Type | General characteristics | Common use cases |
| --- | --- | --- |
| `json` | Preserves input JSON text closer to the original representation; validates JSON syntax | When original formatting or specific input characteristics must be preserved |
| `jsonb` | Stores parsed binary representation; supports rich operators and GIN indexes | Most JSON querying, filtering, and structural updates in PostgreSQL |

`jsonb` does not preserve object key ordering from the input text and does not retain all formatting details. When an object text contains **duplicate keys**, `jsonb` keeps only one corresponding value according to PostgreSQL's rules (typically the last value). Therefore, any workflow needing to detect duplicate JSON keys must do so before data is normalized into `jsonb`.

In this lesson, we use `jsonb` to access `?`, `@>`, `jsonb_set`, and index support.

### 2.1. JSON object and JSON array are two different structures

```json
{"contact": {"phone": null}}
```

is an object with key `contact`.

```json
[{"phone": null}, {"phone": "0901"}]
```

is an array of two objects. Indexing an array or querying it via JSONPath differs from accessing an object by key. Never assume every document has a root object or that `profile` is always an object.

### 2.2. JSON null is still a valid jsonb value

```sql
SELECT
    'null'::jsonb IS NULL AS json_null_is_sql_null,
    NULL::jsonb IS NULL AS sql_null_is_sql_null,
    jsonb_typeof('null'::jsonb) AS json_null_type,
    jsonb_typeof('"null"'::jsonb) AS json_string_type;
```

Logical results:

| Column | Result |
| --- | --- |
| `json_null_is_sql_null` | `false` |
| `sql_null_is_sql_null` | `true` |
| `json_null_type` | `null` (text string naming the JSON type) |
| `json_string_type` | `string` |

Notably, `jsonb_typeof('null'::jsonb)` returns **text `'null'`**, whereas `jsonb_typeof(NULL::jsonb)` returns **SQL NULL**. This forms the foundation of many state-distinction techniques below.

## 3. Creating a practice dataset covering every state

Run this in a PostgreSQL session. `TEMP` tables exist for the current session and require no changes to application schemas.

```sql
CREATE TEMP TABLE demo_json_records (
    record_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    description TEXT NOT NULL,
    payload JSONB
);

INSERT INTO demo_json_records
    (record_id, tenant_id, description, payload)
VALUES
    (
        1, 10, 'Email has value, phone is JSON null',
        '{
          "profile": {
            "email": "an@example.com",
            "phone": null,
            "preferences": {"theme": "dark", "alerts": false}
          },
          "tags": ["vip", "new"],
          "note": ""
        }'::jsonb
    ),
    (
        2, 10, 'Email is JSON null',
        '{
          "profile": {
            "email": null,
            "phone": "0912345678",
            "preferences": {}
          },
          "tags": []
        }'::jsonb
    ),
    (
        3, 10, 'Has profile, missing email',
        '{
          "profile": {"name": "Chi"},
          "tags": null
        }'::jsonb
    ),
    (
        4, 10, 'Profile is JSON null',
        '{"profile": null}'::jsonb
    ),
    (
        5, 10, 'Missing profile',
        '{"tags": []}'::jsonb
    ),
    (
        6, 10, 'Entire column is SQL NULL',
        NULL::jsonb
    ),
    (
        7, 10, 'Entire document is JSON null',
        'null'::jsonb
    ),
    (
        8, 10, 'Email is string null, phone is empty string',
        '{
          "profile": {
            "email": "null",
            "phone": "",
            "preferences": {"theme": null}
          },
          "tags": ["null", null]
        }'::jsonb
    ),
    (
        9, 10, 'Email has wrong boolean type',
        '{
          "profile": {"email": false},
          "price": 0,
          "active": false
        }'::jsonb
    ),
    (
        10, 10, 'Root is a JSON array',
        '[]'::jsonb
    ),
    (
        11, 10, 'Root is a JSON string',
        '"hello"'::jsonb
    ),
    (
        12, 10, 'Email is in a different nested branch',
        '{
          "profile": {
            "contact": {"email": "nested@example.com"}
          },
          "items": [
            {"sku": "A", "qty": 2},
            {"sku": "B", "qty": null}
          ]
        }'::jsonb
    ),
    (
        13, 20, 'Different tenant with email null',
        '{"profile": {"email": null}}'::jsonb
    );
```

Inspect the list:

```sql
SELECT
    record_id,
    tenant_id,
    description,
    jsonb_typeof(payload) AS root_json_type
FROM demo_json_records
ORDER BY record_id;
```

Important cases:

| record_id | Direct `profile.email` status |
| ---: | --- |
| 1 | Key present, string type, value `"an@example.com"` |
| 2 | Key present, JSON null |
| 3 | `profile` present but missing key `email` |
| 4 | `profile` is JSON null, not an object with an email key |
| 5 | Missing key `profile` |
| 6 | Entire `payload` column is SQL NULL |
| 7 | Root `payload` is JSON null |
| 8 | Key present, string type, value `"null"` |
| 9 | Key present, boolean type, value `false` |
| 10 | Root is array `[]` |
| 11 | Root is string `"hello"` |
| 12 | No direct `profile.email`, only `profile.contact.email` |
| 13 | JSON null like record 2, but belongs to tenant 20 |

**Why include tenant 20?** When designing JSON filters in a multi-tenant application, you must still filter `tenant_id` using relational columns/authorization controls. JSONPath does not protect data access on its own.

## 4. PostgreSQL operators: `->`, `->>`, `#>`, `#>>`

### 4.1. Extracting an element as JSON: `->`

```sql
SELECT
    record_id,
    payload -> 'profile' AS profile_json,
    payload -> 'profile' -> 'email' AS email_json
FROM demo_json_records
WHERE tenant_id = 10
ORDER BY record_id;
```

`->` returns a JSON/JSONB value, preserving the element's **JSON type**. If the key does not exist or the structure does not match, the lookup returns **SQL NULL**. If the key exists and holds JSON null, the result is the **value `'null'::jsonb`**, not SQL NULL.

Example for record 2:

```sql
SELECT
    payload -> 'profile' -> 'email' AS email_json,
    (payload -> 'profile' -> 'email') IS NULL AS is_sql_null,
    jsonb_typeof(payload -> 'profile' -> 'email') AS json_type
FROM demo_json_records
WHERE record_id = 2;
```

Logically:

- `email_json` is **JSON null**.
- `is_sql_null` = **false**.
- `json_type` = text string **`'null'`**.

For record 3, the path `profile.email` lacks the `email` key, so `email_json` is **SQL NULL** and `jsonb_typeof(...)` is also **SQL NULL**.

### 4.2. Extracting a value as text: `->>`

```sql
SELECT
    record_id,
    payload -> 'profile' ->> 'email' AS email_text
FROM demo_json_records
WHERE record_id IN (1, 2, 3, 8, 9)
ORDER BY record_id;
```

Interpretation:

| ID | Original JSON at `profile.email` | `->>` returns |
| ---: | --- | --- |
| 1 | `"an@example.com"` | text `an@example.com` |
| 2 | JSON `null` | **SQL NULL** |
| 3 | Missing key | **SQL NULL** |
| 8 | JSON string `"null"` | text `null`, **not SQL NULL** |
| 9 | JSON boolean `false` | text `false` |

**This is the core trap:** `->>` collapses "missing key" and "JSON null" into SQL NULL. If you select only `email_text`, you lose whether the customer **omitted email** or **sent email: null**.

Furthermore, `->>` also converts numbers, booleans, and other JSON values into text whenever possible. Do not infer JSON types solely from the returned string.

### 4.3. Multi-level paths: `#>` and `#>>`

`#>` accepts a `text[]` path and returns JSONB:

```sql
SELECT
    record_id,
    payload #> '{profile,email}' AS email_json,
    payload #>> '{profile,email}' AS email_text
FROM demo_json_records
WHERE record_id IN (1, 2, 3, 8)
ORDER BY record_id;
```

These are two ways to traverse the same path with different return types:

```sql
payload -> 'profile' -> 'email'
payload #> '{profile,email}'
```

and:

```sql
payload -> 'profile' ->> 'email'
payload #>> '{profile,email}'
```

When querying deep paths, `#>` or `#>>` can be cleaner to read than long chains of arrows. However, they **do not perform presence checking** any differently from the rules just described.

### 4.4. Accessing array elements by index

In PostgreSQL, integer indexes can be used with `->`:

```sql
SELECT
    payload -> 'items' -> 0 AS first_item,
    payload -> 'items' -> 0 ->> 'sku' AS first_sku,
    payload #> '{items,1,qty}' AS second_qty_json
FROM demo_json_records
WHERE record_id = 12;
```

Result:

- `first_item` is JSON object `{"sku":"A","qty":2}`.
- `first_sku` is text `A`.
- `second_qty_json` is **JSON null**, because the second element has key `qty` with value null.

Array indexes start at **0**. Accessing a non-existent index or mismatched structure with this operator returns SQL NULL rather than creating an empty object.

### 4.5. Quick reference table

| Operator | Second operand | Result | Example |
| --- | --- | --- | --- |
| `->` | Text key or integer index | JSON/JSONB | `payload -> 'profile'` |
| `->>` | Text key or integer index | SQL text | `payload ->> 'active'` |
| `#>` | `text[]` path | JSON/JSONB | `payload #> '{profile,email}'` |
| `#>>` | `text[]` path | SQL text | `payload #>> '{profile,email}'` |

## 5. Comparing SQL NULL, JSON null, missing key, and string "null"

The following query directly shows the differences:

```sql
SELECT
    record_id,
    (payload #> '{profile,email}') IS NULL
        AS path_result_is_sql_null,
    (payload #> '{profile,email}') = 'null'::jsonb
        AS path_is_json_null,
    jsonb_typeof(payload #> '{profile,email}')
        AS path_json_type,
    payload #>> '{profile,email}'
        AS path_text
FROM demo_json_records
WHERE record_id IN (1, 2, 3, 6, 8, 9)
ORDER BY record_id;
```

Logical column values:

| ID | `IS NULL` on `#>` | `= 'null'::jsonb` | `jsonb_typeof` | `#>>` |
| ---: | --- | --- | --- | --- |
| 1 | false | false | `string` | `an@example.com` |
| 2 | false | **true** | `null` (text) | **SQL NULL** |
| 3 | **true** | **SQL NULL/UNKNOWN** | **SQL NULL** | **SQL NULL** |
| 6 | **true** | **SQL NULL/UNKNOWN** | **SQL NULL** | **SQL NULL** |
| 8 | false | false | `string` | `null` (text) |
| 9 | false | false | `boolean` | `false` (text) |

### 5.1. What does `IS NULL` on a JSON path detect?

```sql
WHERE payload #> '{profile,email}' IS NULL
```

returns rows where the lookup yields **SQL NULL**: missing key, mismatched intermediate structure, or SQL NULL payload column. It **does not** match rows where the path holds JSON null.

If your goal is "missing `email` key inside an existing `profile` object," the condition above is **too broad**: it also matches rows missing `profile`, root JSON null, or SQL NULL payload.

### 5.2. Comparing against JSON null

```sql
WHERE payload #> '{profile,email}' = 'null'::jsonb
```

selects rows where the path actually returns a **JSON null value**. In the sample data for tenant 10, that is **record 2**. Across all tenants, it adds **record 13**.

### 5.3. String "null" differs from JSON null

```sql
SELECT
    '"null"'::jsonb = 'null'::jsonb AS equal_json_values,
    jsonb_typeof('"null"'::jsonb) AS string_type,
    jsonb_typeof('null'::jsonb) AS null_type;
```

Result `equal_json_values = false`. Do not write:

```sql
WHERE payload #>> '{profile,email}' = 'null'
```

to find JSON null: that matches **the literal text `'null'`**, i.e., record 8 in the lab data, not record 2.

### 5.4. Explicitly matching an entire SQL NULL document

```sql
SELECT record_id
FROM demo_json_records
WHERE payload IS NULL;
-- Record 6.
```

Do not use `payload = 'null'::jsonb` to find SQL NULL: that expression looks for a **JSON null root**.

## 6. Using the `?` operator to check key existence

In PostgreSQL, `?` checks whether a **top-level object key** or **top-level array string element** exists in a `jsonb` value.

Example:

```sql
SELECT
    record_id,
    payload ? 'profile' AS has_profile_key
FROM demo_json_records
WHERE tenant_id = 10
ORDER BY record_id;
```

For object roots:

- Records 1–4, 8–9, 12 have the `profile` key.
- Record 5 is missing `profile`.
- Record 6 has SQL NULL payload, so `payload ? 'profile'` returns **SQL NULL**.
- Record 7 has a JSON null root; it has no `profile` object key.

### 6.1. Key existence does not mean non-JSON-null value

```sql
SELECT
    record_id,
    payload ? 'profile' AS has_profile,
    jsonb_typeof(payload -> 'profile') AS profile_type
FROM demo_json_records
WHERE record_id IN (3, 4, 5);
```

In record 4, `has_profile = true` even though `profile` is JSON null. In record 5, `has_profile = false` because the key does not exist.

### 6.2. `?` only inspects the current level

**Wrong if trying to check a nested key:**

```sql
SELECT payload ? 'email'
FROM demo_json_records
WHERE record_id = 1;
```

This query checks `email` at the **root**. Because `email` is inside `profile`, you need:

```sql
SELECT
    (payload -> 'profile') ? 'email' AS has_email_key
FROM demo_json_records
WHERE record_id = 1;
```

Or:

```sql
SELECT
    jsonb_typeof(payload -> 'profile') AS parent_type,
    (payload -> 'profile') ? 'email' AS has_email
FROM demo_json_records
WHERE record_id = 2;
```

`has_email` is **true** for record 2: the key exists and holds JSON null.

### 6.3. Be careful when the parent does not exist

If `payload -> 'profile'` returns **SQL NULL**, applying `? 'email'` to SQL NULL also returns SQL NULL rather than a standard false.

When building a boolean flag without UNKNOWN values:

```sql
SELECT
    record_id,
    COALESCE(
        (payload -> 'profile') ? 'email',
        FALSE
    ) AS has_direct_email_key
FROM demo_json_records
ORDER BY record_id;
```

However, this flag **does not prove the parent is an object**. The `?` operator also works on arrays containing strings. If the structure must be an object:

```sql
SELECT
    record_id,
    CASE
        WHEN jsonb_typeof(payload -> 'profile') = 'object'
        THEN COALESCE(
            (payload -> 'profile') ? 'email',
            FALSE
        )
        ELSE FALSE
    END AS has_email_in_profile_object
FROM demo_json_records
ORDER BY record_id;
```

### 6.4. `?` also matches strings in arrays

```sql
SELECT
    '["vip", "new"]'::jsonb ? 'vip' AS array_has_vip,
    '{"vip": null}'::jsonb ? 'vip' AS object_has_vip_key;
```

Both expressions evaluate to **true**, but their meanings differ:

- Array: contains the string element `"vip"`.
- Object: contains the key `"vip"`, even with a JSON null value.

Therefore, if you want to **check for a JSON object key**, ensure the value being inspected is an **object**, or use a schema/structure constrained to objects.

## 7. Diagnosing which level of a path is missing

A path `profile.contact.email` may fail to resolve because:

1. Root payload is not an object.
2. Root object lacks the `profile` key.
3. `profile` exists but is JSON null or a non-object type.
4. `profile` is an object but lacks `contact`.
5. `contact` is JSON null or not an object.
6. `contact` is an object but lacks `email`.
7. `email` exists but holds JSON null.

Using `payload #>> '{profile,contact,email}' IS NULL` alone **conflates too many cases**.

### 7.1. Classifying a two-level path

Example classifying `profile.email`:

```sql
SELECT
    record_id,
    CASE
        WHEN payload IS NULL
            THEN 'SQL_NULL_DOCUMENT'
        WHEN jsonb_typeof(payload) = 'null'
            THEN 'JSON_NULL_DOCUMENT'
        WHEN jsonb_typeof(payload) <> 'object'
            THEN 'ROOT_NOT_OBJECT'
        WHEN NOT (payload ? 'profile')
            THEN 'PROFILE_MISSING'
        WHEN jsonb_typeof(payload -> 'profile') = 'null'
            THEN 'PROFILE_JSON_NULL'
        WHEN jsonb_typeof(payload -> 'profile') <> 'object'
            THEN 'PROFILE_NOT_OBJECT'
        WHEN NOT ((payload -> 'profile') ? 'email')
            THEN 'EMAIL_MISSING'
        WHEN jsonb_typeof(payload #> '{profile,email}') = 'null'
            THEN 'EMAIL_JSON_NULL'
        ELSE 'EMAIL_PRESENT_NON_NULL'
    END AS email_state
FROM demo_json_records
WHERE tenant_id = 10
ORDER BY record_id;
```

Meaning on the sample data:

| ID | State |
| ---: | --- |
| 1 | `EMAIL_PRESENT_NON_NULL` |
| 2 | `EMAIL_JSON_NULL` |
| 3 | `EMAIL_MISSING` |
| 4 | `PROFILE_JSON_NULL` |
| 5 | `PROFILE_MISSING` |
| 6 | `SQL_NULL_DOCUMENT` |
| 7 | `JSON_NULL_DOCUMENT` |
| 8 | `EMAIL_PRESENT_NON_NULL`, even though string is `"null"` |
| 9 | `EMAIL_PRESENT_NON_NULL`, even though type is boolean |
| 10 | `ROOT_NOT_OBJECT` |
| 11 | `ROOT_NOT_OBJECT` |
| 12 | `EMAIL_MISSING` at the direct path |

**Why use this CASE order?** When a parent is missing, checking child keys yields SQL NULL/UNKNOWN; by verifying the root and parent **first**, subsequent `?` checks only run against confirmed structures.

### 7.2. Present key with wrong type is also a distinct state

Record 9 has `{"email":false}`. Data is **present**, but `email` is a JSON boolean rather than a valid email string. If the application only checks:

```sql
WHERE payload #> '{profile,email}' IS NOT NULL
```

then boolean false slips through.

To require `email` to be a string:

```sql
SELECT record_id, payload #>> '{profile,email}' AS email
FROM demo_json_records
WHERE jsonb_typeof(payload #> '{profile,email}') = 'string'
  AND tenant_id = 10;
```

Results include record 1 and record 8. **Record 8 still has the string `"null"`**, because checking the string type is not the same as email validation. Separate format and domain validation is required.

### 7.3. Deeply nested paths

Record 12 has:

```json
{"profile":{"contact":{"email":"nested@example.com"}}}
```

Correct query:

```sql
SELECT
    payload #>> '{profile,contact,email}' AS nested_email,
    jsonb_typeof(payload #> '{profile,contact,email}') AS nested_type
FROM demo_json_records
WHERE record_id = 12;
```

Do not treat `profile.email` being missing as proof that "the document has no email anywhere"; **it is only missing at the defined path**. An API/schema must specify exactly which path carries business meaning.

## 8. A truth table of checks

Suppose `x` is the result of `payload #> '{profile,email}'`:

| Case | `x IS NULL` | `x = 'null'::jsonb` | `jsonb_typeof(x)` | `#>>` |
| --- | --- | --- | --- | --- |
| Key present, string `"abc"` | false | false | `string` | text `abc` |
| Key present, JSON null | false | true | text `null` | SQL NULL |
| Key absent | true | UNKNOWN | SQL NULL | SQL NULL |
| Parent structure mismatch | true | UNKNOWN | SQL NULL | SQL NULL |
| SQL NULL column | true | UNKNOWN | SQL NULL | SQL NULL |
| Key present, JSON string `"null"` | false | false | `string` | text `null` |
| Key present, JSON `false` | false | false | `boolean` | text `false` |
| Key present, JSON `0` | false | false | `number` | text `0` |

Note that `UNKNOWN` in SQL is a three-valued logic state, often displayed as NULL when boolean expressions compare against SQL NULL. In `WHERE`, only **TRUE** rows are kept.

### 8.1. Filtering by exact goal

**Accept only JSON string email values:**

```sql
WHERE jsonb_typeof(payload #> '{profile,email}') = 'string'
```

**Accept only JSON null email (key present):**

```sql
WHERE payload #> '{profile,email}' = 'null'::jsonb
```

**Accept only valid profile object missing email:**

```sql
WHERE jsonb_typeof(payload -> 'profile') = 'object'
  AND NOT ((payload -> 'profile') ? 'email')
```

**Accept only entire SQL NULL documents:**

```sql
WHERE payload IS NULL
```

**Accept only JSON null root:**

```sql
WHERE payload = 'null'::jsonb
```

Combine with `tenant_id` and authorization conditions on the source table in real applications.

## 9. Checking containment with `@>` and JSON null

PostgreSQL `jsonb` supports the `@>` containment operator: whether the left-hand value contains the right-hand JSON structure/value under `jsonb` rules.

Example:

```sql
SELECT
    record_id,
    payload @> '{"profile":{"email":null}}'::jsonb
        AS has_email_json_null
FROM demo_json_records
WHERE record_id IN (1, 2, 3, 4, 5, 13)
ORDER BY record_id;
```

Result:

- Records 2 and 13: **true**.
- Record 1: email is a string → false.
- Record 3: missing email → false.
- Record 4: profile is JSON null → false.
- Record 5: missing profile → false.

Concise filter:

```sql
SELECT record_id
FROM demo_json_records
WHERE tenant_id = 10
  AND payload @> '{"profile":{"email":null}}'::jsonb;
-- Only record 2 in the sample data.
```

### 9.1. Containment vs. key existence

```sql
payload @> '{"profile":{"email":null}}'::jsonb
```

checks both **presence** and the **JSON null value** at the specified structure.

```sql
(payload -> 'profile') ? 'email'
```

only checks that the `email` key exists at that parent level (provided the parent has the right structure), regardless of whether its value is null, string, or boolean.

### 9.2. Using `@>` for nested boolean states

```sql
SELECT record_id
FROM demo_json_records
WHERE payload @> '{"profile":{"preferences":{"alerts":false}}}'::jsonb;
```

Matches record 1. This checks for JSON boolean `false`, not the string `"false"` or a missing key.

### 9.3. Do not use containment to infer full schema validity

An object may contain more structure than queried; `@>` does not verify all other fields are valid. It also has specific rules for array containment. When full JSON schema enforcement is needed, use application validation or proper constraints.

## 10. JSONPath: finding elements by path and predicates

PostgreSQL supports the `jsonpath` type and JSONPath query functions/operators, useful when structures contain nested objects or arrays.

### 10.1. Checking if a path has matching elements

```sql
SELECT
    record_id,
    jsonb_path_exists(payload, '$.profile.email')
        AS path_has_result
FROM demo_json_records
WHERE record_id IN (1, 2, 3, 4, 5, 8)
ORDER BY record_id;
```

In simple structures:

- Record 1: has string email → true.
- Record 2: has JSON null element at email → **true**.
- Record 3: missing email → false.
- Record 5: missing profile → false.
- Record 8: has string `"null"` → true.

**Key point:** path existence **does not mean the value is non-null**. JSON null is still an element matched by the path.

When `payload` is SQL NULL, query functions typically return SQL NULL in the output rather than false; when an explicit boolean is needed, wrap with `COALESCE(..., FALSE)` and clarify your data policy.

### 10.2. Extracting the first matching element as JSON

```sql
SELECT
    record_id,
    jsonb_path_query_first(payload, '$.profile.email')
        AS email_json
FROM demo_json_records
WHERE record_id IN (1, 2, 3, 8);
```

Like `#>` in simple examples: if JSON null is matched, the result is a JSONB null value; if nothing matches, it returns SQL NULL. However, **JSONPath has its own lax/strict modes and complex structure handling**, so do not equate it mechanically with path operators.

### 10.3. Searching inside arrays

Record 12 has `items`:

```json
[
  {"sku": "A", "qty": 2},
  {"sku": "B", "qty": null}
]
```

Query:

```sql
SELECT
    record_id,
    jsonb_path_query_array(payload, '$.items[*].sku') AS skus,
    jsonb_path_exists(
        payload,
        '$.items[*] ? (@.qty > 1)'
    ) AS has_item_qty_gt_one
FROM demo_json_records
WHERE record_id = 12;
```

`skus` is a JSON array containing `"A"` and `"B"`. The condition `qty > 1` matches item A with qty 2. Item B has JSON null for `qty`, which does not evaluate as greater than 1.

### 10.4. The `@?` operator

```sql
SELECT record_id
FROM demo_json_records
WHERE payload @? '$.items[*] ? (@.sku == "B")';
-- Record 12 in the sample data.
```

The `@?` operator tests whether a JSONPath expression returns any matching items. Do not confuse it with `?`, which checks **top-level** keys or string elements of JSONB.

### 10.5. Lax vs. strict: do not treat as schema proof without understanding

PostgreSQL JSONPath defaults to **lax** mode alongside **strict** mode. Lax adapts to certain structural mismatches, such as unwrapping arrays automatically in some traversals; strict demands closer structural matching and can raise errors on mismatch.

Therefore:

- If you only need to locate elements in flexible structures, JSONPath can be convenient.
- If you must assert **a key exists at an exact level under an object**, validate the parent type with `jsonb_typeof` and use `?`, or design the JSONPath and its mode carefully.
- For full schema validation, **JSONPath path existence does not replace schema validation**.

Never rewrite `payload #> '{profile,email}'` into a complex lax JSONPath assuming identical behavior for every root array or object.

## 11. When extracting JSON into relational columns, do not lose state

Applications often flatten JSON into SQL columns:

```sql
SELECT
    record_id,
    payload #>> '{profile,email}' AS email
FROM demo_json_records;
```

However, the resulting `email` column can no longer distinguish **missing** from **JSON null**. If needed for PATCH, auditing, or validation, keep accompanying flags/types:

```sql
SELECT
    record_id,
    jsonb_typeof(payload -> 'profile') = 'object'
        AS parent_is_object,
    COALESCE(
        (payload -> 'profile') ? 'email',
        FALSE
    ) AS has_email_key,
    jsonb_typeof(payload #> '{profile,email}')
        AS email_json_type,
    payload #>> '{profile,email}'
        AS email_text
FROM demo_json_records
WHERE tenant_id = 10
ORDER BY record_id;
```

From this you can distinguish:

- `has_email_key=false` with object parent → missing key.
- `has_email_key=true`, `email_json_type='null'` → JSON null.
- `has_email_key=true`, `email_json_type='string'` → string, including `"null"` or `""`.
- `parent_is_object=false` → invalid structure or missing parent; inspect root state as well.

### 11.1. Note on `jsonb_to_record` and `jsonb_populate_record`

PostgreSQL provides functions to convert a JSONB object into a typed record, for example:

```sql
SELECT
    d.record_id,
    p.email,
    p.phone
FROM demo_json_records AS d
LEFT JOIN LATERAL jsonb_to_record(
    CASE
        WHEN jsonb_typeof(d.payload -> 'profile') = 'object'
        THEN d.payload -> 'profile'
        ELSE '{}'::jsonb
    END
) AS p(email TEXT, phone TEXT) ON TRUE
WHERE d.tenant_id = 10
ORDER BY d.record_id;
```

This is convenient for **flattening JSON**, yet both JSON null fields and missing fields become **SQL NULL** in the record columns. When the contract requires distinguishing them, preserve **key-presence metadata from the source JSON**.

### 11.2. Flattening does not validate email format

In record 9, `email` is JSON boolean `false`. When converted to text, you get the string `false`. An email sender must never check `email IS NOT NULL` alone and send mail.

Separate four checks:

1. **Is the key present?**
2. **What is the JSON type?**
3. **Can the value convert to the expected type?**
4. **Does the value satisfy business rules?**

## 12. JSON arrays: distinguishing missing array, JSON null, and empty array

Three documents:

```json
{"tags": []}
```

```json
{"tags": null}
```

```json
{}
```

do not mean the same thing:

- `[]`: key `tags` exists, type array, **zero elements**.
- `null`: key `tags` exists, JSON null value.
- Missing `tags`: key does not exist.

### 12.1. Check type before expanding elements

```sql
SELECT
    record_id,
    jsonb_typeof(payload -> 'tags') AS tags_type,
    CASE
        WHEN jsonb_typeof(payload -> 'tags') = 'array'
        THEN jsonb_array_length(payload -> 'tags')
        ELSE NULL
    END AS tags_length
FROM demo_json_records
WHERE record_id IN (1, 2, 3, 5, 8)
ORDER BY record_id;
```

From the sample data:

| ID | State | `tags_length` |
| ---: | --- | ---: |
| 1 | Array with two strings | 2 |
| 2 | Empty array | 0 |
| 3 | JSON null | SQL NULL |
| 5 | Empty array | 0 |
| 8 | Array with string `"null"` and JSON null | 2 |

Calling `jsonb_array_length` directly on JSON null/object/string raises an error because the argument is not an array. For flexible structures, **guard with `jsonb_typeof` first**.

### 12.2. Safely expanding arrays with LATERAL

```sql
SELECT
    d.record_id,
    COUNT(item.value) AS item_count
FROM demo_json_records AS d
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(d.payload -> 'items') = 'array'
        THEN d.payload -> 'items'
        ELSE '[]'::jsonb
    END
) AS item(value) ON TRUE
WHERE d.tenant_id = 10
GROUP BY d.record_id
ORDER BY d.record_id;
```

`jsonb_array_elements` requires a JSON array. The `CASE` turns non-array values into `[]` to prevent errors in the example. `LEFT JOIN LATERAL` retains one row for records without `items`, so **you must use `COUNT(item.value)`** instead of `COUNT(*)` to count actual elements.

**Note:** a JSON null element inside an array is still a `jsonb` value rather than SQL NULL, so `COUNT(item.value)` counts JSON null elements. That is right if the business asks for **element count**; if you need the count of **non-JSON-null elements**, filter or type-check explicitly.

### 12.3. Empty arrays vs. SQL NULL in aggregate results

In aggregation, having zero grouped rows can produce SQL NULL, distinct from an empty JSON array `[]`. If an API must always return an array, you can use:

```sql
COALESCE(jsonb_agg(value), '[]'::jsonb)
```

but verify whether turning "no data" into an empty array matches business rules. Never use `COALESCE` to accidentally mask a missing-key state that the API needs to distinguish.

## 13. Updating JSON: adding a key, writing JSON null, and removing a key are three different actions

PostgreSQL `jsonb_set` updates a JSON path inside a document:

```sql
jsonb_set(target_jsonb, path_text_array, new_value_jsonb, create_if_missing)
```

### 13.1. Replacing an existing email with JSON null

```sql
BEGIN;

UPDATE demo_json_records
SET payload = jsonb_set(
    payload,
    '{profile,email}',
    'null'::jsonb,
    TRUE
)
WHERE record_id = 1
  AND tenant_id = 10;

SELECT
    payload #> '{profile,email}' AS email_json,
    (payload -> 'profile') ? 'email' AS has_key
FROM demo_json_records
WHERE record_id = 1;

ROLLBACK;
```

Inside the transaction, `has_key=true` and `email_json` is JSON null. After ROLLBACK, the email returns to its original value.

### 13.2. Adding a missing email key inside an existing object

Record 3 has a `profile` object missing `email`:

```sql
BEGIN;

UPDATE demo_json_records
SET payload = jsonb_set(
    payload,
    '{profile,email}',
    '"chi@example.com"'::jsonb,
    TRUE
)
WHERE record_id = 3;

SELECT payload #> '{profile,email}' AS email_json
FROM demo_json_records
WHERE record_id = 3;

ROLLBACK;
```

Because the parent `profile` **already exists and is an object**, `create_if_missing=TRUE` allows creating the final `email` key.

### 13.3. `create_if_missing` does not automatically create missing intermediate objects

Record 5 **lacks the `profile` key**. Do not assume:

```sql
jsonb_set(payload, '{profile,email}', '"x@example.com"'::jsonb, TRUE)
```

will create the `profile` object and then add `email`. PostgreSQL `jsonb_set` requires **intermediate path steps to exist** per function rules; if missing, the result leaves the target unchanged.

To create nested structures, **explicitly construct the parent** or run a sequence of updates with type/schema checks. Example with a known root object:

```sql
BEGIN;

UPDATE demo_json_records
SET payload = jsonb_set(
    payload,
    '{profile}',
    jsonb_build_object('email', 'new@example.com'),
    TRUE
)
WHERE record_id = 5
  AND jsonb_typeof(payload) = 'object'
  AND NOT (payload ? 'profile');

ROLLBACK;
```

Here we intentionally add **the entire `profile` object** as the value of a top-level key.

### 13.4. Removing a key vs. setting JSON null

PostgreSQL uses `-` and `#-` to delete elements:

```sql
BEGIN;

UPDATE demo_json_records
SET payload = payload #- '{profile,email}'
WHERE record_id = 1;

SELECT
    (payload -> 'profile') ? 'email' AS has_email,
    payload #> '{profile,email}' AS email_json
FROM demo_json_records
WHERE record_id = 1;

ROLLBACK;
```

After deletion inside the transaction:

- The key `profile.email` **no longer exists**.
- `has_email=false`.
- `email_json` is SQL NULL because the path is not found.

By contrast, setting JSON null in section 13.1 keeps `has_email=true`. The two operations carry different meanings for APIs, auditing, and filters.

### 13.5. Removing a root-level key

```sql
SELECT '{"profile":{"email":"a"},"active":true}'::jsonb
       - 'profile' AS removed_profile;
```

The result is `{"active": true}`. Never confuse deleting a **key** with setting a key's value to JSON null.

## 14. SQL NULL passed into an update function is not JSON null

A common bug:

```sql
SELECT jsonb_set(
    '{"profile":{"email":"a"}}'::jsonb,
    '{profile,email}',
    NULL::jsonb,
    TRUE
);
```

The `new_value` argument is **SQL NULL**, not `'null'::jsonb`. Because `jsonb_set` is a strict function, passing SQL NULL turns **the entire function result into SQL NULL**, instead of setting the email key to JSON null. In an unguarded UPDATE, this can overwrite **the entire JSON column with SQL NULL** if constraints permit.

To explicitly write JSON null:

```sql
SELECT jsonb_set(
    '{"profile":{"email":"a"}}'::jsonb,
    '{profile,email}',
    'null'::jsonb,
    TRUE
);
```

### 14.1. `jsonb_set_lax` handles SQL NULL input intentionally

In PostgreSQL versions supporting `jsonb_set_lax`, you can specify behavior when `new_value` is SQL NULL:

```sql
SELECT jsonb_set_lax(
    '{"profile":{"email":"a"}}'::jsonb,
    '{profile,email}',
    NULL::jsonb,
    TRUE,
    'use_json_null'
);
```

Modes for handling SQL NULL include:

| Mode | Meaning |
| --- | --- |
| `use_json_null` | Write JSON null at the path |
| `delete_key` | Delete the target key/value per path semantics |
| `return_target` | Return target unchanged |
| `raise_exception` | Raise an error instead of choosing implicitly |

Select the mode **according to your business contract**; never assume SQL NULL defaults to "delete key" or "write null." Verify PostgreSQL version documentation before using advanced functions.

### 14.2. `jsonb_strip_nulls` can discard information

```sql
SELECT jsonb_strip_nulls(
    '{"a":null,"b":1,"nested":{"c":null,"d":2}}'::jsonb
);
```

This function **removes object keys** whose value is JSON null (including inside nested objects), leaving other attributes intact. If your contract distinguishes "key with JSON null" from "missing key," stripping nulls **alters the semantics**.

Across versions, options for handling nulls inside arrays may differ; check the docs for your version. **Never run bulk JSON null-stripping** solely to save space without understanding the data semantics.

## 15. INSERT JSON: absent fields vs. fields created with SQL NULL

In PostgreSQL:

```sql
SELECT
    jsonb_build_object(
        'name', 'An',
        'phone', NULL::text
    ) AS built_json;
```

The result is:

```json
{"name": "An", "phone": null}
```

Passing **SQL NULL as a value to `jsonb_build_object`** produces **JSON null at the created key**, rather than automatically omitting the `phone` key.

To omit the key:

```sql
SELECT jsonb_build_object('name', 'An');
```

### 15.1. Building JSON from relational tables

Example:

```sql
SELECT jsonb_build_object(
    'record_id', record_id,
    'email', payload #>> '{profile,email}'
)
FROM demo_json_records
WHERE record_id = 3;
```

Because `email` text is SQL NULL when the key is missing, `jsonb_build_object` produces **`"email":null`**, losing the fact that "the `email` key was absent in the source document." To preserve absence, **construct the object conditionally** rather than always emitting every key with NULL.

### 15.2. A conditional JSON construction pattern

```sql
SELECT
    jsonb_build_object('record_id', record_id) ||
    CASE
        WHEN jsonb_typeof(payload -> 'profile') = 'object'
             AND ((payload -> 'profile') ? 'email')
        THEN jsonb_build_object(
            'email', payload #> '{profile,email}'
        )
        ELSE '{}'::jsonb
    END AS output_json
FROM demo_json_records
WHERE record_id IN (2, 3)
ORDER BY record_id;
```

Record 2 has an email key with JSON null, so the output **contains `"email":null`**. Record 3 lacks the email key, so the output **omits `email`**. This preserves state during JSON serialization.

**Note:** `jsonb || jsonb` here merges two top-level objects. For deep structures or colliding keys, explicit merge rules are required; `||` is not a general recursive deep-merge operation.

## 16. PATCH APIs: missing field vs. null per contract

This is a classic application scenario.

Suppose the stored profile is:

```json
{
  "display_name": "An",
  "phone": "0901234567",
  "newsletter": true
}
```

The API receives an update:

```json
{"display_name": "New An"}
```

If the contract is **partial update**, an omitted `phone` field usually means "leave unchanged." However, receiving:

```json
{"phone": null}
```

may mean "clear phone number" or "set phone status to unknown." You must define explicitly which behavior applies.

### 16.1. JSON Merge Patch has specific rules

The **JSON Merge Patch (RFC 7396)** standard has specific semantics: inside a patch object, a member with value `null` signals **removing that member from the target**, not "storing a member with JSON null."

For example, a patch:

```json
{"phone": null}
```

under JSON Merge Patch intends to **delete the `phone` key**. A custom PATCH API may choose a different meaning. **Do not mix the JSON Merge Patch contract with a custom PATCH contract.**

### 16.2. JSON Patch is a separate standard

**JSON Patch (RFC 6902)** expresses actions via operations like `add`, `remove`, and `replace`:

```json
[
  {"op": "remove", "path": "/phone"}
]
```

versus:

```json
[
  {"op": "replace", "path": "/phone", "value": null}
]
```

The first operation **deletes the key**; the second **replaces the value with JSON null** if the path is valid per JSON Patch rules. This allows expressing both intents distinctly.

### 16.3. Check presence before casting

When parsing request JSON in the application:

```text
if request does not contain key "phone":
    leave stored phone unchanged
else if request["phone"] is JSON null:
    apply explicit "clear / set null" contract
else if request["phone"] is a string:
    validate format and update
else:
    reject invalid type
```

Never call `getString("phone")` and interpret a returned `null` as "no change," because many JSON libraries return the same null-like value for both missing keys and JSON null, or map them differently across APIs.

## 17. Indexing JSONB to find keys and values efficiently

At large scale, JSON queries need indexes tailored to the operators used.

### 17.1. GIN index for `jsonb`

PostgreSQL:

```sql
CREATE INDEX idx_demo_json_payload_gin
ON demo_json_records
USING GIN (payload);
```

A GIN index on `jsonb` can accelerate containment and key-existence operators matching its operator class (e.g., `@>`, `?` with default `jsonb_ops`), depending on the query and planner.

Query:

```sql
SELECT record_id
FROM demo_json_records
WHERE tenant_id = 10
  AND payload @> '{"profile":{"email":null}}'::jsonb;
```

logically selects only records with JSON null at the stated path. The index can speed this up on large datasets, but it **does not turn JSON null into missing**.

### 17.2. `jsonb_ops` and `jsonb_path_ops` are not the same

PostgreSQL supports different GIN operator classes:

- `jsonb_ops` (default) supports a broader range of operators, including key-existence `?` where applicable.
- `jsonb_path_ops` indexes paths more compactly for certain containment/JSONPath queries, but **does not support `?` the way `jsonb_ops` does**.

Do not switch all JSONB GIN indexes to `jsonb_path_ops` without checking actual workload queries.

### 17.3. Path expression index

If querying email text frequently:

```sql
CREATE INDEX idx_demo_json_email_text
ON demo_json_records (
    (payload #>> '{profile,email}')
);
```

Query:

```sql
SELECT record_id
FROM demo_json_records
WHERE tenant_id = 10
  AND payload #>> '{profile,email}' = 'an@example.com';
```

Expression indexes work well for text comparisons, yet **both JSON null and missing paths evaluate to SQL NULL in `#>>`**. Thus, a plain text index alone cannot recover the missing vs. JSON null distinction.

### 17.4. Partial index for JSON null conditions

For workloads specifically finding JSON null:

```sql
CREATE INDEX idx_demo_json_email_is_json_null
ON demo_json_records (tenant_id, record_id)
WHERE payload #> '{profile,email}' = 'null'::jsonb;
```

This is a **PostgreSQL partial index**. It serves a specific predicate; the planner can use it when the query predicate matches, though it is unlikely to be chosen on a tiny table. Index tuning requires measuring update overhead and data volume.

### 17.5. Expression index on a parent for the `?` operator

If frequently checking whether `email` exists inside `profile`:

```sql
CREATE INDEX idx_demo_json_profile_gin
ON demo_json_records
USING GIN ((payload -> 'profile'));
```

Matching expression query:

```sql
SELECT record_id
FROM demo_json_records
WHERE ((payload -> 'profile') ? 'email') IS TRUE;
```

Index effectiveness depends on operator class and query form. **A whole-payload GIN index** does not automatically optimize `?` applied inside `payload -> 'profile'` if the planner cannot transform it into an indexable condition.

## 18. EXPLAIN only after confirming semantic correctness

In PostgreSQL:

```sql
EXPLAIN
SELECT record_id
FROM demo_json_records
WHERE payload @> '{"profile":{"email":null}}'::jsonb;
```

To measure actual execution:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT record_id
FROM demo_json_records
WHERE payload @> '{"profile":{"email":null}}'::jsonb;
```

You may see Seq Scan, Bitmap Index Scan, or Index Scan depending on row count, statistics, and cost estimates. The sample table has 13 rows, so Seq Scan is normal; do not use it to conclude an index would be useless across millions of documents.

### 18.1. Verify semantics first

Two conditions:

```sql
payload #>> '{profile,email}' IS NULL
```

and:

```sql
payload @> '{"profile":{"email":null}}'::jsonb
```

are not equivalent. The first matches missing paths and SQL NULLs too; the second requires the exact structure and JSON null value.

When comparing speed, if the second runs faster because it returns fewer rows, that is **not proof of an equivalent optimization**. Nail down the exact target result set first.

### 18.2. What should you measure?

- Actual rows vs. estimated rows.
- Buffers/I/O, execution time, and planning time.
- Documents scanned, selectivity, and JSONB size.
- Index maintenance overhead on INSERT/UPDATE.
- Plan stability across parameter values and data skew.
- Transaction/WAL and replication impact when updating large JSON values frequently.

### 18.3. `EXPLAIN ANALYZE` executes the actual statement

For `SELECT`, testing in a lab environment is safe. However, `EXPLAIN ANALYZE UPDATE ...` actually **executes the UPDATE**. When testing DML, use a practice database and wrap in a transaction with `ROLLBACK` when appropriate; never assume `EXPLAIN ANALYZE` is a dry run.

## 19. Schema design: JSON is flexible, but still needs constraints

JSON suits flexibly changing attributes, yet it does not automatically guarantee desired structure or types.

In PostgreSQL:

```sql
ALTER TABLE demo_json_records
ADD CONSTRAINT demo_payload_is_object_or_sql_null
CHECK (
    payload IS NULL
    OR jsonb_typeof(payload) = 'object'
);
```

**Do not run this constraint directly on the current demo dataset**: records 7, 10, and 11 have JSON null/array/string roots, so adding the CHECK will fail. It is an **illustrative pattern** for schemas where business rules allow only root objects or SQL NULL.

### 19.1. CHECK ensuring present fields have the right type

Suppose `email`, **if present and not JSON null, must be a JSON string**. Conceptual constraint:

```sql
CHECK (
    payload IS NULL
    OR NOT COALESCE(
        (payload -> 'profile') ? 'email',
        FALSE
    )
    OR jsonb_typeof(payload #> '{profile,email}') IN ('string', 'null')
)
```

This constraint is only a **partial pattern**; it does not prove `profile` is an object or that the email string is valid. Moreover, SQL `CHECK` treats UNKNOWN as non-violating in most DBMSs, so strict constraints must **ensure all NULL/UNKNOWN paths are accounted for properly**.

### 19.2. JSON columns vs. relational columns

Attributes important for JOINs, FOREIGN KEYs, UNIQUE constraints, authorization, constant filtering, or analytics often belong in **typed columns**:

```text
tenant_id BIGINT NOT NULL
user_id BIGINT PRIMARY KEY
email TEXT NULL
metadata JSONB
```

Benefits: typed constraints, indexes, and explicit contracts. JSONB can still hold configurations and supplemental attributes. Flexibility does not mean stuffing every business key into a single JSON blob.

### 19.3. Generated columns and validation

Some DBMSs support generated/computed columns extracting JSON path values for indexing/querying. Note: if the extraction expression collapses JSON null and missing into SQL NULL, the generated column collapses them too. If the business must distinguish them, you may need an accompanying "has key" flag column or schema validation.

## 20. MySQL: JSON_EXTRACT, JSON_TYPE, and JSON_CONTAINS_PATH

MySQL has its own JSON type and function set. For the document:

```json
{"profile": {"email": null}}
```

You can test path existence:

```sql
SELECT
    JSON_CONTAINS_PATH(
        '{"profile":{"email":null}}',
        'one',
        '$.profile.email'
    ) AS email_path_exists;
```

Expected value is **1**: the path exists even though its value is JSON null.

For a missing key:

```sql
SELECT
    JSON_CONTAINS_PATH(
        '{"profile":{}}',
        'one',
        '$.profile.email'
    ) AS email_path_exists;
-- 0.
```

### 20.1. JSON_EXTRACT and JSON_TYPE

```sql
SELECT
    JSON_EXTRACT(
        '{"profile":{"email":null}}',
        '$.profile.email'
    ) AS email_json,
    JSON_TYPE(
        JSON_EXTRACT(
            '{"profile":{"email":null}}',
            '$.profile.email'
        )
    ) AS json_type;
```

MySQL preserves the ability to distinguish JSON null from missing paths via appropriate JSON functions/types; `JSON_TYPE` returns the JSON type name **`NULL`** (as a string) for JSON null, whereas missing paths yield SQL NULL.

**Do not equate MySQL's syntax/type behavior with PostgreSQL.** In particular, verify `JSON_UNQUOTE`, `->>`, and JSON-to-SQL text conversion against your exact MySQL version.

### 20.2. Arrow notation access

MySQL supports:

```sql
SELECT
    doc -> '$.profile.email' AS email_json,
    doc ->> '$.profile.email' AS email_unquoted
FROM some_table;
```

This is a **hypothetical table example**. Unlike PostgreSQL, the right-hand operand of arrows in MySQL is a **string JSON path**, rather than chaining single keys `'profile'` then `'email'` as in PostgreSQL.

### 20.3. Distinguishing missing vs. JSON null in MySQL

Check **path existence** first:

```sql
JSON_CONTAINS_PATH(doc, 'one', '$.profile.email')
```

and then check **JSON type and value** when the path exists. If `doc` itself can be SQL NULL, handle that case separately; do not assume every function returns 0 instead of SQL NULL.

## 21. SQL Server: JSON_VALUE can turn multiple cases into NULL

SQL Server commonly stores JSON as NVARCHAR strings across widely used versions and provides JSON functions.

### 21.1. JSON_VALUE

```sql
DECLARE @doc NVARCHAR(MAX) =
    N'{"profile":{"email":null}}';

SELECT JSON_VALUE(@doc, '$.profile.email') AS email_text;
```

In default `lax` mode across supported versions, `JSON_VALUE` returns **SQL NULL** both for JSON null and for paths lacking a matching scalar; non-existent paths, objects/arrays, or scalars exceeding `JSON_VALUE` length limits also behave specifically.

Therefore, **never use `JSON_VALUE(...) IS NULL` as proof of a missing key**.

### 21.2. OPENJSON exposes key/type info

```sql
DECLARE @doc NVARCHAR(MAX) =
    N'{"profile":{"email":null,"phone":"0901"}}';

SELECT
    [key],
    value,
    type
FROM OPENJSON(@doc, '$.profile');
```

In default-schema `OPENJSON` output, a property holding JSON null still appears as a row with `[key] = 'email'` and a `type` code representing JSON null (**0** in SQL Server). If the `email` key **is absent**, no row appears.

This distinguishes missing from JSON null when inspecting a parent object accurately.

### 21.3. JSON_PATH_EXISTS

Modern SQL Server versions include `JSON_PATH_EXISTS` or equivalent path checks; verify your **version/edition** before using it.

Illustrative example:

```sql
SELECT JSON_PATH_EXISTS(
    N'{"profile":{"email":null}}',
    '$.profile.email'
) AS path_exists;
```

Its purpose is checking path existence, not just extracting scalar text. On older versions, use `OPENJSON` and inspect keys and types as shown above.

### 21.4. Lax and strict modes

JSONPath in SQL Server supports `lax`/`strict` modes in several functions. Strict raises errors on structural mismatches instead of silently returning SQL NULL. Choose based on application contract; **strict does not mean "every key with JSON null must raise an error."**

## 22. SQLite: json_extract returns SQL NULL for both missing and JSON null

SQLite's JSON1 functions have notable semantics:

```sql
SELECT
    json_extract('{"a":null}', '$.a') AS json_null_extract,
    json_extract('{}', '$.a') AS missing_extract;
```

For a **single path**, SQLite's `json_extract` returns **SQL NULL** for both JSON null and a missing key. Comparing this output alone cannot distinguish them.

### 22.1. Use json_type to distinguish

```sql
SELECT
    json_type('{"a":null}', '$.a') AS present_null_type,
    json_type('{}', '$.a') AS missing_type,
    json_type('{"a":"null"}', '$.a') AS string_type;
```

Result:

| Expression | Value |
| --- | --- |
| `present_null_type` | text `'null'` |
| `missing_type` | **SQL NULL** |
| `string_type` | text `'text'` |

Therefore, when preserving both states, **`json_type(document, path)`** is usually better than `json_extract` alone.

### 22.2. json_each and keys

SQLite has `json_each` to expand objects/arrays:

```sql
SELECT key, value, type
FROM json_each('{"email":null,"phone":"0901"}');
```

The `email` row still appears with type `null`. If the object has no `email`, no row with `key='email'` is returned.

### 22.3. SQLite does not have a single JSON type identical to PostgreSQL jsonb across all versions

SQLite typically stores JSON as text or a newer internal JSONB representation depending on version, paired with its JSON functions. `->`/`->>` and JSON1 return SQL values differently from PostgreSQL/MySQL. Always validate with `json_valid` and check version support before relying on newer features.

## 23. Oracle: JSON_EXISTS differs from JSON_VALUE

Oracle Database supports SQL/JSON with path notation like `$.profile.email`.

### 23.1. JSON_EXISTS

```sql
SELECT
    JSON_EXISTS(
        '{"profile":{"email":null}}',
        '$.profile.email'
    ) AS path_exists
FROM dual;
```

Under SQL/JSON path existence semantics, a path matching a JSON null element still counts as a match in applicable modes. When a path is absent, existence expressions return false under configured empty/error rules.

### 23.2. JSON_VALUE

```sql
SELECT
    JSON_VALUE(
        '{"profile":{"email":null}}',
        '$.profile.email'
    ) AS email_text
FROM dual;
```

The scalar extraction function can return **SQL NULL** for both JSON null and absent paths depending on `ON EMPTY`/`ON ERROR`/returning type. Thus, if business logic must distinguish states, combine `JSON_EXISTS` with appropriate type/value checks.

### 23.3. ON EMPTY and ON ERROR are two separate situations

Depending on the Oracle version, SQL/JSON expressions support rules like `NULL ON EMPTY`, `ERROR ON EMPTY`, `DEFAULT ... ON EMPTY`, and error clauses. Missing paths, paths holding JSON null, mismatched types, and conversion errors **should not be collapsed into a single event** in API design.

### 23.4. Check features by version

Oracle introduces new JSON capabilities across releases (native JSON type, SQL/JSON extensions, null/returning behavior). Never reuse PostgreSQL or MySQL syntax verbatim; verify against your target Oracle version documentation.

## 24. Cross-DBMS comparison table

| Requirement | PostgreSQL | MySQL | SQL Server | SQLite | Oracle |
| --- | --- | --- | --- | --- | --- |
| Extract JSON preserving type | `->`, `#>` | `JSON_EXTRACT`, `->` | JSON/JSON_QUERY functions by version | `->`/JSON functions | SQL/JSON functions |
| Extract scalar text | `->>`, `#>>` | `->>`, `JSON_UNQUOTE` | `JSON_VALUE` | `json_extract`/`->>` | `JSON_VALUE` |
| Check key/path existence | `?` on object, JSONPath | `JSON_CONTAINS_PATH` | `OPENJSON`, `JSON_PATH_EXISTS` (supported versions) | `json_type(doc,path)`, `json_each` | `JSON_EXISTS` |
| Distinguish JSON null vs. missing | `jsonb_typeof` + `?`/`#>` | `JSON_TYPE` + path existence | `OPENJSON` type/key + path existence | `json_type` | `JSON_EXISTS` + extraction policy |
| JSON indexing | GIN, expression, partial | Generated/functional/multivalued per case | Computed columns/appropriate indexes | Expression/generated indexes | JSON/search/function-based indexes by version |
| Major caveats | JSON null differs from SQL NULL; `->>` collapses them | Path syntax and `JSON_EXTRACT` return type | `JSON_VALUE` collapses in lax mode | Single-path `json_extract` returns SQL scalar | `ON EMPTY`/`ON ERROR`/version |

**Never assume** identically named functions return the same SQL types across engines, or that older DB releases support all features. When migrating SQL, write fixed tests covering **missing, JSON null, and SQL NULL document** on the target engine.

## 25. JSON and relational data: access control, tenants, and data quality

A technically valid JSON query can still be business-wrong:

```sql
SELECT record_id, payload #>> '{profile,email}' AS email
FROM demo_json_records
WHERE jsonb_typeof(payload #> '{profile,email}') = 'string';
```

This query omits a `tenant_id` filter and can expose records belonging to other tenants if database permissions allow.

### 25.1. Filter tenant and permissions on standard columns

```sql
SELECT record_id, payload #>> '{profile,email}' AS email
FROM demo_json_records
WHERE tenant_id = 10
  AND jsonb_typeof(payload #> '{profile,email}') = 'string';
```

Production applications also need proper authentication/authorization or Row-Level Security. Never store `tenant_id` solely inside JSON while skipping relational-layer access enforcement if strict tenant isolation is required.

### 25.2. Do not log full payloads when debugging nulls

JSON can contain emails, phone numbers, tokens, addresses, and private attributes. When diagnosing null states, log structured diagnostics such as:

```text
request_id
record_id
path = profile.email
path_state = MISSING | JSON_NULL | STRING | ...
schema_version
```

You rarely need to log the entire JSON document. Restrict access, retention, and redact sensitive data per policy.

### 25.3. User-supplied paths

If an API allows clients to choose paths dynamically:

- Restrict to a business **allowlist** of paths wherever possible.
- Use bind parameters / driver APIs to pass paths/keys; never concatenate client strings directly into SQL.
- Validate root/parent types and path depth/length.
- Block access to sensitive branches even if present in the document.

JSONPath flexibility does not replace access control.

## 26. Regression testing for missing/null rules

A solid test suite must cover all input states:

| Case | Input JSON/SQL | Key present? | JSON type | Extracted text | Expected behavior |
| --- | --- | --- | --- | --- | --- |
| A | `{"a":"x"}` | Yes | string | x | Accept value |
| B | `{"a":null}` | Yes | null | SQL NULL | Capture null intent |
| C | `{}` | No | None | SQL NULL | Missing |
| D | `NULL::jsonb` | No document | SQL NULL | SQL NULL | No document |
| E | `'null'::jsonb` | Root is JSON null | null at root | SQL NULL | Invalid structure if object required |
| F | `{"a":"null"}` | Yes | string | null (text) | Not null |
| G | `{"a":""}` | Yes | string | empty string | Value present |
| H | `{"a":false}` | Yes | boolean | false (text) | Validate type |
| I | `{"a":0}` | Yes | number | 0 (text) | Zero value |
| J | `{"a":[]}` | Yes | array | JSON text representation | Empty array |
| K | `{"parent":null}` with path `parent.a` | Parent exists as JSON null | Absent at child path | SQL NULL | Parent type mismatch |

### 26.1. Using a VALUES CTE for quick testing

```sql
WITH cases(case_name, doc) AS (
    VALUES
      ('value', '{"a":"x"}'::jsonb),
      ('json_null', '{"a":null}'::jsonb),
      ('missing', '{}'::jsonb),
      ('sql_null', NULL::jsonb),
      ('root_json_null', 'null'::jsonb),
      ('string_null', '{"a":"null"}'::jsonb),
      ('empty_string', '{"a":""}'::jsonb),
      ('false_value', '{"a":false}'::jsonb),
      ('zero_value', '{"a":0}'::jsonb)
)
SELECT
    case_name,
    doc IS NULL AS sql_null_document,
    jsonb_typeof(doc) AS root_type,
    doc ? 'a' AS has_a,
    jsonb_typeof(doc -> 'a') AS a_type,
    doc ->> 'a' AS a_text
FROM cases
ORDER BY case_name;
```

Whenever JSON parsing code or SQL changes, re-run these exact cases.

### 26.2. Deeper testing with nested paths

When the schema has `profile.contact.email`, add:

```text
{}
{"profile":null}
{"profile":[]}
{"profile":{}}
{"profile":{"contact":null}}
{"profile":{"contact":{}}}
{"profile":{"contact":{"email":null}}}
{"profile":{"contact":{"email":"a@example.com"}}}
```

This set exposes many bugs that testing with only one "complete" JSON document misses.

### 26.3. Snapshots and concurrent updates

When comparing two JSON queries on a database under concurrent writes, differences can occur because data changed between the two SELECTs. To verify equivalence of two expressions, run them in **the same statement/snapshot** or under an appropriate transaction isolation level in a test environment. Do not conclude a rewrite is wrong just because another writer modified the document between two reads.

## 27. Typical mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Using `->> IS NULL` to conclude key is missing | Collapses missing with JSON null | Check `?` / JSONPath existence |
| Using `#> IS NULL` to find JSON null | Skips JSON null, selects missing path | Compare `= 'null'::jsonb` |
| Using `->> = 'null'` to find JSON null | Selects the string `"null"` | Use JSONB / type check |
| Using `payload IS NULL` to find root JSON null | Only selects SQL NULL | `payload = 'null'::jsonb` |
| Assuming parent is always an object | Null/array/string breaks logic | Check `jsonb_typeof` |
| Using `payload ? 'email'` for `profile.email` | Checks the wrong level | `(payload->'profile') ? 'email'` |
| Forgetting `?` also matches array strings | Misinterprets "key exists" | Guard with object type |
| Using `COALESCE(value,'')` too early | Loses null/missing state | Preserve presence/type flags |
| Converting JSONB to text before validation | Booleans/numbers pass as email strings | Validate JSON type first |
| Passing SQL NULL as `new_value` to `jsonb_set` | Turns entire target into SQL NULL | Pass `'null'::jsonb` or use `jsonb_set_lax` |
| Assuming `create_if_missing` creates intermediate objects | Path is not updated as expected | Create parent objects explicitly |
| Setting JSON null to "delete a key" | Key still exists | Use `#-` / removal operator |
| Calling `jsonb_strip_nulls` as harmless cleanup | Loses intentional JSON null info | Review contract first |
| Calling `jsonb_array_length` on scalar | Can raise errors | Check array type first |
| `COUNT(*)` after `LEFT JOIN LATERAL` | Counts NULL-extended rows | `COUNT(child.value)` |
| Flattening with `jsonb_to_record` and ignoring presence | Missing and JSON null both become SQL NULL | Preserve original presence state |
| Building output with `jsonb_build_object` and SQL NULL | Turns missing into JSON null key | Construct object conditionally |
| Treating `false`/`0`/`""`/`[]` as missing | Loses valid data | Check type, value, and key separately |
| Using lax JSONPath as a schema validator | Adapts away structural mismatches | Guard / strict mode / schema validation |
| Omitting tenant filter because data is in JSON | Cross-tenant data leak/bug | Filter by permissions and tenant column |
| Using GIN `path_ops` to optimize all operators | Some operators are unsupported | Choose operator class per workload |
| Benchmarking only faster query speed | Rewrite may return a different rowset | Verify semantics before EXPLAIN |
| Copying PostgreSQL `->` verbatim to MySQL | Different path syntax | Check dialect docs |
| Using SQLite `json_extract` for key presence | NULL and missing both yield SQL NULL | `json_type` |
| Using SQL Server `JSON_VALUE IS NULL` as missing | Lax returns NULL for many reasons | `OPENJSON` / path existence |
| Equating JSON Merge Patch null with stored JSON null | Merge Patch null means remove | Define protocol clearly |
| Testing only non-null JSON | Misses edge cases | Test missing/null/SQL NULL/wrong type |

## 28. Practice exercises

Exercises use `demo_json_records` from section 3 unless stated otherwise. Run them in the same PostgreSQL session since `TEMP` tables exist only within that session. For UPDATE/DELETE exercises, use `BEGIN ... ROLLBACK` so sample data stays intact for the next exercise.

### Exercise 1 — Four kinds of null

Write a `SELECT` returning:

```sql
NULL::jsonb
'null'::jsonb
'"null"'::jsonb
'{"a":null}'::jsonb
```

Compare `IS NULL` and `jsonb_typeof`. Why is JSON null not SQL NULL?

### Exercise 2 — `->` and `->>` operators

Fetch the email of records 1, 2, 3 using both operators. Why does `->>` make records 2 and 3 look identical?

### Exercise 3 — `#>` and `#>>`

Write the path `'{profile,email}'` using both operators. When do you want to keep the JSON type, and when is extracting text acceptable?

### Exercise 4 — Key present with JSON null

Find records in tenant 10 where `profile.email` exists and is JSON null. Use `jsonb_typeof` with `?` or `@>`. Which record is expected?

### Exercise 5 — Missing key inside profile object

Find records where `profile` is a proper object, yet **lacks the direct email key**. Use `jsonb_typeof(payload->'profile')='object'` and `NOT (payload->'profile' ? 'email')`. Why is record 4 not considered a "profile object missing email"?

### Exercise 6 — Distinguishing missing parent vs. JSON null parent

Compare record 4 and record 5. What does `payload ? 'profile'` return? How does `jsonb_typeof(payload->'profile')` differ?

### Exercise 7 — Entire document SQL NULL

Find record 6 using `payload IS NULL`. Find record 7 using `payload='null'::jsonb`. Why do the two queries not select the same row?

### Exercise 8 — String "null"

Record 8 has email JSON string `"null"`. Use `#>>` to read the value and `jsonb_typeof` to verify its type. Why is it not JSON null?

### Exercise 9 — Wrong data type

Record 9 has boolean `false` for email. Write a SELECT distinguishing string/boolean/null/missing without turning `false` into a valid email text simply by casting.

### Exercise 10 — Deeply nested profile

Query `profile.contact.email` on record 12. Why does `profile.email` return SQL NULL even though the document has an email elsewhere?

### Exercise 11 — Array index

Extract the first SKU and the second item's `qty` in record 12 using `->` and `#>`. Why is the second item's `qty` JSON null rather than a missing key?

### Exercise 12 — `?` on arrays

Test `'["vip","new"]'::jsonb ? 'vip'` and `'{"vip":null}'::jsonb ? 'vip'`. Do both yield the same boolean? What does "exists" mean in each case?

### Exercise 13 — JSONPath

Run `jsonb_path_exists(payload, '$.profile.email')` on records 1–5 and 8. Compare with `#>>`. Why does a path pointing to JSON null still count as existing?

### Exercise 14 — JSONPath array filter

Record 12 has two items. Write a JSONPath filtering the item with `sku = "B"` and another checking `qty > 1`. Why does item B not satisfy the numeric comparison?

### Exercise 15 — Containment

Use `@>` to find the record with `profile.preferences.alerts=false`. Why does this condition not match objects with string `"false"` or a missing field?

### Exercise 16 — Set JSON null

Inside `BEGIN`, use `jsonb_set` to change record 1's email to `'null'::jsonb`. Check `?` and `jsonb_typeof` before `ROLLBACK`. Does the key still exist?

### Exercise 17 — Remove key

Inside `BEGIN`, use `#- '{profile,email}'` to delete record 1's email. Check how the result differs from Exercise 16, then `ROLLBACK`.

### Exercise 18 — Creating a missing parent

Record 5 lacks `profile`. Why does `jsonb_set(payload,'{profile,email}',... ,true)` not guarantee creating intermediate objects? Write an explicit way to add the entire `profile` object.

### Exercise 19 — SQL NULL as new_value

Compare passing `NULL::jsonb` vs. `'null'::jsonb` into `jsonb_set`. How do the results differ? On a supported PostgreSQL version, try `jsonb_set_lax` with `use_json_null` and `delete_key`.

### Exercise 20 — Preserving missing when exporting JSON

Build output from records 2 and 3, keeping `email:null` for record 2 while **omitting the email key** for record 3. Use `jsonb_build_object`, `CASE`, and `||`.

### Exercise 21 — LATERAL JSON arrays

Use `jsonb_array_elements` to count `items` elements per record, guarding non-arrays. Why is `COUNT(*)` after `LEFT JOIN LATERAL` inappropriate for counting elements on documents without `items`?

### Exercise 22 — Indexing

Create a GIN index on `payload` and an expression index on `payload #>> '{profile,email}'`. State which queries benefit from each. Why does the text index fail to distinguish missing from JSON null?

### Exercise 23 — MySQL

Write `JSON_CONTAINS_PATH` checking `$.profile.email` on `{"profile":{"email":null}}` and `{"profile":{}}`. How do the boolean results differ?

### Exercise 24 — SQL Server and SQLite

For SQL Server, explain why `JSON_VALUE(...) IS NULL` does not prove a path is missing and how `OPENJSON` exposes keys/types. For SQLite, write `json_type(doc,'$.a')` for JSON null and missing.

### Exercise 25 — Oracle

Explain the difference between `JSON_EXISTS` and `JSON_VALUE`. Which cases cause scalar extraction to return SQL NULL even when the path may exist?

### Exercise 26 — PATCH API

A profile update API receives three payloads:

```json
{}
```

```json
{"phone":null}
```

```json
{"phone":""}
```

Write handling rules under **custom partial update**. Then explain why **JSON Merge Patch RFC 7396** uses null to **remove a member**, and how **JSON Patch RFC 6902** separates `remove` from replace-to-null.

### Exercise 27 — Data type validation

A customer has `{"profile":{"email":false}}`. Why does `#>>` returning text `false` not suffice to consider the email valid? Design a two-step validation: JSON type and email format.

### Exercise 28 — Multi-tenant access control

Write a query retrieving string emails for tenant 10 without reading tenant 20. Why does having a valid JSONPath not replace authorization checks?

### Exercise 29 — Comparing two queries

A developer replaces:

```sql
WHERE payload @> '{"profile":{"email":null}}'::jsonb
```

with:

```sql
WHERE payload #>> '{profile,email}' IS NULL
```

Identify **at least three records** in the lab where the results differ. Which query is appropriate when selecting **JSON null where the key actually exists**?

### Exercise 30 — Comprehensive design

You are building a profile sync system from multiple partners. Incoming JSON may miss `email`, have `email:null`, `email:""`, `email:"null"`, wrong-type email, or root NULL. Design:

1. The missing/null/empty contract.
2. Relational column schema and JSONB metadata.
3. State-classification query and type validation.
4. A PATCH strategy preserving delete intent separately from missing data.
5. Workload- and tenant-aligned indexes.
6. Regression tests covering all states.
7. Safe error classification/logging without exposing PII.

## 29. Safe JSON handling checklist

### When reading

- [ ] Is the JSON path specified to the exact level?
- [ ] Does the result need to be JSONB or text/SQL scalar?
- [ ] Do you need to distinguish missing keys from JSON null keys?
- [ ] Is the parent verified to be the expected object/array type?
- [ ] Are root SQL NULL, root JSON null, and string `"null"` accounted for?
- [ ] Are `false`, `0`, `""`, and `[]` treated properly as present values?

### When filtering

- [ ] Are `?`/path existence checks used for presence instead of `->> IS NULL` alone?
- [ ] When checking JSON null, is `'null'::jsonb`/type comparison used accurately?
- [ ] Are tenant, authorization, and business data states filtered properly?
- [ ] Are JSONPath lax/strict modes understood properly?
- [ ] Is NULL behavior in boolean expressions clear?

### When updating

- [ ] Is **assigning JSON null** distinguished from **deleting a key**?
- [ ] Is `jsonb_set` guarded against SQL NULL arguments?
- [ ] Do intermediate parent paths already exist with the right types?
- [ ] Are null-stripping or state-losing flattening operations avoided when needed?
- [ ] Are transactions, affected-row checks, and concurrency controls in place?

### When integrating with applications

- [ ] Is custom PATCH, Merge Patch, or JSON Patch specified clearly?
- [ ] Does the JSON library provide explicit `containsKey`/presence checks?
- [ ] Does DTO deserialization accidentally collapse missing and null?
- [ ] Are boundary cases, wrong types, string `"null"`, and root array/null documents tested?
- [ ] Are JSON payloads/PII protected in logs?

### When optimizing and porting DBMSs

- [ ] Do operator classes/indexes match the actual JSON operators used?
- [ ] Was correctness verified before EXPLAIN/benchmarking?
- [ ] Were dialect differences in `JSON_EXTRACT`/`JSON_VALUE`/`json_type`/`JSON_EXISTS` checked?
- [ ] Were DBMS versions, collations, return types, and limits verified?
- [ ] Are there regression tests between source and target systems?

## 30. Decision flowchart: reading a JSON field

```text
              NEED TO READ payload.profile.email
                            |
                            v
                     payload IS NULL?
                     /            \
                   Yes             No
                   |                |
                   v                v
            SQL NULL document    Is root an object?
                                 /             \
                               No              Yes
                                |              |
                                v              v
                          JSON null /      Has profile key?
                          array / scalar   /            \
                                         No             Yes
                                           |             |
                                           v             v
                                    PROFILE_MISSING   Is profile an object?
                                                       /          \
                                                     No           Yes
                                                       |           |
                                                       v           v
                                                 null / wrong    Has email key?
                                                 type             /        \
                                                                No         Yes
                                                                 |          |
                                                                 v          v
                                                           EMAIL_MISSING  jsonb_typeof?
                                                                             |
                                                 +------------+--------------+-----------+
                                                 |            |                          |
                                               null         string                number/boolean/
                                                 |            |                   array/object
                                                 v            v                          v
                                            JSON_NULL      Read text and          Validate type or
                                            (key exists)   validate email         reject per schema
```

## 31. Summary

**Querying JSON paths** is not just memorizing `->`, `->>`, `#>`, and `#>>`. The hardest part is understanding **what value is actually represented**: a key with a normal value, a key with JSON null, a missing key, a mistyped parent, a SQL NULL document, a JSON null root, or a literal string containing `"null"`.

In PostgreSQL, `->` and `#>` preserve JSONB values so you can distinguish JSON null from SQL NULL when combined with `IS NULL`, `= 'null'::jsonb`, and `jsonb_typeof`. Conversely, `->>` and `#>>` turn both JSON null and missing paths into SQL NULL—fine when you only need scalar text, but **insufficient when you need to know whether a key was sent**. The `?` operator and JSONPath functions test presence, provided you understand the inspected level, object parent, and lax/strict modes.

When updating, **setting `'null'::jsonb` is not the same as deleting a key with `#-`**, and passing SQL NULL into update functions must never be confused with JSON null. When exporting JSON, flattening to records, or building objects from SQL NULL, "missing" can also accidentally turn into "present with null." In APIs, **JSON Merge Patch** and **JSON Patch** define distinct semantics for null vs. removal.

The durable principle is to **check presence, check JSON type, and only then extract and interpret the value according to the business contract**. Doing this alongside boundary tests, appropriate indexes, permission/tenant checks, and awareness of differences across PostgreSQL, MySQL, SQL Server, SQLite, and Oracle keeps your system faithful to data intent instead of silently collapsing distinct states into a single NULL.
