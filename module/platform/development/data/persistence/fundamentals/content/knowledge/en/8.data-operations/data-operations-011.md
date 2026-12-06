# Distinguishing Omitted Data from Explicit Null Requests

A user edits a customer's display name. The API receives JSON containing only `displayName`, yet after saving, the existing phone number turns into `NULL`. The bug occurred because the Java DTO had `phoneNumber == null` when the field was *omitted*, and the mapper treated that as a delete instruction. Conversely, when a user **explicitly clears the phone number**, a SQL query using `COALESCE` preserves the old number instead.

Both opposite bugs stem from a single confusion: **providing no change instruction differs from instructing to set a value to null**.

This lesson belongs to the **Data Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module teaches durable data persistence in Java applications—from model and schema selection, queries/indexes, to transactions, isolation, concurrency control, persistence boundaries, connection errors, schema evolution, security, backups, and performance. Within that scope, this lesson focuses on preserving update intent across HTTP/JSON, DTOs, domain logic, JDBC/ORM, and the database.

After this lesson, you can:

- Distinguish an **omitted field**, a **field explicitly set to `null`**, and a **field with a concrete value**.
- Choose proper semantics for `POST`, `PUT`, `PATCH`, JSON Merge Patch, and JSON Patch.
- Map JSON into tri-state Java types without losing whether a field was supplied.
- Update only the requested columns while protecting nullability, transactions, versions, and authorization.
- Design tests that catch accidental data erasure or ignored valid clear requests.

## 1. Three input states represent three distinct intents

Consider an existing customer:

```json
{
  "customerId": "C-101",
  "displayName": "Minh An",
  "phoneNumber": "0901234567",
  "marketingOptIn": true
}
```

Under a partial-update contract, three requests mean three different things:

| Request | `phoneNumber` state | Meaning |
| --- | --- | --- |
| `{"displayName":"Minh An Group"}` | **OMITTED** | Do not change phone number |
| `{"phoneNumber":null}` | **SET_NULL** | Request clearing phone number, if permitted |
| `{"phoneNumber":"0987654321"}` | **SET_VALUE** | Change phone number to new value |

An update command model can be written as:

```text
FieldChange<T>
  OMITTED        : do not update this field
  SET_NULL       : explicitly clear the value
  SET_VALUE(x)   : explicitly assign value x
```

These are **three states of an update instruction**, not three SQL column values. In the database, a column holds a value or `NULL`; `omitted` is metadata preserved while executing the command, never turned into a stored default value.

### Omitted differs from empty string, false, and zero

| Input | Field present? | Possible meaning |
| --- | --- | --- |
| Missing `phoneNumber` | No | Keep unchanged |
| `"phoneNumber":null` | Yes | Clear or reject |
| `"phoneNumber":""` | Yes | Set empty string; do not assume clear by default |
| `"marketingOptIn":false` | Yes | Set to `false` |
| `"quantity":0` | Yes | Set to `0`, if business rules allow |
| `"tags":[]` | Yes | May replace tag list with empty list |
| `"tags":null` | Yes | Carries explicit null semantics per contract |

Never use truthiness (`if (value)`) to test whether a field was sent: `false`, `0`, and `""` would all be skipped. In Java, `value != null` likewise fails to separate JSON omitted from JSON explicit `null` once a DTO discards member presence.

### JSON null, Java null, and SQL NULL

- **JSON `null`:** an explicitly transmitted JSON value.
- **Java `null`:** an absent reference in a Java object, which might originate from either omitted or explicit null.
- **SQL `NULL`:** missing value under SQL three-valued logic. Compare with `IS NULL`, never `= NULL`.
- **String `"null"`:** four text characters, neither JSON null nor SQL NULL.

In PostgreSQL `JSONB` columns specifically, JSON null (`'null'::jsonb`) differs from SQL NULL (`NULL::jsonb`). Updating one JSON member versus setting the entire SQL column to NULL are different operations.

## 2. Contracts must specify per-field policies

Suppose `PATCH /customers/{customerId}` defines this policy:

| Field | Omitted | Explicit null | Concrete value |
| --- | --- | --- | --- |
| `displayName` | Keep unchanged | Reject (name required) | Non-blank string, validated |
| `phoneNumber` | Keep unchanged | Clear phone number | New number per validation |
| `marketingOptIn` | Keep unchanged | Reject (non-null boolean) | Accepts both `true` and `false` |
| `customerId` | Immutable | Immutable | Immutable |
| `tenantId` | Derived from auth context | Immutable | Immutable |
| `version` | Handled via concurrency guard | Not directly editable | Server-managed |

