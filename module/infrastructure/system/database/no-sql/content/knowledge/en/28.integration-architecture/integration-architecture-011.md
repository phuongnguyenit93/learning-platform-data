# Managing Data Contracts Between Producers, Consumers, and Storage Systems

## 1. Opening Problem: Change One Small Field, Three Systems Fail Together

An e-commerce application has three components:

- **Order Service** receives and confirms orders, acting as the event producer.
- **Notification Service** and **Analytics Service** consume events to send notifications and generate reports.
- **NoSQL storage** stores orders, the idempotency ledger, and the read models of each service.

Initially, Order Service emits:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "orderId": "ord-9001",
  "customerId": "cus-42",
  "amount": 450000,
  "currency": "VND"
}
~~~

A developer wants to "give a clearer name" and renames `amount` to `totalAmount`, while also changing the amount from **VND in minor units** to a **floating-point number representing money in major units**. The new producer emits:

~~~json
{
  "eventId": "evt-1002",
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "orderId": "ord-9002",
  "customerId": "cus-42",
  "totalAmount": 450000.0,
  "currency": "VND"
}
~~~

If the old consumer still reads `amount`, the outcomes can vary widely:

1. The consumer rejects the message because a required field is missing.
2. The consumer silently defaults `amount = 0`, causing incorrect revenue figures.
3. The consumer stores a document missing the amount yet still ACKs the broker.
4. The consumer retries an unreadable message infinitely.
5. The consumer receives the new field but misinterprets the currency unit.
6. The NoSQL read model receives new data, while old indexes, query APIs, or aggregators have not been updated.

This is **not merely a schema error**. It is a **data contract** failure: the producer, consumer, and storage system do not share the same understanding of structure, meaning, validity window, and processing guarantees.

A NoSQL system is typically flexible regarding storage schema. However, **a flexible schema does not mean integrated systems are automatically compatible**.

### Learning Objectives

After this lesson, you will be able to:

1. Identify the participants and scope of a data contract.
2. Distinguish **transport schema**, **domain semantics**, **delivery contract**, and **storage/query contract**.
3. Design an event envelope with ID, version, timestamps, and aggregate identity.
4. Analyze backward/forward/full compatibility through concrete examples.
5. Manage null, missing fields, enums, renames, type changes, units of measure, and precision.
6. Transform events into NoSQL documents without leaking the producer's internal structure.
7. Define partition/shard keys, indexes, TTL, consistency, and idempotency within the contract.
8. Use a schema registry/catalog and consumer-driven contract testing within the proper scope.
9. Design multi-version rollout, migration, backfill, and rollback procedures.
10. Build Java tests and a reproducible integration scenario matrix.

---

## 2. What Is a Data Contract?

A **data contract** is a verifiable agreement between systems about the data they exchange or store: **which fields exist, what types they have, what they mean, how they evolve, who is responsible, and what guarantees apply during transport/reads/writes**.

It may include JSON Schema, Avro, Protobuf, OpenAPI, AsyncAPI, CQL/DDL, versioning policies, READMEs, and business rules that cannot be expressed through data types alone.

For example, a complete contract for `OrderConfirmed` needs to answer:

- **Producer:** which service has authority to confirm an order?
- **Consumers:** who depends on the event?
- **Emission timing:** before or after the order transaction commits?
- **Identifiers:** what uniqueness scope do `eventId`, `orderId`, and `tenantId` have?
- **Schema:** required/optional fields, types, formats, defaults?
- **Semantics:** does `totalMinor` include tax/fees/discounts or not?
- **Delivery:** can events arrive duplicated, delayed, or out of order?
- **Consistency:** how fresh do notifications/reports need to be?
- **Storage:** in which collection/table is the data stored, with which keys and indexes?
- **Evolution:** can old consumers read new events?
- **Retention:** how long do events, source records, and read models live?
- **Security:** which fields are PII, who can read them, and in which region are they stored?
- **Operations:** if a message is incompatible, how does the system report errors and handle it?

### 2.1. A Contract Is Not Just a "Sample JSON"

JSON tells you the structure. It **does not explain on its own**:

- Does `amount=100` mean 100 VND or 100 cents?
- Does `status=PAID` mean payment authorized or captured?
- Is `occurredAt` issued by the client or the server?
- Can `customerId` change when accounts are merged?
- Can an event be replayed after broker failover?
- Does a field omitted from an event mean null, unknown, or "no longer exists"?

Therefore, **syntax, semantics, and processing guarantees** are all needed.

### 2.2. Producer Schema Differs from Consumer Expectations

A producer may define the `phone` field as optional. However, if a consumer has code like:

~~~java
String phone = event.phone();
smsGateway.send(phone, message);
~~~

then in practice the consumer is treating `phone` as mandatory. The two sides may be compatible according to the schema yet **incompatible in behavior**.

### 2.3. Dependency Diagram

~~~mermaid
flowchart LR
    P["Order Service - producer"] --> O["Transactional outbox"]
    O --> B["Broker / CDC"]
    B --> C1["Notification consumer"]
    B --> C2["Analytics consumer"]
    B --> C3["Search indexer"]
    P --> S["Orders source NoSQL"]
    C1 --> N["Notification state"]
    C2 --> A["Analytics NoSQL projection"]
    C3 --> I["Search index"]
    K["Data contract + registry/catalog"] -.-> P
    K -.-> C1
    K -.-> C2
    K -.-> C3
    K -.-> S
~~~

The diagram only illustrates the architecture; not every project needs a broker, an outbox, and three read models. Even when using synchronous HTTP or batch file imports, contract principles still apply.

---

## 3. Four Contract Layers to Keep Separate

| Layer | Specification | Examples of Changes That Can Break Integration |
|---|---|---|
| **Structure / serialization** | Fields, types, formats, required rules, codecs | Renaming `amount` to `totalAmount` |
| **Semantics / domain** | Units, formulas, states, meanings | Changing `totalMinor` from pre-tax to post-tax |
| **Delivery / processing** | Ordering, retries, duplicates, idempotency, timeouts | The broker may redeliver an event |
| **Storage / query** | Partition key, schema, indexes, TTL, consistency | Changing `PK=TENANT#...` breaks consumer lookups |

A change can **preserve the JSON Schema** while breaking semantics. For instance, `amount` remains an integer, yet its unit switches from VND to USD cents. A schema validator will not catch this.

Conversely, an internal storage change such as renaming a MongoDB collection may have **no impact on consumers** if the producer preserves the API/event contract and each service manages its own projection independently.

### 3.1. Do Not Let the Storage Schema Become an Accidental Public Contract

Wrong:

~~~text
Producer takes the raw MongoDB document
  -> sends the entire document over Kafka
  -> consumer accesses nested fields and _id
~~~

When the producer changes how it embeds data, the consumer breaks even though the business meaning has not changed.

Better:

~~~text
Internal source document
  -> domain event mapper
  -> versioned public event schema
  -> consumer mapper
  -> consumer-owned storage projection
~~~

This allows services to evolve their own NoSQL models independently.

### 3.2. A Data Contract Is an "Interface" Between Teams

Just like a Java interface used by other code, an event schema/semantic contract is the interface for data. Changing a public interface requires accounting for dependent consumers, not merely ensuring the producer's unit tests pass.

---

## 4. Roles and Ownership

A good data contract has clear responsibilities:

| Role | Typical Responsibility |
|---|---|
| **Producer owner** | Defines event semantics, guarantees emission only from valid committed state |
| **Consumer owner** | Declares which fields and SLAs it actually depends on, tests new versions |
| **Schema/contract steward** | Governs the registry, compatibility policies, and documentation |
| **Storage owner** | Defines keys/indexes/TTL/retention/query semantics of its own tables |
| **Platform team** | Broker/CDC, auth, monitoring, replay, schema tooling |
| **Security/privacy** | PII, retention, residency, access control |
| **On-call operator** | Monitors DLQ, lag, replay, and incident runbooks |

One service or team may wear multiple hats. What matters is that **there is no "unowned" contract**.

### 4.1. A Producer Must Not Decide on Behalf of All Consumers

For example, the producer wants to remove `customerId` because it migrated internally to a different UUID. If Notification still depends on this field, the producer must:

- Know what consumers are using.
- Propose a mapping or new field.
- Announce a migration window.
- Run compatibility tests.
- Remove the old field only after consumers have migrated.

### 4.2. Consumers Also Have Responsibilities

Consumers should not rely on undocumented fields, JSON key ordering, MongoDB internal IDs, or PII that just happens to be "conveniently present" in the event. They should declare **the fields they genuinely need**.

---

## 5. Sample Contract for the `OrderConfirmed` Event

An event envelope can include:

~~~json
{
  "eventId": "evt-5b2f",
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "producer": "order-service",
  "tenantId": "tenant-7",
  "aggregateId": "ord-9001",
  "aggregateVersion": 18,
  "occurredAt": "2026-11-14T09:30:00Z",
  "publishedAt": "2026-11-14T09:30:02Z",
  "correlationId": "checkout-1001",
  "payload": {
    "orderId": "ord-9001",
    "currency": "VND",
    "totalMinor": 450000,
    "customerRef": "cus-42",
    "lines": [
      {
        "productId": "prd-10",
        "quantity": 2,
        "unitPriceMinor": 225000
      }
    ]
  }
}
~~~

This is an **illustrative schema**, not a mandatory standard across all event-driven architectures.

### 5.1. Meaning of Each Field

| Field | Role | Notes |
|---|---|---|
| `eventId` | Identifies **one logical event** for deduplication | Retries resending the old event must keep the same ID |
| `eventType` | Classifies the event type | Do not arbitrarily reuse a name with a different meaning |
| `schemaVersion` | Serialization contract version | Distinct from aggregate version |
| `producer` | Accountable emitting source | Does not equal authenticated identity if the field is arbitrary |
| `tenantId` | Tenant scope | Must enforce authorization/filtering, not just routing |
| `aggregateId` | Source entity the event belongs to | Must specify uniqueness scope |
| `aggregateVersion` | Order of changes on **one aggregate** if guaranteed by source | Not a global sequence |
| `occurredAt` | Timestamp when the business event occurred per source | Distinct from ingestion/publish time |
| `publishedAt` | System emission timestamp | May lag behind the business event |
| `correlationId` | Links workflow/trace | Not a substitute for an idempotency key |
| `payload.totalMinor` | Integer monetary amount in defined minor units | Needs currency rules and calculation scope |
| `payload.customerRef` | Reference, not contact details by itself | Access control/PII rules still apply |
| `payload.lines` | Snapshot of order lines per contract | May differ from the current product catalog table |

