# Representing Keys, Null Values, and Optional Data

A record stored in a file typically consists of multiple named fields and values. For instance, a customer record might include an identifier, display name, email address, and phone number. To write and read records consistently, an application must specify which key identifies the record, which keys identify fields, whether duplicate keys are allowed, and how the absence of a value is represented.

Three states that are frequently confused are **an absent field**, **a null field**, and **an empty field**. They can carry distinct business meanings. If a format fails to distinguish these states, an application might inadvertently delete data, apply the wrong default, or overwrite information the user never intended to change.

In file-based durable storage systems, key and value conventions must remain stable across restarts, application upgrades, and backup/restore cycles. This lesson shows how to design those conventions in Java, connecting them to common formats such as JSON, Java Properties, and binary records.

After this lesson, you can:

- Distinguish record identifier keys from field-name keys.
- Design stable, unique keys with clear normalization and validation rules.
- Distinguish absent fields, nulls, empty strings, default values, and empty collections.
- Choose how to represent optional data in Java and file formats.
- Handle duplicate keys, invalid values, and legacy records missing fields.
- Design partial updates so "unchanged" differs from "clear value."

## 1. Keys and Values in a Record

A key-value structure pairs a key with a value. The key identifies a data item; the value holds its content. Example:

    id=customer-001
    name=Nguyen An
    email=an@example.test
    active=true

In this example, `name`, `email`, and `active` are field-name keys; the strings after `=` are values. `customer-001` is the value of the `id` field, which can serve as the record identifier.

Distinguish two kinds of keys:

- **Record identifier key:** identifies a specific record in a dataset, e.g., `customer-001`.
- **Field-name key:** identifies an attribute within a record, e.g., `email` or `createdAt`.

Both kinds have distinct scopes and rules. Record IDs must normally be unique within a store or business domain. Field names are usually defined by the schema and must remain stable across format versions.

### 1.1. A Key Is Not a Display Label

Never use display names, user-editable content, or file paths as long-term identifiers. Customer names can collide, change spelling, or vary by language. File paths can change when storage directories are reorganized. A stable ID keeps a record identifiable even after its display name or physical location changes.

For example, ID `customer-001` might live at `records/customer-001.json` today and in a partitioned directory later. The path is a storage location; the ID remains the business identifier.

### 1.2. Keys Must Have a Defined Uniqueness Scope

When designing keys, define the scope within which a key must be unique:

- Unique within a single file.
- Unique within a directory.
- Unique across the entire data store.
- Unique within a tenant, account, or business domain.

If an ID is unique only per tenant, a composite key may be `(tenantId, recordId)`. The format must store enough information to distinguish two records sharing the same `recordId` across different tenants.

Never assume a value that looks unique in small examples will stay unique as data grows. Define clear ID generation rules—such as UUIDs, scoped sequence numbers, or domain-issued codes.

## 2. Designing Stable Keys

A good key needs consistent rules for generation, validation, storage, and comparison. Answer these questions before putting a format into long-term use:

- Is the key required?
- Is the key case-sensitive or case-insensitive?
- Is leading/trailing whitespace allowed?
- Is Unicode allowed, and if so, which normalization form is used?
- Are there length limits or allowed character sets?
- Can a key change after the record is created?
- Are two keys considered equal by raw string comparison or normalized form?

### 2.1. Uniqueness and Immutability

Identifier keys should be assigned once and remain stable over the record's lifecycle. Do not change an ID merely because a user updates their name or email address. If a record is deleted and recreated, the business rules must specify whether the old ID can be reused or a new ID must be issued.

Field keys should also remain stable. For example, if a schema publishes `createdAt`, do not rename it to `creationDate` without a compatibility plan. When renaming is necessary, support reading both old and new names during a transition phase, then write using the canonical new name.

### 2.2. Case Sensitivity

`Email`, `email`, and `EMAIL` can be treated as three distinct keys or the same key depending on format rules. Pick one rule and enforce it consistently on both write and read.

If keys are case-insensitive, normalize before checking duplicates. For ASCII rules, lowercase with `Locale.ROOT`:

    String canonical = rawKey.toLowerCase(Locale.ROOT);

