# Serialization, Schemas, and Data Format Evolution Over Time

An order service keeps orders as in-memory objects. When writing them to disk, sending them over HTTP, or publishing events to a queue, those objects must turn into a **storable and transmittable representation**. Months later, the team adds sales-channel information. The new service understands that field, yet older applications are still running, old messages still sit in queues, and historical data must be read back. How does everything keep working?

The answer involves three distinct yet tightly coupled concepts: **serialization**, **schemas**, and **schema evolution**. Serialization converts structured data into a byte sequence or text; a schema defines what data is accepted and how to interpret it; schema evolution allows structure to change over time without breaking existing consumers.

This is a lesson in the **Data Models** chapter of Computer Science Fundamentals. It connects **information representation**, validation logic, processing algorithms, data structures, and complexity to how data flows through operating systems, networks, databases, and real systems.

## Learning Objectives

After this lesson, you can:

1. Distinguish **in-memory objects**, **data values**, **on-the-wire representations**, and **business meaning**.
2. Explain the steps **serialize → encode → store/transmit → decode → deserialize → validate** and the limits of each step.
3. Read a JSON Schema, understanding required/optional fields, data types, constraints, and unknown-field rules.
4. Distinguish **backward compatibility**, **forward compatibility**, and **full compatibility** when producers and consumers differ in version.
5. Assess the impact of **adding, removing, renaming, changing types** of fields, and changing field semantics.
6. Design safe changes using the **expand → migrate → contract** process, combined with contract tests and rollout plans.
7. Recognize risks when using JSON, CSV, Protocol Buffers, Avro, databases, and event queues.
8. Write Python examples reading/writing JSON with data validation, optional-field handling, and separating representation errors from business errors.

## 1. Data in Memory Differs from Data Sent Over the Wire

Inside a program, an order can be represented by an object holding order ID, amount, currency, and occurrence timestamp:

~~~python
order = {
    "order_id": "DH-101",
    "amount_minor": 125_000,
    "currency": "VND",
    "occurred_at": "2026-11-29T08:30:00Z",
}
~~~

`order` is a **Python program data structure**. That structure holds references, string objects, and integers managed according to the Python runtime. A Java program or a file processor cannot directly interpret this internal memory layout.

To exchange data, we choose a **common format**: JSON, CSV, Protocol Buffers, Avro, or another format. For instance, after converting to JSON, the representation may look like:

~~~json
{
  "order_id": "DH-101",
  "amount_minor": 125000,
  "currency": "VND",
  "occurred_at": "2026-11-29T08:30:00Z"
}
~~~

Each field carries a specific meaning:

| Field | Data Type in Example | Meaning |
| --- | --- | --- |
| `order_id` | String | Stable identifier of the order |
| `amount_minor` | Integer | Amount in **the agreed minor unit**; for VND in the example, 1 VND |
| `currency` | String | Currency code; here only `VND` is accepted |
| `occurred_at` | Timestamp string | When the event occurred, with explicit timezone |

**Key point:** JSON stores the number `125000`, yet **does not inherently know** whether that means 125,000 VND, 125,000 cents, or an item count. Meaning comes from **the data contract** and schema, not just from braces and numeric syntax.

## 2. How Do Serialization and Deserialization Work?

**Serialization** is the process of converting a value or data structure into a representation that can be written or transmitted. **Deserialization** reconstructs a data structure from that representation.

In real systems, additional steps take place:

~~~mermaid
flowchart LR
    A["Value in memory"] --> B["Serialize to format"]
    B --> C["Encode to bytes"]
    C --> D["File / network / queue"]
    D --> E["Decode bytes"]
    E --> F["Parse and deserialize"]
    F --> G["Validate schema and business rules"]
    G --> H["Object used in program"]
~~~

Example with JSON:

~~~python
import json

order = {"order_id": "DH-101", "amount_minor": 125_000}

json_text = json.dumps(order, ensure_ascii=False)
payload_bytes = json_text.encode("utf-8")

received_text = payload_bytes.decode("utf-8")
received_value = json.loads(received_text)

assert received_value == order
~~~

Distinguish:

- `json.dumps`: produces a **JSON string** from a Python value.
- `.encode("utf-8")`: encodes a character string into **bytes**.
- `.decode("utf-8")`: turns bytes back into a character string.
- `json.loads`: parses JSON text into Python values.

For JSON exchanged across open systems, **UTF-8** is the encoding mandated by current standards. Decoding bytes with the wrong character encoding can raise errors or corrupt Vietnamese characters.

### 2.1. Successful Parsing Does Not Equal Valid Data

Consider:

~~~json
{"order_id": "DH-101", "amount_minor": -500, "currency": "VND"}
~~~

This is **syntactically valid JSON**. Yet if application rules require non-negative amounts and an occurrence timestamp, the record is **invalid by schema/business rules**.

Similarly:

~~~json
{"order_id": 101, "amount_minor": "125000", "currency": "VND"}
~~~

A JSON parser still reads it, yet the types of `order_id` and `amount_minor` violate the example contract. **Successful deserialization does not mean the data can be trusted.**

### 2.2. A "Round-Trip" Does Not Necessarily Produce Identical Bytes

The following two JSON strings can represent **the exact same object value**:

~~~json
{"a":1,"b":2}
~~~

~~~json
{
  "b": 2,
  "a": 1
}
~~~

Key order and whitespace differ, yet the object's meaning under the standard JSON model remains equivalent. Hence:

- **Semantic round-trip:** reading and writing back preserves required values and meaning.
- **Byte-for-byte round-trip:** whether output has the exact same bytes as input.

These two requirements are **different**. If digital signatures, content hashing, or stable cache keys are needed, define an appropriate **canonicalization** rule rather than calling an arbitrary serializer.

## 3. What Is a Data Schema?

A **schema** is a structured description of what data is permitted to appear, its types, and its constraints. A schema can be written as documentation, programming types, JSON Schema, Protobuf definitions, Avro schemas, or database table structures.

The schema for an `OrderCreated` event must clarify:

1. **Name and meaning** of each field.
2. Which fields are **required**; which are **optional**.
3. Types and value domains: integers, floats, strings, enums, arrays, objects.
4. Rules for **missing fields**, **`null` values**, and **default values**.
5. Whether **unknown fields** are accepted.
6. Business constraints: non-negative money, non-empty identifiers, timezone-aware timestamps.
7. Versioning and **change policies** so producers and consumers coordinate.

### 3.1. Schema Differs from Concrete Data

| Component | Example | Role |
| --- | --- | --- |
| Schema | `amount_minor` is integer ≥ 0 | Rule applied across many records |
| Record | `"amount_minor": 125000` | One concrete piece of data |
| Format | JSON / Protobuf / Avro | How data is packed and parsed |
| Semantic contract | "125000 means 125,000 VND, not cents" | Business meaning |
| Schema version | v1, v2, v3 | How changes are tracked over time |

**Right type does not ensure right meaning.** Changing `amount_minor` from VND to cents while keeping the integer type is a **semantic change** that can corrupt reports even though schema validators still pass it.

## 4. JSON Schema Contract Example

Suppose version 1 of `OrderCreated` has only four basic fields. Illustrative JSON Schema following draft **2020-12**:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderCreatedPayloadV1",
  "type": "object",
  "properties": {
    "order_id": {
      "type": "string",
      "minLength": 1
    },
    "amount_minor": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["VND"]
    },
    "occurred_at": {
      "type": "string",
      "format": "date-time"
    }
  },
  "required": [
    "order_id",
    "amount_minor",
    "currency",
    "occurred_at"
  ],
  "additionalProperties": true
}
~~~

Meaning:

- `type: object`: root value must be a JSON object.
- `properties`: describes known fields.
- `required`: list of mandatory fields that **must appear**.
- `minimum: 0`: constrains amount to be non-negative.
- `enum: ["VND"]`: the example currently permits one currency.
- `additionalProperties: true`: accepts undeclared extra fields; this is an **intentional** choice to support certain compatible changes.

### 4.1. Checking `format` May Depend on the Tool

In the modern JSON Schema ecosystem, `format: "date-time"` may be treated as **annotation metadata** or as an **enforced constraint**, depending on the validator, configuration, and supported vocabulary. Therefore, **never assume** every library rejects malformed timestamps merely because `format` is present.

Applications must **verify whether format assertion is enabled** and can validate timestamps using an appropriate date-time parser. The schema alone also cannot prove that the timestamp reflects when the event was actually created; it only checks structure.

### 4.2. `additionalProperties` and Strictness Levels

Setting `additionalProperties: false` makes validators reject any field missing from `properties`. This helps catch typos in field names or disallow unexpected extensions.

However, it also means an old consumer can **reject new records** simply because the producer added an optional field the old consumer never used. There is no "always right" choice: balance **data strictness** against **evolution strategy**.

## 5. First Change: Adding an Optional Field

After a while, the app wants to store delivery notes. Record **v1**:

~~~json
{
  "order_id": "DH-101",
  "amount_minor": 125000,
  "currency": "VND",
  "occurred_at": "2026-11-29T08:30:00Z"
}
~~~

Record **v2** adds `customer_note`:

~~~json
{
  "order_id": "DH-101",
  "amount_minor": 125000,
  "currency": "VND",
  "occurred_at": "2026-11-29T08:30:00Z",
  "customer_note": "Deliver during business hours"
}
~~~

The addition to `properties` in the v2 schema could be:

~~~json
{
  "customer_note": {
    "type": "string",
    "maxLength": 500,
    "description": "Delivery note, may be absent"
  }
}
~~~

The snippet above is a **schema fragment to merge into `properties`**, not a complete JSON Schema. `customer_note` is **not** added to `required`, so v1 records lacking this field still conform to v2 if the remaining fields are valid.

### 5.1. Why Does "Optional" Matter?

Suppose databases and queues hold millions of older events lacking `customer_note`. If v2 made the new field required, v2 consumers could not read historical records. With an optional field and clear interpretation of absence, v2 consumers can keep reading old records.

**Note:** adding an optional field is "typically compatible" only when **both schema and consumers** permit that change. Older consumers can still fail if they reject unknown fields or assume objects always contain exactly four keys.

### 5.2. Why Doesn't v1 Automatically Understand v2?

An older program might:

- **Ignore** `customer_note` and keep using the four known fields.
- **Preserve unknown fields** to forward them to another service.
- **Reject** records containing unknown fields, if strict rules were configured.
- **Drop the new field** if it reads and rewrites only the four v1 fields.

Hence compatibility cannot be inferred simply from "JSON allows adding keys"; evaluate **the actual read/write behavior of real consumers**.

## 6. Backward Compatibility, Forward Compatibility, and Full Compatibility

Common terms:

- **Backward compatibility:** **newer readers can read data created by older writers**.
- **Forward compatibility:** **older readers can read data created by newer writers**.
- **Full (bidirectional) compatibility:** both directions hold within a defined version range/policy.

In schema-registry systems, terminology is defined relative to specific **writer schemas** and **reader schemas**. Some systems also distinguish checking **only the immediately preceding version** from **all prior versions** (*transitive*). Therefore, when reading "backward" in a tool's documentation, verify the exact **read direction** and **version scope**.

### 6.1. Read/Write Matrix for the v1/v2 Example

Suppose all consumers understand the four core fields. Consumer v2 **accepts missing notes**; consumer v1 **ignores unknown fields**.

| Reader | Writer v1 Data | Writer v2 Data |
| --- | --- | --- |
| Reader v1, ignores unknown fields | Readable | Readable, ignores `customer_note` |
| Reader v2, `customer_note` optional | Readable, no note | Readable, includes note |

Under these **assumptions**, adding an optional field achieves compatibility in both directions.

If reader v1 is replaced by a validator that **rejects unknown fields**, the cell "reader v1 reads writer v2" becomes **incompatible**. If reader v2 requires `customer_note`, the cell "reader v2 reads writer v1" also becomes **incompatible**.

### 6.2. There Is No "Abstract" Compatibility Independent of Readers

Accurate evaluation requires four facts:

1. Which fields, types, and values does **the old writer** actually emit?
2. Which fields, types, and values will **the new writer** emit?
3. How does **the old reader** handle unknown fields, missing fields, and unexpected types?
4. Can **the new reader** read history and apply meaningful defaults?

Many "malformed format" incidents actually stem from **hidden assumptions** between producer and consumer rather than JSON parser bugs.

## 7. Types of Schema Changes and Risk Levels

| Change | Typical Risk Level | Conditions to Be Safe |
| --- | --- | --- |
| Add optional field | Usually low | Old readers tolerate unknown fields; new readers tolerate missing field |
| Add required field | High | Historical data has valid values/migration steps; coordinated rollout |
| Remove field | Potentially high | No reader depends on it; all producers stop sending; legacy-data plan exists |
| Rename field | High | Maintain alias or emit both old/new names during transition |
| Change `integer` to `string` | High | Both sides agree on controlled conversion; no implicit coercion assumptions |
| Change unit `VND` to `cent` keeping field name | Very high | Must update semantic/unit contract and migrate data |
| Expand enum | Can break readers | Old readers handle unknown values, or release is gated |
| Change time format / timezone | High | Standardize under the same time convention |
| Change `null` to absent field | Case-dependent | Consumers clearly distinguish absence from null |
| Change meaning of a default value | High | Old records are interpreted accurately by timestamp/scope |

This table is an **evaluation guide**, not an automatic law across all formats. For example, Protocol Buffers and Avro have their own compatibility rules based on **field numbers**, **wire types**, **writer/reader schemas**, or **defaults**.

### 7.1. Renaming Is Rarely Just "Replacing a String"

For instance, changing:

~~~json
{"order_id": "DH-101"}
~~~

to:

~~~json
{"id": "DH-101"}
~~~

Old consumers reading `order_id` will not recognize `id`; new consumers reading only `id` will not understand historical data. A transition phase supporting both `order_id` and `id`, or a version adapter at system boundaries, is usually required.

### 7.2. Changing Types Can Lose Precision

Changing integer monetary amounts to floats for "easier math" can introduce floating-point precision errors. For money, keep an explicit unit model using minor-unit integers or fixed-precision decimals with rounding rules.

Passing large numbers through JSON and a runtime using IEEE-754 doubles can also lose precision for integers exceeding **\(2^{53}-1\)** when represented as JavaScript `Number`. Agree on large-number representations, such as decimal strings with validation rules or binary-protocol integer types.

## 8. Missing Fields, `null`, and Default Values

The following three cases **are not identical**:

~~~json
{"order_id": "DH-101"}
~~~

~~~json
{"order_id": "DH-101", "customer_note": null}
~~~

~~~json
{"order_id": "DH-101", "customer_note": ""}
~~~

Their meanings can be:

- **Absent field:** producer did not send it; perhaps due to an older version or user leaving it blank.
- **`null`:** producer explicitly signals "no value" per contract.
- **Empty string:** field is present with a zero-length string value.

In JSON Schema, a field outside `required` **may be absent**, yet if that field appears with `null` while the schema declares `type: "string"`, the data is **invalid**. To accept `null`, declare:

~~~json
{"type": ["string", "null"]}
~~~

### 8.1. `default` Is Not a Promise to Auto-Fill Data

JSON Schema allows a `default` annotation, e.g.:

~~~json
{
  "customer_note": {
    "type": "string",
    "default": ""
  }
}
~~~

Yet under standard JSON Schema semantics, `default` is **metadata/annotation**. Validators **are not required to mutate objects** to inject missing fields. Some libraries offer default-filling utilities, which must be configured and tested explicitly.

In Avro or Protobuf, `default` rules and field presence work **differently** by protocol design. Never copy assumptions about `default` verbatim from one format to another.

### 8.2. Distinguishing Business Default Values

If `customer_note` is missing, an application can display "No note". Yet if `currency` is missing, do not guess `VND` unless the contract explicitly states so and guarantees all legacy records used `VND`. A wrong default can **mask corrupt data**.

## 9. Which Format Suits Which Problem?

| Format / Representation | Key Characteristics | Things to Watch When Changing |
| --- | --- | --- |
| **JSON** | Textual, readable, ubiquitous in APIs | Number precision, unknown fields, absent/`null`, no built-in enforced schema |
| **CSV** | Simple row/column table | Column reordering, adding columns, delimiters, quote escaping, newlines |
| **Protocol Buffers** | Binary, uses **numbered** fields, typed with codegen tools | Never arbitrarily reuse field numbers; check type compatibility rules |
| **Avro** | Schema-driven, supports resolving between writer and reader schemas | Check schema resolution, defaults, unions, and compatibility rules |
| **Parquet** | Columnar format for analytical storage | Depends on column types, reader engines, and schema evolution strategy |
| **Relational tables** | Schema lives in DB with keys and constraints | Migrations, existing rows, indexes, and coordinated app rollouts |

No format is optimal for every goal:

- JSON is convenient for cross-system integration and easy manual inspection.
- Schema-based binary formats are useful when strict protocols, smaller payloads, or high read/write throughput are needed.
- Columnar formats suit analytical scans and aggregations over massive datasets.
- Relational databases excel at constraints, transactions, and queries.

**Separate format from schema:** two APIs can both use JSON yet one enforces a strict schema while the other accepts arbitrary objects. Two teams both using Protobuf can still break integration by changing field numbers or data semantics.

## 10. CSV: An Example of a "Simple Format" That Breaks Easily

Suppose v1 sends:

~~~csv
order_id,amount_minor,currency
DH-101,125000,VND
~~~

v2 adds a column:

~~~csv
order_id,amount_minor,currency,customer_note
DH-101,125000,VND,"Morning delivery, call ahead"
~~~

An old consumer **reading columns by header name** and ignoring unknown columns may keep working fine. Yet if legacy code **expects exactly three columns** or reads by fixed column index without checking headers, new data can crash or misalign columns.

Notes containing commas must be quoted and escaped properly per CSV rules. Fields can also contain newlines and Unicode characters; never parse general CSV with `line.split(",")`.

### 10.1. A CSV's Schema Usually Lives Outside the File

