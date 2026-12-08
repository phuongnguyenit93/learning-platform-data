# Serialization: Record Framing, Data Types, and Compatibility

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners build foundational knowledge of computer systems from binary representation, digital logic, CPU, memory, and compilation to processes, threads, and operating systems; while connecting storage, networking, virtualization, containers, and distributed systems to explain performance, synchronization, and reliability. Serialization is a vital link in that picture: it allows data to leave a program's memory to cross files, sockets, message queues, or service boundaries while remaining recoverable and accurately interpretable.

## 1. What Problem Does Serialization Solve?

Programs normally operate on structured values in memory: integers, strings, lists, records, objects, and nested structures. How a language organizes these values in RAM depends on the runtime, machine architecture, and compilation. Pointer addresses from one process have no direct meaning in another process; an object's in-memory layout is likewise not a stable contract for long-term persistence.

**Serialization** converts a value or data structure into a byte sequence according to an agreed format and set of rules. **Deserialization** reads that byte sequence and reconstructs the corresponding value. The byte sequence can be written to disk, sent over a network, placed in a queue, stored in a cache, or transferred across processes.

For example, a program might represent device info as:

~~~text
Device {
    id: 17
    name: "sensor-a"
    active: true
}
~~~

When serialized to JSON, the data might take the form:

~~~json
{
  "id": 17,
  "name": "sensor-a",
  "active": true
}
~~~

Another program reads the JSON bytes, parses them, and reconstructs the corresponding structure. The two programs need not share the same programming language or memory layout; they only need to follow the same data contract.

Three concepts must be distinguished:

- **Data representation** describes how individual values are encoded into bits or bytes, such as a 16-bit unsigned integer or UTF-8 characters.
- **Serialization** describes how a structure of multiple values is packed into storable or transmissible data, including field names, ordering, types, and nested structures.
- **Record framing** determines where each message starts and ends within a byte stream. This concerns message boundaries, not merely payload syntax.

A serialization format may specify structure and data types while still requiring an external protocol to separate consecutive records. Therefore, when designing systems, clearly define content format, data schema, framing rules, and versioning policy.

## 2. Records, Fields, and Data Structures

A **record** is a meaningful unit of data in an application, typically comprising multiple fields. Each field has a name or identifier, a value, and data type rules. A record may contain scalar values, lists, nested sub-records, or key–value maps.

For example, a measurement record might contain a device ID, measurement timestamp, and temperature reading:

~~~json
{
  "deviceId": "sensor-a",
  "measuredAt": "2026-11-30T01:45:00Z",
  "temperatureC": 28.5
}
~~~

Here, field names help readers identify each value's meaning. `temperatureC` is a number, while `deviceId` and `measuredAt` are represented as strings. However, looking at JSON syntax alone is not enough to know that `measuredAt` must be in UTC, which string format is expected, or whether the field may be omitted. Those rules must be documented in a schema or protocol specification.

Records can also be represented positionally rather than by field name, such as a CSV row:

~~~csv
sensor-a,2026-11-30T01:45:00Z,28.5
~~~

Positional representation is more compact, yet tightly coupled to column order. If one side changes column order without updating the other, values can be misinterpreted even though parsing still succeeds. Across all formats, parties must agree on how fields are identified and what they mean.

## 3. Delimiting Record Boundaries

When storing a single record in its own file, end-of-file usually marks the end of data. When transmitting multiple records over the same connection or appending sequentially to one file, the receiver must know which bytes belong to the current record and which begin the next. There are several common approaches.

### 3.1. Fixed Length

Each record occupies an exact predetermined number of bytes. If each record is 32 bytes long, the receiver reads 32-byte blocks sequentially.

This is simple and makes record offsets easy to compute, though it generally fits only fixed-size data. If a field has variable length, the protocol must define padding, maximum bounds, or how that field's length is represented.

### 3.2. Delimiters

Each record ends with a reserved symbol or byte sequence acting as a delimiter, such as a newline character. The JSON Lines (JSONL) format puts one JSON object per line:

~~~text
{"id":1,"state":"ready"}
{"id":2,"state":"busy"}
{"id":3,"state":"idle"}
~~~

This is convenient for stream processing, logging, and line-by-line reading. To work reliably, the protocol must specify how to handle cases where payload data contains the delimiter. JSONL builds on JSON syntax, so newlines inside string values are escaped rather than appearing as physical line breaks. CSV requires its own quoting and escaping rules so commas or newlines inside a cell are not mistaken for boundaries.

If using custom delimiters without clear escaping rules, content may accidentally include the delimiter and misalign all subsequent data.

