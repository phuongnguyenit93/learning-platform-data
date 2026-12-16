# Adding, Removing, and Renaming Data Fields

## Learning Objectives

After this lesson, you will be able to:

- Explain why **adding, removing, or renaming a field** can affect multiple application versions, APIs, stored data, and in-flight messages.
- Distinguish between **backward compatibility**, **forward compatibility**, and **full compatibility**, and evaluate specific reader/writer combinations.
- Distinguish the three states **absent field**, **field with null value**, and **field with default value**, even when `0` or an empty string carries business meaning.
- Design **additive** changes, handle optional fields, declare default values, and manage deprecated fields.
- Understand why **renaming** is typically treated as **adding the new field and then removing the old field**, and when dual-reading old/new names, dual-writing, or aliases are required.
- Apply the **expand → migrate → contract** cycle across APIs, databases, events, and historical data without forcing all components to upgrade simultaneously.
- Separate the **wire schema**, **storage schema**, and **internal data model** so DOP, SoA, ECS, and batch kernels do not depend on external field names.
- Write compatibility tests, boundary data checks, backfill, rollback, and monitoring to safely decide when to drop an old field.

This lesson belongs to the **Schema Evolution** chapter of **DATA_ORIENTED_PROGRAMMING**. The module focuses on a data-centric programming mindset: transparent contracts, minimizing uncontrolled mutable state, separating processing from representation, and considering memory layout, locality, ECS, batch processing, and SIMD. A durable data contract ensures transformations do not need to change every time an external API adds, removes, or renames a field.

## 1. The Problem: Why Does Renaming One Field Break Multiple Systems?

Suppose a learning platform has an API that returns learner progress data:

~~~json
{
  "studentId": "S-101",
  "fullName": "Nguyễn Minh An",
  "progressPercent": 65,
  "legacyNickname": "An"
}
~~~

This is **version V1**. A team wants to:

1. Rename **fullName** to **displayName** because a display name is not necessarily a legal full name.
2. Add **locale** to support a multilingual interface.
3. Remove **legacyNickname** because it is no longer used.

If the API is replaced directly with:

~~~json
{
  "studentId": "S-101",
  "displayName": "Nguyễn Minh An",
  "progressPercent": 65,
  "locale": "vi-VN"
}
~~~

then an older mobile app still reading **fullName** may encounter a missing field or fail. A reporting consumer might still rely on **legacyNickname**. A newly deployed service reading **displayName** may fail to understand V1 events sitting in a queue or historical files.

The problem is not the rename operation in an editor. The problem is that **multiple components may read and write data under different contracts and at different times**.

### 1.1. Three Types of Schemas to Distinguish

~~~text
External API / event payload (wire schema)
                    |
               Decode & validate
                    |
                    v
            Canonical data model
                    |
              Transform / batch
                    |
                    v
             Storage projection
                    |
                    v
             Database / file
~~~

A field name can appear in:

- **Wire schema:** JSON/Avro/Protobuf sent over an API, message, or file.
- **Storage schema:** SQL columns, documents in a data store, Parquet/CSV, or a schema registry.
- **Internal model:** records, dataclasses, components, SoA columns, and in-memory computations.

These three layers can be mapped to one another and **do not have to use the same names**. Separating them prevents a change at an external boundary from rippling through all hot-path processing code.

## 2. A Schema Is a Contract, Not Just a Set of Field Names

A field has many important attributes:

| Attribute | Question |
|---|---|
| **Field name or ID** | How do other components identify the field? |
| **Data type** | String, number, boolean, list, nested object, or union? |
| **Is it required?** | Is omitting the field allowed? |
| **Is it nullable?** | If the field is present, is a null value valid? |
| **Default value** | Who applies the default, when, and by what rules? |
| **Semantics** | What units, range, and business meaning does the field have? |
| **Constraints** | Length, uniqueness, allowed values, relationships with other fields? |
| **Access permissions** | Does the field hold sensitive data or have retention policies? |
| **Lifecycle** | Active, deprecated, read-only for compatibility, or removed? |
| **Format** | Which encoding, timezone, byte order, or serialization rules apply? |

For example, an integer **progressPercent** also requires a **0–100** contract; using `0` as a code for "no data yet" is inaccurate if a learner has genuinely completed 0%.

### 2.1. Adding a Field Is More Than Adding a Key

Suppose we add **locale**. There are at least three questions:

- When the field is absent in older data, can the locale be inferred?
- Is `null` allowed to represent "unspecified"?
- Does the reader need `locale` to function correctly, or only to improve display?

If we arbitrarily pick **vi-VN** as the default for all legacy records, data for non-Vietnamese users may be misinterpreted. **A default value must reflect a business rule, not merely satisfy validation.**

### 2.2. Removing a Field Does Not Erase History

Stopping the emission of **legacyNickname** from the new API does not automatically delete that value from:

- V1 data in the database.
- Old messages still in queues.
- Archive files, data lakes, and backups.
- Caches and replicas in other systems.

When the goal is **removing sensitive data**, separate retention, purge, and legal/technical scope procedures are required; schema changes are only one part.

### 2.3. Renaming Sometimes Means Changing Semantics

**fullName → displayName** may not be just changing words: **fullName** is usually understood as a legal/full name, whereas **displayName** might be a nickname or a chosen display name.

Before automatically copying old data, you must determine whether the two fields are truly equivalent. A rename **must not silently legitimize** a change in units, meaning, or access permissions.

## 3. Reader, Writer, and Three Ways to Talk About Compatibility

In schema evolution, a **writer** creates or emits data according to a schema; a **reader** consumes or decodes data.

### 3.1. Backward Compatibility

**A new reader can read data produced by an old writer** within the published contract.

~~~text
Writer V1 ──payload V1──> Reader V2   [backward]
~~~

For example, Reader V2 understands both **fullName** and **displayName**, while V1 data only contains **fullName**.

### 3.2. Forward Compatibility

**An old reader can read data produced by a new writer**.

~~~text
Writer V2 ──payload V2──> Reader V1   [forward]
~~~

If Writer V2 drops **fullName** while Reader V1 requires that field, forward compatibility **breaks**.

### 3.3. Full Compatibility

Both directions above work:

~~~text
Writer V1 --> Reader V2
Writer V2 --> Reader V1
~~~

These concepts describe **relationships between specific versions**, not permanent properties of a single file name.