CSV itself does not force column `amount_minor` to be a non-negative integer. The same string `"0012"` could be an identifier **that must retain leading zeros** or a quantity meant to convert to `12`. When systems perform different automatic type inference, data can be corrupted right during import.

Therefore CSV needs an explicit **column contract**, types, character encoding, delimiter, quoting rules, missing-value representation, and versioning strategy.

## 11. Protobuf and Avro: Compatibility Depends on Wire Rules

### 11.1. Protocol Buffers Uses Field Numbers

Illustrative Protobuf message:

~~~protobuf
syntax = "proto3";

message OrderCreated {
  string order_id = 1;
  int64 amount_minor = 2;
  string currency = 3;
  string occurred_at = 4;
  optional string customer_note = 5;
}
~~~

Here **numbers 1, 2, 3, 4, 5** are **field numbers** encoded onto the binary wire. Renaming a **field** in source code while preserving its field number and compatible wire type may not change wire decoding, though it can still impact application code, JSON mappings, or code generators.

Key rules:

- **Never arbitrarily change the field number** of a published field.
- **Never reuse** the field number of a deleted field for another meaning; declare **`reserved`** when retiring fields.
- Do not assume every type change is safe merely because it uses the same field number.
- Handling/preserving **unknown fields** depends on libraries, runtimes, versions, and conversion pipelines; do not assume every consumer preserves them across read–write hops.
- In proto3, **field presence** and defaults depend on exact declarations/versions; `optional` enables explicit presence tracking for scalar fields.

**Note:** the `.proto` snippet is a syntax example; compiling or running codegen tools is not required in this lesson.

### 11.2. Avro Uses Writer Schema and Reader Schema

In Avro, data is typically interpreted through a pair:

- **Writer schema:** the schema used by the writer.
- **Reader schema:** the schema expected by the reader.

During **schema resolution**, rules for field names, types, defaults, unions, aliases, and type promotions are applied per Avro rules. Reading an old record with a new reader **cannot rely merely on** "the new field has a default" without verifying the exact structure and resolution rules.

Therefore, when choosing a schema-driven protocol, follow **the official compatibility rules of the exact format and tooling in use**, rather than mechanically copying habits from JSON.

## 12. Special Cases: Time, Numbers, Unicode, and Binary Data

### 12.1. Time Is a Contract, Not Just a String

~~~json
{"occurred_at": "2026-11-29T08:30:00Z"}
~~~

This string represents a **UTC** instant. If a producer switches to `"2026-11-29T08:30:00"` dropping the timezone, the same hour/minute characters can be interpreted differently depending on environment.

A time contract should specify:

- Standard timestamp string with offset or integer epoch?
- Units in **seconds**, **milliseconds**, or **microseconds**?
- Must values always carry timezone info?
- Does the timestamp mean when the event **occurred**, when it was **recorded**, or when it was **received**?
- How are very old data, clock skew, and timezone changes handled?

An integer `timestamp` field can remain syntactically valid yet be off by a factor of 1,000 if one system assumes **seconds** while another assumes **milliseconds**.

### 12.2. Floating-Point Numbers and Currency

JSON has a `number` type yet does not dictate how every language represents every number accurately. Systems using 64-bit integers, arbitrary-precision integers, or floats can hit issues exchanging huge values.

For money, a solid contract typically states:

- `amount_minor` is an integer in the minor unit **of the specified currency**.
- `currency` uses an explicit code.
- If currencies have different decimal places, never assume "minor unit always equals cents".
- Rounding and refund rules are defined separately.

**Changing units without changing the contract is more dangerous than changing types:** data still deserializes cleanly while every sum and report becomes wrong.

### 12.3. Unicode Strings

Two visually identical strings can be represented by **different sequences of Unicode code points** (such as combining accents vs. precomposed characters). When using strings as keys, for digital signatures, or in identifier comparisons, specify whether **Unicode normalization** is applied.

Encoding JSON to bytes via UTF-8 guarantees a common character encoding, yet **does not automatically normalize Unicode** and does not guarantee two visually identical strings share identical bytes.

### 12.4. Bytes in JSON

JSON has no native standalone byte-array type. When sending images, digital signatures, or binary blobs inside JSON, one option is **Base64**, provided the contract declares it is Base64, its data type, and size limits. Base64 inflates size compared to raw bytes, so it is not optimal for every large payload.

## 13. Designing an Event Contract v1 → v2 → v3

Suppose a system has two sides:

- **Producer:** order service publishing `OrderCreated` events.
- **Consumer:** reporting, notification, or synchronization service receiving events.

The goal is shipping changes while older systems remain running during overlapping rollouts.

### 13.1. Change History

| Version | Change | Main Impact |
| --- | --- | --- |
| v1 | `order_id`, `amount_minor`, `currency`, `occurred_at` | Initial contract |
| v2 | Add optional `customer_note` | New readers must accept v1 data; old readers must tolerate unknown field |
| Planned v3 | Rename `order_id` to `id` | Risks breaking both directions if simply renamed |

Instead of immediately replacing `order_id` with `id`, design phased steps:

1. New readers understand **both `order_id` and `id`**, define precedence, and raise errors if both fields conflict.
2. New writers, during transition, **keep emitting `order_id`** and may also emit `id` per contract.
3. Once all active consumers can read `id`, switch readers to use `id` as primary.
4. Only after no consumer needs `order_id` and historical data has a solution, stop emitting and retire the old field.

### 13.2. Why Does Rollout Order Matter?

In a multi-service system, producers and consumers are rarely upgraded **simultaneously in lockstep**. There are intermediate windows:

~~~mermaid
flowchart TD
    A["Only v1 producer and consumer"] --> B["New consumer reads both v1 and v2"]
    B --> C["Producer starts sending v2"]
    C --> D["System runs mixed versions concurrently"]
    D --> E["Historical data migrated or read via adapters"]
    E --> F["Old support can be retired after verification"]
~~~

Deploying a new producer before old consumers can handle the format can cause messages to be rejected even while every component is "correct" for its own version.

**There is no single fixed rollout order for all changes:** in many cases, deploying **readers that tolerate both shapes first** and updating writers afterward is safer. Exact ordering depends on compatibility requirements, rollback capability, and how services validate schemas.