### 3.3. Length Prefix

A record starts with a length field, followed by the exact declared number of payload bytes. For example, a protocol might use a 4-byte big-endian prefix to express payload length:

~~~text
[length: 4 bytes][payload: length bytes]
~~~

If the length field is 25, the receiver reads the next 25 bytes for the payload, then proceeds to read the length prefix of the following record. This suits variable-size messages and avoids reserving any sentinel termination character.

Both sides must agree on at least: width of the length field, byte order, whether length counts bytes or characters, whether length includes the header or only the payload, and maximum allowed size. The receiver must validate the length before allocating memory or reading the payload.

### 3.4. Comparing Framing Approaches

| Framing method | Advantages | Caveats | Best fit |
| --- | --- | --- | --- |
| Fixed length | Simple, easy offset math | Hard to vary record size | Records with stable structure and size |
| Delimiters | Human-readable, easy line-by-line processing | Requires escaping or quoting rules | Logs, JSONL, CSV, and text streams |
| Length prefix | Supports variable-length payloads | Must validate header and length limits | Binary protocols, sockets, and large messages |
| Self-describing structure | Can determine boundaries via encoded content | Needs format-specific parser; may still need outer framing | Binary formats encoding lengths for arrays, strings, and nested structures |

A self-describing format like CBOR encodes the lengths of strings, arrays, and maps inside the payload. That aids structural parsing, yet does not automatically solve all transport framing issues. Systems still need to know where one message ends, especially when multiple messages are concatenated in a single stream.

### 3.5. Why Does TCP Not Frame Messages Automatically?

TCP provides an **ordered byte stream**, not application-layer record boundaries. One send operation may be read across multiple receives; conversely, data from multiple sends may arrive in a single read. Therefore, programs must never assume one `send` call corresponds to one `recv` call.

With a length-prefixed protocol, the receiver typically follows these steps:

1. Read all header bytes, even across multiple reads.
2. Decode the length and verify it is valid and within bounds.
3. Read the exact number of payload bytes indicated by the length.
4. Pass the payload to the deserializer.
5. Continue processing any remaining bytes as the next record.

If the connection closes before the full payload arrives, the record is truncated and must be treated as incomplete. If a receiver reads partially and drops the intermediate state, subsequent records can be misinterpreted.

## 4. How Are Data Types Represented?

The same byte sequence can carry different meanings depending on data type and schema. For instance, `42` could be an integer, an identifier, a quantity, or a two-character string. Formats and schemas must tell the receiver how to interpret values.

### 4.1. Explicit Types vs. Schema-Inferred Types

Some formats embed type tags directly in the data. Binary formats may distinguish integers, strings, arrays, and maps via type tags. Other formats rely on a schema shared between both sides. For example, Protocol Buffers describes fields and types in a schema file; the binary data carries field numbers along with decoding metadata.

JSON has syntax for object, array, string, number, boolean, and null. It lacks dedicated types for datetimes, raw bytes, 32-bit integers, 64-bit integers, or exact decimals. Those semantics are typically agreed upon at the application layer. For example, a timestamp might be sent as an ISO 8601 string or seconds since an epoch; both sides must agree on units, time zone, and precision.

CSV usually stores all fields as comma-separated text. Readers must infer types from schema, configuration, or sample rows. Automatic type inference can cause errors—for instance, postal code `01234` being parsed as number `1234`, dropping the leading zero.

### 4.2. Type Discrepancies Prone to Bugs

| Case | Possible representations | Contract must specify |
| --- | --- | --- |
| Numbers vs. strings | `42` and `"42"` | Whether the field is numeric or text; whether coercion is permitted |
| Integers | Signed, unsigned, 32-bit, 64-bit | Value range, sign, and out-of-range handling |
| Real numbers | Floating-point values | Precision, acceptable error, and NaN/infinity handling |
| Time | String, seconds, or milliseconds | Epoch, time zone, unit, and precision |
| Absent data | Omitted field, `null`, empty string, `0` | Distinct meaning of each state |
| Binary data | Byte array, Base64, or dedicated bytes type | Encoding, size limits, and decoding |

In particular, an **omitted field** and a **null-valued field** do not necessarily mean the same thing. An omitted field may mean the sender does not know the value, does not wish to update it, or uses an older schema version. `null` may mean the value is explicitly absent. Empty strings and `0` are concrete values. Collapsing all these states into one can alter domain semantics.

Large integers also require care when data crosses multiple languages. One runtime may represent 64-bit integers exactly, while another environment loses precision beyond a smaller limit if using floating-point numbers. When transmitting large IDs or counters, choose compatible types and verify how each environment's JSON library handles them.

