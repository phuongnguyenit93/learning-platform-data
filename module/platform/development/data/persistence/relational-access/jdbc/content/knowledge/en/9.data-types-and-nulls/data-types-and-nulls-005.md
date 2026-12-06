# Distinguishing Passing NULL from Omitting a Column to Use the Table Default in JDBC

## 1. Three easily confused meanings: NULL, DEFAULT, and omitting a column

In the **Data Types and NULLs** chapter, a key question when writing data is: if a Java application has no value for a field, will the database store `NULL` or fill in a default value automatically?

**JDBC (Java Database Connectivity)** is the API that enables Java to access relational databases. With JDBC, `PreparedStatement` allows binding SQL values, including `NULL`, but **a `NULL` value and instructing the database to use `DEFAULT` have two different meanings**.

Suppose the `support_ticket` table has a column `status VARCHAR(20) NOT NULL DEFAULT 'OPEN'`. When creating a ticket:

- If you **omit the `status` column from the `INSERT` column list**, the database uses the default `'OPEN'`.
- If you **pass SQL `NULL` for `status`**, the DBMS typically throws a `NOT NULL` constraint error; it **does not automatically replace `NULL` with `'OPEN'`** under standard SQL semantics.
- If you **pass the string `'CLOSED'`**, the database stores `'CLOSED'` if other constraints allow.

| Application intent | SQL statement | Typical result |
| --- | --- | --- |
| “Do not specify status, use the default value” | `INSERT ... (id, title) VALUES (?, ?)` | `status = 'OPEN'` |
| “Status is explicitly declared as having no value” | `INSERT ... (id, title, status) VALUES (?, ?, ?)`, marker 3 is SQL `NULL` | **`NOT NULL` error** |
| “Set a specific status” | `INSERT ... (id, title, status) VALUES (?, ?, ?)` with `'CLOSED'` | `status = 'CLOSED'` |

This difference lies in **SQL statement semantics**, not an automatic JDBC driver flag. You must choose **which columns appear in the statement** before binding parameters.

## 2. Example table: two columns with DEFAULT and different constraints

Consider a customer support ticket table:

~~~sql
CREATE TABLE support_ticket (
    id         BIGINT PRIMARY KEY,
    title      VARCHAR(200) NOT NULL,
    status     VARCHAR(20) NOT NULL DEFAULT 'OPEN',
    note       VARCHAR(500) DEFAULT 'No notes yet',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

This is common SQL syntax; the example assumes the DBMS supports `DEFAULT` for strings and `CURRENT_TIMESTAMP`. Rules for data types, default expressions, and auto-generated columns may vary between DBMSs.

- `id`: primary key, supplied by the application in the examples; no default.
- `title`: required, no default; omitting the column or setting `NULL` is invalid under this declaration.
- `status`: has default `'OPEN'` but **does not allow `NULL`**.
- `note`: has default `'No notes yet'` and **allows `NULL`** because there is no `NOT NULL` constraint.
- `created_at`: defaults to the time determined by the database when applying the `CURRENT_TIMESTAMP` expression.

With this table, the two SQL statements below **produce different results**, even though the Java side says “no note content” in both cases:

~~~sql
-- Case A: omit the note column entirely.
INSERT INTO support_ticket (id, title)
VALUES (101, 'Cannot log in');

-- Case B: explicitly specify SQL NULL.
INSERT INTO support_ticket (id, title, note)
VALUES (102, 'Not receiving emails', NULL);
~~~

When reading back:

~~~sql
SELECT id, status, note
FROM support_ticket
WHERE id IN (101, 102)
ORDER BY id;
~~~

| `id` | `status` | `note` |
| --- | --- | --- |
| 101 | `OPEN` | `No notes yet` |
| 102 | `OPEN` | SQL `NULL` |

**Reason:** in row 101, the database applies the default for the `note` column because it does not appear in the `INSERT`. In row 102, the statement explicitly specifies `note = NULL`, so the default value is not used under standard SQL semantics.

## 3. In JDBC, `setNull()` means passing a real NULL

The `PreparedStatement.setNull(parameterIndex, sqlType)` method sends a **SQL `NULL` value** to the specified parameter marker. Example:

~~~java
String sql = """
        INSERT INTO support_ticket (id, title, note)
        VALUES (?, ?, ?)
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 102L);
    ps.setString(2, "Not receiving emails");
    ps.setNull(3, java.sql.Types.VARCHAR);
    ps.executeUpdate();
}
~~~

JDBC parameter positions start at **1**. Here, `setNull(3, Types.VARCHAR)` instructs the third marker to receive SQL `NULL` with a corresponding `VARCHAR` type. If `note` allows `NULL`, the record is saved with `note = NULL`, even though the column has `DEFAULT`.

Distinguish the following cases:

| Java/JDBC code | Meaning |
| --- | --- |
| `ps.setNull(3, Types.VARCHAR)` | Binds SQL `NULL` for marker 3. |
| `ps.setString(3, null)` | Many drivers treat this as SQL `NULL`, but `setNull` or typed `setObject` is a clearer choice. |
| `ps.setObject(3, null, Types.VARCHAR)` | Requests binding `NULL` with the specified SQL type; conversion support depends on the driver. |
| `ps.setString(3, "NULL")` | Binds the **character string** `NULL`; not SQL `NULL`. |
| Not calling the 3rd setter in a statement with three markers | Parameter 3 is unbound; typically causes `SQLException` at execution, **not** a request to use `DEFAULT`. |

For special types or columns where the marker type cannot be inferred, some drivers require `setNull(index, sqlType, typeName)` or an explicit cast in SQL. Converting Java `null` to SQL `NULL` must follow the JDBC and driver contracts.

**Do not try to pass `null` by skipping a setter.** Omitting a **column from the `INSERT` statement** and skipping a `setXxx` call for an **existing marker** are two completely different actions.

## 4. To use DEFAULT: omit the column from INSERT or use the SQL DEFAULT keyword

### 4.1. Omit the column from the column list

This is the most straightforward way to request the default value:

~~~sql
INSERT INTO support_ticket (id, title)
VALUES (?, ?);
~~~

Because `status`, `note`, and `created_at` are not listed, the database applies the declared default value for each column. If a column has no `DEFAULT`, the result depends on nullability, auto-generated column behavior, and DBMS constraints.

Corresponding JDBC:

~~~java
String sql = "INSERT INTO support_ticket (id, title) VALUES (?, ?)";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 101L);
    ps.setString(2, "Cannot log in");
    ps.executeUpdate();
}
~~~

**There are only two markers here, so only parameters 1 and 2 need to be bound.** The application does not pass a third parameter “representing DEFAULT”.

### 4.2. Use the `DEFAULT` keyword if supported by the DBMS

Many DBMSs, including PostgreSQL, support specifying `DEFAULT` directly inside the `VALUES` expression:

~~~sql
-- Illustrates syntax supported by PostgreSQL.
INSERT INTO support_ticket (id, title, note)
VALUES (?, ?, DEFAULT);
~~~

In this statement, `DEFAULT` is **SQL syntax**, not a value passed via `PreparedStatement`. The only two markers belong to `id` and `title`.

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO support_ticket (id, title, note) VALUES (?, ?, DEFAULT)")) {
    ps.setLong(1, 103L);
    ps.setString(2, "New support request");
    ps.executeUpdate();
}
~~~

You cannot replace the `DEFAULT` part of the SQL statement with a marker and bind the string `"DEFAULT"`:

~~~sql
-- Does NOT mean "use default":
INSERT INTO support_ticket (id, title, note) VALUES (?, ?, ?)
~~~

~~~java
ps.setString(3, "DEFAULT"); // Stores the string "DEFAULT" in note, if valid.
~~~

A `?` marker represents a **SQL value**; it cannot turn into the `DEFAULT` keyword, a column name, or an arbitrary SQL syntax fragment.

### 4.3. Omit all columns when the table allows it

Some DBMSs allow `INSERT INTO support_ticket DEFAULT VALUES` to request default values for all columns. **The example table above is not suitable** because `id` and `title` are required and have no defaults. Syntax for inserting an all-defaults row also varies across DBMSs, so only use it when the schema and DBMS genuinely support it.

## 5. Complete Java example: three intents for creating a note

The three methods below all insert into the `support_ticket` table, but express three data intents:

1. **Omit the note** so the database uses `DEFAULT`.
2. **Set the note to a real SQL `NULL`**.
3. **Set the note to a specific value**.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

public final class TicketDao {
    private final DataSource dataSource;

    public TicketDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insertUsingDefaults(long id, String title)
            throws SQLException {
        String sql = """
                INSERT INTO support_ticket (id, title)
                VALUES (?, ?)
                """;

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setString(2, title);
            ps.executeUpdate();
        }
    }

    public void insertWithExplicitNullNote(long id, String title)
            throws SQLException {
        String sql = """
                INSERT INTO support_ticket (id, title, note)
                VALUES (?, ?, ?)
                """;

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setString(2, title);
            ps.setNull(3, Types.VARCHAR); // NULL, not DEFAULT.
            ps.executeUpdate();
        }
    }

    public void insertWithNote(long id, String title, String note)
            throws SQLException {
        if (note == null) {
            throw new IllegalArgumentException(
                    "Use insertWithExplicitNullNote when writing NULL");
        }

        String sql = """
                INSERT INTO support_ticket (id, title, note)
                VALUES (?, ?, ?)
                """;

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setString(2, title);
            ps.setString(3, note);
            ps.executeUpdate();
        }
    }
}
~~~

The example uses Java 17 or later for text blocks `"""` and assumes `DataSource` is configured. The IDs below do not yet exist in the table:

~~~java
TicketDao dao = new TicketDao(dataSource);
dao.insertUsingDefaults(101L, "Cannot log in");
dao.insertWithExplicitNullNote(102L, "Not receiving emails");
dao.insertWithNote(103L, "Data not synced", "Check at 14:00");
~~~

The expected results in the `note` column are **`'No notes yet'`**, **SQL `NULL`**, and **`'Check at 14:00'`**, respectively. All three statements omit the `status` column, so it takes the default `'OPEN'`.

`try-with-resources` ensures `PreparedStatement` and `Connection` are closed when each method finishes. In a business operation consisting of multiple SQL statements that must commit or roll back together, the service layer should manage a shared `Connection` and pass it into the DAO, rather than letting each DAO method open its own transaction.

## 6. When receiving data from an API: distinguish three states

An optional field in a record-creation request can carry **three business meanings**:

| Input state | Meaning | Appropriate SQL |
| --- | --- | --- |
| `note` field omitted | “Let the DB use the default value” | `INSERT` **omits column `note`** |
| `note: null` sent | “Store SQL NULL” | `INSERT` includes `note = ?`, `setNull` |
| `note: "Call back"` sent | “Store the exact provided string” | `INSERT` includes `note = ?`, `setString` |

Example of three JSON payloads, solely to illustrate meaning:

~~~json
{"id":201,"title":"Cannot access application"}
{"id":202,"title":"Cannot access application","note":null}
{"id":203,"title":"Cannot access application","note":"Call back"}
~~~

A Java model containing only `String note` cannot distinguish “`note` field missing” from “field present with `null` value” if the request-handling layer has already discarded that information. Likewise, a plain `Optional<String>` represents the presence or absence of a non-`null` value and does not naturally capture all three states above.

When an API contract requires all three states, retain whether *the field appeared* (for example `boolean noteProvided` and `String note`) or use a dedicated result type:

~~~java
// Java 17+ model to keep the three request intents explicit.
sealed interface NoteInput
        permits UseDefaultNote, ExplicitNullNote, NoteValue {}

record UseDefaultNote() implements NoteInput {}
record ExplicitNullNote() implements NoteInput {}
record NoteValue(String value) implements NoteInput {}
~~~

The JSON deserialization layer is responsible for mapping *missing field → UseDefaultNote*, *present null → ExplicitNullNote*, *present string → NoteValue*. The service can then select one of the three DAO methods in section 5, or a persistence method designed to accept this three-state type.

A pragmatic implementation approach is preparing **fixed SQL templates per case**, such as two `INSERT` patterns (with/without `note`); when `note` is included, bind `NULL` or the string based on the actual value. If there are many optional columns, dynamic SQL can be built from a **developer-approved allowlist of column names**—never interpolate arbitrary client-supplied column names.

## 7. With UPDATE, omitting a column does not mean applying DEFAULT

**The semantics of `INSERT` and `UPDATE` differ.** In `INSERT`, omitting a column usually causes the DBMS to apply that column's default value. In `UPDATE`, **not mentioning a column** means **keeping the column's existing value**.

Suppose ticket 101 currently has `note = 'Called customer'`:

~~~sql
-- Only changes status. Note keeps its existing value.
UPDATE support_ticket
SET status = 'CLOSED'
WHERE id = 101;
~~~

If you want to clear the note to SQL `NULL`:

~~~sql
UPDATE support_ticket
SET note = NULL
WHERE id = 101;
~~~

If you want to reset the note to the table's declared default, some DBMSs (such as PostgreSQL) allow:

~~~sql
-- Syntax must be verified on the specific DBMS.
UPDATE support_ticket
SET note = DEFAULT
WHERE id = 101;
~~~

`UPDATE ... SET note = DEFAULT` is not equivalent to **omitting** `note` from the updated column list. It requests applying the table's current default expression, if supported by the DBMS.

### How does PATCH differ from PUT in APIs?

There is no mandatory rule from JDBC regarding HTTP endpoint behavior. However, for a partial-update API, a generally sensible choice is:

- **Omitted field:** keep current value; do not include the column in `SET`.
- **Field present with `null`:** update to SQL `NULL` if schema allows.
- **Request to restore default:** use an explicit API action and SQL `DEFAULT` if supported by the DBMS.

Do not automatically apply the table default just because a field was omitted in `UPDATE`. That would overwrite previous data.

## 8. How does DEFAULT interact with NOT NULL and data types?

### 8.1. A column with DEFAULT can still reject NULL

With `status VARCHAR(20) NOT NULL DEFAULT 'OPEN'`:

~~~sql
-- Valid: omit status to receive 'OPEN'.
INSERT INTO support_ticket (id, title)
VALUES (301, 'New request');

-- Invalid under standard semantics: NULL violates NOT NULL.
INSERT INTO support_ticket (id, title, status)
VALUES (302, 'Another request', NULL);
~~~

**`DEFAULT` does not automatically make a column nullable.** `NOT NULL` controls permitted values; `DEFAULT` only specifies the value used when SQL requests a default.

### 8.2. What happens when omitting a column without DEFAULT?

Typical cases:

| Column declaration | `INSERT` omitting column | `INSERT` binding SQL NULL |
| --- | --- | --- |
| `note VARCHAR(500) DEFAULT 'No notes yet'` | Uses default string | Stores `NULL` |
| `note VARCHAR(500)` | Usually uses `NULL` when there is no default and column is nullable | Stores `NULL` |
| `status VARCHAR(20) NOT NULL DEFAULT 'OPEN'` | Uses `'OPEN'` | `NOT NULL` error |
| `title VARCHAR(200) NOT NULL` | Error for missing valid value | `NOT NULL` error |
| Identity/generated column | DBMS may auto-generate per its own rules | Depends on column kind and DBMS |

Some DBMSs have special SQL modes, triggers, auto-generated columns, or **DEFAULT ON NULL** mechanisms. Such extensions may deviate from standard behavior; check the exact DBMS contract when using them. In standard SQL and portable JDBC design, treat **explicitly passed `NULL`** and **default via column omission** as two separate operations.

### 8.3. Which rows are affected by changing DEFAULT?

Suppose an administrator later changes `note`'s default from `'No notes yet'` to `'Not updated yet'`. **Subsequent** `INSERT`s that omit the column will use the new default. Changing a default normally **does not retroactively update existing rows**; old records retain their previously stored values. Consider a separate data migration if business rules require updating existing records.

## 9. Caution when reading results and testing

When reading `support_ticket.note` with JDBC:

~~~java
String sql = "SELECT status, note, created_at "
           + "FROM support_ticket WHERE id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 102L);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            String status = rs.getString("status");
            String note = rs.getString("note"); // SQL NULL -> Java null.
            java.sql.Timestamp created =
                    rs.getTimestamp("created_at");

            System.out.println("status=" + status);
            System.out.println("note=" + note);
            System.out.println("created=" + created);
        }
    }
}
~~~

Verify the actual stored value after the DB executes `INSERT`. `PreparedStatement` **does not automatically return default values** for columns omitted from the statement. To retrieve DB-generated values, you can `SELECT` again, or use `RETURNING`/generated-keys mechanisms appropriate to the driver and DBMS.

In particular, **do not assume** Java `null` and SQL `NULL` match in an equality query using `=`:

~~~sql
-- Does not properly find rows where note is NULL:
SELECT id FROM support_ticket WHERE note = NULL;

-- Correct:
SELECT id FROM support_ticket WHERE note IS NULL;
~~~

If you use `WHERE note = ?` and bind a SQL `NULL` parameter, the equality expression also is not equivalent to `IS NULL` under SQL three-valued logic. When filtering for `NULL`, choose a SQL statement with explicit `IS NULL`.

## 10. Common design mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Column has DEFAULT but still stores NULL | `INSERT` listed the column and bound `NULL` | Omit the column from `INSERT` or use `DEFAULT` per DBMS syntax. |
| `NOT NULL DEFAULT ...` column errors on write | Explicit SQL `NULL` was sent | Pass a concrete value or request the default via SQL. |
| Missing parameter error at `executeUpdate()` | `?` marker present but setter skipped because Java value was `null` | Use `setNull` or build a SQL statement that actually omits the column. |
| Literal string `"DEFAULT"` appears in data | String `"DEFAULT"` was bound to `?` | Use the SQL `DEFAULT` keyword when supported by the DB. |
| Omitted `note` in UPDATE expecting default value | Omitting a column in UPDATE keeps the old value | Specify `SET note = DEFAULT` if supported by the DBMS. |
| API fails to distinguish missing field from null | DTO only has `String note` | Track field presence or use a three-state type. |
| `created_at` timestamp off from expectations | DB uses DBMS clock/session time zone | Verify `CURRENT_TIMESTAMP` rules and time zones. |
| Dynamic SQL vulnerable to injection | Concatenating client-supplied column names | Use an allowlist of column names; bind values with `PreparedStatement`. |
| `getString("note") == null` interpreted as default | SQL `NULL` and default string differ | Check actual stored value and clarify null/default rules. |

If an ORM library or framework supports *dynamic insert* (including only non-null columns in `INSERT`), verify its exact column-omission behavior. Some ORMs by default **still emit a NULL parameter** for missing properties, or have a specific mechanism to trigger database defaults. Do not infer ORM behavior solely from field names in a DTO.

## 11. Practice exercises

### Exercise 1 — Predict values

Given the `support_ticket` table declared in section 2. After these three statements:

~~~sql
INSERT INTO support_ticket (id, title)
VALUES (401, 'A');

INSERT INTO support_ticket (id, title, note)
VALUES (402, 'B', NULL);

INSERT INTO support_ticket (id, title, note)
VALUES (403, 'C', 'Verified');
~~~

Determine `status` and `note` for each row. Answers in order: all three have `status = 'OPEN'`; `note` is `'No notes yet'`, SQL `NULL`, and `'Verified'`.

### Exercise 2 — Find the bug in Java

~~~java
String sql = "INSERT INTO support_ticket(id, title, note) VALUES (?, ?, ?)";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 404L);
    ps.setString(2, "D");
    // Intentionally skipped marker 3 thinking the database will use DEFAULT.
    ps.executeUpdate();
}
~~~

**Explanation:** the statement still has three markers, and marker 3 is unbound. You must **omit the `note` column from SQL** if you want `DEFAULT`, or call `ps.setNull(3, Types.VARCHAR)` if you want to store SQL `NULL`.

### Exercise 3 — UPDATE with three intents

Ticket 101 currently has `note = 'Old note'`. Write SQL for three requests: keep the note unchanged, clear the note, and reset the note to its default. Answers:

~~~sql
UPDATE support_ticket SET status = 'CLOSED' WHERE id = 101;
UPDATE support_ticket SET note = NULL WHERE id = 101;
-- The last statement requires DBMS support for SET ... = DEFAULT syntax:
UPDATE support_ticket SET note = DEFAULT WHERE id = 101;
~~~

### Exercise 4 — Three-state API

For a create-ticket request, distinguish:

1. No `note` field: call `insertUsingDefaults()`.
2. `note` field present with value `null`: call `insertWithExplicitNullNote()`.
3. `note` field is a string: call `insertWithNote()`.

Try reading all three rows back using `ResultSet.getString("note")` to confirm the difference.

## 12. Checklist before writing data

- Identify the business intent: **use DEFAULT**, **store NULL**, **store a specific value**, or **keep existing value**.
- For `INSERT`, use an exact column list; **omit the column** if you want the DBMS to apply the default.
- If SQL `NULL` must be stored, use `setNull(index, Types.XXX)` or an appropriately typed `NULL` binding.
- Do not leave `?` markers unbound; do not bind the string `"DEFAULT"` expecting it to act as a SQL keyword.
- Verify `DEFAULT`, `NOT NULL`, column types, triggers, and DBMS-specific rules.
- For `UPDATE`, **omitting a column preserves it**; resetting to default requires a specific expression if supported by the DBMS.
- If the API distinguishes omitted field, `null`, and value, preserve all three states in the DTO.
- Read back data or use an appropriate DBMS mechanism to verify DB-generated values, especially timestamps and generated columns.

**Key takeaway:** `PreparedStatement.setNull()` **passes an explicit SQL NULL**; to use `DEFAULT` on `INSERT`, **omit the column from the statement** or specify the SQL `DEFAULT` keyword when supported by the DBMS. On `UPDATE`, omitting a column **keeps the current value**. Separating these intents ensures Java APIs, SQL statements, and data constraints in JDBC accurately reflect business rules.