Never use the machine's default locale to normalize storage keys, as results can vary with system language settings. If keys contain Unicode, also define Unicode normalization and case-folding rules when case-insensitive matching is required.

### 2.3. Unicode and Whitespace Normalization

Two Unicode strings can look identical yet have different byte encodings. For example, an accented character can be represented as a precomposed code point or a base letter plus a combining mark. If keys support Unicode, the format should choose a canonical form like NFC and require all parties to apply the same rule.

Do not blindly `trim()` every key. Whitespace may be valid data in some domains. If business rules disallow leading/trailing whitespace, reject or normalize per the published contract, and detect cases where two distinct raw inputs collapse into the same normalized key.

Example of NFC normalization:

    String normalized = Normalizer.normalize(
        rawKey,
        Normalizer.Form.NFC
    );

Normalization can cause two inputs to become identical keys. Therefore, always check uniqueness after normalization.

### 2.4. Bounds and Character Sets

Formats should cap key length to prevent malformed data or untrusted input from inflating file sizes and processing costs. If keys are used in filenames, apply stricter rules because operating systems impose path separators, reserved names, and platform restrictions.

A simple ID rule might permit only ASCII letters, digits, and hyphens:

    private static final Pattern RECORD_ID =
        Pattern.compile("[A-Za-z0-9-]{1,64}");

    static void validateRecordId(String id) {
        if (id == null || !RECORD_ID.matcher(id).matches()) {
            throw new IllegalArgumentException("Invalid Record ID");
        }
    }

This is merely an example; real ID formats must follow domain requirements. If Unicode or other characters are required, define encoding and normalization explicitly.

### 2.5. Never Use Arbitrary Keys Directly as File Paths

Concatenating user-supplied keys directly into file paths can cause path traversal, writing into wrong storage areas, or filename collisions. For example, a key containing `../` can escape the root directory if unchecked.

Safer design:

1. Validate the ID against a restricted pattern.
2. Map the ID to a filename using a deterministic rule, or hash it if the key contains sensitive data or unsafe characters.
3. Resolve the path from a configured root directory.
4. Normalize and verify the resolved path remains inside the allowed storage directory.
5. Keep the original ID inside the record content for verification on read.

Do not use physical file paths as business keys. Filenames can change for partitioning or data migration.

## 3. Duplicate Keys and How to Handle Them

A record or file can contain the same key multiple times due to write bugs, bad imports, or improper concatenation. The format must define what readers do when encountering duplicate keys.

Possible policies:

- **Reject:** treat the data as invalid and fail.
- **Keep first occurrence:** ignore subsequent values.
- **Keep last occurrence:** later values overwrite earlier ones.
- **Group:** valid only if the schema allows multi-valued keys.

For single-valued fields in a record, rejecting duplicate keys is usually easiest to control. "Last-wins" policies can mask data corruption and make behavior dependent on read order.

When using `Map`, remember that `put` with an existing key overwrites the previous value. To detect duplicates:

    if (fields.containsKey(key)) {
        throw new IOException("Duplicate key: " + key);
    }
    fields.put(key, value);

In JSON, objects with duplicate member names may be handled differently across parsers. Some keep the last value, while others provide strict duplicate-rejection modes. If the format requires unique keys, configure the parser to reject duplicate keys or verify at the read layer before populating a `Map`.

## 4. Distinguishing Absent, Null, and Empty Values

This is the most critical point when representing optional data. A field can exist in several distinct states:

| State | Example | Possible Meaning |
| --- | --- | --- |
| Absent | No `email` key | Not supplied, unknown, or inapplicable per schema |
| Explicit null | `"email": null` | Field exists but currently has no value |
| Empty string | `"email": ""` | Value is a string of length 0 |
| Non-empty string | `"email": "a@example.test"` | Specific value present |
| Default/falsy value | `"active": false` | Field holds false; not equivalent to absent |
| Empty collection | `"tags": []` | Collection exists with zero elements |

These states are not interchangeable when business logic assigns distinct meanings to them.

### 4.1. Absent Does Not Mean Null

Absent means the key is not present in the record. Null means the key is present and its value is explicitly null. Example:

    {
      "id": "customer-001"
    }

