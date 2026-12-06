# Choosing JSON, XML, Binary Data, or Plain Text Based on Needs

In an API, the **data exchange format** is part of the contract between the service provider and the service consumer. Both sides can agree on the exact URI and HTTP method and still fail to integrate if they do not share the same understanding of the data structure, encoding, field meanings, or versioning rules.

This lesson belongs to the chapter **Data Representations and Schema Contracts** in the `INTEGRATION_API_FUNDAMENTALS` module. Within the foundation of designing APIs as communication contracts between systems, the goal is to know **when to choose JSON, XML, binary formats, or text**, understand trade-offs in compatibility, security, reliability, and performance, and document those decisions clearly in the API contract.

## 1. Distinguishing Exchange Needs from Transport Format

Before choosing a format, answer: **what kind of information is the API exchanging and with whom?**

- **Structured business data:** orders, accounts, payment statuses, lookup results.
- **Structured documents and mixed content:** industry-standard e-invoices, enterprise messages with existing XML contracts, documents containing text interleaved with formatting tags.
- **High-frequency events or metrics:** telemetry, inter-service event streams, sensor data.
- **Tabular data:** product list files, transaction reports, batch data exports for analytics systems.
- **Raw binary files:** images, PDFs, videos, compressed archives, backups; the file bytes themselves are the content to transfer.

There is no "best" format for every scenario. The same system might use JSON for public APIs, XML for partners on legacy standards, Protobuf for high-volume internal streams, and CSV for report exports.

### Three Different Decision Layers

| Layer | Decision | Example |
|---|---|---|
| **Data semantics** | Which fields, which values, which units, can fields be omitted? | `totalAmount` is an integer monetary amount in VND |
| **Representation format** | Structure and data encoding | JSON, XML, Protobuf, CSV |
| **Transport protocol** | How data is sent, received, authenticated, compressed, error-handled, and streamed? | HTTP with `Content-Type`, `Accept`, status codes, and TLS |

**Do not confuse JSON with HTTP, or Protobuf with gRPC.** JSON can be sent over HTTP or event queues; Protobuf can be used outside gRPC; HTTP can carry text or binary bytes. Choosing a format **does not replace** designing resources, HTTP methods, security, and error conditions.

## 2. Quick Comparison of the Four Format Groups

| Criterion | JSON | XML | Structured binary | Plain text / CSV |
|---|---|---|---|---|
| Suitable data | Objects, arrays, application data trees | Documents, data trees, namespaces, XML-standard data | Schema-backed records, high-volume events, dense payloads | Human-readable content, flat tables, batch import/export |
| Human readability | High | Fairly high but often verbose | Low; requires decoder and usually a schema | High |
| Structural richness | Object/array, basic types | Elements, attributes, namespaces, mixed content | Standard-dependent: typed fields, arrays, nested messages | Low in `text/plain` and CSV; conventions easily ambiguous |
| Schema contract | JSON Schema, OpenAPI | XSD, Relax NG, industry XML standards | `.proto`, Avro schema, CBOR contract | Column definitions, order, types, and custom escaping rules |
| Size / processing | Usually reasonable, very broad support | Can be verbose due to tags; compression often helps significantly | Can be small and fast under suitable workloads | Small for flat tables; inefficient for nested data |
| Tooling and integration | Broad across web/mobile | Strong in enterprise standards and document ecosystems | Requires libraries, proper version/schema compatibility | Ubiquitous, easy to use, but conventions easily drift |
| Notable risks | Numeric types, missing vs `null`, duplicate keys, overly deep payloads | XXE/entity expansion, complex namespaces and validation | Schema/tooling dependency, hard to debug by eye | Delimiters, newlines, encoding, ambiguous data types |
| Illustrative media type | `application/json` | `application/xml` | `application/cbor`, or a separately published media type for Protobuf | `text/plain`, `text/csv` |

**Performance note:** both "binary is always faster than JSON" and "XML is always slow" are overgeneralizations. Actual speed depends on the data, message size, libraries, CPU, bandwidth, memory, compression, and streaming behavior. Always benchmark on real payloads and target deployment environments.

