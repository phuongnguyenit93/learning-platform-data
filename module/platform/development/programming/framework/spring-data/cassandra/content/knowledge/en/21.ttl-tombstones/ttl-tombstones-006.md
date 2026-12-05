# UNSET Values and Preserving Existing Data in Spring Data Cassandra

## 1. Real-World Scenario: A PATCH Request That Must Not Wipe Remaining Fields

A Spring Boot service using **Spring Data Cassandra** stores user profiles. A user wants to update only their display name without altering their bio or avatar. The API receives:

~~~json
{
  "displayName": "An Nguyen"
}
~~~

If the application sets every absent field to `null` and issues a CQL update touching every column, it can **delete existing values**. In Cassandra, writing `null` to a regular column does not mean "ignore"; deletion is typically represented with a **tombstone**.

For a partial update request, three distinct intents must be separated:

1. **Field omitted**: preserve the stored column value.
2. **Field sent as null**: delete the column value, if the API contract defines it that way.
3. **Field sent with a concrete value**: replace the column value with new data.

At the Cassandra protocol/Java driver level, the first intent corresponds to **UNSET** on a bind variable in a position that supports skipping the value. That is the core of this lesson **"UNSET Values and Preserving Existing Data"** in the **TTL and tombstones** chapter of the **SPRING_DATA_CASSANDRA** module.

You will learn how to use UNSET in the Java driver, understand how it differs from `NULL` and omitting a column in CQL, handle TTL/tombstones properly during PATCH, and connect this to entity mapping, repositories, `CassandraTemplate`, consistency, and distributed database performance.

**After this lesson, you will be able to:**

- Accurately describe **UNSET**, **NULL**, **concrete values**, and **fields absent from the statement**.
- Know when UNSET **preserves a column's existing value and TTL**, and when NULL creates a deletion/tombstone.
- Use Java driver 4.x `PreparedStatement`/`BoundStatement` with `unset(...)`, `setToNull(...)`, and `setString(...)`.
- Design PATCH APIs representing **three states** without ambiguous `Optional.empty()`.
- Recognize where **UNSET must not be used**, such as partition keys, clustering keys, or mandatory `WHERE` conditions.
- Test partial updates, TTL expiration, concurrent writes, network errors, and differences between repository `save` and explicit CQL.

## 2. Design Query-Driven Tables Before Thinking About UNSET

Example user profile queried by `user_id`:

~~~sql
-- Keyspace app_ks is provisioned beforehand with appropriate replication.
CREATE TABLE app_ks.user_profiles_by_id (
    user_id uuid PRIMARY KEY,
    display_name text,
    bio text,
    avatar_url text,
    city text,
    updated_at timestamp
);
~~~

| Column | Role | Meaning |
| --- | --- | --- |
| `user_id` | Partition key and entire primary key | Identifies the exact row to update |
| `display_name` | Regular column | Can be kept, deleted, or overwritten |
| `bio` | Regular column | Representative example for data with TTL or needing deletion |
| `avatar_url` | Regular column | Optional profile field |
| `city` | Regular column | May also appear in PATCH |
| `updated_at` | Regular column | Business timestamp; decide whether to update on no-ops |

Keyed read query:

~~~sql
SELECT user_id, display_name, bio, avatar_url, city, updated_at
FROM app_ks.user_profiles_by_id
WHERE user_id = ?;
~~~

In a Cassandra application, **UNSET does not replace partition-key query rules**. If updating a row by `user_id`, you must still bind that key completely. Being able to UNSET an untouched column does not mean `WHERE user_id = ?` can be left empty.

If the business needs lookup by city, design an appropriate read path/index; UNSET does not create indexes or enable efficient filtering on regular columns.

## 3. Four Cases to Separate Clearly

Suppose the existing row is:

~~~text
user_id      = A
display_name = "An"
bio          = "Loves running"
avatar_url   = "https://example.invalid/a.png"
city         = "Da Nang"
~~~

And the prepared CQL statement is:

~~~sql
UPDATE app_ks.user_profiles_by_id
SET display_name = ?, bio = ?, avatar_url = ?
WHERE user_id = ?;
~~~

For the `bio` bind variable, distinguish these outcomes:

| Input for `bio` | Desired Intent | Mutation Behavior on `bio` |
| --- | --- | --- |
| **UNSET** | Keep existing | Emits no value update for that column in UNSET-supporting statements |
| **NULL** | Delete content | Writes a deletion, typically creating a **tombstone** for the column |
| **`"New bio"`** | Replace with new value | Writes a new version of the column |
| **`bio` absent from CQL `SET`** | Do not touch this column | Statement does not request updating that column |

Another case is the empty string `""`. It **is not automatically NULL or UNSET**: it is **a concrete text value** if schema/validation allows it. The API must decide whether empty names/bios are permitted.

### 3.1. UNSET Is Not a Value Stored in the Table

UNSET **is not business data** persisted so that `SELECT bio` later returns some kind of "unset". It is a **statement-execution** signal that a bind variable provides no mutation at that position in supported CQL/protocol contexts.

~~~mermaid
flowchart TD
    A[PATCH requests profile update] --> B{State of bio field?}
    B -->|Absent| C[Bind UNSET: do not update bio]
    B -->|Present and null| D[Bind NULL: delete bio / tombstone]
    B -->|Present with value| E[Bind text: write new version]
    C --> F[Existing bio value and TTL remain intact]
    D --> G[Bio has no live value after deletion succeeds]
    E --> H[Bio holds new value with applied write timestamp / TTL]
~~~

Therefore, `unset` is not `delete`, not `null`, and does not mean "haven't read the data so don't know". The caller's update intent must be expressed explicitly.

### 3.2. Field Omitted from SQL vs. UNSET Bind Marker

Two ways to achieve **not modifying `bio`**:

~~~sql
-- Approach 1: omit bio from SET.
UPDATE app_ks.user_profiles_by_id
SET display_name = ?
WHERE user_id = ?;

-- Approach 2: one fixed query shape with a bind marker for bio.
UPDATE app_ks.user_profiles_by_id
SET display_name = ?, bio = ?
WHERE user_id = ?;
~~~

With Approach 2, you **bind UNSET** at the `bio` slot when you do not want to update it. Both avoid modifying `bio`, but differ in **query shape**:

- Approach 1 generates distinct CQL templates for each combination of updated fields.
- Approach 2 reuses a single fixed-shape prepared statement across many PATCHes, provided CQL and the protocol allow UNSET in those positions.

Not every `?` placeholder can be UNSET; Section 9 explains the restrictions.

