# Adding Optional Fields and Defining Default Values

File formats often need to outlive a single version of a program. A new version may need to add fields such as `preferredLanguage`, `compressionEnabled`, or `retentionDays`, while files written by older versions must still remain readable. The safe approach is to decide whether the new field is required, specify a default value when the field is absent, and preserve the meaning of existing data.

An optional field is not simply a nullable Java field. In persisted data, at least three states must be distinguished: the field does not appear, the field appears with a `null` value if the format permits, and the field appears with a concrete value. Each state can carry a different business meaning. Defaults should only be applied according to defined rules rather than guessed from empty values or the current environment.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module: designing durable file-based storage in Java via `Path`, `Files`, record formats, and directory organization. Adding optional fields must coordinate with versioning, integrity checks, migration, atomic writes, backup, and recovery so a new program can read old data without silently changing its meaning.

After this lesson, learners can:

- Distinguish required fields, optional fields, nullable fields, and absent fields.
- Define stable defaults for data written by older versions.
- Determine reader/writer compatibility when upgrading or rolling back a program.
- Add fields to JSON, binary records, or tagged formats without breaking old data.
- Decide whether defaults are applied at read time or materialized via migration.
- Preserve unknown fields when an older version reads and rewrites a newer file.
- Write Java code to distinguish absent, null, and value states.
- Test old files, new files, mistyped fields, defaults, and migrations.

## 1. Why Are Optional Fields Needed?

Suppose version 1 stores configuration:

    {
      "theme": "light",
      "notificationsEnabled": true
    }

Version 2 needs to add `preferredLanguage`. If every old file were forced to contain the new field, the application would reject valid files written before the field existed.

An optional field allows new readers to understand old files by applying a published default:

    {
      "theme": "light",
      "notificationsEnabled": true
    }

A version 2 reader can interpret this file as if `preferredLanguage` had the value `"vi"` if the schema contract specifies that as the default for an absent field.

Crucially, the default must be part of the data contract. If each program version picks a different default on its own, the same file can take on different meanings after each upgrade.

## 2. Distinguishing Required, Optional, Nullable, and Absent

The following concepts are not synonymous:

| Concept | Meaning |
| --- | --- |
| Required field | A valid file must contain this field |
| Optional field | A file may omit the field; the reader has a rule for handling its absence |
| Nullable field | The field may appear with a `null` value if the format allows |
| Absent field | The field is completely missing from the stored data |
| Default value | Value the reader uses when the conditions for applying a default are met |

Example with `preferredLanguage`:

- Absent: the old file never stored a language choice; the reader uses the default `"vi"`.
- Present `"en"`: the user chose English; the reader must keep `"en"`.
- Present `null`: only valid if the schema gives `null` an explicit meaning, such as "auto-select from profile". If `null` is disallowed, the reader must report a data error.

Do not use `null` as another way of writing "absent field" unless the format defines it that way.

## 3. Choosing the Meaning of a Default Before Adding a Field

Before changing a schema, answer:

1. When reading an old file without the field, what value is used?
2. Is the default stable over the lifetime of the format?
3. Is the default a valid value for all old records?
4. Can users actively set the field to `null` or empty?
5. When rewriting the file, must the default be stored explicitly?
6. Might an older program read the new file after it has been rewritten?

Examples:

| Field | Proposed default | Reason |
| --- | --- | --- |
| `notificationsEnabled` | `true` | Preserves old default behavior |
| `retentionDays` | `30` | Published retention policy |
| `preferredLanguage` | `"vi"` | Default application locale |
| `compressionEnabled` | `false` | Old files were written uncompressed |
| `createdAt` | Do not synthesize on read | Cannot infer a reliable original timestamp |

Do not set a default for a field just to get a value so code runs. A wrong default can turn incomplete data into seemingly valid data and hide errors.

## 4. Defaults Must Be Stable and Deterministic