### 3.4. Syntactic Compatibility Differs From Semantic Compatibility

A reader can parse new JSON successfully yet compute wrong results if a field:

- Changes from meters to centimeters without changing its name.
- Changes how **progressPercent** is calculated from % of lessons completed to % of time spent.
- Changes timezone, rounding, or currency unit.
- Silently applies a default that masks unknown data.

**Wire-compatible** does not guarantee **semantically compatible**. The problem requires both schema tests and business-logic tests.

### 3.5. A Read/Write Matrix Is the Clearer Check

| Writer | Reader V1 | Reader V2 with adapter | Reader V3 new-only |
|---|---|---|---|
| V1: only **fullName** | Usually PASS | PASS if reading old name | FAIL if not reading old name |
| Transitional V2: **fullName + displayName** | PASS if unknown fields allowed | PASS | PASS if understanding new name |
| V3: only **displayName** | FAIL if requiring fullName | PASS | PASS |

**Important condition:** Reader V1 might be a **strict parser** and reject unknown fields. In that case, adding **displayName** in V2 can also cause Reader V1 to FAIL. Thus, a "PASS" cell is not an absolute guarantee for all JSON systems.

Never claim "adding a field is always compatible" without checking the reader's unknown-field policy.

## 4. Three Schema Operations: Add, Remove, and Rename

### 4.1. Adding a Field (add)

For example, V1 does not have `locale`:

~~~json
{"studentId": "S-101", "fullName": "An", "progressPercent": 65}
~~~

V2 adds `locale`:

~~~json
{"studentId": "S-101", "fullName": "An", "progressPercent": 65, "locale": "vi-VN"}
~~~

Adding a field can usually be rolled out incrementally if:

- The new reader still understands old records **without locale**.
- The new writer does not require every old reader to know `locale`.
- Old readers accept/ignore unknown fields or are upgraded first.
- Default values or missing states have **clear semantics**.

If `locale` is immediately required in all records, new readers may reject old V1 data.

### 4.2. Removing a Field (remove)

V1 has:

~~~json
{"studentId":"S-101","legacyNickname":"An"}
~~~

V3 no longer has `legacyNickname`:

~~~json
{"studentId":"S-101"}
~~~

Just because a field is "optional" on paper does not make it safe to delete. An old consumer may **use an optional field as de facto required data**, or apply an incorrect default when the field disappears.

Before deleting, survey **all active readers**, including analytics pipelines, message replay, admin tools, mobile apps that cannot be forced to update immediately, and scheduled jobs.

### 4.3. Renaming a Field (rename)

For JSON or formats that identify fields by name, renaming:

~~~text
fullName -> displayName
~~~

in terms of compatibility is usually two actions:

~~~text
ADD displayName
REMOVE fullName
~~~

Merely renaming in a class or database **does not make old consumers automatically know the new name**.

A common strategy is **dual-read** during the transition phase and **dual-write** at boundaries that must support old readers.

## 5. Presence, Null, and Default: Three Non-Equivalent Cases

Consider three records:

~~~json
{"studentId":"S-101"}
~~~

~~~json
{"studentId":"S-101","locale":null}
~~~

~~~json
{"studentId":"S-101","locale":"vi-VN"}
~~~

They have different meanings if the contract specifies:

- **Absent:** the old writer did not know about the field or the value was not sent.
- **Null:** the writer knows about the field and intentionally represents "unspecified" (if nullable).
- **Value:** `locale` is known and has a value.

Not every system needs to distinguish absent from null, but **merging them must be an intentional decision**.

### 5.1. Defaults Are Not Necessarily Applied Automatically

In **JSON Schema**, the **default** keyword is primarily treated as an **annotation** describing a suggested value. A standard JSON Schema validator **is not required to automatically insert missing fields** into data.

In APIs, databases, Avro, or application code, default mechanisms can differ. You must clearly determine:

1. Is the default applied at the **writer**, **reader**, database, or migration?
2. Is it applied only when **absent** or also when **null**?
3. Is the default applied at decode time or stored as a new value?
4. Can the default change over time?

### 5.2. Zero, False, and Empty Strings Are Real Data

For example:

~~~json
{"progressPercent":0}
~~~

is different from:

~~~json
{}
~~~

You should not use `if progressPercent` in Python or equivalent truthiness checks in other languages to test whether a field is present; `0` would be treated as "absent."

Similarly, **false** can be the exact value of a boolean field. Validate presence by **whether the key exists**, then validate type and range.

### 5.3. When Making a New Field Required

To move toward a **required locale** state, follow a staged path:

1. Add the field while **allowing it to be absent** in new readers.
2. Update writers and collect real data.
3. Backfill or request missing data according to the contract.
4. Verify no missing data remains within the scope of use.
5. Only then enforce the required constraint at necessary boundaries.

Do not fabricate inaccurate `locale` values for historical records just to achieve a 100% `NOT NULL` rate.

## 6. The Expand → Migrate → Contract Strategy

This is a deployment pattern that avoids needing a single point in time where "everything must upgrade at once."

~~~text
V1                    Transitional V2                 V3
---------             -----------------               ---------
fullName              fullName + displayName          displayName
legacyNickname        legacyNickname (deprecated)     removed
                      locale (optional)               locale (optional)

       EXPAND  -------->  MIGRATE  -------->  CONTRACT
~~~

### 6.1. Expand: Add New Capabilities Before Removing Old Ones

- Add new fields without removing old fields yet.
- Teach new readers to understand both old and new names.
- Preserve the ability to read historical records.
- Configure monitoring for reader/writer versions.
- Add tests for payloads with only the old name, only the new name, and both.

For a database, expand might mean adding a nullable column or a new non-required column.

### 6.2. Migrate: Shift Data and Traffic

- New writers can write **both names** while compatibility is required.
- Backfill old data in checkpointed batches.
- Switch consumers to read the **new name** via adapters or feature flags.
- Monitor remaining accesses to the old name.
- Compare the values of both fields and detect drift if dual-writing.

**Important:** "writing both" is only safe if there is clearly **one source of truth**. If `fullName` and `displayName` are modified independently, the two copies can diverge.

### 6.3. Contract: Remove Once No Dependencies Are Proven

Only drop the old field when:

- Active consumers have switched to the new schema or been retired per policy.
- Historical data subject to replay still has an appropriate read path.
- No old writers remain that can write data missing the new field into a store requiring it.
- Backfill and reconciliation metrics meet criteria.
- A rollback/recovery plan exists in case an unlisted reader is discovered.

Contract is the highest-risk step because **data loss or loss of compatibility** can make rollback difficult.

## 7. End-to-End Scenario: Learner Schema V1 → V2 → V3

### 7.1. V1: Legacy Contract

~~~json
{
  "studentId": "S-101",
  "fullName": "Nguyễn Minh An",
  "progressPercent": 65,
  "legacyNickname": "An"
}
~~~

In V1:

- **studentId**: stable identifier, required.
- **fullName**: required string for legacy consumers.
- **progressPercent**: integer `0–100`.
- **legacyNickname**: optional, planned for deprecation.

### 7.2. V2: Transitional Contract

~~~json
{
  "studentId": "S-101",
  "fullName": "Nguyễn Minh An",
  "displayName": "Nguyễn Minh An",
  "progressPercent": 65,
  "locale": "vi-VN",
  "legacyNickname": "An"
}
~~~

**fullName** and **displayName** should only be written together when they genuinely represent the same value under the transition policy. A writer must not write two different strings and leave the reader to guess.

**locale** is an optional field; not all historical records know the display language.

**legacyNickname** may still appear in historical events or from legacy writers; being deprecated does not mean it automatically vanishes from data.

### 7.3. V3: Target Contract

~~~json
{
  "studentId": "S-101",
  "displayName": "Nguyễn Minh An",
  "progressPercent": 65,
  "locale": "vi-VN"
}
~~~

V3 removes **fullName** and **legacyNickname** from the new protocol **after** compatibility boundaries allow it.

A data store with V1 history may still need a V1 reader adapter, even when production writers have moved to V3.

### 7.4. Checking Invariants Across Versions

Do not just compare field names:

1. **studentId** does not change across migration.
2. **progressPercent** preserves the `0–100` rule.
3. **displayName** accurately represents the business display name.
4. An absent **locale** is not silently treated as a specific country's locale.
5. Records are neither duplicated nor lost during backfill/replay.
6. Readers with old access levels are not accidentally granted access to new sensitive data.

## 8. Placing a Canonical Model Between Wire Versions

A DOP design should separate **input/output contracts** from **core data**.

~~~text
V1 payload --decode V1--+
                        |
V2 payload --decode V2--+--> CanonicalStudent
                        |           |
V3 payload --decode V3--+           v
                               core logic
                                   |
                        +----------+----------+
                        |                     |
                    encode V1              encode V3
                 (when still needed)     (new protocol)
~~~

`CanonicalStudent` only needs the logical fields the application actually processes, without keeping both **fullName** and **displayName** as two independently editable values.

### 8.1. Python Example: Internal Data Model

In Python 3.10+, an immutable dataclass can be used at the boundary:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class StudentState:
    student_id: str
    display_name: str
    progress_percent: int
    locale: str | None
~~~

**locale=None** is a decision of the **illustrative internal model**: absent and null on the wire are normalized to "unspecified." In a system that needs to distinguish absent from null, presence information must be kept separately, such as via a status enum or sentinel.

### 8.2. Compatible Reader Function for V1/V2/V3

~~~python
from collections.abc import Mapping

MISSING = object()

def require_non_empty_text(raw: Mapping, field: str) -> str:
    value = raw.get(field, MISSING)
    if type(value) is not str or not value.strip():
        raise ValueError(f"Missing or invalid field {field}")
    return value.strip()

def decode_student(raw: Mapping[str, object]) -> StudentState:
    student_id = require_non_empty_text(raw, "studentId")

    old_name = raw.get("fullName", MISSING)
    new_name = raw.get("displayName", MISSING)
    if old_name is MISSING and new_name is MISSING:
        raise ValueError("Missing fullName or displayName")

    names = []
    for value in (old_name, new_name):
        if value is MISSING:
            continue
        if type(value) is not str or not value.strip():
            raise ValueError("Invalid name")
        names.append(value.strip())

    if len(names) == 2 and names[0] != names[1]:
        raise ValueError("fullName and displayName conflict")

    progress = raw.get("progressPercent", MISSING)
    if type(progress) is not int or not (0 <= progress <= 100):
        raise ValueError("progressPercent must be an int from 0 to 100")

    locale = raw.get("locale", MISSING)
    if locale is MISSING or locale is None:
        locale_value = None
    elif type(locale) is str and locale.strip():
        locale_value = locale.strip()
    else:
        raise ValueError("Invalid locale")

    return StudentState(
        student_id=student_id,
        display_name=names[0],
        progress_percent=progress,
        locale=locale_value,
    )
~~~

Choices made explicit:

- Reads **fullName** if only V1 is present, **displayName** if only V3 is present.
- If both are present with different values, **raises an error** instead of silently picking one.
- Checks **type(progress) is int** so Python's **True** is not accepted as `1`; in Python, `bool` is a subclass of `int`.
- Accepts `progress` equal to **0** because it is a valid value.
- In the example, both absent and null for `locale` are mapped to **None** per the internal contract.
- Does not mutate the source dict; returns a new state record.

**Limitations:** this is an illustrative adapter, not a complete production validation mechanism. A real system also needs input size limits, schema version checks, access control, unknown-field policies, locale syntax validation, and duplicate-key handling during JSON parsing.

### 8.3. Writer Functions for Three Versions

~~~python
def encode_v1(s: StudentState) -> dict[str, object]:
    return {
        "studentId": s.student_id,
        "fullName": s.display_name,
        "progressPercent": s.progress_percent,
    }

def encode_v2_bridge(s: StudentState) -> dict[str, object]:
    result = {
        "studentId": s.student_id,
        "fullName": s.display_name,
        "displayName": s.display_name,
        "progressPercent": s.progress_percent,
    }
    if s.locale is not None:
        result["locale"] = s.locale
    return result

def encode_v3(s: StudentState) -> dict[str, object]:
    result = {
        "studentId": s.student_id,
        "displayName": s.display_name,
        "progressPercent": s.progress_percent,
    }
    if s.locale is not None:
        result["locale"] = s.locale
    return result
~~~

