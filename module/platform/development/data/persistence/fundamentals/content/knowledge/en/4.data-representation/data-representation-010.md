# Data Format Compatibility Across Application Versions

## 1. Why Can Application Upgrades Make Data Unreadable?

A Java application changes across releases, while persisted data can live for years and system components are rarely upgraded all at once. One service may already run the new version while a queue still holds old messages; a replica, worker, or mobile client still runs the previous release; a backup may hold data written months ago.

For example, version 1 of an order service emits a JSON event:

```json
{
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "2c3d1c61-00c1-43c8-8c31-a248efc66518",
  "occurredAt": "2026-04-10T09:30:00Z",
  "currency": "USD",
  "totalMinor": 1990
}
```

A new version needs to track which channel the order came from, so it adds `sourceChannel`:

```json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "orderId": "2c3d1c61-00c1-43c8-8c31-a248efc66518",
  "occurredAt": "2026-04-10T09:30:00Z",
  "currency": "USD",
  "totalMinor": 1990,
  "sourceChannel": "WEB"
}
```

This change looks simple: adding one field. Yet it raises questions that must be answered **before deploying**:

- Can new workers still read `schemaVersion = 1` messages sitting in the queue?
- Can older workers read `schemaVersion = 2` messages before they are upgraded?
- If `sourceChannel` is absent, should it be assumed to be `WEB`, or treated as "unknown"?
- How must data stored in databases, event stores, caches, files, and backups be handled?
- Can the application roll back to the old version after the new version has already written data?
- When can old fields be removed or support for old versions retired?

This is the challenge of **data format compatibility across application versions**. It belongs under **Data Representation**, yet directly impacts persistence: data types, schemas, queries, transactions, security, retention periods, backups, and availability.

**First principle:** New code compiling cleanly does not prove it can read legacy data; JSON deserializing without errors does not guarantee the data still retains its business meaning.

## 2. Three Distinct Versions Should Not Be Collapsed Into One

Within a single system, three types of versions can coexist:

| Version Type | Scope | Example | How It Is Managed |
|---|---|---|---|
| **Application version** | Running Java code, APIs/services | `order-service 3.8.0` | Build/deploy/release |
| **Data contract version** | Structure and semantics of messages, events, files, or APIs | `OrderCreated schemaVersion = 2` | Schema registry, message contracts, docs, compatibility tests |
| **Storage schema version** | DB tables, columns, indexes, constraints, migrations | `V024__add_source_channel.sql` | Versioned migrations and separate deploy schedules |

They can evolve independently. A Java release may tune an algorithm without changing messages or the database. Conversely, a migration adding an index may leave API formats untouched. A producer may even emit multiple message versions during a transition window.

Do not tie message `schemaVersion` directly to the application release version. Bumping message version on every deploy when the contract has not changed forces consumers to handle unnecessary versions.

For long-lived stored events, `schemaVersion` governs how **the payload** is interpreted. When a stream carries multiple event types, version must usually be interpreted alongside `eventType`; `schemaVersion = 2` of `OrderCreated` need not share meaning with version 2 of `OrderCancelled`.

## 3. Backward, Forward, and Full Compatibility

"Old" and "new" must be anchored to **reader** and **writer**. Saying "backward compatible" without stating who reads whose data causes team misunderstandings.

| Term | Required Capability | Example |
|---|---|---|
| **Backward compatibility** | **New readers can read data created by old writers** | Consumer V2 reads `OrderCreated` V1 events |
| **Forward compatibility** | **Old readers can read data created by new writers** | Consumer V1 reads `OrderCreated` V2 events |
| **Full compatibility** | Both directions hold across the committed version span | Consumers V1/V2 both accept V1/V2 payloads |
| **Breaking change** | At least one supported reader/writer pair fails | Changing `totalMinor` to major currency units without conversion |

This is standard usage in data schema management; specific compatibility modes of individual tools should always be checked against each tool's documentation.

Illustrative matrix for `OrderCreated`:

| Reader | Writer V1 | Writer V2 |
|---|---|---|
| **Consumer V1** | Must work per V1 contract | Works only if V1 tolerates the new field and new version rules |
| **Consumer V2** | Works only if V2 understands and handles missing fields | Must work per V2 contract |

A change that **adds an optional field** may be structurally compatible yet still break applications:

- Consumer V1 configures its parser to "fail on unknown properties" and rejects `sourceChannel`.
- Consumer V1 rejects anything except `schemaVersion == 1`.
- Consumer V2 assumes the new field is always present and calls `sourceChannel.toUpperCase()` on V1 events.
- Both versions decode successfully yet interpret `totalMinor` in different units.

Therefore, verify both **parsability** and **post-parse data semantics**.

### 3.1. Compatibility Matrix Varies by Rollout Phase

During a **rolling deployment**, new producers and old consumers may run side by side. That window requires either forward compatibility or deferring emission of the new format.

Once all consumers are upgraded, new producers can start emitting V2. Even then, new consumers still need backward compatibility to read queues, event stores, and persisted records written by older writers.

### 3.2. Never Confuse Readability with Business Handling

Suppose old consumers know statuses `NEW` and `CANCELLED`. A new payload introduces `REFUNDED`. A parser can read the string `"REFUNDED"`, yet legacy business logic does not know how to process it. Defaulting to `NEW` corrupts business state.

For enums or types driving critical behavior, define a policy for unknown values: fail closed in a controlled manner, route to reconciliation, or map to an explicit `UNKNOWN` state if the contract allows. **Never inject defaults that distort meaning.**

## 4. Common Format Changes

| Change | Risk Level | Conditions for Compatibility |
|---|---|---|
| Add optional field | Usually low | Old readers tolerate unknown fields; new readers handle absent field |
| Add required field | High for old data | Must have a **business-valid** default or convert legacy records |
| Rename field | High | Support both old and new names during transition; standardize writes |
| Remove field | Can break old readers | Confirm no reader needs it, including during historical replay |
| Change type `int → string` | High | Explicit converter, handle edge values, no information loss |
| `long → int` | High | Overflow risk; verify true data bounds |
| Change `double` to decimal | Medium to high | Specify scale, rounding, and wire string/number format |
| Change timestamp format | High | Align timezone, offset, precision, and legacy parsing |
| Add enum value | High if readers use strict switch/validation | Old readers handle unknown values safely |
| Change field meaning while keeping name | Very high | Needs a new field/version and justified conversion |
| Reorder keys in JSON object | Usually low | Readers must not depend on JSON key order |
| Change Protobuf field numbers | Very high | Never reuse numbers; manage `reserved` fields |
| Merge two tables into one | High for persistence | Expand–migrate–contract; keep old/new writers working |

There is no rule saying "keeping the field name guarantees compatibility." Units, null conventions, requiredness, numeric bounds, semantics, and ordering rules are all part of the contract.

## 5. Java Example: Reading Two JSON Versions into One Domain Model

To let new consumers process messages already sitting in queues, we can decode V1 and V2 payloads into **a single internal model**. The code below uses Jackson 2, Java records, and `Instant`.

### 5.1. Input Data

V1 lacks `sourceChannel`; V2 may include it. Here, the new field is **business-optional**. When V1 lacks it, the internal model retains `null` meaning "channel unknown," **rather than guessing `WEB`**.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.json.JsonMapper;
import java.time.Instant;
import java.util.UUID;

record OrderCreated(
    UUID orderId,
    Instant occurredAt,
    String currency,
    long totalMinor,
    String sourceChannel
) {}

final class OrderCreatedReader {
    static OrderCreated read(JsonMapper mapper, String json)
            throws JsonProcessingException {
        JsonNode root = mapper.readTree(json);
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Event must be an object");
        }

        String eventType = requiredText(root, "eventType");
        if (!"OrderCreated".equals(eventType)) {
            throw new IllegalArgumentException("Unsupported eventType");
        }

        int version = requiredInt(root, "schemaVersion");
        if (version != 1 && version != 2) {
            throw new IllegalArgumentException("Unsupported schemaVersion");
        }

        UUID orderId = UUID.fromString(requiredText(root, "orderId"));
        Instant time = Instant.parse(requiredText(root, "occurredAt"));
        String currency = requiredText(root, "currency");
        if (!currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency");
        }

        JsonNode amount = root.get("totalMinor");
        if (amount == null || !amount.isIntegralNumber()
                || !amount.canConvertToLong() || amount.longValue() < 0) {
            throw new IllegalArgumentException("Invalid totalMinor");
        }

        String sourceChannel = version == 2
            ? optionalText(root, "sourceChannel")
            : null;