## 4. Why Does NULL Create a Tombstone While UNSET Does Not?

Cassandra uses **tombstones** to record that a value/row was deleted. Tombstones matter in replicated systems: if one replica simply erased data physically without leaving a deletion marker, a stale replica could send the deleted value back during synchronization.

For a regular column:

~~~sql
-- Delete value in bio column: semantically a delete mutation.
UPDATE app_ks.user_profiles_by_id
SET bio = null
WHERE user_id = ?;

-- Explicit syntax for deleting a column.
DELETE bio
FROM app_ks.user_profiles_by_id
WHERE user_id = ?;
~~~

Both statements express removing the column value in standard scenarios; the server records deletion/tombstone metadata per Cassandra semantics.

Conversely:

~~~text
UPDATE ... SET bio = ? WHERE user_id = ?
               ^
               |
         This bind marker is UNSET
~~~

means the statement **requests no mutation for `bio`**. If `bio` currently has a live value, it stays intact; if `bio` was previously deleted, UNSET **does not undo the deletion** or erase the existing tombstone. If `bio` never held a value, it remains unpopulated.

### 4.1. Impact Comparison Table

| Prior State of `bio` | UNSET | NULL | Write `"New"` |
| --- | --- | --- | --- |
| Has live value | Preserved | Deleted; creates deletion marker | Writes new value |
| No value | Does not actively create anything | May write deletion marker depending on case | Creates new value |
| Already has tombstone | Does not remove tombstone | May write a new deletion marker | Writes value; outcome depends on write timestamp/existing tombstone |
| Value with active TTL | **Does not refresh TTL** | Deletes value | Creates new version; TTL governed by new write |

**Important:** a tombstone is not simply "a null row". `SELECT bio` returning null does not prove the system has no tombstones; deleted data can persist as markers for replication/compaction.

### 4.2. How Do Excessive Tombstones Affect Reads?

When a query must traverse many expired or deleted cells/rows, Cassandra may process many tombstones before returning live rows. This causes **read amplification**, higher CPU/I/O, and latency spikes, especially on large partitions or wide queries.

UNSET reduces **unnecessary deletions caused by PATCHes**, but it does not erase existing tombstones, fix poorly chosen partition keys, or replace repair/compaction policies.

## 5. TTL: UNSET Preserves the Column's Expiration Timer

TTL (**time-to-live**) lets a value expire after a configured number of seconds. In Cassandra, TTL follows **cell/column** semantics and how write statements execute, rather than being a single TTL clock for an entire Java object.

Example writing `bio` with a 120-second TTL:

~~~sql
UPDATE app_ks.user_profiles_by_id
USING TTL 120
SET bio = ?
WHERE user_id = ?;
~~~

Once written, `bio` has a 120-second lifespan from this write under TTL rules. You can observe:

~~~sql
SELECT bio, TTL(bio), WRITETIME(bio)
FROM app_ks.user_profiles_by_id
WHERE user_id = ?;
~~~

`TTL(bio)` typically returns remaining seconds for a cell with TTL; `WRITETIME(bio)` returns the write timestamp of a supported cell. They are not equivalent: **TTL is in seconds**, whereas **write timestamp has microsecond resolution**. For values without TTL, `TTL(...)` may be null; for absent/expired columns, both expressions may return null depending on data state.

### 5.1. Illustrative Timeline

Suppose `bio` is written at `t = 0` with a 120-second TTL:

| Time | Operation | `bio` After Operation | TTL / Expiration |
| --- | --- | --- | --- |
| `t = 0` | Write `"A"` with TTL 120 | `"A"` | Expected to expire at `t ≈ 120` |
| `t = 50` | PATCH `display_name`; bind **UNSET** for `bio` | `"A"` | **Still expires around `t = 120`** |
| `t = 50` | If instead rewritten `bio = "A"` with TTL 120 | `"A"` | TTL **restarts** from this write, around `t = 170` |
| `t = 50` | If instead bound **NULL** for `bio` | Deleted | Deletion marker written; no live value |
| `t ≈ 120` | Original `bio` expires if only UNSET at t=50 | No live value | Expiration represented via tombstone/expiration mechanism |

The three branches at `t=50` are **three independent scenarios**, not happening simultaneously on the same row.

**Design takeaway:** if the goal is to **keep the current value and expiration**, **do not rewrite the cell**. UNSET is valuable because a PATCH can keep a single fixed query shape without resetting TTL on unchanged fields.

### 5.2. Rewriting the Same Value Is Still a Mutation

Learners sometimes assume "if `bio` already equals `A`, Cassandra won't do anything". That is generally false. An `UPDATE` rewriting the same value can alter the cell's **write timestamp** and TTL metadata, even if the string returned by `SELECT` looks identical.

Example:

~~~sql
-- Explicitly writes a value, not UNSET.
UPDATE app_ks.user_profiles_by_id
USING TTL 300
SET bio = 'A'
WHERE user_id = ?;
~~~

If the new mutation wins by timestamp rules, it creates a new version of `bio` and can change its expiration. Never equate "equal values" with "no update occurred".

## 6. TTL When `UPDATE` Spans Multiple Columns

Suppose you only want to change the name and keep `bio`:

~~~sql
UPDATE app_ks.user_profiles_by_id
USING TTL 600
SET display_name = ?, bio = ?
WHERE user_id = ?;
~~~

When binding:

- `display_name = "New An"`: column is written with the statement's TTL.
- `bio = UNSET`: **no mutation for `bio`**, so any existing TTL on `bio` **is not refreshed** by this statement.

Conversely, if both are bound with concrete values, **both columns are written** and their TTLs update per the new write. Binding `bio` to NULL deletes it—it does not "keep its old TTL".

### 6.1. Omitting `USING TTL` Does Not Preserve Old TTL When Rewriting a Value

A very easy mistake:

~~~sql
UPDATE app_ks.user_profiles_by_id
SET display_name = ?, bio = ?
WHERE user_id = ?;
~~~

If `bio` is **UNSET**, the old `bio` TTL is untouched.

If `bio` is bound to a concrete value, this is a **new write for `bio`**. Omitting `USING TTL` does not automatically copy the remaining seconds from the previous version. On a table without default TTL, a normal rewrite strips the old TTL; on a table with `default_time_to_live`, TTL applies per schema rules.

Thus, during partial updates, an `UPDATE` rewriting every field with its prior values is never equivalent to updating only the submitted fields.

### 6.2. Table `default_time_to_live`

Cassandra supports configuring a table-level default TTL:

~~~sql
-- Illustrative DDL; use a separate test table for lab exercises.
ALTER TABLE app_ks.user_profiles_by_id
WITH default_time_to_live = 86400;
~~~

This is a **schema change** with broad impact; **never run it on a production table just to test this lesson**. When a table has a default TTL:

- Newly written cells follow the default TTL or an explicit TTL per allowed syntax.
- **UNSET** cells are not newly written cells, so PATCHing another field does not "extend" their TTL.
- `TTL 0`, default TTL, and compatibility bounds have version-specific rules. Verify them before using them to mean "never expire".
- Changing default TTL in the schema **does not bulk-renew all existing cells** as if the application had rewritten everything.

For long-lived data, design TTL/retention around the use case and Cassandra version rather than a vague blanket default for all entities.

## 7. Keeping a Value Does Not Prevent Expiration

UNSET only means **this write does not alter that cell**. It **does not freeze time**.

~~~text
0s:   bio = "A", TTL 120
50s:  PATCH display_name, bio = UNSET
90s:  SELECT -> bio may still be "A"
125s: SELECT -> bio hit TTL, may observe null
~~~

Never interpret "preserve" as "guarantee `bio` remains alive after PATCH". If the business requirement is to **extend TTL**, perform an **active mutation** with a new TTL on the column to extend, accepting write timestamp and replication implications.

Similarly, if a PATCH updates only the avatar while another writer concurrently deletes `bio`, UNSET **does not restore `bio`** and does not lock `bio` against concurrent writers. UNSET simply **skips a column in a mutation**; it is not a consistency guard.

## 8. Java Driver 4.x: UNSET on `BoundStatement`

In Cassandra Java driver 4.x, `PreparedStatement` defines bind variables; `BoundStatement` holds concrete values for **one execution**. Methods like `setString(...)`, `setToNull(...)`, and `unset(...)` express the three intents.

Fixed CQL example:

~~~sql
UPDATE app_ks.user_profiles_by_id
SET display_name = ?, bio = ?, avatar_url = ?
WHERE user_id = ?;
~~~

Bind positions (0-based):

| Position | Bind Marker | Requirement |
| ---: | --- | --- |
| 0 | `display_name` | VALUE, NULL, or UNSET depending on PATCH |
| 1 | `bio` | VALUE, NULL, or UNSET depending on PATCH |
| 2 | `avatar_url` | VALUE, NULL, or UNSET depending on PATCH |
| 3 | `user_id` in `WHERE` | **Must bind a valid UUID** |

### 8.1. Example Preserving `bio` and `avatar`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.UUID;

public final class ProfilePatchGateway {
    private final CqlSession session;
    private final PreparedStatement patch;

    public ProfilePatchGateway(CqlSession session) {
        this.session = session;
        this.patch = session.prepare(
            "UPDATE app_ks.user_profiles_by_id " +
            "SET display_name = ?, bio = ?, avatar_url = ? " +
            "WHERE user_id = ?"
        );
    }

    public void changeDisplayName(UUID userId, String newName) {
        BoundStatement statement = patch.bind()
            .setString(0, newName)
            .unset(1)
            .unset(2)
            .setUuid(3, userId);

        session.execute(statement);
    }
}
~~~

**Explanation:**

1. The CQL template is prepared **once** on a long-lived `CqlSession`.
2. Each request creates a new `BoundStatement`.
3. `setString(0, newName)` writes the new display name.
4. `unset(1)` and `unset(2)` skip `bio`/`avatar` without requesting their deletion.
5. `setUuid(3, userId)` sets the **mandatory partition key**.
6. This is an unconditional `UPDATE`: if the row does not exist yet, Cassandra may upsert it. If business rules allow updating only existing rows, use `IF EXISTS`/CAS or an appropriate workflow.

**Important for driver 4.x:** methods modifying options/values on `BoundStatement` generally return **a new `BoundStatement`** under the immutable API. Always **assign/chain the return value** as shown, rather than calling `statement.unset(1)` and discarding the result.

### 8.2. NULL Is a Different Action

~~~java
BoundStatement clearBio = patch.bind()
    .unset(0)            // Keep display_name.
    .setToNull(1)        // Delete bio -> mutation/tombstone.
    .unset(2)            // Keep avatar_url.
    .setUuid(3, userId);

session.execute(clearBio);
~~~

Never swap `setToNull(1)` and `unset(1)` just because neither passes a string to write. They are **two completely different business commands**.

### 8.3. Writing an Empty Value Is Not Deletion

~~~java
BoundStatement setEmptyBio = patch.bind()
    .unset(0)
    .setString(1, "")
    .unset(2)
    .setUuid(3, userId);
~~~

If validation allows empty strings, this mutation means **set `bio` to an empty string**, not UNSET or NULL. The application may enforce "whitespace-only strings are invalid", but must codify that as an **explicit API contract** instead of letting the driver decide for the business.

## 9. Not Every Bind Marker Can Be UNSET

The UNSET feature is designed for **valid positions** in a CQL statement/protocol. Fields used to **locate data or evaluate conditions** generally cannot be validly left unset.

The following example has **invalid intent**:

~~~java
BoundStatement wrong = patch.bind()
    .setString(0, "An")
    .unset(1)
    .unset(2)
    .unset(3);  // Fails to supply user_id in WHERE.

session.execute(wrong); // Query lacks a valid locating key.
~~~

**Rules:**

- Partition keys / clustering keys in `WHERE` or `INSERT` must have valid values per the schema.
- Bind variables in conditions like `IF version = ?`, `IF state = ?` must not be assumed to "auto-skip the condition if UNSET" unless specifically supported and verified for your syntax and version. **Do not design logic around that assumption.**
- UNSET cannot substitute for **table names**, **column names**, `ORDER BY`, or CQL structure.
- Operations involving collections, counters, conditional updates, and special data types have specific limitations; verify compatibility against your driver/protocol/Cassandra version.

**UNSET is not a general CQL keyword you can insert anywhere into a query.** It is a protocol/driver bind-value state for supported positions; do not write `SET bio = UNSET` assuming it is equivalent to `BoundStatement.unset(...)`.

### 9.1. Protocol and Versions

UNSET support in prepared statements ties to the corresponding **native protocol** (modern protocol versions, starting from v4, support unset values). On older clusters/drivers or through abstractions that hide bind state, behavior may differ.

When using Spring Data Cassandra, verify your running **Spring Data + Java driver + Cassandra server** versions; do not assume every repository API lets callers pass UNSET directly.

## 10. `INSERT` and Omitting a Column vs. Sending Null

