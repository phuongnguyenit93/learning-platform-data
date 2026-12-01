# Partial JSON Document Updates Across Database Engines in SQL

A customer profile can store flexible attributes in a JSON column:

~~~json
{
  "ten": "An",
  "dia_chi": {
    "thanh_pho": "Hà Nội",
    "quan": "Ba Đình"
  },
  "cai_dat": {
    "chu_de": "sang",
    "nhan_email": true
  },
  "diem": 12,
  "tags": ["web", "vip"]
}
~~~

Suppose the user only changes their theme from `"sang"` to `"toi"`. If the application reads the entire JSON, edits one attribute, and writes back the whole document, it may transfer unnecessary data and risk **overwriting concurrent changes** from another request. Many DBMSs support SQL statements that update **a single path** inside a JSON document:

~~~sql
-- PostgreSQL:
UPDATE ho_so_khach
SET tai_lieu = jsonb_set(
    tai_lieu,
    '{cai_dat,chu_de}',
    to_jsonb('toi'::text)
)
WHERE id = 101;
~~~

However, there is **no single unified syntax** across all DBMSs. PostgreSQL uses `jsonb_set` and `jsonb` operators; MySQL has `JSON_SET`/`JSON_REPLACE`/`JSON_REMOVE`; SQL Server has `JSON_MODIFY`; Oracle has `JSON_TRANSFORM` and `JSON_MERGEPATCH`; and SQLite has `json_set`/`json_insert`/`json_remove`/`json_patch`.

This lesson belongs to **Database SQL → Extended Data Types → Partial JSON Document Updates Across Database Engines**. The goal is knowing how to **pick the right function for adding/modifying/removing, handle missing keys and JSON null, manipulate arrays, and update safely under concurrency**, while never confusing **logical partial updates** with **physical byte-level partial writes at storage level**.

## 1. Why does JSON data need path-based update operations?

JSON fits data whose structure varies by product: user preferences, variable product attributes, event metadata, integration settings, and external payloads. Still, individual attributes are frequently modified independently.

For example, a request:

~~~text
Change theme to "toi"
~~~

should not need to read and rewrite:

~~~text
Name, address, devices, history, tags,
and extra attributes of the entire profile.
~~~

The ideal SQL statement expresses the **exact intent**:

~~~text
Find row with id = 101 and matching organization
  → replace value at $.cai_dat.chu_de
  → leave unrelated branches logically untouched
  → verify version if needed
  → COMMIT as one SQL transaction
~~~

### 1.1. Two meanings of "partial update"

| Concept | Meaning | Automatically implied by a path-update SQL statement? |
| --- | --- | --- |
| **Logical partial update** | Only modifies/adds/removes the specified JSON branches | Usually **yes** if the function is used properly |
| **Physical partial update** | Engine writes fewer bytes than the full JSON at storage layer | **Not guaranteed** |
| **Partial binary logging/replication** | Logs or replicates JSON changes as deltas | Requires dedicated mechanism and configuration |
| **Optimistic concurrency** | Detects whether someone else edited the row since you read it | **Not automatic** just from using `JSON_SET` |
| **JSON Patch** | Operation format defined by RFC 6902 | **Not synonymous** with DBMS `JSON_SET` functions |

For instance, PostgreSQL `jsonb_set` expresses **replacing one logical value**, yet still participates in MVCC and creates a **new row version**; there is no guarantee of "modifying just a few bytes in place on disk."

### 1.2. When should an attribute NOT be placed in JSON?

Columns used in JOINs, indexed filters, and business invariants across most queries—such as `to_chuc_id`, `khach_hang_id`, `trang_thai`, `so_du`—should usually be **typed relational columns**. JSON does not replace foreign keys, `CHECK`, `UNIQUE`, relational design, and transactions.

A very common hybrid model:

~~~sql
CREATE TABLE ho_so_khach (
    id BIGINT PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    phien_ban BIGINT NOT NULL DEFAULT 0,
    tai_lieu JSONB NOT NULL
);
~~~

Core business keys live in **SQL columns**, while `tai_lieu` holds extended attributes. This is the starting point for the PostgreSQL examples that follow.

## 2. Understanding paths, objects, arrays, values, and absence

Paths identify the target location inside a document.

~~~json
{
  "cai_dat": {
    "chu_de": "sang",
    "nhan_email": true
  },
  "tags": ["web", "vip"]
}
~~~

| Location | PostgreSQL `text[]` path | SQL/JSON-style path in MySQL/SQL Server/SQLite/Oracle |
| --- | --- | --- |
| Theme | `'{cai_dat,chu_de}'` | `'$.cai_dat.chu_de'` |
| Receive email | `'{cai_dat,nhan_email}'` | `'$.cai_dat.nhan_email'` |
| First tag | `'{tags,0}'` | `'$.tags[0]'` |
| Second tag | `'{tags,1}'` | `'$.tags[1]'` |
| Entire settings branch | `'{cai_dat}'` | `'$.cai_dat'` |
| A top-level key | `'{ten}'` | `'$.ten'` |

**Do not mix up syntax:** PostgreSQL `jsonb_set` takes a **TEXT array** path, not the string `'$.cai_dat.chu_de'`. Conversely, MySQL `JSON_SET` and SQLite `json_set` take path strings starting with `$`.

### 2.1. Array indexes usually start at 0

Given:

~~~json
"tags": ["web", "vip"]
~~~

`tags[0]` is `"web"` and `tags[1]` is `"vip"`. Array indexes are **not stable IDs**: inserting or deleting an earlier element shifts the indexes of subsequent elements.

### 2.2. Four easily confused states

In SQL+JSON applications, distinguish clearly:

1. **Missing key:** `{"ten":"An"}` has no `biet_danh` property.
2. **JSON null value:** `{"biet_danh":null}` has the key, with value JSON null.
3. **SQL NULL:** absence of a value at the SQL column/expression layer; e.g., a missing path lookup may yield SQL NULL.
4. **String `"null"`:** `{"biet_danh":"null"}` holds four text characters, distinct from JSON null.

JSON functions in each DBMS handle SQL NULL and JSON null differently. Never guess across engines. When the requirement is **deleting a property**, use the DBMS's **path-removal function** rather than assuming passing SQL NULL to a setter will delete it.

### 2.3. Objects and arrays differ under "update"

- **Objects** contain key/value pairs; updating a key replaces that key's value.
- **Arrays** contain ordered elements; updating an index **replaces one element by position**, not by business key.
- **Appending to the end of an array** differs from **replacing the current last element**.
- **Deleting an array element** shifts later indexes.
- **Replacing an entire object** differs from **merging keys within an object**; several JSON merge operators perform only a *shallow merge*.

## 3. Self-contained PostgreSQL practice dataset

Use a **dedicated schema on a test database**, never production. You need privileges to create schemas and tables. The schema name `bai366` isolates this lab from other exercises.

~~~sql
CREATE SCHEMA bai366;

CREATE TABLE bai366.ho_so (
    id BIGINT PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    tai_lieu JSONB NOT NULL,
    phien_ban BIGINT NOT NULL DEFAULT 0
        CHECK (phien_ban >= 0),
    cap_nhat_luc TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_tai_lieu_la_object
        CHECK (jsonb_typeof(tai_lieu) = 'object')
);

CREATE INDEX idx_ho_so_to_chuc
ON bai366.ho_so (to_chuc_id, id);

INSERT INTO bai366.ho_so
    (id, to_chuc_id, tai_lieu)
VALUES
(
    101,
    10,
    '{
      "ten": "An",
      "dia_chi": {
        "thanh_pho": "Hà Nội",
        "quan": "Ba Đình"
      },
      "cai_dat": {
        "chu_de": "sang",
        "nhan_email": true
      },
      "diem": 12,
      "tags": ["web", "vip"],
      "thiet_bi": [
        {"id":"dt-an","loai":"dien_thoai","da_tin_cay":true},
        {"id":"lap-an","loai":"laptop","da_tin_cay":false}
      ]
    }'::jsonb
),
(
    102,
    10,
    '{
      "ten":"Bình",
      "dia_chi":{"thanh_pho":"Đà Nẵng"},
      "cai_dat":{"chu_de":"toi","nhan_email":false},
      "diem":0,
      "tags":[],
      "thiet_bi":[]
    }'::jsonb
),
(
    103,
    20,
    '{
      "ten":"Chi",
      "cai_dat":{},
      "tags":["app"],
      "thiet_bi":[]
    }'::jsonb
);

SELECT
    id,
    to_chuc_id,
    phien_ban,
    tai_lieu #>> '{cai_dat,chu_de}' AS chu_de,
    tai_lieu #>> '{dia_chi,thanh_pho}' AS thanh_pho
FROM bai366.ho_so
ORDER BY id;
~~~

Initial logical result:

| id | to_chuc_id | phien_ban | chu_de | thanh_pho |
| ---: | ---: | ---: | --- | --- |
| 101 | 10 | 0 | sang | Hà Nội |
| 102 | 10 | 0 | toi | Đà Nẵng |
| 103 | 20 | 0 | NULL (missing path) | NULL (missing branch) |

The three JSON documents are intentionally different:

- Profile 101 has all branches populated, two tags, and two devices.
- Profile 102 has empty arrays and an existing settings branch.
- Profile 103 **lacks `dia_chi`**, used to observe intermediate-branch creation rules.

**Testing convention:** sample UPDATE statements are wrapped in `BEGIN ... ROLLBACK` so you can observe changes **inside a transaction** without mutating the initial dataset. Use `COMMIT` only when you intentionally want to persist changes; do not run examples sequentially and expect version 0 if you committed earlier.

## 4. Before updating: reading JSON with the right types

PostgreSQL provides operators to inspect data:

~~~sql
SELECT
    id,
    tai_lieu -> 'cai_dat' AS cai_dat_json,
    tai_lieu ->> 'ten' AS ten_text,
    tai_lieu #> '{dia_chi,thanh_pho}' AS thanh_pho_json,
    tai_lieu #>> '{dia_chi,thanh_pho}' AS thanh_pho_text
FROM bai366.ho_so
ORDER BY id;
~~~

Distinctions:

| Operator | Output | Example |
| --- | --- | --- |
| `->` | JSONB at direct key/index | `tai_lieu -> 'tags'` |
| `->>` | TEXT at direct key/index | `tai_lieu ->> 'ten'` |
| `#>` | JSONB at multi-level path | `tai_lieu #> '{cai_dat,chu_de}'` |
| `#>>` | TEXT at multi-level path | `tai_lieu #>> '{cai_dat,chu_de}'` |
| `?` | Checks key or string element at **top level** of left JSONB value | `tai_lieu ? 'cai_dat'` |
| `jsonb_typeof` | JSON type at inspected position | `jsonb_typeof(tai_lieu->'tags')` |

For missing keys, path operators return **SQL NULL**. For an actual JSON null, `#>` returns JSONB `null`, whereas `#>>` converts to SQL TEXT/NULL under scalar extraction semantics.

### 4.1. Do not use ->> to build new JSON values

`tai_lieu ->> 'tags'` turns a JSON array into display TEXT, not a structured JSON array. To concatenate arrays, read `tai_lieu -> 'tags'` (JSONB), never `->>` followed by string concatenation.

### 4.2. Check JSON types before operating

~~~sql
SELECT
    id,
    jsonb_typeof(tai_lieu->'diem') AS kieu_diem,
    jsonb_typeof(tai_lieu->'tags') AS kieu_tags,
    jsonb_typeof(tai_lieu->'dia_chi') AS kieu_dia_chi
FROM bai366.ho_so
ORDER BY id;
~~~

When a path does not exist, `jsonb_typeof(SQL NULL)` returns SQL NULL; for actual JSON null, it returns TEXT `'null'`. This cleanly distinguishes **absent** from **JSON null**.

## 5. PostgreSQL: jsonb_set updates a value at a path

Core signature:

~~~sql
jsonb_set(
    target      jsonb,
    path        text[],
    new_value   jsonb,
    create_if_missing boolean DEFAULT true
)
~~~