## 3. JSON: Practical Default for Many HTTP APIs

JSON represents data using objects, arrays, strings, numbers, booleans, and `null`. It fits most business APIs serving web, mobile, or partners that already support JSON.

Example response when looking up an order:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "id": "ord_2048",
  "status": "confirmed",
  "total": {
    "amount": 250000,
    "currency": "VND"
  },
  "items": [
    {"sku": "SKU-51", "quantity": 2}
  ],
  "confirmedAt": "2026-11-20T08:30:00Z"
}
```

Here, `Content-Type: application/json` describes the format of the response body. HTTP status codes, headers, and business semantics must still be designed alongside the payload.

### Why Is JSON Often a Good Starting Choice?

1. Easy to code and debug with common HTTP tools.
2. Broadly compatible across browsers, mobile apps, backends, and observability systems.
3. Expresses nested business objects well.
4. Has JSON Schema and OpenAPI for describing, validating, and generating clients from contracts.
5. Does not require a separate code generator to read simple payloads.

### Limitations That Must Be Explicitly Designed

- **Numbers and precision:** JSON has a `number` type but does not enforce exact 64-bit integer semantics across languages. JavaScript `Number` accurately represents integers only up to `2^53 - 1`; for large IDs or monetary amounts requiring different precision, agree on representing them as strings or integers in the smallest currency unit.
- **Timestamps:** JSON has no native date/time type. Standardize on ISO 8601/RFC 3339 strings, precision, and time zone; for example `2026-11-20T08:30:00Z`.
- **Omitted fields and `null`:** these two cases can carry different semantics when creating or updating resources.
- **Duplicate keys:** JSON objects with repeated key names may be handled differently across libraries; APIs should reject or clearly specify behavior to avoid ambiguity.
- **Binary data:** embedding bytes with Base64 increases raw size by roughly one third before compression; transferring files separately is usually more sensible.
- **Schema is not business logic:** a schema validates structure, but cannot guarantee a customer has remaining credit or an order is eligible for confirmation.

**Choose JSON when:** clients are diverse, business payloads are moderate in size, easy reading/debugging matters, and no other integration standard is mandated.

## 4. XML: Suitable When Documents or Ecosystems Require It

XML represents data as a tree of elements and attributes. XML's strengths lie in its mature standards ecosystem: **namespaces**, XSD, document-processing technologies, numerous industry protocols/standards, and the ability to represent mixed text and structured content.

The same order information above can be represented in XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order xmlns="urn:example:orders:v1">
  <id>ord_2048</id>
  <status>confirmed</status>
  <total currency="VND">250000</total>
  <items>
    <item sku="SKU-51" quantity="2"/>
  </items>
  <confirmedAt>2026-11-20T08:30:00Z</confirmedAt>
</order>
```

The corresponding HTTP response can use `Content-Type: application/xml`. In XML, an attribute value such as `quantity="2"` is still **text at the syntax level**; XSD or the application processor specifies that it is a positive integer.

### Cases Where XML Has an Advantage

- Interoperating with SOAP/WSDL systems or partners that already have XSD contracts.
- Connecting under an industry standard whose specification mandates XML.
- Exchanging documents with nested elements, attributes, namespaces, and element ordering that matter.
- Leveraging XML/XSLT/XPath tooling when document/text processing requirements genuinely fit.

### Points to Watch Out For

XML typically has more markup characters than JSON and is more complex to implement; however, compression can significantly narrow the size difference. Namespaces must be resolved by **namespace URI**, not by arbitrary prefixes. XML structure should be validated using XSD or corresponding rules when required by the contract.

**XML security:** parsers must be configured securely—typically disabling DTDs and external entity loading when not needed—to prevent XXE and excessive entity expansion. Enforce limits on depth, size, and processing time; if using XML signatures, only use standards-compliant libraries and verification workflows, avoiding ad-hoc string concatenation for signing.

**Choose XML when:** a partner or industry standard requires it, or document structure, namespaces, and XML tooling bring clear value. Converting an existing XML contract to JSON does not automatically improve the integration.