### 4.3. Data Schemas as Contracts

A schema documents field names or tags, types, requiredness, defaults, constraints, and semantics. It lets independent teams produce and consume data under a shared convention.

A good schema should answer concrete questions:

- Which fields are required, and which may be omitted?
- Is `null` valid?
- What units do numeric measurements use?
- Are strings encoded in UTF-8 or another encoding?
- Do timestamps use UTC or allow local time zones?
- What must the receiver do upon encountering unknown fields or enum values?
- What are the maximum lengths of strings, arrays, and entire records?

Schemas can live alongside source code, be published via a schema registry, or be documented in protocol specs. Regardless of approach, schema versions used by producers and consumers must be clearly managed.

## 5. Compatibility When Schemas Evolve

Data frequently outlives a single program run. A log file may be read months later; a message may sit in a queue while a service upgrades; two services may deploy new versions at different times. Schemas must therefore be designed for controlled evolution.

In this lesson, we use these definitions:

- **Backward compatibility:** a consumer using the new schema can read data produced under the old schema.
- **Forward compatibility:** a consumer using the old schema can read data produced under the new schema.
- **Full compatibility:** satisfies both directions above.

Terminology in specific tools or ecosystems may follow different conventions. When configuring a schema registry or writing release policies, teams should confirm how their chosen tool defines compatibility directions.

### 5.1. Adding Optional Fields

Suppose version one has fields `id` and `name`. A later version adds `region`:

~~~json
{
  "id": 17,
  "name": "sensor-a",
  "region": "south"
}
~~~

This change is usually straightforwardly compatible if old consumers ignore unknown fields and new consumers handle old records missing `region`. If an old consumer rejects any unfamiliar field, adding a field can still break integration. Hence, unknown-field behavior must be part of the contract.

### 5.2. Adding Required Fields or Changing Types

If a new consumer requires `region` to always be present while old producers do not send it, the new consumer may fail to read old records. Risk can be reduced by providing meaningful defaults, keeping the field optional during a transition phase, or deploying producers before enforcing the requirement in consumers.

Changing an existing field's type can also break compatibility. For example, an `id` field originally an integer is changed to a string to allow alphanumeric codes. Old consumers may attempt to parse the string as a number and fail; even when conversion succeeds, values with leading zeros can be altered. When meaning or type must change, it is usually safer to introduce a new field, migrate in phases, and retire the old field after consumers have updated.

### 5.3. Keeping Field Identifiers Stable

Some binary formats identify fields by numbers rather than names. In Protocol Buffers, field numbers are part of the wire format. Once a schema is published, never reuse a deleted field number for a different meaning. If a field is retired, mark its number as reserved per format rules. Reusing it can cause old data to decode into the new field, creating subtle bugs.

Similarly, for enums, consumers should handle unknown values gracefully. If a new version adds a `PAUSED` state, old consumers must continue operating safely when encountering it—for example, logging the unsupported value or falling back to a defined default branch.

### 5.4. Rollout Order and Data Versioning

In multi-service systems, producers and consumers are rarely updated simultaneously. A safe rollout sequence is typically:

1. Deploy consumers capable of reading both old and new data and handling the new field when present.
2. Update producers to start writing the new field.
3. Monitor remaining old consumers and legacy data.
4. Remove the old field only after confirming no dependent components remain.

Schema versions can be managed via a registry, external metadata, or a version field in a message envelope. Not every record needs an individual version number if the system already has a reliable way to determine the schema. What matters is that the receiver knows which rules to apply when decoding data.

## 6. End-to-End Example: Sending Monitoring Metrics

A monitoring agent collects CPU usage percentages from hosts and sends metrics to a storage service. A JSON record might look like:

~~~json
{
  "schemaVersion": 1,
  "host": "node-3",
  "capturedAt": "2026-11-30T01:45:00Z",
  "cpuPercent": 72.5
}
~~~

To exchange data reliably, both services must agree on more than JSON syntax:

- `schemaVersion` identifies the record's schema or interpretation rules.
- `host` is a machine identifier, treated as a string.
- `capturedAt` uses UTC timestamps in the agreed format.
- `cpuPercent` is a floating-point number in the 0–100 range with clear rounding policy.
- Records are framed with JSONL or a length header if sent over a socket.
- Consumers validate required fields, types, and value ranges before writing to storage.

