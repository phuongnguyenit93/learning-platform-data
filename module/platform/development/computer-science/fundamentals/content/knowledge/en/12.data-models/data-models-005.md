# Missing Values, Null, Empty Collections, and Invalid Data

Suppose a learner-profile management system receives the following four messages:

~~~json
{"name": "An"}
~~~

~~~json
{"name": "An", "interests": null}
~~~

~~~json
{"name": "An", "interests": []}
~~~

~~~json
{"name": "An", "interests": "mathematics"}
~~~

Are they the same? **Not necessarily.** In the first example, the `interests` field **does not appear**; in the second, the field is present yet holds the value **null**; in the third, the field is an **empty list**; in the fourth, the field is a string when the specification may require a list. Treating all four alike can cause data updates, queries, statistics, and inter-service communication to fail in subtle ways.

In the **Data Models** chapter of Computer Science Fundamentals, we do not just ask "what is this value?", we also ask "has the value been provided yet?", "is the value known?", "does the collection truly contain zero elements?", and "does the value satisfy business rules?". This lesson connects information representation, logic, data structures, and algorithms to JSON, programming, databases, networks, and real-world data processing systems.

Goal: accurately distinguish **missing**, **null**, **empty**, and **invalid**; design data types/schemas without losing information; handle edge cases properly; and know when a state can or cannot be replaced by a default value.

## 1. Four Core Concepts

### 1.1. Missing Value (Absent)

A field is **missing** when the storage record or message **does not contain the field in question**:

~~~json
{"student_id": 17}
~~~

There is no `nickname` key. In a partial update request, this can mean **keep the current nickname**; in a creation request, it can mean **not yet provided**; in another schema, it can be a **violation of a required field**. Absence alone does not dictate business semantics.

In a Python array, "no element at index 5" when the array has length 2 is an **out-of-bounds index** case, unlike an element at a valid index having the value `None`. In a data table, "no matching row" also differs from "a row exists whose column holds `NULL`".

### 1.2. Null Value

**Null** is a special representational value provided by many languages and database management systems. In JSON, `null` is a literal; in Python, the corresponding value is typically `None`; in SQL, `NULL` participates in dedicated comparison rules.

~~~json
{"student_id": 17, "nickname": null}
~~~

The `nickname` key **is present** with value `null`. However, the meaning of null is decided by **the data contract**: it may mean unknown, not yet set, not applicable, or a request to clear a value. There is no universal rule that null always means "unknown" or always means "delete".

Null is not the string `"null"`, not the number `0`, and not an empty list:

~~~json
{"a": null, "b": "null", "c": 0, "d": []}
~~~

### 1.3. Empty Set or Empty Collection

In mathematics, the empty set is denoted \(\varnothing\) and satisfies:

\[
|\varnothing|=0.
\]

In programs, an empty list `[]` or empty set `set()` usually indicates **a defined collection that currently contains zero elements**. In JSON, `[]` is an empty array, while `{}` is an empty object: they are not the same data type.

~~~json
{"student_id": 17, "completed_courses": []}
~~~

If the system has verified that the learner has not completed any courses, `[]` is a **known** answer. If the course list has not been looked up yet, returning `[]` can be misinformation: turning "unknown" into "known to have none".

With `[]`, we can count 0 elements and run list operations; with `null`, we must first determine whether those operations are allowed and how to handle them.

### 1.4. Invalid Data

Data is **invalid** when it violates **a stated constraint**:

- **Syntax error:** a JSON message missing a closing brace cannot be parsed.
- **Type error:** `age` must be an integer, yet receives the string `"twenty"`.
- **Domain error:** `age` equals `-5` in a system accepting only non-negative ages.
- **Cross-field error:** `end_date` is earlier than `start_date` when forbidden by rules.
- **Referential error:** `course_id` does not exist in a courses table with a foreign-key constraint.
- **Business-state error:** a canceled order transitions directly to `SHIPPED` even though rules forbid it.

**Invalidity is a judgment based on schema and context.** The string `"mathematics"` is valid in a course-name field, yet wrong in type if the field must be an array of course codes. A negative value is valid for Celsius temperatures, yet may be invalid for inventory counts.

### 1.5. Comparison Table

| Data State | JSON Example with `tags` | Valid Conclusion | Do Not Assume |
| --- | --- | --- | --- |
| Missing | `{}` | Key `tags` is absent | User definitely has no tags |
| Null | `{"tags": null}` | Key present, value `null` | `null` definitely equals `[]` |
| Empty array | `{"tags": []}` | Array has 0 elements | System hasn't looked up tags yet |
| Has data | `{"tags": ["cs"]}` | One element in array | Code `cs` is definitely valid |
| Wrong type if schema requires array | `{"tags": "cs"}` | Value is a string | Coercing to `["cs"]` preserves meaning |
| Out-of-domain if only approved codes allowed | `{"tags": ["???"]}` | Valid array type yet invalid code | Valid type means definitely valid |

**Principle:** A system needs a contract explicitly stating the differences among *absent*, *null*, *empty*, and *invalid*. If some cases are intentionally treated as equivalent, that must be a documented decision, not an accidental side effect of conditional syntax.

## 2. From Set Theory to Data Structures

### 2.1. An Element Differs from a Set

In mathematics, \(x\in A\) means \(x\) is an **element** of \(A\); \(A=\varnothing\) means **\(A\) has no elements**. "\(A\) is the empty set" differs from "\(A\) does not exist":

\[
\varnothing\subseteq\{1,2,3\},\qquad
|\varnothing|=0,\qquad
\varnothing\ne\{\varnothing\}.
\]

The set \(\{\varnothing\}\) has **one element** (that element being the empty set), whereas \(\varnothing\) has 0 elements. In programs:

~~~python
empty_list = []
list_containing_empty_list = [[]]

assert len(empty_list) == 0
assert len(list_containing_empty_list) == 1
assert len(list_containing_empty_list[0]) == 0
~~~

Confusing containment levels breaks counting and traversal algorithms: a list of groups containing one empty group **is not the same** as the list of groups being completely empty.

### 2.2. Total Functions and Partial Functions

A function \(f:A\to B\) is **total** when every \(a\in A\) has exactly one value \(f(a)\in B\). If user data may omit an attribute, that attribute can be modeled as a **partial function**:

\[
nickname:\ StudentId\rightharpoonup String.
\]

The symbol \(\rightharpoonup\) denotes a function that may be undefined for some IDs. Another approach is expanding the codomain to:

\[
nickname:\ StudentId\to Option(String),
\]

where \(Option(String)=None\mid Some(String)\). This is the *present or absent value* model. However, a single `Option` alone does not distinguish **field not sent**, **field sent as null**, and **invalid field** if the business needs to retain all three.

### 2.3. An Empty Collection Is Meaningful Data

Let \(Courses(s)\) be the set of courses completed by learner \(s\). The statement \(Courses(s)=\varnothing\) means the system has determined that set and it is **empty**. If \(Courses(s)\) is **unknown**, we cannot yet assert:

\[
|Courses(s)|=0.
\]

A careful model can use \(Option(\mathcal P(Course))\), where \(\mathcal P(Course)\) is the power set of courses:

- \(None\): No information yet about the course set.
- \(Some(\varnothing)\): Known to have no courses.
- \(Some(\{CS101\})\): Known that the course set contains CS101.

If **not yet collected**, **not applicable**, and **redacted/withheld** must be distinguished, use a type with explicit tags for each state rather than just a single `None`.

### 2.4. Zero, Empty Strings, and False Are Also Values

~~~json
{
  "retry_count": 0,
  "middle_name": "",
  "is_verified": false,
  "tags": [],
  "metadata": {}
}
~~~

- `0` can mean zero retries so far.
- `false` can mean not yet verified.
- `""` can be a valid empty string, **if the schema permits**.
- `[]` is a list with zero elements.
- `{}` is an object with zero properties.

Do not equate the values above with **not sending data**. In languages with truthy/falsy rules, checks like "if value is truthy" can confuse `0`, `false`, `""`, empty collections, `null`, and missing fields.

## 3. JSON: Key Present, Key Absent, and Null

JSON has the value types object, array, string, number, boolean, and null. **JSON has no `undefined` literal.** In an object, a key may be absent; if present, it must have a JSON value, including `null`.

### 3.1. Non-Equivalent Structures

~~~json
{}
~~~

~~~json
{"result": null}
~~~

~~~json
{"result": []}
~~~

~~~json
{"result": {}}
~~~

~~~json
{"result": ""}
~~~

~~~json
{"result": 0}
~~~

All of these are valid JSON, yet they represent **different situations**. One should not infer `result=null` from an object lacking `result`, unless the decoding layer or API contract specifies such a conversion.

### 3.2. JSON Does Not Decide Business Semantics

JSON only specifies **syntax and value types**; it does not decide whether `nickname` is required, whether `null` means unknown or delete, whether `[]` means none found or not queried, or whether empty strings are valid. Those belong to **the schema and service contract**.

Two APIs can use the exact same JSON syntax yet legitimately handle missing/null differently. Therefore, never use API A's rules to guess API B's behavior.

### 3.3. Format Conversion Traps

CSV has no universally standardized `null` literal like JSON. An empty cell in CSV can mean an empty string, missing data, or null depending on **import/export conventions**. When converting CSV to JSON, a processor might emit `""`, `null`, or omit the field; that is a transformation decision, not a natural equivalence.

In JavaScript, `undefined` is also not JSON `null`. `JSON.stringify` typically **omits object properties** whose value is `undefined`, yet serializing an `undefined` element inside an array typically produces `null` at that position:

~~~javascript
const objectValue = { a: undefined, b: null };
const arrayValue = [undefined, null];

console.log(JSON.stringify(objectValue)); // {"b":null}
console.log(JSON.stringify(arrayValue));  // [null,null]
~~~

Thus two different JavaScript values can produce identical JSON representations. When exchanging data across systems, examine **serialization/deserialization rules** and what information is lost in the process.

## 4. Python: Distinguishing Missing Key, `None`, and Empty

In Python, a `dict` is a key-value mapping. An **absent** key differs from a key holding `None` or an empty list.

~~~python
payload_missing = {}
payload_null = {"tags": None}
payload_empty = {"tags": []}

assert "tags" not in payload_missing
assert "tags" in payload_null
assert "tags" in payload_empty
assert payload_null["tags"] is None
assert payload_empty["tags"] == []
~~~

### 4.1. Why `dict.get` Is Not Enough to Distinguish

By default, `.get()` returns `None` both when the key is absent and when the key exists with value `None`:

~~~python
payload_missing = {}
payload_null = {"tags": None}

assert payload_missing.get("tags") is None
assert payload_null.get("tags") is None
~~~

If distinguishing them is needed, check **key presence** or use a **sentinel value**:

~~~python
MISSING = object()

def read_field(payload: dict, key: str):
    return payload.get(key, MISSING)

assert read_field({}, "tags") is MISSING
assert read_field({"tags": None}, "tags") is None
assert read_field({"tags": []}, "tags") == []
~~~

`MISSING` is a dedicated object marking **field absent**; comparing with **`is`** checks for that exact object. `MISSING` is not a standard JSON value and should not be sent directly over JSON.

### 4.2. Truthiness Traps

The code below fails to distinguish `0`, `false`, `""`, `[]`, `None`, and a missing key:

~~~python
def incorrect_check(payload: dict) -> bool:
    return bool(payload.get("value"))


for document in [
    {},
    {"value": None},
    {"value": 0},
    {"value": False},
    {"value": ""},
    {"value": []},
]:
    assert incorrect_check(document) is False
~~~

In an error-counting system, a record with `error_count` equal to `0` is a **known, valid value**, not equivalent to `error_count=null` or a missing field.

To test field presence, check key membership in the dict. To test null, use **`is None`** after knowing the key is present. To test validity, check both **data type** and **value constraints**.

### 4.3. `bool` Is a Subclass of `int` in Python

~~~python
assert isinstance(True, int)
assert type(True) is bool
~~~

If an `age` field must be a **non-negative integer**, using `isinstance(age, int)` would allow `True`, even though JSON boolean and number are distinct types. A strict policy can use **`type(age) is int`** and check **`age >= 0`**, or use a schema library configured without type coercion.

Converting `"25"` into `25` is sometimes reasonable in form-input systems. However, if done, conversion rules must be **documented, verified, and avoid silently losing data**.

## 5. SQL `NULL` and Three-Valued Logic

In relational databases, `NULL` has meaning and handling rules **different from** Python's `None` or JSON's `null`. For most standard SQL comparison expressions, comparisons involving `NULL` yield **UNKNOWN**, not TRUE or FALSE.

### 5.1. Why Not Compare Using Equals?

Suppose the `students` table has a nullable `nickname` column:

~~~sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    nickname VARCHAR(100) NULL
);
~~~

Data:

| student_id | full_name | nickname |
| ---: | --- | --- |
| 1 | An | NULL |
| 2 | Binh | Bi |
| 3 | Chi | NULL |

The following statement **does not select** rows where `nickname` is NULL:

~~~sql
SELECT student_id
FROM students
WHERE nickname = NULL;
~~~

In standard SQL comparisons, `nickname = NULL` yields UNKNOWN even when `nickname` has value NULL. To check for NULL, use:

~~~sql
SELECT student_id
FROM students
WHERE nickname IS NULL;
~~~

The result for the illustrative table is IDs 1 and 3. To select rows where `nickname` is not NULL, use **`IS NOT NULL`**.

Specifically, the expression **`NULL = NULL`** in standard SQL evaluates to UNKNOWN, rather than TRUE as one might deduce from ordinary mathematical equality. SQL does not treat NULL as a concrete number or string that can be compared using standard equals.

### 5.2. TRUE, FALSE, and UNKNOWN

In SQL three-valued logic, `AND`, `OR`, and `NOT` can evaluate to three results: TRUE, FALSE, and UNKNOWN. For example:

| P | Q | P AND Q | P OR Q |
| --- | --- | --- | --- |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

With `NOT`:

| P | NOT P |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

The **`WHERE`** clause keeps a row only when the condition evaluates to **TRUE**. Rows yielding FALSE or UNKNOWN are excluded.