## 5. Binary: Separating Structured Messages from Raw Files

"Binary data" is often used for **two different categories**; you need to distinguish them clearly because their API designs differ.

### 5.1. Binary Representation of Structured Data

Formats like **Protocol Buffers (Protobuf), CBOR, and Avro** encode structured records into byte sequences rather than JSON/XML text. They fit when strict schema control, throughput, message size, or continuous streaming is needed.

Example Protobuf contract equivalent to the order data:

```protobuf
syntax = "proto3";

package example.orders.v1;

message Order {
  string id = 1;
  Status status = 2;
  int64 total_amount_vnd = 3;
  repeated Item items = 4;
  string confirmed_at = 5;
}

message Item {
  string sku = 1;
  uint32 quantity = 2;
}

enum Status {
  STATUS_UNSPECIFIED = 0;
  STATUS_CONFIRMED = 1;
}
```

The `.proto` file defines field names, types, and **field numbers** so both sides encode and decode consistently. The transmitted payload is binary bytes, not the `.proto` snippet above. JSON and Protobuf can express similar information, though type rules, default values, and extensibility differ.

In a Protobuf contract, **reusing deleted field numbers** can corrupt the data interpretation of older clients; mark retired numbers with `reserved` and test cross-version compatibility. In Protobuf, certain scalar types under standard configurations behave differently regarding "absent" vs "default value"; design field presence explicitly when business rules require it.

**Common options:**

| Format | Suitable when | What to verify |
|---|---|---|
| **Protobuf** | Typed messages, polyglot clients, internal RPC/events | `.proto` governance, code generation, field numbers, evolution rules |
| **CBOR** | You want JSON-like data types in compact bytes; constrained devices or environments | Type/tag support, codecs, and schema/contract between both sides |
| **Avro** | Data pipelines, event streaming, integration with a schema registry | Writer/reader schema management and compatibility rules |

Do not choose binary **solely** for expected size reduction. Evaluate library overhead, log inspection and debugging tools, client support, and schema governance. For small, low-frequency messages integrated with many partners, JSON may yield lower total cost.

### 5.2. Raw Byte Files: Images, PDFs, Videos, and Downloads

A JPEG image or PDF is already binary content in its own format; normally there is no reason to convert it into JSON.

Example fetching a product image:

```http
GET /v1/products/sku_51/image HTTP/1.1
Accept: image/jpeg
```

```http
HTTP/1.1 200 OK
Content-Type: image/jpeg
Content-Length: 184320

[raw JPEG byte data]
```

`Content-Length` in the example is an illustrative size in bytes and is valid only when the exact length of the returned body is known. For large files, you can stream, support `Range`/`206 Partial Content` if the API design calls for it, or use a suitable file-transfer mechanism.

For uploads, you might use `PUT` with a direct `image/jpeg` body; if both the file and metadata are needed in one request, `multipart/form-data` is an option. Do not turn every file into a Base64 string inside JSON without a specific integration reason.

**Choose binary when:** the content is inherently a file, or there is clear justification around performance, throughput, and schemas for structured data. Both cases require separate design and testing.

## 6. Text: Simple, but Conventions Must Be Controlled

`text/plain` fits information that is genuinely plain text: descriptions, human-readable content, or certain simple responses in controlled environments. When a system needs multiple data fields with stable meanings, manually concatenating `key=value` or delimiting with `|` easily introduces escaping and extensibility bugs.