A safer UPDATE also scopes by **organization/tenant** and row key:

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET
    tai_lieu = jsonb_set(
        tai_lieu,
        '{cai_dat,chu_de}',
        to_jsonb('toi'::text),
        false
    ),
    phien_ban = phien_ban + 1,
    cap_nhat_luc = clock_timestamp()
WHERE id = 101
  AND to_chuc_id = 10
RETURNING
    id,
    phien_ban,
    tai_lieu #>> '{cai_dat,chu_de}' AS chu_de_moi;

ROLLBACK;
~~~

Inside the transaction, `chu_de_moi = 'toi'` and `phien_ban = 1`. After ROLLBACK, the row reverts to its original value and version.

**Argument breakdown:**

- `tai_lieu`: existing JSONB document.
- `'{cai_dat,chu_de}'`: two-level path, parsed as `text[]`.
- `to_jsonb('toi'::text)`: converts SQL string to **JSON string** `"toi"`.
- `false`: **do not create a new key** if the final path segment does not exist.
- `WHERE id=101 AND to_chuc_id=10`: prevents updating profiles outside the tenant scope.

### 5.1. create_if_missing = true vs. false

~~~sql
-- Creates 'ngon_ngu' key which was absent in cai_dat object.
SELECT jsonb_set(
    '{"cai_dat":{"chu_de":"sang"}}'::jsonb,
    '{cai_dat,ngon_ngu}',
    '"vi"'::jsonb,
    true
) AS co_key_moi;

-- Does not create key because create_if_missing=false.
SELECT jsonb_set(
    '{"cai_dat":{"chu_de":"sang"}}'::jsonb,
    '{cai_dat,ngon_ngu}',
    '"vi"'::jsonb,
    false
) AS khong_them_key;
~~~

Logical results:

~~~json
{"cai_dat":{"chu_de":"sang","ngon_ngu":"vi"}}
~~~

and:

~~~json
{"cai_dat":{"chu_de":"sang"}}
~~~

**Do not misunderstand:** `create_if_missing=true` does not mean PostgreSQL automatically creates **missing intermediate objects** along a deep path.

### 5.2. Why use to_jsonb?

~~~sql
SELECT
    to_jsonb('toi'::text) AS chuoi_json,
    to_jsonb(12::integer) AS so_json,
    to_jsonb(true::boolean) AS bool_json;
~~~

The JSON outputs are `"toi"`, `12`, and `true`—**distinct data types**. Passing `'"12"'::jsonb` creates a **string**, not the number 12.

Notice the difference:

~~~sql
SELECT
    jsonb_set('{}'::jsonb, '{diem}', '12'::jsonb) AS diem_la_so,
    jsonb_set('{}'::jsonb, '{diem}', '"12"'::jsonb) AS diem_la_chuoi;
~~~

Never build `"..."` JSON strings manually by concatenating user input. Bind typed parameters and use `to_jsonb` or JSON builders.

## 6. PostgreSQL: when the parent branch does not exist

Profile 103 lacks `dia_chi`. If you run:

~~~sql
SELECT jsonb_set(
    '{"ten":"Chi"}'::jsonb,
    '{dia_chi,thanh_pho}',
    '"Huế"'::jsonb,
    true
);
~~~

the result remains the original document. Reason: `jsonb_set` does not create **intermediate** path objects when the parent branch is missing.

### 6.1. Simple approach: add the entire parent object

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(
    tai_lieu,
    '{dia_chi}',
    jsonb_build_object('thanh_pho', 'Huế'),
    true
)
WHERE id = 103
  AND to_chuc_id = 20
  AND NOT (tai_lieu ? 'dia_chi')
RETURNING id, tai_lieu->'dia_chi' AS dia_chi;

ROLLBACK;
~~~

Inside the transaction, `dia_chi` becomes an object holding `thanh_pho = "Huế"`. The `NOT (tai_lieu ? 'dia_chi')` guard prevents overwriting an already existing object.

### 6.2. General approach: ensure the intermediate object exists

If the business requirement is updating city while **preserving any existing keys inside `dia_chi`**:

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(
    CASE
        WHEN jsonb_typeof(tai_lieu->'dia_chi') = 'object'
            THEN tai_lieu
        WHEN NOT (tai_lieu ? 'dia_chi')
            THEN jsonb_set(
                tai_lieu,
                '{dia_chi}',
                '{}'::jsonb,
                true
            )
        ELSE tai_lieu
    END,
    '{dia_chi,thanh_pho}',
    to_jsonb('Huế'::text),
    true
)
WHERE id = 103
  AND to_chuc_id = 20
  AND (
      NOT (tai_lieu ? 'dia_chi')
      OR jsonb_typeof(tai_lieu->'dia_chi') = 'object'
  )
RETURNING id, tai_lieu->'dia_chi' AS dia_chi;

ROLLBACK;
~~~

This example only creates an empty object when **the key is absent**, or updates an existing object. If `dia_chi` exists as a JSON string/number/null/array, it **does not silently overwrite its type**; the row is excluded by `WHERE`.

**Principle:** handle missing keys and wrong types by explicit contract. Never blindly overwrite an unexpected value with `{}` just to keep an UPDATE from failing.

## 7. PostgreSQL: deleting a key vs. setting JSON null

Two different intents:

- "Remove nickname completely" → **delete the property**.
- "Confirm nickname is unknown" → **keep the key, value JSON null**.

### 7.1. Deleting keys with #- and -

~~~sql
SELECT
    '{"ten":"An","dia_chi":{"thanh_pho":"Hà Nội","quan":"Ba Đình"}}'::jsonb
        #- '{dia_chi,quan}' AS bo_quan;

SELECT
    '{"ten":"An","ghi_chu":"kiem_tra"}'::jsonb
        - 'ghi_chu' AS bo_key_cap_cao_nhat;
~~~

`#-` deletes an element at a **multi-level path**. `- 'ghi_chu'` deletes a direct key on a **top-level object** (or has array semantics for other operand types). Do not mix up these operators on multi-level paths.

In practice:

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = tai_lieu #- '{dia_chi,quan}'
WHERE id = 101 AND to_chuc_id = 10
RETURNING tai_lieu->'dia_chi' AS dia_chi_sau_xoa;

ROLLBACK;
~~~

`dia_chi` retains `thanh_pho` while `quan` is removed.

### 7.2. Writing JSON null intentionally

~~~sql
SELECT jsonb_set(
    '{"ten":"An"}'::jsonb,
    '{biet_danh}',
    'null'::jsonb,
    true
) AS co_key_null;
~~~

Result:

~~~json
{"ten":"An","biet_danh":null}
~~~

Verify the difference:

~~~sql
SELECT
    '{"biet_danh":null}'::jsonb ? 'biet_danh' AS key_ton_tai,
    jsonb_typeof(
        '{"biet_danh":null}'::jsonb -> 'biet_danh'
    ) AS kieu_json,
    '{}'::jsonb ? 'biet_danh' AS key_vang_mat;
~~~

Results: `true`, `'null'`, `false` respectively.

### 7.3. jsonb_set_lax and SQL NULL

PostgreSQL versions supporting `jsonb_set_lax` let you choose behavior when **`new_value` is SQL NULL**:

~~~sql
SELECT jsonb_set_lax(
    '{"biet_danh":"An A."}'::jsonb,
    '{biet_danh}',
    NULL::jsonb,
    true,
    'delete_key'
) AS da_xoa;
~~~

`'delete_key'` is one selectable policy; other `jsonb_set_lax` policies convert SQL NULL to JSON null, return target unchanged, or raise an exception. This is available in newer PostgreSQL releases (introduced in PostgreSQL 14); do not use it if running an older unsupported version.

**Never pass SQL NULL into standard `jsonb_set` expecting it to delete a key.** Use `#-`/`-` or `jsonb_set_lax` with an explicit policy.

## 8. PostgreSQL: updating multiple paths

`jsonb_set` modifies **one path per call**. To update both theme and email notification setting in **one UPDATE**, nest the calls:

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(
    jsonb_set(
        tai_lieu,
        '{cai_dat,chu_de}',
        to_jsonb('toi'::text),
        true
    ),
    '{cai_dat,nhan_email}',
    to_jsonb(false::boolean),
    true
)
WHERE id = 101
  AND to_chuc_id = 10
RETURNING
    id,
    tai_lieu->'cai_dat' AS cai_dat_moi;

ROLLBACK;
~~~

Each `jsonb_set` returns a new JSONB document at the SQL expression level. The outer call receives the inner call's output; this executes as a **single expression inside one UPDATE**, not two transactions.

### 8.1. Avoid confusing with the || operator

PostgreSQL's `jsonb || jsonb` concatenates/merges at the **top level**, not a recursive deep merge across nested objects.

~~~sql
SELECT
    '{"cai_dat":{"chu_de":"sang","nhan_email":true}}'::jsonb
    ||
    '{"cai_dat":{"chu_de":"toi"}}'::jsonb
    AS gop_cap_cao_nhat;
~~~

Result:

~~~json
{"cai_dat":{"chu_de":"toi"}}
~~~

The `nhan_email` key **is lost** because the entire `cai_dat` object on the right replaced the matching top-level key on the left. That is a **shallow merge**, not an isolated update of `cai_dat.chu_de`.

To preserve `nhan_email`, use `jsonb_set` with the exact path, or implement a deep merge with explicitly defined semantics.

### 8.2. Building a JSON object from SQL data

~~~sql
SELECT jsonb_build_object(
    'chu_de', 'toi',
    'nhan_email', false,
    'so_mau', 3
) AS object_json;
~~~

`jsonb_build_object` builds properly typed objects without manual JSON string concatenation. However, using it to overwrite the **entire `cai_dat` branch** drops any unlisted keys—even though the JSON construction itself is valid.

## 9. PostgreSQL: array operations by position

An's document has:

~~~json
"tags": ["web", "vip"]
~~~

### 9.1. Replacing one element

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(
    tai_lieu,
    '{tags,1}',
    '"khach_than_thiet"'::jsonb,
    false
)
WHERE id = 101 AND to_chuc_id = 10
RETURNING tai_lieu->'tags' AS tags_moi;

ROLLBACK;
~~~

Inside the transaction, `tags` becomes:

~~~json
["web", "khach_than_thiet"]
~~~

`'{tags,1}'` targets the **second** element. This **replaces the element**, rather than inserting a new one at index 1.

### 9.2. Inserting an element before index 1

PostgreSQL provides `jsonb_insert`:

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = jsonb_insert(
    tai_lieu,
    '{tags,1}',
    '"uu_tien"'::jsonb,
    false
)
WHERE id = 101 AND to_chuc_id = 10
RETURNING tai_lieu->'tags';

ROLLBACK;
~~~

Logical result:

~~~json
["web", "uu_tien", "vip"]
~~~

The trailing `false` means **insert before the target element**; `true` inserts **after** it for valid array positions.

### 9.3. Appending to the end of an array

For JSONB arrays, `||` performs array concatenation:

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(
    tai_lieu,
    '{tags}',
    (tai_lieu->'tags') || jsonb_build_array('mobile'),
    false
)
WHERE id = 101
  AND to_chuc_id = 10
  AND jsonb_typeof(tai_lieu->'tags') = 'array'
RETURNING tai_lieu->'tags';

ROLLBACK;
~~~

Result:

~~~json
["web", "vip", "mobile"]
~~~

**Type guards matter:** if `tags` is absent, JSON null, or an object, concatenation produces unexpected results or requires separate handling. The `jsonb_typeof(...) = 'array'` condition ensures only rows with valid arrays are modified.

### 9.4. Deleting an array element

~~~sql
SELECT
    '{"tags":["web","vip","mobile"]}'::jsonb
        #- '{tags,1}' AS xoa_tag_thu_hai;
~~~

Result:

~~~json
{"tags":["web","mobile"]}
~~~

After deletion, `"mobile"` shifts from index 2 to index 1. Any code holding stale indexes can end up updating the wrong element.

### 9.5. Avoiding duplicate tags

If `tags` is an array of strings and business rules disallow duplicates:

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(
    tai_lieu,
    '{tags}',
    (tai_lieu->'tags') || jsonb_build_array('vip'),
    false
)
WHERE id = 101
  AND to_chuc_id = 10
  AND jsonb_typeof(tai_lieu->'tags') = 'array'
  AND NOT ((tai_lieu->'tags') ? 'vip')