In Cassandra, `INSERT` can **upsert** an existing row. When you want to keep an existing column's value untouched during an insert, the simplest way is to **omit that column**.

~~~sql
INSERT INTO app_ks.user_profiles_by_id
    (user_id, display_name)
VALUES (?, ?);
~~~

For a row that already has `bio` and `avatar_url`, columns omitted from this `INSERT` are generally **not overwritten merely for being absent**. This is not the same as actively setting `bio = null`.

If using a multi-column prepared `INSERT`:

~~~sql
INSERT INTO app_ks.user_profiles_by_id
    (user_id, display_name, bio, avatar_url)
VALUES (?, ?, ?, ?);
~~~

Binding UNSET to supported regular columns expresses **do not update those columns**; binding NULL expresses deletion. Primary key `user_id` must be supplied.

### 10.1. Do Not Confuse Insert/Update with Full Document Replacement

Cassandra does not treat every `INSERT` as "replace the entire row like an HTTP PUT on a document". Columns untouched by a mutation can retain their prior values. That enables partial updates, which is also why APIs must be clearly defined:

- **POST create-only:** typically needs `IF NOT EXISTS` to avoid overwriting an existing row.
- **PATCH partial update:** alters only requested fields; UNSET fits well.
- **PUT replace:** if the contract says "missing fields must be deleted", explicitly express those deletions instead of confusing them with UNSET.

Define HTTP semantics first, then map intentionally to CQL.

## 11. CQL JSON: `DEFAULT UNSET` vs. `DEFAULT NULL`

Cassandra offers **`INSERT ... JSON`** syntax for inserting values from a CQL JSON payload. In supported versions, `DEFAULT UNSET` treats **fields absent from the JSON** as unwritten, whereas `DEFAULT NULL` treats missing fields as null under the statement's semantics.

Illustrative example if the table already holds data:

~~~sql
-- Updates only the columns specified in JSON.
INSERT INTO app_ks.user_profiles_by_id JSON
'{"user_id":"11111111-1111-4111-8111-111111111111",
  "display_name":"New An"}'
DEFAULT UNSET;
~~~

If instead you choose:

~~~sql
-- Caution: absent columns may be treated as null/deleted.
INSERT INTO app_ks.user_profiles_by_id JSON
'{"user_id":"11111111-1111-4111-8111-111111111111",
  "display_name":"New An"}'
DEFAULT NULL;
~~~

the impact on missing fields differs dramatically. **Do not confuse CQL JSON's `DEFAULT UNSET` option with the Java driver's UNSET bind-variable state**: both relate to skipping updates, but live in two different APIs.

Notes:

- Always check the **syntax and default behavior** of `INSERT JSON` on your deployed Cassandra version.
- A field **explicitly present with JSON `null`** differs from an **absent** field under `DEFAULT UNSET`.
- This JSON example shows a **CQL JSON literal** for learning; web APIs must still validate input and avoid concatenating untrusted JSON into CQL strings.
- For Java applications requiring per-column control and prepared statements, explicit **bind markers** are usually preferred.

## 12. PATCH APIs Need Three States; `Optional` Is Not Enough

In Java, `Optional<String>` expresses "present" vs. "absent", but **cannot represent all three states**:

~~~text
field not sent         -> KEEP (UNSET)
field sent as null     -> CLEAR (NULL)
field sent as "A"      -> SET ("A")
~~~

If a DTO only has:

~~~java
public record ProfilePatchRequest(
    String displayName,
    String bio,
    String avatarUrl
) {}
~~~

then under standard JSON mapping, both **absent** and **JSON null** become Java `null`. The server cannot tell whether the client wanted to **keep** or **delete**.

### 12.1. Modeling `PatchField` with Three Intents

~~~java
import java.util.Objects;

public record PatchField<T>(Mode mode, T value) {
    public enum Mode { KEEP, CLEAR, SET }

    public PatchField {
        Objects.requireNonNull(mode, "mode");
        if (mode == Mode.SET) {
            Objects.requireNonNull(value, "SET requires value");
        } else if (value != null) {
            throw new IllegalArgumentException(
                "KEEP/CLEAR must not have a value"
            );
        }
    }

    public static <T> PatchField<T> keep() {
        return new PatchField<>(Mode.KEEP, null);
    }

    public static <T> PatchField<T> clear() {
        return new PatchField<>(Mode.CLEAR, null);
    }

    public static <T> PatchField<T> set(T value) {
        return new PatchField<>(Mode.SET, value);
    }
}
~~~

This model preserves the distinction among:

~~~java
PatchField<String> unchanged = PatchField.keep();
PatchField<String> deleted = PatchField.clear();
PatchField<String> written = PatchField.set("New bio");
~~~

Never collapse `PatchField.keep()` into Java `null` only to have the gateway later interpret `null` as deletion. Carry the exact intent all the way down to CQL binding.

### 12.2. Reading Field State from JSON

With Jackson `JsonNode`, you can distinguish **absent fields** from **null fields**:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

static PatchField<String> readTextPatch(
        JsonNode body, String fieldName) {
    if (!body.has(fieldName)) {
        return PatchField.keep();
    }

    JsonNode value = body.get(fieldName);
    if (value.isNull()) {
        return PatchField.clear();
    }
    if (!value.isTextual()) {
        throw new IllegalArgumentException(
            "Expected string or null: " + fieldName
        );
    }
    return PatchField.set(value.textValue());
}
~~~

`body.has(name)` returns true whenever the field **exists in the object, including JSON null**; `hasNonNull(...)` is unsuitable when null must be distinguished from absent. The example assumes `body` is a non-null JSON object and the controller already validated access permissions and payload size limits.

### 12.3. PATCH Conventions Are Not Automatic Cassandra Properties

You can define:

| JSON Request | HTTP-Layer Intent | CQL |
| --- | --- | --- |
| `{}` | Change nothing | Emit no update |
| `{"bio": null}` | Delete `bio` | Bind NULL or `DELETE bio` |
| `{"bio": ""}` | Set `bio` to empty string | Bind empty string (if valid) |
| `{"bio": "New"}` | Set new value | Bind VALUE |
| `{"displayName": "New An"}` | Change name only | Bind VALUE for name, UNSET for bio/avatar |

Another system may choose different HTTP semantics; what matters is **documenting and testing** the rules. Never let accidental JSON mapper defaults dictate data deletion.

## 13. Combining `PatchField` and Immutable `BoundStatement`

We extend the gateway to support multi-column PATCH with a stable query shape:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.Objects;
import java.util.UUID;

public final class ProfilePatchServiceGateway {
    private final CqlSession session;
    private final PreparedStatement patch;