versus:

    {
      "id": "customer-001",
      "email": null
    }

The two objects represent different states. The first gives no information about `email`; the second explicitly states `email` currently has no value per schema rules.

One application might define absent as "never provided" and null as "user cleared the value." Another might define absent as "use default." What matters is documenting the meaning and applying it consistently.

### 4.2. Null Does Not Mean the String `"null"`

In JSON, `null` is a literal with its own type:

    {"email": null}

The string `"null"` is four text characters:

    {"email": "null"}

These two values differ. Never use the string `"null"` as an implicit convention for missing values, because a user might enter that literal string as valid data.

### 4.3. Empty String Differs from Null

An empty string is a valid string value of length zero:

    {"middleName": ""}

Null means no value per schema:

    {"middleName": null}

If a middle name field is optional, business rules must decide whether empty strings are permitted. If not, the writer should reject or normalize according to clear rules rather than silently converting every empty string to null.

### 4.4. Zero, False, and Empty Collections Are Values

`0`, `false`, `[]`, and `{}` are normally valid values, not indicators that a field is missing.

Example:

    {
      "retryCount": 0,
      "active": false,
      "tags": []
    }

Treating any falsy value as "missing" destroys information. Check key presence separately from reading the value.

### 4.5. Unknown, Inapplicable, and Deleted

In complex domains, a field without a value can carry multiple meanings:

- Unknown: data has not been collected yet.
- Inapplicable: the field does not apply to this record.
- Deleted: previously had a value, actively removed by a user.
- Not provided: the sending source omitted this field.

Do not collapse all these meanings into a single null if the application must distinguish them. Use explicit states, reason codes, or a tagged-union structure.

## 5. Representing Optional Data in Java

### 5.1. Nullable References

In Java, reference variables can hold `null`. This is simple, but at the variable level it represents only two states: reference present or null. It cannot distinguish an absent input field from an explicit null.

Example:

    String email = null;

If the decoder assigns `null` for both absent fields and explicit nulls, the distinction is lost. When the difference matters, the decoder must inspect key presence before reading the value.

### 5.2. `Map` and `containsKey`

A `Map` can represent a key-value object. Since `HashMap` allows null values, `get` alone cannot separate an absent key from a key mapped to null:

    Map<String, String> fields = new HashMap<>();
    fields.put("email", null);

    String email = fields.get("email"); // null
    boolean present = fields.containsKey("email"); // true

    String phone = fields.get("phone"); // null
    boolean phonePresent = fields.containsKey("phone"); // false

Here, `email` is present with a null value; `phone` is absent. Always use `containsKey` when this difference matters.

Not all `Map` implementations allow nulls. For instance, `Map.of` and `ConcurrentHashMap` reject null keys or values. Do not depend on a specific implementation's behavior without documenting the data contract.

### 5.3. `Optional` for Potentially Absent Results

`Optional<T>` is useful at API boundaries, especially when a lookup may find no value:

    Optional<Customer> findCustomer(String id);

Callers must handle the absent case instead of accidentally dereferencing null.

However, `Optional.empty()` represents only one "no value" state. It cannot distinguish absent, explicit null, inapplicable, or deleted. If a format needs separate states, model them explicitly.

Do not assume every serialization library maps `Optional` identically. Check your serializer's configuration and contract, or map to DTOs with explicit representation rules before writing.

### 5.4. Modeling States Explicitly for Multi-Meaning Fields

When you need to distinguish absent, null, and a value, model the state explicitly instead of relying on a single nullable reference:

    enum FieldState {
        ABSENT,
        NULL_VALUE,
        VALUE
    }

    record FieldValue<T>(FieldState state, T value) {
        FieldValue {
            Objects.requireNonNull(state);
            if (state == FieldState.VALUE && value == null) {
                throw new IllegalArgumentException(
                    "VALUE must carry a non-null payload"
                );
            }
            if (state != FieldState.VALUE && value != null) {
                throw new IllegalArgumentException(
                    "Only VALUE may carry a payload"
                );
            }
        }
    }

Example usage:

    FieldValue<String> missing =
        new FieldValue<>(FieldState.ABSENT, null);
    FieldValue<String> cleared =
        new FieldValue<>(FieldState.NULL_VALUE, null);
    FieldValue<String> supplied =
        new FieldValue<>(FieldState.VALUE, "a@example.test");