### 5.2. A Name Does Not Determine Semantics

`aggregateVersion=18` is only useful for ordering/dedup if the source genuinely increments it consistently upon committing changes. If each producer replica increments an uncoordinated counter independently, values can collide or go backward.

### 5.3. Separating Timestamps

- `occurredAt`: business event time.
- `recordedAt`: when the authoritative source recorded it (if present).
- `publishedAt`: when the outbox/broker published it.
- `consumedAt`: when the consumer received it.
- `projectedAt`: when the read model was updated.

Measuring lag requires choosing **the corresponding pair of timestamps**, rather than simply taking `now - occurredAt` and blaming everything on the broker.

---

## 6. Defining Structure with JSON Schema

An abbreviated example using **JSON Schema Draft 2020-12** for the envelope above:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderConfirmedV2",
  "type": "object",
  "required": [
    "eventId",
    "eventType",
    "schemaVersion",
    "tenantId",
    "aggregateId",
    "aggregateVersion",
    "occurredAt",
    "payload"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "minLength": 1
    },
    "eventType": {
      "const": "OrderConfirmed"
    },
    "schemaVersion": {
      "const": 2
    },
    "tenantId": {
      "type": "string",
      "minLength": 1
    },
    "aggregateId": {
      "type": "string",
      "minLength": 1
    },
    "aggregateVersion": {
      "type": "integer",
      "minimum": 1
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "payload": {
      "type": "object",
      "required": [
        "orderId",
        "currency",
        "totalMinor"
      ],
      "properties": {
        "orderId": {
          "type": "string",
          "minLength": 1
        },
        "currency": {
          "type": "string",
          "pattern": "^[A-Z]{3}$"
        },
        "totalMinor": {
          "type": "integer",
          "minimum": 0
        },
        "customerRef": {
          "type": "string"
        },
        "lines": {
          "type": "array",
          "items": {
            "type": "object",
            "required": [
              "productId",
              "quantity",
              "unitPriceMinor"
            ],
            "properties": {
              "productId": {
                "type": "string"
              },
              "quantity": {
                "type": "integer",
                "minimum": 1
              },
              "unitPriceMinor": {
                "type": "integer",
                "minimum": 0
              }
            },
            "additionalProperties": true
          }
        }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": true
}
~~~

### 6.1. Why `additionalProperties: true`?

It allows the producer to add optional fields without this schema validator rejecting payloads merely for containing an unknown field. **However, it does not guarantee that old consumer parsers ignore unknown fields**; real deserializers must be tested.

A strict contract may use `additionalProperties: false` to catch typos, though that requires tighter synchronized schema/consumer rollouts. Choose according to your compatibility policy.

### 6.2. Schema Does Not Validate All Semantics

The schema above does not prove that:

- `totalMinor` equals the sum of line items after discounts, taxes, and fees.
- `customerRef` exists and belongs to the tenant.
- `aggregateVersion` increments by exactly one after commit.
- `eventId` has never been processed before.
- `currency` is supported for that specific transaction.
- The event is only emitted when the Order is actually `CONFIRMED`.

**Domain validation, referential checks, database constraints, and contract tests** are needed alongside structural validation.

### 6.3. Understanding How Validators Treat `format`

In JSON Schema, whether `format` is enforced as an assertion or treated only as an annotation depends on the dialect/vocabulary and validator configuration. Do not assume declaring `"format":"date-time"` automatically causes every runtime to reject malformed timestamps.

---

## 7. Backward, Forward, and Full Compatibility

These terms should be stated from the perspective of **reading new/old schemas**, because loose usage easily causes confusion.

| Type | What Is Checked? | Typical Scenario |
|---|---|---|
| **Backward compatibility** | A **new reader/consumer** can read data written under an old schema | Consumers are upgraded first, historical data replay |
| **Forward compatibility** | An **old reader/consumer** can read data written under a new schema | Producers are upgraded before consumers |
| **Full compatibility** | Both reading directions work seamlessly | Versions run side by side for a long time |
| **Transitive compatibility** | Checked against **multiple historical versions**, not just the most recent one | Replaying events spanning years, consumers lagging versions behind |

These are standard definitions in schema/serialization governance. **A schema-compatibility checker and semantic compatibility are not the same thing.**

### 7.1. New Producer, Old Consumer

The producer adds an optional field:

~~~json
{
  "orderId": "ord-9001",
  "totalMinor": 450000,
  "promotionCode": "FALL10"
}
~~~

An old consumer can keep working if:

- It ignores unknown fields.
- It does not assert that "the object has exactly N keys".
- The new field does not change the semantics of existing fields.
- It can decode the new codec/schema framing per the contract.

This is a goal of **forward compatibility**, but it must not be assumed guaranteed solely because the new field is optional.

### 7.2. New Consumer Reading Old Data

If the new consumer requires `promotionCode` and has no default or missing-field handling, it may fail to read old events. To remain backward-compatible, the consumer must handle absent fields according to documented rules.

### 7.3. Conditionally Required Fields

A field may be optional in the schema yet mandatory based on business state:

~~~text
If paymentState=CAPTURED:
    providerPaymentId must be present.
~~~

During implementation, this **conditional semantic requirement** must be tested—not just top-level `required` rules.

### 7.4. Full Compatibility Does Not Mean "Everything Is Safe"

If the producer still sends integer `totalMinor` while changing its meaning from pre-tax to post-tax price, the schema may be full-compatible while Analytics computes incorrect numbers. **Meaning is part of the contract.**

---

## 8. Schema Change Matrix

| Change | Risk to Old Consumers | Risk Reading Old Data | Recommended Policy |
|---|---|---|---|
| Add optional field | Strict parsers may fail | Usually low if new consumers handle missing fields | Enable controlled tolerant reader, test |
| Add required field | Old consumers may ignore if tolerant | New consumers fail on events missing the field | Default/migration or new version |
| Remove optional field | Old consumers may still read it | New consumers miss the old field depending on policy | Deprecate, track dependencies |
| Remove required field | Old consumers break | New readers may read if they no longer require it | Breaking, controlled migration |
| Rename field | Old field disappears | Old data lacks the new name | Add-new → dual-populate → remove-old |
| Change `int` to `string` | Decoding/logic may fail | New reader must support the old type | New version/dual field |
| Change currency unit | Silent data corruption | Historical data requires different interpretation | New field with unit/version |
| Add enum value | Exhaustive `switch` may fail | Usually requires a default branch | Test unknown enum |
| Change timezone/format | Wrong parsing or sorting | Historical parsing differs | Unified format, version |
| Change optional to non-null | Some consumers unaffected | Old records contain null/missing | Backfill and test |
| Change nested object to array | Mapping breaks | Cannot auto-convert | New version/adapter |
| Add envelope metadata | Can be safe if non-strict | New readers handle missing metadata | Follow evolution standards |
| Change eventType/name | Subscriptions/filters stop matching | Old messages still carry the old type | Parallel publish or routing migration |
| Change key/partition | Consumers fail to route | Historical key lookup fails | Read model migration/lookup map |
| Change TTL | Data may be deleted prematurely | Replay/reconciliation loses data | Review retention contract |
| Change ordering guarantee | States arrive out of order | Read model may regress | Sequence/version/idempotency |

**No table replaces concrete testing of your serializer, schema registry, and consumers.** Systems using Avro, Protobuf, JSON, CBOR, or raw BSON each follow different compatibility rules.

---

## 9. Null, Absent, Empty, and Default Are Four Distinct States

Consider a profile update:

~~~json
{
  "customerId": "cus-42",
  "phone": null
}
~~~

And:

~~~json
{
  "customerId": "cus-42"
}
~~~

These two payloads can carry different meanings:

- `phone` **absent**: do not update the phone number.
- `phone: null`: delete the phone number.
- `phone: ""`: user submitted an empty string (possibly invalid).
- `phone: "090..."`: set a new value.

### 9.1. PATCH Differs from a Snapshot Event

A **PATCH command** may carry the semantics "only present fields are modified". A **snapshot event** may promise "the full state is present", making a missing field anomalous.

Do not leave consumers to guess the contract from JSON.

### 9.2. Defaults Can Corrupt Data

If old messages lack `discountMinor`, defaulting to 0 may be valid when discounts were previously unsupported. However, if the field is absent due to a producer bug, defaulting to 0 causes silent inaccuracies.

Defaults must be justified by **version and business semantics**, not merely deserialization convenience.

### 9.3. NoSQL Databases Represent Null Differently

A MongoDB document may omit a field or store `null`. A DynamoDB attribute may be absent or have type `NULL`; Cassandra `null` in certain mutation contexts relates to data deletion/tombstones, unlike SQL `NULL` in several respects.

Mappings must state this explicitly, especially when consumers perform **partial updates**.

---

## 10. Enums, Business States, and Unknown Values

Suppose Order state has:

~~~text
CREATED
PAID
CANCELLED
~~~

A new version adds `REFUNDED`.

The old consumer uses:

~~~java
switch (orderState) {
    case CREATED -> handleCreated();
    case PAID -> handlePaid();
    case CANCELLED -> handleCancelled();
}
~~~

If the enum parser or switch has no unknown branch, a new value can crash processing or cause the consumer to skip required actions.

### 10.1. Designing a Resilient Reader

You can:

- Distinguish an unknown enum from a malformed payload.
- Store the unknown raw value for investigation if safe.
- Never silently interpret `REFUNDED` as `CANCELLED`.
- Alert when a producer emits a new status.
- Route the message to supervised handling temporarily.
- Ignore it only if the contract permits.

### 10.2. State Machine Differs from Enum Schema

A schema permitting `"PAID"` does not mean a `REFUNDED -> PAID` transition is valid. When business status changes, **transition constraints** and event ordering must be checked.

---

## 11. Currency, Decimals, Timezones, and Units of Measure

Fields prone to causing "schema-compatible data corruption":

- Monetary amounts.
- Weight and kg/g units.
- Temperature in °C/°F.
- Durations in ms/s.
- Timestamps/timezones.
- Percentages as 0–1 vs. 0–100.
- Inventory quantities: reserved vs. available.
- Pre-tax vs. post-tax prices.

### 11.1. Money in Minor Units

Instead of a `double amount`, you can use:

~~~json
{
  "totalMinor": 450000,
  "currency": "VND"
}
~~~

If using `BigDecimal` or BSON decimal, specify **scale, rounding mode, currency precision**, and serialization format.

Do not assume every currency has two decimal places. "Minor unit" conventions must align with the system's currency contract.

### 11.2. Timestamps

Example:

~~~json
{
  "occurredAt": "2026-11-14T09:30:00Z"
}
~~~

Specify:

- ISO 8601/RFC 3339 or epoch milliseconds?
- UTC timestamp or with offset?
- Second, millisecond, or nanosecond precision?
- Does it represent event time, commit time, or ingest time?
- Can it be generated by an offline device?
- Does ordering depend on this timestamp?

A parseable string field **does not automatically guarantee causal ordering** across two regions.

---

## 12. Delivery Contracts: At-Most-Once, At-Least-Once, and Unknown Outcomes

A producer emitting an event does not mean every consumer receives it **exactly once** under every failure mode.

### 12.1. At-Most-Once

Events may be lost during certain failures if no suitable redelivery mechanism exists. Chosen when losing occasional messages is acceptable under the business contract.

### 12.2. At-Least-Once

Consumers may receive an event more than once. A **deduplication/idempotent handler** is required if side effects must not multiply.

~~~text
Event E1 -> Consumer applies DB update.
Consumer crashes before broker ACK.
Broker redelivers E1.
~~~

If the consumer updates a counter by incrementing on every delivery, metrics can be double-counted.

### 12.3. "Exactly-Once" Has a Scope

A broker or stream processor may provide transactional semantics within a bounded scope. However, that **does not automatically create exactly-once business side effects across** brokers, source NoSQL stores, payments, email, and search indexes.

Always ask: exactly-once where, across which resources, and under which failure model?

### 12.4. Write Timeouts Are UNKNOWN

If a consumer sends a write to NoSQL, the DB commits, and the ACK is lost, the client may time out. Retrying with a new event ID or using non-idempotent increments is dangerous.

A processing contract must specify:

- Stable `eventId` across redeliveries.
- Idempotency scope.
- Authoritative read path to verify outcomes.
- Whether transactions/conditional writes cover both projection and inbox.
- Retry attempts and DLQ policy.
- How `UNKNOWN` outcomes are reconciled.

---

## 13. Ordering and Aggregate Version Contracts

Not every broker preserves **global order**. Many systems only preserve a deterministic order within a partition/stream key, and the producer must also emit in a valid order.

Example:

~~~text
Order ord-9001:
  version 10: CREATED
  version 11: PAID
  version 12: REFUNDED
~~~

If the consumer receives:

~~~text
v12 before v11
~~~

and overwrites state by arrival order, the read model can **regress** back to PAID.

### 13.1. Per-Aggregate Version Rules

A projection can store:

~~~json
{
  "orderId": "ord-9001",
  "lastAppliedVersion": 12,
  "status": "REFUNDED"
}
~~~

And enforce:

- If the event version is already processed or older: duplicate/stale, do not overwrite backward.
- If the version equals expected next: apply the event.
- If there is a gap: wait/re-fetch/rebuild per protocol.
- If the event is a full snapshot: intermediate deltas may be skipped if permitted by the contract.

### 13.2. Version Alone Is Insufficient for Partial Events

If v12 is an `OrderRefunded` delta requiring data from v11, the consumer must not skip v11 just because v12 is higher. It needs state/logic to reconstruct state accurately.

### 13.3. Do Not Fabricate Global Order

Two different Orders both having `aggregateVersion=12` imply no system-wide ordering between them. If a report needs a snapshot across aggregates, a watermark/transactional snapshot or reconciliation mechanism is needed—not merely comparing `max(aggregateVersion)`.

---

## 14. Contracts Between Events and NoSQL Storage Models

An event is a **domain message**, whereas a stored document is a **projection serving queries**.

Example source event:

~~~json
{
  "eventType": "OrderConfirmed",
  "tenantId": "tenant-7",
  "aggregateId": "ord-9001",
  "aggregateVersion": 18,
  "payload": {
    "orderId": "ord-9001",
    "currency": "VND",
    "totalMinor": 450000
  }
}
~~~

Notification's MongoDB read model might be:

~~~json
{
  "_id": "tenant-7:ord-9001",
  "tenantId": "tenant-7",
  "orderId": "ord-9001",
  "notificationState": "PENDING",
  "orderTotalMinor": 450000,
  "currency": "VND",
  "sourceVersion": 18,
  "sourceEventId": "evt-5b2f"
}
~~~

The Analytics read model may key by day instead:

~~~json
{
  "_id": "tenant-7:2026-11-14",
  "tenantId": "tenant-7",
  "dayUtc": "2026-11-14",
  "confirmedOrderCount": 138,
  "confirmedTotalMinor": 104500000,
  "projectionWatermark": "source-checkpoint-xyz"
}
~~~

Two different projections **do not need the same document schema**. However, they must agree on the meaning of `totalMinor`, tenant, event type, and duplicate handling.

### 14.1. Storage Keys Are Part of the Internal Contract

Example:

~~~text
Notification document ID = tenantId + ":" + orderId
Analytics partition key   = tenantId + ":" + UTC_DAY
~~~

You must agree on:

- Separator encoding (to avoid collisions).
- Uniqueness scope.
- Tenant isolation.
- Normalization/case-sensitivity.
- Key length limits.
- Key updates when tenants rename/merge.
- Which queries must know the key.
- TTL and indexes aligned with access patterns.

### 14.2. Never Blindly Insert Event Payloads into the DB

If a consumer executes:

~~~java
collection.insertOne(event.payloadAsDocument());
~~~

without a mapper, validation, idempotency, and a version guard, the producer can accidentally inject PII, break indexes, alter storage keys, or overwrite internal consumer state.

---

## 15. MongoDB: Document Schema Validation and Contract Mappers

MongoDB allows heterogeneous document schemas, but applications can enforce rules via **collection validation** and indexes where appropriate.

Illustrative example adding validation to a projection:

~~~javascript
db.runCommand({
  collMod: "order_notifications",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: [
        "_id", "tenantId", "orderId",
        "notificationState", "sourceVersion"
      ],
      properties: {
        _id: {
          bsonType: "string"
        },
        tenantId: {
          bsonType: "string"
        },
        orderId: {
          bsonType: "string"
        },
        sourceVersion: {
          bsonType: ["long", "int"]
        },
        notificationState: {
          enum: ["PENDING", "SENT", "FAILED"]
        }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});
~~~

This snippet illustrates modifying an **existing** collection; `collMod` has privilege requirements and restrictions depending on MongoDB version/deployment. Inspect existing data, actual BSON types, indexes, and migration paths before applying to production.

### 15.1. A Validator Is Not a Complete Event Contract

It protects data stored in the collection according to declared rules. It **does not know** whether an event was authorized for emission, which semantic version an amount belongs to, or whether payment side effects already occurred.

### 15.2. Unique Indexes and Tenant Scope

A multi-tenant read model may need a unique constraint on `(tenantId, orderId)` or an equivalent canonicalized `_id`. In sharded collections, index/uniqueness enforcement depends on the shard key and topology; do not assume every unique index guarantees cluster-wide uniqueness across all configurations.

### 15.3. Atomic Version-Conditioned Updates

A consumer can update a document conditionally when `sourceVersion` has not moved ahead, but the design must handle **create-if-absent and concurrent updates** accurately. Do not split "read version then write" into two separate operations and call it atomic.

---

## 16. DynamoDB: Key and Attribute Contracts Despite Being Schemaless

A DynamoDB model typically uses a **primary key** designed around access patterns:

~~~text
PK = TENANT#tenant-7
SK = ORDER#ord-9001
~~~

Item:

~~~json
{
  "PK": "TENANT#tenant-7",
  "SK": "ORDER#ord-9001",
  "status": "CONFIRMED",
  "totalMinor": 450000,
  "sourceVersion": 18,
  "sourceEventId": "evt-5b2f"
}
~~~

### 16.1. Schema-on-Write in the Application

DynamoDB does not force every item to share identical non-key attributes. Still, producers/consumers must define:

- Key format.
- Data types.
- Required attributes per entity.
- Attribute existence/missing semantics.
- GSI index keys.
- GSI freshness relative to the base table.
- TTL attribute and asynchronous deletion behavior.
- Conditional write/version semantics.

### 16.2. Idempotent Conditional Updates

An `UpdateItem` call can use `ConditionExpression` to prevent `sourceVersion` regression.

~~~javascript
const input = {
  TableName: "OrderProjection",
  Key: {
    PK: "TENANT#tenant-7",
    SK: "ORDER#ord-9001"
  },
  UpdateExpression: [
    "SET #s = :status",
    "totalMinor = :total",
    "sourceVersion = :version"
  ].join(", "),
  ConditionExpression:
    "attribute_not_exists(sourceVersion) OR sourceVersion < :version",
  ExpressionAttributeNames: {
    "#s": "status"
  },
  ExpressionAttributeValues: {
    ":status": "CONFIRMED",
    ":total": 450000,
    ":version": 18
  }
};
~~~

This is a **partial code object**, not a standalone runnable script; it requires the AWS SDK and proper error classification. It assumes version increases monotonically per item, events contain complete snapshot fields, and updates may skip stale versions. If events are strictly ordered deltas, the policy must handle gaps.

### 16.3. A GSI Is a Separate Read Contract

GSIs update with eventual consistency. A consumer verifying a write via a GSI may not yet see the new item even after the base-table write committed. Contracts must specify **the read path used for reconciliation**.

### 16.4. Changing Keys Is a Migration, Not Just a Field Rename

Replacing `PK=TENANT#...` with `PK=ORDER#...` forces queries and consumer mappings to change. It may require dual-read, backfill, and cutover—far different from adding an optional field.

---

## 17. Cassandra: Partition Keys and Query-Driven Schemas

Cassandra models tables around queries. A read model:

~~~sql
CREATE TABLE orders_by_tenant_day (
  tenant_id text,
  order_day date,
  created_at timestamp,
  order_id text,
  status text,
  total_minor bigint,
  source_version bigint,
  PRIMARY KEY (
    (tenant_id, order_day),
    created_at,
    order_id
  )
) WITH CLUSTERING ORDER BY (
  created_at DESC,
  order_id ASC
);
~~~

### 17.1. Key Contracts Serving Queries

Consumers must know:

- `tenant_id` and `order_day` form the partition key.
- `created_at, order_id` define the clustering order.
- Whether `order_day` follows UTC/event time or ingest time.
- Which bucket retains an order during corrections/backfills.
- The table serves "orders by tenant and day", not automatically "orders by payment ID".

### 17.2. Adding Fields vs. Changing Keys

Adding columns generally carries a different impact than altering partition/clustering keys. Changing keys typically requires **creating a new table and backfilling** to match the access pattern.

### 17.3. Upserts Are Not Automatically Idempotent for All Business Operations

Cassandra mutations targeting the same row can be retried, yet timestamp/tombstone/conflict semantics and counter operations must be understood separately. If a consumer increments an aggregate on each event delivery, duplicate deliveries can still overcount.

### 17.4. LWT When Conditions Are Required

If compare-and-set is needed to avoid regressing versions, Lightweight Transactions (LWT) may be appropriate within scope. LWT cost and throughput differ from regular writes; contract designs must not assume conditional atomicity across multiple partitions.

---

## 18. Storage Contracts Are More Than Fields: Indexes, TTL, and Consistency

### 18.1. Indexes Are Part of the Performance Contract

A new producer/API query filters by `customerRef`, while the read model only indexes `(tenantId, createdAt)`. The API may return correct results yet perform broad scans, spiking p99 latency.

A storage contract should state:

~~~text
Access pattern: list recent orders of one tenant
Required key/filter: tenantId
Sort: createdAt DESC, orderId DESC
Max page size: 100
Expected index/access path: tenantId + createdAt + orderId
~~~

Exact index structures depend on the DBMS. Never promise an SLO without measuring actual execution plans.

### 18.2. TTL Is Business Semantics

If a consumer relies on idempotency records to deduplicate callbacks for 30 days while storage TTL is only 24 hours, late retries will be treated as fresh requests.

Therefore, retention contracts cover:

- Source data retention.
- Broker replay retention.
- Idempotency ledger retention.
- Tombstone/deletion horizon.
- Audit/legal hold.
- Search/read model retention.
- Backup retention.

These durations must be **mutually compatible**, though not necessarily identical.

### 18.3. Consistency Is Part of the Read Path

If a consumer requires read-your-writes but queries an eventual GSI/secondary/search store, a freshly written record may not appear yet. Specify which path is authoritative and what lag/staleness is permissible.

### 18.4. Partition Keys Are Scalability Contracts

Routing keys by tenant may optimize tenant-scoped queries while creating hot-tenant partitions. Keying by order ID spreads writes yet increases fan-out when querying an entire tenant.

Changing access patterns may force changes to keys/indexes/read models. **Evaluate schema contracts and performance contracts together.**

---

## 19. Transactional Outbox: Keeping Events Aligned with Committed State

A classic bug:

~~~text
1. DB insert order CONFIRMED.
2. Publish OrderConfirmed to broker.
~~~

If step 1 succeeds and step 2 fails, the Order exists but consumers never receive the event.

Reversing the order:

~~~text
1. Publish OrderConfirmed.
2. DB insert order CONFIRMED.
~~~

If publishing succeeds and the insert fails, consumers observe an event for an uncommitted Order.

### 19.1. Outbox Solves the DB–Message Boundary

When the database supports the required transaction:

~~~text
Single local transaction:
  UPDATE Order state to CONFIRMED
  INSERT Outbox(eventId, eventType, payload, version)
COMMIT

Later:
  Relay reads committed outbox event
  -> publishes to broker
  -> marks relay progress
~~~

The relay may publish duplicates if it crashes after publishing and before checkpointing, so consumers still need idempotency.

### 19.2. Outbox Payloads vs. Source Records

There are two approaches:

- Store the serialized/versioned event payload directly inside the transaction.
- Store a reference/metadata and have the relay build the event under controlled rules.

The second approach risks source objects changing between commit and publish, causing the emitted event not to reflect the state at the time of the business action. Snapshot/versioned reads or equivalent techniques are required.

### 19.3. Do Not Confuse Outbox with Exactly-Once Business Effects

An outbox keeps committing business state and recording the **intent to emit an event** unified inside a single local transaction. It does not by itself guarantee single delivery across broker and consumer, nor does it cover external payment providers outside the DB.

### 19.4. CDC Also Needs a Contract

Change Data Capture can emit raw database changes. If downstream services read raw oplogs/document deltas directly, storage schema changes can break consumers. A layer mapping CDC into domain events reduces coupling, though snapshots, schemas, ordering, retention, and replay must still be managed.

---

## 20. CDC Snapshots, Streams, and Cutover Boundaries

When building a new read model, you may need:

~~~text
T0: Snapshot Orders.
T1: Meanwhile, Orders continue to change.
T2: CDC stream is emitted.
T3: Consumer applies snapshot, then deltas.
~~~

If the snapshot and CDC lack a linked consistency point, issues arise:

- Missing writes occurring between the two phases.
- Applying duplicate writes present in both snapshot and stream.
- An older snapshot overwriting a newer event.
- A consumer receiving a delta before its base row exists.
- Schema version changes occurring between snapshot and stream.

### 20.1. Checkpoint Contract

Define the snapshot position/checkpoint, event offsets, or watermarks provided by the engine. Do not use wall-clock timestamps as boundaries if the source has different transaction ordering.

### 20.2. Idempotent and Version-Aware Application

Consumers should apply events using a consistent strategy:

- Event IDs for deduplication.
- Versions or checkpoints to prevent backward overwrites.
- Gap detection if events are deltas.
- Snapshot versions if events carry full state.
- Reconciliation if streams expire due to retention.

### 20.3. Promote a New Read Model Only When Criteria Are Met

Example:

~~~text
Backfill complete for expected key scope.
CDC applied through required watermark.
Contract tests pass.
Queries match old read model within approved tolerance.
Critical business invariants hold.
~~~

Do not merely check whether "the collection has data".

---

## 21. Consumer-Driven Contract Testing

A producer may consider an event valid because the schema registry accepts it. Yet consumers hold practical expectations:

~~~text
Notification:
  expects tenantId and orderId,
  needs customerRef to retrieve contact preference,
  must not send twice for same eventId.

Analytics:
  requires totalMinor non-negative,
  currency known,
  order version monotonic,
  supports replay.
~~~

**Consumer-driven contract testing** lets consumers publish their expectations and lets producers verify whether new versions satisfy them.

### 21.1. A Contract Can Be Expressed as Tests

Example:

~~~text
Given an OrderConfirmed event v2:
  eventType == OrderConfirmed
  aggregateId is stable order ID
  totalMinor is integer minor units
  tenantId is not empty
  eventId unique per logical event
  event emitted only after source commit
  unknown optional fields tolerated
~~~

Part of this is checked by schemas; another part requires integration tests or business tests.

### 21.2. Do Not Let Every Consumer Dictate Unbounded Schemas

Consumer-driven contracts do not mean each consumer imposes conflicting structures onto the producer. Negotiate an **owned public contract** with a compatibility policy and deprecation windows.

### 21.3. Tools Do Not Replace Process

A team may use Pact, JSON Schema validators, Avro/Protobuf compatibility tools, OpenAPI/AsyncAPI tooling, or custom test suites. Choose tools matching your real protocols and build pipelines; never assume a single tool solves all semantic compatibility.

---

## 22. Java: Event DTOs and Mappings with Clear Boundaries

Java 17 record example representing a decoded and validated event:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public record OrderConfirmedV2(
    String eventId,
    String tenantId,
    String aggregateId,
    long aggregateVersion,
    Instant occurredAt,
    OrderPayload payload
) {
    public OrderConfirmedV2 {
        requireNonBlank(eventId, "eventId");
        requireNonBlank(tenantId, "tenantId");
        requireNonBlank(aggregateId, "aggregateId");
        if (aggregateVersion < 1) {
            throw new IllegalArgumentException(
                "aggregateVersion must be positive"
            );
        }
        Objects.requireNonNull(occurredAt);
        Objects.requireNonNull(payload);
    }

    private static void requireNonBlank(
            String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                field + " must be present"
            );
        }
    }

    public record OrderPayload(
        String orderId,
        String currency,
        long totalMinor,
        String customerRef,
        List<OrderLine> lines
    ) {
        public OrderPayload {
            requireNonBlank(orderId, "orderId");
            requireNonBlank(currency, "currency");
            if (totalMinor < 0) {
                throw new IllegalArgumentException(
                    "totalMinor cannot be negative"
                );
            }
            lines = lines == null
                ? List.of()
                : List.copyOf(lines);
        }
    }

    public record OrderLine(
        String productId,
        long quantity,
        long unitPriceMinor
    ) {
        public OrderLine {
            requireNonBlank(productId, "productId");
            if (quantity <= 0 || unitPriceMinor < 0) {
                throw new IllegalArgumentException(
                    "Invalid order line"
                );
            }
        }
    }
}
~~~

### 22.1. Protecting DTOs Differs from Protecting Storage

Record constructors block certain invalid data inside the JVM; they do not guarantee:

- The JSON decoder chose the right field/format/version.
- The event is not a duplicate.
- `totalMinor` matches the sum of line items.
- `tenantId` is authorized.
- The event actually committed at the source.
- The storage update is atomic.

### 22.2. Do You Always Need Records?

No. You can use classes, Avro-generated types, Protobuf messages, or other types. What matters is **explicit mapping and validation**, not a specific Java syntax.

### 22.3. Avoid Exposing Event DTOs Directly via APIs When Semantics Differ

A public HTTP response `OrderView` may have a different lifecycle, field security, and deprecation cadence from `OrderConfirmedV2`. Reusing the exact same class across every boundary can cause a change in one place to break another.

---

## 23. Java: Separating Transport Mapping from Consumer Projections

Instead of dumping raw events into the database, use a mapper:

~~~java
import java.time.Instant;

public record NotificationProjection(
    String key,
    String tenantId,
    String orderId,
    long sourceVersion,
    long totalMinor,
    String currency,
    String notificationState,
    Instant orderOccurredAt
) {}

public final class NotificationMapper {

    public NotificationProjection map(
            OrderConfirmedV2 event) {
        String key = event.tenantId()
            + ":" + event.aggregateId();

        return new NotificationProjection(
            key,
            event.tenantId(),
            event.payload().orderId(),
            event.aggregateVersion(),
            event.payload().totalMinor(),
            event.payload().currency(),
            "PENDING",
            event.occurredAt()
        );
    }
}
~~~

### 23.1. Do Not Discard `schemaVersion` at the Transport Layer

The DTO above represents data **after** the decoder has identified the event type/version. A production transport envelope must inspect the schema version/subject before mapping into `OrderConfirmedV2`.

### 23.2. Do Not Blindly Trust Storage Key Separators

`tenantId + ":" + orderId` is a short example. If IDs can contain `:`, escaping or canonical encoding is required to prevent collisions. You can use a native composite primary key or length-prefixing suited to the DBMS.

### 23.3. Projection Mappers Must Define "Sufficient Data"

If `OrderConfirmed` only carries `orderId` and lacks fields needed to send a notification, the consumer can query a source API or receive a richer event payload designed for it. However, **do not fetch current mutable data** and assume it represents a snapshot at event time when business rules require historical values.

---

## 24. Java: Applying Events Idempotently and Preventing Backward Overwrites

A repository design can declare operations like:

~~~java
public sealed interface ApplyResult
    permits Applied, Duplicate, Gap, Conflict {
}

public record Applied(long version)
    implements ApplyResult {
}

public record Duplicate(long version)
    implements ApplyResult {
}

public record Gap(
    long expectedNextVersion,
    long receivedVersion
) implements ApplyResult {
}

public record Conflict(String reason)
    implements ApplyResult {
}

public interface OrderProjectionStore {

    ApplyResult applyIfNextVersion(
        String tenantId,
        String orderId,
        long eventVersion,
        String eventId,
        NotificationProjection projection
    );
}
~~~

`applyIfNextVersion()` is an **abstract contract**. A correct implementation requires atomic conditional updates, transactions, or per-key serialized processing according to DBMS capabilities. Java code doing `getCurrentVersion(); if (...) write(...)` across two separate calls **does not guarantee atomicity** under concurrent consumers.

### 24.1. Distinguishing Full Snapshots from Deltas

If events are **full snapshots**, a policy allowing `eventVersion > currentVersion` may make sense in some projections. If events are **deltas**, you must require `expectedNextVersion` or a mechanism to rebuild from the source so intermediate changes are not skipped.

### 24.2. Duplicate Events Are Not Always Duplicate Versions

Two distinct events might share the same `aggregateVersion` if the producer does not enforce uniqueness or emits multiple event types per state transition. The contract must clarify when to key on `(aggregateId, eventId)` versus `aggregateVersion`.

### 24.3. Ordering Must Not Be Applied by Arrival Time

A late version 17 event arriving after version 18 must not overwrite version 18's projection, unless the domain defines explicitly versioned compensating semantics.

---

## 25. Inbox, Idempotency Ledger, and Crash Recovery

Scenario:

~~~text
1. Consumer receives event E.
2. Consumer writes projection.
3. Consumer crashes before broker ACK.
4. Broker redelivers E.
~~~

If the inbox record is written separately after the projection update, a crash between the two steps still risks applying the projection a second time.

### 25.1. Idempotency Contract at the Right Boundary

If the DBMS supports it, use a single local transaction containing:

~~~text
BEGIN
  IF inbox(eventId) exists:
      no-op / return duplicate
  ELSE:
      apply business projection
      insert inbox(eventId, appliedAt)
COMMIT
~~~

If the projection increments an aggregate, atomicity becomes even more critical. If the DBMS lacks transactions across the required items/partitions, design naturally idempotent projections, conditional writes, or recovery workflows.

### 25.2. Inbox Retention

How long should inbox IDs be retained? Long enough to cover any replay/redelivery window permitted by the contract. If the broker retains events for 30 days while inbox TTL is 1 day, a replay a week later can be reprocessed.

### 25.3. Too Many Event IDs

An unbounded inbox grows storage indefinitely. You can use per-aggregate versions/high-watermarks when event ordering and replay semantics permit, but never drop idempotency blindly when gaps or multiple events per version exist.

### 25.4. Poison Messages

If a message persistently violates the schema, retrying indefinitely helps nothing. Use typed errors, dead-lettering or quarantine, alert the producer owner, and provide a replay mechanism after fixing.

---

## 26. Classifying Contract Errors When Consumers Receive Data

A consumer should distinguish:

| Error | Example | Conceptual Action |
|---|---|---|
| Serialization invalid | Malformed JSON | Quarantine/DLQ, no infinite tight retries |
| Unsupported schema version | Consumer v1 encounters v3 | Halt, alert/migrate/adapter |
| Semantic validation | Unsupported currency | Domain rejection/quarantine |
| Unauthorized scope | Tenant mismatch | Security incident, do not write |
| Stale/duplicate | Already applied event | Idempotent no-op |
| Version gap | Received v12, missing v11 | Buffer/replay/rebuild per policy |
| Temporary DB outage | Connection timeout | Bounded retry with backoff |
| Unknown write outcome | DB commit may have succeeded | Read/ledger/conditional retry |
| Downstream throttling | Rate/capacity limit | Backpressure, retry budget |
| Business conflict | Order cancelled before confirm | Workflow/reconciliation |
| Deleted resource | PII deleted, old event replayed | Retention/deletion policy |
| Mixed schema migration | V1 document read by V2 mapper | Compatibility adapter/backfill |

Do not funnel every error into the same retry loop. An unparseable event **does not magically become parseable** after retrying 1,000 times.

---

## 27. Versioning Contracts: Schema Version Differs from Event Version

There are at least three distinct concepts:

1. `schemaVersion`: representation/contract version.
2. `aggregateVersion`: sequence of business changes for one entity per source.
3. `eventId`: identity of one logical event for deduplication.

Example:

~~~json
{
  "eventId": "evt-100",
  "schemaVersion": 3,
  "aggregateId": "ord-9001",
  "aggregateVersion": 27,
  "eventType": "OrderConfirmed"
}
~~~

Never compare `schemaVersion=3` with `aggregateVersion=27` to decide which event is newer.

### 27.1. When Must a New Event Type/Version Be Created?

When the change breaks meaning:

- `amount` changes unit.
- `OrderConfirmed` is emitted before commit instead of after commit.
- `customerId` changes uniqueness scope.
- `status=PAID` changes meaning from captured to authorized.
- A snapshot event turns into a delta without compatible metadata.
- Values retain the same name yet cannot be interpreted correctly by old consumers.

In these cases, consider a new version with an adapter or dual-publish rather than silently reusing the existing contract.

### 27.2. Do Not Publish Everything onto One Shared Topic Without Governance

Putting multiple event types/versions on one topic can be valid, provided routing metadata, schema subjects, partitioning, auth, and consumer deserialization are clear. Never mix untyped messages and force consumers to guess the structure.

---

## 28. Schema Registry, Catalog, and Compatibility Checks

A **schema registry** can manage:

- Schema definitions.
- Subject/event names.
- Version history.
- Compatibility mode.
- References/imports.
- IDs or fingerprints for encoders/decoders to resolve schemas.

A **data catalog** can additionally store:

- Data owner.
- Business meanings and field descriptions.
- Consumer dependencies.
- SLA/SLO/freshness.
- PII classification.
- Retention and lineage.
- Contact/on-call info.
- Deprecation status.

### 28.1. A Registry Does Not Replace Producer Validation

A producer can register a valid schema yet publish a bad payload due to a mapper bug if the runtime does not validate/serialize against the registered schema.

### 28.2. Schema Checks Do Not Replace Semantic Checks

A registry may permit widening `totalMinor` from int32 to int64 under codec compatibility rules, yet it has no idea that the "after-tax" meaning changed.

### 28.3. Transitive Policies Require Looking at History

If consumers occasionally replay data from two years ago, checking v10 solely against v9 can miss that v10 fails to read v1. Transitive checks or legacy adapters aligned with the replay horizon are needed.

### 28.4. Avoid Hard Runtime Dependency on Registry Availability for Every Message When Unnecessary

Some serialization frameworks cache schema IDs/definitions or bundle generated code. Design failure behavior for temporary registry outages; avoid letting a control-plane outage trigger a broad data-plane outage.

---

## 29. Evolving Contracts with Expand–Migrate–Contract

One way to roll out renaming `amount` → `totalMinor`:

### Phase 1 — Expand

The producer can emit both old and new fields:

~~~json
{
  "amount": 450000,
  "totalMinor": 450000,
  "currency": "VND"
}
~~~

Condition: the semantics of both fields must be compatible or clearly documented; never put the same number if their actual units differ.

New consumers must read the new field while keeping fallback handling for old events. Avoid conflicting logic if the two fields carry differing values.

### Phase 2 — Migrate

- Find consumers still reading the old field.
- Update and deploy consumers.
- Backfill historical data if needed.
- Run contract tests and production-safe metrics.
- Compare old vs. new read model results.
- Watch DLQs and schema errors.

### Phase 3 — Contract

Once evidence confirms no consumers/readers still need the old field and the replay horizon is covered, the producer can stop emitting the old field in an appropriate version.

### 29.1. Why Not Remove the Old Field Immediately After Deploying the New Consumer?

Because there may still be:

- Old consumer instances still mid-rollout.
- A weekly batch job.
- DLQ/replay payloads using the old format.
- Mobile/offline clients.
- An external partner outside your deploy schedule.
- Backups/restores that need to parse historical data.

### 29.2. Deprecation Needs Dates and Evidence

A contract should record:

~~~text
Field: amount
Status: deprecated
Replacement: totalMinor
Deprecated since: schema v2
Earliest removal: after confirmed consumer migration
Owner: order-service
Migration guide: OrderConfirmed v1 -> v2
~~~

Concrete timelines should be agreed upon from operational reality rather than applying a one-size-fits-all interval everywhere.

---

## 30. Dual-Read, Dual-Write, and Shadow Projections

When changing a storage key or database:

~~~text
Old: OrdersByTenant
New: OrdersByOrderId
~~~

You cannot simply rename a collection and expect every consumer to switch instantly.

### 30.1. Dual-Read

Readers try the new model first and fall back to the old model if needed. You must distinguish:

- Not found because backfill has not reached it yet.
- Not found due to access permissions.
- Not found due to deletion.
- Not found due to stale replica/index.

Careless fallback can resurrect deleted data or return stale results.

### 30.2. Dual-Write

The application writes to both old and new stores during migration. Risks include:

~~~text
Old write committed.
New write failed.
Client timeout.
Retry duplicates one side.
~~~

Stable IDs, versions, reconciliation, and a cutover policy are essential. Two independent writes **do not automatically form an atomic transaction**.

### 30.3. Shadow Projection

You can build the new projection via CDC/outbox without serving read traffic yet:

~~~text
Source events -> old projection (serving)
              -> new projection (shadow)
~~~

Then compare:

- Counts and record-level values.
- Query results.
- Error rates.
- Gaps/version watermarks.
- Storage/index costs.
- Latency.
- Business invariants.

### 30.4. Cutover

Switch the read path only when:

- Backfill is complete across the required scope.
- CDC has caught up to the checkpoint.
- Critical queries conform to the contract.
- Major schema errors are gone.
- Rollback/read fallback has been designed.
- Retention/TTL/delete behaviors are verified.

Matching record counts in a shadow projection do not prove every field value or deletion right is accurate.

---

## 31. Historical Data Backfill and the Concept of "Point-in-Time Truth"

Suppose the producer adds `shippingCountryCode` to event v2. Analytics must process 2 years of historical orders.

There are three distinct options:

1. **Derive from historical snapshots** if the source retained data recorded at Order time.
2. **Use the current profile** to fill gaps (which can distort history if customers changed addresses).
3. **Mark as unknown** when accurate evidence is unavailable.

Never backfill using current profiles and claim it represents the shipping country at the time of purchase.

### 31.1. Backfill Is a Distinct Workload

Scanning entire NoSQL tables, building indexes, and replaying millions of events can cause:

- Increased capacity/IOPS consumption.
- Heavy compaction.
- CDC lag.
- Retry amplification.
- Throttling or checkout degradation.
- Repeated side effects if consumers lack a safe replay mode.

Limit concurrency/batch size, enforce checkpoints/idempotency, and monitor p99 latency.

### 31.2. Replay Must Distinguish Side Effects

Replaying `OrderConfirmed` to rebuild Analytics **must not resend confirmation emails or charge payments again**. Consumers need explicit behavior or idempotency separating state reconstruction from user-facing effects.

### 31.3. The Idempotency Horizon Must Be Long Enough

If old events are replayed after 6 months while inbox records expire after 7 days, a notification consumer could resend emails. Contracts must define replay policies or protect at the domain layer.

---

## 32. Security and Privacy in Data Contracts

A schema-valid field may still be prohibited from emission to specific consumers.

### 32.1. Data Classification

| Category | Example | Policy to Define |
|---|---|---|
| Public metadata | Event type, schema version | Normal visibility |
| Tenant-scoped | Tenant ID, order reference | Tenant authorization |
| Personal data | Email, phone, address | Minimization, encryption, retention |
| Sensitive business | Contract price, risk score | ACL, audit |
| Secrets | API keys, tokens, passwords | Never emit in events |
| Derived fields | Hashed identifiers, analytics cohorts | Evaluate re-identification risk |

### 32.2. Data Minimization

Notification needs `customerRef`, not necessarily full billing addresses. Analytics may need order totals and regional aggregates without names or phone numbers.

Exposing fewer fields reduces coupling and attack surface.

### 32.3. PII Deletion and Replay

If a user requests data deletion under applicable policies, deleting only the source document may be insufficient:

- Old events remain in brokers or archives.
- Read models hold copies.
- Search indexes hold documents.
- Backups/restores retain old data.
- Offline consumers might replay and recreate PII.

Contracts must describe deletion propagation, retention, and applicable legal constraints. No single deletion mechanism fits every system.

### 32.4. Tenant ID Does Not Replace Authentication

An event carrying `"tenantId":"tenant-7"` does not prove the producer is authorized to emit data for that tenant. Broker ACLs, producer identity, consumer permissions, and input validation remain essential.

### 32.5. Do Not Log Raw Payloads Containing PII

Schema validation errors can log event ID, field path, schema version, and error type instead of dumping entire payloads containing personal data.

---

## 33. SLOs and Data Quality: Operational Contracts

A solid data contract should state latency and completeness expectations.

Example:

~~~yaml
contract:
  eventType: OrderConfirmed
  producer: order-service
  ownerTeam: order-platform
  schemaVersion: 2
  delivery:
    expectedMode: at-least-once
    orderingScope: per-order-when-source-guaranteed
    duplicateKey: eventId
  freshness:
    notificationTarget: "business-defined latency SLO"
    analyticsTarget: "business-defined watermark SLO"
  retention:
    source: "defined by source policy"
    eventReplay: "defined by broker policy"
    idempotencyLedger: "covers agreed replay horizon"
  privacy:
    tenantScoped: true
    piiFields: []
  changeManagement:
    compatibility: "producer-consumer matrix"
    deprecationRequiresConsumerEvidence: true
~~~

This is an illustrative **contract manifest**, not a configuration file natively understood by a broker or registry.

### 33.1. Metrics to Measure

- Schema decode failure rate.
- Unknown enum/version count.
- Invalid semantic payload count.
- Events with missing required identifiers.
- Duplicate event rate.
- Consumer lag / time-to-project.
- DLQ volume and age.
- Replay success/failure.
- Source/projection mismatch count.
- Event time → published time lag.
- Published time → applied time lag.
- Per-tenant failure rate.
- Sensitive field leakage alerts.
- Field deprecation usage.

### 33.2. Why Measure Completeness?

A consumer might process readable messages rapidly while dropping 2% with schema errors into a DLQ. Successful-message p99 latency looks great, while revenue reports fall short.

Measure **completed / expected / invalid / pending / dropped** across the logical event scope, not merely consumer throughput.

---

## 34. Data Lineage: Who Depends on Which Field?

A simple lineage view:

~~~text
Order Service
  source Orders.totalMinor
      |
      +-> OrderConfirmed.payload.totalMinor
                |
                +-> Analytics.dailyRevenue
                |
                +-> MerchantDashboard.totalRevenue
                |
                +-> FinanceExport.totalMinor
~~~

If you want to change `totalMinor` from pre-discount to post-discount, lineage reveals which consumers must be reviewed.

### 34.1. Field-Level Dependencies

Finding "services subscribed to the topic" is not enough: one consumer may subscribe yet only read `orderId`, while another uses `totalMinor` for financial settlement.

Know **which fields are read and which invariants they serve**, through code search, declarations, tests, data catalogs, or runtime metadata.

### 34.2. Do Not Over-Rely on Runtime Metrics

A monthly job might not touch a field during a one-week observation window; "zero observed access" is not proof that removing a field is safe.

### 34.3. Ownership and Escalation

When a breaking contract change affects an unowned consumer, you need a decision process: transfer ownership, issue a sunset notice, or maintain an adapter. Never arbitrarily drop a field simply because nobody answered.

---

## 35. Contract Testing in CI/CD

A minimal pipeline might include:

~~~mermaid
flowchart TD
    A["Producer changes schema/mapper"] --> B["Structural schema validation"]
    B --> C["Compatibility check with historical versions"]
    C --> D["Consumer contract tests"]
    D --> E["Semantic invariant tests"]
    E --> F["Integration test with NoSQL projection"]
    F --> G["Replay/duplicate/out-of-order tests"]
    G --> H["Security/PII checks"]
    H --> I["Canary + metrics"]
    I --> J["Gradual rollout"]
~~~

### 35.1. Structural Tests

- Required fields present.
- Correct types and nullability.
- Serialization/deserialization round-trip.
- Codec/schema ID/version recognized properly.
- Unknown optional fields handled per policy.
- Old/new producer fixture compatibility.

### 35.2. Semantic Tests

- Currency/units/rounding.
- Domain state transitions.
- Totals and line totals.
- Timezone/event time.
- Identity uniqueness scope.
- Tenant isolation.
- Delete semantics.

### 35.3. Delivery Tests

- Duplicate E1.
- Retry after DB timeout.
- Event v12 arriving before v11.
- Consumer crash after DB commit before broker ACK.
- Old schema version appearing post-rollout.
- Changelog gap / retention expiration.
- Rebuilding projection from snapshot + stream.

### 35.4. Storage Tests

- Queries following designed keys/indexes.
- Conditional writes/idempotency.
- TTL/retention.
- Stale secondary/GSI behavior.
- Backfill and mixed-schema document rollout.
- Performance under representative load.

### 35.5. Do Not Test with Unauthorized Real Data

If realistic data is needed to catch schema anomalies, use anonymized/authorized datasets under retention and access controls. Never copy production PII directly into repos or tests.

---

## 36. Java/JUnit 5: Simple Semantic Contract Tests

The snippet below illustrates **unit tests** for the mapper and DTO introduced earlier:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

public final class OrderContractTest {

    private OrderConfirmedV2 validEvent() {
        return new OrderConfirmedV2(
            "evt-1001",
            "tenant-7",
            "ord-9001",
            18L,
            Instant.parse("2026-11-14T09:30:00Z"),
            new OrderConfirmedV2.OrderPayload(
                "ord-9001",
                "VND",
                450000L,
                "cus-42",
                List.of(
                    new OrderConfirmedV2.OrderLine(
                        "prd-10", 2L, 225000L
                    )
                )
            )
        );
    }

    @Test
    void mapsIntoConsumerOwnedProjection() {
        NotificationProjection result =
            new NotificationMapper().map(validEvent());

        assertEquals(
            "tenant-7:ord-9001", result.key()
        );
        assertEquals(
            450000L, result.totalMinor()
        );
        assertEquals(
            18L, result.sourceVersion()
        );
        assertEquals(
            "PENDING", result.notificationState()
        );
    }

    @Test
    void rejectsMissingTenant() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderConfirmedV2(
                "evt-1001",
                "",
                "ord-9001",
                18L,
                Instant.now(),
                validEvent().payload()
            )
        );
    }

    @Test
    void rejectsNegativeTotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderConfirmedV2.OrderPayload(
                "ord-9001",
                "VND",
                -1L,
                "cus-42",
                List.of()
            )
        );
    }

    @Test
    void requiresPositiveAggregateVersion() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderConfirmedV2(
                "evt-1001",
                "tenant-7",
                "ord-9001",
                0L,
                Instant.now(),
                validEvent().payload()
            )
        );
    }
}
~~~