Example returning a plain-text message:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Request accepted by the system.
```

### CSV: A Special Case of Tabular Text

CSV is convenient for importing/exporting flat batch lists such as products, orders, or reports. An order batch might look like:

```csv
order_id,status,total_amount_vnd,confirmed_at
ord_2048,confirmed,250000,2026-11-20T08:30:00Z
ord_2049,confirmed,120000,2026-11-20T09:10:00Z
```

The typical media type is `text/csv; charset=utf-8`. However, CSV **has no built-in type system**: the string `250000` could be money, an identifier, or a count depending on the contract. You must publish column names and order, whether headers are present, delimiters, quoting rules, line endings, encoding, null representation, date/time format, and schema version.

In CSV, values containing commas, double quotes, or newlines must be properly quoted/escaped; **never split lines manually with `split(",")`**. When exporting CSV for spreadsheet applications, safely handle values that might be interpreted as formulas, such as values starting with `=`, `+`, `-`, or `@`, according to policy and the target software.

### Streaming Text Data

- **NDJSON / JSON Lines:** each line is a complete JSON value, convenient for streaming logs/events; you must publish line-ending conventions, per-line error handling, and the media type used (for example, `application/x-ndjson` is a common implementation convention).
- **Server-Sent Events (SSE):** the `text/event-stream` media type delivers server → client events over HTTP, with specific rules for `data:`, `event:`, and `id:` lines. This is a **text-based event protocol**; the payload inside `data:` can be a JSON string defined by the contract.
- **Plain text:** suited for direct human reading; if parsed by machines, the syntactic contract must be standardized rather than guessed from prose.

**Choose text when:** the content is inherently text, or you need flat tables and simple batches with agreed conventions. Use JSON/XML/Protobuf instead of CSV when you need nested arrays or objects, typed fields, and strict structural relationships.

## 7. Same Business Event, Four Different Representations

Suppose integrating systems need to exchange an **order confirmed** event with four fields: `orderId`, `status`, `totalAmountVnd`, and `confirmedAt`. The business meaning stays the same; only the representation contract changes.

**JSON — suitable for partner APIs needing readability:**

```json
{
  "orderId": "ord_2048",
  "status": "confirmed",
  "totalAmountVnd": 250000,
  "confirmedAt": "2026-11-20T08:30:00Z"
}
```

**XML — suitable when partners require an XML schema:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<orderConfirmed xmlns="urn:example:orders:events:v1">
  <orderId>ord_2048</orderId>
  <status>confirmed</status>
  <totalAmountVnd>250000</totalAmountVnd>
  <confirmedAt>2026-11-20T08:30:00Z</confirmedAt>
</orderConfirmed>
```

**Protobuf — typed contract for binary events:**

```protobuf
syntax = "proto3";

package example.orders.events.v1;

message OrderConfirmed {
  string order_id = 1;
  string status = 2;
  int64 total_amount_vnd = 3;
  string confirmed_at = 4;
}
```

The actual payload must be produced by an appropriate Protobuf encoder. The field definitions above are the **schema**, not the binary bytes sent over the network.

**CSV — suitable for batch exporting many flat events:**

```csv
order_id,status,total_amount_vnd,confirmed_at
ord_2048,confirmed,250000,2026-11-20T08:30:00Z
```

All four approaches still require agreement that `250000` means **250,000 VND**, `confirmed` is a valid order status value, and `confirmedAt` is a UTC timestamp. No format resolves semantics on its own.

### Recognizing What Cannot Be Arbitrarily Converted

Some XML payloads have mixed content, namespaces, attributes, and element ordering with distinct meaning; mechanically converting them to JSON can lose information. Conversely, a Protobuf schema may carry types, presence semantics, or default values that differ from JSON. CSV does not naturally represent nested order lines within each order. When format conversion is necessary, establish **explicit mapping rules** and run round-trip tests with representative data.

## 8. Advertising and Negotiating Formats over HTTP

HTTP uses headers to describe the **body being sent** and the **body desired in return**.

| Component | Who sends it? | Purpose |
|---|---|---|
| `Content-Type` | The party sending the body | Indicates the media type of the current body |
| `Accept` | Client | Indicates which media types the client accepts in the response |
| `Accept-Encoding` | Client | Indicates content codings/compression the client supports, such as `gzip` |
| `Content-Encoding` | The party sending an encoded body | Indicates which content coding/compression was applied to the body |
| `Vary` | Server response | Helps caches identify which request headers affect representation selection |