Defaults for durable data should be deterministic: the same old file must be interpreted under the same rule on every machine and on every read.

Generally safe defaults:

- Constants published in the schema, such as `false`, `30`, or `"vi"`.
- Enum constants with stable meanings.
- Empty values if the schema explicitly states empty means no elements.
- A default derived from another field only when that rule is versioned and does not depend on external state.

Avoid defaults that vary with time or environment:

- `Instant.now()` for a missing `createdAt` field.
- A new random UUID on every read.
- Locale or timezone taken from the host machine.
- Values read from environment variables that may change across deployments.
- Values fetched from remote configuration not stored alongside the data.

If you need to record when migration happened, create a `migrationTimestamp` field in the migration record or audit log. Do not pretend it is the original creation time of the data.

## 5. Defaults Are Part of the Schema Contract

Suppose schema version 2 specifies that an absent `retentionDays` means 30. Later, version 3 wants the new default to be 90.

If you merely change the constant in code, an old file missing the field would be interpreted as 30 in version 2 but as 90 in version 3. That changes the meaning of data without any write operation.

There are three ways to handle this:

1. Keep the old default immutable for all files belonging to the old schema version.
2. Increment the schema version and run a migration to write the new value explicitly into files.
3. Use version-specific defaults: e.g., schema 2 missing the field is 30, schema 3 missing the field is 90.

The third approach is only safe if files carry an explicit schema version and readers understand the exact rules per version. Do not infer schema version from file modification dates or the running application version.

## 6. Read-Time Default vs. Write-Time Materialization

There are two main strategies:

**Read-time default**

- Leave old files intact.
- The reader detects an absent field and returns the default in the model.
- No migration needed just to add the field.

The advantage is fewer file rewrites and easier rollback. The drawback is that files still lack the explicit value; different readers must agree on the default.

**Write-time materialization during migration/write**

- Old data is parsed according to its schema.
- Migration adds the field with the defined default.
- Writes a new file under the new schema version.
- Publishes the new file via atomic replace or a generation pointer.

The advantage is that the new state is stored explicitly. The drawback is having to write data, needing backups, and potentially making new files unreadable to old programs.

Do not automatically rewrite every file just because a reader encounters an absent field. Only migrate when there is a reason and a safe write transaction.

## 7. Example JSON Schema Before and After Adding a Field

Schema version 1:

    {
      "schemaVersion": 1,
      "theme": "light",
      "notificationsEnabled": true
    }

Schema version 2 adds an optional field:

    {
      "schemaVersion": 2,
      "theme": "light",
      "notificationsEnabled": true,
      "preferredLanguage": "vi"
    }

A schema version 1 file can still be valid when opened by a version 2 reader. The reader uses `"vi"` as the default if the field is absent per schema 1's contract.

When writing a schema version 2 file, the writer can write the field explicitly or omit it if the format specifies omission equals default. Pick a single canonical representation to reduce unnecessary diffs between files.

## 8. Do Not Confuse Absent with Empty

Some fields have valid empty values:

- String `""`.
- List `[]`.
- Map `{}`.
- Number `0`.
- Boolean `false`.

These values are not synonymous with an absent field.

Example `notificationsEnabled`:

| Data | Interpretation |
| --- | --- |
| Field absent | Use schema default, which may be `true` |
| `true` | Notifications enabled |
| `false` | User explicitly disabled notifications |
| `null` | Only valid if the schema defines it separately; otherwise error |

If code uses `Boolean.TRUE.equals(value)` without checking presence, absent and explicit `false` may collapse into one state. That can alter user choices.

## 9. Distinguishing Absent, Null, and Value in Java

`Optional<T>` is useful for APIs, yet a single `Optional.empty()` cannot represent both absent and explicit `null` if the format distinguishes those two states.

A simple decoded result type:

    record DecodedField<T>(boolean present, T value) {}

Convention:

- `present == false`: field absent.
- `present == true && value == null`: field present with `null`.
- `present == true && value != null`: field has a value.

For Java 8 or Java 11, replace `record` with a standard immutable class.

Function applying defaults:

    static String resolveLanguage(DecodedField<String> field) {
        if (!field.present()) {
            return "vi";
        }
        if (field.value() == null) {
            throw new IllegalArgumentException(
                "preferredLanguage does not allow null"
            );
        }
        return validateLanguage(field.value());
    }

Do not use `Optional.ofNullable()` at the parse layer if you need to preserve the difference between absent and explicit `null`. Keep presence information until schema policy has been applied.

## 10. Parsing JSON with Presence Checks

JSON objects allow checking whether a field appears. Illustrative example using a JSON tree API with `has` and `get` methods:

    JsonNode root = parseJson(bytes);

    String language;
    if (!root.has("preferredLanguage")) {
        language = "vi";
    } else {
        JsonNode node = root.get("preferredLanguage");
        if (node == null || node.isNull()) {
            throw new IOException(
                "preferredLanguage is present but null"
            );
        }
        if (!node.isTextual()) {
            throw new IOException(
                "preferredLanguage must be a string"
            );
        }
        language = validateLanguage(node.textValue());
    }

`JsonNode` is a type commonly found in Jackson; the corresponding dependency and version must be declared in the project. With other JSON libraries, use equivalent APIs to distinguish missing nodes from explicit `null`. Do not assume all libraries share identical semantics.

## 11. Adding Fields in Tagged Binary Formats

TLV or field-number formats can add new fields that old parsers skip:

    [field-id][wire-type][length][value]

Example:

    field 1: theme
    field 2: notificationsEnabled
    field 3: preferredLanguage

An old parser unfamiliar with field 3 can skip it by length if the format defines the field as non-critical and the parser understands framing. A new parser that does not see field 3 applies the default.

Important rules:

- Used field IDs must not be reused for different meanings.
- Wire types must remain stable or have migrations.
- Unknown fields must be skipped by their exact length.
- Unknown critical fields must cause the parser to reject.
- Field lengths must be validated before allocating memory.

Do not insert fields into the middle of a positional record lacking length/version. If an old parser assumes byte N is field X, inserting a new field in the middle shifts all subsequent fields.

## 12. Adding Fields in Positional Records

If a format uses a fixed layout:

    [version][id][status][amount]

Do not arbitrarily change it to:

    [version][id][preferredLanguage][status][amount]

Old parsers will read `preferredLanguage` as `status` and misinterpret everything after it.

Options:

- Append the field at the end and use version/header length to tell whether the field exists.
- Switch to TLV or length-prefixed records.
- Create a new format version with its own parser.
- Use an extension area with explicit size and rules.

For fixed-width records, reserved bytes can be set aside upfront if the original format defined them. Do not commandeer reserved bytes when the contract does not allow it.

## 13. Reader and Writer Compatibility Matrix

Adding fields requires evaluating both new and old programs:

| Writer | Reader | Outcome to determine |
| --- | --- | --- |
| V1 does not write field | V2 reads | V2 applies default |
| V2 writes field with value | V2 reads | Preserves written value |
| V2 writes absent field | V2 reads | Applies schema default |
| V2 writes field | V1 reads | Safe only if V1 can skip unknown fields or file is downgraded |
| V1 reads V2 file and rewrites | V2 reads | Risk of losing unknown fields if V1 does not preserve them |
| V2 migrates V1 file | V1 backup / V2 reads | New file valid; old copy retained for rollback |

Backward compatibility usually refers to new readers reading old files. Forward compatibility refers to old readers handling new files. Do not assume supporting backward compatibility implies supporting forward compatibility.

## 14. Unknown Fields and Data-Loss Risk on Downgrade

Suppose V2 writes:

    {
      "theme": "dark",
      "preferredLanguage": "en"
    }