The V1 function does **not** attempt to reconstruct `legacyNickname` removed from the canonical model. That is safe **only when `legacyNickname` is optional and remaining V1 consumers support operating without it**. If a V1 consumer truly requires it, the migration must preserve the historical field in a separate source or avoid dropping the old projection yet.

### 8.4. Testing With Old and New Data

~~~python
v1 = {
    "studentId": "S-101",
    "fullName": "An",
    "progressPercent": 0,
}

student = decode_student(v1)
assert student.display_name == "An"
assert student.progress_percent == 0
assert student.locale is None

bridge = encode_v2_bridge(student)
assert bridge["fullName"] == bridge["displayName"]
assert "locale" not in bridge

v3 = encode_v3(student)
assert "fullName" not in v3
assert decode_student(v3) == student

bad = {
    "studentId": "S-101",
    "fullName": "An",
    "displayName": "Bình",
    "progressPercent": 65,
}

try:
    decode_student(bad)
except ValueError:
    pass
else:
    raise AssertionError("Must detect conflicting names")
~~~

In production, you do not necessarily need an unbounded multi-version decoder. You can dispatch by **schemaVersion** or schema ID; each adapter converts into the same canonical model. If a version is unsupported, return an explicit error instead of guessing ambiguously.

## 9. JSON Schema Validation

JSON Schema supports describing types, requiredness, nullability, and constraints. Example simplified V1 schema:

~~~json
{
  "type": "object",
  "required": ["studentId", "fullName", "progressPercent"],
  "properties": {
    "studentId": {"type": "string", "minLength": 1},
    "fullName": {"type": "string", "minLength": 1},
    "progressPercent": {
      "type": "integer", "minimum": 0, "maximum": 100
    },
    "legacyNickname": {"type": "string"}
  },
  "additionalProperties": false
}
~~~

**additionalProperties: false** makes the schema strict: a V1 consumer using this schema may reject V2 records containing **displayName** or **locale**. Therefore, **additive** does not always mean forward-compatible.

### 9.1. Transitional V2 Schema

~~~json
{
  "type": "object",
  "required": ["studentId", "progressPercent"],
  "properties": {
    "studentId": {"type": "string", "minLength": 1},
    "fullName": {"type": "string", "minLength": 1},
    "displayName": {"type": "string", "minLength": 1},
    "progressPercent": {
      "type": "integer", "minimum": 0, "maximum": 100
    },
    "locale": {"type": ["string", "null"]},
    "legacyNickname": {"type": "string"}
  },
  "anyOf": [
    {"required": ["fullName"]},
    {"required": ["displayName"]}
  ]
}
~~~

This schema allows either the old name or the new name and accepts a null `locale`. It **does not yet enforce** that both names must be equal when present together; that rule requires business validation or appropriate schema/keyword extensions.

Not declaring **additionalProperties: false** in the illustrative V2 means this schema does not automatically forbid other fields. In a real system, choose an intentional unknown-field policy and protect sensitive/privileged fields.

### 9.2. Optional Differs From Nullable

In JSON Schema:

- If **locale** is not in the **required** array, the field is optional with respect to presence.
- If **type** is only **string**, a field present with **null** is invalid.
- If **type** is **["string", "null"]**, a present field may carry `null`.

To make a field both required and nullable, place it in **required** and allow `null` in **type**. Never treat these two conditions as the same concept.

### 9.3. `default` Is Not a Transformation

~~~json
{
  "properties": {
    "locale": {"type": "string", "default": "vi-VN"}
  }
}
~~~

The schema describes a default, but a standard validator is not required to mutate the input JSON and insert `locale`. If the application needs a default, explicitly define how the adapter or writer applies it and whether it makes business sense.

## 10. SQL: Add Column, Backfill, Then Drop Column

A database schema has its own lifecycle. Suppose a table stores the old name in column **full_name**. Switching the application to **display_name** before the new column exists will cause query or write errors.

### 10.1. Expand: Add the New Column

Illustrative SQL example; verify syntax/locks/constraints for the DBMS in use:

~~~sql
ALTER TABLE students
ADD COLUMN display_name VARCHAR(200);
~~~

Keep the column **nullable** initially to allow old rows that do not yet have a value, avoiding immediately forcing all writer versions to supply the new name.

### 10.2. Deploy a Compatible Application

During the transition phase, the application can:

- Read **display_name** if it has been validly written.
- Read **full_name** if not yet migrated.
- Write both columns when updating the name, from **one** canonical value.
- Monitor mismatches between the two columns.

Dual-writing must clearly define transactions, update logic, and the source of truth; two services cannot independently edit the two names.

### 10.3. Backfill in Batches

Illustrative principle:

~~~sql
UPDATE students
SET display_name = full_name
WHERE display_name IS NULL;
~~~

In a large table, you should not run one giant transaction by default. You usually need to backfill **by primary key/batch**, throttle load, and maintain checkpoints.

The SQL snippet above is only an **illustrative pattern**. If `null` has real semantics, using `null` as an "unmigrated" flag is insufficient; a separate status or marker is needed. When production still receives new writes, you must also consider **contention between backfill and writers**.

### 10.4. Risk of Lost Update During Backfill

Consider this scenario:

1. Backfill reads **full_name = A**.
2. User updates display name to **B**.
3. Backfill writes **A** to `display_name` afterward.

Without synchronization conditions, the new data is overwritten by the old value.

Solutions depend on the DBMS:

- Enable dual-write before backfilling.
- Use sufficiently strict **WHERE** conditions, or versioning/CAS.
- Transact per row/batch with appropriate locking.
- Design backfill to be idempotent and resumable from a checkpoint.
- Reconcile after completion, including changes that occurred while running.

### 10.5. Add Constraints Before Contracting

Once all writers and existing data support `display_name`, you can consider:

~~~sql
-- Illustrative; syntax and lock level depend on DBMS:
ALTER TABLE students
ALTER COLUMN display_name SET NOT NULL;
~~~

Only set `NOT NULL` if the business contract genuinely forbids missing names and you have verified no violating rows remain.

Finally, **when certain no old readers/writers still need the column**:

~~~sql
ALTER TABLE students
DROP COLUMN full_name;
~~~

**Warning:** DDL can acquire locks, rebuild tables, or affect performance depending on the DBMS and table size. Do not run in production without a migration plan, rollback plan, access review, and monitoring.

### 10.6. Why Not Just `RENAME COLUMN`?

