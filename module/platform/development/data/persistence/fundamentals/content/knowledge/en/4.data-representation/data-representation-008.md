# Distinguishing Null, Missing Fields, Empty Strings, and Default Values

Within the **Data Representation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a small decision about a field's state can affect the correctness of an entire persistence pipeline. A field being **absent** from a request, present with **`null`**, holding an **empty string `""`**, or receiving a **default value** can trigger four distinct business actions. If a Java application collapses them into one, the system may unintentionally erase information, apply wrong settings, skip validation, or lose data provenance during schema evolution.

This lesson connects data representation across API/JSON contracts, Java types, SQL schemas and queries, and persistence boundaries. Separating these states supports accurate transactions, connection-failure handling, concurrent updates, auditing, security, migrations, and performance tuning per module objectives.

**Learning outcomes:** after this lesson, learners will be able to:

- Explain the semantics of `null`, *missing field*, `""`, and *default value* at each layer.
- Recognize when JSON → Java → SQL conversions lose information about input state.
- Design clear `POST`, `PUT`, and `PATCH` contracts, particularly for clearing values and partial updates.
- Use JDBC and database constraints to persist valid states without accidental overwrites.
- Handle schema migrations, `NULL` queries, validation, and boundary test cases.

## 1. Four Concepts with Distinct Meanings

Suppose a user profile service manages `bio` (self-introduction) and `locale` (UI language). The following payloads are **not equivalent**:

~~~json
{}
~~~

~~~json
{"bio": null}
~~~

~~~json
{"bio": ""}
~~~

~~~json
{"locale": "vi-VN"}
~~~

| State | Illustrative Representation | Potential Meaning | What Must Be Clarified |
| --- | --- | --- | --- |
| **Missing / absent field** | JSON lacks key `bio` | Sender did not supply this field | On create, may apply default; on PATCH, usually leaves unchanged |
| **Explicit `null`** | `"bio": null` | No value, unknown, or request to clear value | Distinct meanings must be specified in the contract |
| **Empty string** | `"bio": ""` | A string value of length 0 exists | May be valid, or rejected if business requires content |
| **Default value** | `"locale": "vi-VN"` or system-assigned | Policy-selected value when input is omitted | Must know who applies it and when |

**A default value is not a fourth data state alongside `null` or `""`.** It is a *value-selection rule*. Once the default is applied, the stored value may be a string, number, boolean, or even `NULL` if designed that way. For example, `"locale": "vi-VN"` could come from explicit user choice or default policy; **provenance cannot be told solely from the stored string**.

### 1.1. Business Examples to Avoid Wrongly Equating States

- **Biography:** omitting `bio` in an update can mean "keep existing"; `null` means "clear biography"; `""` means "empty biography content" if allowed by contract.
- **Discount code:** omitting `couponCode` means "no code sent"; `""` may be invalid input; `null` may mean "remove applied code." Specify explicitly per API.
- **Quantity:** `quantity = 0` is numeric zero, distinct from `null` or missing. Never default to 1 when the user explicitly sent 0 if 0 is meaningful.
- **Configuration flags:** `enabled = false` is an explicit choice, different from "not provided." A Java primitive `boolean` defaulting to `false` can erase this distinction during deserialization.
- **Unknown vs. not applicable:** delivery date "not yet known" vs. "no delivery because of in-store pickup" may need distinct states; using `NULL` for both complicates analytics and reporting.

Semantics are a **business domain decision**. There is no universal rule that every `null` clears, every empty string is invalid, or every missing field gets a default.

## 2. State Changes as Data Crosses Layers

~~~mermaid
flowchart LR
    A["JSON request: missing / null / empty / value"] --> B["API parse + validation"]
    B --> C["Java DTO / command"]
    C --> D["Domain policy: keep, clear, set, default"]
    D --> E["Repository / SQL"]
    E --> F[("Database: NULL or stored value")]
    F --> G["Read / serialization"]
    G --> H["JSON response"]