    public ProfilePatchServiceGateway(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.patch = session.prepare(
            "UPDATE app_ks.user_profiles_by_id " +
            "SET display_name = ?, bio = ?, avatar_url = ? " +
            "WHERE user_id = ?"
        );
    }

    private static BoundStatement setPatch(
            BoundStatement statement,
            int index,
            PatchField<String> field) {
        return switch (field.mode()) {
            case KEEP -> statement.unset(index);
            case CLEAR -> statement.setToNull(index);
            case SET -> statement.setString(index, field.value());
        };
    }

    public void patch(
            UUID userId,
            PatchField<String> displayName,
            PatchField<String> bio,
            PatchField<String> avatar) {
        Objects.requireNonNull(userId);
        Objects.requireNonNull(displayName);
        Objects.requireNonNull(bio);
        Objects.requireNonNull(avatar);

        if (displayName.mode() == PatchField.Mode.KEEP
                && bio.mode() == PatchField.Mode.KEEP
                && avatar.mode() == PatchField.Mode.KEEP) {
            return; // No need to emit a mutation when all are KEEP.
        }

        BoundStatement statement = patch.bind().setUuid(3, userId);
        statement = setPatch(statement, 0, displayName);
        statement = setPatch(statement, 1, bio);
        statement = setPatch(statement, 2, avatar);
        session.execute(statement);
    }
}
~~~

This snippet uses **Java 17+** for `record` and switch expressions alongside Java driver 4.x. For older Java versions, write an equivalent POJO and switch statement. `PatchField<String>` was defined in the previous section; the service must validate lengths, authorization, and content policies.

**Benefits:**

- One `PreparedStatement` with a **stable CQL structure**, avoiding building new query strings per request.
- Every KEEP field → UNSET; CLEAR → NULL; SET → concrete value.
- Each request creates its own `BoundStatement`; bound statements are never shared across threads.
- All-KEEP requests are handled as **no-ops** rather than assuming the server optimizes all-UNSET updates.

**Limitations:**

- This is an unconditional `UPDATE`, which can create a row if the key does not exist yet and some fields are written.
- It **does not prevent lost updates** when two requests edit the same column concurrently.
- It does not verify whether the JSON PATCH is authorized to edit every field.
- Writing NULL creates tombstones; if millions of PATCHes clear fields, measure read/compaction cost.

## 14. Another Client Updates a Column While You UNSET It

Suppose:

~~~text
T0: bio = "A", avatar_url = "a.png"
T1: Request X changes avatar_url to "b.png", UNSET bio
T2: Request Y changes bio to "B", UNSET avatar_url
~~~

With two mutations touching **two different cells** and no cross-field invariants, Cassandra can preserve both updates:

~~~text
bio = "B"
avatar_url = "b.png"
~~~

This is a key benefit of **not rewriting unchanged columns**. If both requests wrote full snapshots carrying the old value of the other column, one request could overwrite the other's update by timestamp.

However:

- If two requests both **edit `bio`**, UNSET does not resolve conflicts on `bio`.
- If `avatar` and `bio` must remain valid **together as a pair**, independent cell updates do not protect that invariant.
- Concurrent writes still reconcile by Cassandra write timestamp; **UNSET provides no lock, transaction, or version check**.
- If you need "PATCH only against the version just read", use LWT/optimistic concurrency such as `IF version = ?`.

## 15. UNSET vs. Optimistic Locking with LWT: Two Different Goals

UNSET answers:

> "I **do not intend to modify this column** in the current mutation."

LWT/CAS answers:

> "Execute this mutation **only if the current state still matches** my expected condition."

Example table adding an application-managed `version bigint`:

~~~sql
-- Illustrative DDL addition in lab; skip if column already exists.
ALTER TABLE app_ks.user_profiles_by_id
ADD version bigint;
~~~

Conditional PATCH statement:

~~~sql
UPDATE app_ks.user_profiles_by_id
SET display_name = ?, bio = ?, avatar_url = ?, version = ?
WHERE user_id = ?
IF version = ?;
~~~

With this pattern:

- **KEEP** PATCH columns bind UNSET in their `SET` positions.
- **CLEAR** PATCH columns bind NULL.
- **SET** PATCH columns bind the new value.
- The new `version` must be provided and incremented per application rules.
- `user_id` in `WHERE` and `expectedVersion` in `IF` must have valid values; **never UNSET them**.
- Outcomes must be checked via `[applied]`/`ResultSet.wasApplied()`, and using UNSET in conditional statements should be **verified on your exact Cassandra/driver versions**.

**LWT does not negate UNSET:** a successful CAS still writes only requested cells; UNSET cells keep their existing values and TTLs.

**Trade-off:** Paxos requires extra replica coordination and cost compared to normal writes. Apply it only where concurrent updates must be guarded—never enable LWT reflexively on every PATCH.

## 16. Spring Data Cassandra: What Does Repository `save` Mean for Null?

Spring Data Cassandra provides `CassandraRepository` and `CassandraTemplate` for entity operations. Example entity:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("user_profiles_by_id")
public class UserProfile {
    @PrimaryKey("user_id")
    private UUID userId;

    @Column("display_name")
    private String displayName;

    @Column("bio")
    private String bio;

    @Column("avatar_url")
    private String avatarUrl;

    protected UserProfile() {}

    public UUID getUserId() { return userId; }
    public String getDisplayName() { return displayName; }
    public String getBio() { return bio; }
    public String getAvatarUrl() { return avatarUrl; }
}
~~~

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface UserProfileRepository
        extends CassandraRepository<UserProfile, UUID> {
}
~~~

### 16.1. Do Not Infer CQL UNSET from Java `null`

A Java entity with `bio == null` **does not tell you** whether the caller meant:

- Keep the old `bio` because the PATCH omitted `bio`.
- Delete the old `bio` because the PATCH sent `"bio": null`.
- Represent a newly read row that had no `bio`.

Depending on Spring Data Cassandra version, mapping strategy, write options, and operation type, null fields may be skipped, sent as null, or handled specially. Therefore, **you cannot make a blanket claim** that "`repository.save(entity)` always treats null as UNSET" or "always writes a tombstone".

**Safe approach:** for a PATCH that must strictly distinguish KEEP/CLEAR/SET, use an update API with **explicit CQL**, explicit bind states, or verify the mapping/update-option behavior of your exact Spring Data Cassandra version via integration tests.

### 16.2. Load–Modify–Save Can Alter Unrelated Fields

A common pattern:

~~~java
UserProfile entity = repository.findById(userId)
    .orElseThrow();