RETURNING id, tai_lieu->'tags';

ROLLBACK;
~~~

Since profile 101 already contains `"vip"`, the UPDATE returns **0 rows**. The `?` operator on a JSONB array checks for string elements **at the top level of that array**. Do not use this to search nested keys inside child objects without checking structure.

## 10. PostgreSQL: updating an array object by ID instead of position

Example:

~~~json
"thiet_bi": [
  {"id":"dt-an","loai":"dien_thoai","da_tin_cay":true},
  {"id":"lap-an","loai":"laptop","da_tin_cay":false}
]
~~~

A short operation:

~~~sql
SELECT jsonb_set(
    '{"thiet_bi":[{"id":"dt-an","da_tin_cay":true},{"id":"lap-an","da_tin_cay":false}]}'::jsonb,
    '{thiet_bi,1,da_tin_cay}',
    'true'::jsonb,
    false
);
~~~

updates the second element. However, if the array was reordered earlier, index 1 may no longer be the laptop.

### 10.1. Pattern: match by business key and rebuild the array

To locate an object element by `id`, expand the array, update the matching element, and re-aggregate in original order:

~~~sql
BEGIN;

UPDATE bai366.ho_so AS h
SET tai_lieu = jsonb_set(
    h.tai_lieu,
    '{thiet_bi}',
    (
        SELECT COALESCE(
            jsonb_agg(
                CASE
                    WHEN e.phan_tu->>'id' = 'lap-an'
                    THEN jsonb_set(
                        e.phan_tu,
                        '{da_tin_cay}',
                        'true'::jsonb,
                        true
                    )
                    ELSE e.phan_tu
                END
                ORDER BY e.vi_tri
            ),
            '[]'::jsonb
        )
        FROM jsonb_array_elements(h.tai_lieu->'thiet_bi')
             WITH ORDINALITY AS e(phan_tu, vi_tri)
    ),
    false
)
WHERE h.id = 101
  AND h.to_chuc_id = 10
  AND jsonb_typeof(h.tai_lieu->'thiet_bi') = 'array'
RETURNING h.tai_lieu->'thiet_bi';

ROLLBACK;
~~~

**Explanation:**

- `jsonb_array_elements` expands the array into JSONB rows.
- `WITH ORDINALITY` attaches a **1-based** sequence number in SQL output, unlike 0-based JSON array indexes.
- `CASE` updates the object with `id='lap-an'`.
- `jsonb_agg(... ORDER BY vi_tri)` rebuilds the array while **preserving order**.
- `COALESCE(..., '[]'::jsonb)` handles empty arrays.
- `jsonb_set` assigns the updated `thiet_bi` branch.

This is accurate by **business key**, though it **rebuilds the entire array**. If arrays are large, updated frequently by ID, and need uniqueness constraints, consider a **relational child table `thiet_bi(khach_id, thiet_bi_id, ...)`** instead of a JSON array.

### 10.2. Verify whether the target element actually exists

The pattern above still rewrites the array even if device `lap-an` is absent. If business rules require "error when not found," add a matching existence predicate and verify affected rows/before-after values rather than reporting success blindly.

## 11. PostgreSQL: incrementing a number inside JSON without application read–modify–write

Profile 101 has:

~~~json
"diem": 12
~~~

Incrementing via SQL:

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET
    tai_lieu = jsonb_set(
        tai_lieu,
        '{diem}',
        to_jsonb(((tai_lieu->>'diem')::INTEGER + 1)),
        false
    ),
    phien_ban = phien_ban + 1
WHERE id = 101
  AND to_chuc_id = 10
  AND jsonb_typeof(tai_lieu->'diem') = 'number'
RETURNING
    id,
    tai_lieu->'diem' AS diem_moi,
    phien_ban;

ROLLBACK;
~~~

Inside the transaction, points become **13** and version becomes **1**.

**Why shouldn't this happen in application memory?**

~~~text
Client A reads diem=12
Client B reads diem=12
Client A writes whole JSON with diem=13
Client B writes whole JSON with diem=13
Expected after two +1 updates: 14
Actual result: 13 (lost update)
~~~

With an `UPDATE` based on **the current database column value**, concurrent updates to the same row serialize under DBMS row locks/MVCC; in many cases this prevents stale-JSON overwrites. Still, do not treat it as **a guarantee for all business invariants or isolation levels**. When a caller acts on previously read state expecting no intervening edits, use **optimistic concurrency control**.

### 11.1. Watch out for mistyped JSON values

`(tai_lieu->>'diem')::INTEGER` fails if the value cannot parse as an integer or overflows `INTEGER`. Checking `jsonb_typeof(...) = 'number'` only confirms the JSON type is number—it **does not prove the value fits `INTEGER`**, nor that it has no fractional part.

In production, validate schemas, enforce numeric bounds, consider `NUMERIC` over `INTEGER`, and classify errors. Never stringify numbers and manipulate them with string concatenation.

## 12. PostgreSQL: preventing full-document overwrites with a version column

If an application must read a document, modify several attributes, and send it back, use a **version column** to detect concurrent modifications.

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET
    tai_lieu = jsonb_set(
        tai_lieu,
        '{cai_dat,chu_de}',
        to_jsonb('toi'::text),
        true
    ),
    phien_ban = phien_ban + 1,
    cap_nhat_luc = clock_timestamp()
WHERE id = 101
  AND to_chuc_id = 10
  AND phien_ban = 0
RETURNING
    id,
    phien_ban,
    tai_lieu #>> '{cai_dat,chu_de}' AS chu_de_moi;

ROLLBACK;
~~~

If another transaction already committed and bumped `phien_ban` to 1, an UPDATE requiring `phien_ban=0` affects **0 rows**. The application must re-read, decide to merge/retry, or report a conflict; **never treat 0 affected rows as success**.

### 12.1. Rules for versioning to actually work

- **Every write path** that can contend must increment `phien_ban` under the same rule.
- Clients retain the version read and echo it back on write.
- `UPDATE` includes `id`, `to_chuc_id`, and version; if version mismatches, zero rows change.
- Inspect `RETURNING` or affected row count.
- On retry, avoid duplicate side effects and re-evaluate intermediate state changes.
- Version protects **a single row**; multi-row invariants still require transactions, constraints, and proper isolation.

### 12.2. SQL path updates can still conflict logically

If two users both edit `cai_dat.chu_de`—even using `jsonb_set`—one overwrites the other unless a conflict-resolution contract exists. Path updates **narrow the blast radius**, rather than deciding "who wins" when editing the exact same field.

## 13. PostgreSQL: updating multiple rows matching a JSON predicate

Example: switch theme for profiles in organization 10 **currently using the light theme**:

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET
    tai_lieu = jsonb_set(
        tai_lieu,
        '{cai_dat,chu_de}',
        '"toi"'::jsonb,
        false
    ),
    phien_ban = phien_ban + 1
WHERE to_chuc_id = 10
  AND tai_lieu #>> '{cai_dat,chu_de}' = 'sang'
RETURNING id, tai_lieu->'cai_dat' AS cai_dat;

ROLLBACK;
~~~

On the initial dataset, only profile **101** matches. Profile 102 already has `toi`; profile 103 belongs to organization 20.

### 13.1. Filtering JSON with containment

PostgreSQL JSONB supports `@>`:

~~~sql
SELECT id
FROM bai366.ho_so
WHERE tai_lieu @> '{"cai_dat":{"chu_de":"sang"}}'::jsonb;
~~~

This checks whether the left JSON contains the structure required on the right. For suitable workloads, a GIN index can accelerate containment, though not every JSON query uses GIN effectively.

### 13.2. Path updates do not automatically scope tenants

A statement:

~~~sql
UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(...);
~~~

without a `WHERE` clause updates **every row**. Always enforce `WHERE id`, `to_chuc_id`, authorization checks, and Row-Level Security where appropriate. A JSON path only scopes **fields within one document**, never **which rows are updated**.

## 14. MySQL: JSON_SET, JSON_REPLACE, JSON_INSERT, and JSON_REMOVE

MySQL with a `JSON` column provides distinct modification functions:

| MySQL Function | Existing path | Missing leaf path that can be added |
| --- | --- | --- |
| `JSON_SET` | **Replaces value** | **Adds** when valid |
| `JSON_REPLACE` | **Replaces value** | Does not add |
| `JSON_INSERT` | Keeps old value | **Adds** when valid |
| `JSON_REMOVE` | **Deletes** path | No-op if path does not exist |
| `JSON_ARRAY_APPEND` | Appends to array at path | Depends on path/input type |
| `JSON_ARRAY_INSERT` | Inserts at array index | Depends on position and structure |

These are **MySQL** functions; do not use them directly in PostgreSQL.

### 14.1. Self-contained MySQL syntax

Create a separate MySQL demo table:

~~~sql
CREATE TABLE ho_so_json_demo (
    id BIGINT PRIMARY KEY,
    to_chuc_id INT NOT NULL,
    tai_lieu JSON NOT NULL,
    phien_ban BIGINT NOT NULL DEFAULT 0
) ENGINE=InnoDB;

INSERT INTO ho_so_json_demo
    (id, to_chuc_id, tai_lieu)
VALUES
(
    101,
    10,
    JSON_OBJECT(
        'ten', 'An',
        'cai_dat', JSON_OBJECT(
            'chu_de', 'sang',
            'nhan_email', JSON_EXTRACT('true', '$')
        ),
        'tags', JSON_ARRAY('web', 'vip'),
        'diem', 12
    )
);

SELECT JSON_EXTRACT(tai_lieu, '$.cai_dat.chu_de') AS theme_json,
       JSON_UNQUOTE(
           JSON_EXTRACT(tai_lieu, '$.cai_dat.chu_de')
       ) AS theme_text
FROM ho_so_json_demo
WHERE id = 101;
~~~

`JSON_EXTRACT` returns a JSON value; `JSON_UNQUOTE` is handy when you need a SQL string without JSON quotes. MySQL also supports `->` and `->>` in supported contexts.

### 14.2. JSON_SET: insert or update

~~~sql
START TRANSACTION;

UPDATE ho_so_json_demo
SET tai_lieu = JSON_SET(
    tai_lieu,
    '$.cai_dat.chu_de', 'toi',
    '$.cai_dat.ngon_ngu', 'vi'
)
WHERE id = 101
  AND to_chuc_id = 10;

SELECT JSON_EXTRACT(tai_lieu, '$.cai_dat')
FROM ho_so_json_demo
WHERE id = 101;

ROLLBACK;
~~~

MySQL accepts **multiple path/value pairs** in a single `JSON_SET`, avoiding nested calls for simple cases unlike PostgreSQL.

Expected logical result inside the transaction:

~~~json
{"chu_de":"toi","nhan_email":true,"ngon_ngu":"vi"}
~~~

MySQL `JSON_SET` evaluates path/value pairs sequentially within the same call; later paths observe changes made by earlier pairs. If paths overlap, verify the result rather than assuming parallel evaluation over an immutable snapshot.

### 14.3. JSON_REPLACE and JSON_INSERT

~~~sql
SELECT
    JSON_REPLACE('{"a":1}' , '$.a', 2, '$.b', 3)
        AS replace_khong_them_b,
    JSON_INSERT('{"a":1}' , '$.a', 2, '$.b', 3)
        AS insert_khong_ghi_de_a;
~~~

Logical results:

~~~json
{"a":2}
~~~

and:

~~~json
{"a":1,"b":3}
~~~

Clear choice:

- Must **require key to exist** before updating → `JSON_REPLACE` (if missing, JSON stays unchanged, so the app must still detect **0 logical change**).
- Must **add only when key is missing** → `JSON_INSERT`.
- Want **upsert (add or replace)** → `JSON_SET`.

### 14.4. JSON_REMOVE deletes properties

~~~sql
SELECT JSON_REMOVE(
    '{"cai_dat":{"chu_de":"sang","nhan_email":true}}',
    '$.cai_dat.nhan_email'
) AS cai_dat_sau_xoa;
~~~

Result:

~~~json
{"cai_dat":{"chu_de":"sang"}}
~~~

`JSON_REMOVE` does not take a replacement value—only the JSON document and one or more paths to remove.

### 14.5. Creating JSON objects/arrays with the right types

~~~sql
SELECT
    JSON_SET(
        '{"profile":{}}',
        '$.profile.flags',
        JSON_ARRAY('web','vip')
    ) AS flags_la_mang,
    JSON_SET(
        '{}',
        '$.settings',
        JSON_OBJECT('chu_de','toi')
    ) AS settings_la_object;
~~~

Passing a SQL string like `'[1,2]'` directly may cause MySQL to store it as a **JSON string** rather than an array depending on context. Always use `JSON_ARRAY`, `JSON_OBJECT`, or `JSON_EXTRACT`/explicit JSON values when inserting **structured JSON**.

### 14.6. Missing parent path

If `$.dia_chi` does not exist or is not an object, do not assume `JSON_SET(doc,'$.dia_chi.thanh_pho','Huế')` will construct the entire parent chain automatically. Adding nested paths depends on existing structure; invalid intermediate paths can be ignored.

A clearer pattern is **creating the parent object first**, then updating child keys as needed, and verifying the output:

~~~sql
-- When dia_chi is known to be absent:
SELECT JSON_SET(
    '{"ten":"Chi"}',
    '$.dia_chi',
    JSON_OBJECT('thanh_pho','Huế')
);
~~~

If `dia_chi` already holds data, replacing the whole object **drops sibling keys**; check existence first or target child paths when the parent object exists.

## 15. MySQL: JSON arrays and appending elements

MySQL arrays use paths like `$.tags[0]` and `$.tags[1]`.

### 15.1. Replacing an element at an existing position

~~~sql
SELECT JSON_SET(
    '{"tags":["web","vip"]}',
    '$.tags[1]',
    'khach_than_thiet'
) AS tags_sau_sua;
~~~

Result:

~~~json
{"tags":["web","khach_than_thiet"]}
~~~

### 15.2. Appending to the end

~~~sql
SELECT JSON_ARRAY_APPEND(
    '{"tags":["web","vip"]}',
    '$.tags',
    'mobile'
) AS tags_moi;
~~~

Result:

~~~json
{"tags":["web","vip","mobile"]}
~~~

### 15.3. Inserting at an array index

~~~sql
SELECT JSON_ARRAY_INSERT(
    '{"tags":["web","vip"]}',
    '$.tags[1]',
    'uu_tien'
) AS tags_chen;
~~~

Result:

~~~json
{"tags":["web","uu_tien","vip"]}
~~~

Do not confuse `JSON_ARRAY_INSERT` with `JSON_SET`: one **inserts and shifts elements**, while the other **overwrites the existing element** at that index.

### 15.4. Removing an element

~~~sql
SELECT JSON_REMOVE(
    '{"tags":["web","vip","mobile"]}',
    '$.tags[1]'
) AS tags_sau_xoa;
~~~

Result:

~~~json
{"tags":["web","mobile"]}
~~~

Later element indexes shift. When passing multiple array-removal paths in one `JSON_REMOVE` call, sequential evaluation shifts indexes between removals, making multi-remove by index error-prone.

## 16. MySQL: when is partial update actually optimized at storage level?

MySQL InnoDB supports **JSON partial update optimizations** under specific conditions. This is separate from simply naming `JSON_SET` in SQL.

Key conditions for this optimization include:

- The target column must be a proper **`JSON` column**;
- The `UPDATE` modifies the column based on **its own current value** using supported functions (`JSON_SET`, `JSON_REPLACE`, or `JSON_REMOVE` within documented limits);
- Optimization primarily targets **replacing/removing existing values**, not arbitrarily adding new keys/elements in place;
- New value size and **available free space** inside the stored binary layout matter;
- Storage engine, version, mutation type, and internal conditions decide whether in-place optimization actually occurs.

Example query with **potential** to benefit:

~~~sql
UPDATE ho_so_json_demo
SET tai_lieu = JSON_REPLACE(
    tai_lieu,
    '$.cai_dat.chu_de',
    'toi'
)
WHERE id = 101;
~~~

It does not guarantee that **every** execution writes only a few bytes.

### 16.1. Inspecting MySQL JSON storage size

On supported versions:

~~~sql
SELECT
    JSON_STORAGE_SIZE(tai_lieu) AS bytes_luu_tru,
    JSON_STORAGE_FREE(tai_lieu) AS bytes_trong
FROM ho_so_json_demo
WHERE id = 101;
~~~

These functions reveal binary JSON storage size and freed space from partial updates where applicable. They **do not replace I/O, redo/binlog, or end-to-end latency measurement**.

### 16.2. Partial update in replication/binlog is a separate layer

MySQL provides **partial JSON binary logging** in supported versions and binlog modes, e.g., `binlog_row_value_options=PARTIAL_JSON`. Writing `JSON_SET` in SQL **does not automatically prove** either the storage engine or binlog writes optimal deltas.

Check your MySQL version docs, binlog format, replica compatibility, and app configuration. Never flip production flags based on feature names alone.

## 17. SQL Server: JSON_MODIFY in UPDATE

SQL Server provides `JSON_MODIFY(json_expression, path, newValue)` to update a path in a JSON document. Across widely used versions, JSON is stored in `NVARCHAR(MAX)` with `ISJSON` checks; **native `json` type** availability and features depend on SQL Server version/edition.

### 17.1. SQL Server demo table

~~~sql
CREATE TABLE dbo.HoSoJsonDemo (
    Id BIGINT NOT NULL PRIMARY KEY,
    ToChucId INT NOT NULL,
    TaiLieu NVARCHAR(MAX) NOT NULL,
    PhienBan BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT CK_HoSoJsonDemo_IsJson CHECK (ISJSON(TaiLieu) = 1)
);

INSERT INTO dbo.HoSoJsonDemo
    (Id, ToChucId, TaiLieu)
VALUES
(
    101,
    10,
    N'{
       "ten":"An",
       "cai_dat":{"chu_de":"sang","nhan_email":true},
       "tags":["web","vip"]
    }'
);
~~~

All SQL Server examples assume this table; **never run PostgreSQL syntax on SQL Server**.

### 17.2. Updating an existing path

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.HoSoJsonDemo
SET
    TaiLieu = JSON_MODIFY(
        TaiLieu,
        '$.cai_dat.chu_de',
        N'toi'
    ),
    PhienBan = PhienBan + 1
WHERE Id = 101
  AND ToChucId = 10;

SELECT
    Id,
    JSON_VALUE(TaiLieu, '$.cai_dat.chu_de') AS ChuDe
FROM dbo.HoSoJsonDemo
WHERE Id = 101;

ROLLBACK TRANSACTION;
~~~

`JSON_MODIFY` returns the updated JSON document. `JSON_VALUE` extracts a **scalar** as SQL text; `JSON_QUERY` extracts a JSON object/array fragment.

### 17.3. Lax and strict

SQL Server `JSON_MODIFY` supports **path modes**:

- **lax** (default): can add missing keys, and when `newValue` is SQL NULL on an existing object property, **deletes the property**.
- **strict**: requires the target path to exist in applicable cases without adding keys; on an existing object property, SQL NULL writes **JSON null** instead of deleting.

Illustrative example with an object property:

~~~sql
DECLARE @doc NVARCHAR(MAX) = N'{"biet_danh":"An A."}';

SELECT
    JSON_MODIFY(@doc, '$.biet_danh', NULL)
        AS LaxCoTheXoaKey,
    JSON_MODIFY(@doc, 'strict $.biet_danh', NULL)
        AS StrictGhiJsonNull;
~~~

Logical results:

~~~json
{}
~~~

and:

~~~json
{"biet_danh":null}
~~~

**Critical distinction:** never extrapolate SQL Server's `JSON_MODIFY(...,NULL)` to PostgreSQL `jsonb_set(...,NULL)` or MySQL `JSON_SET(...,NULL)`. SQL NULL / JSON null semantics **vary by function and DBMS**.

### 17.4. Inserting a JSON object without turning it into a string

~~~sql
DECLARE @doc NVARCHAR(MAX) = N'{"ten":"Chi"}';

SELECT JSON_MODIFY(
    @doc,
    '$.dia_chi',
    JSON_QUERY(N'{"thanh_pho":"Huế"}')
) AS CoDiaChi;
~~~

`JSON_QUERY` tells SQL Server the new value is a **JSON fragment**, not a plain string to escape and quote.

If you pass `N'{"thanh_pho":"Huế"}'` directly as a plain string, `JSON_MODIFY` escapes its contents and writes a **JSON string**, not an object.

### 17.5. Appending array elements with append

~~~sql
DECLARE @doc NVARCHAR(MAX) = N'{"tags":["web","vip"]}';

SELECT JSON_MODIFY(
    @doc,
    'append $.tags',
    N'mobile'
) AS TagsMoi;
~~~

Result:

~~~json
{"tags":["web","vip","mobile"]}
~~~

`'append $.tags'` is SQL Server-specific path mode syntax. Never use it as a path in PostgreSQL `jsonb_set` or SQLite `json_set`.

### 17.6. Updating two paths by nesting JSON_MODIFY

~~~sql
UPDATE dbo.HoSoJsonDemo
SET TaiLieu = JSON_MODIFY(
    JSON_MODIFY(
        TaiLieu,
        '$.cai_dat.chu_de',
        N'toi'
    ),
    '$.cai_dat.nhan_email',
    CAST(0 AS BIT)
)
WHERE Id = 101 AND ToChucId = 10;
~~~

When passed an appropriate `BIT` value, SQL Server emits a JSON boolean (`false`). Never pass the string `'false'` if business rules expect **boolean false** rather than a JSON string.

### 17.7. Missing parent branches and array edits

In lax mode, SQL Server does not guarantee creating **every missing intermediate path**. Ensure parent objects exist cleanly before updating child paths. `JSON_MODIFY` can replace array items by index or append to arrays, yet **deleting an element while shifting indexes** does not have a single direct helper like MySQL/SQLite `JSON_REMOVE(...,'$.tags[1]')`. Complex array mutations typically require expanding and rebuilding the array via version-appropriate JSON queries or moving the collection into a child table.

## 18. Oracle Database: JSON_TRANSFORM and JSON_MERGEPATCH

Oracle provides rich SQL/JSON capabilities; **exact features and syntax depend on version**. Where `JSON_TRANSFORM` is supported, it is the primary tool for modifying multiple paths in one document.

### 18.1. JSON_TRANSFORM

Conceptual example on an Oracle table `ho_so_khach` with a valid JSON column `tai_lieu`:

~~~sql
UPDATE ho_so_khach
SET tai_lieu = JSON_TRANSFORM(
    tai_lieu,
    SET '$.cai_dat.chu_de' = 'toi',
    REMOVE '$.cai_dat.ghi_chu'
)
WHERE id = 101
  AND to_chuc_id = 10;
~~~

`JSON_TRANSFORM` takes a list of operations such as `SET`, `REMOVE`, and other version-supported clauses. This differs from PostgreSQL requiring nested `jsonb_set` calls for multiple paths, and SQL Server `JSON_MODIFY` updating one path per call.

**Note:** Oracle introduced `JSON_TRANSFORM` in 21c+ and corresponding backports/releases; always check your target Oracle docs rather than assuming all 19c instances support it.

### 18.2. JSON_MERGEPATCH and RFC 7396

Oracle supports `JSON_MERGEPATCH` following **JSON Merge Patch**. Example:

~~~sql
SELECT JSON_MERGEPATCH(
    '{"cai_dat":{"chu_de":"sang","nhan_email":true}}',
    '{"cai_dat":{"chu_de":"toi"}}'
) AS TaiLieuMoi
FROM dual;
~~~

Logical result:

~~~json
{"cai_dat":{"chu_de":"toi","nhan_email":true}}
~~~

Unlike PostgreSQL's `jsonb ||` in section 8, **Merge Patch** merges nested objects per RFC 7396 rules.

### 18.3. JSON null in merge patch means delete