~~~

**The place with the richest information to distinguish "missing" from "`null`" is right while parsing the input payload.** If both deserialize into a Java field holding `null`, downstream layers can no longer tell whether the sender included the key. Likewise, once the database applies default `vi-VN`, you cannot tell whether the user chose it or the system defaulted it without extra metadata.

| Layer | Can a Field Be Absent? | What Is Easily Lost? |
| --- | --- | --- |
| JSON object | Yes: key omitted | A serializer dropping null keys can alter contract meaning |
| Typical Java DTO | Often indistinguishable with a plain `String` field | Missing key and JSON `null` both become Java `null` |
| Java `Map` / JSON tree | Can use `containsKey` or inspect node presence | `map.get(key) == null` blurs both cases |
| Relational SQL table | Rows have fixed schema columns; values can be `NULL` | Cannot store "key omitted in request" without extra metadata |
| Document store | Engine-dependent; may distinguish omitted vs. null fields | Queries, indexes, and schemas may handle them differently |
| JSON response | Depends on serialization rules | Stripping `null` may lead clients to think a value was never sent |

**Field absence is a property of an input structure or document**, whereas `NULL` is SQL's marker for an undefined/absent value under SQL three-valued logic. Never treat them as identical simply because an ORM represents both as Java `null`.

## 3. Contracts for Create, Replace, and Partial Update

Payload meaning depends on **the operation type**. Suppose a profile already exists:

~~~json
{"bio": "Java programming", "locale": "en-US"}
~~~

### 3.1. POST: Creating a New Record

On creation:

- Missing `locale`: system may apply default `vi-VN` per published policy.
- `"locale": null`: if required non-null, fail validation; do not silently treat as missing unless contracted.
- `"locale": ""`: empty string, typically invalid for a language tag.
- `"locale": "en-US"`: use client-provided value if valid.

For optional `bio`, both missing and `null` may be permitted on creation, and both may persist as SQL `NULL`. If tracking the original difference matters, store an extra attribute like `bio_provided`, request events, or provenance logs.

### 3.2. PUT: Replacing Resource Representation

`PUT` typically replaces the entire resource representation at a URI, yet exact handling of omitted attributes must be defined by the **API contract**. An API may require all mandatory fields; omitted optional fields may reset to defaults or clear upon replacement. **Never implicitly apply PATCH rules to PUT.**

For instance, if an API defines PUT as taking `locale` and `bio`, omitting `bio` must follow replacement semantics rather than quietly retaining the previous value as in PATCH.

### 3.3. PATCH: Partial Update

With an **application-defined PATCH contract** for `bio`, rules might specify:

| PATCH Payload | Resulting `bio` from Prior `"Java programming"` |
| --- | --- |
| `{}` | Keep `"Java programming"`; do not bump version if no field changed |
| `{"bio": null}` | Clear value, store SQL `NULL` |
| `{"bio": ""}` | Store empty string if permitted by business rules |
| `{"bio": "Learning persistence"}` | Store new value |
| `{"bio": 123}` | Return type validation error, do not write |

Under **JSON Merge Patch (RFC 7396)**, omitted keys remain untouched while `null` keys remove members from the target JSON document. When mapped to SQL, an API can interpret removal as setting `NULL` or another domain state. **Avoid Merge Patch if you need to store a literal `null` value without deleting the field.** In such cases, use **JSON Patch (RFC 6902)** distinguishing `remove` from `replace` (with value `null`), or a dedicated command contract.

JSON Patch example:

~~~json
[
  {"op": "replace", "path": "/bio", "value": null}
]
~~~

Contrasts with:

~~~json
[
  {"op": "remove", "path": "/bio"}
]
~~~

How those map to relational columns still rests with the application. Declare the proper media type and avoid mixing PATCH semantics on the same endpoint.

## 4. Distinguishing Missing Keys from JSON `null` in Java