Example:

~~~sql
SELECT student_id FROM students WHERE nickname <> 'Bi';
~~~

The result excludes rows with NULL `nickname`, because **`NULL <> 'Bi'`** also evaluates to UNKNOWN, not TRUE. To get "not Bi, including those without a nickname", write explicitly:

~~~sql
SELECT student_id
FROM students
WHERE nickname <> 'Bi' OR nickname IS NULL;
~~~

If the DBMS supports **`IS DISTINCT FROM`**, it is a useful comparison with well-defined NULL semantics, though specific support and syntax must be checked against the database system.

### 5.3. `COUNT(*)` Differs from `COUNT(column)`

For the `students` table above:

~~~sql
SELECT COUNT(*) AS total_rows,
       COUNT(nickname) AS non_null_nicknames
FROM students;
~~~

The result is:

| total_rows | non_null_nicknames |
| ---: | ---: |
| 3 | 1 |

**`COUNT(*)`** counts rows; **`COUNT(nickname)`** counts rows where `nickname` is not NULL. Thus, `COUNT(nickname)=0` is insufficient to conclude the table has zero rows.

Some aggregate functions such as `SUM` and `AVG` also skip NULL values under standard SQL rules. If all numeric values considered are NULL or the aggregated row set is empty, `SUM`/`AVG` typically return NULL, whereas `COUNT` returns 0. That is one reason to distinguish **no data** from **numeric value 0**.

### 5.4. NULL Is Not Empty String or Numeric Zero

~~~sql
SELECT student_id
FROM students
WHERE nickname = '';
~~~

This query finds rows where `nickname` is an **empty string** per the DBMS's semantics, not necessarily rows with NULL. Some DBMSs have different rules for empty strings (for instance, certain configurations/systems treat empty strings specially), so check the specifics of the DBMS in use.

Similarly, integer `0` can be a known account balance, zero reviews, or 0% progress; it is not a sensible default for an unknown numeric value.

### 5.5. `COALESCE` Is an Interpretation Choice, Not an Automatic Fix

`COALESCE` returns the **first non-NULL** expression:

~~~sql
SELECT student_id,
       COALESCE(nickname, full_name) AS display_name
FROM students;
~~~

Using `full_name` for display when `nickname` is NULL can be a reasonable UI rule. However:

~~~sql
SELECT AVG(COALESCE(score, 0))
FROM assessments;
~~~

will **treat missing scores as score 0**, differing from:

~~~sql
SELECT AVG(score)
FROM assessments;
~~~

which ignores NULL scores in `AVG` under standard SQL rules. The two metrics answer **two different business questions**. Never use `COALESCE(...,0)` merely to keep a query from encountering NULL if doing so distorts the data's meaning.

### 5.6. `LEFT JOIN` and Unmatched Rows

In a `LEFT JOIN`, columns from the right table can become NULL because **no matching row was found**. Yet a right-table row *could exist and have a nullable column that happens to be NULL*. Inspecting only a nullable column from the right side can confuse the two cases.

Example:

~~~sql
SELECT s.student_id, e.course_id
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id;
~~~

If there is no matching enrollment, `e.course_id` is NULL due to the join. To distinguish "no enrollment row" from "row exists with nullable `course_id`", inspect a **`NOT NULL`** key of `enrollments` (if one exists) or use **`NOT EXISTS`** matching the goal:

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
);
~~~

This is a classic example of **a missing relationship/row** differing from **a NULL value in an existing row**.

### 5.7. Beware of `NOT IN` Containing `NULL`

A common SQL trap:

~~~sql
SELECT 5
WHERE 5 NOT IN (1, 2, NULL);
~~~

Under standard three-valued logic, the `NOT IN` expression above evaluates to UNKNOWN because of `NULL`; the `WHERE` clause keeps no rows. One cannot interpret `NOT IN` as "different from every value including NULL" under two-valued logic. For exclusion queries over a table with nullable columns, **`NOT EXISTS`** with an appropriate matching condition usually has more predictable semantics.

### 5.8. SQL Schemas: Required, Nullable, and Valid

Common constraint mechanisms:

- **`NOT NULL`:** Prevents NULL in a column; does not automatically forbid empty strings or `0`.
- **`CHECK`:** Expresses domain conditions, e.g., `age >= 0`; note how the specific DBMS handles UNKNOWN in `CHECK`.
- **`FOREIGN KEY`:** Constrains references to permitted records.
- **`UNIQUE`:** Prevents duplicate keys, though handling of multiple NULLs can differ by DBMS/definition.
- **`DEFAULT`:** Supplies a value in certain statements omitting the column, yet does not automatically mean NULL turns into the default.

Illustrative schema example:

~~~sql
CREATE TABLE profiles (
    student_id INTEGER PRIMARY KEY,
    age INTEGER NULL,
    CHECK (age IS NULL OR age >= 0)
);
~~~

The schema allows **unknown age** as NULL and **known age to be non-negative**. If age is required, replace it with `NOT NULL` and suitable domain checks. Constraint rules are a modeling decision, not an inherent property of the `INTEGER` type.

## 6. Data Validation Pipeline: From Syntax to Business Rules

"Invalid data" is usually the result of **a sequence of validation steps**, not a single statement.

~~~text
Receive bytes
   |
   v
Decode / parse format
   |  syntax error -> InvalidSyntax
   v
Check object/array shape
   |  wrong shape -> InvalidStructure
   v
Check presence / null / data type
   |  error -> MissingRequired / NullNotAllowed / InvalidType
   v
Check value domain
   |  error -> OutOfRange / InvalidFormat
   v
Check cross-field relationships
   |  error -> InvalidCombination
   v
Check references and business state
   |  error -> InvalidReference / InvalidTransition
   v
Data accepted under the contract
~~~

Categorizing errors lets programs respond differently: a **missing required** field can prompt the user to supply it; a **disallowed null** needs a clear error; a **right-type yet out-of-range** value needs a domain message; data **unverified due to an external service outage** may need to stay in a pending state rather than being marked invalid.

### 6.1. Valid Syntax Is Not Enough

A JSON payload can parse successfully yet violate the schema:

~~~json
{"age": "19"}
~~~

If the schema requires an integer, the string `"19"` is the wrong type, even though it could be safely converted under a different input policy. Some validators automatically coerce types; others reject them. When data integrity matters, document **whether type coercion is allowed** and **the exact coercion rules**.

Another example:

~~~json
{"start_date": "2026-12-31", "end_date": "2026-01-01"}
~~~

Both strings may match ISO date formatting, yet violate the relationship **`end_date` cannot precede `start_date`** if that is a business rule. Individual type and format checks do not catch relational errors.

### 6.2. Missing and Null Can Both Be Valid, Yet Not Synonymous

A schema might define `nickname` as **optional and nullable**:

- Missing `nickname`: Sender did not mention `nickname`.
- `nickname=null`: Sender explicitly supplied the state of having no nickname.
- `nickname="An"`: Has a valid nickname string.
- `nickname=""`: Invalid if rules forbid empty strings.
- `nickname=123`: Wrong type.