**A nullable DB column does not mean every caller may clear it.** Clearing may depend on profile status, user permissions, or verification rules. Conversely, a `NOT NULL` column does not replace clear domain/API validation messages.

A contract may reject `{"phoneNumber":""}` or accept empty strings, **but must never silently equate empty string with omitted/null** unless explicitly documented.

## 3. POST, PUT, and PATCH do not share the same semantics

| Operation | Typical handling of omitted fields | On explicit null |
| --- | --- | --- |
| **POST create** | May take default, or fail if required | Store NULL or fail per schema/domain |
| **PUT replace representation** | Follows replacement contract; missing field may fail or be removed from new state | Can be part of the replacement representation |
| **PATCH partial** | Usually preserves unmentioned attributes | Clear, set null, or fail per patch format/contract |
| **JSON Merge Patch** | Preserves omitted JSON members | Removes JSON member per RFC 7396 |
| **JSON Patch** | Executes only listed operations | `replace` with `null` differs from `remove` |

`PATCH` does not automatically imply a JSON object with "null means delete." **Media type and API contract** define how a patch applies. Missing fields in `POST` and `PUT` also do not carry the same semantics as missing fields in `PATCH`.

### DB defaults: omitted column vs. explicit SQL NULL

```sql
CREATE TABLE notification_preference (
    id UUID PRIMARY KEY,
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE
);

-- INSERT omitting column: uses DEFAULT FALSE.
INSERT INTO notification_preference (id)
VALUES ('00000000-0000-0000-0000-000000000001');

-- INSERT passing explicit NULL: violates NOT NULL.
INSERT INTO notification_preference (id, marketing_opt_in)
VALUES ('00000000-0000-0000-0000-000000000002', NULL);
```

On `UPDATE`, columns omitted from `SET` remain unchanged (aside from mechanisms like triggers). Passing `= NULL` does not trigger column defaults; resetting to default requires an explicit **operation** such as `SET column = DEFAULT` where supported by the engine.

## 4. Jackson: preserving whether a member appeared

In JSON, an object can omit a key or include it with `null`. Yet a simple DTO fails to preserve all three intents:

```java
record CustomerPatchDto(
        String displayName,
        String phoneNumber,
        Boolean marketingOptIn
) {}
```

Under typical deserialization settings, `{}` and `{"phoneNumber":null}` both yield `phoneNumber() == null`. A primitive `boolean` may even default to `false`, turning an omitted field into an active value.

Reading Jackson `JsonNode` at the request boundary preserves presence:

```java
import com.fasterxml.jackson.databind.JsonNode;

static void inspect(JsonNode root) {
    if (!root.isObject() || !root.has("phoneNumber")) {
        System.out.println("phoneNumber omitted");
        return;
    }
    JsonNode value = root.get("phoneNumber");
    if (value.isNull()) {
        System.out.println("explicit null");
    } else if (value.isTextual()) {
        System.out.println("text: " + value.textValue());
    } else {
        throw new IllegalArgumentException("Expected text or null");
    }
}
```

In Jackson:

- `has("phoneNumber")` returns `true` even when the member's value is JSON `null`.
- `get("phoneNumber")` returns Java `null` if omitted, and `NullNode` if JSON contains `null`.
- `hasNonNull("phoneNumber")` returns `false` for **both omitted and explicit null**, so it cannot distinguish them alone.
- If using `path(...)`, check `isMissingNode()`.

With `Map<String, Object>`, `containsKey(...)` preserves key presence, though strict type validation is needed before passing values to the domain.

### Parser configuration is also part of the contract

JSON can contain duplicate keys:

```json
{"phoneNumber":"0901234567","phoneNumber":null}
```

Depending on parser configuration, the second key may overwrite the first or reject the document. For sensitive APIs, enforce a consistent policy and test across serialization components. Also cap payload size, JSON depth, element counts, strict types, and automatic coercions like empty-string-to-null.

## 5. Tri-state modeling in Java

A dedicated type expresses intent better than a nullable `String`. Java 17 example:

```java
import java.util.Objects;

enum ChangeKind { OMITTED, SET_VALUE, SET_NULL }

record FieldChange<T>(ChangeKind kind, T value) {
    FieldChange {
        Objects.requireNonNull(kind, "kind");
        if (kind == ChangeKind.SET_VALUE && value == null) {
            throw new IllegalArgumentException("SET_VALUE needs a value");
        }
        if (kind != ChangeKind.SET_VALUE && value != null) {
            throw new IllegalArgumentException("Only SET_VALUE can have a value");
        }
    }

    static <T> FieldChange<T> omitted() {
        return new FieldChange<>(ChangeKind.OMITTED, null);
    }

    static <T> FieldChange<T> clear() {
        return new FieldChange<>(ChangeKind.SET_NULL, null);
    }

    static <T> FieldChange<T> set(T value) {
        return new FieldChange<>(ChangeKind.SET_VALUE, value);
    }

    boolean supplied() {
        return kind != ChangeKind.OMITTED;
    }
}

record CustomerPatch(
        FieldChange<String> displayName,
        FieldChange<String> phoneNumber,
        FieldChange<Boolean> marketingOptIn
) {
    CustomerPatch {
        Objects.requireNonNull(displayName);
        Objects.requireNonNull(phoneNumber);
        Objects.requireNonNull(marketingOptIn);
    }

    boolean isEmpty() {
        return !displayName.supplied()
                && !phoneNumber.supplied()
                && !marketingOptIn.supplied();
    }
}
```

`SET_VALUE(false)` is still a supplied operation. Likewise, `SET_VALUE("")` does not become omitted. The domain layer may reject empty strings per business rules, **yet should not rewrite history about whether the field was supplied**.

Plain `Optional<T>` only models presence/absence of a value; if both omitted and explicit null map to `Optional.empty()`, presence information is lost. Wrapper libraries or Jackson annotations **can** help, provided you verify real serializer/deserializer behavior; type names or `@JsonInclude(NON_NULL)` alone do not prove input tri-state semantics are preserved.

## 6. Parsing JsonNode into a typed update command

The API layer should convert raw JSON into `CustomerPatch` early, letting the domain enforce business rules. This example uses an allowlist to reject fields that cannot be edited via the endpoint.

```java
import com.fasterxml.jackson.databind.JsonNode;
import java.util.Iterator;
import java.util.Set;

final class CustomerPatchParser {
    private static final Set<String> ALLOWED =
            Set.of("displayName", "phoneNumber", "marketingOptIn");

    static CustomerPatch parse(JsonNode root) {
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Expected a JSON object");
        }

        Iterator<String> names = root.fieldNames();
        while (names.hasNext()) {
            String name = names.next();
            if (!ALLOWED.contains(name)) {
                throw new IllegalArgumentException("Unknown field: " + name);
            }
        }

        FieldChange<String> displayName =
                textField(root, "displayName", false);
        FieldChange<String> phoneNumber =
                textField(root, "phoneNumber", true);
        FieldChange<Boolean> marketing =
                booleanField(root, "marketingOptIn");

        if (displayName.kind() == ChangeKind.SET_VALUE
                && displayName.value().isBlank()) {
            throw new IllegalArgumentException("Name cannot be blank");
        }

        CustomerPatch patch =
                new CustomerPatch(displayName, phoneNumber, marketing);
        if (patch.isEmpty()) {
            throw new IllegalArgumentException("Empty patch");
        }
        return patch;
    }

    private static FieldChange<String> textField(
            JsonNode object, String field, boolean nullable
    ) {
        if (!object.has(field)) {
            return FieldChange.omitted();
        }
        JsonNode value = object.get(field);
        if (value.isNull()) {
            if (!nullable) {
                throw new IllegalArgumentException(field + " cannot be null");
            }
            return FieldChange.clear();
        }
        if (!value.isTextual()) {
            throw new IllegalArgumentException(field + " must be text");
        }
        return FieldChange.set(value.textValue());
    }

    private static FieldChange<Boolean> booleanField(
            JsonNode object, String field
    ) {
        if (!object.has(field)) {
            return FieldChange.omitted();
        }
        JsonNode value = object.get(field);
        if (!value.isBoolean()) {
            throw new IllegalArgumentException(field + " must be boolean");
        }
        return FieldChange.set(value.booleanValue());
    }
}
```

In this example:

- `{"displayName":null}` is rejected; `{"displayName":""}` is also rejected, for **a different rule**.
- `{"phoneNumber":null}` becomes `SET_NULL`; `{"phoneNumber":""}` becomes `SET_VALUE("")` and must be handled by the domain under phone policy.
- `{"marketingOptIn":false}` cleanly becomes `SET_VALUE(false)`.
- `customerId`, `tenantId`, or `isAdmin` in JSON are outside the allowlist and rejected.

This omits phone normalization, length limits, and edit permissions. Add those checks rather than stuffing all validation into the deserializer and skipping the domain layer.

## 7. SQL statements must preserve omitted state

PostgreSQL example:

```sql
CREATE TABLE customer (
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    display_name TEXT NOT NULL,
    phone_number TEXT,
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE,
    version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1),
    CONSTRAINT pk_customer PRIMARY KEY (tenant_id, customer_id)
);
```

### SQL `SET` modifies only listed columns

```sql
-- Omit phone_number: existing value untouched.
UPDATE customer
SET display_name = 'Minh An Group'
WHERE tenant_id = :tenant_id AND customer_id = :customer_id;

-- Assign explicit NULL: clear phone if allowed.
UPDATE customer
SET phone_number = NULL
WHERE tenant_id = :tenant_id AND customer_id = :customer_id;
```

`:tenant_id` and `:customer_id` denote bind parameters for named-parameter libraries; plain JDBC uses `?`.

The following pattern is **wrong** when explicit null should clear the phone number:

```sql
UPDATE customer
SET phone_number = COALESCE(:incoming_phone, phone_number)
WHERE tenant_id = :tenant_id AND customer_id = :customer_id;
```

`COALESCE` cannot tell whether the JSON member appeared. It keeps `phone_number` whenever input is null, whether null meant omitted or clear. That works **only if the contract intentionally defines null = unchanged**, not for the tri-state contract studied here.

### Using a separate presence flag alongside the value

```sql
UPDATE customer
SET phone_number = CASE
    WHEN :phone_present THEN :phone_value
    ELSE phone_number
END
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id;
```

| `phone_present` | `phone_value` | Meaning |
| --- | --- | --- |
| `false` | Any | Keep old phone number |
| `true` | `NULL` | Clear phone number |
| `true` | `"0987654321"` | Set new phone number |

When binding SQL NULL, the parameter type may need explicit declaration, such as `CAST(? AS TEXT)` in PostgreSQL or `PreparedStatement.setNull(..., Types.VARCHAR)` per driver/engine behavior. Another option is building `SET` dynamically from an **allowlist of column names**, including only supplied fields and binding all values via prepared statements—never interpolating arbitrary client-supplied column names.

## 8. Java/JDBC: tri-state updates with optimistic locking

The write path should combine three concerns:

1. **Presence:** which fields were requested to change?
2. **Validation and authorization:** are those requested changes valid and permitted?
3. **Concurrency:** which version of the entity did the client edit?

Fixed-SQL example avoiding dynamic SQL string building:

```sql
UPDATE customer
SET
    display_name = CASE WHEN ? THEN CAST(? AS TEXT)
                        ELSE display_name END,
    phone_number = CASE WHEN ? THEN CAST(? AS TEXT)
                        ELSE phone_number END,
    marketing_opt_in = CASE WHEN ? THEN CAST(? AS BOOLEAN)
                            ELSE marketing_opt_in END,
    version = version + 1
WHERE tenant_id = ?
  AND customer_id = ?
  AND version = ?
RETURNING version;
```

Java/JDBC (Java 17, PostgreSQL) example using `CustomerPatch` from Section 5:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.util.OptionalLong;
import java.util.UUID;
import javax.sql.DataSource;

final class JdbcCustomerPatchWriter {
    private final DataSource dataSource;

    JdbcCustomerPatchWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    OptionalLong apply(
            UUID tenantId,
            UUID customerId,
            long expectedVersion,
            CustomerPatch patch
    ) throws SQLException {
        if (patch.isEmpty()) {
            throw new IllegalArgumentException("No fields to update");
        }
        if (patch.displayName().kind() == ChangeKind.SET_NULL
                || patch.marketingOptIn().kind() == ChangeKind.SET_NULL) {
            throw new IllegalArgumentException("Field cannot be null");
        }

        String sql = """
                UPDATE customer
                SET display_name = CASE WHEN ? THEN CAST(? AS TEXT)
                                        ELSE display_name END,
                    phone_number = CASE WHEN ? THEN CAST(? AS TEXT)
                                        ELSE phone_number END,
                    marketing_opt_in = CASE WHEN ? THEN CAST(? AS BOOLEAN)
                                            ELSE marketing_opt_in END,
                    version = version + 1
                WHERE tenant_id = ? AND customer_id = ? AND version = ?
                RETURNING version
                """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            boolean commitAttempted = false;
            try {
                OptionalLong result;
                try (PreparedStatement ps = connection.prepareStatement(sql)) {
                    FieldChange<String> name = patch.displayName();
                    FieldChange<String> phone = patch.phoneNumber();
                    FieldChange<Boolean> consent = patch.marketingOptIn();

                    ps.setBoolean(1, name.kind() == ChangeKind.SET_VALUE);
                    if (name.kind() == ChangeKind.SET_VALUE) {
                        ps.setString(2, name.value());
                    } else {
                        ps.setNull(2, Types.VARCHAR);
                    }

                    // Both SET_NULL and SET_VALUE are change requests.
                    ps.setBoolean(3, phone.supplied());
                    if (phone.kind() == ChangeKind.SET_VALUE) {
                        ps.setString(4, phone.value());
                    } else {
                        ps.setNull(4, Types.VARCHAR);
                    }

                    ps.setBoolean(5, consent.supplied());
                    if (consent.kind() == ChangeKind.SET_VALUE) {
                        ps.setBoolean(6, consent.value());
                    } else {
                        ps.setNull(6, Types.BOOLEAN);
                    }

                    ps.setObject(7, tenantId);
                    ps.setObject(8, customerId);
                    ps.setLong(9, expectedVersion);

                    try (ResultSet rows = ps.executeQuery()) {
                        result = rows.next()
                                ? OptionalLong.of(rows.getLong(1))
                                : OptionalLong.empty();
                    }
                }

                if (result.isEmpty()) {
                    connection.rollback();
                    return OptionalLong.empty();
                }

                commitAttempted = true;
                connection.commit();
                return result;
            } catch (SQLException failure) {
                if (commitAttempted) {
                    // COMMIT may have succeeded even though the response was lost.
                    throw new CommitOutcomeUnknown(failure);
                }
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    static final class CommitOutcomeUnknown extends RuntimeException {
        CommitOutcomeUnknown(SQLException cause) {
            super("Reconcile operation before retrying", cause);
        }
    }
}
```

How the write path works:

- `name.kind() == SET_VALUE` enables updating `display_name`. `SET_NULL` was already rejected, and `omitted` preserves the existing value.
- `phone.supplied()` returns `true` for both `SET_NULL` and `SET_VALUE`. For `SET_NULL`, the parameter binds as SQL NULL.
- `marketingOptIn:false` binds `false` because `SET_VALUE(false)` is a supplied change.
- `version = expectedVersion` makes the version check and update **atomic in one SQL statement**.
- `RETURNING version` emits the new version when one row matches, though callers may only treat it as confirmed once the transaction commits.

**Limitations:** this snippet focuses on update semantics and omits full authorization checks, phone validation, audits/outbox, and errors outside `commit()`. If closing the connection/pool fails after commit succeeded, callers must distinguish cleanup failures from commit outcomes. On 0 affected rows, the ID may be absent, tenant wrong, or version changed; handle without leaking cross-tenant information.

A single request updating multiple fields must **all commit or all roll back**. Never apply fields via separate auto-commit statements when invariants require atomic updates.

## 9. JSON Merge Patch vs. JSON Patch

### JSON Merge Patch — RFC 7396

For media type `application/merge-patch+json`, when the patch is a JSON object:

- **Member absent from patch:** keep the existing member unchanged.
- **Member set to `null`:** remove the member from the target object.
- **Member set to non-null:** add/replace, or recursively merge per the specification where applicable.

Target:

```json
{
  "displayName": "Minh An",
  "phoneNumber": "0901234567",
  "settings": {
    "language": "vi",
    "timezone": "Asia/Ho_Chi_Minh"
  }
}
```

Merge patch:

```json
{
  "phoneNumber": null,
  "settings": { "language": "en" }
}
```

Resulting JSON structure:

```json
{
  "displayName": "Minh An",
  "settings": {
    "language": "en",
    "timezone": "Asia/Ho_Chi_Minh"
  }
}
```

**Important:** JSON Merge Patch specifies that `null` in an object patch **deletes the JSON member**, not SQL `SET column = NULL`. An application maps member removal to SQL NULL only when the domain defines "absent property" as a null column. When you must **set a JSON member literally to JSON `null`**, Merge Patch objects are usually unsuitable.

For arrays, Merge Patch replaces the entire array as a single value; it does not merge elements by business ID.

### JSON Patch — RFC 6902

Media type `application/json-patch+json` uses an array of operations. These two operations differ:

```json
[
  { "op": "replace", "path": "/phoneNumber", "value": null }
]
```

```json
[
  { "op": "remove", "path": "/phoneNumber" }
]
```

`replace` puts **JSON `null`** at the target path; `remove` deletes that path from the document. Operations have path-existence preconditions per spec; `add` and `test` have their own semantics. When data is a list of child entities, prefer domain commands keyed by **record ID** over raw array indexes, since indexes shift.

Never label an endpoint "JSON Merge Patch" if it silently follows different rules; clients may expect `null` to delete members and lose data unexpectedly.

## 10. ORMs and mappers can lose update intent

A hazardous pattern:

```java
// dto.phoneNumber() may be null because the field was omitted!
entity.setDisplayName(dto.displayName());
entity.setPhoneNumber(dto.phoneNumber());
entity.setMarketingOptIn(dto.marketingOptIn());
```

If `dto` came from a JSON PATCH missing fields, this can wipe the phone number, reset booleans to defaults, or write invalid states.

Commonly misunderstood mechanisms:

| Mechanism | What to understand |
| --- | --- |
| `BeanUtils` or auto-mappers | Can copy nulls/defaults produced from omitted fields |
| "Ignore null properties" | Stops accidental deletion of omitted fields, **yet also blocks valid explicit nulls** |
| JPA `merge(detached)` | Copies incomplete detached state onto managed instances; not a JSON PATCH engine |
| ORM dirty checking | Tracks actually changed entity fields, yet wrong null setters still cause wrong updates |
| ORM dynamic update | Only optimizes changed columns in SQL; cannot recover already-lost presence info |
| Primitive `boolean`/`int` | Default `false`/`0` can be mistaken for supplied values |
| `@JsonInclude(NON_NULL)` | Primarily an output serialization rule, not proof that inputs preserve tri-state |

The clean approach is **separate DTOs for CREATE, REPLACE, and PATCH**, parsing PATCH presence at the boundary, applying only `FieldChange.supplied()` values onto a managed entity loaded by exact ID and version inside a transaction, and checking invariants and authorization before commit.

## 11. Security and permission to clear values

Just because `phone_number` allows SQL NULL does not mean every user may clear it. For example, a verified phone number used for authentication may require a separate confirmation flow before removal.

Beyond data validation, enforce:

- **Field-level allowlists:** reject forbidden fields such as `isAdmin`, `tenantId`, `accountBalance`, or `createdAt`.
- **Field-level authorization:** a user may edit display name while lacking permission to clear a verification token in certain states.
- **Object-level / tenant authorization:** verify principal and resource ownership; never trust tenant IDs from request bodies.
- **No data leaks:** error codes must not reveal whether an ID exists in another tenant.
- **Audits and log hygiene:** record who changed which field and whether clearing was requested, while avoiding unnecessary sensitive personal values in logs.

Example request:

```json
{
  "phoneNumber": null,
  "isAdmin": true,
  "tenantId": "another-tenant"
}
```

Allowlist parsing rejects forbidden fields, and authorization checks permission to clear the phone number. **Preserving intent does not mean every intent is permitted.**

## 12. Concurrency: tri-state does not replace version checks

Suppose a customer has `displayName="Minh An"`, `phoneNumber="0901234567"`, and `version=7`. Two actors read version 7: A edits the name, B clears the phone number.

Tri-state keeps A from accidentally wiping the phone and B from wiping the name. Yet B's decision may have rested on stale state. With **optimistic locking**, an update succeeds only if the source version still matches:

```sql
UPDATE customer
SET phone_number = NULL,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
  AND version = 7;
```

If A already committed and bumped version to 8, B's command affects 0 rows. The API should return conflict/precondition failed per policy and let B re-read before deciding again.

HTTP can use `If-Match` and ETag:

```http
PATCH /customers/C-101 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "customer-v7"

{"phoneNumber":null}
```

`"customer-v7"` is only an illustrative ETag. When using `If-Match`, verify the condition **atomically at the write store**, never merely checking in the controller before an unconditional update. If independent fields can safely merge, field-level concurrency may be chosen, provided you prove no cross-field invariants can break.

**Presence answers "which fields are being changed"; version answers "based on which state."** Both complement rather than replace each other.

## 13. Retries and unknown commit outcomes

A PATCH can time out after the database commits. Resending can double-increment versions, emit duplicate events, double-write audits, or trigger a false version conflict even though the first request succeeded.

An **idempotency key** identifies the operation intent, distinct from `customerId` (entity identity) and `version` (state version). When business rules require stable retry outcomes:

1. Client reuses the same key for the same intent.
2. Server scopes the key by tenant/principal and payload fingerprint.
3. Operation status and outcome are persisted under a reliable transaction boundary.
4. Retrying with matching key and payload returns the stored outcome; same key with different payload fails.
5. When commit outcome is unknown, reconcile the key at the authoritative source before re-executing.

Not every PATCH needs an idempotency key. Yet even an apparently repeatable `SET phone_number = NULL` can trigger non-idempotent side effects in workflows outside the database.

## 14. Events, caches, and partial synchronization

A producer may publish an event changing only the name:

```json
{
  "eventType": "CustomerPatched",
  "customerId": "C-101",
  "customerVersion": 8,
  "changes": { "displayName": "Minh An Group" }
}
```

If a consumer deserializes this into a full DTO, `phoneNumber == null` might be mistaken for "delete phone," corrupting read models or caches.

Define event types explicitly:

| Type | Contents | Meaning of omitted |
| --- | --- | --- |
| **Full-state event** | Complete entity state | Missing required fields usually indicate schema error |
| **Delta / partial-change event** | Only changed fields | Leave unmentioned attributes unchanged |
| **Field-mask event** | List of changed fields plus value map | Apply only fields listed in the mask, even when null |

Field-mask event example:

```json
{
  "customerId": "C-101",
  "customerVersion": 9,
  "changedFieldNames": ["phoneNumber"],
  "values": { "phoneNumber": null }
}
```

`changedFieldNames` confirms the field was intentionally changed, while `values.phoneNumber` gives the new value. Consumers must validate consistency between both parts, deduplicate/drop stale events by ID and version, and avoid letting late events overwrite newer state.

In Protobuf/gRPC, GraphQL, or CSV/ETL, presence models differ. You may need `optional`, `oneof`, wrappers, `FieldMask`, or explicit clear markers; inspect generated code and bindings directly rather than assuming primitives preserve three states.

## 15. Schema evolution and older client compatibility

Suppose the system adds `preferredLanguage` and new clients can change it. Older clients **do not send that field** because they do not know it exists. If the server binds PATCH into a full DTO defaulting to `"vi"` and writes every field, a customer's existing language choice gets reset.

Safe rollout steps:

1. Pin down omitted/null/value semantics separately for **CREATE, PATCH, full replacement, and events**.
2. Add columns, defaults, nullability, and migrations appropriately.
3. Ensure the server preserves presence; never infer edit intent from DTO defaults.
4. Roll out new clients; older clients omitting the new field must leave existing values intact.
5. Test mixed versions concurrently, monitor errors, and keep a rollback plan.

In CSV imports, **a missing column** differs from **a column present with an empty cell**. An empty cell may mean empty string, SQL NULL under import rules, or parser-transformed values; define a versioned contract. Never route full snapshots and delta records through the exact same update logic.

## 16. Test matrix: absent / null / value

Assume the initial record has name "Minh An", phone "0901234567", `marketingOptIn=true`, and `version=7`.

| PATCH request | Expected outcome |
| --- | --- |
| `{"displayName":"Minh An Group"}` | Only name changes; phone and marketing remain |
| `{"phoneNumber":null}` | Phone becomes SQL `NULL` |
| `{"phoneNumber":"0987654321"}` | Phone updates to new value |
| `{"phoneNumber":""}` | Not treated as omitted; apply empty-string policy |
| `{"displayName":null}` | Error because name disallows null |
| `{"displayName":""}` | Error because name cannot be blank |
| `{"marketingOptIn":false}` | Stores exact `false` |
| `{"marketingOptIn":null}` | Error because boolean disallows null |
| `{}` | Rejected per example contract |
| `{"isAdmin":true}` | Reject field outside allowlist |
| `{"phoneNumber":123}` | Reject type mismatch |
| `{"phoneNumber":null,"displayName":"New Name"}` | Both commit together or roll back together |
| PATCH with stale expected version | Does not overwrite newer snapshot |
| Retry after timeout | Reconciles without duplicating side effects |
| Old client omitting new field | New field keeps its current state |

### Illustrative unit test

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

final class CustomerPatchExamples {
    static void verify() throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        JsonNode missing = mapper.readTree(
                "{\"displayName\":\"Minh An Group\"}");
        CustomerPatch a = CustomerPatchParser.parse(missing);
        if (a.phoneNumber().kind() != ChangeKind.OMITTED) {
            throw new AssertionError("Omitted was lost");
        }

        JsonNode explicitNull = mapper.readTree(
                "{\"phoneNumber\":null}");
        CustomerPatch b = CustomerPatchParser.parse(explicitNull);
        if (b.phoneNumber().kind() != ChangeKind.SET_NULL) {
            throw new AssertionError("Explicit null was lost");
        }

        JsonNode falseValue = mapper.readTree(
                "{\"marketingOptIn\":false}");
        CustomerPatch c = CustomerPatchParser.parse(falseValue);
        if (c.marketingOptIn().kind() != ChangeKind.SET_VALUE
                || !Boolean.FALSE.equals(c.marketingOptIn().value())) {
            throw new AssertionError("False was dropped");
        }
    }
}
```

Unit tests on the parser do not prove SQL updates work properly. Add **integration tests against a real DB**: read `phone_number` after an omitted PATCH to confirm it stayed unchanged, assert `IS NULL` after explicit null, verify boolean `false`, version conflicts, and transaction rollbacks. Mocked repository tests cannot verify isolation levels or driver parameter binding.

## 17. PATCH review checklist

- Is the endpoint `PUT`, custom `PATCH`, JSON Merge Patch, or JSON Patch?
- Is there a clear policy for omitted/null/empty/false/zero for **every field**?
- Do DTOs/deserializers preserve member presence?
- Are DB nullability, domain validation, and field edit permissions cleanly separated?
- Is there an allowlist blocking edits to IDs, tenants, admin fields, or read-only fields?
- Does SQL **skip omitted columns** and **clear columns on explicit null**?
- Are `COALESCE`, ignore-null mappers, JPA `merge`, or primitive defaults misused anywhere?
- Are multi-field updates wrapped in a single transaction?
- Are versions/ETags enforced when stale updates must be blocked?
- When commit outcomes are unknown, do retries have reconciliation/idempotency?
- Do consumers expect full-state or delta events, with version/field masks?
- Do older clients omitting new fields leave existing data intact?
- Do integration tests verify actual committed DB values afterward?

## 18. Applied exercises

**Exercise 1 — recognizing intent.** A customer has name "Minh An", phone "0901234567", marketing `true`. Request sends only `{"displayName":"Minh An Group"}`. Write the three `FieldChange` values and post-update state.

*Hint:* Name is `SET_VALUE`; the other two are `OMITTED`.

**Exercise 2 — clearing properly.** Why does `COALESCE(:incoming_phone, phone_number)` violate the contract when a user sends `{"phoneNumber":null}`? Propose two alternative solutions.

*Hint:* Use a separate `phone_present` flag alongside the value, or add the column to SQL `SET` only when the member is present.

**Exercise 3 — defaults.** Given `marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE`, compare INSERT omitting the column, INSERT passing `NULL`, and PATCH omitting the field when current value is `true`.

*Hint:* Omitted INSERT uses default, explicit NULL violates NOT NULL, omitted PATCH keeps `true`.

**Exercise 4 — JSON Patch.** Given target `{"a":1,"b":null}`, does Merge Patch `{"a":null}` keep member `a` with JSON null? How do you set that member to JSON null?

*Hint:* Merge Patch deletes the member; JSON Patch `replace` with value `null` has different semantics.

**Exercise 5 — concurrency.** A and B both read version 7. A edits name, B clears phone. A commits version 8, while B sends expected version 7. Is accurate tri-state handling alone enough for B to write immediately?

*Hint:* No; concurrency/merge policy must decide, usually via atomic version checks and re-reading.

**Exercise 6 — events.** A producer sends a partial event updating only name. The consumer deserializes into a full object whose missing fields default to null and overwrites everything. What breaks?

*Hint:* Unchanged fields get wiped accidentally; use deltas with presence/field masks or complete full-state events.

**Exercise 7 — authorization.** A caller permitted to edit display name sends `{"displayName":"New Name","isAdmin":true}`. Why is an unrestricted DTO unsafe?

*Hint:* Fields outside the allowlist must be rejected; authorization checks permission per field, not merely schema validity.

**Hands-on lab:** Create the `customer` table from Section 7 in test PostgreSQL, and run `CustomerPatchParser` with `JdbcCustomerPatchWriter`. Send JSON payloads with omitted phone, explicit null, new phone, `false`, null name, and empty PATCH. After each call, query the DB and record **payload, presence state, SQL effect, before/after values, version, errors, and retry action**. Test two concurrent requests sharing an expected version and outline reconciliation when responses drop near COMMIT.

## Takeaways

**Omitting a field provides no change instruction; sending a field with `null` is an explicit instruction interpreted per contract.** For PATCH, separate `OMITTED`, `SET_NULL`, and `SET_VALUE`, and never treat `false`, `0`, or empty strings as omitted. JSON/DTO parsing must preserve presence, the domain must validate values and permissions, JDBC/ORM must update only requested columns, and the database and transactions must protect consistency. When using Merge Patch, JSON Patch, partial events, or schema upgrades, publish semantics clearly and **verify by re-reading stored data** so you neither erase existing data accidentally nor ignore valid clear requests.
