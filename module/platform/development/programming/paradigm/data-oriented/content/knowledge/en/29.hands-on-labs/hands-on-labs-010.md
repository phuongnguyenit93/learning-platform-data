# Lab: Two-Version Data Schema Migration and Compatibility Testing

A course management application stores `Course` records under schema **V1**. A new version needs clearer field names, a multi-valued status, and content locale. If you simply rename `name` to `title` in the data and deploy V2 code, un-updated V1 instances may fail to read records. If the old version keeps writing to storage while a backfill job runs, it can even **wipe out the new fields** when overwriting the whole row. And if V2 introduces an `ARCHIVED` status, that value cannot be losslessly translated back into V1's boolean `active`.

This is a hands-on lab in the **Hands-On Labs** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Data-oriented thinking helps represent **explicit contracts**, curb uncontrolled mutation, and separate data models from processing; storage layouts, locality, ECS, batching, or SIMD matter only when **data stays valid and application versions can interoperate**. In this lab, we keep **logical IDs stable** and actively design compatibility across **readers, writers, persistence, and transformations**, rather than assuming adding fields is automatically safe.

You will build a **Java 17 program with zero external dependencies** to simulate:

1. **Schema V1** containing `courseId`, `name`, `active`.
2. **Schema V2** containing `courseId`, `title`, `status`, `locale`, and `schemaVersion`.
3. A V1 reader parsing legacy fields and ignoring extension fields **under a pre-agreed contract**.
4. A V2 reader parsing both V1 and V2 payloads, checking conflicting aliases, and preserving extension fields.
5. A V2 writer in **compatibility mode** writing legacy aliases alongside V2 fields, while **blocking states unrepresentable in V1**.
6. A V2-only writer able to use the new status, yet **incompatible with V1 readers**.
7. A per-record backfill using **compare-and-set (CAS)** and revisions to avoid overwriting concurrent updates, re-runnable without generating duplicates.
8. A test suite covering round-trips, backward/forward compatibility, duplicate keys, missing fields, unknown statuses, enum expansion, mixed aliases, idempotency, conflicts, and rollback.

These examples **do not constitute a production implementation**. The goal is to grasp the problem structure, experiment inside a verifiable small model, and understand what transactions, CDC, idempotency, and observability must be added when deploying on real databases.

---

## 1. Learning Outcomes

After completing this lab, learners will be able to:

1. Describe V1/V2 schemas together with **data semantics**, not merely field names.
2. Distinguish **schema version**, **entity ID**, and **revision/commit version**.
3. Explain **backward compatibility**, **forward compatibility**, **full compatibility**, and **writer compatibility**.
4. Construct a **writer × reader matrix** for rolling deployment phases.
5. Identify which conversions are **lossless**, and which are **lossy** or impossible.
6. Design **expand → backfill → controlled dual-read/dual-write → cutover → contract**.
7. Avoid using `null`, defaults, or booleans to **silently alter semantics**.
8. Implement a V2 decoder accepting V1 **without silently swallowing invalid schemas**.
9. Implement reproducible codecs checking duplicate keys and unknown fields.
10. Implement a V1/V2-compatible writer enforcing rules that block `ARCHIVED` while V1 readers remain.
11. Run per-record backfills with **revision CAS** and verify idempotency.
12. Write test cases for malformed data, conflicts, and concurrent migration.
13. Define source/target reconciliation by ID, version, digest, and invariants.
14. Establish acceptance criteria and rollback gates before dropping legacy fields.
15. Apply these principles to record sets, SoA, ECS, serialization, and batch pipelines within proper boundaries.

## 2. Lab Problem and Scope

Suppose each course is a durable entity:

```text
Course ID = 42
V1: name="Data Oriented Programming", active=true

V2: title="Data Oriented Programming"
    status=ACTIVE
    locale="vi-VN"
```

### 2.1. Three Business Requirements

**R1 — Identity:** `courseId=42` before and after migration remains the **same course**. Renaming a field or updating a title never creates a new ID.

**R2 — Status semantics:**

```text
V1 active=true  <=> V2 status=ACTIVE
V1 active=false <=> V2 status=PAUSED
V2 status=ARCHIVED: no lossless representation
                    in V1 active boolean
```

In this lab's domain, `PAUSED` differs from `ARCHIVED`: a paused course can resume; an archived course obeys a distinct lifecycle policy. Hence never silently map `ARCHIVED` to `active=false` and treat them as semantically equivalent.

**R3 — Language:** V1 lacks `locale`; when reading V1 data in V2, apply the **deliberate default** `"vi-VN"` under this product assumption. This is a **lab assumption**, not automatically valid for truly multi-lingual systems.

### 2.2. Out of Scope for This Lab

- Opening an actual production database.
- Updating multiple tables via distributed transactions.
- Using external JSON/Avro/Protobuf libraries.
- Full simulation of networking, CDC, leader election, or replica lag.
- Building a production schema registry.
- Claiming code listed here has passed external QA; practice steps include compiling and verifying yourself.

The code uses `Map<String,String>` as a **parsed wire data model** and a simple `key=value` line serializer to demonstrate duplicate keys, canonical ordering, and raw round-trips. Real systems need a format with proper escaping, size bounds, structural checks, and explicit encoding contracts.

## 3. Schema V1 and Schema V2

### 3.1. V1: Three Fields

Illustrative V1 data:

```text
courseId=42
name=Data Oriented Programming
active=true
```

Contract:

| Field | Logical Type | Required | Meaning |
| --- | --- | --- | --- |
| `courseId` | Positive 64-bit integer | Yes | Durable ID |
| `name` | Non-blank string | Yes | Course name |
| `active` | Literal `true`/`false` | Yes | Active or paused |

The lab line format attaches no `schemaVersion` to V1; a **missing marker** is treated as V1 by the V2 reader. Only do this when a real system explicitly specifies that legacy payloads **carry no marker**; never guess "missing version = V1" when ambiguous.

### 3.2. V2: Added Fields and Expanded State

Illustrative V2-only data:

```text
schemaVersion=2
courseId=42
title=Data Oriented Programming
status=ACTIVE
locale=vi-VN
```

Contract:

| Field | Logical Type | Required | Meaning |
| --- | --- | --- | --- |
| `schemaVersion` | Literal `"2"` | Yes in V2 payloads | Wire schema version |
| `courseId` | Positive 64-bit integer | Yes | Same logical ID |
| `title` | Non-blank string | Yes | New name for `name` |
| `status` | `ACTIVE` / `PAUSED` / `ARCHIVED` | Yes | Detailed status |
| `locale` | Valid locale per lab policy | Yes | Content language |
| Unknown extension keys | `x.*` in examples | No | Metadata preserved when forwarded |

**Renaming `name` to `title` is not automatically compatible.** A V1 reader expecting `name` fails if payloads contain only `title`.

**Changing boolean `active` into an enum** is a contract change, not merely a serialization tweak. `ARCHIVED` cannot be recovered accurately from a boolean.

### 3.3. V2 Dual-Format During Transition

While V1 readers still exist:

```text
schemaVersion=2
courseId=42
name=Data Oriented Programming
active=true
title=Data Oriented Programming
status=ACTIVE
locale=vi-VN
```

This is a **V2 payload with legacy aliases**:

- V1 readers use `courseId`, `name`, `active`, ignoring V2 fields because **the lab's V1 reader is implemented that way**.
- V2 readers use the new fields and verify aliases if present.
- Writers must ensure `name == title`.
- Writers must ensure `active == (status == ACTIVE)` for `ACTIVE`/`PAUSED`.
- Writers must **reject** dual-format when `status=ARCHIVED`.

If a real-world V1 reader rejects unknown fields or rejects `schemaVersion=2`, this dual-format is **incompatible** with it. Verify against actual reader binaries/versions before rolling out.

### 3.4. Why Not Retroactively Stamp `schemaVersion=1` on Every V1 Row?

An already-deployed V1 writer might not know that field. If an older reader enforces a strict field set, even adding a marker breaks compatibility.

In this lab, V1 carries **no marker**; only the V2 codec knows the detection rule:

```text
missing schemaVersion -> V1
schemaVersion=2       -> V2
other schemaVersion   -> reject
```

Systems using an envelope schema ID should rely on formal registry/envelope rules rather than guessing from field names.

## 4. Three Version Concepts That Must Never Be Confused

| Concept | Example | Purpose |
| --- | --- | --- |
| Logical identity | `courseId=42` | Identifies the entity |
| Schema version | `schemaVersion=2` | Selects payload decoder |
| Record revision | `revision=17` | Detects concurrent updates and orders data versions |

`schemaVersion=2` does **not** mean the course was updated twice. `revision=17` does **not** mean the schema has 17 versions.

An entity may carry:

```text
courseId = 42
schemaVersion = 1
revision = 17
```

and after backfill:

```text
courseId = 42
schemaVersion = 2
revision = 18
```

Identity stays unchanged. Schema advances. Revision increments due to a storage mutation.

**In the Java model**, `revision` lives on `Stored` — store metadata — rather than inside the wire payload itself. This underscores that **record-level CAS** and **schema decoding** are separate responsibilities.

## 5. Compatibility Definitions That Must Be Stated Precisely

The word "compatible" always needs a **direction**.

### 5.1. Backward Compatibility

Under standard schema evolution usage, a **newer reader** can read data written by an **older writer**:

```text
V1 writer -> V2 reader
```

V2 can supply default `locale="vi-VN"` and translate:

```text
active=true  -> ACTIVE
active=false -> PAUSED
```

When insufficient data exists to apply defaults faithfully, reject, quarantine, or define an explicit repair policy. Never pretend every default is accurate.

### 5.2. Forward Compatibility

An **older reader** can read data written by a **newer writer**:

```text
V2 writer -> V1 reader
```

Holds only for the **payload subset** V1 understands. With `name/active` aliases present and V1 readers ignoring unknown fields, the lab's dual-format V2 satisfies this for `ACTIVE/PAUSED`.

Once the V2 writer drops aliases or writes `ARCHIVED`, V1 can no longer interpret it accurately.

### 5.3. Full Compatibility

Both read directions work over the **declared data domain**. Never extrapolate silently from:

```text
V1 <-> V2 dual-compatible subset
```

to:

```text
All possible V2 data <-> V1
```

because `ARCHIVED` is a counterexample. Many systems achieve compatibility **per deployment stage and per state subset**, not globally.

### 5.4. Writer Compatibility Must Also Be Checked

A V1 reader may decode dual-format payloads fine; yet a **V1 writer might replace the entire row**, keeping only three legacy fields:

```text
courseId
name
active
```

If so, V2's `title/status/locale` vanish. Hence:

> **Compatible reads do not guarantee safe concurrent writes.**

You must examine **partial updates**, **full replacements**, optimistic concurrency, unknown-field merging, transactions, and write ownership per version.

## 6. Writer × Reader Matrix

Legend:

- ✅: readable while preserving semantics within stated bounds.
- ❌: unreadable or fails to preserve semantics.
- ⚠️: conditional / insufficient alone to conclude reverse-write safety.