Thus, a field has **two configuration axes**: *required/optional* and *nullable/non-nullable*. Do not treat "optional" as synonymous with "nullable". A field can be **required yet nullable**, or **optional yet strictly non-null if sent**.

### 6.3. Validate Early Without Losing Original Values

Before storing official data, normalization can help: trimming whitespace around names, normalizing Unicode per policy, parsing dates, or formatting numbers. Yet normalization can **erase distinctions** between inputs:

- `"   "` can become `""` after trimming.
- `"01"` can become the number `1`, losing the leading zero.
- `"0"` can become `0`, changing types.
- Accented names can be altered by inappropriate normalization.
- A `null` field can be turned into `""`, losing the "unknown" state.

Retain or audit original values when needed, choose per-field normalization rules, and evaluate schema compliance **after** deciding which transformations are permitted.

## 7. Five-State Model in Python

To avoid accidentally conflating cases, we can design a function checking a `tags` field. The example's contract:

- If key `tags` is absent, return state **missing**.
- If key has value `None`, return **null**.
- If key is an empty list, return **empty**.
- If list is non-empty and all elements are non-blank strings after trimming, return **present**.
- Otherwise return **invalid**.

~~~python
def classify_tags(payload: object) -> tuple[str, object]:
    if not isinstance(payload, dict):
        return ("invalid", "JSON root must be an object")

    if "tags" not in payload:
        return ("missing", None)

    tags = payload["tags"]

    if tags is None:
        return ("null", None)

    if not isinstance(tags, list):
        return ("invalid", "tags must be a list or null")

    if any(not isinstance(t, str) or not t.strip() for t in tags):
        return ("invalid", "Each tag must be a non-empty string")

    if len(tags) == 0:
        return ("empty", [])

    return ("present", tags)


assert classify_tags({})[0] == "missing"
assert classify_tags({"tags": None})[0] == "null"
assert classify_tags({"tags": []})[0] == "empty"
assert classify_tags({"tags": ["cs"]})[0] == "present"
assert classify_tags({"tags": "cs"})[0] == "invalid"
assert classify_tags({"tags": [""]})[0] == "invalid"
~~~

This is a **design example**, not a mandatory convention for every system. If the contract forbids null, the null branch must raise an error; if blank tags are allowed, the string check must change. What matters is **not accidentally collapsing states into one another**.

A present, valid value can be `0` or `false` in other fields. Therefore, a general model should separate:

\[
FieldState(T)
=Missing\mid Null\mid Empty\mid Present(T)\mid Invalid(Reason).
\]

For scalar types without an appropriate notion of "empty", the `Empty` branch may be unnecessary. For string data, distinguishing the empty string `""` from whitespace-only strings may be needed. These states are **a tagged type design**, not a "law" forcing every language to use the exact same variant set.

### 7.1. Parsing and Schema Validation Are Two Different Jobs

~~~python
import json


def parse_and_classify_tags(raw: str) -> tuple[str, object]:
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as error:
        return ("invalid", f"Malformed JSON syntax: {error.msg}")

    return classify_tags(value)


assert parse_and_classify_tags('{"tags": []}')[0] == "empty"
assert parse_and_classify_tags('{"tags": null}')[0] == "null"
assert parse_and_classify_tags('{"tags": "x"}')[0] == "invalid"
assert parse_and_classify_tags('{"tags": [}')[0] == "invalid"
~~~

We distinguish **unparseable errors** from **parseable values that violate the schema**. In production environments, use structured error codes (such as `INVALID_JSON`, `INVALID_TYPE`) instead of only a message string; that enables API clients to handle errors reliably and localize messages.

### 7.2. Do Not Use `None` as a Sentinel if `None` Is Allowed Data

If a function returns `None` when a key is absent while also allowing users to send `null` mapped to `None`, information is lost. To stay accurate, use one of these approaches:

- Check key presence before accessing.
- Use a dedicated sentinel such as `MISSING = object()`.
- Return a **tagged state** value like in `classify_tags`.
- Use a sum type, `Result`, or a result object with `status`/`hasValue` fields.

A tagged model is usually clearer and less ambiguous as data flows through multiple service layers.

## 8. Tagged Data Types: TypeScript and `Option`/`Result`

Checking at system boundaries is critical because data from HTTP, files, or databases does not magically conform to a type simply because code declares an interface.

In TypeScript, states can be represented using a **discriminated union**:

~~~typescript
type FieldState<T> =
  | { kind: "missing" }
  | { kind: "null" }
  | { kind: "empty" }
  | { kind: "present"; value: T }
  | { kind: "invalid"; reason: string };

function parseTags(
  payload: Record<string, unknown>
): FieldState<string[]> {
  if (!Object.prototype.hasOwnProperty.call(payload, "tags")) {
    return { kind: "missing" };
  }

  const value = payload["tags"];

  if (value === null) {
    return { kind: "null" };
  }

  if (!Array.isArray(value)) {
    return { kind: "invalid", reason: "tags must be an array" };
  }

  if (!value.every(x => typeof x === "string" && x.trim().length > 0)) {
    return { kind: "invalid", reason: "tag element has wrong type or is empty" };
  }

  if (value.length === 0) {
    return { kind: "empty" };
  }

  return { kind: "present", value: value as string[] };
}
~~~

At the input boundary, `Record<string,unknown>` is only a type annotation at **the code level**; to be safe with arbitrary JSON data, check that the parsed value is genuinely a non-null, non-array object **before calling the function**. TypeScript does not automatically runtime-check network data; `typeof`, `Array.isArray`, and explicit checks produce runtime proof.

**`Option<T>`** fits when only two possibilities—**`Some(T)`** and **`None`**—are needed. **`Result<T,Error>`** fits when representing success or failure. When needing to distinguish "missing, null, empty, present, and invalid", a dedicated tagged type is usually clearer than a confusing chain of nested `None`s.

Do not store "Invalid" directly as valid data in primary tables if policy requires cleaned data. Usually `invalid` is **an outcome of the validation step**, while malformed input records can be routed to a quarantine area with reason and source for later handling.

## 9. Create, Update, and Delete APIs: Never Guess the Meaning of Null

Web systems commonly use JSON to create and update resources. The exact same message can trigger different behaviors depending on **operation type** and **API contract**.

Suppose the initial profile is:

~~~json
{
  "student_id": 17,
  "display_name": "An",
  "nickname": "An Nhien",
  "tags": ["cs", "math"]
}
~~~

For a **partial-update API under a contract we design**, we could define:

| Update Payload | Meaning per Example Contract |
| --- | --- |
| `{}` | Leave all fields unchanged |
| `{"nickname": null}` | Explicitly clear nickname, storing `null` state |
| `{"nickname": "Nhien"}` | Change nickname to `"Nhien"` |
| `{"tags": []}` | Known new empty tag set: clear all tags |
| `{"tags": ["ai"]}` | Replace tag list with one tag |
| `{"tags": null}` | Invalid, because `tags` is non-nullable |
| `{"display_name": ""}` | Invalid, if display name cannot be empty |

The meanings above **are not a universal default for every API**; they represent a published design. Another service might define `null` as "do not update", or forbid `null` altogether.