V1 does not understand `preferredLanguage`. If V1 parses into a model containing only `theme` and then serializes back out, the new field may be deleted.

This is a destructive downgrade. There are three approaches:

1. Refuse to write files with a version higher than the reader's.
2. Retain unknown fields in an extension map and write them back intact.
3. Allow downgrade only through an intentional migration with backups and warnings about dropped fields.

If unknown fields must be preserved, keep the name/ID, wire type, and raw encoded value as needed. Parsing and re-serializing via the old model can lose original encodings or unknown metadata.

## 15. Writing Defaults and Canonical Representation

If a field has a default of `false`, a writer can:

- Always write `false` explicitly.
- Omit the field when its value equals the default.

Both approaches can be valid if the schema specifies them. However, writers and readers must agree on:

- Whether omission means default.
- Whether explicit `false` remains `false`.
- Whether explicit `null` is valid.
- Whether presence must be preserved to distinguish "not chosen" from "chose default".

If business logic needs to know whether a user actively chose a value, storing only the value is insufficient. A presence/selection marker or a separate three-state representation is needed.

Canonical representation keeps hashes and diffs stable. For example, if writers always materialize defaults, two semantically identical files will have fewer differences caused by omission. Conversely, omission saves space but requires readers to understand the contract accurately.

## 16. Defaults Derived from Other Fields

Some defaults can be derived from existing fields:

- `displayName` defaulting from `username`.
- `compressionEnabled` defaulting based on format version.
- `retentionDays` defaulting based on record type.

Derivation rules must be:

- Deterministic.
- Explicitly documented in the schema version.
- Based solely on validated data.
- Independent of unpersisted environment variables.
- Ordered explicitly during migration if the source field can also be absent.

Example:

    static String resolveDisplayName(
            DecodedField<String> displayName,
            String username) {
        if (displayName.present()) {
            if (displayName.value() == null) {
                throw new IllegalArgumentException(
                    "displayName does not allow null"
                );
            }
            return displayName.value();
        }
        return username;
    }

If `username` is also absent, handle it according to a separate required/default rule. Do not invent an empty string just to avoid errors.

## 17. Defaults for Collections and Mutable Objects

Do not share a mutable default across multiple objects:

    // Avoid: multiple records share the same list instance
    static final List<String> DEFAULT_TAGS = new ArrayList<>();

Instead, use an immutable empty value or create a fresh copy:

    static List<String> defaultTags() {
        return List.of();
    }

`List.of()` is available from Java 9. With Java 8, use `Collections.emptyList()` for unmodifiable collections or construct `new ArrayList<>()` if the model requires its own mutable list.

An empty collection is only a valid default if the schema defines it as "no elements". If absent means "not loaded" while empty means "loaded with no results", the two states must be kept distinct.

## 18. Defaults Must Not Mask Corruption

An absent field can be valid in an old schema. However, a field missing due to mid-file truncation is corruption, not an optional field.

Framing must be checked before applying defaults:

1. Verify file header and declared length.
2. Verify payload/record boundaries.
3. Verify checksum.
4. Parse the list of present fields.
5. If the record is complete yet lacks the optional field, apply the default.
6. If the record is truncated or fails checksum, reject the record/file and enter recovery.

Do not treat an unexpected EOF as "optional field, so skip". Only omissions within a complete, verified record are eligible for defaults.

## 19. Schema Migration When Materializing Defaults Explicitly

A migration can turn a schema 1 file into schema 2:

    schemaVersion: 1
    theme: light

After migration:

    schemaVersion: 2
    theme: light
    preferredLanguage: vi

Workflow:

1. Read the old file in read-only mode.
2. Verify format version, length, and checksum.
3. Parse under schema 1.
4. Apply the defined schema 1 defaults.
5. Build the schema 2 model.
6. Write a temporary file / new generation.
7. Re-read and validate using the schema 2 parser.
8. Publish via atomic replace or `CURRENT` pointer.
9. Retain the old file/backup per retention policy.