A **RENAME COLUMN full_name TO display_name** command may be reasonable when all consumers are updated atomically or another compatibility layer exists.

However, in a rolling deployment, older application instances may still query **full_name**. Physically renaming the column immediately can break old versions. **Add + dual-read/write + backfill + drop** allows versions to coexist longer.

## 11. Event Streaming and Historical Data

A published event is usually regarded as a **record of something that happened at a point in time**. Changing a producer's schema today does not turn V1 events already stored in a log into V3.

~~~text
Event log:
  [V1] [V1] [V1] [V2] [V2] [V3] ...
                   |
                   v
Replay consumer at a future point in time
~~~

### 11.1. New Readers Must Read History

If a consumer needs to replay from the beginning, it must have adapters/schemas to read old versions present within retention. Stopping V1 emission does not mean the V1 decoder can be deleted immediately.

### 11.2. Schema Version or Schema ID

A payload can carry **schemaVersion** or be accompanied by a **schema ID** in an envelope/registry system. The consumer knows which decoding rules to apply.

Illustrative envelope example:

~~~json
{
  "eventId": "EV-501",
  "eventType": "StudentProgressUpdated",
  "schemaVersion": 2,
  "payload": {
    "studentId": "S-101",
    "fullName": "An",
    "displayName": "An",
    "progressPercent": 65
  }
}
~~~

Do not infer the version merely by seeing **displayName**, because transitional payloads can contain both names. Schema ID/version enables decoder dispatch and change auditing.

### 11.3. Upcasting or Projection

An adapter can be used:

~~~text
Event V1 --upcast--> canonical event
Event V2 --upcast--> canonical event
Event V3 ----------> canonical event
                              |
                              v
                       Current projection
~~~

You do not necessarily have to rewrite historical events. You can leave them intact and upgrade consumers/projections.

### 11.4. Snapshots and Data Versioning

An event log can use snapshots to avoid replaying everything each time. Snapshots also have their own schema and must be upgraded/read compatibly under corresponding rules.

Do not confuse "changed the event schema" with "changed all snapshots, backups, and analytics files."

### 11.5. Errors When Receiving Unsupported Events

If an unknown `schemaVersion` is encountered, a consumer should not silently interpret the data using the nearest version. It can:

- Reject with a monitorable error.
- Route to a dead-letter queue per policy.
- Pause the partition/key to preserve ordering if necessary.
- Deploy version support before reprocessing.

Do not skip an event simply because a field is missing if doing so corrupts the business state sequence.

## 12. Avro and Protobuf: Field Names Are Not Always the Wire Identifier

Field evolution strategies depend on the serialization format.

### 12.1. Protobuf: Numbered Fields

In Protocol Buffers, the binary format identifies fields by **field number**. For example:

~~~proto
syntax = "proto3";

message Student {
  string student_id = 1;
  string full_name = 2;
  int32 progress_percent = 3;
}
~~~

If **full_name** is renamed to **display_name** while keeping **tag = 2**, binary data can still map via the same field number and compatible wire type. However, **generated API source code, JSON mapping, documentation, and semantics** can be affected. Never claim a Protobuf rename is always completely compatible across all interfaces.

### 12.2. Removing Fields in Protobuf

When removing a field, **do not reuse the removed field number** for another meaning. For example:

~~~proto
syntax = "proto3";

message Student {
  reserved 2;
  reserved "full_name";

  string student_id = 1;
  int32 progress_percent = 3;
  string display_name = 4;
}
~~~

**reserved** prevents reusing old field numbers/names in subsequent edits of the same message. If a parallel dual-write phase is needed, design the transitional message appropriately **before** removing/reserving the old field.

Beyond names, you must also consider **field presence**, defaults, and wire type compatibility, especially for optional scalar fields across different Protobuf versions.

### 12.3. Avro: Reader/Writer Schema, Aliases, and Defaults

Avro provides resolution between a **writer schema** and a **reader schema**. New and renamed fields can use **default** or **aliases** in cases defined by schema resolution rules.

However:

- Aliases only work according to the rules and Avro tooling that support them.
- Defaults apply during decoding under the Avro contract; they do not rewrite historical data.
- Not every rename/type change is compatible.
- Formats and schema registry rules must be verified against the actual library versions.

### 12.4. Do Not Copy One Rule Across All Formats

| Format | What to watch when renaming |
|---|---|
| JSON object | Key names are usually direct identifiers |
| SQL | Column names are part of queries, views, indexes, and mappings |
| Protobuf binary | Field numbers matter; names still affect source/JSON |
| Avro | Reader/writer schema resolution, aliases, defaults |
| CSV | Column positions and headers; readers may depend on order |
| Parquet/data lake | Schema evolution, field mapping, and historical file support per engine |

Do not rename a field in JSON and assume Protobuf, SQL, CSV, and a data lake have the same compatibility behavior.

## 13. Field Names in DOP, SoA, and ECS Models

When data enters the processing core, it should be **normalized into an internal model** suited to operations.

### 13.1. An Object-Oriented / Record Boundary

~~~java
record StudentDtoV1(
    String studentId,
    String fullName,
    int progressPercent
) {}

record StudentState(
    String studentId,
    String displayName,
    int progressPercent
) {}
~~~

In Java 17, **record** types can represent data at two different boundaries. The V1 → `StudentState` adapter handles the rename; core computations only need to know `StudentState`.

**Separating DTOs from the core does not create compatibility automatically** if the adapter is not implemented properly; the goal is to put conversion logic in one testable place.

### 13.2. SoA Keeps Hot Data Stable

For example, a system processing millions of progress records:

~~~text
studentIds[]          [S-101 S-102 S-103 ...]
progressPercents[]    [  65    20    100  ...]
displayNames[]        [ "An"  "Bình"  "Chi" ...]
indexByStudentId      {studentId -> row index}
~~~

Computing an average or detecting slow learning progress can scan only **progressPercents[]**, without reading **fullName** or **displayName**.

Benefit: if a wire field changes from **fullName** to **displayName**, the numeric processing core only needs an updated input adapter; hot arrays and computation kernels remain unchanged.

### 13.3. Do Not Misalign Indices When Adding Columns

When adding **locale[]** to SoA:

- The new column must share the exact same ordering/row ID definition.
- Historical rows lacking `locale` must have an "unknown" state or validity mask if needed.
- Adding/removing/sorting learners must update mappings and all related columns.
- Never blindly default `locale` for all elements with an ungrounded value.