This makes semantics explicit in code. You can add factory methods such as `absent()`, `nullValue()`, and `of(value)` to avoid passing mismatched pairs.

### 5.5. Distinguishing Unchanged from Clear in Partial Updates

An update request may require three operations:

- Keep the currently stored value.
- Assign a new value.
- Clear the current value.

If both "field omitted" and "null sent" decode to Java `null`, the application cannot know whether to retain or delete existing data.

Model update operations explicitly:

    enum UpdateKind {
        UNCHANGED,
        SET,
        CLEAR
    }

    record FieldUpdate<T>(UpdateKind kind, T value) {
        FieldUpdate {
            Objects.requireNonNull(kind);
            if (kind == UpdateKind.SET && value == null) {
                throw new IllegalArgumentException(
                    "SET requires a non-null value"
                );
            }
            if (kind != UpdateKind.SET && value != null) {
                throw new IllegalArgumentException(
                    "Only SET may carry a value"
                );
            }
        }
    }

This models an update command, not necessarily long-term storage. When applied, `UNCHANGED` leaves the existing field untouched; `SET` replaces the value; `CLEAR` removes or sets it to null per schema rules.

## 6. Representation in JSON

JSON supports objects with string member names and values of type string, number, boolean, null, array, or object. Thus, JSON can represent absent fields and null fields separately:

    {
      "id": "customer-001",
      "email": null,
      "middleName": "",
      "active": false,
      "tags": []
    }

In this example:

- `id` has a string value.
- `email` is present with value null.
- `middleName` is present with an empty string.
- `active` has value false.
- `tags` is an empty array.
- A field like `phone`, if omitted, is absent.

### 6.1. Defining Absent Field Semantics

A schema should specify whether each field is required and what absence means. Example:

| Field | Required? | Null Allowed? | When Absent |
| --- | --- | --- | --- |
| `id` | Yes | No | Invalid record |
| `email` | No | Yes | Not yet provided |
| `middleName` | No | No | No middle name declared |
| `active` | No | No | Defaults to `true` when reading older versions |
| `tags` | No | No | Treated as an empty list per schema |

These are illustrative rules. Never apply one blanket default meaning to every field. If absent `active` means `true` in an old schema while null is disallowed, the reader must handle those two cases differently.

### 6.2. Avoid Duplicate Keys

A JSON object should have unique member names. The following violates schemas requiring unique keys:

    {
      "email": "first@example.test",
      "email": "second@example.test"
    }

Do not rely on whether a parser chooses the first or last value. Writers must avoid emitting duplicate keys; readers handling untrusted data should reject duplicate member names if supported by the parser.

### 6.3. Per-Field Nullability

Just because JSON supports the `null` literal does not mean every field accepts null. A schema must specify:

- Required and non-nullable fields.
- Optional fields where absent is allowed but null is rejected.
- Nullable fields where explicit null is allowed.
- Optional and nullable fields where both absent and null have defined meanings.

Readers must check value types. For instance, an `amount` field might be required to be numeric; receiving null or a string should reject the data rather than defaulting to zero.

## 7. Representation in Java Properties

`java.util.Properties` fits simple string key-value configuration. It has no distinct null type and stores only string keys and string values via `setProperty`/`getProperty`.

Example:

    Properties properties = new Properties();
    properties.setProperty("record.email", "");
    properties.setProperty("record.active", "false");

    boolean hasEmail = properties.containsKey("record.email");
    String email = properties.getProperty("record.email");

    boolean hasPhone = properties.containsKey("record.phone");
    String phone = properties.getProperty("record.phone");

Here, `record.email` is present with an empty string. `record.phone` is absent. `getProperty` returns null when the property is not found, while an empty value remains a valid string.

### 7.1. The String `"null"` Is Just Text

If you write:

    properties.setProperty("record.email", "null");

the retrieved value is the four-character string `null`, not a null value. If null must be represented, define a convention such as a state property:

    record.email.state=NULL

or choose a format with native nulls such as JSON. Never use a bare `"null"` sentinel if users might enter that exact string without escaping or state separation.