Suppose we use Jackson's JSON Tree. Calling `get("bio")` returns **Java `null`** when the key is absent, but returns a `NullNode` when JSON contains `"bio": null`. This is where input intent is preserved.

~~~java
import com.fasterxml.jackson.databind.JsonNode;

public final class BioInputParser {
    public enum Action { UNCHANGED, CLEAR, SET }

    public record BioChange(Action action, String value) {}

    public static BioChange parse(JsonNode request) {
        if (request == null || !request.isObject()) {
            throw new IllegalArgumentException("JSON object required");
        }

        JsonNode field = request.get("bio");
        if (field == null) {
            return new BioChange(Action.UNCHANGED, null);
        }
        if (field.isNull()) {
            return new BioChange(Action.CLEAR, null);
        }
        if (!field.isTextual()) {
            throw new IllegalArgumentException("bio must be text or null");
        }
        return new BioChange(Action.SET, field.textValue());
    }
}
~~~

With this approach:

- `{}` → `UNCHANGED`.
- `{"bio": null}` → `CLEAR`.
- `{"bio": ""}` → `SET` with value `""`; `textValue()` does not turn it into null.
- `{"bio": "abc"}` → `SET` with `"abc"`.

Business rules can validate length, allowed characters, or whether `""` is permitted in subsequent steps. Avoid writing `request.path("bio").asText()` and treating the result as complete: `path()` returns `MissingNode`, and `asText()` loses original type and presence distinctions when carelessly handling missing/null fields.

### 4.1. Why a Single-Field DTO May Not Suffice

~~~java
record UpdateProfileRequest(String bio) {}
~~~

Under ordinary deserialization, `{}` and `{"bio": null}` both yield `bio() == null`. Afterward, `if (request.bio() != null) update(...)` **cannot clear values via explicit null**. Conversely, `update(request.bio())` **accidentally erases the value when the key was omitted**.

When the API must distinguish them, use a JSON tree, an explicit *field-presence* wrapper (e.g., `Missing`, `ExplicitNull`, `Value<T>`), or a verified binding mechanism tracking field presence. `Optional<T>` is useful for signaling present/absent values in internal APIs, yet by itself **cannot distinguish all three states—missing, explicit null, and value—when used as a plain DTO field**.

### 4.2. Primitives and Wrappers When JSON Input Is Number/Boolean

Java `int` defaults to `0` and `boolean` defaults to `false`; they cannot hold `null`. If a DTO uses primitives, missing or `null` inputs may bind as defaults or fail depending on library settings, blurring omitted input with deliberate `0`/`false`.

For fields that must distinguish "not provided," prefer presence-preserving representations such as `JsonNode`, presence wrappers, or dedicated command objects. Deserializer config must explicitly state how `null` for primitives and invalid numbers are handled.

## 5. SQL: `NULL` Differs from Empty Strings, `DEFAULT` Differs from `NULL`

In relational systems, **SQL `NULL` is not the string `'NULL'`, not `''`, and not the number 0**. Using PostgreSQL to illustrate:

~~~sql
CREATE TABLE profile_settings (
    profile_id UUID PRIMARY KEY,
    bio TEXT NULL,
    locale TEXT NOT NULL DEFAULT 'vi-VN',
    version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT locale_not_blank CHECK (length(trim(locale)) > 0)
);
~~~

Assuming valid, non-existing IDs:

~~~sql
-- Omit bio and locale: bio becomes NULL; locale gets default.
INSERT INTO profile_settings(profile_id) VALUES (:id_a);

-- Pass explicit NULL for bio; locale gets default.
INSERT INTO profile_settings(profile_id, bio)
VALUES (:id_b, NULL);

-- Store empty string for bio: bio IS NOT NULL.
INSERT INTO profile_settings(profile_id, bio)
VALUES (:id_c, '');

-- Explicitly request locale's default.
INSERT INTO profile_settings(profile_id, locale)
VALUES (:id_d, DEFAULT);