### 9.1. Creating Differs from Partial Updating

When **creating** a profile, `display_name` and `tags` may be required. If `tags` is missing, the request is rejected; whereas during a **partial update**, missing `tags` means keep unchanged.

Hence, a field **optional in PATCH** is not necessarily optional in CREATE. Reusing the exact same schema and defaults across both operations can wipe data or allow invalid record creation.

In HTTP, **PUT** typically carries resource-state replacement semantics per the endpoint's contract, while **PATCH** applies a change description. Still, actual details are determined by media type and API documentation; using PATCH does not automatically mean every null field deletes data.

### 9.2. JSON Merge Patch Is a Special Convention

In **JSON Merge Patch** (RFC 7386), a field with value `null` in a patch document means **remove the corresponding member from the target object**. This differs from the example API above, where `nickname=null` meant storing a `null` value.

For example, when using JSON Merge Patch:

~~~json
{"nickname": null}
~~~

the intent is to **delete the `nickname` property** from the object, not necessarily to set that property to JSON `null`. Therefore, JSON Merge Patch is unsuitable if you need to unambiguously express "set field to JSON null" via that exact structure. You can choose a patch format with explicit operations, such as JSON Patch (RFC 6902) with separate `add`/`remove`/`replace` operations.

**Lesson:** Before interpreting a payload, know **the contract and patch format**. Never infer the meaning of `null` from JSON syntax alone.

### 9.3. Python Implementation for a Specific Update Contract

The snippet below implements the contract from the table at the start of section 9. The function returns a new dict, modifying only provided fields and rejecting rule-violating values:

~~~python
def apply_profile_patch(current: dict, patch: dict) -> dict:
    if not isinstance(patch, dict):
        raise ValueError("Patch must be an object")

    allowed = {"display_name", "nickname", "tags"}
    unknown = set(patch) - allowed
    if unknown:
        raise ValueError(f"Disallowed fields: {sorted(unknown)}")

    result = current.copy()

    if "display_name" in patch:
        name = patch["display_name"]
        if not isinstance(name, str) or not name.strip():
            raise ValueError("display_name must be a non-empty string")
        result["display_name"] = name

    if "nickname" in patch:
        nickname = patch["nickname"]
        if nickname is not None and (
            not isinstance(nickname, str) or not nickname.strip()
        ):
            raise ValueError("nickname must be null or a non-empty string")
        result["nickname"] = nickname

    if "tags" in patch:
        tags = patch["tags"]
        if not isinstance(tags, list) or any(
            not isinstance(t, str) or not t.strip() for t in tags
        ):
            raise ValueError("tags must be an array of non-empty strings")
        result["tags"] = tags.copy()

    return result


current = {
    "display_name": "An",
    "nickname": "An Nhien",
    "tags": ["cs", "math"],
}

assert apply_profile_patch(current, {}) == current
assert apply_profile_patch(current, {"nickname": None})["nickname"] is None
assert apply_profile_patch(current, {"tags": []})["tags"] == []
assert current["tags"] == ["cs", "math"]  # Original unchanged.
~~~

The function checks **key presence**, rather than using `bool(patch.get(...))`. As a result, `nickname=None` is intentionally accepted; `tags=[]` means clear all tags; omitting `tags` keeps them unchanged.

This illustrates **in-memory** data logic; a real API also needs authentication, authorization, record version control, size limits, and consistent persistence.

### 9.4. Concurrent Updates Still Need Version Control

Suppose two clients both read a profile at version 5. Client A updates `nickname`; Client B updates `tags`. If the server uses full resource replacement without checking versions, the later client's record can **overwrite the earlier client's change**, even though each payload is valid.

Consider **version**, ETag/`If-Match`, transactions, or suitable conflict-resolution strategies. The rule "missing value means keep unchanged" solves part of the problem, yet does not automatically prevent all lost updates or race conditions.

## 10. Designing Clear Schemas for Missing, Null, and Empty Data

Each field in a schema should be described across multiple independent dimensions:

| Schema Property | Question |
| --- | --- |
| **Presence** | Must the field appear or may it be omitted? |
| **Nullability** | If present, is `null` permitted? |
| **Type** | Must it be string, integer, boolean, array, object, or another type? |
| **Emptiness** | Are `""`, `[]`, or `{}` valid? |
| **Domain** | Min/max number, character pattern, catalog code? |
| **Cross-field** | How does this field depend on other fields? |
| **Default** | When missing, is a default value applied, and at which layer? |
| **Update semantics** | What action do missing/null/empty trigger during updates? |
| **Provenance** | Who/which source supplied the value, and has it been verified? |

### 10.1. JSON Schema: `required` Differs from `nullable`

A simplified JSON Schema:

~~~json
{
  "type": "object",
  "properties": {
    "student_id": {
      "type": "integer",
      "minimum": 1
    },
    "nickname": {
      "type": ["string", "null"],
      "minLength": 1
    },
    "completed_courses": {
      "type": "array",
      "items": {
        "type": "string",
        "minLength": 1
      }
    }
  },
  "required": ["student_id", "completed_courses"],
  "additionalProperties": false
}
~~~

By this schema's intent:

- `student_id` is **required**, an integer >= 1; `null` is invalid.
- `completed_courses` is **required**, an array of non-empty strings; `[]` **is valid** because `minItems` is not set.
- `nickname` is **optional**, yet if present may be a non-empty string or `null`.
- Fields outside the declared names are rejected by `additionalProperties=false`.

**`minLength`** applies only to string-typed values; it does not invalidate `null` when the type allows `null`. To ensure `completed_courses` is never empty, add **`minItems: 1`**; that is a separate domain rule, not a consequence of the array being `required`.

To guarantee business correctness, the schema above may still be insufficient: for instance, `course_id` must exist in the catalog or have no duplicates, which requires additional constraints. JSON Schema is a tool for checking structure and many type/domain rules, not a replacement for all business data integrity checks.

### 10.2. Sample State Table for One Field

Suppose `completed_courses` is required and non-nullable when creating a profile:

| Submitted Data | Present? | Valid Type? | Valid? | Reason |
| --- | --- | --- | --- | --- |
| No `completed_courses` | No | Not applicable | No | Missing `required` field |
| `completed_courses: null` | Yes | No | No | `null` not allowed |
| `completed_courses: []` | Yes | Yes | Yes | Empty array allowed |
| `completed_courses: ["CS101"]` | Yes | Yes | Yes if code is valid | One recognized course |
| `completed_courses: [""]` | Yes | Valid array | No | Element fails `minLength` |
| `completed_courses: "CS101"` | Yes | No | No | Wrong type (not array) |
| `completed_courses: {}` | Yes | No | No | Object is not an array |

The "Valid Type?" column is only **one layer** of validity. An array of strings can pass type checking and still be rejected because a code does not exist or is disallowed.

### 10.3. Defaults Must Not Mask Missing Required Data

Suppose a system sets **`completed_courses=[]`** as default when the field is absent from a request. This simplifies the API, yet can cause a data source that has not sent academic results to be misinterpreted as **having completed zero courses**.