### 7.2. `containsKey` and `defaults`

`Properties` can be constructed with a `defaults` object. `getProperty` can return values from defaults when the key is missing from the current table, whereas `containsKey` checks keys stored directly in the current object.

When you need to know whether a user declared a key in the current config file, understand the difference between inherited defaults and directly stored entries. Do not assume a non-null `getProperty` result always means the key appeared in the current file.

## 8. Representation in Binary Formats

In binary records, each field is typically represented with a field tag, state, length, and payload. Two common designs are:

- Absent fields are omitted entirely from the record; null fields have an entry with state NULL.
- Every field is present in a fixed layout and carries a state byte distinguishing null from value.

For example, a TLV (type/tag, length, value) layout might define:

| Component | Meaning | Example |
| --- | --- | --- |
| Tag | Field code | `0x0002` for email |
| State | Field state | `0` for null, `1` for value |
| Length | Payload byte count | `12` |
| Value | Value bytes | UTF-8 bytes of email |

In this design, absent means no entry has the email tag; null means an entry exists with state `0` and no payload; a value means an entry exists with state `1`, valid length, and corresponding payload.

If using a sentinel byte such as `0xFF` to denote null in a byte field, ensure `0xFF` cannot be a valid value or provide escaping. A dedicated state marker is usually clearer and more extensible.

For variable-length fields, always validate length before allocating or reading payloads. Never trust lengths read from potentially corrupted or untrusted files.

## 9. Default Values and Schema Evolution

When a schema evolves, older records may omit newly added fields. Readers must define compatibility rules for interpreting that data.

For example, version 1 lacks `active`; version 2 adds `active`:

| State Read | Example Schema Rule |
| --- | --- |
| Field absent in version 1 | Default to `true` |
| `active: true` in version 2 | Active |
| `active: false` in version 2 | Suspended |
| `active: null` | Invalid |

Default values are interpretation rules, not necessarily writes back to the file upon read. If you want to standardize old data, run a controlled migration that remains recoverable if interrupted.

### 9.1. Do Not Arbitrarily Change the Meaning of Absent

If version 1 defines absent as `true`, do not let version 3 interpret that same legacy data as `false` without a version or migration distinguishing them. Otherwise, the same file produces different business outcomes depending on the application version.

### 9.2. Distinguish Default from Null

Suppose `retryCount` defaults to `3`:

- Absent may mean use default `3`.
- Null may be rejected because a retry count cannot lack a value.
- `0` is a valid value meaning do not retry.

Never use `0` to stand in for absent if the domain must distinguish "unconfigured" from "explicitly configured to zero."

### 9.3. Store Defaults or Apply on Read?

Two strategies exist:

- **Default on read:** keep legacy records unchanged and apply default values when converting to the current in-memory model.
- **Migrate on write:** read legacy records, populate new fields, and write back in the new version.

Defaulting on read reduces risk of unintended file modification, though readers must maintain compatibility logic. Migration makes stored data uniform, but requires backups, atomic writes, version checks, and mid-migration failure recovery.

## 10. Example: Modeling a Customer Record

Suppose an application stores customers with these rules:

- `id` is required, non-null, and unique.
- `email` may be absent if never provided.
- `email` may be explicitly null if the user cleared their address.
- `displayName` must be a non-blank string if present.
- `active` defaults to `true` when absent in legacy data.

A valid JSON record could be:

    {
      "id": "customer-001",
      "email": null,
      "displayName": "Nguyen An",
      "active": true
    }

Another JSON record where email was never supplied:

    {
      "id": "customer-002",
      "displayName": "Tran Binh"
    }

These two records carry different meanings for email. If the decoder uses only a nullable `String email` without checking key presence, that distinction vanishes.

### 10.1. Validating Required Keys

    static String requireNonBlank(Map<String, Object> fields, String key)
            throws IOException {
        if (!fields.containsKey(key)) {
            throw new IOException("Missing required field: " + key);
        }

        Object value = fields.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IOException("Invalid field: " + key);
        }
        return text;
    }

This snippet uses pattern matching for `instanceof`, suitable for Java 16+. For earlier versions, check the type and cast in a separate step.