### 36.1. JSON Deserialization Not Tested Yet

Constructor unit tests do not test parsers with `schemaVersion`, unknown fields, or a schema registry. Add fixture-based serialization tests for your active codec.

### 36.2. Duplicates and DB Atomicity Not Tested Yet

A correct `NotificationMapper` does not prove `OrderProjectionStore` performs atomic conditional updates. Integration tests against a real DB or faithful simulator are needed.

### 36.3. Line Item Sums Not Checked Yet

Extension exercise: compute line-item sums with overflow-safe arithmetic and validate against business rules for taxes/fees/discounts. Do not assume every `OrderConfirmed` carries full line items if the contract permits abbreviated payloads.

---

## 37. Contract Test Matrix Across Multiple Producer and Consumer Versions

| ID | Producer | Consumer | Storage | Expected |
|---|---|---|---|---|
| V01 | V1 | V1 | Old projection | Baseline succeeds |
| V02 | V2 adds optional | V1 tolerant | Old projection | Forward-compatible when semantics hold |
| V03 | V1 | V2 with default | New projection | Backward-compatible when mapping is valid |
| V04 | V2 breaking rename | V1 | Old projection | Contract violation detected |
| V05 | V2 changes unit | V1 | Old projection | Semantic failure despite successful parse |
| V06 | V1 historical replay | V3 | New projection | Legacy adapter/backfill |
| V07 | V2 new enum | V1 exhaustive parser | Old projection | Alert, do not silently drop |
| V08 | V2 `null` | V1 rejects null | Old projection | Typed schema violation |
| V09 | V2 duplicate event | V2 | New projection | Idempotent result |
| V10 | V2 out of order | V2 | New projection | Does not regress sourceVersion |
| V11 | V2 concurrent consumer workers | V2 | New projection | Atomic version guard |
| V12 | V2 event publish timeout | V2 | New projection | Retry with same eventId |
| V13 | V2 DB commit/ACK lost | V2 | New projection | Outcome reconciliation |
| V14 | V2 CDC snapshot + stream | V2 | New projection | No gaps/duplicate effects |
| V15 | V2 tombstone/delete | V1/V2 | Old/new stores | Does not resurrect PII |
| V16 | V2 new PK | V1 consumer | Dual-read | Correct migration/lookup |
| V17 | V2 shadow projection | V2 | New storage | Compare results/watermarks |
| V18 | V2 partial failure | V2 | Stale GSI | Verify via authoritative store |
| V19 | V2 with PII field | Unauthorized consumer | Any | No PII leakage |
| V20 | V2 replay after TTL | V2 | Expired inbox | No duplicate side effects |
| V21 | V2 gap in versions | V2 | New projection | Gap handling/rebuild |
| V22 | V2 multiple tenants | V2 | Shared storage | Correct isolation/uniqueness |
| V23 | V2 event time drift | V2 | Time-bucket store | Correct bucket/window semantics |
| V24 | V2 producer rollback | V3 consumer | Mixed data | Supports older version |
| V25 | V2 broker DLQ replay | V2 | New projection | Correct failure classification |
| V26 | V2 large payload | V2 | New projection | Size limits/backpressure |
| V27 | V2 deprecated field | Legacy consumer | Old/new | Field not removed prematurely |
| V28 | V2 missing index | V2 | New storage | Plan/performance regression detected |