If the business treats "undeclared courses" and "zero courses" as the same state, that default can be fine. If they must be distinguished, keep a flag/enum like `NOT_PROVIDED`, `VERIFIED_EMPTY`, or a source-data field with verification timestamp.

A default decision must consider **when it is applied**: at creation, on DB read, on UI render, or during statistical analysis. Applying different defaults across layers can make observed data inconsistent.

## 11. Statistics: Treating Missing as 0 Can Skew Results

Suppose a system has three student score records, two confirmed and one not yet available:

| Student | Score |
| --- | --- |
| An | 80 |
| Binh | 100 |
| Chi | Not available |

If Chi's score is **missing/unconfirmed**, the mean of the **available** scores is:

\[
\overline{x}_{observed}=\frac{80+100}{2}=90.
\]

If missing scores are automatically turned into 0:

\[
\overline{x}_{zeroFilled}=\frac{80+100+0}{3}=60.
\]

The two values answer two different questions. The result 60 is appropriate only if **policy explicitly rules that unsubmitted scores count as 0**. If 0 is a genuine permitted exam score, it must be retained as valid data and included in calculations, never discarded just for being 0.

### 11.1. The Denominator Is Part of the Specification

When reporting rates or averages, specify the **denominator**:

- Total enrolled students?
- Number of students with valid scores?
- Number of students who sat the exam?
- Number of verified exam scores?
- Are invalid or pending records included?

If one report uses `COUNT(score)` while another uses `COUNT(*)`, results can differ not from faulty addition, but because **the denominators do not have the same meaning**.

### 11.2. Empty Results vs. Unknown Results

If there are zero valid scores, the **arithmetic mean over an empty set** is undefined under ordinary division, because the denominator is 0. Do not return 0 merely to avoid division-by-zero errors, unless the reporting contract defines 0 as a distinct display code—and distinguish it from a true average score of 0.

Conversely, **the sum of a finite empty set** in mathematics is typically defined as 0 (the additive identity), yet SQL `SUM` over zero non-NULL values typically returns `NULL`. Therefore, know whether mathematical, library, or SQL conventions apply; systems may represent "no data to aggregate" differently.

### 11.3. Missing-Data Mechanisms Affect Inference

In statistics, there are models classifying missing-data mechanisms:

- **MCAR (Missing Completely At Random):** the probability of missingness does not depend on observed or missing values in the model under consideration.
- **MAR (Missing At Random):** the probability of missingness may depend on observed information, yet no longer depends on unobserved values after conditioning on appropriate observed variables.
- **MNAR (Missing Not At Random):** the missingness mechanism may still depend on the missing data itself or unobserved factors even after conditioning.

These are **assumptions about the missing-data generation process**, not labels you can deduce merely by seeing a null cell. For example, lower-scoring students may be less likely to self-report grades; taking the average of only reported scores can yield a biased result.

Do not assume all missing data is random or automatically fill with the mean. Imputation techniques carry their own assumptions and can alter variance, variable relationships, and uncertainty.

### 11.4. Data Storage and Graphs

In a user-relationship graph:

- **No edge** between A and B can be known information: A does not follow B.
- **Edge list not yet loaded** is missing data; you cannot infer A follows no one.
- **An edge referencing a non-existent vertex** can be invalid data violating graph constraints.

Turning "edges not yet loaded" into an empty graph can cause algorithms for connected components, paths, or centrality to produce completely wrong results. In computer science, **algorithm correctness depends on the correctness of the data model and input data**.

## 12. Data Pipelines: Know Exactly Where Information Is Lost

A pipeline may read data from a CSV file, parse into objects, validate against a schema, write to a DB, and return JSON from an API. Every stage can **create, strip, or transform** data states.

~~~text
CSV / JSON source / external service
          |
          v
Parse: valid syntax or error?
          |
          v
Schema: missing / null / empty / wrong-type field?
          |
          v
Normalization: strips leading zeros, whitespace, null?
          |
          v
DB storage: NULL, default, constraint, foreign key?
          |
          v
Query: no row, NULL present, unmatched LEFT JOIN?
          |
          v
API JSON: omit field, emit null, emit []?
          |
          v
User / data analytics system
~~~

A careful design preserves information at **potentially irreversible transformation** points. For instance, if all blank CSV cells were replaced with 0, later stages cannot tell which 0s were real data and which were backfilled unless extra metadata exists.

### 12.1. Source State and Quality State

A value can be **present yet unverified**, or **valid in type yet from an untrusted source**. This is a separate axis from missing/null/empty:

~~~text
Presence:   missing / present
Value:      null / empty / nonempty
Validity:   valid / invalid / unvalidated
Provenance: source A / source B / manually entered
Trust:      verified / pending / rejected
~~~

You do not need to store every axis above for every field; choose based on business requirements. However, if "unverified" is collapsed into "invalid", a system might delete valid data simply because an external verification service timed out temporarily.

### 12.2. How to Handle an Invalid Record

In an ingestion pipeline, common policies include:

1. **Reject:** Refuse the record and return an error citing the violated field.
2. **Quarantine:** Route the record to a quarantine area for reprocessing without mixing it into verified data.
3. **Normalize with rule:** Transform in a controlled manner, recording the reason and rule version.
4. **Mark pending:** Keep the record in an unverified state if the failure stems from the environment rather than asserting bad data.
5. **Default if specified:** Fill a default value only when the contract allows and provenance can be tracked if needed.

No single policy fits every system. For payment data, auto-filling 0 for missing amounts can be dangerous; for a newly created view counter, defaulting to 0 can make complete sense.

### 12.3. Monitoring Data Quality

Useful metrics over time include: per-field missing rate, null rate, empty-collection rate, type/domain error rate, quarantined record count, and default-application frequency. Track these metrics separately so an upstream outage does not masquerade as a report of "no results".

When `null` counts spike right after a service upgrade or schema change, that can signal a pipeline dropping data. Before drawing business conclusions, determine whether `null` came from **real inputs**, **conversion rules**, **`JOIN` queries**, or **processing bugs**.

## 13. Algorithmic and Design Bugs from Conflating Data States

An algorithm can be completely sound under its stated **preconditions**, yet return wrong results when data is misinterpreted. For instance, an averaging algorithm is correct when all elements are numbers, yet misbehaves if the collection holds `null`s that code silently turns into `0`.

### 13.1. No Result Differs from an Empty Result

Suppose a function looking up completed courses returns one of:

~~~text
Ok(["CS101", "CS102"])  -> Two confirmed courses
Ok([])                  -> Result obtained, course set is empty
NotFound(student_id)    -> Learner does not exist in system
Unavailable(source)     -> Could not fetch data yet
InvalidResponse(reason) -> Received payload, yet invalid schema
~~~

If it returns only a list and uses `[]` for **no courses**, **learner not found**, and **service error**, the caller can no longer tell whether to display "no courses taken yet", "no profile found", or "try again later".

Conversely, if the business decides that a non-existent learner should also be represented by an empty list, that is a permitted API choice; yet document the **loss of distinguishability** and never claim `[]` carries the exact same meaning across all systems.

### 13.2. Impact on Conditions and Program Correctness

Consider checking a denylist of blocked keys:

~~~python
def is_allowed(user_key: str, denied_keys: set[str]) -> bool:
    return user_key not in denied_keys