### 10.2. Reading Optional Fields While Preserving Null Distinction

    static FieldValue<String> readOptionalString(
            Map<String, Object> fields,
            String key) throws IOException {

        if (!fields.containsKey(key)) {
            return new FieldValue<>(FieldState.ABSENT, null);
        }

        Object value = fields.get(key);
        if (value == null) {
            return new FieldValue<>(FieldState.NULL_VALUE, null);
        }
        if (value instanceof String text) {
            return new FieldValue<>(FieldState.VALUE, text);
        }
        throw new IOException("Invalid data type for " + key);
    }

This method assumes the parser built `Map` without losing duplicate keys. If the parser silently overwrites duplicates, configure or check before this stage to catch them.

## 11. Rules When Writing and Updating Records

Before writing a record, check:

1. Required identifier keys are present and valid.
2. No duplicate keys exist after normalization.
3. Each field has the expected data type.
4. Nulls appear only where permitted by schema.
5. String and payload lengths are within limits.
6. Absent fields follow schema rules, never silently converted to zero or empty strings.

When updating, distinguish full record replacement from partial update:

- **Full replacement:** the new record describes the complete post-update state; absent may mean omitting the field per schema.
- **Partial update:** absent normally means unchanged; null may mean clear; a value means replace.

Do not mix both modes in the same API without explicit rules. A common bug is accepting a partial update object lacking fields and serializing it as a full record, losing omitted fields.

After validation, write data using the store's safe write protocol: construct new content, write to a temporary file, check errors, sync when required, and replace the target via supported mechanisms. Null/absent rules protect record semantics; atomic write protocols protect replacing that content during failures.

## 12. Testing Key and Optional-Data Rules

Tests should cover valid values, boundary cases, and invalid inputs.

### 12.1. Testing Keys

- Valid keys at minimum and maximum lengths.
- Null, empty, or whitespace-only keys.
- Keys containing path separators or forbidden characters.
- Two keys differing in case that collide after canonicalization.
- Two visually identical Unicode strings with different byte encodings.
- Duplicate keys within a record or within the defined uniqueness scope.

### 12.2. Testing Null and Optional States

- Absent field.
- Present field with null.
- Present field with empty string.
- Present field with literal `"null"`.
- Present field with zero or false.
- Empty collection vs. absent collection.
- Required field missing or null.
- Non-nullable field given null.

### 12.3. Round-Trip Testing

For each valid state, write the record, read it back, and assert both value and presence state. Do not check only `get(key)`, because absent and null can both return null.

A test can assert separately:

    assertFalse(decoded.containsKey("phone"));
    assertTrue(decoded.containsKey("email"));
    assertNull(decoded.get("email"));
    assertEquals("", decoded.get("middleName"));

These assertions verify three distinct states: `phone` absent, `email` null, and `middleName` an empty string.

### 12.4. Schema Compatibility Testing

Retain fixtures from older versions and verify the current reader applies expected defaults. Whenever null or absent rules change, maintain fixtures per version to catch unintended semantic drift.

## 13. Principles to Remember

- Separate record IDs from field names; both need uniqueness and stability rules within their own scopes.
- Explicitly define key case sensitivity, Unicode normalization, whitespace, lengths, and allowed character sets.
- Normalize before checking duplicates, without undocumented implicit normalization.
- Never use user-supplied keys directly as file paths.
- Reject duplicate keys if the schema requires each field to appear at most once.
- Distinguish absent, null, empty string, zero, false, and empty collections.
- In a `Map`, use `containsKey` to distinguish absent keys from null values.
- `Optional.empty()` does not automatically represent every business field state.
- `Properties` stores only string values; `"null"` is not a null value.
- In JSON, absent and null are distinct; define nullability per field.
- In binary records, use explicit state bytes or tags to separate null from values.
- Define default values per version and never silently change the meaning of legacy data.
- Separate full replacement from partial updates; absent can carry different meanings in each mode.
- Round-trip test both values and presence states, alongside malformed inputs and duplicate keys.

When keys and optional states are explicitly defined, records can be read back consistently without losing business meaning. This forms the foundation for formats to evolve across versions, support partial updates, and protect data during backups and recovery.