Expected outcomes depend on concrete policy. For example, V02 only passes if **the consumer is genuinely tolerant and the new field does not alter existing field meanings**.

---

## 38. Walkthrough of a Real Change: `customerId` → `customerRef`

### 38.1. Problem

Previously the producer emitted raw `customerId` consumed by three services. Now the producer wants to replace it with `customerRef` to decouple domain identity from database keys.

### 38.2. Design Steps

1. Clarify what the old `customerId` meant: tenant-scoped or global?
2. Determine whether the new `customerRef` has a one-to-one mapping.
3. Check which consumers rely on the old format.
4. Add the new field under an explicit contract.
5. Keep the old field during the overlap phase if allowed.
6. Deploy consumer mappers reading `customerRef` with historical fallback.
7. Build backfill/lookup mappings if needed.
8. Verify PII/permissions for the new reference.
9. Observe field usage across a sufficiently long window.
10. Deprecate/remove with versioning and a migration guide.

### 38.3. If the ID Is Part of a Shard Key

This is not merely an event schema rename. If a DynamoDB PK or Cassandra partition key is derived from `customerId`, switching to `customerRef` can break existing queries. A dedicated **storage migration** strategy is required.

### 38.4. If Consumers Store Historical Snapshots

A finalized Order may reference the customer identity at purchase time. Backfilling all history with a currently merged customer ID could alter audit meaning. The contract must state the historical identity policy.