Do not edit `schemaVersion` in the header while leaving the old payload unchanged. The new version may only be written after the content has been properly converted.

## 20. Java Example: Immutable Migration

Example using simple models:

    record SettingsV1(String theme, boolean notificationsEnabled) {}

    record SettingsV2(
        String theme,
        boolean notificationsEnabled,
        String preferredLanguage
    ) {}

    static SettingsV2 migrate(SettingsV1 old) {
        String language = "vi";
        return new SettingsV2(
            validateTheme(old.theme()),
            old.notificationsEnabled(),
            language
        );
    }

Both `record` declarations use Java 16+ syntax. For Java 8 or Java 11, use regular immutable classes. The example assumes schema 1 had no language field and the schema 1 default is fixed as `"vi"`.

The migration does not write directly to the source file. The caller serializes `SettingsV2` to a temp file, forces, validates, and publishes. If migration fails, the V1 file remains intact.

## 21. Changing Defaults Without Silently Altering Old Data

Suppose the initial default for `compressionEnabled` is `false`, and a later version wants the default to be `true`.

You should not change a global constant and let all files lacking the field receive `true`. Instead:

- Schema 1: absent means `false`.
- Schema 2: writer explicitly writes `true`/`false`.
- Schema 1 to 2 migration writes `compressionEnabled=false` for old data.
- New schema 2 files can use `true` as the default UI value for new records if that is a separate policy.

Distinguish the default used to interpret historical data from the default used for new records. They may differ, yet must be named and versioned separately.

## 22. Adding Fields When Multiple Writers Are Active

During a rolling upgrade, V1 and V2 may write to the same store concurrently. Determine:

- Does V1 ignore the new field when reading?
- Does V1 preserve unknown fields when rewriting?
- Can V2 read V1 files currently being updated by V1?
- At what point does V2 start writing a format V1 cannot read?
- Will rolling back V2 cause V1 to overwrite and lose the new field?

A safe rollout is typically phased:

1. Deploy compatible readers first while writers still write the old format.
2. Verify all running readers understand the new format or preserve unknown fields.
3. Enable writers to emit the new field.
4. Monitor parse and migration errors.
5. Only retire old format support after data has been migrated and backed up.

If compatibility cannot be guaranteed during a rolling upgrade, use a maintenance window or separate stores/generations by version.

## 23. Versioning Records in Append-Only Logs

When new fields are added to log records, each record should carry a type/version or schema ID. The parser can choose the decoder by version:

    recordType = 4
    recordVersion = 2
    payloadLength = 128

V1 records lack the new field; the V2 decoder applies the V1 default. V2 records contain the explicit field. Do not alter how V1 records are interpreted just because the new decoder uses a different default.

If the log needs to replay across multiple versions, keep decoders for versions within retention or run a migration producing a new log/generation. Truncate old records only after a new snapshot/checkpoint has been durably published and policy permits.

## 24. Versioning Snapshots and Manifests

Snapshots and manifests also need their own schema versions. Adding fields like `compressionAlgorithm`, `encryptionKeyId`, or `appliedThroughLsn` must have default rules:

- What does an absent field in an old snapshot mean?
- Can it be inferred from the format version?
- Are any fields required starting from a specific version?
- If a reader does not understand a critical field, may it open the snapshot?
- Does snapshot migration require replaying the log again?

Do not use defaults to fabricate checkpoints. If an old snapshot lacks an applied position and it cannot be safely inferred from the manifest/log, use the appropriate recovery path rather than guessing.

## 25. Validating Defaults Before Writing

Defaults only help interpret old files; the writer must still validate the final value before persisting:

- Correct data type.
- Value within allowed domain.
- Supported enum.
- String normalized per schema rules.
- Collection within size limits.
- Related fields satisfy cross-field invariants.