If **progressPercents[i]** belongs to S-101 while **locale[i]** belongs to S-102, each column may be schema-valid on its own while the dataset as a whole is **corrupt**.

### 13.4. ECS: Adding a Component Is Not a Free Field Addition

In an Entity-Component-System, a new **Locale component** can be attached to some entities. In an archetype/chunk-based ECS, adding a component can move an entity to a different archetype and invalidate old offsets/indices.

Therefore, schema changes in ECS must account for:

- Stable entity identifiers.
- Whether the component is optional or required.
- Migration of existing entities.
- Mapping ID → archetype/chunk.
- Synchronization between systems reading old and new components.

**Memory layout** and **schema compatibility** are two distinct axes that affect each other.

### 13.5. Batching and SIMD During Migration

Backfilling millions of records often requires batch processing to bound transactions, bytes, and memory. If a transformation operates on uniform numeric fields, SoA/SIMD can be useful.

However, renaming a String field in JSON is usually dominated by parsing, I/O, serialization, and database writes, so SIMD should not be assumed as the primary optimization.

## 14. Default Values, Immutability, and Ownership

In Data-Oriented Programming, reducing shared mutable state makes migrations easier to reason about.

A solid model:

~~~text
Payload V1/V2/V3 (read-only)
           |
           v
Validate + normalize
           |
           v
Canonical immutable value
           |
           v
Transform / batch builder (dedicated owner)
           |
           v
Publish new schema version
~~~

**normalize** does not mutate the source payload; it creates a validated data value adhering to the contract.

### 14.1. Single Source of Truth During Dual-Write

Do not store:

~~~text
fullName <- edited by writer A
displayName <- edited by writer B
~~~

without conflict resolution. Instead, the canonical model holds one **display_name**, and both old and new projections are generated from that same value.

### 14.2. Snapshots and Live Views

A reader using a **read-only view** of a source dict/list that is being mutated can still observe changing data. If a migration needs reconciliation at a specific revision, it must use a consistent snapshot or versioned/transactional reads.

Shallow-copying a dict containing mutable child objects also does not guarantee an immutable snapshot of the entire dataset.

### 14.3. Do Not Copy the Entire Dataset After Every Record

With `N` records, copying the entire `N`-element collection after migrating each record can lead to **O(N²)** cost. A builder/buffer owned by a single worker, applying many changes and then publishing one final version, can be much more efficient.

You must balance temporary memory usage, transaction duration, and access to live versions.

## 15. Correct and Resumable Backfill

Backfill is the process of transforming historical data into the new representation under a clear contract.

### 15.1. Splitting the Work

~~~text
Rows ordered by stable key
   |
   +--> Batch 1 [keys A..C]
   +--> Batch 2 [keys D..H]
   +--> Batch 3 [keys I..M]
   ...
   +--> Checkpoint: last committed key
~~~

Batch size can be bounded by **row count**, **total bytes**, **transaction duration**, and **database capacity**.

### 15.2. Idempotency

A good migration should be able to re-run incomplete parts without duplicating side effects or overwriting newer data.

For example, if a record has **migration_version** updated in the same transaction as the data, workers can detect already-migrated rows. However, you must also handle cases where a new writer updates a row while migration is running.

### 15.3. Checkpoint After Commit

Do not record a checkpoint saying "processed up to key X" before changes up to X are durably committed.

If a batch fails midway:

- Determine which transactions committed.
- Read the checkpoint and per-record states.
- Retry with idempotency/version guards.
- Do not skip unfinished records.

### 15.4. Reconciliation

Measure:

- Total record counts before/after.
- Count of records missing the new field.
- Count of records having both old/new names with differing values.
- Validation failure rates by reason.
- Error count per batch and retry counts.
- Writers still producing V1 records.

Do not rely solely on completed batch counts as proof of a correct migration.

### 15.5. History, Backups, and Privacy

If the goal is **removing a sensitive field**, inspect backups, logs, warehouses, and retention policies. Running `DROP COLUMN` on the primary database does not delete every copy that ever existed.

## 16. Rollback and Compatibility in Rolling Deployments

A zero-downtime deployment typically has multiple application versions running concurrently:

~~~text
API instances:
  V1 V1 V2 V2 V2

Background workers:
  V1 V2

Mobile clients:
  V1 ... V1 ... V2
~~~

### 16.1. Rollback After Expand

If you have only **added** an optional field/column and old readers tolerate the new payload, rolling back the application is usually easier: the old field still exists.

However, if a new writer has produced data that old writers/readers do not understand, rollback can still fail. This path must be tested.

### 16.2. Rollback During Dual-Write

During the dual-write phase:

- The old field is still fully updated.
- Old consumers can continue running.
- New writers can be turned off via feature flag if needed.

Still, ensure that records created during V2 also contain the data that V1 truly requires.

### 16.3. Rollback After Contract

Once **full_name is dropped**, rolling back binaries to a version that only knows that column may no longer be viable.

A serious contract plan requires:

- Verification gates before the drop step.
- Confirmation that no old binaries/consumers remain.
- Appropriate backups and recovery procedures.
- Or the ability to rebuild the legacy projection if needed, with assessed time/data-loss impact.

Do not treat **application rollback** and **schema/data rollback** as the same operation.

### 16.4. Offline Clients and TTL

A mobile device may stay offline for months. A reporting job may run quarterly. A consumer may replay 2-year-old events.

When to drop an old field must be based on the **actual lifecycle and support policy** of those dependencies, not merely "100% of production pods deployed V2."

If forcing retirement of very old clients is necessary, that is a contract change requiring clear announcement and version management.

## 17. Compatibility Across Multiple Layers

| Layer | What does adding/removing/renaming affect? |
|---|---|
| API request | Clients sending payloads with missing/extra fields; validation and authorization |
| API response | Old clients reading old names; strict decoders may reject new fields |
| Database | SQL queries, ORM mappings, indexes, constraints, migrations, and backfill |
| Event/message | Schema registry, replay, ordering, producer/consumer versions |
| Data lake/analytics | Historical records, queries, schema-on-read, report output columns |
| Cache | Cache keys, TTL, payloads stored prior to upgrade |
| Generated code | Property/method names, source/binary compatibility |
| DOP in-memory | Adapters, canonical values, SoA columns, ECS mappings |
| Security | Access permissions, PII, retention, logs, and audits |