---

## 39. Handling Production Schema Incidents: Runbook

### Step 1 — Identify the Error Category

- Deserialization failure?
- Unknown schema version?
- Semantically invalid data?
- Storage key/index mismatch?
- Version gap?
- CDC/replication lag?
- Idempotency duplicate?
- Security/PII issue?

### Step 2 — Preserve Evidence

Record:

~~~text
eventId
eventType
schemaVersion
producer build/version
consumer build/version
tenant scope (redacted when needed)
storage projection version
broker topic/partition/offset or equivalent
error class and field path
correlation ID
retry count
~~~

Do not dump raw sensitive payloads just for convenience during investigation.

### Step 3 — Stop Amplification

If the error is a permanent schema mismatch, halt infinite tight retries. Quarantine/DLQ with bounds, alert on-call, and separate it from transient transport errors.

### Step 4 — Prevent Bad Data from Spreading

You may pause the producer rollout, toggle a feature flag, or deploy an adapter where permitted. Never delete broker messages arbitrarily just to make dashboards look green.

### Step 5 — Select the Source of Truth

Compare the authoritative source order record and emitted events by version/commit point. An eventual read model or search index may be stale; never rely on it alone to claim the producer failed to emit an event.

### Step 6 — Decide on Recovery

- Consumer upgrade.
- Schema-compatible adapter.
- Producer rollback if still compatible with already-emitted data.
- Reprocess DLQ using the same event IDs.
- Backfill missing projection records.
- Reconcile business side effects.
- Correct historical semantic mappings.