-- NOT NULL error: explicit NULL for locale does not trigger default.
INSERT INTO profile_settings(profile_id, locale)
VALUES (:id_e, NULL);
~~~

The `:id_*` placeholders are illustrative parameter notation, not direct JDBC syntax; in JDBC use `?` and bind parameters. In PostgreSQL, **column defaults apply when a column is omitted from INSERT or when `DEFAULT` is specified**, whereas passing explicit SQL `NULL` does not mean "use default." Since `bio` has no default, it receives SQL `NULL` when nullable.

**Portability note:** some DBMSs, notably Oracle Database in many versions, treat empty strings as `NULL` for standard character types. Hence **do not mechanically generalize PostgreSQL's `'' != NULL` behavior to every DBMS**; verify semantics for the database in use.

### 5.1. SQL Uses Three-Valued Logic

Comparing against `NULL` with `=` or `<>` does not yield `TRUE`/`FALSE` like normal string comparisons, but instead evaluates to **UNKNOWN**:

~~~sql
-- Wrong when selecting rows where bio is SQL NULL:
SELECT profile_id FROM profile_settings WHERE bio = NULL;

-- Right:
SELECT profile_id FROM profile_settings WHERE bio IS NULL;

-- Select empty string (in PostgreSQL):
SELECT profile_id FROM profile_settings WHERE bio = '';

-- Select present and non-empty bio:
SELECT profile_id
FROM profile_settings
WHERE bio IS NOT NULL AND bio <> '';
~~~

In a `WHERE` clause, only rows whose predicate evaluates to `TRUE` are returned; both `FALSE` and `UNKNOWN` are excluded. Also distinguish:

| Expression | Meaning |
| --- | --- |
| `COUNT(*)` | Counts all rows matching `WHERE` |
| `COUNT(bio)` | Counts rows where `bio IS NOT NULL`; empty string counts as a value in PostgreSQL |
| `COALESCE(bio, '')` | Substitutes null with empty string **in that expression's output**, erasing distinction in that query layer |
| `NULLIF(bio, '')` | Converts empty string to NULL in the expression output; use only when business intentionally merges them |

Avoid sprinkling `COALESCE` or `NULLIF` just to "skip handling nulls" if reports must distinguish *no data* from *empty string supplied*. Depending on query and DBMS, wrapping columns in functions can also impact index usage; inspect execution plans.

## 6. Executing PATCH via JDBC Without Losing State

Once JSON is parsed into `BioChange`, the persistence layer handles the three actions cleanly. The example below uses `profile_settings` in PostgreSQL with optimistic version control to prevent overwriting newer changes. It updates only `bio`; other fields need dedicated commands and validation.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.util.UUID;
import javax.sql.DataSource;

public final class ProfileWriter {
    public enum Outcome { UNCHANGED, UPDATED, NOT_FOUND_OR_CONFLICT }

    private final DataSource dataSource;