**No single rename operation applies identically across all of these layers.**

## 18. Compatibility Testing Process

### 18.1. Version Matrix

With two or more versions, test at least:

| Data | Old reader | New reader |
|---|---|---|
| V1 payload | Expected result | Reads/normalizes accurately |
| Transitional V2 payload | Readable if contract allows | Reads/normalizes accurately |
| V3 payload | May FAIL if no longer supported | Reads/normalizes accurately |

When a cell FAILS, verify whether it is **explicitly outside the published support scope** or a regression.

### 18.2. Edge Cases to Include

- New field **absent**.
- New field **null**.
- New field with value **0**, **false**, **""** if types/semantics allow.
- Both old and new names present, **matching**.
- Both old and new names present, **conflicting**.
- Old name present with wrong type.
- New name present with wrong type.
- Unknown fields, nested fields, duplicate JSON keys.
- Historical data with old schema versions.
- Large payloads or payloads with Unicode characters.
- Readers/writers running in different deployment orders.
- Rollback after new data has been written.

### 18.3. Contract Tests

Producers can publish a schema and sample payloads; consumers can provide expectations for the fields they read. Contract tests help catch breaking changes before production.

However, test samples can still miss unregistered consumers. Combine **dependency surveys, traffic observation, and version policies**.

### 18.4. Property-Based and Round-Trip Tests

For the adapter:

\[
\operatorname{decodeV3}(\operatorname{encodeV3}(s))=s
\]

for every **valid StudentState** within the contract scope.

With V1, **locale** information can be lost because V1 lacks that field. Therefore, do not require:

\[
\operatorname{decodeV1}(\operatorname{encodeV1}(s))=s
\]

for all `s` with a known `locale`. Instead, compare the fields that **V1 can actually represent**, or define a projection function.

This is the difference between **lossless conversion** and **contractually defined lossy compatible conversion**.

## 19. Operational Evidence Before Dropping a Field

Useful metrics:

- **Reader version distribution:** how many V1 consumers are still active?
- **Writer version distribution:** are any writers still emitting payloads with only `fullName`?
- **Legacy field reads:** how often does the system still fall back to `fullName`?
- **Legacy field writes:** how many records are still written with only the old name?
- **Mismatch:** how often do `fullName` and `displayName` differ?
- **Missing field rate:** how many records still lack `displayName`?
- **Decode/validation errors:** do errors spike during rollout?
- **Replay tests:** can new consumers read the oldest data in retention?
- **Backfill progress:** checkpoints, retries, lag, DB load.
- **Rollback readiness:** can you revert to the old binary and still read current data?

### 19.1. Do Not Rely Solely on Server Logs

An older mobile client may be offline and absent from this week's logs. A monthly batch job might not have triggered yet. "Zero observed accesses" does not prove no one uses the old field.

Combine consumer inventory, client support SLAs, retention windows, legacy data checks, and formal deprecation plans.

### 19.2. Migration Performance Budget

Dual-write increases bytes written; adapters can increase parse/serialize work; backfill increases I/O and transactions. For large systems, you need:

- Batch limits by record count and byte size.
- Load throttling/backpressure.
- Checkpoints and idempotent retries.
- Monitoring p95/p99 latency of production traffic.
- Ensuring backfill does not starve interactive request resources.

A **correct** schema change that exhausts service resources is still an operationally failed migration.

## 20. Common Mistakes

### "Adding a field never causes errors"

False. Strict readers may reject unknown fields; a new field may alter semantics or exceed size limits.

### "Optional fields can be deleted anytime"

False. Consumers may depend on them in practice; historical data and old clients still exist.

### "Renaming is just changing one line of code"

False when the field lives in wire schemas, queries, generated code, caches, historical data, or reports. Name-based renaming usually requires **add + migrate + remove**.

### "Absent and null are the same in every system"

False. They can carry different semantics; merge them only when the contract explicitly decides so.

### "Having `default` in JSON Schema means the data is populated"

False. **default** does not force validators to mutate payloads. Specify where and under what conditions defaults are applied.

### "Dual-write means two sources of truth"

It shouldn't. Dual-write should derive two representations from one canonical value, preventing the two fields from being edited independently.

### "Backfill is always safe to re-run"

Not if re-running duplicates side effects, overwrites newer data, or checkpoints before commit. Idempotency, versioning, and reconciliation are required.

### "If the new schema parses successfully, the business logic is right"

No. Units, constraints, null semantics, and access permissions may have changed.

### "Removing a field from the API deletes sensitive data"

False. Logs, backups, event archives, caches, and warehouses may still store it.

### "A schema registry solves everything"

A registry can check compatibility rules per configured format/policy, but it does not automatically know all business dependencies, SQL queries, mobile clients, and semantic mismatches.

### "SoA or ECS makes schema evolution automatically safe"

No. Layouts can speed up hot paths, but mappings, presence, IDs, versions, and migrations still require explicit contracts.

## 21. Pre-Deployment Checklist

1. Have **current and target schemas** been documented along with each field's semantics?
2. Are all **readers/writers** on old versions identified?
3. Is there a **backward/forward matrix** for all supported pairs?
4. Is an added field optional, nullable, or required, and why?
5. Are **absent/null/0/false** distinguished per business rules?
6. If renaming, does the new name preserve **equivalent semantics**?
7. Do readers accept unknown fields or use strict validation?
8. Are dual-read, dual-write, or aliases needed?
9. When both names are present and differ, what is the handling policy?
10. Does the backfill have checkpoints, idempotency, lost-update protection, and load limits?
11. Can event history, caches, snapshots, and old files still be read/replayed?
12. When can we contract/drop without breaking rollback or offline clients?
13. Have generated code, SQL, and JSON/Avro/Protobuf been tested in their actual formats?
14. Are mismatches, fallbacks, lag, and validation errors monitored?
15. Does the new schema expose sensitive fields or violate retention?
16. Have migration cost and latency/throughput impact been measured?

## 22. Practice Exercises

### Exercise 1. Distinguishing Compatibility

Writer V1 emits only **fullName**. Reader V2 accepts both `fullName` and `displayName`. Reader V1 requires `fullName`. Writer V2 emits only `displayName`.

