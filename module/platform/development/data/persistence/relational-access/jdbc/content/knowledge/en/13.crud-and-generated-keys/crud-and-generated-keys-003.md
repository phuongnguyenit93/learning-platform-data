# Distinguishing Full Updates and Partial Updates in JDBC

In the **CRUD and Generated Keys** chapter, after creating and querying records, the **Update** operation raises an important question: when a user modifies only one attribute, should the application rewrite all of the record's data or only the changed attribute?

With **JDBC**, both approaches use the SQL `UPDATE` statement through `PreparedStatement`. The difference lies in **the set of columns in the `SET` clause**, **the input data contract**, and **how concurrent changes are controlled**. Understanding this distinction helps Java applications access relational databases safely, avoid accidentally erasing values, and reduce the risk of overwriting someone else's changes.

## 1. What Are the Two Update Styles?

A **full update (full replacement)** requires the caller to provide a complete representation of **the replaceable attributes**. The program writes new values for every column in that scope, including columns whose values did not change. If a nullable attribute is explicitly sent as `null`, the value in the database is set to `NULL`.

A **partial update (patch)** writes only the attributes the caller asks to change. Attributes not sent are left untouched. An attribute **present with value `null`** can mean intentionally clearing the old value, if the API contract and column constraints allow it.

These are **two application update policies**, not two different SQL commands. JDBC has no standardized `updateFull()` or `updatePartial()` method; both typically call `PreparedStatement.executeUpdate()`.

| Criterion | Full Update | Partial Update |
| --- | --- | --- |
| Input data | All replaceable fields | Only fields to modify |
| Columns in SQL `SET` | Fixed list of replaceable columns | Column list based on submitted fields |
| Omitted field | Usually invalid input; must not silently be treated as unchanged | Preserves current value |
| Field present with `null` | Writes `NULL` if column permits | Writes `NULL` if explicit deletion is requested |
| Notable risk | Overwriting newer data with a stale copy if concurrency control is missing | Confusing "not sent" with "clear value"; unsafe dynamic SQL construction |
| Suitable for | Full edit forms, syncing all updatable fields | Changing email, updating status, editing a few attributes |

> **Scope of "full":** It does not mean overwriting every column in the table. The primary key `id`, database-managed fields, and immutable fields are typically **excluded from the replaceable field set**. For example, updating a customer does not change the primary key or regenerate an auto-generated key.

You can draw a parallel to HTTP APIs: `PUT` typically expresses intent to replace a resource, while `PATCH` expresses partial modification. However, **actual semantics must be defined by the API contract**; SQL and JDBC do not infer semantics from HTTP methods.

## 2. Running Example: The `customers` Table

Suppose a relational table has these columns:

| Column | Illustrative Type | Rules |
| --- | --- | --- |
| `id` | `BIGINT` | Primary key, immutable |
| `full_name` | `VARCHAR(120)` | Required |
| `email` | `VARCHAR(200)` | Required |
| `phone` | `VARCHAR(30)` | Nullable |
| `version` | `BIGINT` | Version for optimistic locking |

Illustrative schema (syntax for auto-generating `id` varies across DBMSs):

```sql
CREATE TABLE customers (
    id        BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email     VARCHAR(200) NOT NULL,
    phone     VARCHAR(30) NULL,
    version   BIGINT NOT NULL DEFAULT 0
);
```

Suppose before updating, the record has state:

```text
id = 42
full_name = "Nguyễn An"
email = "an@example.com"
phone = "0901234567"
version = 7
```

### 2.1. Full Update

The user submits a full representation with a new name, new email, and new phone number. SQL resets **all three updatable data columns**:

```sql
UPDATE customers
SET full_name = ?,
    email = ?,
    phone = ?,
    version = version + 1
WHERE id = ? AND version = ?;
```

Parameter order: `full_name`, `email`, `phone`, `id`, `expectedVersion`. If the version in the table is still `7`, the statement updates the record and increments `version` to `8`. If the record does not exist or the version has changed, `executeUpdate()` returns `0` updated rows.

Note: if the caller holds a stale copy with `phone = "0901234567"` and accidentally resubmits that value, the statement writes back the old phone number **even if the original intent was only to change the email**. The `version` condition in the example acts as a guard to detect stale data.