        return new OrderCreated(
            orderId, time, currency, amount.longValue(), sourceChannel);
    }

    private static String requiredText(JsonNode root, String field) {
        JsonNode node = root.get(field);
        if (node == null || !node.isTextual()
                || node.textValue().isBlank()) {
            throw new IllegalArgumentException("Invalid " + field);
        }
        return node.textValue();
    }

    private static int requiredInt(JsonNode root, String field) {
        JsonNode node = root.get(field);
        if (node == null || !node.isInt()) {
            throw new IllegalArgumentException("Invalid " + field);
        }
        return node.intValue();
    }

    private static String optionalText(JsonNode root, String field) {
        JsonNode node = root.get(field);
        if (node == null || node.isNull()) {
            return null;
        }
        if (!node.isTextual() || node.textValue().isBlank()) {
            throw new IllegalArgumentException("Invalid " + field);
        }
        return node.textValue();
    }
}
```

This code **explicitly accepts V1 and V2**, performs structural validation, preserves currency precision via `totalMinor` (integer minor units per contract), and normalizes time via `Instant`. This is an example of *upcasting*: mapping older payloads onto the current semantic model cleanly.

Limitations to recognize:

- Checking three letters for `currency` validates syntax only, not whether the currency is supported or whether `totalMinor` uses the right minor-unit scale for it. Additional domain logic is needed.
- The reader ignores unrecognized JSON properties here, which should only be done for **extensible** fields—never ignore critical security, monetary, or business-rule fields.
- Real legacy V1 data might omit `schemaVersion` altogether. For such legacy data, define a sound, tested detection rule rather than silently treating every unversioned payload as V1.
- The parser rejects any version other than 1 or 2. An older consumer running this reader **does not automatically have forward compatibility** with a V3 writer. Verify the compatibility matrix and rollout order before enabling V3.
- Events may be replayed months later; never remove V1 support until V1 data is gone from every supported replay and recovery scope.

### 5.2. Testing Old and New Messages

```java
JsonMapper mapper = JsonMapper.builder().build();

OrderCreated old = OrderCreatedReader.read(mapper, v1Json);
OrderCreated now = OrderCreatedReader.read(mapper, v2Json);

assert old.orderId().equals(now.orderId());
assert old.totalMinor() == 1990L;
assert old.sourceChannel() == null;          // V1 declares no channel
assert "WEB".equals(now.sourceChannel());   // V2 includes channel
```

This is an illustrative test snippet assuming `v1Json` and `v2Json` hold the two sample payloads above. In real tests, use JUnit assertions instead of Java `assert` so checks do not depend on `-ea`.

A new reader passing on both V1 and V2 proves **backward compatibility for the tested cases**. To prove forward compatibility, you must actually run **consumer V1** against data emitted by writer V2 and confirm correct handling.

### 5.3. Another Pattern: Per-Version DTOs

When versions diverge significantly, create `OrderCreatedV1`, `OrderCreatedV2` with dedicated decoders/schemas, and map each to the internal `OrderCreated`. This avoids tangling conditional version checks inside one class and manages structural breaks cleanly.

A helpful rule is **never scatter `schemaVersion` branches across business logic**. Normalize at the ingestion boundary so business logic operates solely on a validated internal model.

## 6. JSON, Avro, Protobuf, and Compatibility Rules

### 6.1. JSON: Flexible Yet Contractless Unless Defined

JSON makes adding fields easy. Compatibility still depends on readers and validators:

- Do old readers reject unknown properties?
- Is the new field required? What is a valid default?
- Do readers distinguish missing from explicit `null`?
- How are dates/times, money, and UUIDs formatted?
- When encountering unknown enum values or event types, do consumers dead-letter or apply a safe fallback?
- Are payload size, nesting depth, and allowed input types bounded?

An API or JSON Schema contract clarifies structure. Yet **JSON Schema alone does not guarantee release-to-release compatibility**: multi-version verification and testing remain essential.

Jackson annotations like `@JsonAlias` help accept both old and new names. `@JsonIgnoreProperties(ignoreUnknown = true)` lets readers skip non-critical new fields. Never apply "ignore all unknown" blindly to authorization data, monetary fields, or actions the consumer does not understand.

### 6.2. Protobuf: Field Names Can Change, Field Numbers Must Stay Stable

Simplified example:

```proto
syntax = "proto3";