// Modify only displayName on the Java entity.
repository.save(entity);
~~~

If `save` writes columns from the entity snapshot and another writer updated `bio` between the read and the save, the new mutation can **overwrite `bio` with the old value**. Exact behavior depends on mapping/queries, yet this is a **lost-update risk** best avoided via selective updates or CAS.

Additionally, if `bio` has a TTL, rewriting the same old value can alter its expiration. Using entity `save` as a catch-all PATCH without checking the emitted CQL is risky design.

### 16.3. `@Transient` and `@Nullable` Do Not Mean Per-Request UNSET

- Mapping `@Transient` marks a property **not to be persisted** in relevant contexts—not "UNSET this field only in today's PATCH request".
- Java/Spring nullability annotations express null contracts, not three-state KEEP/CLEAR/SET encoding.
- `Optional<T>` works well for many read APIs, but does not distinguish "absent" from "sent as null" in JSON PATCH.

For partial updates, **model intent at the request/service layer** rather than forcing all semantics onto an entity's null state.

## 17. Choosing Between `CqlTemplate`, `CassandraTemplate`, and `CqlSession`

| API | Strengths | What to Check Regarding UNSET |
| --- | --- | --- |
| `CassandraRepository` | Keyed CRUD, entity mapping | How `save(...)` treats nulls/skipped fields and whether other columns are rewritten |
| `CassandraTemplate` | Entity mapping, criteria queries, update API | Update/null mapping and write options in your exact version |
| `CqlTemplate`/`CqlOperations` | Explicit CQL and `RowMapper` | Whether binding methods allow independent UNSET/NULL control |
| **`CqlSession` Java driver** | Direct statement prep/binding and `setToNull`/`unset` | Owning queries, codecs, CL, validation, and session lifecycle |

For problems requiring **exact three-state semantics** per bind variable, `CqlSession`/`BoundStatement` is usually the **clearest** path to learn and enforce semantics. A production app can encapsulate it in a **custom repository fragment** while still using repositories elsewhere.

### 17.1. Spring Manages Long-Lived Sessions

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ProfileGatewayConfig {
    @Bean
    ProfilePatchServiceGateway profilePatchGateway(
            CqlSession session) {
        return new ProfilePatchServiceGateway(session);
    }
}
~~~

When Spring Boot provides `CqlSession`, inject and reuse it; **never create a new session per HTTP PATCH**. Do not close the session inside `patch(...)`; connection lifecycle belongs to Spring/the application context. With multiple keyspaces/sessions, use `@Qualifier` and keyspace-qualified table names to avoid updating the wrong data.

## 18. UNSET with Collections, UDTs, and Counters

Cassandra has lists/sets/maps, user-defined types (UDTs), and counters. Update rules do not always match plain text columns:

1. **Regular collections:** writing an entire collection replaces stored contents; to preserve it, emit no mutation for the column. Element add/remove syntax has different semantics from full replacement.
2. **Collection elements:** for `map[key]` or targeted mutations, never assume binding UNSET in arbitrary positions means valid "skip". Verify exact CQL syntax.
3. **Frozen UDTs/collections:** usually treated as a single atomic blob on write; UNSET on the whole column keeps the blob, while NULL can delete the blob. Partial updates may require read-modify-write or a different schema.
4. **Counters:** follow special increment/decrement rules and CQL restrictions; do not extrapolate `SET counter = NULL/UNSET` as behaving like text.
5. **Static columns:** scoped to the partition under specific rules, affecting multiple clustering rows; understand scope before partial updates.

**Rule:** apply the `setString/unset/setToNull` pattern mechanically only to supported regular scalar columns; distributed data has varied mutation types, and each needs its own tests.

## 19. Performance and Tombstone Impact: Avoiding Accidental Deletions

Suppose an API processes one million PATCHes per day changing only `display_name`. If every PATCH accidentally binds `bio = null` and `avatar_url = null`:

- The system generates huge volumes of unnecessary deletion markers.
- Replicas process extra mutations and tombstones.
- Read queries can suffer read amplification and GC/compaction pressure depending on data distribution, TTL, and schema.
- Useful user data gets wiped — a **correctness bug**, not just a performance bug.

If those two fields are bound as UNSET or omitted from the mutation:

- No new deletions are created for unrequested fields.
- Existing TTLs and write timestamps on those cells stay intact.
- Concurrent updates by other writers to unrelated fields are not clobbered.

However, UNSET **does not eliminate all tombstones**:

- Existing TTLs can still expire and become tombstones.
- Genuine `DELETE`/NULL operations still create deletion markers.
- Pre-existing tombstones are not removed just because later requests use UNSET.
- Compaction, repair, and tombstone retention rules still require independent management.

### 19.1. `gc_grace_seconds` Is Not "How Long UNSET Takes Effect"

`gc_grace_seconds` governs the safety window/conditions under which tombstones can be purged during storage/compaction per Cassandra version and topology. It does **not** govern when an UNSET field is updated.

Do not lower `gc_grace_seconds` carelessly just because tombstone counts look high: if stale replicas are not repaired/converged in time, deleted data risks **reappearing** once markers are purged. Follow repair, maintenance, and tombstone-GC rules for your actual Cassandra version.

### 19.2. Observe Instead of Guessing

Useful signals:

| Observation | Meaning |
| --- | --- |
| Count of single-field PATCHes | Evaluates how much mutation traffic selective updates save |
| Ratio of CLEAR/SET/KEEP fields | Detects clients/APIs sending unexpected nulls |
| `TTL(bio)` before/after KEEP | Verifies TTL was not refreshed |
| `WRITETIME(bio)` before/after KEEP | Verifies no new `bio` version was written |
| Tombstone metrics/warnings | Evaluates delete/TTL cost on real queries |
| Partition size and rows read | Detects query-first issues outside UNSET's scope |
| P95/P99 latency and timeouts | Checks impact under load and node faults |
| Write conflicts / LWT not applied | Separates business contention from PATCH KEEP |

Because distributed data involves latency, consistency, and compaction, a single `SELECT` cannot prove no tombstones exist. Combine functional tests with metrics and schema checks.

## 20. Lab Exercise: Comparing UNSET, NULL, and VALUE

### 20.1. Preparing Data

Create `user_profiles_by_id` as in Section 2 inside a test keyspace. Insert one row:

~~~sql
INSERT INTO app_ks.user_profiles_by_id
    (user_id, display_name, bio, avatar_url, city)
VALUES (
    11111111-1111-4111-8111-111111111111,
    'An',
    'Loves running',
    'https://example.invalid/a.png',
    'Da Nang'
);
~~~