### 2.2. Partial Update

If the user only changes the email, SQL writes only the `email` column:

```sql
UPDATE customers
SET email = ?,
    version = version + 1
WHERE id = ? AND version = ?;
```

The `full_name` and `phone` columns do not appear in `SET`, so they **remain unchanged**.

If the user requests clearing the phone number:

```sql
UPDATE customers
SET phone = ?,
    version = version + 1
WHERE id = ? AND version = ?;
-- The phone parameter is bound to SQL NULL via PreparedStatement.setNull(...)
```

Do not conflate the following three cases:

```json
{"email": "an.moi@example.com"}
```

Changes only `email`, keeping `phone` intact.

```json
{"phone": null}
```

Requests clearing `phone` (valid only when the API contract supports it and the column allows `NULL`).

```json
{}
```

No fields to update; the application should clearly specify whether this is a **no-op** or an invalid request. The implementation example below chooses to **report an input error** to avoid executing a meaningless statement.

## 3. Java Implementation Using `PreparedStatement`

The example uses Java 17+ and standard JDBC, accepting an existing `Connection`. Obtaining the connection from `DataSource`, managing transactions, and closing the connection are the caller's responsibility. This allows the same method to participate in a larger transaction.

Several principles in the example:

- **Always parameterize values** using `?`; never concatenate user data into SQL.
- **Column names cannot be parameterized** with `?`. For partial updates, column names must be looked up from an application-defined allowlist.
- **Distinguish absent fields from `null`-valued fields** via `Map.containsKey()` (or an equivalent data structure).
- **Use the primary key and expected version** in `WHERE` to avoid overwriting a modified record.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class CustomerUpdateRepository {
    private CustomerUpdateRepository() {}

    // Only editable fields may become SQL column names.
    private static final Map<String, String> ALLOWED_COLUMNS = Map.of(
        "fullName", "full_name",
        "email", "email",
        "phone", "phone"
    );

    public record CustomerReplacement(
        String fullName,
        String email,
        String phone
    ) {}

    public static int updateFull(
        Connection connection,
        long id,
        long expectedVersion,
        CustomerReplacement data
    ) throws SQLException {
        if (data == null) {
            throw new IllegalArgumentException("Missing replacement data");
        }
        requireText(data.fullName(), "fullName");
        requireText(data.email(), "email");

        String sql = """
            UPDATE customers
            SET full_name = ?, email = ?, phone = ?,
                version = version + 1
            WHERE id = ? AND version = ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, data.fullName());
            ps.setString(2, data.email());
            setNullablePhone(ps, 3, data.phone());
            ps.setLong(4, id);
            ps.setLong(5, expectedVersion);
            return ps.executeUpdate();
        }
    }

    // A key present in the map means that field should be updated,
    // even when its associated value is null.
    public static int updatePartial(
        Connection connection,
        long id,
        long expectedVersion,
        Map<String, String> changes
    ) throws SQLException {
        if (changes == null || changes.isEmpty()) {
            throw new IllegalArgumentException("No fields to update");
        }

        List<String> assignments = new ArrayList<>();
        List<String> values = new ArrayList<>();

        for (Map.Entry<String, String> entry : changes.entrySet()) {
            String field = entry.getKey();
            String column = ALLOWED_COLUMNS.get(field);
            if (column == null) {
                throw new IllegalArgumentException(
                    "Field not allowed to update: " + field
                );
            }

            String value = entry.getValue();
            if (!"phone".equals(field)) {
                requireText(value, field);
            }
            assignments.add(column + " = ?");
            values.add(value);
        }

        String sql = "UPDATE customers SET "
            + String.join(", ", assignments)
            + ", version = version + 1"
            + " WHERE id = ? AND version = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            for (int i = 0; i < values.size(); i++) {
                String value = values.get(i);
                if (value == null) {
                    ps.setNull(i + 1, Types.VARCHAR);
                } else {
                    ps.setString(i + 1, value);
                }
            }
            ps.setLong(values.size() + 1, id);
            ps.setLong(values.size() + 2, expectedVersion);
            return ps.executeUpdate();
        }
    }

    private static void setNullablePhone(
        PreparedStatement ps, int index, String phone
    ) throws SQLException {
        if (phone == null) {
            ps.setNull(index, Types.VARCHAR);
        } else {
            ps.setString(index, phone);
        }
    }

    private static void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                field + " must have a non-blank value"
            );
        }
    }
}
```

Illustrative usage:

```java
// Full replacement of all editable attributes.
int updatedFull = CustomerUpdateRepository.updateFull(
    connection,
    42L,
    7L,
    new CustomerUpdateRepository.CustomerReplacement(
        "Nguyễn An",
        "an.moi@example.com",
        "0901234567"
    )
);

// For the record at version = 8 after the successful update above:
Map<String, String> changes = new java.util.HashMap<>();
changes.put("phone", null); // Explicitly clear phone value.
int updatedPartial = CustomerUpdateRepository.updatePartial(
    connection, 42L, 8L, changes
);
```

These two calls are merely **two sequential illustrative operations**: the second call needs `expectedVersion = 8` if the first succeeds. In a real application, obtain the version from the record the user read, check the result, and decide `commit`/`rollback` according to business logic. If multiple updates run in the same transaction, the expected version must be updated accordingly after each successful write.

The example takes `Map<String, String>` to focus on three string fields. For numbers, dates/times, enums, or JSON, use **strongly typed DTOs**, map the proper `JDBC Types`, and validate before building SQL. For nullable fields, a partial-update DTO needs to represent **three states**: omitted, value provided, and `null` provided; a plain `Optional<T>` alone cannot represent all three without a convention or wrapper type.

## 4. Preventing Data Overwrites When Multiple Users Edit Concurrently

Suppose two users read the same record at `version = 7`:

1. **A** changes the email and saves successfully; the version increments to `8`.
2. **B** still holds the data read at version `7`; B changes the phone number.
3. If B submits a **full update without a version check**, the old email in B's copy could overwrite A's new email.
4. If B submits a **partial update**, `email` is not in `SET` so it is not overwritten. However, if A and B both edit the **same field**, the later operation can still overwrite the earlier one without concurrency control.
5. With `WHERE id = ? AND version = ?`, the operation using version `7` updates `0` rows after A has saved. B must reload the latest state and decide how to apply the change.

This is **optimistic locking via a version column**. The SQL `UPDATE` with a version condition performs both checking and incrementing in a single statement, avoiding a gap between checking and writing.

```mermaid
sequenceDiagram
    participant A as User A
    participant DB as Database
    participant B as User B
    A->>DB: Read id=42, version=7
    B->>DB: Read id=42, version=7
    A->>DB: UPDATE ... WHERE version=7
    DB-->>A: 1 row; version=8
    B->>DB: UPDATE ... WHERE version=7
    DB-->>B: 0 rows; data not overwritten
    B->>DB: Reload latest record
```

In the example, `executeUpdate()` returns:

- **`1`**: one record was updated (since `id` is the primary key).
- **`0`**: no record matched both `id` and `expectedVersion`; it may **not exist** or have a **version conflict**. If different errors must be returned, verify existence with an additional operation consistent with your consistency requirements.
- **`SQLException`**: JDBC/SQL execution error, such as constraint violation or connection loss; handle, roll back when necessary, and log in a controlled manner.

A strict version mechanism can be used for both full updates and partial updates. This is a straightforward way to enforce a policy of **detecting updates based on stale data**. If you want concurrent edits to independent fields to proceed without conflict, you must design a specific conflict-resolution mechanism; do not drop optimistic locking without evaluating business requirements.

## 5. Common Design Mistakes

### 5.1. Treating "Omitted" as `NULL`

A JSON decoder or DTO may produce `null` for both an omitted field and a field sent as `null`. Without tracking **whether the field was present**, a partial-update application can accidentally erase data.

**Solution:** use a structure that carries presence information (e.g., `Map.containsKey()`, `JsonNode.has()`, or `PatchField<T>`) and define clear rules for clearing values. Do not use expressions like `COALESCE(?, phone)` if business rules require clearing `phone`, because `NULL` would then be interpreted as "keep unchanged."

### 5.2. Accepting Arbitrary Column Names from External Requests

Wrong:

```java
String sql = "UPDATE customers SET " + clientField + " = ? WHERE id = ?";
```

If `clientField` comes directly from the user, the statement risks SQL injection or unauthorized modification of protected fields.

**Solution:** translate API field names to column names from a fixed **allowlist**; only concatenate column names approved by the application. `PreparedStatement` protects **parameter values**, not arbitrary table/column names.

### 5.3. Forgetting `WHERE` or Failing to Check the Updated Row Count

```sql
-- Dangerous: could modify every customer.
UPDATE customers SET email = ?;
```

Always constrain the target record with the primary key or appropriate business conditions. In particular, when using optimistic locking, **do not treat running the statement without throwing an exception as a successful update**; check the row count from `executeUpdate()`.

### 5.4. Using an Incomplete Object for a Full Update

If a form submits only `email`, yet the server populates a full replacement DTO and defaults `phone = null`, a full update will erase the phone number. Verify **complete input** for all fields in the replacement scope, and distinguish valid `null` from missing required attributes.

At the same time, do not take sensitive or system-managed values (such as `id`, `version`, `created_at`) from the payload and blindly overwrite them through mass assignment.

### 5.5. Assuming Partial Updates Are Always Faster and Hold Fewer Locks

Partial updates often reduce the number of transmitted values and clarify which columns change, yet many databases still process updates at the **row level**, write logs, and fire triggers. Dynamic SQL also creates many statement shapes, affecting `PreparedStatement` reuse, execution plans, and batching.

**Solution:** choose the update style based on semantics and consistency requirements first; when optimization is needed, measure on your actual DBMS. For frequent partial operations on a fixed set of columns (e.g., status updates only), static SQL keeps code clearer and easier to batch.

## 6. Choosing an Update Style by Scenario

| Scenario | Suitable Approach | Reason |
| --- | --- | --- |
| Saving a profile edit form containing all replaceable fields | Full | Contract requires a complete representation, easy to validate |
| User only changes email | Partial | Avoids rewriting unrelated name and phone fields |
| Clearing phone number | Partial with `phone = NULL` | Must express an explicit clear operation, distinct from omitted fields |
| Syncing records from an authoritative source with full data | Full, with version/write-permission checks | Goal is replacing the entire managed attribute set |
| High-frequency, single-purpose status update | Partial with static SQL | Clear statement, few parameters, convenient to reuse |
| Multiple users editing the same customer | Both, with concurrency control | Partial updates do not automatically resolve all conflicts |

Within a **transaction**, multiple update statements may need to succeed or fail together. In that case, the caller manages `Connection.setAutoCommit(false)`, `commit()`, and `rollback()`. Do not open new connections inside each repository method if they must participate in the same transaction.

## 7. Scenario-Based Self-Check

**Scenario A.** The database stores `phone = "0901234567"`. A partial payload contains only `{"email":"new@example.com"}`. After a successful update, what is `phone`?

**Answer:** still `"0901234567"`, because `phone` is not in `SET`.

**Scenario B.** A partial payload contains `{"phone":null}`. The `phone` column allows `NULL`. How should it be handled?

**Answer:** if the API defines `null` as a clear operation, include `phone` in `SET` and pass `SQL NULL` using `setNull(..., Types.VARCHAR)`. Do not automatically skip the field just because its value is `null`.

**Scenario C.** A statement with `WHERE id = 42 AND version = 7` returns `0` rows. Can you conclude with certainty that customer `42` does not exist?

**Answer:** no. The customer may still exist while `version` has changed; handle the conflict case or perform additional verification.

**Scenario D.** Two requests both update `email` without using `version`. Does a partial update guarantee no lost changes?

**Answer:** no. If both update the same column, the later write can still overwrite the earlier value.

## Takeaway

- **Full update** replaces all **updatable fields**; it requires complete input and precautions against rewriting stale data copies.
- **Partial update** modifies only specified fields; it must clearly distinguish **omitting a field** from **sending `null`**.
- With **JDBC**, both use `UPDATE` and `PreparedStatement`; only **values** are bound via `?` placeholders, while dynamic column names must come from an allowlist.
- Filter by primary key in `WHERE`, inspect `executeUpdate()`, and consider **optimistic locking** via `version` to protect integrity during concurrent updates.