Example where the client accepts JSON, but can also read XML with lower preference:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json, application/xml;q=0.5
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
```

The server can choose JSON if supported. If the client **only** accepts `application/xml` while the endpoint only returns JSON, the server can respond with `406 Not Acceptable` to report that no suitable representation is available. When a client sends a payload with a `Content-Type` the server does not support, `415 Unsupported Media Type` is appropriate.

Example creating an order by sending JSON:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{"items":[{"sku":"SKU-51","quantity":2}]}
```

Request and response formats **can differ**, depending on the contract: an endpoint might accept `multipart/form-data` and return JSON describing the saved file. Both directions do not have to use the same format.

**Distinguishing compression from format:** `Content-Type: application/json` paired with `Content-Encoding: gzip` is still JSON after decompression; `gzip` does not turn JSON into a new binary schema. All parties involved must configure compression, decompressed size limits, and cache conditions appropriately.

If an API only supports JSON, stating that explicitly is usually simpler and more reliable than advertising multiple formats whose mappings are inconsistent.

## 9. Schemas and Compatibility Rules Are Long-Term Contracts

Format is only message syntax. The contract must describe **data structure and meaning**. Depending on the format, suitable tools differ:

| Format | Common contract/tooling | Changes requiring control |
|---|---|---|
| JSON | JSON Schema, OpenAPI | Renaming/retyping fields; adding required fields; changing enums, units, nullability |
| XML | XSD, WSDL, or industry XML standards | Namespaces, element order/types, attribute constraints |
| Protobuf | `.proto` and compatibility-checking tools | Changing field numbers, wire types, presence rules, enums |
| Avro | Avro schema, schema registry | Compatibility between writer schema and reader schema |
| CSV | Data dictionary, column versioning | Renaming/reordering columns, delimiters, types, and null representation |
| Custom text | Grammar and escaping rules | Delimiting, encoding, control characters |

For instance, renaming `totalAmountVnd` to `amount` without a transition period can break applications reading JSON. Keeping the field name identical while changing its unit from VND to thousands of VND can be **even more dangerous**, because the payload still parses successfully while carrying the wrong meaning.

Useful principles:

1. **Separate request and response schemas:** server-managed fields should not be inputs that clients set freely.
2. **Distinguish optional, required, and null:** specify whether omitting a field, sending `null`, or sending a default value differs.
3. **Define enums and evolution rules:** how do older clients behave when a new status value appears?
4. **Version the contract:** major changes require a migration plan, parallel support window, and consumer notice; URL versioning is just one technique and does not replace testing.
5. **Test realistically from the consumer side:** test old/new data, different parsers, Unicode characters, empty data, unknown fields, large numbers, time zone offsets, and deeply nested payloads.

## 10. Choosing a Format Based on Integration Needs

You can follow this decision order:

```mermaid
flowchart TD
  A["What data needs to be exchanged?"] --> B{"Raw byte file?"}
  B -->|Yes| C["Use the file's media type<br/>image/jpeg, application/pdf..."]
  B -->|No| D{"Documents/partners require XML?"}
  D -->|Yes| E["XML + schema/industry standard"]
  D -->|No| F{"Mostly flat tables<br/>in batches?"}
  F -->|Yes| G["CSV if conventions are locked"]
  F -->|No| H{"Throughput/size constraints<br/>and schema ecosystem?"}
  H -->|Yes| I["Evaluate Protobuf / CBOR / Avro<br/>with benchmarks and tooling"]
  H -->|No| J["JSON + OpenAPI/JSON Schema"]
```

This diagram is a **starting point for evaluation**, not an absolute rule. Priority shifts when partner contracts, device environments, or industry regulations already mandate a format.

### Application Scenarios