In the next version, the service might add a `region` field. New consumers must accept version 1 records without this field; old consumers need an explicit policy when encountering the new field. If the two services communicate over TCP, they still need framing to know where each JSON payload ends. Closing braces in JSON do not replace a transport stream framing contract when multiple payloads are concatenated.

This example illustrates three layers working together: framing defines message boundaries, schema defines structure and types, and compatibility policy keeps data readable as software evolves.

## 7. Choosing a Serialization Format

No single format fits every scenario. Common options:

| Format | Characteristics | Usually suitable when |
| --- | --- | --- |
| JSON | Text-based, readable, broad support; relatively few primitive types | APIs, configuration, and cross-language integration |
| CSV | Tabular text, simple; types and column names rely on convention | Tabular data exchange and import/export with analytics tools |
| Protocol Buffers | Binary, schema-driven, compact encoding; numbered fields | Service-to-service communication and systems needing managed schemas |
| CBOR or MessagePack | Binary, supports rich structures, typically more compact than JSON | Devices, binary messaging, or size-constrained environments |

When choosing, weigh readability and debugging, payload size, encoding/decoding speed, language support, schema needs, evolvability, and operational cost. Binary formats are not automatically faster in every situation; performance also depends on libraries, payload size, memory allocation, and usage patterns. Human-readable formats are not automatically safe either: all input data still requires validation.

## 8. Data Validation and Deserialization Safety

Data arriving from files, networks, or other services must be treated as potentially malformed or untrusted input. A payload that parses syntactically is not necessarily valid semantically. For example, `cpuPercent` could be a number holding `900`; `host` could be hundreds of megabytes long; or a required field could be missing.

The deserializer and validation layer should check:

- **Size:** cap record, string, array lengths and nesting depth before allocating large resources.
- **Types and ranges:** reject or handle intentionally when encountering wrong types, out-of-range numbers, invalid timestamps, or unsupported enums.
- **Structure:** validate required fields, duplicate fields, nested structures, and extra data per format policy.
- **Consistency:** check cross-field invariants, such as end time not preceding start time.
- **Transport errors:** detect missing headers, truncated payloads, invalid lengths, and premature connection closure.

Avoid deserializing untrusted data into native objects capable of executing behavior or triggering arbitrary initialization hooks. Some runtime-coupled object serialization mechanisms can reconstruct arbitrary classes, state, or complex behavior; if fed externally controlled data, this can open code-execution or resource-access vulnerabilities. For cross-service data, favor structured data formats with controllable schemas and validation before use.

When writing data to disk, also consider integrity. A write can be interrupted, leaving the final record incomplete. Systems can use checksums, write-to-temp-then-rename, or logs with recovery rules to detect and handle corrupted data. For transport, checksums at appropriate layers and protocol acknowledgments detect errors per system requirements.

## 9. Process for Designing a Data Protocol

When building a data interchange format, follow this sequence:

1. **Identify the domain unit:** does each record represent an event, a state snapshot, or a chunk of continuous data?
2. **Define the schema:** list fields, types, units, requiredness, defaults, and valid ranges.
3. **Choose the format:** balance readability, size, performance, library support, and evolution needs.
4. **Choose framing:** specify fixed length, delimiters, or length prefix; describe how incomplete records are handled.
5. **Set limits and validation:** cap sizes, nesting depth, element counts, and validate data before use.
6. **Define compatibility policy:** decide how unknown fields, missing fields, new enum values, and type changes are handled.
7. **Test across versions:** use sample payloads from old and new versions to verify producers and consumers interoperate during upgrades.

A thorough test suite should include valid records, missing fields, wrong-typed fields, out-of-range values, truncated payloads, oversized declared lengths, unknown fields, and data generated by prior schema versions. Cross-language testing also uncovers discrepancies in integers, floats, Unicode, and timestamps.

## 10. Key Takeaways

Serialization establishes a contract so data can cross process, file, and network boundaries. For that contract to endure, three questions must be solved simultaneously: where a record starts and ends, what types and rules govern each field, and how older and newer software exchange data.

Framing protects message boundaries inside a byte stream; schemas protect field meanings and data types; compatibility policies protect readability across upgrades. Designing all three layers clearly reduces desynchronization, type errors, misread records, and integration outages between components.

### Self-Check Questions

1. Why does one send over TCP not necessarily correspond to one read on the receiving side?
2. When should delimiters be used, and why are escaping rules needed?
3. How does an omitted field differ from `null`? Why must this be specified clearly?
4. Under what circumstances can adding an optional field break an old consumer?
5. Why should deleted field numbers not be reused in a binary schema?
6. Beyond syntax checking, what limits should a deserializer enforce to prevent excessive resource consumption?