~~~

This function is correct given a **loaded and verified** `denied_keys` set. Yet if loading the denylist failed and the caller substituted `set()` (empty set), the function permits every key. That is not a flaw in the set-membership algorithm; it is a bug in **modeling the data-loading state**.

A safer API can return distinct states:

~~~text
Loaded(set_of_denied_keys)
Unavailable(reason)
InvalidData(reason)
~~~

Policy under `Unavailable` must match risk level: some systems fail closed temporarily, while others fall back to a verified, non-expired cache. Never assume **unreachable data = empty set**.

### 13.3. Mathematical Sets Differ from JSON Lists

In mathematics, a set is **unordered** and **contains no duplicate elements**. In JSON, an array **is ordered** and can contain duplicate values:

~~~json
{"tags": ["cs", "cs", "math"]}
~~~

If an application treats `tags` as a **set of unique codes**, it needs deduplication rules or intentional normalization. An empty array `[]` can represent an empty set, yet **an array is not a set under all operations**.

In Python:

~~~python
assert len(["cs", "cs", "math"]) == 3
assert len(set(["cs", "cs", "math"])) == 2
assert [] != [[]]
~~~

Dropping duplicates without noticing can alter data: for an answer list or event log, repetitions can carry important meaning. Thus distinguish **set models**, **list models**, and **multiset/bag models**.

### 13.4. Zero Returned Rows Differs from a Row Containing Null

Suppose one query returns 0 rows, and another query returns one row with a `NULL` value. The two situations differ:

~~~text
Rows = []                 # No row exists
Rows = [{"score": null}]  # One row exists, score column not yet populated
~~~

If an API collapses both into `null`, the caller cannot tell whether a record exists. If an API returns `[]` for both, it can lose information that the record exists. When designing services, clarify **which objects exist** and **which attributes are currently unknown**.

### 13.5. HTTP Status Codes Do Not Automatically Equal Data States

HTTP **404 Not Found** typically describes whether a resource was found at the path; **204 No Content** means a successful response with no body; **200 OK** can carry JSON `null`, `[]`, or an object depending on the contract. They do not by themselves encode all business meanings of "unknown", "empty", and "invalid".

A 200 response with body `[]` can be right for a listing request yet wrong if the endpoint is supposed to return **a single profile object**. A 204 response with no body is not literally the JSON literal `null`. Coordinate **HTTP status**, **body schema**, and **endpoint contract**.

### 13.6. Redacted Data Is Not Absent Data

Some fields are omitted due to **access permissions**, **security regulations**, or **privacy policies**, not because the value does not exist. Returning `null` or omitting the field may be chosen to limit disclosure; internally, if the business needs the distinction, maintain a **REDACTED / NOT_AUTHORIZED** state per appropriate policy.

At the same time, avoid letting error states leak unauthorized information—such as accidentally revealing whether a secret account exists. External responses may intentionally obscure certain distinctions for security; this must be **specified and reviewed**, never accidental due to missing schemas.

## 14. Process for Designing and Testing Data Models

**Step 1 — Identify entities and attributes.** Which object does the field belong to? A row, a relation, a list, or a measurement? For example, "no learner" differs from "learner with no courses".

**Step 2 — Write types and value domains.** Is the field integer, string, boolean, array, object, set, or a domain type like `CourseId`? For numbers, specify sign/range and measurement units.

**Step 3 — State presence rules.** Is the field required in CREATE? Can it be omitted in PATCH? A required yet nullable field must still appear even when its value is `null`.

**Step 4 — State the meaning of null.** If `null` is permitted, does it mean unknown, not applicable, unset, or delete? If multiple states must be distinguished, use status codes or a dedicated tagged type.

**Step 5 — Define emptiness.** Are empty strings valid? Does `[]` mean "known to have zero elements"? Where are empty arrays and empty objects accepted?

**Step 6 — Validate wrong types and wrong domains.** Do not stop at JSON parsing: verify types, ranges, formats, array elements, and cross-field relationships.

**Step 7 — Distinguish invalid data from unverified data.** If a result cannot be retrieved from an external service, you cannot yet conclude the value is invalid or empty. A `Pending`/`Unavailable` state may be needed.

**Step 8 — Trace the data path.** Inspect ingestion, normalization, DB, serialization, and API layers. Note where `missing` could turn into `null` or vice versa, as such conversions can be irreversible.

**Step 9 — Define update behavior.** Distinguish create, replace, partial update, and delete. Document how absent, null, and empty are handled per operation; do not guess everything from HTTP method names.

**Step 10 — Check queries and statistics.** `COUNT(*)`, `COUNT(column)`, `AVG`, `COALESCE`, and `LEFT JOIN` behave differently with `NULL`. Define report denominators and missing-data rules.

**Step 11 — Add boundary tests.** Write test cases for: absent field, `null`, `""`, `[]`, `{}`, `0`, `false`, wrong type, out-of-domain, arrays with invalid elements, and failing upstream sources.

**Step 12 — Monitor data quality and schema changes.** Measure missing/null/invalid rates by field, source, and version; catch when a new version alters a field's semantics.

### 14.1. Sample Test Matrix for an API

Suppose a CREATE endpoint requires `tags` to be an array of non-empty strings, permitting `[]` while disallowing `null`:

| Payload | Expected Result |
| --- | --- |
| `{"tags": []}` | Success, records empty list |
| `{"tags": ["cs"]}` | Success if `cs` is a valid code |
| `{}` | Error `MISSING_REQUIRED` |
| `{"tags": null}` | Error `NULL_NOT_ALLOWED` |
| `{"tags": ""}` | Error `INVALID_TYPE` |
| `{"tags": 0}` | Error `INVALID_TYPE` |
| `{"tags": false}` | Error `INVALID_TYPE` |
| `{"tags": {}}` | Error `INVALID_TYPE` |
| `{"tags": [""]}` | Error `INVALID_ELEMENT` |
| `{"tags": ["cs", 7]}` | Error `INVALID_ELEMENT` |

This matrix avoids the mistake of claiming "empty case handled" when only `[]` was tested while omitting `null` or absent fields. A high-quality test suite checks **every semantically distinct data branch**.

## 15. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| "Null and missing key are the same" | One explicitly includes the key, the other omits it | Check presence first; meaning is defined by the contract |
| "Null is the empty set" | Null does not guarantee knowing cardinality is 0 | Use `[]` or `set()` when truly known to be empty |
| "No row is the same as a row containing NULL" | Missing relationship/row differs from a column attribute | Separate resource-not-found from nullable fields |
| "0, false, and empty string mean unprovided" | These can be valid business values | Check exact type and value |
| "Parseable data is valid data" | It may have wrong types, domains, or references | Validate across layers and business invariants |
| "Optional implies nullable" | Presence and nullability are two independent axes | Explicitly specify `required` and `nullable` |
| "Null in every PATCH means delete" | Meaning varies by contract and patch format | Check API contract and media type |
| "`COUNT(column)` always equals `COUNT(*)`" | `COUNT(column)` ignores NULL values | Choose the right denominator |
| "SQL `NULL = NULL` returns TRUE" | Standard SQL comparisons yield UNKNOWN | Use `IS NULL` and appropriate comparison rules |
| "`COALESCE(score,0)` fixes missing data" | Alters statistical meaning if 0 is not a real score | Establish policy before filling defaults |
| "A JSON array is a mathematical set" | Arrays are ordered and permit duplicates | Choose the proper set/list/bag model |
| "If query fails, just return `[]` for convenience" | Turns upstream failure into a confirmed empty result | Distinguish `Unavailable` and `KnownEmpty` |
| "Invalid is a fixed value" | Validity depends on schema and context | Record the error and violated constraint |
| "TypeScript types validate network JSON automatically" | TypeScript types are erased at runtime | Validate at system boundaries |
| "Ignoring null does not affect reports" | Denominators and sample distributions can shift | Identify missingness mechanism and statistical formulas |