### Step 7 — Verify the Outcome

- Decode errors drop.
- DLQ backlog drains.
- Projection watermarks catch up.
- Record counts/aggregates reconcile.
- No duplicate side effects occurred.
- Tenant isolation and PII policies remain intact.

### Step 8 — Postmortem

Distinguish the root cause:

~~~text
Structural incompatibility
Semantic contract change
Storage key migration
Delivery/idempotency failure
Out-of-order event handling
Data-quality defect
Governance/deprecation miss
~~~

A postmortem stating only "the JSON changed" is insufficient to prevent recurrence.

---

## 40. Common Misconceptions

| Misconception | More Accurate Reality |
|---|---|
| "NoSQL is schemaless, so no contract is needed." | Consumers and queries still depend on structure and semantics |
| "Having JSON Schema is enough." | You also need domain rules, ordering, delivery, storage, and privacy |
| "If the producer deploy is green, consumers will be green." | Producer unit tests know nothing about all consumers |
| "Adding an optional field is always safe." | Strict parsers and semantic dependencies can still break |
| "Full schema compatibility means zero data loss." | Logic, units, and business invariants can still shift |
| "Missing fields and null mean the same thing." | Patch vs. snapshot contracts treat them differently |
| "Using double for money is more convenient." | Precision, rounding, and units require a strict contract |
| "Every timestamp gives true ordering." | Clock skew and timestamp semantics differ |
| "Event ID and aggregate version are the same." | Identity and ordering are two distinct concepts |
| "Kafka orders all events globally." | Ordering scope depends on partition, producer, and protocol |
| "Broker ACK from consumer means NoSQL committed." | Each system has its own transaction boundary |
| "Retrying an event won't create duplicates." | Handlers must be idempotent |
| "An outbox guarantees consumers receive events once." | Relays and consumers can still experience redelivery |
| "Raw CDC documents make stable domain events." | Storage schema evolution breaks downstream coupling |
| "DynamoDB has no schema, so validation is unnecessary." | Attribute, key, and index types remain a contract |
| "MongoDB validators guarantee business correctness." | Validators only cover declared rules |
| "Cassandra upserts make counter retries idempotent." | Counter and timestamp semantics require separate handling |
| "Item missing from GSI means source didn't commit." | GSIs are eventually consistent |
| "Changing a primary key is just a rename." | It usually requires full migration and reindexing |
| "The schema registry knows every consumer." | Field semantics and dependencies need catalogs and tests |
| "Drop a field after a week with no observed traffic." | Periodic batch, offline, or replay consumers may exist |
| "Backfilling with current profiles gives historical truth." | Current values often differ from the past |
| "Matching shadow counts makes cutover safe." | Values, versions, and invariants must also be verified |
| "Lowering TTL only saves storage costs." | It can break retries, deduplication, and replays |
| "Deleting PII from source removes it everywhere." | Events, backups, and indexes may retain copies |
| "Rolling back the producer is always simple." | Consumers may have already processed v2 and migrated storage |
| "Unparseable messages should be retried continuously." | Permanent schema errors belong in quarantine |
| "Contract tests replace performance tests." | Queries, indexes, and capacity are separate constraints |