## 14. Where Does Versioning Live? Envelopes, Headers, and Schema Registries

A system can choose to **attach metadata** outside the business payload:

~~~json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "event_id": "evt-1001",
  "payload": {
    "order_id": "DH-101",
    "amount_minor": 125000,
    "currency": "VND",
    "occurred_at": "2026-11-29T08:30:00Z",
    "customer_note": "Deliver during business hours"
  }
}
~~~

The outer object is called an **envelope**. Business fields sit inside `payload`. Producers and consumers can inspect `event_type` and `schema_version` to determine how to decode or transform the message.

### 14.1. Why Simply Adding `schema_version` Is Insufficient

If an old consumer **rejects any version other than 1**, it still fails to read v2 even when only an optional field was added. Conversely, a consumer ignoring the version number without checking semantic changes can misread data.

A version number is a **contract-management signal**; it does not magically create compatibility. Clear rules are needed when encountering:

- Supported versions.
- Unknown versions readable under a permissive policy.
- New versions with **incompatible** changes.
- End-of-life old versions.

### 14.2. Schema Registry

In large event-driven systems, schemas can be stored in a **schema registry**, attaching a **schema ID** or version info to each message. A registry can assist with:

- Registering and looking up writer schemas.
- Checking whether changes satisfy compatibility policies.
- Organizing schemas by topic, event type, and version.
- Helping consumers locate the exact format to decode old data.

Yet a registry **cannot automatically check all business conditions**. For instance, switching currency units from VND to another unit while keeping an integer type passes structural schema checks yet corrupts reports.

## 15. Python: Reading Old and New JSON with Validation

The following example focuses on the `OrderCreated` **payload**, excluding the outer envelope. It makes explicit choices:

- Four core fields are required.
- `customer_note` **may be absent**, yet if present must be a string; `null` is rejected.
- Unknown fields are preserved in `extras` to limit data loss during round-trips.
- Money is checked as a genuine `int`, avoiding accepting `bool` (since in Python, `bool` is a subclass of `int`).
- JSON input with duplicate keys or non-finite numbers is rejected.
- Timestamps must include timezone info.

~~~python
from dataclasses import dataclass
from datetime import datetime
import json


KNOWN_FIELDS = {
    "order_id", "amount_minor", "currency",
    "occurred_at", "customer_note"
}


@dataclass(frozen=True)
class OrderCreated:
    order_id: str
    amount_minor: int
    currency: str
    occurred_at: str
    customer_note: str | None
    extras: dict[str, object]


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_nonfinite(value):
    raise ValueError(f"Invalid JSON value: {value}")


def parse_order_created(text: str) -> OrderCreated:
    payload = json.loads(
        text,
        object_pairs_hook=reject_duplicate_keys,
        parse_constant=reject_nonfinite,
    )
    if type(payload) is not dict:
        raise ValueError("Payload must be a JSON object")

    required = {
        "order_id", "amount_minor", "currency", "occurred_at"
    }
    if not required.issubset(payload):
        missing = sorted(required - payload.keys())
        raise ValueError(f"Missing required fields: {missing}")

    order_id = payload["order_id"]
    amount = payload["amount_minor"]
    currency = payload["currency"]
    occurred_at = payload["occurred_at"]

    if type(order_id) is not str or not order_id.strip():
        raise ValueError("order_id must be a non-empty string")
    if type(amount) is not int or amount < 0:
        raise ValueError("amount_minor must be a non-negative integer")
    if currency != "VND":
        raise ValueError("Example supports currency=VND only")
    if type(occurred_at) is not str:
        raise ValueError("occurred_at must be a string")

    try:
        instant = datetime.fromisoformat(
            occurred_at.replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise ValueError("occurred_at could not be parsed") from exc

    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("occurred_at must include timezone")

    if (
        "customer_note" in payload
        and type(payload["customer_note"]) is not str
    ):
        raise ValueError("customer_note if present must be a string")

    note = payload.get("customer_note")
    extras = {
        key: value
        for key, value in payload.items()
        if key not in KNOWN_FIELDS
    }

    return OrderCreated(
        order_id=order_id,
        amount_minor=amount,
        currency=currency,
        occurred_at=occurred_at,
        customer_note=note,
        extras=extras,
    )


def serialize_order_created(event: OrderCreated) -> str:
    if set(event.extras) & KNOWN_FIELDS:
        raise ValueError("extras must not overwrite known fields")

    payload = dict(event.extras)
    payload.update({
        "order_id": event.order_id,
        "amount_minor": event.amount_minor,
        "currency": event.currency,
        "occurred_at": event.occurred_at,
    })
    if event.customer_note is not None:
        payload["customer_note"] = event.customer_note

    return json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
~~~

### 15.1. Testing Both Payload Versions

~~~python
v1 = """
{
  "order_id": "DH-101",
  "amount_minor": 125000,
  "currency": "VND",
  "occurred_at": "2026-11-29T08:30:00Z"
}
"""

v2 = """
{
  "order_id": "DH-101",
  "amount_minor": 125000,
  "currency": "VND",
  "occurred_at": "2026-11-29T08:30:00Z",
  "customer_note": "Deliver during business hours",
  "sales_channel": "mobile"
}
"""

old_record = parse_order_created(v1)
new_record = parse_order_created(v2)

assert old_record.customer_note is None
assert new_record.customer_note == "Deliver during business hours"
assert new_record.extras == {"sales_channel": "mobile"}

round_trip = json.loads(serialize_order_created(new_record))
assert round_trip["sales_channel"] == "mobile"
assert round_trip["customer_note"] == "Deliver during business hours"
assert round_trip["amount_minor"] == 125000

try:
    parse_order_created(
        '{"order_id":"DH-101","order_id":"DH-999",'
        '"amount_minor":125000,"currency":"VND",'
        '"occurred_at":"2026-11-29T08:30:00Z"}'
    )
except ValueError:
    pass
else:
    raise AssertionError("Must reject duplicate JSON keys")
~~~

**Intentional limitations of the example:**

- The code does not implement full JSON Schema or check every constraint like `maxLength`, all timestamp formatting rules, or ISO currency rules.
- `datetime.fromisoformat` accepts some ISO representations that a strict RFC 3339 contract might reject. If a strict standard is required, add validation for that exact standard.
- `extras` helps **preserve unknown-field data** across an unaltered round-trip; it **does not prove** the application understands the field's meaning, nor does it guarantee all intermediaries preserve data unchanged.
- `serialize_order_created` assumes the `OrderCreated` object was created through valid checks; manually constructed objects must be validated before serialization.
- The snippet processes a JSON payload and does not replace envelope versioning, digital signatures, security checks, or input size limits.

**Key takeaway:** receiving and preserving a future field is not enough for an application to use that field properly. Successful reading is only one layer in a data contract.

## 16. Expand → Migrate → Contract During Rollouts

For data or APIs serving multiple versions concurrently, a common strategy is **expand–migrate–contract**.

### 16.1. Expand Step

Add the new structure **without breaking the old structure**:

- Enable readers to understand both old and new fields.
- Add new columns as nullable/optional where appropriate.
- Add data-conversion adapters without removing legacy processing paths.
- Register the new schema and verify compatibility.

For example, renaming `order_id` to `id`: new readers can read both fields; if both are sent with conflicting values, **raise an error or apply a transparent resolution policy**.

### 16.2. Migrate Step

Once new consumers are deployed:

- Producers can emit both fields during the transition window.
- Backfill historical data if mandatory.
- Switch queries and application logic over to the new field.
- Monitor schema error logs, rejected message rates, and old-consumer traffic.
- Ensure **retry** and **rollback** capabilities without losing data.

For large datasets, backfills may need batching, throttling, and progress checkpoints. Never assume a single update over millions of records completes instantaneously.

### 16.3. Contract Step

Remove old fields/paths only when:

1. No running consumer still needs them.
2. Historical records that may be reread have a compatibility strategy.
3. Rollback procedures no longer rely on the old field or have an alternative plan.
4. Removal has been tested on representative data and environments.

**Do not delete fields immediately after the new version "is deployed"**: un-updated mobile apps, paused workers, or queued events may still rely on the old schema.

## 17. Database Schemas and Message Schemas Are Not Identical

An application can have:

- **Table schema** for `orders` in the database.
- **API schema** for `GET /orders/{id}`.
- **Event schema** for `OrderCreated`.
- **In-code data types** in each service.

These schemas relate to one another yet **do not have to share identical names and structures**. For example, the table has an `updated_at` column, whereas the order-creation event only needs `occurred_at`.

### 17.1. Column Migration Example

Suppose the database already has:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    amount_minor BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL
);
~~~