    public ProfileWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Outcome patchBio(
            UUID profileId,
            long expectedVersion,
            BioInputParser.BioChange change) throws SQLException {

        if (change.action() == BioInputParser.Action.UNCHANGED) {
            return Outcome.UNCHANGED;
        }

        String sql = """
                UPDATE profile_settings
                SET bio = ?,
                    version = version + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE profile_id = ? AND version = ?
                """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int updated;
                try (PreparedStatement statement = connection.prepareStatement(sql)) {
                    if (change.action() == BioInputParser.Action.CLEAR) {
                        statement.setNull(1, Types.VARCHAR);
                    } else {
                        statement.setString(1, change.value()); // "" stays empty string
                    }
                    statement.setObject(2, profileId);
                    statement.setLong(3, expectedVersion);
                    updated = statement.executeUpdate();
                }

                if (updated != 1) {
                    connection.rollback();
                    return Outcome.NOT_FOUND_OR_CONFLICT;
                }
                connection.commit();
                return Outcome.UPDATED;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
~~~

**What this guarantees:** an omitted key issues no UPDATE; explicit null sets `bio` to SQL `NULL`; empty strings bind verbatim; updates apply only if the version matches. The transaction rolls back on SQL failure; incrementing `version` and updating `updated_at` happen atomically in the same UPDATE.

**What is outside this snippet's scope:** authentication and authorization, length limits, checking whether the new `bio` actually differs from the stored value, auditing/outbox, and retry handling. If the new value equals the old value, this snippet still increments `version`; products must define whether no-op updates count as business changes. `NOT_FOUND_OR_CONFLICT` must be disambiguated by the application layer if the API returns 404 vs. 409. Network loss right during `COMMIT` can leave the client unsure whether the write succeeded; for idempotent operations, use request IDs and look up authoritative state before retrying blindly.

### 6.1. ORMs and SQL Defaults Do Not Always Cooperate as Expected

For example, creating a new entity with `locale == null` **does not guarantee** an ORM omits `locale` from `INSERT`; many ORMs include the column in SQL with `NULL`. That can trigger a `NOT NULL` error even when the database declares `DEFAULT 'vi-VN'`.

If assigning defaults in the application layer, apply them inside creation policies using validated values. If relying on database defaults, verify the SQL emitted by the ORM and how generated values are read back. Never let controller, ORM, and DB defaults conflict silently; pick one owner for the rule and align the others explicitly.

## 7. Validation: Missing, Null, Empty, and Whitespace Are Not the Same Error

A required `displayName` field follows different rules from an optional `bio`:

| Input for `displayName` on Create | Illustrative Handling | Reason |
| --- | --- | --- |
| Missing key | Missing-field error | Required field not provided |
| `null` | Non-null violation error | Required field cannot be null |
| `""` | Empty-string error | String contains zero characters |
| `"   "` | Blank-whitespace error | Non-zero length but lacks meaningful text |
| `" An "` | May trim to `"An"` per contract | Trimming policy must be explicit and consistent |
| `"An"` | Accepted | Meets requirements |

Avoid applying `if (value == null || value.isBlank())` blindly to every field. It may fit a required display name yet break an optional `bio` where `""` is allowed, or break verification codes where whitespace matters. Java's `String.isBlank()` checks empty or Java-whitespace-only strings; it does not replace Unicode normalization or business validation.

For numbers and booleans, **`0` and `false` are type-valid values**. Validation must check business bounds (`quantity > 0`, or `discountRate >= 0`), never treating "falsy" values as missing. In JSON, string `"0"` and number `0` are also different types; manage any automatic coercion deliberately.

## 8. Default Values: Who Decides and When?

Defaults can enter at multiple points:

| Application Point | Example | Risk When Uncontrolled |
| --- | --- | --- |
| UI | Form pre-selects `vi-VN` before user interaction | Backend assumes user actively chose it |
| API / application service | Assigns `vi-VN` when profile creation omits `locale` | Batch/import paths may apply different rules |
| ORM / mapping | Field initializer in constructor/entity | Mapping a partial request may overwrite intended null |
| Database | `locale TEXT DEFAULT 'vi-VN'` | Applies only under DB-defined insert conditions; UPDATE/explicit NULL differ |
| Read / display | `COALESCE(locale, 'vi-VN')` | Masks missing data on read without fixing source |

For consistency, define **who owns default selection** and apply the same policy across APIs, batch imports, and migrations. If a default can change over time (e.g., default language shifting from `vi-VN` to `en-US`), decide between **materializing the chosen value** vs. **evaluating the current policy on read**:

- **Materialized at creation:** stores `locale = 'vi-VN'`; older records keep it when policy changes.
- **Evaluated on read:** stores "unset" state and resolves current policy on display; users may see values shift when policy changes.
- **Tracked provenance:** when distinguishing user choice from default matters, store `locale_origin` (e.g., `USER`, `DEFAULT_POLICY`) or equivalent.

There is no way to deduce how `'vi-VN'` originated from the bare value `'vi-VN'` without additional data.

## 9. Schema Evolution and Historical Data

Suppose the system previously did not store `locale`. After adding the column with default `vi-VN`, avoid concluding every existing customer **chose** Vietnamese. That value reflects a new rule, not a verified historical fact.

Design migrations in phases:

1. **Expand schema:** add columns compatibly with existing application code; allow `NULL` initially.
2. **Define semantics:** distinguish never-provided, currently unknown, and actively user-selected. Add provenance fields if needed.
3. **Update write paths:** new requests and imports apply the same unified rule; never let services invent conflicting defaults.
4. **Evidence-based backfill:** populate from verified sources if available; otherwise use an explicit unknown state or documented default without falsely tagging it "user-selected."
5. **Tighten and roll out:** enforce `NOT NULL` only once data and all running app versions are compatible. Test rolling deployments and rollbacks.
6. **Reconcile:** count `NULL` rows, empty rows, defaulted rows, and validation rejections; monitor reporting and index effects.

In some DBMSs, adding a `NOT NULL DEFAULT ...` column populates or represents default values for old rows without rewriting rows in the traditional way. While technically valid, it still does not prove historical users supplied that value; **schema migrations do not create data provenance**.

### 9.1. Migrating from `""` to `NULL`

A team may want to standardize `bio`: previously `""` meant "no bio," and now SQL `NULL` should be used.

~~~sql
-- PostgreSQL example; run only after confirming business allows merging both states.
UPDATE profile_settings
SET bio = NULL
WHERE bio = '';
~~~

This statement **destroys the distinction** between empty string and null in persisted data. Before running it, verify whether applications, dashboards, exports, or APIs depend on that distinction; back up, dry-run on representative data, and prepare a rollback plan. That is a semantic migration, not just a column tweak.

## 10. Queries, Indexes, and Representation Costs

Multiple states affect query predicates and analytics:

- **Reporting:** `COUNT(bio)` skips SQL `NULL` yet counts empty strings, distorting "how many profiles have a bio."
- **Filtering:** `WHERE bio IS NULL` differs from `WHERE bio = ''`. If both mean "no bio," normalize intentionally in queries or clean the source cleanly.
- **Indexes:** DBMSs handle `NULL` indexing and uniqueness differently. PostgreSQL supports partial indexes like `WHERE bio IS NOT NULL`; never assume identical semantics across engines.
- **Selectivity:** if 99% of rows are `NULL`, queries targeting the few populated rows can benefit from an appropriate index—verify via query plans and real data.
- **Input diagnostics:** preserving missing/null/empty expands value states yet explains data quality; merging them unconditionally throws away diagnostic signal.

Example profile-state query in PostgreSQL:

~~~sql
SELECT
    COUNT(*) AS total_profiles,
    COUNT(*) FILTER (WHERE bio IS NULL) AS no_bio,
    COUNT(*) FILTER (WHERE bio = '') AS empty_bio,
    COUNT(*) FILTER (WHERE bio IS NOT NULL AND bio <> '') AS nonempty_bio
FROM profile_settings;
~~~

If the contract states only non-empty, non-whitespace strings count as "filled," adjust conditions accordingly. Always agree on metric definitions with business owners rather than silently altering SQL inside dashboards.

## 11. Security, Auditing, and Recovery

Distinguishing input states also matters for data security:

- **Allow updates only to authorized fields:** sending `{"isAdmin": null}` or omitting it must not bypass authorization checks. Enforce field allowlists and authorization in application services.
- **Avoid dumping sensitive payloads carelessly:** tokens, passwords, and personal data can appear in JSON; audit logs should capture action type, actor, timestamp, request ID, and redacted/protected diffs per policy.
- **Record true intent:** audit trails should distinguish "unchanged," "cleared," and "set to empty" when traceability is required. Storing only final values can hide what actually happened.
- **Concurrency:** on partial PATCH updates, use versioning or appropriate locking so concurrent updates do not overwrite each other. An omitted key must never alter its column.
- **Backup/recovery:** if bad defaults overwrite rows or `""` is bulk-converted to `NULL`, recovery may require backups/PITR and audit logs. Replicas will replicate the same mistake.
- **Connection errors:** if the client does not know whether a PATCH committed, reconcile by request ID/version and apply idempotency before retrying.

**Audit takeaway:** "payload omits key" and "request sets key to null" are two distinct actions. If the system must audit who cleared a field, logs must capture that distinction when receiving the command, before it collapses into a nullable SQL column.

## 12. Case Study: Profile Update and Default Policy Change

A Java application currently holds:

~~~json
{"bio": "Likes reading", "locale": "en-US", "marketingOptIn": false}
~~~

Organizational requirements:

1. The PATCH endpoint must support keeping, clearing, and setting `bio` to an empty string.
2. Users can choose `marketingOptIn = false`, and the system must not mistake it for "not chosen."
3. Next month, the default `locale` for newly created profiles changes from `vi-VN` to `en-US`.
4. Analytics must count users who **actively selected** a language separately from those assigned a default.

**Questions:**

- For PATCH payloads `{}`, `{"bio": null}`, `{"bio": ""}`, and `{"bio": "A"}`, what should the resulting `bio` be?
- If `{"marketingOptIn": false}` binds to a primitive `boolean`, what information is lost compared to `{}`?
- Can a single `locale` column tell whether the user actively selected `en-US` vs. received the default?
- When the default policy changes, should existing profiles storing `vi-VN` automatically update to `en-US`?
- Pick at least six test cases verifying the requirements and concurrent updates.

**Solution guide:**

| PATCH `bio` | Result from `"Likes reading"` | Corresponding SQL |
| --- | --- | --- |
| `{}` | Keep `"Likes reading"` | Do not write `bio` column |
| `{"bio": null}` | SQL `NULL` | `SET bio = NULL` |
| `{"bio": ""}` | `""` | `SET bio = ''` |
| `{"bio": "A"}` | `"A"` | `SET bio = 'A'` |

For `marketingOptIn`, use a presence-preserving representation so omitted is not merged with `false`. For `locale`, tracking provenance requires `locale_origin` or equivalent events. Do not overwrite existing values if persisted profiles mean "retain current selection"; apply the new default policy only to profiles created after the cutover. Tests must cover **missing/null/empty/valid/invalid-type**, concurrent updates with `version`, connection loss during commit, and reporting query verification.

## 13. Field Design Checklist

- [ ] Defined **missing**, **null**, **empty**, **default**, and normal values for the field.
- [ ] Clear contracts for POST, PUT, and PATCH; explicit rules on whether omitted fields stay untouched.
- [ ] Input parser/DTO preserves presence whenever business rules separate missing from null.
- [ ] Validation verifies types and domain meaning; never conflates `0` or `false` with missing.
- [ ] Java and SQL null/default rules align and are verified against the active ORM/driver and DBMS.
- [ ] Transactions and concurrency controls protect partial updates; never overwrite unrelated fields accidentally.
- [ ] Default provenance is persisted whenever distinguishing user-selected from system-assigned matters.
- [ ] Queries, `COUNT`, `COALESCE`, indexes, and reports preserve state semantics.
- [ ] Migrations/backfills never fabricate historical intent and include rollback/restore testing.
- [ ] Auditing, authorization, retries, and backups protect data against wrong edits or information loss.

**Remember:** **Missing field** means data was not supplied in the structure; **`null`** denotes an undefined/absent value per contract; **`""`** is a type-valid zero-length string; a **default** is a rule choosing a value when defined conditions hold. For persistence in Java, the key is preserving those distinctions until business logic decides to **keep, clear, set, or apply a default**, and then persisting consistently and verifiably.
