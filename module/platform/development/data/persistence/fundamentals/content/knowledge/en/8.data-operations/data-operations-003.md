# Partial Update vs. Full Record Replacement

A user opens the customer profile edit page. Initially, the profile has a display name, email, phone number, and UI preferences. The user changes only the phone number. Should the application send and save **only the changed field**, or send **the entire edited profile**?

Both approaches can be valid, but they carry different semantics:

- **Partial update:** only the specified fields or operations change; unmentioned fields remain untouched according to the API contract and storage mechanism.
- **Full record replacement:** the new content is treated as the replacement state for the portion of data the sender owns. Omitted fields must follow an explicit rule: removed, defaulted, or rejected as missing.
- **Domain command:** a request such as "reserve 2 more tickets" or "decrement inventory by 1" expresses a conditional transformation. It should not be equated with directly assigning a new quantity from the client.

This lesson is in the **Data Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The focus is designing durable data updates in Java, spanning API contracts, schemas and queries, transactions, concurrency control, connection errors, schema evolution, security, backups, and performance.

## 1. Visualizing the difference with a record

Suppose the current state is:

~~~json
{
  "id": "C88",
  "displayName": "Nguyễn An",
  "email": "an@example.org",
  "phone": "0901234567",
  "settings": {
    "theme": "light",
    "language": "vi"
  },
  "version": 7
}
~~~

The user only wants to delete the phone number.

**Partial update**, under a contract where `null` means clear the field:

~~~json
{
  "phone": null
}
~~~

Expected result: **displayName**, **email**, and **settings** stay unchanged; **phone** is cleared or set to null; **version** increments per concurrency-control rules.

**Full replacement of the editable profile portion**, when the API requires all editable fields:

~~~json
{
  "displayName": "Nguyễn An",
  "email": "an@example.org",
  "phone": null,
  "settings": {
    "theme": "light",
    "language": "vi"
  }
}
~~~

The outcome may look similar, but the risks differ. If a client holds a stale profile copy and sends the whole object, changes made by another session can be overwritten unless version checking is enforced.

### Quick comparison table

| Criterion | Partial update | Full replacement |
|---|---|---|
| Input data | Changed fields or a list of operations | Full state of the replaceable portion |
| Omitted fields | Usually preserved | Must be defined: cleared/removed, defaulted, or rejected as missing |
| Independent field updates | Suitable; avoids resending unchanged data | Easy to overwrite changes from a stale copy |
| Validation | Validates modified fields and final-state invariants | Validates the entire replacement state |
| Concurrent contention | Lost updates are still possible, especially on the same field | High risk of overwriting multiple fields without version checks |
| Payload | Usually smaller | Usually larger |
| DB access | May UPDATE specific columns or apply server-side transforms | May UPDATE all owned columns or replace the document |
| Schema evolution | Less need for older clients to know newer fields | Older clients may drop newer fields when sending old full copies |
| Business invariants | Final state must still be validated | Final state must still be validated |

**Core point:** "Partial update" is a semantic contract over which data is allowed to change. It **does not guarantee** the DB writes only a few bytes on disk. For instance, PostgreSQL uses MVCC and typically creates a new row version on `UPDATE`, even when modifying a single column.

## 2. Distinguishing omitted fields, null, and empty values

This is the most common source of bugs when designing PATCH:

~~~json
{}
~~~

~~~json
{"phone": null}
~~~

~~~json
{"phone": ""}
~~~

The three payloads can carry three distinct meanings:

1. **Phone omitted:** no change requested for the phone number.
2. **phone = null:** request to delete/clear the phone number, if permitted by the contract.
3. **phone = empty string:** an empty string value was supplied; the application may reject it, store the empty string, or normalize it to null according to published policy.

You cannot use a naive "update if value is non-null" check to distinguish an omitted field from a field present with `null`. Likewise, **false**, **0**, and empty array **[]** can be valid values to persist, not signals meaning "no change."

### Example of modifying a list

With **settings.languages = ["vi", "en"]**, an update:

~~~json
{"settings": {"languages": []}}
~~~