To add notes, an expansion step might be:

~~~sql
ALTER TABLE orders
ADD COLUMN customer_note VARCHAR(500) NULL;
~~~

**Note:** exact syntax, table locking during DDL, online-operation capability, and migration cost differ across DBMSs. The SQL snippet only illustrates the difference between **adding an optional column** and **adding a required column populated immediately**.

### 17.2. Backfill and `NOT NULL` Constraints

If `customer_note` must later become required:

1. Determine a **business-valid value** for existing records rather than fabricating user info.
2. Update writing apps so new records never omit the field.
3. Backfill legacy data under agreed rules.
4. Verify no records remain missing and all consumers understand the new structure.
5. Only then consider adding a `NOT NULL` constraint.

This is a **storage-schema** change. It must be coordinated with **event/API schemas**; adding a database column **does not automatically** update network payloads.

## 18. Long-Lived Events: Reading Multi-Year-Old Data Today

In queues and event logs, old messages may be reread to:

- Rebuild reports.
- Restore a service's state.
- Bootstrap new consumers from historical data.
- Investigate bugs or perform audits.

Suppose today reader v5 must read v1, v2, v3, and v4 messages. **Checking compatibility only with v4** does not guarantee reader v5 can read v1. A compatibility policy **spanning all prior versions** or intermediate conversion strategies may be necessary.

### 18.1. Retention and Replay

- **Retention:** how long data is kept.
- **Replay:** rereading stored messages for reprocessing.
- **Idempotency:** processing the same event multiple times without unwanted duplicate side effects.
- **Schema history:** retaining old schemas to decode stored bytes.

If a system deletes old schema definitions while keeping old data, consumers may fail to decode it. If definitions survive yet **business logic changed semantics**, data can still decode while generating wrong reports.

**Schema evolution does not replace idempotency:** accurately reading the same event twice can still create two ledger entries unless business logic guards against duplicate processing via `event_id` or an appropriate mechanism.

### 18.2. Out-of-Order Messages

In networks or distributed systems, events can arrive delayed or out of expected order. A valid schema does not prove valid processing order. If ordering is required, define partition keys, sequence numbers, aggregate versions, or conflict-resolution policies.

A well-formatted `occurred_at` also does not guarantee global order: machine clocks can skew and multiple events can share the same timestamp.

## 19. Security and Reliability Risks During Deserialization

Data arriving from APIs, files, or queues should be treated as **untrusted** until properly validated.

### 19.1. Do Not Use Code-Executing Parsers on Untrusted Data

When only data is needed, use a **non-code-executing** data parser accepting only known types. Certain object deserialization mechanisms can instantiate arbitrary objects or trigger dangerous behavior on attacker-crafted payloads.

Python example: **never use `pickle.loads` on untrusted data**; `pickle` was not designed as a safe interchange format between untrusted parties.

### 19.2. Check Resource Limits

Even syntactically valid JSON can be huge or deeply nested, triggering excessive RAM/CPU consumption. Systems should enforce limits on:

- Payload byte size.
- Maximum nesting depth and element count.
- String/array lengths.
- Processing time and memory consumption.
- Concurrent message processing count.

Schema validators do not automatically replace all resource-limiting safeguards.

### 19.3. Duplicate Keys and Non-Standard Values

A JSON string such as:

~~~json
{"amount_minor": 100, "amount_minor": 999999}
~~~

contains **duplicate key names**. Parsers can behave differently: pick the first value, pick the last value, or reject. If validation and processing layers interpret them differently, data can pass validation with one value and get processed using another.