| Writer / Payload | Reader V1 | Reader V2 |
| --- | --- | --- |
| V1 legacy (`name`, `active`) | ✅ | ✅ Maps status and applies default locale |
| V2 dual-format, `ACTIVE`/`PAUSED` | ✅ **if** V1 ignores unknown keys | ✅, with alias validation |
| V2-only, `ACTIVE`/`PAUSED` | ❌ Missing `name`, `active` | ✅ |
| V2-only, `ARCHIVED` | ❌ No legacy representation | ✅ |
| V2 dual-format with conflicting aliases | ⚠️ V1 can parse yet diverges semantically | ❌ V2 rejects |
| Payload with unknown `schemaVersion=3` | ⚠️ V1 might drop marker and read aliases without semantic guarantee | ❌ V2 rejects unknown version |

**The Reader V1 column applies only to the lab's V1 implementation.** A strict V1 schema validator may reject any extra field. Always verify against actual deployed binaries rather than trusting a generic table.

### 6.1. Wire-Forward-Compatible Yet Semantically Broken

A payload:

```text
status=ARCHIVED
active=false
```

would trick a V1 reader into treating the course as `PAUSED` even though V2 archived it. If those two statuses differ in edit/delete/access permissions, that is **semantic incompatibility** even though parsing succeeds.

That is why the dual-format V2 writer **must forbid** emitting that payload.

### 6.2. Compatibility Is Not Merely "No Exception Thrown"

A reader can parse a payload cleanly yet:

- Misread `locale`.
- Ignore that a course was archived.
- Drop audit metadata.
- Pick an old `name` when a new `title` changed.
- Fall back to defaults instead of real data.
- Read a freshly updated record whose fields were overwritten by an old writer.

Tests must assert **business outputs**, not just that `decode()` did not throw.

## 7. Explicitly Distinguishing Reversible vs. Irreversible Changes

| Change V1→V2 | Forward | Back to V1 | Risk |
| --- | --- | --- | --- |
| `name` → `title` | Potentially lossless | Possible if name retained | Alias drift |
| `active` → `ACTIVE/PAUSED` | Lossless on V1 domain | Possible for those two states | Enum expansion |
| Add default `locale` | Valid only if default holds | Loses non-default `locale`s | Lossy downgrade |
| Add `ARCHIVED` | Understood by V2 | No lossless representation | Semantic incompatibility |
| Change primary key | Avoid; needs mapping | Hard, breaks references | Identity drift |
| Narrow `long`→`int` | Only within int bounds | Overflow / truncation | Data loss |
| Drop old field immediately | Readable by V2-only | Breaks V1 readers | Rolling deployment failure |
| Change units | Needs explicit conversion | May not invert cleanly | Semantic drift |

**Never take a lossy one-way conversion and label it a reversible migration** just because a syntactically valid V1 object can be constructed.

### 7.1. A Default Does Not Solve Missing Source Data

If V1 omitted `locale` and V2 needs accurate per-course locales, defaulting everything to `"vi-VN"` corrupts English courses.

Practical solutions:

- Rely on a verified domain invariant that all V1 courses are Vietnamese.
- Or enrich from a trusted source.
- Or model `UNKNOWN` with a data-remediation workflow.
- Or allow an optional field with explicit semantics.

In this lab, we **assume** the default is valid for the practice dataset.

## 8. Lab Rules and Conventions

**Rule 1 — Durable IDs:** Never generate a fresh `courseId` during conversion.

**Rule 2 — Explicit states:** Never silently downgrade `ARCHIVED` into `PAUSED`.

**Rule 3 — Reject conflicting aliases:** `name != title` or `active` mismatching `status` is an error.

**Rule 4 — Preserve needed extensions:** Non-core `x.*` keys pass through the V2 codec intact; collisions with core fields are rejected.

**Rule 5 — Protect concurrent revisions:** Backfills use CAS on `Stored(revision, payload)`.

**Rule 6 — Idempotent retries:** Running backfill repeatedly on identical input must not duplicate work or bump revisions spuriously.

**Rule 7 — Intentionally simple V1 codec:** Requires V1 fields and ignores unknown keys; **not representative of all legacy readers**.

**Rule 8 — Constrained exercise parser:** The lab's `key=value` wire text is not JSON, forbids newlines in values, and lacks full hardening against malicious payloads; production systems must use standard serialization formats and libraries.

**Rule 9 — One authoritative writer:** Production cutover must designate write ownership and version/transaction boundaries.

**Rule 10 — Validate before performance:** Never accept a faster encoder/decoder that alters identity or enum semantics.

## 9. Practice Milestones

| Milestone | Deliverable / Proof | PASS Criterion |
| --- | --- | --- |
| A | V1/V2 description and compatibility matrix | Explicitly covers compatible subset and `ARCHIVED` |
| B | V1 decoder + encoder | V1 round-trip and invalid-input rejects |
| C | V2 decoder reading V1 + V2 | Defaults, alias validation, unknown versions |
| D | Dual-format writer and V2-only writer | V1 reads dual; V1 rejects V2-only |
| E | Canonical wire serializer/parser | Deterministic order, rejects duplicate keys |
| F | CAS backfill | Idempotent + prevents revision overwrites |
| G | Negative/fault tests | Rejects semantic conflicts; zero silent downgrades |
| H | Rollout/rollback plan | Checkpoints, metrics, gates, owners |
| I | Reconciliation & memory/performance | Matching IDs/outputs; scoped tradeoff notes |

The Java code below implements milestones B–G. Sections afterward guide learners through extensions completing milestones H–I.

## 10. Data Problem and Contract Boundaries

There are three separate boundaries:

```text
Domain object:
  CourseV1 / CourseV2
          |
          v
Wire format:
  Map<String, String>
          |
          v
Storage:
  Stored(revision, wire fields)
```

**Domain objects** hold validated, version-specific business data.

**Wire format** carries field names and serialization contracts. Unknown extensions can live here.

**Storage records** hold revisions for CAS, which are not domain fields.

Collapsing all three into a raw `Map<String,Object>` shared across the app lets any layer mutate keys unexpectedly, blurring responsibility for validation and versioning.

### 10.1. Why Use Java `record`?

Java 17 `record`s suit immutable value carriers whose compact constructors enforce invariants.

However, a `record` provides only **shallow** immutability: if it holds a mutable `Map` or `List`, defensive copying is required. Here, V2 carries an extension map whose constructor uses `Map.copyOf` and blocks reserved-key collisions.

### 10.2. Why Avoid an Inheritance Hierarchy for V1/V2?

Both schemas are modeled as **two distinct value types** with dedicated decoders and writers. Instead of scattering `if (version)` across business logic, we convert at the boundary:

```text
wire -> version adapter -> canonical V2 domain
```

This concentrates compatibility logic at the **boundary**, letting core algorithms operate over one consistent contract.

### 10.3. Boundaries Not to Forget

When scaling to multi-entity schemas, `CourseRow` is not alone: foreign keys, edge tables, indexes, event payloads, and query projections must also sit inside compatible version/transaction boundaries. If starting from an object graph, stabilize IDs before converting to ID-keyed records.

## 11. Preparing the Practice Environment

Requirements:

```text
JDK 17 or newer
Java editor or text editor
Terminal
No Maven, Gradle, or external libraries required
```

Save the code as **`TwoVersionSchemaMigrationLab.java`**, then run:

```bash
javac TwoVersionSchemaMigrationLab.java
java TwoVersionSchemaMigrationLab
```

The program uses `record`, `enum`, `Map.copyOf`, and `ConcurrentHashMap.replace` to model three boundaries:

```text
CourseV1 / CourseV2        Domain contract
       |
       v
Map<String,String>         Wire schema
       |
       v
Stored(revision,wire)      Storage and CAS
```

**Note:** The `key=value` format is a pedagogical model, not a production parser. It supports neither multiline values, binary payloads, general escaping, nor nested structures. Production systems must use proper serialization protocols and schema validation with resource quotas.

## 12. Java 17: Complete Program