can mean "clear all selected languages" or "replace the languages array with an empty array," depending on the patch format. It does not mean "ignore because the array has no elements."

A good PATCH contract always specifies how **absent / null / empty** are interpreted and how nested objects or arrays are updated. If you must distinguish **setting JSON null** from **removing a property**, the patch format must support two distinct operations.

## 3. HTTP semantics: PUT and PATCH

HTTP defines methods with standard semantics:

- **PUT:** requests creating or replacing the target resource's state with the sent representation, within the contract published by the server. It fits well when the client sends **the full editable state**.
- **PATCH:** sends a set of change instructions for a resource. Interpretation depends on the patch document's **Content-Type**.
- **POST:** commonly used to create resources or execute domain commands with custom semantics. Not every numeric increment/decrement should be turned into a PUT/PATCH of a number field.

**There is no rule that PATCH is automatically race-safe and PUT is dangerous.** Every request still needs version checks, transactions, and validation when required by business rules.

### Idempotency

A method is considered **idempotent** when sending the same request multiple times has **an equivalent intended effect on resource state** as sending it once. PUT is defined as idempotent at the HTTP semantics level; PATCH may or may not be idempotent depending on the operation.

~~~text
PUT /profiles/C88
Body: edited profile state
=> Resending the same representation still targets the same state.

PATCH /profiles/C88
Body: set phone = "090..."
=> Resending may still produce the same phone value.

PATCH /counters/A
Body: increment by 1
=> Sending twice increments by 2 without deduplication.
~~~

An update can still change metadata such as modification timestamps or internal versions; when designing retries, consider the service's actual effects. **Idempotency of final value** does not mean every retry succeeds: when using version checks, a retry can fail due to a stale version.

### Do not equate HTTP verbs with SQL statements

A PUT API might run a SQL `UPDATE` to perform a logical replacement; a PATCH API might need to read the record, validate it, and write multiple columns inside a transaction. The HTTP method name does not dictate physical DB structure.

## 4. Two common PATCH formats

### JSON Merge Patch

Under **application/merge-patch+json** semantics, a patch object updates the mentioned properties; a **null** property normally means *delete the property*; omitted properties remain unchanged. Nested objects are processed recursively under merge rules; **arrays are replaced as a single value**, not merged element-by-element.

State:

~~~json
{
  "displayName": "Nguyễn An",
  "phone": "0901234567",
  "settings": {"theme": "light", "language": "vi"}
}
~~~

Merge patch:

~~~json
{
  "phone": null,
  "settings": {"theme": "dark"}
}
~~~

Logical result:

~~~json
{
  "displayName": "Nguyễn An",
  "settings": {"theme": "dark", "language": "vi"}
}
~~~

If you need to store an actual JSON **null** property and distinguish it from a nonexistent property, JSON Merge Patch is not directly suitable because `null` means removal. Choose a different patch format or a clearly defined API convention.

### JSON Patch

Under **application/json-patch+json**, the request contains an ordered list of operations such as **add**, **remove**, **replace**, **move**, **copy**, and **test**.

~~~json
[
  {"op": "test", "path": "/settings/theme", "value": "light"},
  {"op": "replace", "path": "/settings/theme", "value": "dark"},
  {"op": "remove", "path": "/phone"}
]
~~~