For example, `retentionDays` must be within `1..3650`. If the field is absent and the default is 30, 30 is valid. If the file explicitly writes 0, do not replace it with 30 unless the schema defines 0 as a sentinel.

## 26. Testing Compatibility and Defaults

Keep golden fixtures produced by each version:

| Fixture | New reader | Expected result |
| --- | --- | --- |
| V1 missing optional field | V2 | Uses defined V1 default |
| V2 with field value | V2 | Preserves written value |
| V2 absent field | V2 | Uses V2 schema default |
| V2 explicit null field | V2 | Accepts or rejects per contract |
| V2 mistyped field | V2 | Reports validation error |
| V1 truncated file | V2 | Reports corruption, does not apply default |
| V1 bad record checksum | V2 | Rejects record/file |
| V2 unknown field | V1 | Skips or rejects per compatibility policy |
| V2 read and rewritten by V1 | V2 | Unknown fields must be kept or operation rejected |
| Migration V1 → V2 | V2 | Valid output, source unchanged |

In addition to fixtures, test properties:

- Reading and rewriting does not change field meanings.
- Defaults do not vary across reads.
- Explicit `false`/`0`/empty is not replaced with default.
- Unknown fields are preserved if required by the format.
- Repeated migrations do not produce different results or run twice unintentionally.
- Crashing mid-migration does not lose the source file.

## 27. Testing Migration and Atomic Publish

Inject faults at these points:

1. After reading the source file.
2. After applying defaults to the model.
3. While serializing the new file.
4. After forcing the temp file.
5. After output validation.
6. Before atomic replace / `CURRENT` update.
7. After publish but before cleanup.

Expected outcomes:

- Source file remains readable if publish has not committed.
- Partial temp files are never treated as the active file.
- Pointer only references a validated generation.
- Recovery can determine whether migration has committed.
- Never have a new `schemaVersion` with a payload still in the old layout.

## 28. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating absent the same as null | Loss of field meaning | Preserve presence information |
| Treating absent the same as false/0/empty | Loss of explicit choice | Distinguish absent and value |
| Changing defaults globally | Old files change meaning on read | Version defaults or migrate |
| Using current time as default | Each read yields a different result | Use deterministic default or separate migration timestamp |
| Deserializing before checking framing | May read partial/corrupted files | Validate length/checksum first |
| Inserting fields into middle of positional record | Old parser offsets shift | Append at end or create new format version |
| Reusing field IDs | Old reader misinterprets data | Never reuse IDs |
| Dropping unknown fields on rewrite | Downgrade loses data | Preserve raw fields or reject writes |
| Automatically rewriting on read | Read path mutates data | Separate migration into an explicit operation |
| Equating historical default with new-record default | New policy alters old data meaning | Define the two policies separately |

## 29. Checklist for Adding an Optional Field

- [ ] Determine whether the field is required, optional, nullable, or three-state.
- [ ] Choose a non-conflicting field name/ID and wire type.
- [ ] Define business meaning and value domain.
- [ ] Choose a deterministic default stable per schema version.
- [ ] Clearly specify absent, null, empty, and explicit default.
- [ ] Decide whether the default applies on read or via migration.
- [ ] Check backward and forward compatibility.
- [ ] Define how unknown fields are handled on downgrade.
- [ ] Do not alter positional layouts without versioning.
- [ ] Validate file framing/checksum before applying defaults.
- [ ] Keep source and backup during migration.
- [ ] Write new files via temp/generation and atomic publish.
- [ ] Test golden files from old and new versions.
- [ ] Inject faults during migration and publish.
- [ ] Monitor version, default, and migration errors in production.

Safely adding optional fields requires a clear contract for presence, null, defaults, and versions. When defaults are fixed per schema, parsers verify framing before applying them, writers preserve unknown fields or reject downgrades, and migrations are published atomically, a program can extend its file format while preserving the meaning of data saved by previous versions.