~~~sql
SELECT JSON_MERGEPATCH(
    '{"ten":"An","biet_danh":"An A."}',
    '{"biet_danh":null}'
) AS KhongConBietDanh
FROM dual;
~~~

Result:

~~~json
{"ten":"An"}
~~~

Under RFC 7396, **null in a patch object deletes the key**, rather than setting JSON null as a retained value. Hence Merge Patch is unsuitable when your intent is adding/keeping a key with a JSON null value.

### 18.4. Arrays in Merge Patch replace the whole array

Example:

~~~sql
SELECT JSON_MERGEPATCH(
    '{"tags":["web","vip"]}',
    '{"tags":["mobile"]}'
) AS TagsMoi
FROM dual;
~~~

Result:

~~~json
{"tags":["mobile"]}
~~~

It **does not append** `"mobile"` to the old array. For partial array updates, use `JSON_TRANSFORM` operations where supported or normalize into a child table.

### 18.5. Oracle JSON type differences

Oracle supports multiple JSON storage models, including text/LOB columns with JSON constraints and the **native `JSON` data type** in newer releases. `RETURNING` types, encoding, patch/transform support, optimizations, and indexes vary by release. Never copy PostgreSQL `::jsonb` or MySQL `JSON_SET` syntax directly to Oracle.

## 19. SQLite: json_set, json_insert, json_replace, json_remove

SQLite includes lowercase JSON functions (JSON1 and related features) in standard builds:

~~~sql
json_set(X, P1, V1, P2, V2, ...)
json_insert(X, P1, V1, ...)
json_replace(X, P1, V1, ...)
json_remove(X, P1, P2, ...)
~~~

These names look similar to MySQL, yet **JSON representation details and value argument rules differ**. SQLite stores JSON as TEXT or SQLite JSONB depending on feature/version; SQLite JSONB is **not binary-compatible with PostgreSQL JSONB**.

### 19.1. SQLite demo table

~~~sql
CREATE TABLE ho_so_json_demo (
    id INTEGER PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    tai_lieu TEXT NOT NULL CHECK (json_valid(tai_lieu)),
    phien_ban INTEGER NOT NULL DEFAULT 0
);

INSERT INTO ho_so_json_demo
    (id, to_chuc_id, tai_lieu)
VALUES (
    101,
    10,
    '{"ten":"An","cai_dat":{"chu_de":"sang","nhan_email":true},' ||
    '"tags":["web","vip"],"diem":12}'
);
~~~

### 19.2. json_set updates or adds keys

~~~sql
BEGIN;

UPDATE ho_so_json_demo
SET
    tai_lieu = json_set(
        tai_lieu,
        '$.cai_dat.chu_de', 'toi',
        '$.cai_dat.ngon_ngu', 'vi'
    ),
    phien_ban = phien_ban + 1
WHERE id = 101
  AND to_chuc_id = 10;

SELECT
    json_extract(tai_lieu, '$.cai_dat.chu_de') AS chu_de
FROM ho_so_json_demo
WHERE id = 101;

ROLLBACK;
~~~

`json_set` can update **multiple paths** in a single call like MySQL. Logically, settings now have theme `"toi"` and added language `"vi"`.

### 19.3. json_insert and json_replace

~~~sql
SELECT json_insert('{"a":1}', '$.a', 2, '$.b', 3);
-- {"a":1,"b":3}

SELECT json_replace('{"a":1}', '$.a', 2, '$.b', 3);
-- {"a":2}
~~~

`json_insert` never overwrites existing paths; `json_replace` never inserts missing paths; `json_set` does both when paths are valid.

### 19.4. Structured values must pass through json()/json_array()

In SQLite, a value argument passed directly as a **SQL string** is treated as a **JSON string**, even if its text looks like JSON:

~~~sql
SELECT
    json_set('{}', '$.tags', '["web","vip"]')
        AS ChuoiKhongPhaiMang,
    json_set('{}', '$.tags', json('["web","vip"]'))
        AS MangJsonThucSu;
~~~

Logical results:

~~~json
{"tags":"[\"web\",\"vip\"]"}
~~~

and:

~~~json
{"tags":["web","vip"]}
~~~

Similarly for booleans:

~~~sql
SELECT json_set(
    '{"cai_dat":{}}',
    '$.cai_dat.nhan_email',
    json('false')
);
~~~

This yields JSON boolean `false`, not string `"false"`. SQLite uses special subtype rules when arguments come directly from recognized JSON functions/operators; rely on JSON builder functions rather than guessing from string contents.

### 19.5. Appending to arrays with $[#]

SQLite supports `$[#]` to denote the position **after the last element** where applicable:

~~~sql
SELECT json_insert(
    '{"tags":["web","vip"]}',
    '$.tags[#]',
    'mobile'
) AS TagsMoi;
~~~

Result:

~~~json
{"tags":["web","vip","mobile"]}
~~~

`#` in SQLite JSON paths is dialect-specific; never copy `'$[#]'` to MySQL, SQL Server, or Oracle unverified.

### 19.6. Removing keys or array elements

~~~sql
SELECT json_remove(
    '{"cai_dat":{"chu_de":"sang","nhan_email":true}}',
    '$.cai_dat.nhan_email'
);

SELECT json_remove(
    '{"tags":["web","vip","mobile"]}',
    '$.tags[1]'
);
~~~

Logical results respectively:

~~~json
{"cai_dat":{"chu_de":"sang"}}
~~~

and:

~~~json
{"tags":["web","mobile"]}
~~~

The array shrinks and trailing elements shift positions.

## 20. SQLite json_patch and jsonb_* are not PostgreSQL jsonb_set

SQLite provides `json_patch(target, patch)` implementing RFC 7396 Merge Patch:

~~~sql
SELECT json_patch(
    '{"cai_dat":{"chu_de":"sang","nhan_email":true}}',
    '{"cai_dat":{"chu_de":"toi"}}'
);
~~~

Logical result:

~~~json
{"cai_dat":{"chu_de":"toi","nhan_email":true}}
~~~

Deleting a key:

~~~sql
SELECT json_patch(
    '{"ten":"An","biet_danh":"An A."}',
    '{"biet_danh":null}'
);
-- {"ten":"An"}
~~~

Like Oracle `JSON_MERGEPATCH`, `null` in a **patch object** means **delete**, and arrays are **replaced whole** rather than patched element-by-element.

### 20.1. SQLite JSONB

In SQLite versions supporting JSONB (introduced in SQLite 3.45), functions like `jsonb_set`, `jsonb_insert`, `jsonb_replace`, `jsonb_remove`, and `jsonb_patch` operate under SQLite's mechanics. However:

- SQLite JSONB is SQLite's **own binary format** and cannot be copied byte-for-byte into PostgreSQL JSONB.
- SQLite `jsonb_set(X, '$.path', value)` has a **different signature** from PostgreSQL `jsonb_set(target, text[], jsonb, bool)`.
- Choosing `json_*` vs. `jsonb_*` in SQLite depends on storage type and function chains; do not assume one is always faster in every query.
- Binary JSON optimizations in SQLite are not automatically equivalent to InnoDB partial updates.

## 21. JSON Patch (RFC 6902) and JSON Merge Patch (RFC 7396)

These two standards appear widely in REST APIs and data exchange, yet **they are not synonymous with SQL JSON update functions**.

### 21.1. JSON Patch — list of operations

RFC 6902 specifies an array of operations:

~~~json
[
  {"op":"replace","path":"/cai_dat/chu_de","value":"toi"},
  {"op":"add","path":"/tags/-","value":"mobile"},
  {"op":"remove","path":"/dia_chi/quan"},
  {"op":"test","path":"/ten","value":"An"}
]
~~~

Standard operations: `add`, `remove`, `replace`, `move`, `copy`, `test`. Paths use **JSON Pointer**, e.g., `/cai_dat/chu_de`, which **differs** from SQL/JSON `'$.cai_dat.chu_de'` or PostgreSQL `text[]`. In JSON Pointer, `~` and `/` inside tokens escape as `~0` and `~1`.

An API accepting RFC 6902 patches must **execute operations in order, handle `test`/errors atomically, and follow JSON Pointer semantics**. Never swap an RFC 6902 patch array for an arbitrary `JSON_SET` call and claim standard compliance.

### 21.2. JSON Merge Patch — a partial example document

RFC 7396 uses a patch object:

~~~json
{
  "cai_dat": {"chu_de": "toi"},
  "dia_chi": {"quan": null}
}
~~~

It expresses **merging nested objects and deleting keys whose patch value is null**. That is the basis of Oracle `JSON_MERGEPATCH` and SQLite `json_patch`.

**Major limitations:** Merge Patch cannot express "append to array" or "edit only the array item with `id='abc'`" the way JSON Patch can; arrays are **replaced whole**. Nor can it express "keep key and set JSON null" inside an object patch, because null carries delete semantics.

### 21.3. SQL JSON functions are a separate layer

| Tool | Path syntax | Purpose |
| --- | --- | --- |
| PostgreSQL `jsonb_set` | `'{cai_dat,chu_de}'::text[]` | Update value at path |
| MySQL `JSON_SET` | `'$.cai_dat.chu_de'` | Insert/update path |
| SQL Server `JSON_MODIFY` | `'$.cai_dat.chu_de'` | Update path, supports lax/strict/append |
| Oracle `JSON_TRANSFORM` | SQL/JSON path | List of operations by version |
| SQLite `json_set` | `'$.cai_dat.chu_de'` | Insert/update path |
| RFC 6902 JSON Patch | `'/cai_dat/chu_de'` | Sequence of add/remove/replace/test... |
| RFC 7396 Merge Patch | Nested patch object | Merge objects / delete keys via null |

If an API accepts one of these standard patch formats, the backend must **translate and enforce full semantics** before issuing SQL.

## 22. DBMS comparison table

| Task | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Update existing key | `jsonb_set` | `JSON_SET` or `JSON_REPLACE` | `JSON_MODIFY` | `JSON_TRANSFORM SET` | `json_set` or `json_replace` |
| Insert only new key | `jsonb_insert` or guarded path | `JSON_INSERT` | Guarded lax `JSON_MODIFY` | `JSON_TRANSFORM INSERT` (supported versions) | `json_insert` |
| Delete key | `-`, `#-`, or `jsonb_set_lax` | `JSON_REMOVE` | `JSON_MODIFY` lax with SQL NULL on object property | `JSON_TRANSFORM REMOVE` or Merge Patch null | `json_remove` or `json_patch` null |
| Set JSON null | `'null'::jsonb` | Properly typed JSON null | `JSON_MODIFY` strict on existing property | Oracle JSON null op/value | `json('null')` |
| Append to array | Concatenate JSONB arrays / `jsonb_insert` | `JSON_ARRAY_APPEND` | `JSON_MODIFY(...,'append $.a',...)` | `JSON_TRANSFORM APPEND` (supported versions) | `json_insert(...,'$.a[#]',...)` |
| Multiple paths in one call | Nest `jsonb_set` | Multiple path/value pairs in `JSON_SET` | Nest `JSON_MODIFY` | Multiple operations in `JSON_TRANSFORM` | Multiple path/value pairs in `json_set` |
| RFC 7396 deep merge | Not `jsonb ||`; needs custom logic/extension | `JSON_MERGE_PATCH` | No cross-version built-in, needs custom logic | `JSON_MERGEPATCH` | `json_patch` |
| Native JSON storage | `jsonb`/`json` | `JSON` | Usually NVARCHAR JSON; native type varies by version | Native JSON or text/LOB by version | TEXT JSON or SQLite JSONB by version |
| Physical partial JSON optimization | Not guaranteed in-place by `jsonb_set` | InnoDB has conditional optimization | Depends on storage/engine/version, not `JSON_MODIFY` | Depends on storage/version | Not implied by `json_set`/`jsonb_set` |
| JSON query indexes | GIN, B-tree expressions... | Generated/functional indexes, JSON indexing by version | Computed/JSON indexes by version | JSON search/multivalue/function-based indexes | Expression indexes, generated columns |
| Concurrency | Transactions/MVCC + version if needed | InnoDB locks/MVCC + version | Locks/isolation + version | Transactions/locking + version | Transactions/writer lock + version |