Every test throws `AssertionError` if observed behavior differs from expectations. The lab runner uses standard JDK 17 APIs only.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class TwoVersionSchemaMigrationLab {
    private TwoVersionSchemaMigrationLab() {}

    private static final String DEFAULT_LOCALE = "vi-VN";
    private static final int MAX_WIRE_LENGTH = 100_000;

    private static final Set<String> CORE = Set.of(
            "courseId", "name", "active", "title",
            "status", "locale", "schemaVersion"
    );

    private enum Status {
        ACTIVE, PAUSED, ARCHIVED
    }

    private static void require(
            boolean condition, String message
    ) {
        if (!condition) {
            throw new IllegalArgumentException(message);
        }
    }

    private static void check(
            boolean condition, String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static String requiredText(
            String text, String field
    ) {
        require(
                text != null && !text.isBlank(),
                field + " must not be blank"
        );
        return text;
    }

    private static Map<String, String> extensions(
            Map<String, String> source
    ) {
        Objects.requireNonNull(source);
        Map<String, String> copy = new HashMap<>();

        for (Map.Entry<String, String> e
                : source.entrySet()) {
            String key = e.getKey();
            String value = e.getValue();

            require(
                    key != null
                            && key.matches(
                                    "x\\.[A-Za-z0-9._-]+"
                            ),
                    "Extensions must use x.* keys"
            );

            require(
                    !CORE.contains(key),
                    "Extensions cannot override core fields"
            );

            require(
                    value != null,
                    "Null extension value"
            );

            copy.put(key, value);
        }

        return Map.copyOf(copy);
    }

    private record CourseV1(
            long courseId,
            String name,
            boolean active
    ) {
        CourseV1 {
            require(
                    courseId > 0,
                    "ID must be positive"
            );
            name = requiredText(name, "name");
        }
    }

    private record CourseV2(
            long courseId,
            String title,
            Status status,
            String locale,
            Map<String, String> extra
    ) {
        CourseV2 {
            require(
                    courseId > 0,
                    "ID must be positive"
            );

            title = requiredText(title, "title");
            Objects.requireNonNull(status, "status");

            locale = requiredText(locale, "locale");

            // Simplified contract for lab only.
            require(
                    locale.matches("[a-z]{2}-[A-Z]{2}"),
                    "Locale must match xx-YY"
            );

            extra = extensions(extra);
        }
    }

    private record Stored(
            long revision,
            Map<String, String> wire
    ) {
        Stored {
            require(
                    revision >= 0,
                    "revision must be non-negative"
            );
            wire = Map.copyOf(
                    Objects.requireNonNull(wire)
            );
        }
    }

    private static String field(
            Map<String, String> map,
            String key
    ) {
        Objects.requireNonNull(map);
        String value = map.get(key);

        require(
                value != null,
                "Missing field " + key
        );

        return value;
    }

    private static long courseId(
            Map<String, String> wire
    ) {
        String value = field(wire, "courseId");
        try {
            long id = Long.parseLong(value);
            require(id > 0, "ID must be positive");
            return id;
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException(
                    "ID is not a long", e
            );
        }
    }

    private static boolean active(
            String value
    ) {
        if ("true".equals(value)) {
            return true;
        }
        if ("false".equals(value)) {
            return false;
        }
        throw new IllegalArgumentException(
                "active must be exact true/false"
        );
    }

    private static Status status(String value) {
        try {
            return Status.valueOf(value);
        } catch (IllegalArgumentException e) {
            throw new IllegalArgumentException(
                    "Unknown status " + value, e
            );
        }
    }

    private static Map<String, String> readExtras(
            Map<String, String> wire
    ) {
        Map<String, String> result = new HashMap<>();

        for (Map.Entry<String, String> e
                : wire.entrySet()) {
            if (!CORE.contains(e.getKey())) {
                result.put(e.getKey(), e.getValue());
            }
        }

        // Unknown fields lacking x.* prefix:
        // reject rather than silently dropping.
        return extensions(result);
    }

    // V1 writer knows only the three legacy fields.
    private static Map<String, String> encodeV1(
            CourseV1 row
    ) {
        Objects.requireNonNull(row);

        return Map.of(
                "courseId", Long.toString(row.courseId()),
                "name", row.name(),
                "active", Boolean.toString(row.active())
        );
    }

    // V1 reader is explicitly defined to ignore
    // unknown fields. Not all V1 readers behave this way.
    private static CourseV1 decodeV1(
            Map<String, String> wire
    ) {
        return new CourseV1(
                courseId(wire),
                field(wire, "name"),
                active(field(wire, "active"))
        );
    }

    // Canonical V2 reader handles both V1 and V2 payloads.
    private static CourseV2 decodeAny(
            Map<String, String> wire
    ) {
        Objects.requireNonNull(wire);

        String schema = wire.getOrDefault(
                "schemaVersion", "1"
        );

        if ("1".equals(schema)) {
            CourseV1 old = decodeV1(wire);

            return new CourseV2(
                    old.courseId(),
                    old.name(),
                    old.active()
                            ? Status.ACTIVE
                            : Status.PAUSED,
                    DEFAULT_LOCALE,
                    readExtras(wire)
            );
        }

        require(
                "2".equals(schema),
                "Unsupported schema version: " + schema
        );

        CourseV2 newer = new CourseV2(
                courseId(wire),
                field(wire, "title"),
                status(field(wire, "status")),
                field(wire, "locale"),
                readExtras(wire)
        );

        boolean hasName = wire.containsKey("name");
        boolean hasActive = wire.containsKey("active");

        require(
                hasName == hasActive,
                "Legacy aliases must appear as a complete pair"
        );

        if (hasName) {
            CourseV1 alias = decodeV1(wire);

            require(
                    newer.status() != Status.ARCHIVED,
                    "ARCHIVED cannot be represented in V1"
            );

            require(
                    newer.title().equals(alias.name()),
                    "name/title mismatch"
            );

            require(
                    (newer.status() == Status.ACTIVE)
                            == alias.active(),
                    "status/active mismatch"
            );
        }

        return newer;
    }

    // V2 writer compatible with V1 readers across
    // the ACTIVE/PAUSED domain subset.
    private static Map<String, String> encodeDual(
            CourseV2 row
    ) {
        Objects.requireNonNull(row);
        require(
                row.status() != Status.ARCHIVED,
                "Cannot dual-write ARCHIVED"
        );

        Map<String, String> fields =
                new HashMap<>(row.extra());

        fields.put("schemaVersion", "2");
        fields.put(
                "courseId",
                Long.toString(row.courseId())
        );

        fields.put("title", row.title());
        fields.put("status", row.status().name());
        fields.put("locale", row.locale());

        fields.put("name", row.title());
        fields.put(
                "active",
                Boolean.toString(
                        row.status() == Status.ACTIVE
                )
        );

        return Map.copyOf(fields);
    }

    // V2-only: permitted only after cutover.
    private static Map<String, String> encodeV2Only(
            CourseV2 row
    ) {
        Objects.requireNonNull(row);

        Map<String, String> fields =
                new HashMap<>(row.extra());

        fields.put("schemaVersion", "2");
        fields.put(
                "courseId",
                Long.toString(row.courseId())
        );
        fields.put("title", row.title());
        fields.put("status", row.status().name());
        fields.put("locale", row.locale());

        return Map.copyOf(fields);
    }

    private static void checkWireEntry(
            String key, String value
    ) {
        require(
                key != null
                        && key.matches(
                                "[A-Za-z][A-Za-z0-9._-]*"
                        ),
                "Invalid key"
        );

        require(
                value != null
                        && value.indexOf('\n') < 0
                        && value.indexOf('\r') < 0,
                "Invalid value"
        );
    }

    // Canonical order for comparing fixtures/replay.
    private static String encodeLines(
            Map<String, String> wire
    ) {
        Objects.requireNonNull(wire);
        StringBuilder out = new StringBuilder();

        for (Map.Entry<String, String> e
                : new TreeMap<>(wire).entrySet()) {
            checkWireEntry(
                    e.getKey(), e.getValue()
            );
            out.append(e.getKey())
                    .append('=')
                    .append(e.getValue())
                    .append('\n');
        }

        require(
                out.length() > 0
                        && out.length() <= MAX_WIRE_LENGTH,
                "Invalid payload"
        );

        return out.toString();
    }

    // Parser supports strictly one key=value per line.
    private static Map<String, String> decodeLines(
            String text
    ) {
        require(
                text != null && !text.isEmpty()
                        && text.length() <= MAX_WIRE_LENGTH,
                "Empty or oversized payload"
        );
        require(
                text.endsWith("\n"),
                "Payload must end with newline"
        );

        Map<String, String> result = new HashMap<>();
        String[] lines = text.split("\n", -1);

        for (int i = 0; i < lines.length - 1; i++) {
            String line = lines[i];

            int separator = line.indexOf('=');
            require(
                    separator > 0,
                    "Line missing key=value"
            );

            String key = line.substring(
                    0, separator
            );
            String value = line.substring(
                    separator + 1
            );

            checkWireEntry(key, value);

            require(
                    !result.containsKey(key),
                    "Duplicate key: " + key
            );

            result.put(key, value);
        }

        return Map.copyOf(result);
    }

    // Per-record CAS with bounded retries.
    private static boolean backfillOne(
            ConcurrentHashMap<Long, Stored> store,
            long id
    ) {
        require(id > 0, "ID must be positive");

        for (int attempt = 0; attempt < 100; attempt++) {
            Stored before = store.get(id);
            require(
                    before != null,
                    "Missing course"
            );

            String schema = before.wire()
                    .getOrDefault(
                            "schemaVersion", "1"
                    );

            // Prevent old backfill jobs from re-adding
            // legacy aliases after V2-only cutover.
            require(
                    !"2".equals(schema)
                            || before.wire()
                                    .containsKey("name"),
                    "Backfill ran after V2-only cutover"
            );

            CourseV2 converted = decodeAny(
                    before.wire()
            );

            require(
                    converted.courseId() == id,
                    "Storage key differs from entity ID"
            );

            Map<String, String> target =
                    encodeDual(converted);

            if (before.wire().equals(target)) {
                // Idempotent; do not bump revision.
                return false;
            }

            Stored after = new Stored(
                    Math.addExact(
                            before.revision(), 1L
                    ),
                    target
            );

            if (store.replace(id, before, after)) {
                return true;
            }

            // CAS failed: recompute on newer state.
        }

        throw new IllegalStateException(
                "Too many CAS conflicts"
        );
    }

    private static void expectInvalid(
            Runnable run, String scenario
    ) {
        boolean rejected = false;

        try {
            run.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        check(
                rejected,
                "Expected rejection: " + scenario
        );
    }

    public static void main(String[] args)
            throws Exception {
        CourseV1 old = new CourseV1(
                42L,
                "Data Oriented Programming",
                true
        );

        Map<String, String> mutable =
                new HashMap<>(encodeV1(old));
        mutable.put(
                "x.importTag", "legacy-batch-01"
        );
        Map<String, String> legacy =
                Map.copyOf(mutable);

        // A: V1 reader reads legacy record.
        check(
                decodeV1(legacy).equals(old),
                "V1 round-trip"
        );

        // B: V2 reader upgrades V1 to canonical data.
        CourseV2 canonical = decodeAny(legacy);

        check(
                canonical.courseId() == 42L,
                "Identity changed"
        );
        check(
                canonical.title().equals(old.name()),
                "Title changed"
        );
        check(
                canonical.status() == Status.ACTIVE,
                "active mapping"
        );
        check(
                canonical.locale().equals("vi-VN"),
                "Default locale"
        );
        check(
                "legacy-batch-01".equals(
                        canonical.extra()
                                .get("x.importTag")
                ),
                "Lost extension"
        );

        // C: V2 dual-format reads properly on both readers.
        Map<String, String> dual =
                encodeDual(canonical);

        check(
                decodeV1(dual).equals(old),
                "V1 reads dual"
        );
        check(
                decodeAny(dual).equals(canonical),
                "V2 reads dual"
        );

        // D: Deterministic wire round-trip.
        String encoded = encodeLines(dual);

        check(
                decodeLines(encoded).equals(dual),
                "parse wire"
        );
        check(
                encodeLines(
                        decodeLines(encoded)
                ).equals(encoded),
                "canonical encoding"
        );

        // E: V2-only cannot be read by V1.
        Map<String, String> onlyV2 =
                encodeV2Only(canonical);

        check(
                decodeAny(onlyV2).equals(canonical),
                "V2-only round-trip"
        );
        expectInvalid(
                () -> decodeV1(onlyV2),
                "V1 reader sees V2-only"
        );

        // F: ARCHIVED is valid only in V2-only.
        CourseV2 archived = new CourseV2(
                42L,
                "Data Oriented Programming",
                Status.ARCHIVED,
                "vi-VN",
                Map.of()
        );

        check(
                decodeAny(
                        encodeV2Only(archived)
                ).equals(archived),
                "ARCHIVED V2-only"
        );
        expectInvalid(
                () -> encodeDual(archived),
                "Dual-format ARCHIVED"
        );

        // G: Reject missing/invalid version/fields.
        expectInvalid(
                () -> decodeV1(Map.of(
                        "courseId", "42",
                        "name", "DOP"
                )),
                "missing active"
        );

        expectInvalid(
                () -> decodeV1(Map.of(
                        "courseId", "42",
                        "name", "DOP",
                        "active", "yes"
                )),
                "invalid boolean"
        );

        expectInvalid(
                () -> decodeAny(Map.of(
                        "schemaVersion", "3",
                        "courseId", "42"
                )),
                "unknown schema"
        );

        Map<String, String> aliasConflict =
                new HashMap<>(dual);

        aliasConflict.put("name", "Other title");

        expectInvalid(
                () -> decodeAny(aliasConflict),
                "name/title conflict"
        );

        Map<String, String> missingAlias =
                new HashMap<>(dual);

        missingAlias.remove("active");

        expectInvalid(
                () -> decodeAny(missingAlias),
                "partial alias"
        );

        Map<String, String> wrongStatus =
                new HashMap<>(dual);

        wrongStatus.put("status", "DELETED");

        expectInvalid(
                () -> decodeAny(wrongStatus),
                "unknown status"
        );

        expectInvalid(
                () -> decodeLines(
                        "courseId=42\n"
                                + "courseId=43\n"
                ),
                "duplicate wire key"
        );

        expectInvalid(
                () -> decodeAny(Map.of(
                        "courseId", "42",
                        "name", "DOP",
                        "active", "true",
                        "unknownField", "value"
                )),
                "unnamespaced unknown field"
        );

        expectInvalid(
                () -> new CourseV2(
                        42L, "DOP",
                        Status.ACTIVE, "vi-VN",
                        Map.of("status", "PAUSED")
                ),
                "core field in extras"
        );

        // H: CAS backfill; retry keeps revision unchanged.
        ConcurrentHashMap<Long, Stored> store =
                new ConcurrentHashMap<>();

        store.put(
                42L, new Stored(10L, legacy)
        );

        check(
                backfillOne(store, 42L),
                "Initial migration"
        );

        Stored upgraded = store.get(42L);

        check(
                upgraded.revision() == 11L,
                "revision did not increment"
        );

        check(
                decodeAny(upgraded.wire())
                        .equals(canonical),
                "Wrong backfill payload"
        );

        check(
                !backfillOne(store, 42L),
                "Retry must be a no-op"
        );

        check(
                store.get(42L).revision() == 11L,
                "Retry bumped revision"
        );

        // I: Two workers race on the same ID.
        store.put(
                99L,
                new Stored(
                        3L,
                        encodeV1(new CourseV1(
                                99L, "Concurrency",
                                false
                        ))
                )
        );

        ExecutorService workers =
                Executors.newFixedThreadPool(2);

        try {
            Future<Boolean> first = workers.submit(
                    () -> backfillOne(store, 99L)
            );

            Future<Boolean> second = workers.submit(
                    () -> backfillOne(store, 99L)
            );

            boolean a = first.get();
            boolean b = second.get();

            check(
                    a != b,
                    "Exactly one migration may commit"
            );

            check(
                    store.get(99L).revision() == 4L,
                    "CAS incremented revision multiple times"
            );

            check(
                    decodeAny(
                            store.get(99L).wire()
                    ).status() == Status.PAUSED,
                    "active=false must map to PAUSED"
            );
        } finally {
            workers.shutdownNow();
        }

        // J: Simulate risk of V1 full-replace writer.
        Map<String, String> oldOverwrite =
                encodeV1(old);

        check(
                !oldOverwrite.containsKey("title")
                        && !oldOverwrite
                                .containsKey("locale"),
                "V1 full replace must not emit V2 fields"
        );

        System.out.println(
                "PASS: V1/V2 compatibility matrix"
        );
        System.out.println(
                "PASS: dual-format semantic constraints"
        );
        System.out.println(
                "PASS: V2-only and ARCHIVED safety"
        );
        System.out.println(
                "PASS: wire canonicalization and rejects"
        );
        System.out.println(
                "PASS: CAS idempotent backfill"
        );
        System.out.println(
                "PASS: concurrent migration verification"
        );
        System.out.println(
                "WARNING: V1 full replace can lose V2 fields"
        );
        System.out.println(
                "ALL LAB ASSERTIONS PASSED"
        );
    }
}
```

### 12.1. Expected Output Format

```text
PASS: V1/V2 compatibility matrix
PASS: dual-format semantic constraints
PASS: V2-only and ARCHIVED safety
PASS: wire canonicalization and rejects
PASS: CAS idempotent backfill
PASS: concurrent migration verification
WARNING: V1 full replace can lose V2 fields
ALL LAB ASSERTIONS PASSED
```

This shows the **expected output when the program runs cleanly**, not a capture of a pre-verified execution. If any assertion fails, diagnose the root cause instead of deleting the assertion.

### 12.2. Why Two Row Types?

`CourseV1` and `CourseV2` express **two distinct business contracts**. Conversion code sits at the `decodeAny()` boundary; new algorithms understand only `CourseV2` rather than dragging `if (schemaVersion)` into every business operation.

### 12.3. Why Keep `revision` Outside the Wire Payload?

`schemaVersion` selects how to decode. `revision` guards updates against lost updates. A record's title may be edited dozens of times without changing schemas, so one number should never do both jobs.

### 12.4. Why Have `extra`?

The V2 reader recognizes extensions under the `x.*` namespace; they survive decode/encode without being stripped. Unknown keys outside that namespace are rejected rather than silently dropped during an update.

**A reader ignoring unknown fields and a writer preserving unknown fields are two different properties.** The lab's V1 reader intentionally ignores unknowns, yet the V1 writer constructs a brand-new map from three fields, losing extensions on full replace.

### 12.5. Why Never Auto-Downgrade `ARCHIVED`?

V1 has only `active=true/false`; `ARCHIVED` differs semantically from `PAUSED`. If a dual writer emitted `active=false` for both, V1 could allow edits on an archived course. That is **semantic corruption** even though parsing succeeds.

### 12.6. Why Validate Aliases on Read?

In dual-format, `name` and `title` must match, and `active` must match `status`. Checking this turns **cross-version drift** into a visible error instead of letting V1 and V2 observe two conflicting truths.

### 12.7. Why Does the Parser Reject Duplicate Keys?

A payload like:

```text
courseId=42
courseId=77
```

must never let a library silently pick first-wins or last-wins. Rejecting duplicates before building the map ensures IDs, versions, and permission-related fields carry **one unambiguous meaning**.

### 12.8. Why Serialize Using `TreeMap`?

`Map.copyOf` makes no iteration-order guarantee. Sorting keys before formatting wire lines yields deterministic canonical fixtures for comparison and replay. On its own, this **neither signs data, guards tampering, nor produces standard JSON**.

### 12.9. Why Does Backfill Use CAS?

Suppose a migration worker reads revision 10 while another writer already advanced the row to revision 11. Instead of overwriting newer data, `replace(key, expected, replacement)` fails and the migrator re-reads.

If the target payload already matches, backfill returns `false` **without bumping revision**. Retrying after a lost ACK creates zero spurious updates.

### 12.10. Program Limitations

- CAS protects **a single map entry inside one JVM**, not a SQL or distributed transaction.
- `Map<String,String>` is an educational wire abstraction without general escaping or nested schemas.
- Default locale is an **illustrative domain rule**, unsuitable across arbitrary multilingual catalogs.
- The V1 reader assumes unknown keys are ignored; another binary may be strict.
- Does not eliminate V1 full-replace writers wiping new fields.
- Lacks network faults, CDC, outbox, WAL, and backup/restore.
- Performs no cross-table foreign-key/cycle validation.
- The concurrency test checks one tiny race schedule, not all interleavings.
- `x.*` extensions undergo no business validation; sensitive metadata may require quotas and authorization.
- Java 17 code is a **practice model**, not a substitute for real toolchain builds, QA, and infrastructure tests.

## 13. Transformations You Must Be Able to Explain

### 13.1. Mapping From V1

```text
V1:
  courseId=42
  name=DOP
  active=false

Canonical V2:
  courseId=42
  title=DOP
  status=PAUSED
  locale=vi-VN
```

If a V1 source includes English courses, defaulting `vi-VN` would mislabel them. In the lab we accept this because the synthetic source dataset is assumed Vietnamese. A real migration must determine the true provenance of defaults.

### 13.2. Dual-Format Only Within the Compatible Subset

```text
schemaVersion=2
courseId=42
name=DOP
active=false
title=DOP
status=PAUSED
locale=vi-VN
```

V1 readers extract the three legacy fields; V2 readers read new fields and validate aliases. `ARCHIVED` is blocked because no **lossless** V1 mapping exists.

### 13.3. V2-Only Is a New Schema Contract

```text
schemaVersion=2
courseId=42
title=DOP
status=ARCHIVED
locale=vi-VN
```

The lab's V1 reader requires `name/active` and therefore fails. Enable this format only once all relevant V1 readers are upgraded — including batch jobs, offline clients, and delayed queue consumers.

### 13.4. Alias Conflict

```text
name=Old title
title=New title
active=true
status=ACTIVE
```

Do not silently pick `title` and ignore `name`: V1 and V2 would see **different titles**. The V2 reader rejects it so operators can quarantine or repair under audit policy.

### 13.5. Unknown Schema Version

On seeing `schemaVersion=3`, the V2 decoder **rejects** because V3 semantics are unknown. A V1 reader might ignore the marker yet gains **no semantic guarantee**; successfully parsing syntax is not the same as understanding business logic.

## 14. Idempotent Backfill vs. Multi-Table Data Migration

In the lab:

```text
Stored(revision=10, V1)
    |
    | read + decode + encodeDual
    v
Stored(revision=11, V2 dual)
```

Retry:

```text
Stored(revision=11, V2 dual)
    |
    | target == current
    v
no change
```

If multiple workers process the same ID, only one CAS update commits. Losing workers re-read and skip redundant writes.

However, when sources include:

```text
courses
lessons
enrollments
prerequisite edges
analytics projections
```

single-row CAS cannot automatically guard cross-table relationships. Multi-table invariants require transactions, consistent snapshots, and foreign-key checks.

### 14.1. V1 Full-Replace Writer Scenario

Even during dual-write, an un-updated V1 writer may still execute:

```text
UPDATE whole record:
  courseId=42
  name=DOP updated
  active=true
```

If storage applies **full replacement**, that wipes `title`, `status`, `locale`, and extensions. A V2 reader can then fall back to V1 defaults, losing `en-US` and metadata.

Mitigations:

- Consolidate write authority under one **authoritative writer**.
- Route old clients through a command adapter.
- Use field-scoped patches inside transactions that preserve unknown fields.
- Require `expectedRevision` on writes, rejecting stale overwrites.
- Gate V2-only features until old writers are retired.
- Alert on the rate of records reverting from V2 back to V1.

### 14.2. Why Never Default to `ON CONFLICT DO NOTHING`?

If the same ID carries a conflicting payload, ignoring the conflict silently retains stale data. Always distinguish:

```text
same identity + same payload     -> idempotent repeat
same identity + new revision     -> valid update with checks
same identity + conflicting data -> reject/reconcile
```

Never silence conflicts just to report 100% migration success.

## 15. Deployment Strategy: Expand → Migrate → Contract

Safe schema rollouts almost **never switch every component at once**. During a rolling deployment, multiple actors coexist:

```text
V1 API nodes
V2 API nodes
V1 background jobs
V2 migration workers
In-flight V1 queue events
V2 consumers
Un-updated offline clients
```

Hence we need a state sequence with **transition gates**:

```mermaid
flowchart TD
    A[Audit V1 contracts] --> B[EXPAND: add V2 schema fields]
    B --> C[Deploy V2 readers supporting both V1 and V2]
    C --> D[Route writes through dual-format bridge]
    D --> E[MIGRATE: backfill and reconcile]
    E --> F{Old readers/writers retired?}
    F -->|No| E
    F -->|Yes| G[Enable V2-only and new states]
    G --> H[Observe and verify]
    H --> I[CONTRACT: drop V1 aliases]
```

This diagram shows a **reference plan**, not a promise that all storage engines deploy in identical order. Map real reader/writer boundaries first and verify interactions prior to cutover.

### 15.1. EXPAND: Add New Fields Without Deleting Old Ones

First expand storage schema to hold both:

```text
name, active          legacy columns
title, status, locale new columns
```

Prevent active old writers from performing **full replaces that wipe new columns**. That may require adapters, patch semantics, or versioned database triggers with semantic validation — not just `ALTER TABLE ADD COLUMN`.

**Do not drop `name/active` here.**

### 15.2. Deploy Dual-Version Readers

New readers understand both formats:

```text
V1 row  -> defaults + mapping -> CourseV2
V2 dual -> validate aliases   -> CourseV2
```

At this point, new readers work over un-backfilled rows. This establishes **backward reading compatibility**; it does not mean writers may emit arbitrary new states yet.

### 15.3. Move Writes Behind an Authoritative Bridge

Before enabling durable new fields, decide who serves as **authoritative writer**.

One pattern:

```text
V1 client ----> command adapter ----\
                                      \
                                       V2 owner -> durable commit
                                      /
V2 client --------------------------/
```

The owner reads the current revision, validates commands, updates canonical V2 state, emits legacy aliases while V1 readers remain, and commits via optimistic concurrency/transactions.

Never allow V1 clients to full-replace new records while dropping unknown fields.

### 15.4. MIGRATE: Checkpointed Batched Backfill

Upgrade legacy V1 records to V2 dual-format in retryable partitions or ID batches:

```text
Read stable source at revision R
  -> decode V1
  -> encode dual
  -> verify V1 + V2 reads
  -> CAS/transactional write if revision R unchanged
  -> advance checkpoint after durable commit
```

On CAS failure, re-read fresh source state; never overwrite from a stale snapshot. When a row is already migrated, re-running must be a no-op.

**Never treat "scanned up to ID 5000" as "all prior IDs committed"** when partial errors, partitions, or incomplete retries exist.

### 15.5. Shadow Reads and Reconciliation

Before switching production reads to V2, you can compare both paths in parallel:

```text
request -> V1 view -> client response
       \-> V2 view -> canonical diff
```

Ensure shadow paths cause zero side effects and cap resource usage so load does not double uncontrollably. Compare records from the **same snapshot/version**; otherwise concurrent updates between reads look like migration bugs.

### 15.6. Cutover and Enabling New Features

Switch to V2-only writers and `ARCHIVED` only when:

- No V1 readers remain that need to read V2-only rows.
- No V1 writers remain that could erase V2 fields.
- V1 event consumers/queue backlogs are drained per policy.
- Backfill is complete and reconciled.
- Error/mismatch/retry metrics lie within budgets.
- Rollback strategy either handles new data or formally accepts a one-way boundary.

**Enabling a new enum value is a business capability change**, distinct from merely adding a column.

### 15.7. CONTRACT: Removing Legacy Schema

After an observation window, delete `name/active` aliases and legacy code paths once truly unused.

**Never contract while weekly cron jobs** or offline mobile clients can still emit V1 payloads. Perform a full consumer inventory rather than inspecting live pods alone.

## 16. SQL Schema Example and Atomicity

Suppose PostgreSQL starts with V1 table:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    name TEXT NOT NULL,
    active BOOLEAN NOT NULL,
    revision BIGINT NOT NULL DEFAULT 0
);
```

During expand:

```sql
ALTER TABLE courses
    ADD COLUMN title TEXT,
    ADD COLUMN status TEXT,
    ADD COLUMN locale TEXT;
```

Here, **new columns start nullable** so un-migrated V1 rows continue working. Depending on database engine and version, verify online DDL behavior, table locks, index builds, and replication lag separately.

### 16.1. Canonical Reads During Transition

Illustrative query:

```sql
SELECT
    course_id,
    COALESCE(title, name) AS canonical_title,
    COALESCE(
        status,
        CASE WHEN active
             THEN 'ACTIVE'
             ELSE 'PAUSED'
        END
    ) AS canonical_status,
    COALESCE(locale, 'vi-VN') AS canonical_locale,
    revision
FROM courses
WHERE course_id = :id;
```

**Weakness:** `COALESCE` bridges missing fields yet **fails to detect alias drift**. If `title <> name`, it silently picks `title`. Domain validators still need consistency checks.

### 16.2. Backfilling One Row with a Revision Guard

An illustrative equivalent statement:

```sql
UPDATE courses
SET
    title = name,
    status = CASE WHEN active
                  THEN 'ACTIVE'
                  ELSE 'PAUSED'
             END,
    locale = COALESCE(locale, 'vi-VN'),
    revision = revision + 1
WHERE course_id = :id
  AND revision = :expected_revision
  AND title IS NULL
  AND status IS NULL;
```

Before production use, verify:

- The `revision` increment contract across **all** writers.
- Whether partially backfilled rows can exist.
- Whether `title` non-null with `status` null requires quarantine.
- Whether old writers still touch `name/active` post-backfill.
- Constraints, transactions, and retry/backoff policies.
- Whether 0 affected rows means missing, already migrated, or conflicted — never assume all zeros are success.

Under concurrent updates, pair with proper **transaction snapshots + CAS**. This SQL snippet illustrates a single step, not an end-to-end workflow.

### 16.3. Dual SQL Writers Must Update Within One Transaction

Illustrative update during the `ACTIVE`/`PAUSED`-only phase. Boolean `active` is derived explicitly via `CASE` from `:new_status` to avoid mixing assignment and comparison syntax:

```sql
UPDATE courses
SET
    name = :new_title,
    title = :new_title,
    active = CASE WHEN :new_status = 'ACTIVE'
                  THEN TRUE ELSE FALSE END,
    status = :new_status,
    locale = :new_locale,
    revision = revision + 1
WHERE course_id = :id
  AND revision = :expected_revision
  AND :new_status IN ('ACTIVE', 'PAUSED');
```

This is **illustrative SQL**, not tested against a live database. Behavior depends on driver parameter binding and application-layer validation. Treat 0 affected rows as missing, conflict, or disallowed status — never as a committed write.

### 16.4. Tighten Constraints Only After Data Is Clean

Once zero un-backfilled V1 rows remain:

```sql
ALTER TABLE courses
    ADD CONSTRAINT valid_status
    CHECK (status IN (
        'ACTIVE', 'PAUSED', 'ARCHIVED'
    ));
```

After reconciliation, enforce `NOT NULL` on V2 columns and drop V1 columns during contract. Timing must account for old readers/writers and rollout mechanics, not merely `COUNT(*) WHERE status IS NULL = 0`.

### 16.5. Transactions and Off-DB State

A SQL row update and a message sent to an external queue **are not automatically atomic**. Keeping search/read projections synchronized commonly uses a transactional outbox:

```text
transaction:
  UPDATE authoritative course row
  INSERT outbox event with eventId + revision
commit

relay:
  publish outbox event

consumer:
  deduplicate eventId
  apply monotonic revision rule
  update projection
```

Consumers must handle duplicate deliveries, reordering/gaps, and tombstones per protocol. That extension goes beyond the in-memory Java CAS map.

## 17. Batched Migration: Checkpointing and Retries

Suppose one million courses are processed in batches of up to 500 IDs:

```text
batch 1: IDs 1..500
batch 2: IDs 501..1000
...
```

When IDs are sparse or multi-tenant, partition using a **stable cursor** instead of assuming contiguous integers.

Workflow outline:

```text
for each partition:
    load next batch from stable checkpoint
    for each course:
        read current revision
        convert with version-aware codec
        validate expected contract
        CAS update or classify conflict
    persist per-item outcomes
    advance contiguous completed checkpoint only
```

### 17.1. Per-Item Outcome Classification

Track explicit states:

| Status | Meaning | Next Step |
| --- | --- | --- |
| `MIGRATED` | Written cleanly to new schema | Advance checkpoint |
| `ALREADY_CURRENT` | Already valid; idempotent no-op | Advance checkpoint |
| `CONFLICT_RETRYABLE` | Revision shifted mid-write | Re-read with backoff |
| `INVALID_DATA` | Bad enum, ID, or alias | Quarantine / repair |
| `UNKNOWN_COMMIT` | Client timed out before ACK | Re-read; never blindly replay side effects |
| `PERMANENT_FAILURE` | Disallowed by contract | Escalate; never skip silently |

Mark a checkpoint "completed" only when every item up to that boundary is resolved per policy. Unrepairable IDs may go into an **owner-assigned exception ledger**, provided reports never claim 100% migrated while IDs remain unresolved.

### 17.2. Why Quotas Matter

Backfills add load to databases and networks, risking user traffic. Bound:

```text
maxRowsPerBatch
maxBytesPerBatch
maxInFlightBatches
maxOutstandingTransactions
maxRetries
maxRetryAge
targetDBCpu / replicationLag / errorBudget
```

Never chase raw throughput with unbounded batches that trigger production outages.

### 17.3. Idempotency When ACKs Drop

A committed batch whose ACK is lost may retry. Keyed `UPSERT` alone fails if payloads differ:

```text
same ID + same revision/operation -> idempotent
same ID + conflicting payload     -> conflict
```

Verify commits via revisions, commit receipts, or row contents. Avoid blind `ON CONFLICT DO NOTHING` without checking semantic equivalence.

## 18. CDC and Backfilling While Source Mutates

On live services, a single copy pass misses updates arriving after the initial snapshot.

A staged plan:

```text
S0: take source snapshot at checkpoint C0
B1: backfill rows as-of C0
B2: consume post-C0 changes in commit order
B3: apply idempotent updates up to checkpoint C1
B4: verify target and current source share identical logical state
B5: switch readers or authoritative writers
```

**Never confuse "saw the newest event" with "processed continuously up to that checkpoint"** when events can arrive out of order.

### 18.1. Schema Version Is Not Commit Order

An event with `schemaVersion=2` is not guaranteed newer than an event with `schemaVersion=1`: a remaining V1 writer can emit older-format events after a V2 event.

Schema version chooses the decoder; logical event ordering needs revisions, sequence numbers, or transaction log offsets.

### 18.2. Duplicates, Reordering, and Gaps

Example:

```text
eventId=A, revision=10, schemaVersion=1
eventId=C, revision=12, schemaVersion=2
eventId=B, revision=11, schemaVersion=2
eventId=C, revision=12, duplicate
```

If sequential per-revision semantics apply, a projector cannot mark `12` complete before seeing `11`; buffer, replay, or rebuild per policy.

When maintaining **latest complete snapshots** under total version order, other rules may apply, though same-version conflicting payloads still require detection.

### 18.3. Deletes and Tombstones

If source deletes course 42 after snapshot C0 yet before cutover, target must observe the delete/tombstone. Replaying only rows and updates can **resurrect** deleted course 42.

With soft-deletes, align retention, authorization, foreign keys, and read projections accordingly.

## 19. Shadow Reads and Canonical Comparison

Two versions differ in shape:

```text
V1: courseId, name, active
V2: courseId, title, status, locale
```

Never compare raw maps with plain equality and flag diffs, because new fields are **expected changes**.

### 19.1. Canonical Comparison View

Define a shared semantic view:

```text
courseId
canonicalTitle
canonicalActiveState (ACTIVE/PAUSED)
locale/default policy
revision/checkpoint
```

Project every reader onto this canonical view under agreed mappings.

Once V2 contains `ARCHIVED`, **no lossless legacy canonical state exists**; handle via dedicated rules or exclude archived rows during phases where V1 readers are still monitored, documenting why.

### 19.2. Comparing Consistent Snapshots

One request might read V1 at revision 42 and V2 at revision 43. That diff reflects an in-flight write rather than a converter bug.

Better:

```text
Read source and target as-of the same checkpoint C
Compare canonical values per entity ID
```

Under eventual consistency, record allowable lag bounds and compare by watermark/checkpoint instead of alarming on transient lag windows.

### 19.3. Invariants to Reconcile

- Zero lost or duplicated course IDs.
- `name/title` match per policy.
- `active/status` match within representable domain.
- Default locale provenance is documented.
- Preserved extensions remain intact.
- Revisions never regress or overwrite silently.
- Unknown schemas never coerce silently.
- Permissions and tenant scopes remain unchanged.
- Cross-record links/foreign keys remain intact.
- Deletes/tombstones are applied faithfully.

Canonical bytes/hashes sorted by ID speed up bulk checks, provided **per-row drill-down** exists whenever hashes diverge; a hash mismatch alone explains nothing.

## 20. Rollback: Redeploying V1 Code Is Not Always Possible

Suppose production has already seen:

```text
Course 42:
  status=ARCHIVED
  locale=en-US
  name/active aliases removed
```

At this stage, the V1 binary lacks information to read or write cleanly. "Rolling back" by redeploying V1 **cannot restore schema or business semantics**.

### 20.1. Rollback Tiers

**Expand phase:** usually reversible to old readers while legacy fields and writer protections remain.

**Dual-format phase:** readers can roll back to V1 for the `ACTIVE/PAUSED` subset, provided old writers are blocked from erasing meaningful new V2 fields.

**Post V2-only and `ARCHIVED`:** may require **forward fixes**, controlled restoration, or pre-approved business downgrade rules — never assume reversibility.

**Post contract/dropped columns:** rolling back schemas is much harder than rolling back code, often demanding reverse backfills or snapshot restores.

### 20.2. Gate Before Entering Irreversible Phases

Before enabling V2-only:

```text
all V1 readers retired?
all V1 full-replace writers retired?
unknown V1 consumers inventoried?
all migrations reconciled?
audit & backup verified?
rollback method explicit?
latency/error budgets healthy?
```

Until every item clears, hold feature flags in compatible mode rather than dropping legacy fields early.

### 20.3. Backups Must Pass Restore Drills

Having backups proves neither correct schema constraints nor acceptable restore times. Production readiness demands testing restores into isolated environments and measuring actual RPO/RTO.

## 21. Multi-Version Compatibility Test Matrix

Use this matrix as a **pre-deployment test plan**:

| Test ID | Writer / Source | Reader / Consumer | Expected |
| --- | --- | --- | --- |
| C01 | V1 legacy | V1 | PASS |
| C02 | V1 legacy | V2 | PASS + default locale |
| C03 | V2 dual ACTIVE | V1 | PASS + matching title/active |
| C04 | V2 dual PAUSED | V1 | PASS |
| C05 | V2 dual ACTIVE/PAUSED | V2 | PASS + alias validation |
| C06 | V2-only ACTIVE | V1 | REJECT |
| C07 | V2-only ARCHIVED | V2 | PASS |
| C08 | V2 dual ARCHIVED | Writer | REJECT |
| C09 | name != title | V2 | REJECT |
| C10 | active mismatches status | V2 | REJECT |
| C11 | missing one alias | V2 | REJECT |
| C12 | unknown status | V2 | REJECT |
| C13 | unknown schemaVersion | V2 | REJECT |
| C14 | missing courseId/title/status | V2 | REJECT |
| C15 | courseId <= 0 | Both | REJECT |
| C16 | legacy active=YES | Both | REJECT |
| C17 | `x.*` extension | V2 | PRESERVE |
| C18 | unknown unnamespaced key | V2 | REJECT per lab policy |
| C19 | duplicate key in raw text | Parser | REJECT |
| C20 | encode → decode → encode | Codec | CANONICAL |
| C21 | backfill pass 1 then retry | Migrator | Revision increments once |
| C22 | 2 workers backfill same ID | Migrator | One commits, one no-op |
| C23 | old full replace after V2 | Integration | DETECT/REJECT per policy |
| C24 | concurrent source update | Database CAS | Zero lost updates |
| C25 | delete during backfill | CDC | Record stays deleted |
| C26 | mixed V1 + V2 backlog | Consumer | Each decoded per schema |
| C27 | aligned checkpoint read | Shadow diff | Semantic equality |
| C28 | cutover `ARCHIVED` feature | V1 clients | Zero V1 clients remaining |

### 21.1. Why Test Actual Old Binaries?

`decodeV1()` in this lab ignores unknown fields by design. Yet a shipped V1 binary might:

- Enforce strict JSON schemas.
- Reject unfamiliar `schemaVersion` markers.
- Reject expanded enum/field bounds.
- Re-serialize via libraries that strip unknown fields.
- Validate inputs differently from V2 code.
- Serialize enum ordinals instead of symbolic names.

Critical compatibility tests should therefore exercise **actual deployed producer/consumer binaries or exact fixtures**, not merely two functions written together in one PR.

## 22. Adding Fault Injection

The Java tests cover invalid payloads and two workers racing CAS. Real infrastructure needs fault injection across every step:

```text
F1: Read source snapshot
F2: Build stable mapping
F3: Write V2 dual target
F4: Commit transaction
F5: Receive ACK
F6: Update checkpoint
F7: Publish CDC/outbox event
F8: Consume event
F9: Update read projection
F10: Flip feature flag
F11: Drop legacy column
```

### 22.1. Failure Matrix

| Fault | Risk | Detection & Recovery |
| --- | --- | --- |
| Crash pre-commit | Uncommitted staging work | Transaction rollback / restart |
| Crash post-commit pre-ACK | Retry duplicates writes | Idempotent receipt / re-read |
| Crash post-commit pre-checkpoint | Batch replay | Stable IDs + CAS/upsert checks |
| CAS conflict | Lost update if blind overwrite | Re-read revision and retry |
| Duplicate CDC | Double-applied counters | Dedup by event ID/version |
| Out-of-order CDC | Regressing state | Sequence gap / version policy |
| Missing delete event | Resurrected data | Tombstones / reconciliation |
| Old-writer full replace | Lost V2 fields | Write gate / patch / monitoring |
| Skewed-version shadow diff | False mismatches | Shared checkpoint / watermark |
| V1 reader hits V2-only | Parse failures | Cutover gate or pre-contract rollback |
| V2 `ARCHIVED` sent to V1 | Semantic corruption | Feature gate and rejection |
| Rollback after drop | Missing V1 columns | Planned forward fix / restore |

### 22.2. Testing Unknown Commit Outcomes

Suppose a write request times out with unknown commit outcome.

Wrong:

```text
Retry with a fresh ID
or
replay non-idempotent side effects
```

Better:

- Attach stable entity/operation IDs.
- Query commit receipts or current revisions.
- Retry only with idempotent/reconciliation checks.
- Never blindly resend emails, payments, or counter increments.

### 22.3. Stop and Resume

Backfills must tolerate stopping and resuming from checkpoints without relying on in-process Java object identity. If sources lack stable IDs, maintain a durable mapping table across restarts rather than keying by traversal order.

## 23. Protecting DOP Contracts Across Data Layout Evolution

Schema evolution impacts more than JSON or SQL. When course records are laid out in **SoA**:

```text
courseIds[]       long
activeFlags[]     boolean
titles[]          String
locales[]         String
```

evolving to V2:

```text
courseIds[]       long
statusCodes[]     byte/enum
titles[]          String
localeCodes[]     ...
```

requires versioning **every aligned column together**.

### 23.1. Stable IDs Differ From Slot Indices

`courseId=42` may live at `slot=17` before compaction/sorting and `slot=9` afterward. Entity IDs endure across migrations; slot indices shift.

Cached `idToSlot` maps need invalidation/versioning on layout changes. Never store `slot` as a durable foreign key.

### 23.2. Never Silently Alter Order

If V1 returned courses ordered by `position` and V2 moves into an ID map whose `HashMap` iteration dictates output, clients see reordered lists. Preserve explicit order via position/sort keys or version an explicit API change.

### 23.3. Enum Ordinals Are Hazardous

If storing ordinals:

```text
V1 statusCode=0/1
V2 statusCode=0/1/2
```

inserting an enum constant in the middle shifts `1`'s meaning. Use **explicit stable numeric codes or symbolic identifiers**, never `enum.ordinal()` for durable compatibility.

### 23.4. SIMD and Missing Data Cases

When V1 lacks `locale`, V2 columnar layouts need explicit defaults or validity bitmaps per policy; never skip rows lacking locale simply to speed up kernels.

When SIMD batch widths leave tail elements, remainder paths must preserve exact record counts; compatibility tests must assert outputs by stable ID.

### 23.5. ECS and Component Migration

An ECS might store `CourseState` as a component; adding V2 states or changing chunk layout requires keeping ID-to-slot mappings, archetype migrations, and tick snapshots synchronized.

An ECS benchmark scanning pre-migrated chunks never proves the **migrator** preserved relationships during entity moves.

## 24. Measuring Migration Performance Without Dropping Correctness

A backfill hitting 200,000 rows/s while silently dropping 2% of IDs is not a success.

Track simultaneously:

```text
scanned rows
migrated rows
already-current rows
conflict/retry rows
quarantined rows
unresolved rows
checkpoint/lag
source-target mismatches
throughput rows/s and bytes/s
CPU/GC/RSS
transaction P95/P99
write amplification
```

### 24.1. Illustrative Metrics and Caveats

**Hypothetical** example:

```text
rows read:          1,000,000
migrated:             950,000
already current:       48,000
quarantined:            2,000
```

Reporting merely "998,000 rows processed" hides **2,000 unresolved rows**. Document affected ID ranges, owners, reasons, and remediation plans.

### 24.2. Batching and Memory Footprint

V2 dual-format payloads carrying both `name` and `title` exceed V1 size. During rolling rollout, extra overhead arises from:

- Staging tables.
- Secondary indexes.
- Outbox/CDC backlogs.
- In-memory V1/V2 caches.
- Dual-serialized messages.
- Snapshots/backups.

Peak memory and storage **rise temporarily**. Never measure steady-state post-contract alone.

### 24.3. Multi-Scale Benchmarking

Test across:

```text
N=100
N=10000
N=1000000
```

including extension fields, legacy defaults, hot IDs, and realistic write contention. Measure per-request conversion if traffic converts dynamically, or total duration and service pressure for one-time batch jobs.

### 24.4. Monitoring Tails and Backpressure

An aggressive backfill can spike DB query P99 or replication lag. Cap concurrent batches within the service error budget and pause/resume automatically upon threshold breaches.

**The goal is accurate migration within operational budgets**, not maximizing raw rows/s at all costs.

## 25. Checkpoint Exercises: Progressive Practice

These steps do not require rewriting all Java code in one big bang. Apply small changes, re-run assertions, and record expected inputs/outputs to learn **when a schema change passes vs. when it must be blocked**.

### 25.1. Task A — Document the V1 Contract

Tabulate:

```text
courseId: positive long, stable
name: nonblank string
active: boolean exact true/false
```

Test:

```text
Course ID 42, name="DOP", active=true  -> PASS
Course ID 42, name="", active=true     -> REJECT
Course ID -1, name="DOP", active=true  -> REJECT
active="yes"                            -> REJECT
```

**Key point to explain:** Java's `Boolean.parseBoolean("yes")` returns `false` without throwing. Without literal checking, invalid inputs silently morph into valid false business states. In this lab, `active()` accepts `"true"` or `"false"` only.

### 25.2. Task B — Upgrade V1 to V2

Run `decodeAny(encodeV1(...))` for:

```text
active=true  -> status=ACTIVE
active=false -> status=PAUSED
```

Verify:

- ID remains unchanged.
- Title equals name.
- Locale matches policy default.
- Zero unknown enum values.
- Valid extensions survive intact.

**PASS:** both states map deterministically per the semantic contract.

### 25.3. Task C — Backward Read Compatibility Test

Construct dual-format V2 `ACTIVE` and `PAUSED`; pass both to `decodeV1`.

Expected:

```text
V2 dual ACTIVE -> V1 active=true
V2 dual PAUSED -> V1 active=false
```

Attach `x.importTag`; verify the V1 reader stays unaffected under the **lab's tolerant-reader contract**.

**PASS:** works without modifying the V1 decoder, while documenting that strict production V1 readers might reject it.

### 25.4. Task D — Test Non-Downgradeable States

Create V2 `ARCHIVED` and call:

```java
encodeDual(archived);
```

Expected: `IllegalArgumentException`.

Next:

```java
Map<String, String> v2Only =
        encodeV2Only(archived);
```

Expected: `decodeAny` decodes `ARCHIVED`, while `decodeV1` rejects due to missing legacy fields.

**Never "fix" this by writing `active=false`**; that erases the `PAUSED`/`ARCHIVED` distinction.

### 25.5. Task E — Alias Conflicts

Construct a valid dual-format V2 map and modify:

```text
name="A"
title="B"
```

Next modify:

```text
active=false
status=ACTIVE
```

**PASS:** both are rejected. Explain why silently preferring one field causes V1 and V2 readers to observe divergent facts.

### 25.6. Task F — Raw Format Checks

Build payload:

```text
courseId=42
courseId=43
name=DOP
active=true
```

Expected: parser rejects duplicate key.

Build two valid maps inserting identical keys in opposite orders; `encodeLines` must emit identical canonical text in **sorted key order**, independent of iteration order.

**Note:** the teaching serializer forbids newlines inside values; upgrading it demands defining proper escaping and round-tripping `=`, newlines, and Unicode.

### 25.7. Task G — Backfill Idempotency

Insert into store:

```text
courseId=42
revision=10
wire=V1
```

Invoke backfill twice.

Expected:

```text
pass 1: migrated=true, revision=11
pass 2: migrated=false, revision=11
```

Explain why retries must detect already-applied state rather than bumping revisions or re-emitting side effects.

### 25.8. Task H — Two Workers Migrating Simultaneously

Submit two concurrent tasks for the same key. **One** worker must report migrated, one already-current, with revision incrementing once.

Extensions:

- Run 10 tasks on the same ID.
- Run across 10 independent IDs.
- Repeat runs to expose diverse interleavings.
- Verify record data and extensions remain intact.

**Limitation:** thread-race tests over `ConcurrentHashMap` do not prove database transactions handle cross-node races.

### 25.9. Task I — Simulating an Old Writer

Create a dual-format V2 payload with:

```text
locale=en-US
status=ACTIVE
```

Have the V1 full-replace writer overwrite it with matching ID, name, and active.

Observe `locale` vanishing. When V2 reads again, defaults may substitute `vi-VN`, silently altering business data.

Propose two fixes:

1. Route old writers through a **patch command** on the V2 owner.
2. **Block V1 full replaces**, requiring version-aware updates.

Describe required transaction/version checks.

### 25.10. Task J — Simulating Premature Cutover

Suppose a V1 background job still polls an old queue while V2 writers drop `name/active`. Test:

```text
V2-only payload -> V1 decoder -> REJECT
```

Build a pre-cutover checklist:

- Inventory all consumers by version.
- Inspect queue backlogs + dead-letter/retry streams.
- Allow migration windows for offline clients.
- Pass shadow reads/contract tests.
- Confirm viable rollback paths.
- Block legacy full-replace writes.

### 25.11. Task K — Catching Invalid Locales

Test:

```text
locale=""
locale="invalid"
locale="vi-VN"
locale="en-US"
```

Under the lab's simple policy, the last two pass and the first two fail. Explain why regex `xx-YY` is **insufficient for full BCP 47 compliance**; real applications need validated domain/i18n parsers.

### 25.12. Task L — Extensions vs. Unknown Core Keys

Add:

```text
x.auditTag=import-2026
```

Verify `V1 → V2 dual → V2-only` retains it.

Add:

```text
newCoreField=abc
```

Expect V2 rejection because the key sits outside `x.*`.

Explain the **preserve vs. reject vs. ignore** tradeoff, and why silently dropping fields writers think are important causes subtle bugs.

## 26. Extension Exercises: Model Evolution

### 26.1. Adding Optional `description`

Suppose V2 adds `description`. Design:

- How absent fields differ from empty strings.
- Appropriate default when V1 lacks descriptions.
- Whether `description` belongs in dual-format when V1 ignores unknowns.
- Whether old full-replace writers would wipe `description`.
- Whether schema version must bump under your registry rules.

Write the compatibility matrix for the new field before editing code.

### 26.2. Migrating IDs From `long` to `String`

Suppose V2 switches `courseId` to UUID strings. Determine:

- Whether a durable mapping table is required.
- Which foreign keys, events, and indexes are impacted.
- Whether to retain `legacyCourseId` during transition.
- How to roll back once UUID-only records exist.
- How to prevent duplicate logical entities across backfill retries.

This goes far beyond renaming a field; never label it simple widening.

### 26.3. Encoding Status as Numeric Codes

A binary protocol stores:

```text
ACTIVE = 10
PAUSED = 20
ARCHIVED = 30
```

Write a codec without `enum.ordinal()`.

Verify:

- Unknown codes reject or retain contracted `UNKNOWN`.
- Inserting new states never shifts existing codes.
- Old readers never turn `ARCHIVED` into `PAUSED`.
- Serialized bytes stay fixed when Java enum declaration order changes.

### 26.4. Moving From Record Rows to SoA

Allocate arrays:

```text
courseIds[]
titleIds[]
statusCodes[]
localeCodes[]
```

Design `idToSlot` and test:

- Identical slots belong to the same course.
- Sort/swap-remove permutes all arrays together.
- Stable ID never changes when slot indices change.
- Missing `locale` follows schema policy.
- Scanning all statuses matches the canonical Map-ID model.

Never benchmark throughput before invariants pass.

### 26.5. Batch Retry Exercise

Add `BatchResult`:

```text
MIGRATED
ALREADY_CURRENT
CONFLICT_RETRYABLE
INVALID_DATA
UNKNOWN_COMMIT
```

Simulate 100 IDs containing 2 invalid records, 3 revision conflicts, and 1 unknown commit. Advance checkpoints only across resolved IDs and maintain an exception ledger for reconciliation.

### 26.6. CDC Ordering Exercise

Simulate stream:

```text
revision=7, ACTIVE
revision=9, PAUSED
revision=8, ACTIVE
revision=9, duplicate
revision=10, DELETE
```

Specify policies:

- Are contiguous revisions mandatory?
- When gap 8 arrives after 9, how is it handled?
- For duplicate revision 9, should payload hashes be compared?
- How does tombstone version 10 block an old backfill from resurrecting the record?
- Which schema version decodes each event?

### 26.7. Non-Lossless Rollback Exercise

A V2-only course already holds `status=ARCHIVED`, `locale=en-US`. Analyze:

- What subset can V1 understand?
- Why does `active=false` break business semantics?
- Can a read-only compatibility adapter bridge it?
- If forced to revert the DB to V1, what data needs backing up or transforming?
- When is a **forward fix** safer than rolling back?

## 27. Property-Based and Metamorphic Tests

Beyond golden cases, generate varied valid payloads from fixed seeds and check general algebraic properties.

### 27.1. Round-Trip Over V1 Domain

For every valid `CourseV1`:

\[
\mathrm{decodeV1}(\mathrm{encodeV1}(v))=v
\]

And:

\[
\mathrm{decodeAny}(\mathrm{encodeV1}(v))
\]

must yield a canonical V2 record matching `name→title`, `active→ACTIVE/PAUSED`, `locale→vi-VN`.

### 27.2. Round-Trip Over V2 Domain

For every valid V2:

\[
\mathrm{decodeAny}(\mathrm{encodeV2Only}(v))=v
\]

For `status` in `{ACTIVE,PAUSED}`:

\[
\mathrm{decodeAny}(\mathrm{encodeDual}(v))=v
\]

For `ARCHIVED`, `encodeDual(v)` must **reject**.

### 27.3. Preserving Extensions

Generate valid `x.*` keys with single-line values. Verify:

```text
V2 -> encodeDual -> decodeAny
   -> encodeV2Only -> decodeAny
```

leaves the extension map intact. If you decide to preserve only a subset, define a new policy and update tests deliberately rather than dropping silently.

### 27.4. Permutation Invariance

Build two maps with identical pairs inserted in opposite orders:

```text
Map A: courseId, title, status, locale
Map B: locale, status, courseId, title
```

`encodeLines(A)` and `encodeLines(B)` must match identically because the serializer sorts keys. This checks **deterministic canonical representation** within the lab format.

### 27.5. Mutation Testing

Temporarily alter `decodeAny()` to:

```java
Status wrong = Status.PAUSED; // regardless of active
```

V1 `active=true` tests must fail.

Temporarily remove `name == title`: alias-conflict tests must fail.

Temporarily replace CAS with `store.put(...)`: weak concurrency tests might miss rare interleavings; strengthen with **barriers/latches forcing overlap**, and test real DB transactions in production.

**Strong tests must fail when you deliberately inject the exact class of bug they guard against.**

## 28. Security and Input Control

Schema migrations typically run with broad read/write privileges. A parser or authorization bug has wide blast radius.

### 28.1. Never Drop Tenant Keys

When course IDs are unique only within a tenant:

```text
CourseKey(tenantId, courseId)
```

both V1/V2, backfills, and CDC must retain `tenantId`. Never collapse to global `courseId=42` merely because the lab uses one tenant.

### 28.2. Guard Payload Size

A payload carrying millions of unknown keys can exhaust memory under unbounded maps. `MAX_WIRE_LENGTH` in this lab is a basic guard; production systems need caps on bytes, field counts, nesting depth, collection sizes, and parse time.

### 28.3. Extensions Must Not Bypass Authorization

An `x.admin=true` entry is merely a string extension, **not admin privileges**. Security-sensitive or business-critical fields must have explicit schemas, authorization contracts, and validation.

### 28.4. Never Log Raw Personal Data

Tests can use synthetic course titles. Real migrations should log entity IDs/tenant scopes, schema version, revision, error category, and correlation IDs per policy; protect sensitive values via masking, retention limits, and access controls.

### 28.5. Respect Deletions

Backfills can linger copies of deleted records inside staging tables, queues, or snapshots. Enforce tombstones, reconciliation, and retention deletion across all stores; evolving schemas never exempts deletion duties.

## 29. Self-Assessment Rubric

Use this **100-point** rubric as a reference guide.

| Criterion | Max Points | Mastery Standard |
| --- | ---: | --- |
| V1/V2 contracts, defaults, IDs | 15 | Clear names, semantics, constraints |
| Reader-writer matrix | 15 | Captures directions and `ARCHIVED` gap |
| Codecs + canonical parser | 15 | Round-trips, unknown/duplicate rules |
| Negative tests | 15 | Aliases, enums, missing, IDs, unnamespaced keys |
| CAS backfill / idempotency | 15 | No-op retries, zero lost updates |
| Rollout/rollback | 10 | Expand/migrate/contract, cutover gates |
| CDC/reconciliation | 5 | Revisions, tombstones, checkpoints |
| DOP representation integrity | 5 | Stable IDs, mappings, invariants |
| Limitations/perf reporting | 5 | No claims beyond measured scope |

### 29.1. Automatic Disqualifiers

Regardless of points, **fail** if:

- `ARCHIVED` silently turns into `PAUSED`.
- V1 and V2 read conflicting titles unnoticed.
- Backfills mint new IDs for existing courses.
- Uncontrolled V1 full-replace writers keep wiping V2 fields.
- Lost records or lost updates are treated as success.
- Tests check only "decode didn't throw" without semantic equality.

### 29.2. Handover Checklist

Learners should provide:

- Java 17 source file and self-run output.
- V1/V2 schema tables.
- Reader/writer matrix mapped to real deployed binary versions.
- Golden positive and negative test cases.
- Documented codec limitations.
- Revision/checkpoint backfill plan.
- Sample reconciliation output format.
- Pre-cutover blockers list.
- Rollback / forward-fix policy.
- Conclusions stating explicit bounds and owners.

## 30. Practice Report Template

Sample report skeleton:

```text
LAB: SCHEMA MIGRATION V1 -> V2

Logical entity:
  Course, stable courseId

Schema:
  V1: courseId, name, active
  V2: courseId, title, status, locale

Compatibility:
  V1 writer -> V2 reader: PASS with default
  V2 dual ACTIVE/PAUSED -> V1 reader: conditional PASS
  V2-only -> V1 reader: FAIL
  ARCHIVED -> V1 semantics: UNSUPPORTED

Correctness:
  stable ID checked
  alias consistency checked
  locale default policy explained
  unknown field policy explained
  duplicate keys rejected

Backfill:
  storage revision CAS
  retry idempotent
  concurrent key ownership tested
  checkpoints/CDC plan specified

Deployment:
  phase: EXPAND / MIGRATE / CUTOVER / CONTRACT
  old readers: inventory complete or pending
  old writers: gated or pending
  rollback boundary: documented

Evidence:
  Java build/run output: attach actual result
  raw migration/reconciliation logs: attach actual result
  environment: JDK/DB/driver build
  unresolved violations: list IDs/categories

Decision:
  READY / INCONCLUSIVE / BLOCKED

Limits:
  what the lab does not prove
```

Never mark `PASS` without executing assertions or gathering real deployment evidence. **Never equate "example code compiles" with "production migration approved".**

## 31. Common Pitfalls

**1 — Deleting `name` immediately upon adding `title`.** V1 readers fail on missing fields.

**2 — Converting `active` into an enum without defining semantics.** Unclear how V1 handles `ARCHIVED`.

**3 — Using `active=false` for both `PAUSED` and `ARCHIVED` and calling it lossless.** Destroys business distinctions.

**4 — Assuming all V1 readers ignore unknown fields.** Strict readers reject them.

**5 — Assuming compatible reads imply safe old writes.** Full replace erases V2 fields.

**6 — Using `schemaVersion` as a revision counter.** Fails to prevent lost updates.

**7 — Treating record revision as schema version.** Picks the wrong decoder.

**8 — Assigning fresh IDs to rows already having stable IDs.** Breaks foreign keys and references.

**9 — Keying backfill retries by traversal order.** Creates duplicate logical entities.

**10 — Decoding `schemaVersion=3` assuming V2 semantics.** Risks silent misinterpretation.

**11 — Calling `Boolean.parseBoolean` without literal checks.** Turns `"yes"` into `false`.

**12 — Skipping `name/title` equality checks.** Causes silent two-reader drift.

**13 — Skipping `active/status` checks.** Causes business-state drift.

**14 — Picking first-wins/last-wins on duplicate keys.** Ambiguates IDs and statuses.

**15 — Applying arbitrary locale defaults.** Silently corrupts data quality.

**16 — Dropping unknown fields required to survive forwarding.** Loses downstream metadata.

**17 — Believing `Map.copyOf` deep-copies mutable contents.** Mutable nested values still alias.

**18 — Testing only the happy `ACTIVE` path.** Misses `PAUSED`, `ARCHIVED`, and invalid inputs.

**19 — Shipping new writers before readers upgrade.** Breaks rolling deployments.

**20 — Enabling `ARCHIVED` while V1 consumers remain.** Semantic incompatibility.

**21 — Dropping legacy aliases while V1 events/jobs remain queued.** Fails delayed consumers.

**22 — Backfilling without revision predicates.** Causes lost updates.

**23 — Retrying batches under newly generated keys.** Non-idempotent duplication.

**24 — Using `ON CONFLICT DO NOTHING` without payload comparison.** Hides data corruption.

**25 — Treating "rows scanned" checkpoint as committed.** Drops unresolved failures.

**26 — Dropping deletes/tombstones during replay.** Resurrects deleted data.

**27 — Mixing event schema version with commit chronology.** Reorders state updates wrongly.

**28 — Diffing V1/V2 across mismatched checkpoints.** Triggers false mismatch alarms.

**29 — Comparing raw maps instead of canonical semantic views.** Triggers false noise from added fields.

**30 — Checking row counts alone without ID/field/edge verification.** Misses scrambled data.

**31 — Relying on a code rollback flag after data becomes V2-only.** Old binaries fail to run.

**32 — Skipping validation to boost throughput.** Faster yet wrong.

**33 — Benchmarking migration at 100 rows only.** Hides peak storage, memory, and lock pressure.

**34 — Ignoring service P99 budgets during backfill.** Impacts live users.

**35 — Optimizing SoA without keeping columns synchronized.** Misaligns slots and IDs.

**36 — Serializing `enum.ordinal()` as durable codes.** Reordering enum constants breaks history.

**37 — Running toy parsers on untrusted production payloads.** Lacks quotas, escaping, and auth.

**38 — Logging raw payloads containing PII.** Leaks sensitive data.

**39 — Failing to test real legacy reader/writer binaries.** Keeps compatibility matrices unverified.

**40 — Claiming "compatible" without direction and domain bounds.** Produces unverifiable claims.

## 32. Self-Check Questions

1. Which fields do V1 and V2 schemas contain in this lab?
2. Why must `courseId` remain stable?
3. How does schema version differ from entity revision?
4. Which writer–reader direction is backward compatibility?
5. Which direction is forward compatibility?
6. Why is `V1 writer → V2 reader` relatively straightforward in this lab?
7. Under what conditions does `V2 dual → V1 reader` succeed?
8. What happens if a V1 reader is strict on unknown keys?
9. Why can't V1 readers decode V2-only payloads?
10. How do `ACTIVE` and `PAUSED` map to V1?
11. Why can't `ARCHIVED` downgrade losslessly?
12. If an old reader sees `active=false`, can it distinguish `PAUSED` from `ARCHIVED`?
13. Why must `ARCHIVED` wait until V1 consumers retire?
14. Why can adding a default locale alter data meaning?
15. What invariant binds `name` and `title` aliases?
16. What invariant binds `active` and `status` aliases?
17. Does a V1 reader ignoring unknown fields guarantee a V1 writer preserves them?
18. Why does `decodeAny` reject unknown schema versions?
19. Does `Map.copyOf` guarantee stable iteration order?
20. Why does the serializer sort keys?
21. Why are duplicate keys in raw payloads dangerous?
22. What limitations remain in the lab's `key=value` parser?
23. Why should production use standard serialization libraries?
24. Across which steps must `x.*` extensions survive?
25. Why are unnamespaced unknown fields rejected?
26. When does a missing field differ from a valid default?
27. Which bug does CAS guard against during backfill?
28. When CAS fails, what should the migrator do?
29. Why doesn't a second retry pass bump revision?
30. How many commits should occur when two workers migrate one ID concurrently?
31. Does CAS on one map entry protect multi-table relations?
32. Why isn't `ON CONFLICT DO NOTHING` enough for integrity?
33. What checks prepare the transition from EXPAND to MIGRATE?
34. Why must CONTRACT wait until old consumers disappear?
35. Which fields can a V1 full-replace writer erase?
36. How do we prevent old writers from deleting new data?
37. How should shadow reads align versions/checkpoints?
38. Can row counts alone prove migration correctness?
39. How should duplicate and out-of-order CDC events be handled?
40. Why do deletes/tombstones matter during backfill?
41. Does schema version tell you which event committed earlier?
42. When does rolling back code fail to roll back data?
43. Why can V1→V2 and V2→V1 conversions be asymmetric?
44. Which ID/slot invariants must ECS/SoA migrations preserve?
45. Why avoid `enum.ordinal()` as durable wire codes?
46. Which metrics should be tracked during large backfills?
47. Why must migration benchmarks report service P95/P99 and GC/memory?
48. Why test real legacy V1 binaries?
49. When should a lab report `INCONCLUSIVE` instead of `PASS`?
50. Which direction, data bounds, and limits belong in every compatibility conclusion?

## 33. Summary

**Two-version data schema migration and compatibility testing** is far more than renaming fields in code. It preserves **semantics, identity, relationships, and read/write interoperability** while multiple application versions coexist. In this lab, `name → title` preserves data; `active → ACTIVE/PAUSED` maps deterministically; yet `ARCHIVED` demonstrates a change **that cannot downgrade losslessly**.

A trustworthy approach starts by **defining explicit contracts**, building a version- and domain-scoped writer–reader matrix, writing version-aware decoders and bounded dual-format writers, and testing **round-trips, unknown fields, alias conflicts, duplicate keys, missing fields, and enum expansion**. During backfill, enforce stable IDs, revision CAS, idempotency, checkpoints, and concurrency safety; in production, add authoritative writers, CDC/outbox, reconciliation, cutover gates, and rollback/forward-fix policies.

From a **DATA_ORIENTED_PROGRAMMING** standpoint, record sets, immutable snapshots, SoA/ECS, and batched pipelines all thrive on explicit data contracts and verifiable transformations. Optimizing locality or serialization is worthless if it drops state, mutates identity, or misleads older clients. **Migration succeeds when every permitted version reads and writes accurately within its committed contract, zero data is lost, tests and measurements are reproducible, and legacy schema retirement happens under controlled gates.**