---

## 41. Exercise 1: Classify Breaking Changes

Given `OrderConfirmedV1`:

~~~json
{
  "orderId": "ord-1",
  "amount": 100000,
  "currency": "VND",
  "status": "CONFIRMED"
}
~~~

Evaluate these changes:

1. Add optional `promotionCode`.
2. Remove `amount` and add `totalMinor`.
3. Keep `amount` but switch from VND to USD cents.
4. Add enum `PARTIALLY_CONFIRMED`.
5. Change `orderId` from string to object.
6. Add `schemaVersion`.
7. Change `CONFIRMED` from "committed" to "processing".
8. Change `customerId` to a new reference with a different format.
9. Change timestamp from epoch milliseconds to RFC 3339 string.
10. Reduce idempotency ledger TTL from 30 days to 24 hours.

For each change, document: **structural or semantic**, backward/forward risks, what consumer migration is required, and which test catches it.

---

## 42. Exercise 2: Design a Contract for `InventoryReserved`

A multi-tenant inventory system has:

~~~text
Resource: sku-42
Tenant: tenant-7
Available: 5
Consumers: Checkout, Billing, Analytics
~~~

Design a contract covering:

- Event envelope.
- `reservationId`, `requestId`, `skuId`, `tenantId`.
- Quantity and unit of measure.
- When the event is emitted relative to transaction commit.
- Idempotency key.
- Per-resource ordering/version.
- `expiresAt` and TTL semantics.
- Duplicate event handling.
- Competing confirm/expire handling.
- Business invariant `confirmed + held <= capacity` per the model.
- NoSQL read model and partition key.
- PII/access controls.
- Replay/retention SLO.