This table is a **feature selection map**, not a claim that every version supports every syntax. For real deployments, read the docs and test exact version behavior—especially around **NULLs, arrays, missing parents, transactions, and physical optimizations**.

## 23. Partial JSON updates and concurrency: three scenarios

### 23.1. Two users update two different paths

~~~text
Client A sets $.cai_dat.chu_de = "toi"
Client B sets $.dia_chi.thanh_pho = "Huế"
~~~

If both submit full documents built from stale reads, the second write **overwrites** the first user's change.

If both issue SQL path updates **against the current column**, the engine serializes row updates under transaction locking and preserves both logical edits (depending on isolation, `WHERE` guards, and retries). However, both still touch **the same row**, so lock contention, serialization errors, or conflicts can occur depending on DBMS.

### 23.2. Two users update the same path

~~~text
Client A: chu_de = "toi"
Client B: chu_de = "sang"
~~~

Even with JSON path updates, the system needs a policy: last-writer-wins, optimistic conflict, timestamp ordering, user permissions, or merge. **Paths alone do not define conflict resolution policies.**

### 23.3. One user increments a number while another resets it

~~~text
Client A: diem = diem + 1
Client B: diem = 0
~~~

These operations are **non-commutative**: commit order changes the outcome. You cannot claim "both are partial updates so both are safe." For critical counters, enforce clear business APIs and invariants—or extract the counter into a constrained `numeric` column.

### 23.4. Cross-DBMS optimistic concurrency pattern

General pattern:

~~~sql
-- Dialect-independent PSEUDOCODE to illustrate the pattern:
UPDATE ho_so
SET tai_lieu = UPDATE_JSON_PATH(tai_lieu, path, value),
    phien_ban = phien_ban + 1
WHERE id = :id
  AND to_chuc_id = :tenant
  AND phien_ban = :version_da_doc;
~~~

If affected rows = 0, the row may be missing, belong to another tenant, or have a version conflict; classify errors safely per access policy without leaking whether a record exists in another tenant.

## 24. Transactions and consistency when JSON interacts with other tables

Suppose `tai_lieu` holds:

~~~json
{"gio_hang":{"san_pham":[{"id":1,"so_luong":2}]}}
~~~

while a relational `san_pham` table tracks inventory. Updating the cart JSON **does not adjust inventory** nor enforce a foreign key to `san_pham.id` inside the array.

Converting a cart into a real order requires a transaction:

1. Authenticate user and tenant.
2. Verify prices, products, and stock from authoritative tables.
3. Deduct stock with conditional DML and check affected rows.
4. Create order and order-item rows in tables with FKs and constraints.
5. Update cart status or JSON metadata if needed.
6. Write an outbox/event row in the same transaction if applicable.
7. `COMMIT` if all required steps succeed; `ROLLBACK` on failure.

**Partial JSON updates do not replace multi-table transactions**, foreign keys, or oversell protection.

### 24.1. "Extension attributes" JSON vs. "source of truth" JSON

If JSON serves as the **sole source of truth** for an important relationship, you need extra safeguards:

- JSON schema versioning rules;
- Type and required-key validation;
- Query/index design;
- Uniqueness of IDs inside arrays;
- Relationships with other tables;
- Migrations when JSON schemas evolve;
- Reconciliation and recovery tooling.

When relationships are complex, normalized relational tables are usually safer than arrays of objects with IDs buried deep inside JSON.

## 25. JSON paths, SQL injection, and property access control

An API might accept input like:

~~~json
{
  "path": "$.cai_dat.chu_de",
  "value": "toi"
}
~~~

**Never allow arbitrary client-supplied paths** to be applied directly to profiles. Even if syntax is safely bound, a caller could try mutating sensitive fields like permissions or credit limits.

### 25.1. Use a business-field allowlist

Example:

| Allowed API field name | Internal JSON path | Type |
| --- | --- | --- |
| `theme` | `cai_dat.chu_de` | TEXT in `{sang, toi}` |
| `receiveEmail` | `cai_dat.nhan_email` | BOOLEAN |
| `city` | `dia_chi.thanh_pho` | Non-empty TEXT |
| `tags` | Disallow overwriting whole array arbitrarily | Validated add/remove operations |

Never accept paths like `$.quyen.admin` or `$.diem` simply because the client knows path syntax.

### 25.2. Binding values differs from binding SQL identifiers

Pass SQL values via prepared statements / parameter binding:

~~~sql
-- PostgreSQL parameterized concept:
UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(
    tai_lieu,
    ARRAY['cai_dat', 'chu_de']::text[],
    to_jsonb($1::text),
    false
)
WHERE id = $2
  AND to_chuc_id = $3;
~~~

`$1`, `$2`, `$3` represent PostgreSQL driver parameter placeholders. The application should still validate `$1` against allowed values.

In DBMSs where JSON paths are strings, some functions allow binding path parameters, yet you must still govern **path grammar, wildcards, lax/strict modes, and allowlisted paths**. Parameter binding prevents SQL injection—it **does not grant business authorization**.

### 25.3. JSON keys containing dots, spaces, or special characters

A JSON key literally named `"a.b"` is **one key**, not two levels `a → b`. SQL/JSON paths use special quoting for such keys; PostgreSQL uses path arrays with separate segments:

~~~sql
SELECT jsonb_set(
    '{"a.b":1}'::jsonb,
    ARRAY['a.b']::text[],
    '2'::jsonb,
    false
) AS updated;
~~~

Result:

~~~json
{"a.b":2}
~~~

Never concatenate unescaped segments into a string assuming it forms a valid path; distinguish **path segments** from **key names containing special characters**.

## 26. JSON null, SQL NULL, missing keys, and deletion across DBMSs

This is the top source of bugs when porting applications:

| Intent | PostgreSQL | MySQL | SQL Server | Oracle/SQLite |
| --- | --- | --- | --- | --- |
| **Missing** key | Check `?` on object or path operators | `JSON_CONTAINS_PATH` on path | `JSON_PATH_EXISTS` (supported versions) or specialized check | `JSON_EXISTS`/`json_type`/appropriate check |
| Key holds **JSON null** | `'null'::jsonb` | Properly typed JSON null value | On existing object property, `JSON_MODIFY` strict/NULL semantics | JSON null per operation; SQLite `json('null')` |
| **Delete** key | `-`/`#-` or `jsonb_set_lax` `delete_key` | `JSON_REMOVE` | `JSON_MODIFY` lax with SQL NULL on object property | Oracle `REMOVE`/Merge Patch null; SQLite `json_remove`/`json_patch` null |
| **No-op when path missing** | `jsonb_set(...,false)` or `WHERE` guard | `JSON_REPLACE` | `strict` raises error if path missing | SQLite `json_replace`; Oracle `REPLACE` where supported |
| **Add when path missing** | `jsonb_set(...,true)` with valid parent | `JSON_INSERT` or `JSON_SET` | `JSON_MODIFY` lax when addable | `JSON_TRANSFORM INSERT/SET`; SQLite `json_insert/json_set` |

**Never build a "one helper supports all databases" abstraction by swapping function names without writing per-DBMS NULL and missing-key tests.**

### 26.1. When should NULL be used?

Business rules must specify:

- **Missing key** = not provided / not applicable?
- **JSON null** = user explicitly cleared the value, or value unknown?
- **SQL NULL column** = entire document absent?
- **Normalized state** = should a separate SQL column represent this instead of JSON null?

A PATCH API often distinguishes "field omitted" from "field sent as null." The API contract must define whether **null sets JSON null or deletes the key**; under RFC 7396, null in an object patch means delete.

## 27. Indexing and querying JSON after updates

Partial updates are not free for indexes built over JSON attributes. Whenever a JSON value changes, related expression indexes or generated columns must be maintained.

### 27.1. PostgreSQL expression index

If frequently filtering by city:

~~~sql
CREATE INDEX idx_ho_so_thanh_pho
ON bai366.ho_so (
    (tai_lieu #>> '{dia_chi,thanh_pho}')
);

SELECT id
FROM bai366.ho_so
WHERE tai_lieu #>> '{dia_chi,thanh_pho}' = 'Hà Nội';
~~~

A B-tree expression index accelerates scalar text lookups. When an `UPDATE` changes the city, the index must also be updated.

### 27.2. PostgreSQL GIN for containment

~~~sql
CREATE INDEX idx_ho_so_tai_lieu_gin
ON bai366.ho_so USING GIN (tai_lieu);

SELECT id
FROM bai366.ho_so
WHERE tai_lieu @> '{"cai_dat":{"chu_de":"sang"}}'::jsonb;
~~~

GIN accelerates certain JSONB operators; it does not automatically optimize `#>>` text comparisons or numeric sorting. Choose operator classes (`jsonb_ops`/`jsonb_path_ops`) and indexes based on **actual query workload**, not merely because a column is JSONB.

### 27.3. MySQL generated/functional index

MySQL can use **generated columns** or functional indexes depending on version to index JSON paths:

~~~sql
-- MySQL concept: indexable generated scalar column.
ALTER TABLE ho_so_json_demo
ADD COLUMN chu_de VARCHAR(30)
    GENERATED ALWAYS AS (
        JSON_UNQUOTE(
            JSON_EXTRACT(tai_lieu, '$.cai_dat.chu_de')
        )
    ) STORED;

CREATE INDEX idx_chu_de
ON ho_so_json_demo (chu_de);
~~~

Generated column definitions must obey version, collation, and expression constraints. When the JSON path updates, the generated column and index update per engine rules.

### 27.4. SQL Server computed column

A common SQL Server technique:

~~~sql
ALTER TABLE dbo.HoSoJsonDemo
ADD ChuDe AS
    JSON_VALUE(TaiLieu, '$.cai_dat.chu_de');

CREATE INDEX IX_HoSoJsonDemo_ChuDe
ON dbo.HoSoJsonDemo (ChuDe);
~~~

Verify key length limits, collation, and expression determinism; never assume every `JSON_VALUE` expression is safe to index directly in production.

### 27.5. SQLite expression index

~~~sql
CREATE INDEX idx_ho_so_json_theme
ON ho_so_json_demo (
    json_extract(tai_lieu, '$.cai_dat.chu_de')
);
~~~

In SQLite, query expressions must match the expression index for the planner to use it. For fields constantly filtered or joined, consider a **dedicated scalar SQL column**.

### 27.6. Oracle

Oracle supports **function-based indexes, JSON search indexes**, and specialized SQL/JSON strategies per version. Choose indexes based on `JSON_VALUE`/`JSON_EXISTS`/`JSON_QUERY` usage, storage type, and workload; do not assume index maintenance behaves identically between Oracle native JSON and text/LOB storage.

## 28. Performance: partial patching does not automatically eliminate write amplification

Evaluating a JSON update spans multiple layers:

1. **SQL statement and row count:** how many rows match `WHERE`?
2. **JSON storage format:** TEXT, JSONB, binary JSON, or another type?
3. **JSON construction cost:** how large is the branch or array being rebuilt?
4. **Storage cost:** row versions, page writes, WAL/redo/undo, compression/TOAST/LOB?
5. **Index maintenance:** which JSON/path indexes are affected?
6. **Concurrency:** row locks, contention, retries, serialization failures?
7. **Replication:** do binary logs/WAL/change streams record deltas or full values?
8. **Application:** does the client still send or receive the entire JSON?
9. **Post-update queries:** can path indexes still be used effectively?
10. **Operational total cost:** storage, backups, VACUUM/maintenance, monitoring.

### 28.1. PostgreSQL jsonb_set

PostgreSQL `jsonb_set` returns a transformed JSONB value; an `UPDATE` normally writes a **new MVCC row version** and updates JSONB storage, indexes, and WAL accordingly. Therefore, never call it a guaranteed "in-place byte patch."

### 28.2. MySQL JSON_SET

MySQL/InnoDB performs partial binary JSON storage updates **under specific conditions**. Adding new fields, replacing values larger than available space, or writing non-matching SQL forces fuller rewrites. Storage optimization and partial binary logging are **two distinct topics**.

### 28.3. SQL Server JSON_MODIFY

`JSON_MODIFY` returns a modified JSON document, which does not prove `NVARCHAR(MAX)` writes only a few bytes at the storage layer. Native JSON and newer optimizations depend on version, so consult engine docs and measure transaction log/CPU/I/O.

### 28.4. SQLite JSON/JSONB

SQLite `json_set` returns JSON text while `jsonb_set` returns SQLite JSONB in supported versions. Never equate SQLite JSONB with PostgreSQL JSONB, nor assume JSONB guarantees "physical partial updates" based on function names alone.

### 28.5. Benchmark on real workloads, not function names

In PostgreSQL you can inspect:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(
    tai_lieu,
    '{cai_dat,chu_de}',
    '"toi"'::jsonb,
    false
)
WHERE id = 101;
~~~

**Warning:** `EXPLAIN ANALYZE` **actually executes** the `UPDATE`. On a test database, wrap in `BEGIN ... ROLLBACK`; note that sequences and external side effects do not roll back. In this lesson, the snippet is purely illustrative and does not need to be executed blindly.

Comparisons require representative data: JSON sizes, path depths, update ratios, indexes, I/O, and concurrency. Never use timings on three demo rows as a production benchmark.

## 29. Designing a safe profile PATCH API workflow

Example API payload:

~~~json
{
  "profileId": 101,
  "version": 7,
  "change": {
    "theme": "toi"
  }
}
~~~

A sound workflow:

~~~mermaid
flowchart TD
    A["Receive PATCH request"] --> B["Authenticate caller/tenant"]
    B --> C["Validate fields and types"]
    C --> D["Map field → allowlisted JSON path"]
    D --> E["UPDATE JSON path + version in transaction"]
    E --> F{"Affected rows?"}
    F -->|"1"| G["RETURNING new values / COMMIT"]
    F -->|"0"| H["Not found / unauthorized / conflict\nclassify safely"]
    F -->|"Error"| I["ROLLBACK + handle/retry by error type"]
    G --> J["Return response"]
~~~

### 29.1. Do not let clients pass arbitrary paths

Instead of accepting:

~~~json
{"path":"$.quyen.admin","value":true}
~~~

accept an allowlisted API field:

~~~json
{"theme":"toi"}
~~~

The server maps it to `'{cai_dat,chu_de}'::text[]` or `'$.cai_dat.chu_de'` per DBMS and binds the parameter safely.

### 29.2. Distinguish "omitted" from "sent null"

For example:

- `{}`: do not change theme.
- `{"theme":"toi"}`: set theme to `toi`.
- `{"theme":null}`: specify explicitly whether to delete the key, set JSON null, or reject.

Do not let null accidentally trigger **deletion** in SQL Server or Merge Patch when the API actually intends to retain a JSON null key.

### 29.3. Enforce versions or state preconditions

APIs incrementing points, modifying permissions, transitioning states, or editing shared config need conflict control rather than default last-writer-wins if losing updates is unacceptable.

### 29.4. Guarantee rollback and external system sync

If configuration changes emit events, write to a transactional outbox inside the same transaction and publish after commit. Never send HTTP/email calls between `UPDATE` and `COMMIT` assuming a JSON rollback will undo external calls.

## 30. Common mistakes when updating JSON

| Mistake/Misconception | Consequence | Correct approach |
| --- | --- | --- |
| "`jsonb_set` accepts `'$.a.b'`." | Wrong path type in PostgreSQL | Use `text[]` such as `'{a,b}'`. |
| "All `JSON_SET` functions work identically." | Wrong semantics across MySQL/SQLite/PG | Check each DBMS's signature. |
| "`create_if_missing=true` creates all parent objects." | Deep paths with missing parents stay unchanged | Create/verify parents first. |
| "JSON null equals SQL NULL." | Writes wrong type or deletes keys accidentally | Distinguish literals, types, and delete functions. |
| "Passing `'false'` creates a JSON boolean." | Stores a JSON string instead of boolean | Use typed JSON booleans per DBMS. |
| "Passing `'[1,2]'` creates an array." | May create a string containing brackets | Use `JSON_ARRAY`/`JSON_QUERY`/`json()`/`jsonb_build_array`. |
| "PostgreSQL `||` is a deep merge." | Drops sibling keys in nested objects | Use `jsonb_set` on specific paths or explicit deep merge. |
| "Merge Patch null sets JSON null." | Deletes the key per RFC 7396 | Use a non-Merge-Patch operation to set JSON null. |
| "JSON Patch paths and SQL paths are the same." | Confuses `/a/b` with `$.a.b` | Distinguish RFC 6902 from SQL/JSON paths. |
| "Array append and array element replace are the same." | Overwrites element instead of appending | Pick `ARRAY_APPEND`/`append`/`$[#]`/`jsonb_insert` properly. |
| "Array index always identifies the right device." | Reordering mutates the wrong object | Match by ID or move collection to a child table. |
| "Deleting index 1 leaves index 2 untouched." | Subsequent indexes shift | Recompute paths from updated state. |
| "Path updates don't need `WHERE tenant`." | Updates rows across tenants | Always filter row key and tenant. |
| "Partial updates prevent all lost updates." | Concurrent edits or stale docs still overwrite | Use versions, affected-row checks, and transactions. |
| "An `UPDATE` affecting 0 rows still succeeded." | Ignores conflicts or missing rows | Check `RETURNING`/`ROW_COUNT`. |
| "Calling `jsonb_set` only writes a few bytes on disk." | Misjudges I/O | Separate logical from physical behavior and measure. |
| "InnoDB `JSON_SET` is always a physical partial update." | Fails size/path/storage preconditions | Verify optimization conditions and metrics. |
| "SQLite JSONB is PostgreSQL JSONB." | Incompatible binary formats and signatures | Use each engine's native API. |
| "JSON arrays of IDs replace FKs." | No native FK/UNIQUE on nested elements | Normalize when relational integrity matters. |
| "Adding GIN optimizes every JSON query." | Adds write/index overhead while queries stay slow | Match index to operators and workload. |
| "Passing SQL NULL to `JSON_MODIFY` deletes all paths." | Lax/strict and object/array behave differently | Write tests and choose explicit operations. |
| "Client-supplied paths are safe if bound." | Can still overwrite sensitive keys | Allowlist and authorize per field. |
| "`EXPLAIN ANALYZE UPDATE` only simulates." | Mutates real data | Run on test DB with rollback when appropriate. |
| "One JSON `UPDATE` is a complete multi-table transaction." | Cross-table invariants can break | Use explicit transactions and constraints. |

## 31. Practice exercises with solutions

PostgreSQL exercises use `bai366.ho_so` from section 3 unless another DBMS is stated. To avoid mutating sample rows, most `UPDATE`s are wrapped in `BEGIN ... ROLLBACK`. MySQL, SQL Server, Oracle, and SQLite snippets **run only on their respective engines**.

### Exercise 1. Updating an existing theme in PostgreSQL

**Requirement:** set profile 101's theme to `toi` without adding the key if missing.

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(
    tai_lieu,
    '{cai_dat,chu_de}',
    to_jsonb('toi'::text),
    false
)
WHERE id = 101 AND to_chuc_id = 10
RETURNING tai_lieu #>> '{cai_dat,chu_de}' AS theme;

ROLLBACK;
~~~

**Answer:** Inside the transaction, theme becomes `toi`. `false` prevents creating the leaf key if absent.

### Exercise 2. Adding a key to an existing object

**Requirement:** add `cai_dat.ngon_ngu = "vi"` to profile 101.

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(
    tai_lieu,
    '{cai_dat,ngon_ngu}',
    '"vi"'::jsonb,
    true
)
WHERE id = 101 AND to_chuc_id = 10
RETURNING tai_lieu->'cai_dat';

ROLLBACK;
~~~

**Answer:** Key `ngon_ngu` is added to the existing `cai_dat` object while other settings remain intact.

### Exercise 3. Path missing its parent

**Question:** why does `jsonb_set('{"ten":"Chi"}'::jsonb, '{dia_chi,thanh_pho}', '"Huế"'::jsonb, true)` not create the address?

**Answer:** `jsonb_set` does not build missing intermediate objects. Create the `dia_chi` object first or ensure parent existence with type checks.

### Exercise 4. Deleting a nested key

**Requirement:** remove `quan` from profile 101's address while keeping `thanh_pho`.

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = tai_lieu #- '{dia_chi,quan}'
WHERE id = 101 AND to_chuc_id = 10
RETURNING tai_lieu->'dia_chi';

ROLLBACK;
~~~

**Answer:** Only `quan` is removed from `dia_chi`.

### Exercise 5. Keeping a key with JSON null

**Requirement:** add `biet_danh: null` to profile 101.

~~~sql
SELECT jsonb_set(
    '{"ten":"An"}'::jsonb,
    '{biet_danh}',
    'null'::jsonb,
    true
);
~~~

**Answer:** `{"ten":"An","biet_danh":null}`—the key exists with JSON null value.

### Exercise 6. Is SQL NULL the same as JSON null?

**Question:** is `jsonb_set(doc, path, NULL::jsonb)` equivalent to `jsonb_set(doc,path,'null'::jsonb)`?

**Answer:** No. SQL NULL is a SQL expression NULL; `'null'::jsonb` is a JSONB value containing JSON null. Use `jsonb_set_lax` for explicit SQL NULL policies or dedicated deletion operators.

### Exercise 7. Updating two fields at once

**Requirement:** set theme to `toi` and receive email to `false`.

~~~sql
SELECT jsonb_set(
    jsonb_set(
        '{"cai_dat":{"chu_de":"sang","nhan_email":true}}'::jsonb,
        '{cai_dat,chu_de}',
        '"toi"'::jsonb
    ),
    '{cai_dat,nhan_email}',
    'false'::jsonb
);
~~~

**Answer:** Both keys update along their paths in one JSONB expression.

### Exercise 8. What is the risk of shallow merge?

**Question:** what is the result of `'{"a":{"x":1,"y":2}}'::jsonb || '{"a":{"x":3}}'::jsonb`?

**Answer:** `{"a":{"x":3}}`. Key `y` is lost because `||` replaces the top-level `a` object without recursive merging.

### Exercise 9. Replacing the second tag

~~~sql
SELECT jsonb_set(
    '{"tags":["web","vip"]}'::jsonb,
    '{tags,1}',
    '"uu_tien"'::jsonb,
    false
);
~~~

**Answer:** `{"tags":["web","uu_tien"]}`; array length stays unchanged.

### Exercise 10. Inserting a tag before index 1

~~~sql
SELECT jsonb_insert(
    '{"tags":["web","vip"]}'::jsonb,
    '{tags,1}',
    '"moi"'::jsonb,
    false
);
~~~

**Answer:** `{"tags":["web","moi","vip"]}`.

### Exercise 11. Appending a tag in PostgreSQL

~~~sql
SELECT jsonb_set(
    '{"tags":["web","vip"]}'::jsonb,
    '{tags}',
    '["web","vip"]'::jsonb || '["mobile"]'::jsonb,
    false
);
~~~

**Answer:** `{"tags":["web","vip","mobile"]}`. On a real column, use `tai_lieu->'tags'` instead of the hardcoded array and guard its type.

### Exercise 12. Deleting a tag shifts indexes

**Question:** after removing `tags[1]` from `["web","vip","mobile"]`, which element sits at index 1?

**Answer:** `"mobile"`. The new array is `["web","mobile"]`.

### Exercise 13. Incrementing a counter

**Requirement:** increment `diem` from 12 to 13 in PostgreSQL SQL, keeping JSON number type.

~~~sql
SELECT jsonb_set(
    '{"diem":12}'::jsonb,
    '{diem}',
    to_jsonb(
        (('{"diem":12}'::jsonb)->>'diem')::INTEGER + 1
    ),
    false
);
~~~

**Answer:** `{"diem":13}`. In a table UPDATE, read from the column itself and validate numeric bounds.

### Exercise 14. Optimistic versioning

**Requirement:** UPDATE only when `phien_ban=0`.

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET
    tai_lieu = jsonb_set(
        tai_lieu,
        '{cai_dat,chu_de}',
        '"toi"'::jsonb,
        true
    ),
    phien_ban = phien_ban + 1
WHERE id = 101
  AND to_chuc_id = 10
  AND phien_ban = 0
RETURNING id, phien_ban;

ROLLBACK;
~~~

**Answer:** Returns a row when the version matches. If 0 rows return, classify not-found/unauthorized/conflict rather than reporting success.

### Exercise 15. Filtering by JSON before UPDATE

**Requirement:** update only organization 10 profiles currently using the light theme.

~~~sql
BEGIN;

UPDATE bai366.ho_so
SET tai_lieu = jsonb_set(
    tai_lieu,
    '{cai_dat,chu_de}',
    '"toi"'::jsonb,
    false
)
WHERE to_chuc_id = 10
  AND tai_lieu #>> '{cai_dat,chu_de}' = 'sang'
RETURNING id;

ROLLBACK;
~~~

**Answer:** On the initial dataset, only `id=101` is updated.

### Exercise 16. MySQL JSON_SET

**Requirement:** update `cai_dat.chu_de` and add `cai_dat.ngon_ngu` in the same call.

~~~sql
SELECT JSON_SET(
    '{"cai_dat":{"chu_de":"sang"}}',
    '$.cai_dat.chu_de', 'toi',
    '$.cai_dat.ngon_ngu', 'vi'
);
~~~

**Answer:** `{"cai_dat":{"chu_de":"toi","ngon_ngu":"vi"}}`.

### Exercise 17. MySQL JSON_REPLACE vs. JSON_INSERT

**Question:** given `{"a":1}`, what do `JSON_REPLACE` for `$.b=2` and `JSON_INSERT` for `$.a=3` do?

**Answer:** `JSON_REPLACE` does not add `b`; `JSON_INSERT` does not overwrite `a`. To insert or update, use `JSON_SET` when appropriate.

### Exercise 18. MySQL appending a tag

~~~sql
SELECT JSON_ARRAY_APPEND(
    '{"tags":["web"]}',
    '$.tags',
    'mobile'
);
~~~

**Answer:** `{"tags":["web","mobile"]}`.

### Exercise 19. MySQL physical partial updates

**Question:** can you conclude `JSON_SET` always writes only a few physical bytes?

**Answer:** No. InnoDB optimization depends on column type, function, path, value size, free space, and version. Distinguish logical path modification from storage/binlog deltas.

### Exercise 20. SQL Server JSON_MODIFY

~~~sql
DECLARE @doc NVARCHAR(MAX) =
    N'{"cai_dat":{"chu_de":"sang"}}';

SELECT JSON_MODIFY(
    @doc,
    '$.cai_dat.chu_de',
    N'toi'
) AS Moi;
~~~

**Answer:** Theme changes to JSON string `"toi"`.

### Exercise 21. SQL Server NULL and lax/strict

**Question:** how does `JSON_MODIFY` with SQL NULL `newValue` on an existing object property differ between lax and strict?

**Answer:** In supported contexts, lax **deletes the property**, whereas strict sets **JSON null**. Check path existence and target type, and do not generalize blindly to arrays.

### Exercise 22. SQL Server inserting an object

**Requirement:** insert a JSON address object instead of a string containing braces.

~~~sql
SELECT JSON_MODIFY(
    N'{"ten":"Chi"}',
    '$.dia_chi',
    JSON_QUERY(N'{"thanh_pho":"Huế"}')
);
~~~

**Answer:** `dia_chi` becomes a JSON object. `JSON_QUERY` prevents escaping it as a string.

### Exercise 23. Does Oracle Merge Patch preserve sibling keys?

~~~sql
SELECT JSON_MERGEPATCH(
    '{"a":{"x":1,"y":2}}',
    '{"a":{"x":3}}'
)
FROM dual;
~~~

**Answer:** `{"a":{"x":3,"y":2}}` per RFC 7396. Differs from PostgreSQL `jsonb ||`.

### Exercise 24. Oracle Merge Patch null

**Question:** does patching `{"a":null}` onto an object containing key `a` set `a` to JSON null or delete `a`?

**Answer:** **Deletes key `a`** under merge patch semantics.

### Exercise 25. SQLite json_set and string values

~~~sql
SELECT
    json_set('{}', '$.x', '[1,2]') AS x_la_chuoi,
    json_set('{}', '$.x', json('[1,2]')) AS x_la_mang;
~~~

**Answer:** The first stores a JSON string containing `[1,2]`; the second stores a real JSON array.

### Exercise 26. SQLite appending to an array

~~~sql
SELECT json_insert(
    '{"tags":["web"]}',
    '$.tags[#]',
    'mobile'
);
~~~

**Answer:** `{"tags":["web","mobile"]}`. Path `[#]` is SQLite syntax.

### Exercise 27. JSONB between PostgreSQL and SQLite

**Question:** can SQLite JSONB data be copied byte-for-byte into a PostgreSQL JSONB column?

**Answer:** No. The two JSONB formats are distinct binary representations. Exchange via standard JSON text/logical values rather than assuming same name means binary compatibility.

### Exercise 28. RFC 6902 vs. RFC 7396

**Question:** which standard uses `{"op":"replace","path":"/a","value":1}`, and which uses `{"a":null}` to delete keys?

**Answer:** The first is **JSON Patch RFC 6902**; the second is **JSON Merge Patch RFC 7396**. Their path syntaxes and semantics differ.

### Exercise 29. Updating an array object by ID

**Scenario:** a device array has an item with `id='lap-an'`, and array order can change. Should you always use `thiet_bi[1]` to update that device?

**Answer:** No. Array indexes are positional and can shift. Use an ID-based lookup/rebuild query with `jsonb_array_elements` and `jsonb_agg` in PostgreSQL, or normalize devices into a child table if updated frequently by ID.

### Exercise 30. Choosing a data model

**Scenario:** a customer's `han_muc_tin_dung` field is frequently filtered, has numeric rules, dedicated permissions, and participates in transactions with a payments table. Is placing it in JSON always sensible?

**Answer:** No. It carries strong relational semantics and warrants a dedicated SQL column with constraints, indexes, and transaction controls. JSON fits looser extension metadata better.

### Exercise 31. Protecting tenant boundaries

**Question:** is `UPDATE ho_so SET tai_lieu=... WHERE id=101` safe enough for a multi-tenant application?

**Answer:** Not necessarily. Filter by authenticated `to_chuc_id`, enforce field permissions, and apply RLS where appropriate. A JSON path does not stop updates to the wrong **row**.

### Exercise 32. Measuring performance

**Question:** how do you prove a partial JSON update beats rewriting the whole document?

**Answer:** Measure on representative data: end-to-end latency, CPU/I/O, WAL/redo/binlog volume, row/index updates, lock waits, JSON sizes, and concurrency. Never extrapolate from the name `JSON_SET` or a three-row demo table.

## 32. Checklist before deploying JSON updates in SQL

Before shipping JSON path updates to production, check:

1. Which **DBMS/version/storage engine** is running, and do the functions exist?
2. Is JSON stored as **native JSON/JSONB/TEXT/LOB** with validation?
3. Is the intent **set, replace-only, insert-only, remove, append, or merge patch**?
4. Is the path **PostgreSQL `text[]`, SQL/JSON path, or RFC 6902 JSON Pointer**?
5. Does the parent key already exist with the right **object/array type**?
6. Should a missing leaf key be created or rejected?
7. How does setting JSON null differ from deleting a key in this DBMS?
8. Are booleans, numbers, strings, objects, and arrays typed properly?
9. For arrays, are you targeting by **positional index** or **business ID**?
10. Will array deletions/insertions shift indexes of other elements?
11. Are **sibling keys** preserved rather than overwriting the whole object?
12. If using Merge Patch, are **null = delete** and **array = full replacement** acceptable?
13. Does `WHERE` enforce **id, tenant, status, and version**?
14. Are affected rows / `RETURNING` checked and conflicts handled safely?
15. Which relational tables must share the same transaction?
16. Can lost updates or race conditions hit counters, points, or permissions?
17. Are client-supplied paths allowlisted and authorized per field?
18. Are values bound via parameters instead of concatenating JSON/SQL?
19. Are critical branches covered by schema validation or `CHECK` constraints?
20. Do JSON queries have appropriate indexes and type/collation guarantees?
21. Do updates trigger excessive index/WAL write amplification?
22. Is "partial" verified as **logical** vs. measured **physical/binlog**?
23. Are differences across MySQL/SQL Server/PostgreSQL/Oracle/SQLite documented?
24. Are NULL, missing, wrong-type, empty-array, and missing-parent edge cases tested?
25. Are concurrency, retries, rollbacks, permissions, and JSON schema migrations tested?

## 33. Official references

During implementation, verify against the exact documentation for your **database version**:

- **PostgreSQL:** [JSON Functions and Operators](https://www.postgresql.org/docs/current/functions-json.html), [JSON Types](https://www.postgresql.org/docs/current/datatype-json.html), [Concurrency Control](https://www.postgresql.org/docs/current/mvcc.html).
- **MySQL:** [JSON Modification Functions](https://dev.mysql.com/doc/refman/8.4/en/json-modification-functions.html), [Partial Updates of JSON Values](https://dev.mysql.com/doc/refman/8.4/en/json.html#json-partial-updates), [Partial JSON Binary Logging](https://dev.mysql.com/doc/refman/8.4/en/json.html).
- **SQL Server:** [JSON_MODIFY](https://learn.microsoft.com/en-us/sql/t-sql/functions/json-modify-transact-sql), [JSON functions](https://learn.microsoft.com/en-us/sql/relational-databases/json/json-data-sql-server), [JSON_VALUE](https://learn.microsoft.com/en-us/sql/t-sql/functions/json-value-transact-sql), [JSON_QUERY](https://learn.microsoft.com/en-us/sql/t-sql/functions/json-query-transact-sql).
- **Oracle Database:** [JSON_TRANSFORM](https://docs.oracle.com/en/database/oracle/oracle-database/21/adjsn/oracle-sql-function-json_transform.html), [JSON_MERGEPATCH](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/JSON_MERGEPATCH.html), [SQL/JSON Language](https://docs.oracle.com/en/database/oracle/oracle-database/21/adjsn/index.html).
- **SQLite:** [JSON Functions and Operators](https://www.sqlite.org/json1.html), [SQLite Transactions](https://www.sqlite.org/lang_transaction.html).
- **IETF RFC:** [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902), [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396), [RFC 6901 — JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901).

## 34. Conclusion

**Partial JSON document updates across DBMSs** express targeted mutations along a **JSON path**, avoiding resending entire documents from applications. Yet every DBMS defines its own syntax and semantics:

- **PostgreSQL:** `jsonb_set`, `jsonb_insert`, `-`, `#-`, `jsonb_set_lax`; `text[]` paths and strongly typed JSONB.
- **MySQL/InnoDB:** `JSON_SET`, `JSON_REPLACE`, `JSON_INSERT`, `JSON_REMOVE`, `JSON_ARRAY_APPEND`; includes **physical partial JSON update** optimizations when preconditions hold.
- **SQL Server:** `JSON_MODIFY` with **lax/strict**, `append`, and `JSON_QUERY` for inserting objects/arrays; handle SQL NULL with care.
- **Oracle:** `JSON_TRANSFORM` for path operations, `JSON_MERGEPATCH` for RFC 7396 where supported.
- **SQLite:** `json_set`/`json_insert`/`json_replace`/`json_remove`/`json_patch`, `$[#]` append syntax, and SQLite's own JSONB.

Three core principles:

1. **Get JSON logic right first:** distinguish insert/update/delete, JSON null vs. missing keys, scalars vs. objects/arrays, and array indexes vs. business IDs.
2. **Get transactions and authorization right:** scope tenants/fields, bind parameters, check affected rows, versions, and concurrency; never use partial JSON updates as a substitute for constraints or multi-table transactions.
3. **Set realistic performance expectations:** updating one path in SQL **does not guarantee** the database writes only a few bytes; measure I/O, indexes, replication, and contention on real workloads.

**The best question before any JSON UPDATE is:** "Which **paths** do I want to change, under **which semantics**, on **which exact row**, and have I ensured I won't overwrite concurrent edits or lose sibling branches?" Answer those four points first, then pick the engine-specific function.