| Context | Starting choice | Why and conditions |
|---|---|---|
| API for web/mobile apps and new partners | **JSON** | Wide SDK support, easy debugging; still needs OpenAPI, auth, and clear error conventions |
| Integrating with SOAP systems or mandated XML invoice formats | **XML** | Preserves compatibility with XSD, namespaces, and partner workflows |
| Millions of inter-service events with existing schema registry and libraries | **Protobuf/Avro/CBOR**, depending on ecosystem | Measure throughput, codec overhead, payload size, and compatibility |
| Exporting daily transaction lists for an analytics system | **CSV** if flat, or a specialized format if the ecosystem requires it | Agree on columns, encoding, nulls, and values containing delimiters |
| Uploading and downloading receipt images or PDFs | **Raw binary** | Preserve media type, size limits, validation, and streaming |
| Continuous one-way notifications to browsers | **SSE (`text/event-stream`)** if suitable | Specify event data, reconnection handling, and event IDs |

### When Benchmarking Performance, What Should You Measure?

Use the same representative payload set to compare **bytes before and after compression**, end-to-end latency (p50/p95), serialization/deserialization CPU and memory, transfer speed over target networks, streaming efficiency, and cross-client compatibility error rates. Test data should include small objects, large arrays, optional fields, Unicode strings, and high-precision numbers.

Also evaluate operational costs: ability to inspect payloads when debugging errors, log searching, tracing, SDK update effort, and versioning maintenance. A format that is a few percent smaller but sharply increases integration time may not pay off for low-traffic APIs.

## 11. Security and Reliability Apply to Every Format

Regardless of format, **input from the network is untrusted data**. Common limits and safeguards are required:

- **Size, depth, and parser resource limits:** protect against malformed payloads, decompression bombs, huge arrays, and XML entity expansion.
- **Verify actual content:** do not blindly trust file extensions or client-supplied `Content-Type`; inspect actual file formats when application risk demands it.
- **Authentication, authorization, TLS:** no data format replaces permission checks and transport protection.
- **Filter sensitive data:** human-readable JSON does not mean raw bodies should be logged verbatim; binary payloads can also contain PII and secrets.
- **Encryption and signatures:** if payloads must be signed, define byte representation/canonicalization and processing order so all parties verify identically; do not sign JSON/XML strings that are arbitrarily reformatted.
- **Contract-based error handling:** distinguish syntax/type errors from business rule violations; return HTTP status codes, stable error codes, and schema-backed error representations. JSON APIs can use `application/problem+json` when adopting Problem Details.
- **Compatibility and observability:** track schema/version, correlation IDs, and parse/validation failure metrics; avoid failing silently on unknown fields.

Reliability also depends on designing **retries, idempotency, timeouts, pagination/streaming, and conflict control**, not just byte count or payload format. For example, choosing Protobuf will not stop a client from creating duplicate orders if it retries a `POST` request without an idempotency key.

## 12. Format Decision Exercise

Choose a starting format and explain your reasoning for each scenario:

1. An inventory management application provides a stock-lookup API for a website and mobile app.
2. An enterprise sends invoices to a partner under an XSD contract whose structure cannot change.
3. A platform ingests high-frequency sensor data between internal services and already runs a schema management system.
4. A system needs to export two million flat sales report rows to an ETL tool that only accepts CSV.
5. An application allows users to upload 15 MB receipt images.
6. A team proposes switching an order API from JSON to Protobuf because "it will definitely be faster," without any measurements yet.

**Suggested answers:**

1. **JSON** with OpenAPI/JSON Schema because of diverse clients and typical business payloads; still requires pagination, auth, and a clear error format.
2. **XML** matching the agreed XSD and namespaces to guarantee interoperability.
3. **Evaluate a schema-backed binary format** such as Protobuf or Avro, benchmark with realistic data, and verify compatibility rules.
4. **CSV** with a contract covering column names/order, encoding, nulls, quoting, and batch/stream file transfer.
5. **Raw image bytes** using an appropriate media type or multipart upload, with file-type validation, size limits, and storage controls; avoid Base64 in JSON unless needed.
6. **Insufficient basis to switch:** measure compressed size, parsing CPU, p95 latency, and implementation cost before deciding. JSON may already meet all requirements.

When choosing a data exchange format, start from **data characteristics, integrator capabilities, and contract constraints**, then evaluate schemas, compatibility, security, and performance against verifiable requirements. Format is part of a long-term API contract: the right choice lets two systems evolve independently while sharing the exact same data meaning.