**Question:** Which direction is compatible and which is broken?

**Answer:** Writer V1 → Reader V2 can be backward-compatible. Writer V2 → Reader V1 is not forward-compatible because required `fullName` is missing.

### Exercise 2. New Field and Strict Reader

Reader V1 uses a JSON Schema with **additionalProperties: false**. Writer V2 adds `locale`.

**Question:** Why can adding a field still break V1?

**Hint:** Reader V1 rejects undeclared keys. Upgrade readers, use a different schema/version, or keep a V1 projection during transition.

### Exercise 3. Presence and Null

Distinguish:

~~~json
{}
~~~

~~~json
{"locale":null}
~~~

~~~json
{"locale":"en-US"}
~~~

**Hint:** Absent, explicit unknown, and known value can have different meanings; do not merge them automatically if the business needs the distinction.

### Exercise 4. Is Zero Missing?

A record has **progressPercent: 0**. The adapter uses an expression equivalent to **progress = raw.get("progressPercent") or 100**.

**Question:** What is the bug?

**Answer:** `0` is treated as falsy and replaced with `100`, breaking business logic. Check presence and type explicitly rather than using truthiness for presence.

### Exercise 5. Safe Renaming

An API renames `fullName` to `displayName` while old mobile clients still use `fullName`.

**Question:** Describe the expand → migrate → contract cycle.

**Hint:** Readers accept both; writers temporarily emit both names as needed; canonical has one name; measure old clients and backfill; drop `fullName` only after dependencies end or the old contract is retired.

### Exercise 6. Two Conflicting Fields

A payload has **fullName = "An"**, **displayName = "Bình"**.

**Question:** Why shouldn't you arbitrarily pick the new name?

**Hint:** It could indicate a dual-write bug or diverging field semantics. The contract must define precedence, alerting, or rejection; this lesson's example chooses rejection.

### Exercise 7. Business-Incorrect Default

A system adds `locale` and sets default **vi-VN** for all historical learners.

**Question:** When is this wrong?

**Hint:** When there is no evidence the user chose Vietnamese. Keep `unknown`/`None` and ask or infer via verified rules.

### Exercise 8. SQL Migration

A rolling deployment has old instances using column **full_name** and new instances using **display_name**.

**Question:** Why is running `RENAME COLUMN` immediately dangerous?

**Hint:** Old binaries still query the old column. Expand with a new column, deploy adapters/dual-write, backfill, and contract after old consumers are gone.

### Exercise 9. Lost Update in Backfill

Backfill reads name A, a user updates the name to B, and then backfill writes A to the new column.

**Question:** What must be designed?

**Hint:** Enable dual-write, use CAS/version/transactions, conditional updates, and reconciliation; never overwrite newer data with a stale snapshot.

### Exercise 10. Rollback After Drop

Column `full_name` has been dropped; operations wants to roll back to an application version that only knows that column.

**Question:** Is it safe?

**Answer:** No. Binary rollback may fail; a legacy projection/schema restoration, backup, or alternative rollback plan is needed. Contract should happen only after certainty is established.

### Exercise 11. Protobuf Rename

A Protobuf message renames a field while keeping its field number.

**Question:** Why must you check more than wire binary compatibility?

**Hint:** Generated code, JSON mapping, and semantic contracts can change. Source names and tag numbers do not play the same role.

### Exercise 12. Protobuf Reserved

Protobuf field number 7 is removed. A developer wants to reuse number 7 for a new field with a different meaning.

**Question:** What is the risk and how to prevent it?

**Hint:** Old data could be misinterpreted. Never reuse tags; declare `reserved` numbers/names in the message design.

### Exercise 13. Event Replay

Producers moved to V3 two months ago, but a consumer is asked to replay last year's events.

**Question:** Can the V1 decoder be deleted yet?

**Hint:** Not if V1 events remain within retention or snapshots/backups must be read. You can upcast V1 into the canonical event.

### Exercise 14. SoA and Locale

A system has **studentIds[]** and **progressPercents[]**. It adds **locale[]**, but populates `locale` for only 30% of learners.

**Question:** How do you keep the structure correct?

**Hint:** Keep row/ID mappings consistent and use a validity mask or unknown representation without misaligning column indices.

### Exercise 15. Round-Trip With Legacy Data

`StudentState` has **locale = "en-US"**. Writer V1 has no `locale` field.

**Question:** Can you expect `decodeV1(encodeV1(s))` to equal `s`?

**Answer:** No, if `locale` is not stored in the V1 format. Test projection equality only on fields V1 can represent, or use a newer writer.

### Exercise 16. Backfill Batch Limits

A table has 10 million rows with varying payload sizes. A team plans to backfill in batches of 100,000 rows without a byte limit.

**Question:** What constraints should be added?

**Hint:** Byte limits, transaction duration, I/O/DB load throttling, checkpoints, idempotent retries, and backpressure.

### Exercise 17. Deleting Sensitive Data

A legacy field containing personal data is removed from the V3 API.

**Question:** Can you claim that data has been completely deleted?

**Hint:** No. Check databases, backups, logs, caches, event archives, warehouses, and retention policies.

### Exercise 18. Compatibility Test Plan

Write a minimal test checklist before removing `fullName`.

**Hint:** V1/V2 readers with V1/V2/V3 payloads per support scope; absent/null; matching/conflicting names; strict unknown fields; historical data; offline mobile; backfill/retry; rollback; and mismatch metrics.

## Summary

**Adding, removing, and renaming data fields** is more than modifying a single record structure. It is a contract change across **writers, readers, stored data, historical events, and remaining application versions**. Adding a field can break strict readers; removing a field can starve old consumers; renaming usually must be treated as adding the new name and later removing the old name, unless the serialization format has specific field identification rules.

The **expand → migrate → contract** strategy enables incremental evolution: add new read/write capabilities, normalize data through adapters, backfill under control, test both compatibility directions, monitor old dependencies, and only then remove obsolete fields. Distinguish **absent, null, and default**, maintain **a single source of truth** during dual-write, and never treat schema rollback as simple after dropping data.

In **DATA_ORIENTED_PROGRAMMING**, separating wire/storage schemas from the canonical model insulates transformations, SoA/ECS/chunks, and batch processing from boundary renames. **Put correctness and contracts first; contract only when compatibility is proven, data is reconciled, and operational/rollback paths are verified.**