## 16. Practice Exercises and Guided Solutions

### Exercise 1 — Classifying JSON Payloads

Given the schema: `tags` is an optional field allowing `null` or an array of non-empty strings. Classify each payload:

~~~json
{}
~~~

~~~json
{"tags": null}
~~~

~~~json
{"tags": []}
~~~

~~~json
{"tags": ["cs"]}
~~~

~~~json
{"tags": [""]}
~~~

~~~json
{"tags": "cs"}
~~~

**Answer:** Respectively: missing, null, empty, present-valid, invalid-element, invalid-type. Note that both missing and null may be allowed by the schema, yet they **do not share the same data meaning**.

### Exercise 2 — Key Presence in Python

Given:

~~~python
a = {}
b = {"score": None}
c = {"score": 0}
~~~

State the results of checking **`"score" in payload`** and **`payload.get("score") is None`** in each case.

**Answer:**

| Variable | Has `score` key? | `get("score") is None`? |
| --- | --- | --- |
| `a` | False | True |
| `b` | True | True |
| `c` | True | False |

From the table, using `get` alone loses the distinction between `a` and `b`.

### Exercise 3 — SQL and `COUNT`

Table `assessments` has four rows with scores `7`, `NULL`, `0`, `9`. Compute `COUNT(*)`, `COUNT(score)`, `AVG(score)`, and `AVG(COALESCE(score,0))` under standard SQL semantics.

**Answer:** `COUNT(*)=4`; `COUNT(score)=3`; `AVG(score)=(7+0+9)/3=16/3`; `AVG(COALESCE(score,0))=(7+0+0+9)/4=4`. The two averages carry the same meaning only if business rules allow treating NULL as score 0.

### Exercise 4 — Partial Updates

Initial profile:

~~~json
{"nickname": "An", "tags": ["cs"]}
~~~

Under the contract in section 9, determine the result of sending each patch independently against the initial profile:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"tags": []}
~~~

~~~json
{"tags": null}
~~~

**Answer:** Empty patch keeps the profile unchanged. `nickname=null` changes `nickname` to `null`. `tags=[]` replaces `tags` with an empty array. `tags=null` is rejected because `tags` is non-nullable. These are rules **of the example contract**, not to be assumed for JSON Merge Patch or other APIs.

### Exercise 5 — Empty Set vs. List Containing an Empty List

Explain the difference among the following expressions:

~~~python
x = []
y = [[]]
z = set()
~~~

**Answer:** `x` is a zero-element list (length 0). `y` is a list with one element, that element being an empty list (outer length 1). `z` is an empty set; sets do not distinguish order or duplicate elements. Both `x` and `z` are empty yet differ in **structure type and supported operations**.

### Exercise 6 — Unverified Data

A service fetching a user's permission denylist times out. A developer proposes returning an empty list and allowing every action not on the denylist. Analyze the risk.

**Guided solution:** A timeout is a **"failed to retrieve data"** state, not proof that the denylist is empty. Returning `[]` can grant unauthorized access. Distinguish `Loaded(set)` from `Unavailable(reason)`, potentially applying fail-closed behavior or a verified cache per risk policy. The concrete policy must be designed for the system rather than relying on an empty assumption.

### Exercise 7 — Schemas and Requiredness

An `address` field is required **to always be present**, yet allows `null` when the user has not provided an address. Is `address` required or optional? Nullable or non-nullable? Is an empty string valid?

**Answer:** required and nullable. Whether an empty string is valid is a **separate rule** not decided by the prompt; ask or specify per contract. One may forbid `""` to reserve `null` for "no address yet", yet that is a design choice.

### Exercise 8 — Distinguishing Syntax Errors from Schema Errors

Classify:

~~~text
A: {"age": 20
B: {"age": "20"}
C: {"age": -3}
D: {"age": 20}
~~~

under a schema requiring `age` to be a non-negative integer.

**Answer:** A has a JSON syntax error; B parses yet has the wrong type under a strict schema; C has the right type yet violates the domain; D is valid under the stated conditions. If coercing numeric strings to integers is allowed, B can be converted prior to validation, provided that rule is documented.

### Exercise 9 — Average Score and Missing Data

Three records have scores 80, 100, and `null`. A report states the average score is 60. Under what condition could that report be right, and under what condition would the result be 90?

**Answer:** If policy specifies `null` must count as 0 and there are exactly three people in the sample, the result is `(80+100+0)/3=60`. If only confirmed scores are averaged, the mean is `(80+100)/2=90`. Without information about the missingness mechanism and policy, **neither approach can be concluded to be right for the business**.

### Exercise 10 — Designing a List-Returning API

An API reading a learner's certificates can encounter: learner does not exist, learner exists with zero certificates, query to data source failed, returned data violated schema, and learner has two certificates. Propose distinct output states.

**Hint:**

~~~text
NotFound(student_id)
Ok([])
Unavailable(reason)
InvalidData(reason)
Ok([certificateA, certificateB])
~~~

If the system uses HTTP, map states to status codes and bodies under a clear contract; no single mapping is mandatory for all APIs. Record sufficient logs/traces to distinguish upstream errors from confirmed empty results.

## 17. Summary

Keep four concepts separate at every stage of modeling:

- **Missing:** A field, key, or record does not appear in the structure under consideration. Business meaning depends on context and operation.
- **Null:** An explicitly represented special value. It can mean unknown, not applicable, or an update directive depending on the contract.
- **Empty:** A **defined** structure with 0 elements, such as \(\varnothing\), `[]`, or `{}`; empty differs from unknown.
- **Invalid:** A value or structure violating syntax, type, domain, or stated business rules.

Languages and technologies have different representations: Python has `None` and key absence; JSON has `null` but no `undefined`; SQL has `NULL` with three-valued logic; TypeScript can use tagged types yet still needs runtime validation at data boundaries.

A sound design must specify **whether a field is required, whether it is nullable, whether empty is valid, which defaults are permitted, and how each update operation interprets states**. For statistics, state the denominator and missing-data mechanism. For network and database systems, distinguish confirmed empty results from upstream errors or unverified states.

**Crucial takeaway:** never turn "unknown" into "known to be 0", "known to have zero elements", or "invalid data" simply because it makes code shorter. Preserving accurate data-state semantics is the prerequisite for algorithms, programs, and systems to produce trustworthy results.