**test** checks a precondition before modifying; **remove** expresses deletion explicitly. Paths follow **JSON Pointer**; special characters must be escaped per the specification (e.g., **~** and **/**). All operations run in order; if one fails, the system must prevent leaving the resource partially applied in violation of the contract. When persistence spans multiple records or services, you must organize appropriate transactions or consistency mechanisms.

JSON Patch can replace array elements by index, though positions can change between reads. If relying on array indexes, check versions or preconditions before updating to avoid editing the wrong element.

**Non-JSON-Patch example:** a custom request like **{"increment": 1}** can be a valid domain command API, but it should not be called standard JSON Patch merely because it uses HTTP PATCH.

## 5. Defining the "full" scope of a replacement

A hard question: **full record replacement replaces the full what?** In the DB, a record may contain:

- **ID, tenant ID**: identity and security scope.
- **created_at, created_by**: server-managed metadata.
- **version, updated_at**: concurrency-control metadata.
- **display_name, phone, settings**: fields editable by the client.
- **status, credit_limit**: fields mutable only by domain commands or privileged actors.

A user's PUT request should not arbitrarily replace **id**, **tenant_id**, **created_at**, or fields they lack permission to edit. Contracts typically define "a complete representation of **the user-editable portion of the profile**" while letting the server preserve server-owned fields.

If the API receives a request missing a required field within the replaceable portion, it should **reject with a validation error** or apply a consistent default rule; do not silently preserve an old value if the contract declares full replacement.

Example: full PUT representation of the profile portion:

~~~json
{
  "displayName": "Nguyễn An",
  "email": "an@example.org",
  "phone": null,
  "settings": {"theme": "dark", "language": "vi"}
}
~~~

**id**, **tenantId**, and **version** are absent from the payload because they are handled via the URL path, authentication context, and update preconditions (e.g., `If-Match`). This is **one contract design**, not a mandatory rule for all APIs.

## 6. Relational databases: updating specific columns

Suppose a system manages customer profiles per tenant in PostgreSQL:

~~~sql
CREATE TABLE customer_profiles (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    display_name TEXT NOT NULL
        CHECK (length(btrim(display_name)) BETWEEN 1 AND 120),
    email TEXT NOT NULL,
    phone TEXT,
    settings JSONB NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(settings) = 'object'),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    CONSTRAINT uq_profile_email_in_tenant UNIQUE (tenant_id, email)
);
~~~

This schema protects ID, tenant, non-blank display name, basic settings shape, and email uniqueness within the tenant. Whether the email is normalized, verified, or authorized to change still requires application rules and/or additional constraints.

### Updating a single field

~~~sql
UPDATE customer_profiles
SET phone = $3,
    version = version + 1,
    updated_at = now()
WHERE tenant_id = $1
  AND id = $2
  AND version = $4
RETURNING version;
~~~

In this example:

- **$1, $2** locate the record within the right tenant.
- **$3** can be the new phone value or SQL NULL to clear the phone number.
- **$4** is the version the client read.
- **RETURNING version** provides the new version when the update succeeds.
- Zero rows returned means **the record does not exist in that scope or the version no longer matches**; do not assert a single cause without checking.

In PostgreSQL, a single-column UPDATE still typically creates a new row version under MVCC and can affect indexes/WAL depending on execution details. Its primary benefit is **the semantics of changing only phone** and reducing the risk of overwriting other fields, not a promise to physically write only the bytes of `phone`.

### Replacing the entire editable group of fields

~~~sql
UPDATE customer_profiles
SET display_name = $3,
    email = $4,
    phone = $5,
    settings = $6::jsonb,
    version = version + 1,
    updated_at = now()
WHERE tenant_id = $1
  AND id = $2
  AND version = $7
RETURNING version;
~~~

The application must supply **display_name**, **email**, **phone**, and **settings** per the contract. Server-managed fields like **id**, **tenant_id**, and **created_at** are not replaced. The DB still checks **CHECK**, **NOT NULL**, and **UNIQUE**. If the new email collides, the write transaction is rejected and the old record is not partially replaced by this UPDATE.

### Nested JSONB: replace a property or replace the object?

When you only want to change **settings.theme**, you can use:

~~~sql
UPDATE customer_profiles
SET settings = jsonb_set(settings, '{theme}', to_jsonb($3::text), true),
    version = version + 1,
    updated_at = now()
WHERE tenant_id = $1 AND id = $2 AND version = $4
RETURNING version;
~~~

This statement modifies only the top-level **theme** property in the JSON object; remaining properties such as **language** stay intact. With deeply nested paths, **jsonb_set** does not automatically create missing parent objects: you must handle cases where intermediate structures do not exist.

To remove a property instead of assigning a null value:

~~~sql
UPDATE customer_profiles
SET settings = settings - 'theme',
    version = version + 1,
    updated_at = now()
WHERE tenant_id = $1 AND id = $2 AND version = $3
RETURNING version;
~~~

The **-** operator here targets a top-level key in JSONB. **JSON null**, **SQL NULL**, and **absent JSON key** are three states that must be carefully distinguished in serialization, queries, and APIs.

## 7. Relative updates and domain commands

Some requests are **transformations**, not assignments of a new value. Consider inventory:

~~~text
Currently 5 items in stock.
Order A buys 3.
Order B buys 3 concurrently.
~~~

If each request reads **available = 5** and sends **available = 2**, the system can write wrong data because both relied on stale state.

An in-place conditional update at the store is safer:

~~~sql
UPDATE inventory
SET available = available - $3
WHERE tenant_id = $1
  AND product_id = $2
  AND $3 > 0
  AND available >= $3
RETURNING available;
~~~

Only when a row is returned did the deduction actually occur. PostgreSQL coordinates concurrent UPDATEs on the same row via locking/MVCC; predicates are checked under the active isolation level. Store an idempotency key or command identifier if clients can retry after timeouts to avoid deducting stock twice.

**Never allow clients to PATCH `available = 2` directly** when the real request is "buy 3 items." Remaining quantity is state governed by business rules and the database; a purchase command must authenticate, authorize, check stock, and execute atomically with order changes.

## 8. Document databases: replace and update are distinct operations

In a document database such as MongoDB, the same ideas map quite directly.

Current document:

~~~json
{
  "_id": "C88",
  "tenantId": "T42",
  "displayName": "Nguyễn An",
  "phone": "0901234567",
  "settings": {"theme": "light", "language": "vi"},
  "version": 7
}
~~~

**Partial update** using MongoDB operators:

~~~javascript
db.profiles.updateOne(
  { _id: "C88", tenantId: "T42", version: 7 },
  {
    $set: { "settings.theme": "dark" },
    $unset: { phone: "" },
    $inc: { version: 1 }
  }
);
~~~

At the document level, the update is typically atomic per backend guarantees. A result of **matchedCount = 0** indicates the key/tenant/version did not match, which cannot distinguish a missing record from a version conflict without further inspection.

**Full document replacement** using **replaceOne**:

~~~javascript
db.profiles.replaceOne(
  { _id: "C88", tenantId: "T42", version: 7 },
  {
    _id: "C88",
    tenantId: "T42",
    displayName: "Nguyễn An",
    phone: null,
    settings: { theme: "dark", language: "vi" },
    version: 8
  }
);
~~~

Fields present in the old document but **absent from the replacement** are not retained, aside from backend-specific rules (such as immutable identifiers). No **upsert** option is used here because the operation intends to edit an existing profile rather than create one if the key does not match.

This MongoDB snippet is specific to that technology: do not assume every document database uses the exact same operators, or that multi-document operations are atomic. When multiple related documents must be updated, check backend transaction capabilities and consistency guarantees.

### Why replacement easily loses new fields

Suppose the server adds **marketingConsent** to the document, while an older client only knows the previous three fields. If that older client runs `replaceOne` with its old shape, it can **delete `marketingConsent`**. Updating only **phone** via `$set` leaves the new field untouched.

That is one reason APIs separate client-owned fields from server-managed fields and use versioning or compatibility strategies during upgrades.

## 9. Lost updates and concurrency control

The issue is not merely PUT versus PATCH; it is which state two concurrent writers base their updates on.

~~~text
Initial record version=10:
displayName="An", phone="0901"

Time        Client A                       Client B
t1          GET version=10                GET version=10
t2          Edit phone="0902"             Edit displayName="An Nguyen"
t3          Full PUT version=10           -
t4          -                             Full PUT stale data version=10

Without version checking:
  final record may be displayName="An Nguyen", phone="0901".
  Client A's phone change was lost.
~~~

### Optimistic locking with version

On every successful write, the version increments. The UPDATE checks **version = read version**. Under the schedule above:

1. A updates from version 10 to 11 successfully.
2. B sends an update requiring version 10.
3. The DB returns **0 rows updated** because the version has changed.
4. B reads the new state and decides whether to merge or report a conflict.

For HTTP APIs, the server can emit an **ETag** representing the resource version and require an **If-Match** header from the client. When the precondition fails, the typical response is **412 Precondition Failed**; if an API reports conflicts without preconditions, **409 Conflict** may fit the contract. Distinguish **404/403** from **version mismatch** without leaking the existence of another tenant's data.

**Avoid assuming "version is always enough":** if a transaction updates multiple tables, ensure all required operations share the transaction or an appropriate coordination mechanism. Incrementing a version on one row does not protect the whole system from write skew or failures in external services.

### Do PATCHes on different fields conflict?

If A only updates `phone` while B only updates `display_name`, the DB can apply both without losing changes on the remaining columns. However:

- If both edit **the same field**, you still must decide who wins.
- If there are **cross-field invariants** (e.g., start date must precede end date), two patches on separate fields can produce an invalid combined state without proper validation/transactions.
- If the application requires the whole profile to be edited against a consistent snapshot, whole-record optimistic locking may be right even if conflicts occur more often.
- If independent updates are allowed, safe field-level operations can be used, provided aggregate boundaries and protected invariants are clearly defined.

Never adopt "accept every PATCH because it only touches one field" while ignoring concurrency control.

## 10. Java: explicitly representing three states for a field

A plain Java DTO with a **String phone** field can collapse both "phone omitted" and "phone: null" into the same **null** value after JSON binding. You need a structure that preserves **whether the field was supplied**.

A small Java 17 representation:

~~~java
record FieldPatch<T>(boolean supplied, T value) {
    static <T> FieldPatch<T> omitted() {
        return new FieldPatch<>(false, null);
    }

    static <T> FieldPatch<T> provided(T value) {
        return new FieldPatch<>(true, value);
    }
}

record ProfilePatch(
    FieldPatch<String> displayName,
    FieldPatch<String> phone
) {}
~~~

Three states:

~~~java
FieldPatch<String> a = FieldPatch.omitted();      // Unchanged
FieldPatch<String> b = FieldPatch.provided(null); // Clear/delete if permitted
FieldPatch<String> c = FieldPatch.provided("0902"); // Set new value
~~~

The HTTP layer must explicitly parse JSON to populate **supplied** correctly. Example using Jackson **JsonNode**:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

static FieldPatch<String> parsePhone(JsonNode request) {
    JsonNode node = request.get("phone");
    if (node == null) {
        return FieldPatch.omitted();           // Property absent
    }
    if (node.isNull()) {
        return FieldPatch.provided(null);     // JSON null
    }
    if (!node.isTextual()) {
        throw new IllegalArgumentException("phone must be a string or null");
    }
    return FieldPatch.provided(node.textValue());
}
~~~

This illustrates part of the parsing layer, **not a complete HTTP implementation**. A real endpoint must restrict the allowlist of editable fields, reject unknown fields if required by contract, and validate the final state. Null checks for **displayName** must differ from **phone**, because the schema forbids `display_name` from being NULL.

### Do not lose information when mapping DTOs

Common erroneous pattern:

~~~java
if (request.phone() != null) {
    entity.setPhone(request.phone());
}
~~~

If a user intentionally clears `phone` with JSON `null`, this branch skips it. Another bug is copying every DTO property into an entity without distinguishing absent fields: unsent values can overwrite existing fields with `null`. When using reflection mappers or BeanUtils, understand exactly how the mapper treats `null` versus missing fields.

## 11. Java JDBC: conditional partial update by version

Repository example replacing a phone number in PostgreSQL. **null** is permitted for `phone`, whereas it is forbidden for `display_name` by the schema:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.util.OptionalLong;
import java.util.UUID;
import javax.sql.DataSource;

final class JdbcProfileRepository {
    private final DataSource dataSource;

    JdbcProfileRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    OptionalLong setPhone(
            UUID tenantId, UUID profileId, long expectedVersion, String phone)
            throws SQLException {
        if (tenantId == null || profileId == null || expectedVersion < 0) {
            throw new IllegalArgumentException("invalid identity or version");
        }

        String sql = """
            UPDATE customer_profiles
               SET phone = ?,
                   version = version + 1,
                   updated_at = now()
             WHERE tenant_id = ? AND id = ? AND version = ?
             RETURNING version
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            if (phone == null) {
                statement.setNull(1, Types.VARCHAR);
            } else {
                statement.setString(1, phone);
            }
            statement.setObject(2, tenantId);
            statement.setObject(3, profileId);
            statement.setLong(4, expectedVersion);

            try (ResultSet rows = statement.executeQuery()) {
                return rows.next()
                    ? OptionalLong.of(rows.getLong("version"))
                    : OptionalLong.empty();
            }
        }
    }
}
~~~

**Meaning:** this method already represents the command "set phone to value X," so it is called **only when the client actually supplied the `phone` field**. If the field was omitted, the service must not call **setPhone(..., null)**. Required inputs must pull the tenant from a trusted authentication context. Here, a single UPDATE is an atomic DB operation; when multiple operations must commit together, place them in a transaction with the proper business boundary.

**OptionalLong.empty()** does not prove the record does not exist: the version may simply not match. The service must map the outcome according to the API contract and policies preventing cross-tenant disclosure.

### Full replacement in Java

For PUT, the DTO should require all client-owned fields:

~~~java
record ReplaceProfile(
    String displayName,
    String email,
    String phone,
    String settingsJson
) {
    ReplaceProfile {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("displayName required");
        }
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("email required");
        }
        if (settingsJson == null) {
            throw new IllegalArgumentException("settings required");
        }
    }
}
~~~

Then the repository runs the full-field-group UPDATE from Section 6 with **WHERE ... version = expectedVersion**. In a real application, parse and validate **settings** into an allowed structure, normalize email, and check field permissions rather than accepting an arbitrary JSON string.

When using ORM/JPA, mutating a loaded object and calling save can generate SQL UPDATEs for multiple columns depending on dirty checking and ORM configuration. Inspect the generated SQL, version field (e.g., matching optimistic locking mechanism), detached entity merge behavior, and transactions. A stale detached DTO must not be merged as a full entity when the request only intended to change one field.

## 12. Failures, retries, and durability

Write outcomes should be classified clearly:

| Situation | Handling |
|---|---|
| Invalid or missing field in PUT | Return field-level validation error |
| PATCH attempts to edit unauthorized field | Reject per authorization / field allowlist policy |
| Violation of NOT NULL, CHECK, UNIQUE, FK | DB rejects; map constraint failure to domain or implementation error |
| Stale version, UPDATE matched 0 rows | Conflict/precondition failed per contract; may re-read to merge |
| Record does not exist within tenant | Respond with 404 or appropriate security policy |
| SQL timeout or connection drop on write | Commit status may be unknown |
| Deadlock or serialization failure | May retry the entire transaction within bounds if safe and supported |

A client-side timeout **does not prove the server failed to write**. Resending a version-guarded PUT with the old version may return precondition failed because the earlier attempt already succeeded. You need a way to inspect current state or store an **idempotency key** for commands with business side effects. With increment/decrement PATCHes, uncontrolled retries can duplicate the effect.

In PostgreSQL, notable SQLSTATEs include: **23505** (unique violation), **23502** (not-null violation), **23514** (check violation), **40001** (serialization failure), and **40P01** (deadlock detected). Never return raw database exceptions containing sensitive values to users. Log request ID, authorized tenant scope, constraint name, and failure timestamp for diagnosis.

### Multi-record transactions

Suppose updating contact info also records a change log entry. If the requirement is "both steps succeed or both fail," place the UPDATE and history INSERT in **one transaction** if hosted in the same transactional DB:

~~~sql
BEGIN;

UPDATE customer_profiles
SET phone = $3,
    version = version + 1,
    updated_at = now()
WHERE tenant_id = $1 AND id = $2 AND version = $4
RETURNING version;

-- Only write audit log if UPDATE modified exactly one row.
INSERT INTO profile_change_log
    (tenant_id, profile_id, changed_field, changed_at)
VALUES ($1, $2, 'phone', now());

COMMIT;
~~~

This is a **sequence outline**, not a complete conditional script: the application must check the UPDATE result before running INSERT; if UPDATE fails to match, roll back. The log table must be created and managed separately in a real system. If the log lives in another service, a DB transaction cannot span it; use a **transactional outbox** with a reliable event-publishing flow.

## 13. Security and field-level update permissions

A small PATCH is not automatically safer than a PUT. If an endpoint accepts arbitrary JSON fields and binds them directly onto an entity, a user could try altering **tenantId**, **role**, **accountStatus**, or **creditLimit** even when hidden in the UI. This is **mass assignment / over-posting**.

Enforce explicitly:

- **Field allowlists** per command/endpoint; only published fields may be modified.
- **Authentication and authorization** before touching records, deriving the tenant from a trusted context.
- **Database constraints** for core invariants, such as per-tenant UNIQUE, tenant-composite FKs, CHECK, and NOT NULL.
- **Parameterized queries**; never interpolate JSON values into SQL strings or accept arbitrary client-supplied column names.
- **Sensitive data controls** in audit logs, messages, snapshots, and backups; patch documents can contain personal data.
- **ETags and caching**: use validators matching the representation; version numbers are not secrets that replace access control.

When data is shared across multiple endpoints, enforce state transitions through a unified business boundary to avoid "endpoint A forbids modifying X, while endpoint B lets it through."

## 14. Schema evolution and compatibility with older clients

Suppose version 1 of a profile has **displayName**, **email**, and **phone**. Version 2 adds **preferredLanguage**.

**With partial updates:** an older client sending **{"phone": "0902"}** leaves **preferredLanguage** intact without needing to know it exists.

**With full replacement:** the older client omits **preferredLanguage**. If the server treats missing fields as removals or defaults, the new field can be wiped out. Strategies include:

1. **Versioned API contracts:** client and server agree on the full shape per version, preventing older clients from clobbering newer data.
2. **Isolating server-owned fields:** exclude the new field from the older client's replacement scope and publish clear boundaries.
3. **Rejecting incomplete representations** when full state is required, prompting clients to upgrade.
4. **Controlled schema transformation:** read older payloads and apply deterministic conversion rules without guessing missing business data.
5. **Using patch for single-field edit use cases**, when business needs do not require clients to replace the whole resource.

### Migrating legacy data

When adding **NOT NULL** or changing column types, inventory existing data, backfill, deploy backward-compatible code across versions, and validate constraints. Never invent a dummy default just to pass a migration if it falsifies historical meaning.

In document databases, readers may need to support multiple **schemaVersion** values while writers emit the new format. A full-document replacement from an old client can revert a document to an older shape; govern versions and write paths across all participating apps.

## 15. Performance: measure the actual update path

Rather than concluding "PATCH is always faster than PUT," examine the main costs:

| Factor | Partial update | Full replacement |
|---|---|---|
| Network payload | Can be very small | Often sends more fields |
| Serialization / parsing | Handles subsets and merge logic | Parses full representation |
| DB writes | May avoid touching unrelated columns | Can impact more indexes/WAL/replication |
| Read before write | May be avoided if SQL predicate is sufficient | May be avoided if full payload and version are supplied |
| Invariant checks | May require reading final merged state | Often validates new state directly |
| Contention | Depends on version guards, atomic ops, and field scope | Easily overwrites if using stale snapshots |
| Request count | One patch can bundle changes; many tiny patches increase round trips | Replaces everything in a single request |
| Caches / projections | Must refresh dependent views properly | Must also refresh dependent views properly |

In PostgreSQL, MVCC and HOT updates (when eligible) make cost depend on which columns change, index coverage, row size, and free page space. In document stores, writing a nested path **does not guarantee** the storage engine modifies only a few physical bytes.

Metrics to measure: **p50/p95/p99 latency of PUT/PATCH**, request size, query/round-trip count, version conflicts, retry rates, timeouts, WAL/replication lag, validation CPU, and storage/index overhead for frequently modified fields. Benchmark with **realistic read/write ratios and record sizes**.

## 16. Choosing a strategy by scenario

| Need | Design approach |
|---|---|
| User changes only phone number | PATCH `phone`; distinguish omitted vs null |
| Form edits an entire user-owned settings group | PUT full settings section with validation and `If-Match`/version |
| Decrement one unit of inventory | Domain command + conditional DB UPDATE + idempotency |
| Edit shipping address with child items | Choose PATCH or replacement by ownership and atomicity boundaries |
| Replace entire document in a document store | `replace` with version guard; protect server-owned fields |
| Change one JSONB property | `jsonb_set` or equivalent operator; avoid unintended object overwrites |
| Update multiple tables consistently | Transaction with conditional writes and proper error handling |
| Older clients unaware of new fields | Version/schema-guard full replacement or use targeted patches |

A decision process can start by asking: **does the user intend to change one value, update a portion of a resource they own, or execute a domain transformation?** From there, choose the representation and storage mechanism, then design appropriate concurrency control.

## 17. Hands-on exercise: editing customer profiles in a Java system

A multi-tenant Java service stores profiles with **id**, **tenantId**, **displayName**, **email**, **phone**, **settings**, and **version**. Users may edit their name, phone, and certain preferences; email requires a separate verification flow. Two devices can open the same profile and submit updates almost simultaneously.

**Design tasks:**

1. Define the PATCH contract for **displayName**, **phone**, and **settings.theme**; specify **missing**, **null**, empty strings, and empty arrays clearly.
2. Define the PUT contract for the full group of user-replaceable fields; decide how omitted required fields and server-owned fields are handled.
3. Write the PostgreSQL UPDATE changing only `phone` with a **version** condition, returning the new version.
4. Write the UPDATE replacing all client-owned fields; demonstrate that **id** and **tenantId** cannot be altered.
5. Illustrate two devices both reading version 7 and updating; analyze the lost update without a version guard, and the outcome with one.
6. Design a Java DTO parser distinguishing omitted fields from JSON `null`.
7. For a "add 1 loyalty point" request, explain why sending a new total computed from a stale copy is error-prone; propose an atomic update command and retry handling.
8. Define field allowlists and authorization; verify tenant scope before writing.
9. Plan a schema upgrade adding **preferredLanguage** without breaking older clients.
10. Propose integration/concurrency tests and production monitoring metrics.

**Solution hints:** use PATCH for setting/clearing individual fields with a tri-state model, and PUT requiring the full editable group. Enforce **WHERE tenant_id = ? AND id = ? AND version = ?** and increment version on successful write. Disallow modifying ID, tenant, or unverified email outside dedicated flows. Increments/decrements for points or inventory should be conditional atomic updates with idempotency for retries. New fields must be protected from older clients' full replacements via versioned contracts or explicit ownership boundaries.

### Self-check questions

- How do an **omitted field**, a **null field**, and an **empty-string field** differ in PATCH?
- Why can a SQL UPDATE changing only one column still create a new row version in PostgreSQL?
- What risk arises when a full PUT payload lacks a newly added server field?
- Why do two PATCHes touching different fields not automatically guarantee all business invariants hold?
- When `UPDATE ... WHERE version = ?` returns zero rows, can you determine the exact cause immediately?
- Why shouldn't "decrement inventory by 1" be implemented by sending a fixed `available` value?
- How can a PATCH setting `phone` to `null` be silently ignored by a typical Java DTO?
- If a commit times out, why should you not immediately resend an increment operation?
- Can PUT be idempotent in target state while a retry with `If-Match` still receives an error?
- When should you use a full snapshot versus a patch, and which invariants must be enforced at the store?

By the end of this lesson, learners should be able to articulate the semantics of **partial update** and **full record replacement**, handle missing/null accurately, implement version-conditional updates in Java, protect constraints under concurrent writes, and choose strategies matching data lifecycle, security, and operational needs.