message OrderCreated {
  string order_id = 1;
  int64 total_minor = 2;
  string currency = 3;
  optional string source_channel = 4;
}
```

When adding fields, assign **new field numbers** rather than reusing numbers of deleted fields. For retired fields, mark both numbers and names `reserved` as needed to prevent accidental reuse.

```proto
message OrderCreated {
  string order_id = 1;
  int64 total_minor = 2;
  string currency = 3;
  reserved 4;
  reserved "source_channel";
}
```

The second snippet illustrates removing field 4 in another version; it is not an automatically bidirectional compatible schema. In Protobuf, type changes have specific wire compatibility rules; **wire-decodable does not guarantee preserved meaning or values**. Proto3 also has distinct presence/default rules across regular scalar fields, `optional` fields, and wrappers, so check your exact syntax and runtime version.

### 6.3. Avro and Schema Resolution

Avro pairs writer and reader schemas when decoding; field renames, defaults on new fields, union types, and logical types follow explicit resolution rules. A schema registry can enforce compatibility checks on new registrations.

Even so:

- Setting a registry compatibility mode does not replace testing processing logic.
- Check the registry's **version scope**: transitive across all retained versions or only the immediate predecessor.
- Data sitting in event stores or archives may require older readers/schemas longer than expected.
- Renaming or redefining field semantics can exceed automatic schema resolution.

### 6.4. Format Decision Table

| Context | Commonly Considered Option | What Must Be Managed |
|---|---|---|
| Public REST/HTTP API | JSON + API / JSON Schema contract | Older clients, optional fields, status/errors, API versioning |
| Inter-service event stream | JSON/Avro/Protobuf with event type and schema version | Independent consumers, replay, unknown fields, schema registry |
| Snapshot or cache serialization | Stable format with version/TTL | Eviction, stale reads, key formats, post-rollback compatibility |
| Long-lived database storage | DDL schema or validated JSONB | Migrations, indexes, transactions, backups, restores |
| Batch exchange files | JSONL/CSV/Parquet or chosen format | Headers, encoding, nulls, delimiters, schemas, re-import rules |

No format is "immune" to version changes. Pick one whose ecosystem helps manage evolution, while still defining contracts and tests.

## 7. New Versions and Durably Persisted Database Data

Message formats and storage schemas evolve at different paces. In relational databases, migrations must support **both old and new app versions concurrently** during deployments.

Suppose `orders` starts as:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL,
    total_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

A new release wants to persist `source_channel`. Immediately adding a `NOT NULL` column with no value for existing rows—or requiring legacy writers to supply it—can break deployments.

### 7.1. Expand–Migrate–Contract

**Expand — extend compatibly:**

```sql
ALTER TABLE orders
ADD COLUMN source_channel TEXT;
```

Make the column nullable so old rows and old writers keep working. New code must tolerate missing values. If constraining allowed values, plan constraints and testing accordingly.

**Migrate — run concurrently and backfill with evidence:**

- Deploy new code that **handles `NULL` reads**.
- Begin writing `source_channel` on new orders when supplied.
- Backfill old rows in controlled batches if reliable historical data exists.
- If legacy channel is unknown, **never blindly backfill everything as `WEB`**.
- Monitor remaining active old writers and data distribution shifts.
- Ensure old code can still write throughout the committed rollout and rollback window.

**Contract — tighten constraints when safe:**

Only when existing rows comply, old writers are gone, and business rules are updated should you enforce `NOT NULL` or drop compatibility paths. If historical channels are genuinely unknowable, **keeping the column nullable** may be better than forcing `NOT NULL` at all costs.

### 7.2. Renaming Columns Requires a Transition Window

Renaming `buyer_name` to `customer_name`:

1. Add the new column while retaining the old column.
2. Define the authoritative source during transition.
3. Update new readers to read old and new data under explicit precedence rules.
4. Synchronize values while multiple writers coexist, potentially via DB or service logic to prevent lost updates.
5. Backfill and verify.
6. Confirm no old services, jobs, reports, or integrations still touch the old column.
7. Only then drop the old column.

**Dual writes are not automatically safe.** If an old writer updates only `buyer_name` while a new writer updates only `customer_name`, the columns can diverge. Define sync rules, versioning, or a clear primary source, and test concurrent updates.

### 7.3. Schema Changes Can Touch Indexes, Transactions, and Long-Term Data

For instance, migrating from a JSONB column holding order lines to a dedicated `order_lines` table requires checking:

- Old and new read/write mappings.
- Whether order creation/update transactions remain atomic.
- Whether new constraints and foreign keys reject dirty historical records.
- Whether massive backfills cause locking/blocking, WAL spikes, and replication lag.
- Whether queries and indexes handle real production load.
- Whether backups, archives, and restores from older schema points remain readable.

A DDL migration succeeding is only one technical step. **Storage compatibility** encompasses all read, write, recovery, security, and concurrency behaviors.

## 8. Designing Compatibility Across Rolling Deployments

A safe rollout plan for events V1 → V2 adding `sourceChannel` might follow:

```mermaid
flowchart TD
    A["Phase 0: Producer V1 + Consumer V1"]
    B["Phase 1: Upgrade consumers\nto read V1 and V2"]
    C["Phase 2: Verify new consumers\nand old event replay"]
    D["Phase 3: Enable producers to emit V2\nvia feature flag / staged rollout"]
    E["Phase 4: Monitor errors, retries,\nDLQ, lag, and semantics"]
    F["Phase 5: Retire V1 support\nafter committed replay window expires"]
    A --> B --> C --> D --> E --> F