Explain why even if events converge across every read model, a double-confirmed reservation remains a failure.

---

## 43. Exercise 3: Build a Version-Aware Consumer

A consumer receives in sequence:

~~~text
E12: Order version 12, status=REFUNDED
E10: Order version 10, status=CREATED
E11: Order version 11, status=PAID
E12: Redelivery of E12
~~~

1. If events are **full snapshots**, how might the policy update the projection?
2. If events are **deltas depending on prior versions**, how must this be handled?
3. What are `eventId` and `aggregateVersion` each used for?
4. Why does using arrival time make state go backward?
5. If v11 never arrives, where must recovery pull from?
6. If the DB times out while applying v12, how is the unknown outcome handled?
7. Write an atomic `applyIfNextVersion()` for a DBMS of your choice.

---

## 44. Exercise 4: Design a Dual-Schema Migration

Suppose Analytics needs to switch `amount` → `totalMinor` and add currency precision.

Create a plan:

~~~text
Expand:
  producer dual-populate
  consumer reads both

Migrate:
  deploy consumers
  backfill old data
  reconcile aggregates

Contract:
  remove old field after evidence
~~~

Requirements:

- List of consumers and owners.
- Backward/forward compatibility matrix.
- Historical data parsing.
- Semantic unit tests.
- Outbox/replay policy.
- DLQ recovery.
- Shadow projection checks.
- Deprecation window.
- Rollback strategy if one consumer has not upgraded yet.

---

## 45. Exercise 5: Is Schema-on-Read NoSQL Really Effortlessly Flexible?

A MongoDB collection holds three generations of data:

~~~json
{
  "_id": "old-1",
  "amount": 100000
}
~~~

~~~json
{
  "_id": "mid-2",
  "amount": 200000,
  "currency": "VND"
}
~~~

~~~json
{
  "_id": "new-3",
  "totalMinor": 300000,
  "currency": "VND",
  "schemaVersion": 3
}
~~~

Design a **reader adapter**:

1. Reads all three versions accurately.
2. Does not guess a default currency without justification.
3. Never mixes units.
4. Returns a typed error if a record cannot be interpreted.
5. Provides a migration/backfill path.
6. Does not silently rewrite every record during read operations.
7. Emits metrics counting records per version.

---

## 46. Exercise 6: Producer–Consumer Contract Tests in Java

Building on `OrderConfirmedV2` and `NotificationProjection`:

1. Write v1 and v2 JSON fixtures.
2. Write a decoder dispatching on `schemaVersion`.
3. Write a v1→v2 mapper with justified defaults.
4. Test unknown optional fields.
5. Test missing required fields.
6. Test `totalMinor < 0`.
7. Test unsupported enum values.
8. Test duplicate `eventId`.
9. Test version gaps and stale events.
10. Test consumer restart after DB commit before broker ACK.
11. Test mapper isolation with another tenant's data.
12. Test that historical replay does not send notifications a second time.

Do not trigger real payment/email side effects in mapper unit tests; use controlled fakes/fixtures or a dedicated integration harness.

---

## 47. Exercise 7: Building a Read Model via CDC

A data source has 10 million Orders, and a new query table is needed keyed by `(tenantId, createdAt)`.

Requirements:

- Choose a snapshot watermark/checkpoint.
- Backfill in load-limited batches.
- Ingest CDC changes concurrently.
- Handle duplicates, gaps, and out-of-order events.
- Prevent older snapshots from overwriting newer deltas.
- Create indexes matching the access pattern.
- Maintain tenant isolation.
- Compare shadow query results.
- Define a cutover gate.
- Support rollback and replay on data mismatch.

Explain why simply checking "10 million records copied" does not prove the projection is complete or up to date.

---

## 48. Exercise 8: Incident Caused by Premature Field Removal

A producer removes `customerId` from v3 events. After rollout:

~~~text
New Notification consumer: OK.
New Analytics consumer: OK.
Legacy weekly export: fails every Sunday.
DLQ grows.
Some events were ACKed yet never saved to the export DB.
~~~

Design a runbook:

1. Identify which contract was violated.
2. Locate affected events using IDs/offsets.
3. Why is "2 consumers OK" insufficient evidence?
4. Does rolling back the producer help once v3 events exist?
5. How do you safely build an adapter or dual field?
6. How do you replay into the export DB without creating duplicates?
7. Reconcile records that were ACKed without being persisted.
8. What contract test should be added to CI?
9. How should the catalog/ownership records be updated?
10. What are the incident closure criteria?

---

## 49. Checklist for Designing a NoSQL Data Contract

Before publishing a contract:

- [ ] Producer owner, consumer owners, and storage owners are identified.
- [ ] Event/API type, version, and schema ID are explicit.
- [ ] Required/optional/null/absent/default semantics are defined.
- [ ] Currency, units of measure, timezone, precision, and rounding are documented.
- [ ] `eventId`, business request ID, and aggregate ID are not conflated.
- [ ] Events are emitted only at valid points relative to source commit.
- [ ] Policies cover duplicates, ordering, retries, timeouts, and unknown outcomes.
- [ ] Consumer mappings do not blindly persist raw payloads.
- [ ] Storage partition/shard keys, indexes, and query contracts are documented.
- [ ] TTL, replay horizon, idempotency retention, and delete semantics align.
- [ ] Read consistency and projection freshness have defined SLAs/SLOs.
- [ ] Backward/forward/transitive compatibility is verified via tools and semantic tests.
- [ ] Unknown enums/fields/versions are handled transparently.
- [ ] Consumer-driven tests cover actual dependencies.
- [ ] Producer/consumer/schema registry/catalog have clear ownership workflows.
- [ ] Rollout supports mixed-version traffic and legacy replay.
- [ ] Field renames/removals follow expand–migrate–contract.
- [ ] Backfill/CDC snapshots include checkpoints, idempotency, and gap detection.
- [ ] Shadow projections are reconciled prior to cutover.
- [ ] PII, auth, retention, region residency, and deletion propagation comply with policy.
- [ ] DLQ, poison messages, and recovery runbooks exist.
- [ ] Monitoring tracks schema errors, semantic anomalies, lag, and completeness.
- [ ] Performance tests verify index/query plans under realistic load.
- [ ] Side effects (email/payment) cannot be replayed unintentionally.
- [ ] Breaking changes include deprecation guides and evidence of consumer migration.

---

## 50. Summary

**A data contract does not end at the JSON boundary or the schema registry.** It connects **business intent**, **producers**, **consumers**, and **storage/query paths**, even when each service uses a different NoSQL model.

Key principles:

1. **Separate structure, semantics, delivery, and storage.** A parseable message can still carry wrong amounts, wrong permissions, or land in the wrong partition.
2. **Producers and consumers share responsibility**, but every contract needs explicit owners and policies.
3. **Versioning must be tested bidirectionally**: new consumers reading old data and old consumers reading new data, including historical replays.
4. **Null, missing, defaults, enums, and units of measure** cause silent errors if you only check data types.
5. **Event schemas should not mirror raw storage schemas.** Consumers should own projections and keys/indexes/TTLs built for their own queries.
6. **Retries, duplicates, and ordering are part of the contract.** Outbox/CDC help delivery, yet do not automatically guarantee exactly-once business side effects.
7. **Changing storage keys/indexes/TTLs requires migration**, not merely editing serialization fields.
8. **Expand–migrate–contract** enables parallel versions and evidence-based retirement of old fields.
9. **Contract tests must cover semantics, idempotency, replay, privacy, and performance**, not merely valid JSON Schema.
10. **A migration is complete only when data is reconciled, reads work accurately via the new path, and recovery paths hold** across designed failure modes.

**Key takeaway: "A reliable data contract ensures producers know what they promise, consumers know what they are allowed to assume, and storage systems know which keys, versions, data, and invariants to protect—even when all three are deployed at different times."**