Verify:

~~~sql
SELECT display_name, bio, avatar_url, city,
       WRITETIME(bio), TTL(bio)
FROM app_ks.user_profiles_by_id
WHERE user_id = 11111111-1111-4111-8111-111111111111;
~~~

### 20.2. Case A: UNSET `bio` and `avatar`

In Java driver, use the gateway from Section 8 with:

~~~text
display_name = VALUE("New An")
bio          = UNSET
avatar_url   = UNSET
user_id      = UUID of test row
~~~

**Expected:** name changes; `bio`/`avatar` keep old values; `WRITETIME(bio)` does not change from this mutation. If `bio` has an active TTL, it continues counting down without being reset by KEEP.

### 20.3. Case B: NULL `bio`

~~~text
display_name = UNSET
bio          = NULL
avatar_url   = UNSET
user_id      = UUID of test row
~~~

**Expected:** `bio` has no live value after the delete mutation applies; `avatar` and name are untouched by this statement. In Cassandra, cell deletion normally generates a tombstone; seeing null on `SELECT` alone does not directly measure tombstone count.

### 20.4. Case C: Empty or New VALUE

~~~text
display_name = UNSET
bio          = VALUE("")
avatar_url   = UNSET
user_id      = UUID of test row
~~~

**Expected:** `bio` holds an empty string, distinct from null. Next set `bio = "Updated"` and compare `WRITETIME(bio)`.

### 20.5. Case D: TTL Is Not Refreshed on KEEP

1. Write `bio` with a 120-second TTL on a **separate fresh row**.
2. Read `TTL(bio)`, wait briefly in a controlled test environment.
3. PATCH display name with **`bio` UNSET**.
4. Read `TTL(bio)` and `WRITETIME(bio)` again, and compare.
5. Rewrite `bio` with **TTL 120** using VALUE and observe the new TTL/WRITETIME.
6. Avoid tests sleeping for excessively long wall-clock durations; use reasonable time windows and tolerances to avoid flaky tests.

**Never use production profiles** for TTL and data-deletion experiments.

## 21. Java Tests for Three-State PATCH

### 21.1. Unit Test Converting JSON to KEEP/CLEAR/SET

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

@Test
void distinguishesAbsentNullAndValue() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    var absent = mapper.readTree("{}");
    var clear = mapper.readTree("{\"bio\":null}");
    var value = mapper.readTree("{\"bio\":\"A\"}");
    var empty = mapper.readTree("{\"bio\":\"\"}");

    assertEquals(PatchField.Mode.KEEP,
        readTextPatch(absent, "bio").mode());
    assertEquals(PatchField.Mode.CLEAR,
        readTextPatch(clear, "bio").mode());
    assertEquals(PatchField.Mode.SET,
        readTextPatch(value, "bio").mode());
    assertEquals("A", readTextPatch(value, "bio").value());
    assertEquals("", readTextPatch(empty, "bio").value());
}
~~~

This test uses Java compatible with `var`, JUnit 5, Jackson, and the two helpers defined earlier. It tests **DTO semantics**, not yet proving Cassandra receives UNSET properly.

### 21.2. Integration Test: UNSET Preserves Existing Data

Against a test Cassandra cluster, prepare `CqlSession session`, the schema, and a row with `bio = 'A'`:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.UUID;
import org.junit.jupiter.api.Test;

@Test
void unsetKeepsExistingBio() {
    UUID id = UUID.randomUUID();

    PreparedStatement insert = session.prepare(
        "INSERT INTO app_ks.user_profiles_by_id " +
        "(user_id, display_name, bio) VALUES (?, ?, ?)"
    );
    session.execute(insert.bind(id, "An", "A"));

    ProfilePatchGateway gateway = new ProfilePatchGateway(session);
    gateway.changeDisplayName(id, "New An");

    PreparedStatement select = session.prepare(
        "SELECT display_name, bio " +
        "FROM app_ks.user_profiles_by_id WHERE user_id = ?"
    );
    Row row = session.execute(select.bind(id)).one();

    assertNotNull(row);
    assertEquals("New An", row.getString("display_name"));
    assertEquals("A", row.getString("bio"));
}
~~~

The test assumes `session` is shared via a fixture with valid keyspace/DC settings. Use bound parameters on both reads and writes; clean up test data per environment policy. This tests **value state**; add separate tests to verify TTL/WRITETIME or tombstone metrics.

### 21.3. Essential Test Matrix

| Case | Prior State | Operation | Expected |
| --- | --- | --- | --- |
| KEEP on populated column | `bio = A` | UNSET `bio` | Still `A` |
| CLEAR on populated column | `bio = A` | NULL `bio` | No live value |
| SET new value | `bio = A` | VALUE `B` | `B` |
| SET empty string | `bio = A` | VALUE `""` | Empty string if valid |
| KEEP on null column | `bio` absent | UNSET `bio` | Creates no value |
| KEEP on column with TTL | `bio` counting TTL | UNSET `bio` | TTL keeps counting down, no refresh |
| SET value with TTL again | `bio` counting TTL | Write new VALUE with TTL | TTL follows new mutation |
| CLEAR one column | Avatar also exists | NULL `bio`, UNSET `avatar` | Avatar unchanged |
| Completely empty PATCH | Profile exists | All KEEP | Gateway emits no update |
| PK UNSET | Any data | Omit `user_id` | Rejected, no aimless PATCH |
| Two PATCHes on different columns | Both bio and avatar exist | Two writers, each UNSETs the other | Neither actively overwrites untouched column |
| Two PATCHes on `bio` | `bio = A` | Concurrent writes B/C | Needs conflict/LWT policy to prevent overwrite |
| API sends null | `bio = A` | JSON `{"bio":null}` | Mapped to CLEAR |
| API omits field | `bio = A` | JSON `{}` | Mapped to KEEP |
| Cassandra timeout | Row exists or not | Any PATCH | Uncertain state/exception, never assumed KEEP |

### 21.4. Testing Time and Read Results

When testing TTL:

- Cassandra has its own time resolution and TTL computation, so do not assert exact wall-clock seconds.
- Compare `WRITETIME(bio)` before/after UNSET; a mutation changing only the name **must not alter** `bio`'s write timestamp since it was not written.
- When verifying null after CLEAR, never conclude **tombstones were purged by compaction** merely because the query returns no value.
- Use an appropriate consistency level so tests observe write results reliably; on multi-replica clusters with low CL, stale reads can skew conclusions.

## 22. Common Mistakes and Fixes