```

During this process:

- **Read before write:** upgrade consumers to understand V2 **before** producers emit V2.
- **Keep old read paths:** new consumers must still read V1 because queues/replays hold old records.
- **Controlled write rollout:** enable V2 emission via feature flags so V2 can pause if legacy consumers linger.
- **Observe real signals:** watch beyond HTTP errors—monitor deserialization failures, DLQ depth, unknown events, lag, duplicates, retries, and business invariants.
- **Rollback plan:** once producers emit V2, rolling back consumers to V1 is safe only if V1 understands V2. Otherwise keep V2 readers or have a planned recovery/remediation flow.

### 8.1. Must Consumers Always Upgrade First?

No. For changes designed to be **forward compatible with all supported consumers**, new producers may deploy first. However, verify that order against a compatibility matrix rather than assuming "adding a field is always safe."

For systems with external clients outside your control, run parallel V1/V2 API contracts, content negotiation, or versioned endpoints for a defined deprecation period. Retirement dates require clear notice and usage telemetry; deploying a new backend does not magically eliminate old mobile apps.

### 8.2. Model Intermediate States Instead of Forcing Global Atomicity

Services deploy sequentially and spend minutes in mixed-version states. Do not try to turn deployments and external systems into one distributed transaction.

Instead:

- Use compatible contracts for concurrent operation.
- Use local transactions to preserve atomicity of single business changes.
- Use outbox tables when DB updates and event emission must commit together.
- Use idempotency, retries, and reconciliation for message consumption and service integration.
- Define acceptable availability during rollouts and rollbacks.

## 9. Events, Snapshots, Caches, and Backups Can "Pin" Old Versions

The live database is not the only place holding data that must remain readable.

### 9.1. Events and Outbox

An outbox holding a V1 payload may be published hours later by a V2 publisher. A V2 consumer may retry a V1 event after an error. In event sourcing, systems may replay years of events from scratch to rebuild aggregates.

Dropping V1 decoders right after enabling V2 writers can break recovery or read-model rebuilds. Two common options:

- Keep decoders/upcasters for all versions still within support scope.
- Migrate historical data deliberately with integrity checks and source-version provenance.

Never delete old support simply because "the topic is sending V2 now"; check queued backlogs, dead-letter queues, archives, event stores, and backups.

### 9.2. Snapshots and Blob Serialization

Systems may persist object snapshots as JSON or binary. When Java classes change packages, fields, enums, or deserializers, old snapshots can become unreadable.

Store a **stable format/version** describing snapshot structure rather than coupling tightly to Java class names. Relying on Java native serialization (`ObjectInputStream`) for long-term storage ties data to classes, `serialVersionUID`, and object graphs, while introducing security risks when reading untrusted inputs.

A snapshot should include:

- Aggregate identifier and snapshot sequence/point.
- Format version.
- Integrity check such as an appropriate checksum.
- State fields only—never serialize connections, locks, threads, or runtime resources.
- Read and conversion paths for all still-supported older versions.

### 9.3. Caches and Key Formats

Caches can hold bytes written by a prior release. If the new release changes data layout, reading stale cache entries can fail.

Combinable strategies:

- Embed version in cache keys, e.g., `order-view:v2:{id}`, paired with bounded TTLs.
- Support reading both formats during a transition window.
- Safely evict caches if the authoritative store can recompute values.
- Guard against cache stampedes during version switches or bulk invalidations.

**Caches can be wiped and rebuilt** in many systems; event stores and durable business records generally cannot.

### 9.4. Backups and Recovery

An older backup holds an **older DB schema and older payloads**. Restoring it under an application release that supports only the new schema can crash or misread records.

Restoration procedures should define:

1. Restore into an isolated environment.
2. Verify the schema version and data format at the backup timestamp.
3. Run the required migration/upcasting sequence compatibly with reconciliation checks.
4. Re-apply post-backup deletions/retention actions if policy requires, preventing deleted data from reappearing.
5. Verify integrity, permissions, business data, and RPO/RTO targets.
6. Only then open traffic.

Having a successful backup does not prove you can **restore it into the current system**. Rehearse restores across realistic version spans.

## 10. Changes Particularly Likely to Break Data Meaning

### 10.1. Currency Units and Precision

If `totalMinor = 1990` meant 19.90 USD, renaming to `total` while switching meaning to "19.90 USD" as a `long` is dangerous. Old readers can silently misread by a factor of 100.

When changing units:

- Use a clear new field or version.
- Specify conversions per currency and decimal digits.
- Avoid `double` for money without explicit rounding policies.
- Test zero, negatives if allowed, very large bounds, overflow, and rounding.

**Semantic** compatibility is often harder than syntactic compatibility.

### 10.2. Timestamps and Time Zones

JSON `"2026-04-10T09:30:00Z"` identifies an instant. If a new version emits `"2026-04-10 09:30:00"` without an offset, readers may apply different timezones and shift the moment.

Explicitly specify `Instant`/UTC, offsets, millisecond/microsecond precision, and parsers. In relational databases, match `TIMESTAMPTZ` vs. `DATE` to the nature of the data. Never turn a calendar date like "delivery date" into an instant without knowing the business timezone.

### 10.3. Missing, Null, Default, and PATCH

In JSON, these payloads can have different meanings:

```json
{}
```

```json
{"sourceChannel": null}
```

```json
{"sourceChannel": "WEB"}
```

For partial updates, **absent** may mean "leave unchanged," while `null` means "clear." Deserializing both into one Java `null` field and overwriting the database breaks old client behavior.

Meanwhile, when reading V1 events where the field never existed, `null` may mean "no historical value." Define null semantics by **message type and business case**, never by one blanket rule.

### 10.4. Enums and Unknown Values

Suppose a new producer emits `status = "ON_HOLD"`. An older consumer using a Java enum with only `NEW`, `CONFIRMED`, and `CANCELLED` fails deserialization. Enabling "unknown enum → NEW" causes the old system to misprocess held orders.

For statuses governing permissions, payments, or inventory, unknown values should typically **fail closed** or route to reconciliation; if the contract defines a safe fallback state, specify exactly what actions are allowed.

### 10.5. Field Renames and Duplicate Fields

During a rename transition, a payload might carry both `buyerId` and `customerId`. If they carry conflicting values, readers need a clear rule—typically rejecting or following a verified precedence per contract version. Picking whichever field happens to parse first makes behavior depend on JSON key order.

### 10.6. Access Control and Sensitive Data

A newly added JSON field might inadvertently expose email addresses, tokens, internal notes, or another tenant's data. Readers ignoring unknown fields does not authorize publishers to emit sensitive data.

When changing formats:

- Review the allowlist of exposed fields.
- Enforce resource- and tenant-level access control.
- Never bind client requests straight into entities with mutable internal fields.
- Bound payload size/depth and allowed types.
- Avoid retaining raw payloads containing secrets indefinitely in logs/DLQs.
- Protect legacy data in backups, archives, and replay paths too.

A schema-compatible change can still be a **security breaking change** if it expands exposed data.

## 11. Testing Contracts Across Versions

To verify real compatibility, keep fixtures produced by supported writers, run readers across the compatibility matrix, and verify business outcomes.

### 11.1. Golden Fixtures

Include test payloads covering:

- Valid `OrderCreated V1`.
- Valid `OrderCreated V2`.
- V1 missing a required field.
- V2 with `sourceChannel = null` and with a valid value.
- V2 with invalid types (`totalMinor` as string, decimal, or overflowing `long`).
- Legacy data carrying deprecated fields if permitted by contract.
- Unsupported versions and newly added enum values.
- Data with Unicode, escaped characters, boundary timestamps, or large payloads.

Fixtures must reflect **data actually written by past releases**, not merely objects newly serialized by current code. A round-trip test using the same code version can PASS even after breaking compatibility with old persisted bytes.

### 11.2. Consumer × Producer Matrix

| Test Case | Goal | Expected Outcome |
|---|---|---|
| Reader V1 × Writer V1 | Legacy contract works | PASS |
| Reader V2 × Writer V1 | Backward compatibility | PASS while V1 remains supported |
| Reader V1 × Writer V2 | Forward compatibility | PASS if required for rollbacks/overlap, or block V2 writes until V1 readers retire |
| Reader V2 × Writer V2 | New contract works | PASS |
| Reader V2 × Malformed data | Validation and safety | Controlled rejection, never silent bogus defaults |
| Current reader × Old snapshot/backup | Recoverability | PASS after approved migration/upcast steps |

If your team uses a schema registry, automated compatibility checks provide a valuable guard; still pair them with **consumer-driven contract tests** and integration tests on real persisted data.

### 11.3. Deployment and Rollback Testing

A production-like test flow can:

1. Start service V1 and persist V1 data.
2. Upgrade part of the consumers to V2 while producers stay on V1.
3. Verify V2 reads both old and new records cleanly.
4. Enable producer V2 in a narrow scope.
5. Verify remaining consumers tolerate the format or are isolated from V2 as planned.
6. Downgrade the producer back to V1 and test handling of already-written V2 data per the rollback strategy.
7. Restore a pre-migration snapshot/backup into a test environment and execute the upgrade procedure.

When testing rollbacks, remember **code rollback is not schema rollback**. A `DROP COLUMN` can erase data that older code cannot recover. Destructive migrations must wait until after the rollback window closes and all old readers/writers are confirmed gone.

## 12. Observing Compatibility Errors in Production

Watching only for "deserialize failed" logs is not enough. Track metrics by **event type, schema version, and consumer** without leaking sensitive payloads:

| Metric | Question Answered |
|---|---|
| `events_by_schema_version` | Are producers emitting V1 or V2? Is a stray old worker still writing V1? |
| `decode_failures_total` | Did parser errors spike after rollout? Which fields are incompatible? |
| `unsupported_schema_version_total` | Are consumers receiving unimplemented versions? |
| `dead_letter_queue_depth` | Are failed events piling up, stalling progress? |
| `consumer_lag_seconds` | Are new readers slowing down pipelines? |
| `migration_backlog_rows` | How many legacy rows remain unconverted? |
| `old_writer_active_count` | Have all legacy writers stopped before dropping old fields? |
| `restore_verification_failures` | Do old backups/schemas still restore cleanly? |

Compatibility bugs can surface days after deploy: an infrequently run batch job, a standby-region consumer, a replayed DLQ message, or a restored backup. Size alerting, metric retention, and decoder lifetimes according to **actual data lifespans**.

### 12.1. Handling Unreadable Messages

A consumer must not retry an unparseable incompatible event in an infinite tight loop:

- Distinguish transient errors (e.g., registry unreachable) from permanent errors (invalid required field).
- For recoverable errors, retry with bounded attempts and backoff.
- For unprocessable messages, quarantine / route to a DLQ per policy, alert, and keep enough metadata to investigate.
- Never treat "skipping failed event" as success if the event impacts money, inventory, or access rights.
- Once the decoder is fixed, support idempotent replay and reconcile state against authoritative sources.

## 13. Misconceptions to Avoid

**"Adding a JSON field is always backward compatible."** New readers only read old data if they handle absent fields; old readers only read new messages if they allow unknown properties and don't reject the new version.

**"Rename the Java field and the database will figure it out."** Object fields, JSON contracts, and SQL columns are distinct surfaces. Manage mappings and migrations explicitly.

**"With a schema registry, business errors are impossible."** Registries verify structural rules per policy; they do not notice a monetary unit swap or an enum causing legacy code to take the wrong action.

**"Once new producers deploy, we can drop old decoders."** Queues, DLQs, event stores, snapshots, and backups may still hold data written by older writers.

**"Running the migration keeps old applications working."** Migrations can drop columns, tighten constraints, alter types, or change semantics in ways old writers/readers cannot tolerate.

**"Rolling back the application rolls back written data."** Old code may not understand data already written by the new release. Maintain separate data/schema rollback plans.

**"Any arbitrary default can fix legacy data."** Unjustified defaults turn missing information into false facts. Model unknown state explicitly.

**"Being able to read JSON means data updates are safe."** Deserialization does not replace business validation, authorization, constraints, transactions, isolation, or idempotency.

## 14. Practice Scenarios

### Exercise A — Adding a Required Field

Version V1 of `CustomerRegistered` has only `customerId` and `registeredAt`. V2 needs `marketingConsent` to decide whether marketing emails may be sent.

Answer:

1. Is it safe to default `marketingConsent = true` for V1 records? Why or why not?
2. How should reader V2 handle V1 events lacking a consent decision?
3. When can `marketingConsent` be enforced as required for V2 events?
4. How do you keep old workflows running without sending unauthorized marketing emails?

*Hint:* Missing consent does not mean consent was granted. Apply privacy/security defaults appropriately and model unknown consent explicitly.

### Exercise B — Rolling Deployment

There are three consumers: A, B, and C. A and B already read V2; C only reads V1. The producer plans to start emitting V2 immediately.

Build the compatibility matrix, decide whether to enable V2 now, propose deployment ordering, and list metrics to watch—including the case where consumer C runs only nightly.

### Exercise C — Renaming a Database Column

A table has `customer_phone`; the new version wants `contact_phone`. Two Java releases will coexist for 30 minutes.

Design an expand–migrate–contract plan so old and new writers never lose updates. Explain why dual-read alone or dual-write alone is not always sufficient.

### Exercise D — Replaying Old Events

An event store retains `OrderCreated V1` for 5 years, while current consumers only understand V3. An incident forces rebuilding the read model from scratch.

Compare options: maintaining V1→V2→V3 upcasters, verified data conversion, or trusted snapshots followed by incremental replay; identify semantic, versioning, and reconciliation risks.

### Exercise E — Changing Types and Units

Producer V1 writes `amount = 1990` in cents. Producer V2 wants to send `amount = 19.90` in major currency units while keeping the same field name.

Explain what breaks in old consumers and propose a safe new version, numeric type, and transition rules.

### Exercise F — Backups and Rollbacks

After a migration adds a new column and producers emit V2, the team must roll back the service to V1. Meanwhile, a backup exists from when only V1 data existed.

Distinguish:

- Application rollback.
- Database schema restoration or transition.
- Handling data already written by V2 writers.
- Replaying events and restoring snapshots after rollback.

## 15. Checklist Before Every Format Change

1. **Data scope:** changing Java models, API DTOs, events, caches, files, SQL schemas, or several at once?
2. **Writers/readers:** which producer and consumer versions remain active, including infrequent batch jobs and external clients?
3. **Compatibility matrix:** can new readers read old writers? Can old readers read new writers during any overlap?
4. **Semantics:** do new fields, types, units, enums, nulls, and defaults preserve business meaning?
5. **Contract versioning:** where are event type, schema version, and source of truth recorded? Are upcasters sound?
6. **Persisted copies:** which versions still live in queues, DLQs, event stores, snapshots, caches, archives, and backups?
7. **Migrations:** does the schema use expand–migrate–contract, supporting old/new writers, verified backfill, and checks?
8. **Concurrency:** can dual writes or transitions introduce races, lost updates, or non-atomic states?
9. **Security:** do payloads expose new sensitive fields, dangerous enums, schema injection, or mass assignment?
10. **Testing:** do you have golden fixtures from real writers, V1×V2 contract tests, invalid-data tests, and rollback/restore drills?
11. **Observability:** do metrics track versions, decode errors, lag, DLQs, migration backlogs, and active old writers?
12. **Retirement:** is old-reader retirement tied to actual retention/replay windows and support SLAs?

**Core principle:** Format compatibility is a promise that data created by one version remains **readable and accurately understood** by every version that must support it. In Java applications with persistence, that promise spans JSON/Protobuf, database schemas, transactions, events, backups, and recovery. Version contracts explicitly, upgrade readers before changing writers where needed, migrate data with verification, and remove old paths only once you know where all legacy data resides.