Standard JSON also **excludes** special numbers `NaN`, `Infinity`, and `-Infinity`. Some libraries accept them in extended modes; interchange contracts should explicitly reject or handle them.

### 19.4. Digital Signatures and Canonicalization

If signing **payload bytes**, changing whitespace, field order, or Unicode escaping invalidates the signature even though the JSON object keeps the same meaning. If signing **canonicalized data**, both sides must agree on an exact canonicalization method.

**Never assume** `sort_keys=True` suffices for secure signing: issues remain around number formatting, Unicode characters, duplicate keys, timestamps, and byte encoding. Use standards and libraries specifically designed for cryptographic purposes.

## 20. Compatibility Testing Must Cover Multiple Versions

Testing a new schema with only a new payload **is insufficient**. Test every writer/reader pairing the system will encounter during rollout and replay.

### 20.1. Test Matrix

| Data | Old Reader | New Reader | Expected Outcome |
| --- | --- | --- | --- |
| Complete v1 payload | Yes | Yes | Correct four core fields |
| v2 payload with `customer_note` | Yes, if supported | Yes | Old reader ignores/preserves field per policy |
| v2 payload without note | Yes | Yes | New reader does not assume field always appears |
| Payload with `null` note | Per contract | Per contract | If schema allows only `string`, must reject |
| Payload missing `order_id` | Reject | Reject | Required field |
| Payload `amount_minor = -1` | Reject | Reject | Business constraint |
| Payload with string amount | Reject or explicit adapter | Same | No silent type coercion |
| Payload with unknown new field | Per policy | Per policy | No crash or unintended data loss |
| Historical data from storage | Test as needed | Yes | Replay succeeds, semantics preserved |
| Multi-MB or deeply nested payload | Bounded | Bounded | No resource exhaustion |

### 20.2. Consumer-Driven Contract Tests

A practical method has each consumer publish:

- Fields it **requires**.
- Data types and semantics it relies on.
- How it handles optional and unknown fields.
- Minimum/maximum versions it supports.

Producers test against those contracts **before deploying changes**. Yet contract tests cover only documented scenarios; integration tests, historical-data tests, and runtime monitoring remain necessary.

### 20.3. Testing Rollout Order and Rollback

Test at least these scenarios:

1. New reader + old writer.
2. Old reader + new writer, if the system permits this configuration.
3. New consumer reading old messages from storage.
4. New producer rolling back to old version after consumers have upgraded.
5. Messages redelivered or arriving delayed while multiple versions coexist.

A change is safe only when **every configuration that can actually arise** has a clear handling path.

## 21. Cost of Formats and Version Changes

Serialization and deserialization carry CPU, RAM, network bandwidth, and storage costs. Format choices should follow needs:

| Criterion | Questions to Consider |
| --- | --- |
| Payload size | Need to save network or disk bytes? |
| Serialize/deserialize CPU | Millions of messages per second? |
| Observability | Need to read logs/messages by eye or `curl`? |
| Schema overhead | Who manages schemas, codegen, version registration, and compatibility checks? |
| Cross-language coordination | How do parties handle numbers, timestamps, null, and Unicode? |
| Data access | Read whole records or only a few columns? |
| Long-term storage | Need to replay data years later? |

### 21.1. Assessing Algorithmic Complexity of Serialization

If a payload has `n` elements and every element must be read/written, serialization typically requires at least **Ω(n)** element-processing steps under a constant-element-size model; emitting a byte sequence of length `B` generally incurs cost tied to `B`.

Yet one cannot claim every JSON operation is `O(n)` in element count if:

- Individual strings can be huge.
- Keys must be sorted for canonicalization.
- Complex schema or cross-field constraints run.
- Compression, encryption, version conversion, or network I/O is involved.

**The right size metric** may be field count, nested element count, or **total byte count**, depending on the algorithm being analyzed.

### 21.2. Trade-Offs of Supporting Multiple Versions

Supporting multiple versions can require:

- Multiple read and write adapters.
- Matrix-based compatibility test suites.
- Retaining historical schemas.
- Extra bytes for envelopes/metadata.
- Backfills, dual-writes, and rollout monitoring.

These costs are real. Yet ignoring compatibility causes data errors, lost messages, downtime, or painful rollbacks; therefore the goal is not "fewest versions at all costs", but **a controlled change lifecycle**.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating syntactically valid JSON as valid data | Accepts negative money, wrong types, or missing fields | Validate schema and business constraints |
| Assuming adding a field is always compatible | Old readers reject unknown fields | Test against actual readers/writers |
| Assuming optional field means `null` is allowed | Type error when field appears as `null` | Distinguish absence from null |
| Assuming `default` in JSON Schema auto-fills | Readers still receive missing data | Check how libraries apply defaults |
| Renaming a field and dropping the old name immediately | Old consumers and historical data break | Use adapters or dual-field phase |
| Keeping integer type while changing measurement unit | All math goes wrong unnoticed by validators | Version **semantics** too |
| Using arbitrary `float` for money | Precision loss | Use minor-unit integers or proper decimals |
| Switching seconds to milliseconds unannounced | Timestamps off by factor of 1,000 | State units explicitly and convert |
| Reusing Protobuf field numbers | Misdecodes historical data | Keep field numbers stable, use `reserved` |
| Testing new schema only with new payloads | Misses replay or mixed-version rollout bugs | Test version matrix and rollbacks |
| Deleting old schemas while old data remains | Unable to decode historical data | Keep schema history and migration strategy |
| Dropping unknown fields when forwarding | Loses data future services need | Define preservation or conversion policies |
| Using dangerous object deserializers on external data | Code-execution risk | Choose safe data parsers, restrict types |
| Signing non-canonical JSON digitally | Signatures mismatch across implementations | Use canonicalization and cryptographic standards |
| Thinking a schema registry replaces business tests | Schema is type-valid yet semantically wrong | Test contracts and business rules separately |

## 23. Self-Practice Exercises

### Exercise 1 — Distinguishing Stages

Given Python object `{"name": "Ha", "age": 20}`. Explain:

1. What type of value does `json.dumps` produce?
2. What type of value does `.encode("utf-8")` produce?
3. Does `json.loads` automatically validate `age >= 0`?

### Exercise 2 — Adding a New Field

An API v1 returns `{"id":"S01","name":"Lan"}`. v2 adds an optional `"avatar_url"`. Describe the conditions required for **new readers to read old data** and **old readers to read new data**.

### Exercise 3 — Required and Optional

With a schema having `required: ["order_id"]` and `customer_note` declared as string without being required, evaluate:

1. Missing `customer_note`.
2. `customer_note = ""`.
3. `customer_note = null`.
4. Missing `order_id`.

*Hint:* Without extra constraints, (1) and (2) can be valid; (3) has the wrong type; (4) is missing a required field.

### Exercise 4 — Compatibility Matrix

Reader v1 rejects all unknown fields. Reader v2 adds an optional `region` field and still reads old fields. Writer v2 always sends `region`. Build a two-reader × two-writer matrix and conclude whether the change is backward compatible, forward compatible, or both.

### Exercise 5 — Renaming a Field

A service wants to rename `student_id` to `learner_id`. Write an **expand–migrate–contract** plan with at least five steps and state which rollback scenario could expose a bug.

### Exercise 6 — Changing Units

V1 has `duration = 90` meaning **90 seconds**. V2 wants `duration = 90000` meaning **90,000 milliseconds**. Why can both still be integers yet incompatible? Suggest clearer field naming or versioning.

### Exercise 7 — Protobuf

A message used field number 3 for `currency`. The team wants to delete that field and reuse number 3 for `customer_note`. Point out the risk and safer field-number management.

### Exercise 8 — Historical Messages

A queue retains two years of data; the app is now at v5 yet part of the data is v1. Why is testing compatibility of v5 against v4 alone insufficient? Which writer/reader pairs must be tested for replay?

### Exercise 9 — JSON Does Not Preserve Bytes

What similarities and differences exist between `{"a":1,"b":2}` and `{"b":2,"a":1}`? When digitally signing, why must you specify whether you sign **raw bytes** or **canonicalized data**?

### Exercise 10 — Validation vs. Business Correctness

A payload has `amount_minor=100000` and `currency="VND"`, completely valid against the schema. Yet the actual order is worth only 10,000 VND. Is this a serialization error, schema error, or business error? How do you detect it?

### Exercise 11 — Reading and Writing JSON in Python

Building on section 15, add an optional `sales_channel` field accepting `"web"` or `"mobile"`. Write rules for when the field is missing, when an unknown value appears, and when passing through a consumer that does not yet understand the field.

### Exercise 12 — Time and Timezones

Compare three values:

~~~text
2026-11-29T08:30:00Z
2026-11-29T15:30:00+07:00
2026-11-29T08:30:00
~~~

Do the first two represent the same instant? What information is missing in the last one? If an API sends only the number `1795941000`, what else is needed to interpret it correctly?

### Exercise 13 — Choosing Formats

One service needs easily debuggable JSON; an analytics system needs to store billions of events column-wise; an RPC system needs typed binary messages with schemas. List pros and cons when evaluating JSON, Parquet, and Protobuf for each need, without judging solely by byte size.

### Exercise 14 — Cost and Security

A consumer receives JSON up to 100 MB, possibly nested thousands of levels deep. Beyond schema checking, propose safety limits on size, depth, time, message count, and memory.

## 24. Pre-Change Checklist for Data Formats

1. **What is the data artifact?** Changing a DB table, API payload, event, or file format?
2. **Which format and character encoding?** JSON/UTF-8, CSV, Protobuf, Avro, or another?
3. **Is the schema complete?** Names, types, units, domains, required fields, null, and defaults?
4. **Did business semantics change?** Currency units, timestamps, identifiers, ordering, or statuses?
5. **What happens when an old reader meets a new writer?** Does it tolerate unknown fields, new types, and new enum values?
6. **What happens when a new reader meets old data?** Does it handle missing fields and historical data?
7. **Where is versioning managed?** Envelope, header, schema ID, registry, or API version?
8. **Does the change obey format rules?** Protobuf field numbers, Avro schema resolution, JSON Schema validation?
9. **Is there an expand–migrate–contract roadmap?** Rollout sequence, backfill, dual-write, rollback?
10. **How long is old data kept?** Replay, backups, schema history, and un-updated consumers?
11. **How does software handle unknown fields?** Ignore, preserve, convert, or reject with explanation?
12. **Were special edge cases tested?** Duplicate keys, large integers, null, empty strings, Unicode, timestamps, oversized payloads?
13. **Are there real contract tests?** Writer/reader matrix, historical data, rollback, and retries?
14. **Have operational costs been assessed?** Serialization CPU, RAM, network bytes, storage, backfill?
15. **Is post-release monitoring in place?** Schema error rates, rejected messages, latency, and missing data?

## Key Takeaways

- **Serialization** turns in-memory data into a storable/transmittable representation; **deserialization** reads it back. Syntactically valid JSON **does not guarantee business-valid data**.
- **Schemas** describe field names, data types, constraints, and how values are interpreted. Contracts must also specify **units, semantics, and missing-data handling**.
- **Backward compatibility** typically means new readers can read old writers; **forward compatibility** means old readers can read new writers. Test **real readers and writers**, not just two schema files.
- **Adding optional fields** is usually easier to roll out than adding required fields; **renaming, changing types, or changing semantics** can break systems without parsers catching it.
- **Missing fields, null, and defaults** can carry different meanings. JSON Schema `default` does not automatically populate missing data.
- **Formats have different evolution rules**: Protobuf uses field numbers, Avro resolves writer/reader schemas, and JSON relies on application-level policies.
- **Expand–migrate–contract**, schema history, compatibility matrices, rollback tests, and replay testing reduce risks when multiple versions coexist.
- **Well-formatted data can still be factually wrong.** Combine validation, business tests, change management, safe deserialization, and system monitoring.

**Self-check question:** A new service emits events with an added `customer_note` field; older services still run occasionally, and the system must reread two-year-old data. Which conditions enable this change to be **readable in both directions**, and what must you verify before concluding that legacy reading logic can be completely removed?