| Misconception | Accurate Reality |
| --- | --- |
| "Java null always means keep the column unchanged." | Null can mean deletion/tombstone depending on mapping path; distinguish UNSET |
| "UNSET is a value stored by Cassandra." | UNSET is a bind/skip state on a mutation, not a cell value |
| "UNSET clears prior tombstones." | UNSET leaves the cell untouched, including existing tombstones/TTLs |
| "Rewriting the same value preserves the old TTL." | Rewriting can alter write timestamp and expiration |
| "With `USING TTL`, UNSET columns also get extended." | TTL applies only to cells written by the mutation, never auto-refreshing UNSET cells |
| "Missing JSON field and JSON null are identical." | PATCH should separate KEEP from CLEAR |
| "`Optional.empty()` suffices for any PATCH." | Three states are needed for absent, null, and concrete value |
| "You can UNSET the partition key and Cassandra finds the row." | PK needs a valid locating value |
| "UNSETting other columns blocks concurrent writers on the edited column." | UNSET is not CAS or a version guard |
| "`repository.save()` always skips all nulls." | Verify your exact Spring Data version, mapper, and write options |
| "Calling `BoundStatement.unset()` doesn't need capturing the return value." | Driver 4.x uses an immutable statement API; chain or reassign it |
| "When `SELECT` returns null, there are no tombstones." | Tombstones/expired TTLs may remain in storage and impact reads |
| "Lowering `gc_grace_seconds` fixes buggy null-wiping PATCHes." | Fix PATCH semantics; lowering grace carelessly risks zombie data |
| "`DEFAULT UNSET` in `INSERT JSON` is a Java driver option." | It is CQL JSON syntax, distinct from UNSET bind markers |
| "`CqlSession` must be closed after each PATCH." | Use a long-lived Spring-managed session |

## 23. Capstone Exercise: Implementing a Safe Profile PATCH

**Prompt:** build `PATCH /users/{userId}/profile` with three fields: `displayName`, `bio`, and `avatarUrl`. Client requirements:

- **Absent** field: **preserve** existing value and TTL.
- Field with **JSON null**: **delete** value.
- Field with **valid string**: **write new value**, including empty string if allowed by contract.
- Request with **no changes**: return no-op result without issuing a write.
- Never delete or modify unrequested fields.

Steps:

1. Create `user_profiles_by_id` with partition key `user_id` using the lesson schema.
2. Insert a profile populated with name, bio, and avatar.
3. Write a JSON parser distinguishing absent/null/text via `JsonNode.has(...)`.
4. Convert each field into `PatchField.KEEP`, `CLEAR`, or `SET`.
5. Create a single `PreparedStatement` containing bind markers for all patchable fields.
6. On each request call a fresh `bind()`; use `unset`, `setToNull`, or `setString` per intent; always bind `user_id`.
7. Test a request changing only display name, leaving bio/avatar intact.
8. Test a request clearing `bio`, leaving avatar intact; observe tombstone semantics.
9. Write `bio` with a 120-second TTL, then PATCH avatar with `bio` UNSET; verify `bio`'s TTL was not extended.
10. Test an all-KEEP PATCH and verify the service executes no mutation.
11. Run two concurrent PATCHes modifying different fields; compare against full-snapshot updates.
12. If lost updates must be prevented, add `version`/LWT and inspect `ResultSet.wasApplied()`.
13. Run integration tests against your project's actual Spring Data Cassandra and Java driver versions; do not rely solely on DTO unit tests.
14. Measure update volume, CLEAR field ratio, tombstone warnings, and latency as data grows.

**Completion criteria:** given any JSON request, the learner can identify exactly which columns are **preserved**, which are **deleted**, which are **rewritten**, whether each column's TTL changes, and whether the request carries concurrency risk requiring CAS.

## 24. Self-Check Questions

1. How does UNSET in a prepared statement differ from binding NULL?
2. How are a column **omitted from `SET`** and a column with an **UNSET bind marker** similar and different?
3. Why can an UPDATE binding NULL to a column generate a tombstone?
4. Does UNSET clear an existing tombstone from a previous deletion?
5. If `bio` has a 120-second TTL, does PATCHing the name with `bio` UNSET at second 50 extend `bio` to second 170?
6. Is rewriting `bio = "A"` with a new TTL equivalent to keeping `bio` unchanged? Why or why not?
7. If an UPDATE omits TTL yet rewrites a cell that had an old TTL, is the old TTL automatically preserved?
8. How do `TTL(bio)` and `WRITETIME(bio)` differ in meaning and units?
9. Why does `SELECT bio` returning null not prove no tombstones remain?
10. Why is `UNSET` not a row's stored data value?
11. What happens if you UNSET `user_id` in `WHERE user_id = ?`?
12. In Java driver 4.x, why must you chain or reassign the value returned by `BoundStatement.unset(...)`?
13. How does `setString(index, "")` differ from `setToNull(index)` and `unset(index)`?
14. Why must JSON `{}` behave differently from `{"bio":null}` if a PATCH API needs three states?
15. Why is plain `Optional<String>` insufficient to model PATCH?
16. How does `INSERT JSON ... DEFAULT UNSET` differ from `DEFAULT NULL`?
17. Why shouldn't `repository.save(entity)` be assumed to act as a selective PATCH?
18. When two writers edit **two different columns** and UNSET the other, how is overwrite risk reduced?
19. When two writers edit **`bio` simultaneously**, does UNSET protect both? When is LWT needed?
20. Why should an all-KEEP PATCH be treated as a no-op in the service?
21. Does UNSET guarantee zero network requests? Why or why not?
22. Why shouldn't you lower `gc_grace_seconds` to solve tombstones caused by buggy null PATCHes?
23. Which integration tests are needed to prove a column's TTL is not reset on UNSET?
24. In a system with multiple keyspaces, why must you inject the right `CqlSession` and qualify table names clearly?

**Key takeaway:** **UNSET means applying no mutation to a supported bind variable**, so an existing cell **preserves both its stored data and its current TTL/write timestamp**; UNSET does not shield it from expiring or from concurrent writes. **NULL is a deletion action that can create tombstones**, whereas **VALUE is a new write** even when the value looks identical to before. In Spring Data Cassandra, model PATCH as **KEEP/CLEAR/SET**, verify how the framework maps nulls, and use the Java driver's `BoundStatement.unset(...)`/`setToNull(...)` when exact control is required. That prevents accidental data wipes, avoids unintended TTL resets, and cuts unnecessary tombstones—while still requiring sound partition keys, consistency, paging, and CAS mechanisms for business conflicts.
