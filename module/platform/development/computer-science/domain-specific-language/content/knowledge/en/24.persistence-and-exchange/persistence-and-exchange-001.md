# Text Formats

## 1. What is a text format?

In data storage and exchange systems, a **text format** defines how information is represented as a sequence of characters so that humans can read and edit it or tools can parse it. A text file may contain prose, configuration, structured data, source code, logs, or messages exchanged between services.

For example, the same customer information can be represented as plain text:

~~~text
id: 42
name: An
active: true
~~~

or JSON:

~~~json
{
  "id": 42,
  "name": "An",
  "active": true
}
~~~

or XML:

~~~xml
<customer>
  <id>42</id>
  <name>An</name>
  <active>true</active>
</customer>
~~~

All three approaches can convey the same information, but their structure, data type rules, extensibility, and processing differ.

A text format is more than just a file extension. It includes at least:

- Character set and how bytes are encoded into characters.
- Syntax and structural rules.
- How strings, numbers, Booleans, null, and binary data are represented.
- Escaping and delimiter rules.
- How optional fields, default values, and ordering are represented.
- Validation or schema rules.
- Compatibility conventions across versions.

In a DSL, a text format may be the source syntax, configuration files, schema files, documentation, logs, or an interchange protocol. Choosing the right format directly affects readability, integration, testing, and data maintainability.

## 2. Plain text and structured text

### 2.1 Plain text

Plain text is a sequence of characters that does not require a complex built-in data structure. For example:

~~~text
The service started successfully.
Retry count: 3
~~~

Advantages:

- Easy to read with basic editors.
- Easy to search with command-line tools.
- Minimal dependency on specialized software.
- Convenient for logs, documentation, and notes.

Limitations:

- Does not self-describe data types.
- No uniform field structure.
- Tools need custom conventions to split and interpret the content.
- Prone to ambiguity if the format evolves ad hoc.

### 2.2 Structured text

Structured text uses syntax rules to represent data as fields, arrays, objects, elements, or relationships.

For example:

~~~json
{
  "service": "billing",
  "retryCount": 3,
  "enabled": true
}
~~~

A parser can construct the corresponding data structure instead of manually splitting each line.

Structured text is well suited for:

- Configuration files.
- API requests and responses.
- Schemas and metadata.
- Data exchanged between services.
- ASTs or intermediate representations.
- Files describing workflows and policies.

### 2.3 Format does not equal semantics

JSON can represent an object, but it does not inherently define the business meaning of the `retryCount` field. A schema or API documentation must specify what that field means, which types are accepted, and what range of values is valid.

Similarly, a parser can confirm that XML is syntactically valid, but it cannot prove that the content satisfies domain rules. It is necessary to distinguish:

1. Valid bytes according to the encoding.
2. Valid text according to the format syntax.
3. Valid structure according to the schema.
4. Valid data according to semantic and business rules.

Succeeding at one step does not automatically prove that subsequent steps also succeed.

## 3. From bytes to characters

Files are stored as bytes. To read them correctly, a program must know how to decode bytes into characters.

~~~text
File bytes
   |
   v
Character encoding
   |
   v
Unicode text
   |
   v
Tokenizer / Parser
   |
   v
Structured data
~~~

If the encoding is misinterpreted, the content may exhibit corrupted characters even though the bytes were read successfully.

### 3.1 Character set and encoding

Unicode defines code points for characters. An encoding specifies how those code points are represented as bytes.

Common encodings:

- UTF-8.
- UTF-16.
- UTF-32.
- Some legacy encodings such as Windows-1252 or Shift_JIS.

UTF-8 is a popular choice for text exchange files because it supports all of Unicode and is widely compatible across systems.

### 3.2 UTF-8

UTF-8 uses one to four bytes per Unicode code point. ASCII characters use the same byte values as ASCII, providing compatibility with many legacy tools.

For example, the string:

~~~text
Hello
~~~

can be encoded using the corresponding ASCII bytes. Vietnamese characters with diacritics require more bytes than an ASCII character.

One must never assume that one character always equals one byte. This affects:

- Offset calculation.
- String slicing.
- Length counting.
- Parser error positioning.
- Field size limits.

### 3.3 UTF-8 BOM

Some files begin with a UTF-8 Byte Order Mark (BOM), a special byte sequence indicating the encoding. UTF-8 does not need a BOM to determine byte order, yet some software still adds a BOM.

When exchanging files, it is necessary to agree on:

- Whether a BOM is accepted.
- Whether the parser strips the BOM at the start of a file.
- Whether the writer emits a BOM.
- Whether the BOM might be mistaken for the first character of the content.

One should not arbitrarily strip all zero-width or special characters from a file. Only handle the BOM according to the defined encoding and position.

### 3.4 Unicode normalization

A character may have multiple visually equivalent code point representations. For example, an accented letter may be a precomposed code point or a base letter combined with a diacritic mark.

Unicode normalization provides forms such as NFC and NFD. If a system compares names, keys, or identifiers, it must specify whether normalization is performed.

One should not automatically normalize all text content upon saving if preserving the original bytes or spelling is required. For identifiers, normalization can be performed in an explicit step while keeping the source spelling separately.

## 4. Lines, line endings, and whitespace

Operating systems and tools may use different line-ending conventions:

- LF: line feed, common on Unix-like systems.
- CRLF: carriage return + line feed, common on Windows.
- CR: an older convention on some systems.

A file can undergo wholesale changes just because a tool converts line endings. This produces large diffs even though the logical content has not changed.

### 4.1 Line ending policy

A project should specify line endings and use editor settings or repository attributes to maintain consistency. Parsers should generally accept the line-ending forms supported by the format, while formatters or writers can normalize the output.

### 4.2 Trailing newline at end of file

Some tools expect text files to end with a newline. This is a useful convention for diffs, shells, and many editors. However, the parser needs to specify whether a trailing newline is required or optional.

### 4.3 Tabs and spaces

In YAML, indentation with spaces has syntactic meaning and tabs cannot be used interchangeably at will. In JSON, whitespace outside strings generally does not affect structure. In CSV, whitespace around values can be actual data.

One should not trim all values when parsing unless the format specifies it. For example, the string `" An "` may differ from `"An"`.

### 4.4 Significant and insignificant whitespace

The parser must distinguish:

- Whitespace between tokens, which can be ignored.
- Whitespace inside strings, which must be preserved according to escaping rules.
- Leading/trailing whitespace in YAML block scalars, which may be significant.
- Whitespace in CSV fields, which may be part of the content.
- Indentation, which can represent structure in YAML or indentation-sensitive DSLs.

## 5. Escaping and representation of special characters

Text formats need ways to represent quotes, delimiters, newlines, and control characters.

### 5.1 Escaping in JSON

JSON uses double quotes for strings. Certain characters must be escaped:

~~~json
{
  "message": "He said: \"Hello\"\nNext line",
  "path": "C:\\data\\file.txt"
}
~~~

Common escapes include:

- Quote: `\"`
- Backslash: `\\`
- Newline: `\n`
- Tab: `\t`
- Carriage return: `\r`
- Unicode escape: `\uXXXX`

JSON strings do not allow all control characters to appear directly. Serializers must escape properly instead of performing manual string concatenation.

### 5.2 Escaping in XML

In text nodes and attributes, certain characters have special meanings:

- `&`: `&amp;`
- `<`: `&lt;`
- `>`: `&gt;` in cases where needed
- Quotes in attributes: `&quot;` or the appropriate quote form

Example:

~~~xml
<message>R&amp;D uses &lt;DSL&gt;</message>
~~~

XML should not be escaped via multi-step manual string replacement because doing so can double-escape or miss attribute contexts.

### 5.3 Escaping in CSV

If a field contains a delimiter, newline, or quote, CSV requires quoting rules. A field containing quotes is typically enclosed in double quotes, with internal quotes doubled.

~~~csv
id,description
1,"Contains a comma, and a ""quoted"" word"
2,"Line one
Line two"
~~~

### 5.4 Context-specific escaping

Escaping is context-dependent. Escaping for JSON does not substitute for escaping for HTML, SQL, XML, or shell. When data passes through multiple layers, each layer needs its own serializer.

For example, a JSON string embedded in HTML requires handling both JSON serialization and HTML context safety rules. There is no single generic escape function suitable for everywhere.

## 6. JSON

JSON (JavaScript Object Notation) is a widely used structured text format for APIs, configuration, and data interchange.

### 6.1 JSON data types

JSON has:

- Object.
- Array.
- String.
- Number.
- Boolean `true`/`false`.
- Null.

Example:

~~~json
{
  "id": 42,
  "name": "An",
  "active": true,
  "tags": ["gold", "verified"],
  "address": null
}
~~~

### 6.2 Advantages

- Relatively concise syntax.
- Parsers and serializers exist in many languages.
- Well suited for web APIs.
- Supports nested objects and arrays.
- Easy to process with common tools.

### 6.3 Limitations

- No comments in standard JSON.
- No dedicated date/time type.
- No dedicated binary syntax.
- Numbers do not carry units or exact business numeric types.
- Schemas and validation require an additional mechanism.
- Duplicate object keys may be handled differently across parsers.

### 6.4 Duplicate keys

A JSON object is practically used as a set of key/value pairs. However, some parsers accept duplicate keys and pick the first or last value, while other parsers may reject them.

Example:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

This is dangerous data if components in a system interpret it differently. The system must specify rejecting duplicate keys or handling them according to a consistent policy.

### 6.5 JSON Schema

JSON Schema describes the structure and constraints of JSON:

~~~json
{
  "type": "object",
  "required": ["id", "name"],
  "properties": {
    "id": { "type": "integer" },
    "name": { "type": "string" },
    "active": { "type": "boolean" }
  },
  "additionalProperties": false
}
~~~

A schema can describe types, required fields, bounds, patterns, and nested structures. However, a schema does not by itself prove all complex business rules.

### 6.6 Numbers and precision

JSON has a single general number syntax. A parser may map it to integer, decimal, or floating point depending on the implementation.

For currency or exact data, the target type and parsing method must be clearly specified. One should not assume all JSON numbers are safe when loaded into binary floating point.

## 7. XML

XML (Extensible Markup Language) represents data as elements with opening/closing tags, attributes, and content.

Example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<order id="1001">
  <customer>An</customer>
  <items>
    <item sku="A-1" quantity="2"/>
    <item sku="B-4" quantity="1"/>
  </items>
</order>
~~~

### 7.1 Characteristics

- Clear hierarchical structure.
- Supports namespaces.
- Has attributes and elements.
- Can use DTD or XML Schema.
- Supported by many long-standing integration systems.

### 7.2 Elements and attributes

Information can be represented as elements or attributes. A consistent convention must be chosen.

Example:

~~~xml
<customer id="42">
  <name>An</name>
</customer>
~~~

`id` is an attribute; `name` is an element. Schemas and data contracts should specify where each field belongs.

### 7.3 Namespaces

Namespaces help distinguish identical names coming from different vocabularies:

~~~xml
<a:order xmlns:a="urn:example:account">
  <a:id>42</a:id>
</a:order>
~~~

The prefix `a` is only an alias within the document. The identity of an XML name depends on the namespace URI and local name, not just the prefix string.

### 7.4 Well-formed and valid

Well-formed XML follows basic syntax: properly nested tags, quoted attributes, a single root element, and related rules.

Valid XML is a document that satisfies the applied DTD or schema. A well-formed document can still be invalid according to the schema.

### 7.5 XSD

XML Schema Definition (XSD) describes elements, attributes, data types, cardinality, and constraints. XSD is useful when a strict contract between multiple systems is needed.

### 7.6 XML parser security

XML parsers must be configured securely. External Entities (XXE) can cause a parser to access internal files or network resources via entity references if the feature is not controlled.

For untrusted data:

- Disable external general entities if not needed.
- Disable external parameter entities and external DTD loading if not needed.
- Limit document size and depth.
- Do not automatically load schemas from untrusted sources.
- Use an up-to-date and explicitly configured parser.

## 8. YAML

YAML is a text data format commonly used for configuration because of its readable indentation-based syntax.

Example:

~~~yaml
service:
  name: billing
  enabled: true
  retry:
    count: 3
    delay: 5s
  endpoints:
    - https://api.example.test
    - https://backup.example.test
~~~

### 8.1 Data types

YAML can represent scalars, sequences, and mappings. Parsers may infer types for numbers, Booleans, null, and certain other scalar forms depending on the version/specification.

This can cause surprises if the author intended a string but the parser interprets it as another type. For sensitive values, explicit quoting should be used.

### 8.2 Indentation

Indentation determines nested structure. Use spaces consistently; tabs are not a valid substitute for indentation in YAML.

### 8.3 Anchors and aliases

YAML supports anchors and aliases for reusing structures:

~~~yaml
defaults: &defaults
  timeout: 10s
  retries: 3

serviceA:
  <<: *defaults
  name: A
~~~

Merge key support and certain specific behaviors may depend on the version or implementation. When exchanging across multiple parsers, actual compatibility should be verified.

### 8.4 YAML and deserialization safety

Some historical YAML libraries allow constructing objects via tags or invoking special constructors. When parsing untrusted files, safe loading mode must be used, allowed tags must be restricted, and deserializing into arbitrary classes must be avoided.

### 8.5 YAML suitability for configuration

YAML is easy to read for multi-level configurations, yet significant whitespace and certain implicit typing rules can make data hard to predict. If a simpler, less surprising format that parses consistently is needed, JSON or TOML may be more suitable.

## 9. TOML

TOML (Tom's Obvious Minimal Language) aims for readable configuration files with explicit tables and key-value pairs.

Example:

~~~toml
title = "Billing service"
enabled = true
retry_count = 3

[database]
host = "db.example.test"
port = 5432

[[workers]]
name = "primary"
threads = 4

[[workers]]
name = "secondary"
threads = 2
~~~

### 9.1 Characteristics

- Explicit key-value pairs.
- Tables declared with sections.
- Arrays and arrays of tables.
- Specific data type rules.
- Often well suited for application configuration.

### 9.2 TOML vs. YAML/JSON

TOML is less flexible than YAML for some complex structures, but is often easier to read for configuration files with relatively stable schemas. JSON is popular in APIs; TOML is often chosen for human-edited configuration files.

## 10. CSV and tabular data

CSV (Comma-Separated Values) represents data in rows and columns:

~~~csv
customer_id,name,active
42,An,true
43,Binh,false
~~~

CSV is common in tabular data exchange, spreadsheets, and import/export.

### 10.1 CSV lacks rich built-in data types

CSV primarily stores fields as text. An external schema or contract must specify:

- Which columns are integer, decimal, date, or Boolean.
- Which columns are allowed to be empty.
- Encoding.
- Delimiter.
- Quote character.
- Escape rules.
- Whether a header is required.
- How null is represented.

### 10.2 Delimiter

The name CSV does not guarantee that a comma is always the separator. Some systems use a semicolon or tab depending on locale and convention. The format must clearly specify the delimiter.

### 10.3 Quoting

Fields containing delimiters, quotes, or newlines must be properly quoted:

~~~csv
id,comment
1,"A value, with comma"
2,"A ""quoted"" phrase"
~~~

One should not parse CSV by splitting strings on commas. That fails when a field contains a delimiter inside quotes.

### 10.4 Null and empty string

CSV generally does not distinguish null from an empty string universally. An empty field may mean an empty string, null, missing data, or a default value depending on the contract.

If distinction is needed, an explicit convention must be defined, such as a dedicated sentinel with proper escaping or schema metadata.

### 10.5 CSV formula injection

When opening CSV in a spreadsheet, fields starting with certain characters such as equals, plus, minus, or `@` may be interpreted as formulas depending on the application.

If exporting user-controlled data to CSV to be opened in a spreadsheet, safe handling for potential formula values must be considered. Adding CSV quotes does not always prevent spreadsheets from evaluating formulas.

The policy must be chosen based on the receiving application and must avoid silently altering data.

## 11. JSON Lines and streaming formats

JSON Lines (JSONL or NDJSON) stores each JSON record on a single line:

~~~text
{"id":1,"event":"created"}
{"id":2,"event":"updated"}
{"id":3,"event":"deleted"}
~~~

### 11.1 Advantages

- Can be processed record by record.
- Well suited for logs and event streams.
- Easy to append data.
- Can process large files without loading the entire file into a single JSON array.
- Easy to partition by line.

### 11.2 Limitations

- Each line must be a complete JSON value per JSONL conventions.
- A malformed record can affect how reading continues.
- Handling of newlines and blank lines must be defined.
- No common envelope structure unless specified by the schema.

### 11.3 Streaming parsers

For large files, a streaming parser reads record by record or event by event instead of building the entire object graph in memory.

A pipeline:

~~~text
Input stream
    |
    v
Decoder
    |
    v
Incremental parser
    |
    v
Record validation
    |
    v
Consumer
~~~

Streaming is well suited for logs, large data, and continuous processing pipelines. It is necessary to limit record sizes, handle mid-stream errors, and define behavior when a connection drops.

## 12. Other text formats

### 12.1 INI

INI typically uses sections and key-value pairs:

~~~ini
[database]
host=db.example.test
port=5432

[service]
enabled=true
~~~

INI is simple and readable but has many parser variants. Comments, quoting, duplicate keys, type coercion, and duplicate section handling must be specified.

### 12.2 Properties

Java Properties typically use key-value pairs:

~~~properties
service.name=billing
retry.count=3
feature.enabled=true
~~~

This format is well suited for simple configuration. Note escaping rules, encoding, and differences between ways of reading properties files.

### 12.3 Markdown

Markdown is suited for documentation, guides, and lightly structured content:

~~~markdown
# Service configuration

The service retries failed requests up to three times.

- Timeout: 5 seconds
- Enabled: true
~~~

Markdown is not a strictly schema-constrained data format. If machine-readable data extraction is needed, front matter or a separate configuration file with a clear contract should be used.

### 12.4 Custom DSL formats

A DSL can define its own text syntax to stay close to the domain language:

~~~text
policy "Gold customer"
  when customer.tier == GOLD
  then discount 10 percent
~~~

A custom DSL expresses business logic naturally, yet requires a lexer, parser, versioning, diagnostics, and documentation. Do not create a new DSL if JSON, YAML, or TOML already meets the needs.

## 13. Comparing common formats

| Format | Structure | Readability/Editability | Schema/Validation | Common use cases |
|---|---|---|---|---|
| Plain text | Convention-based | Very easy | Must be self-defined | Logs, notes, prose |
| JSON | Object/array | Easy | JSON Schema | APIs, data interchange |
| XML | Element/tree | Relatively verbose | DTD/XSD | System integration, schema-backed documents |
| YAML | Mapping/sequence | Easy but indentation-sensitive | Custom schema or validator | Configuration |
| TOML | Table/key-value | Easy | Custom validator | Application configuration |
| CSV | Rows/columns | Easy for simple tables | External schema | Tabular import/export |
| JSONL | Line-delimited records | Easy | Per-record schema | Logs, events, streaming |
| Markdown | Document content | Very easy | Loose | Documentation |
| INI | Section/key-value | Easy | Usually implementation-dependent | Simple configuration |

There is no single best format for every situation. The choice depends on data structure, who edits it, size, compatibility requirements, and the tooling ecosystem.

## 14. Schema and validation

A parser only validates syntax. A schema defines the allowed shape of data; semantic validation checks deeper constraints.

JSON example:

~~~json
{
  "service": "billing",
  "retryCount": -1
}
~~~

A JSON parser accepts this syntax. A schema can require `retryCount` to be a non-negative integer:

~~~json
{
  "type": "object",
  "properties": {
    "service": { "type": "string" },
    "retryCount": {
      "type": "integer",
      "minimum": 0
    }
  },
  "required": ["service", "retryCount"]
}
~~~

### 14.1 Multi-layer validation

A data validation pipeline:

1. Decode bytes according to the encoding.
2. Parse syntax.
3. Validate schema.
4. Convert to the domain model.
5. Check business invariants.
6. Check permissions and environmental conditions if needed.

Each layer needs distinct diagnostics so users know whether the error lies in encoding, syntax, schema, or business logic.

### 14.2 Required and nullable

A field may be required to appear yet still allow a `null` value. Conversely, a field may be optional, yet if present it must have a non-null value.

These two properties must be described separately:

- Presence: must the field appear?
- Nullability: if present, can the field be null?

### 14.3 Default values

A schema or application may apply a default when a field is absent. It must be specified whether a default applies when a field is explicitly null. Missing and null should not be conflated automatically.

## 15. Compatibility design and schema evolution

Data often outlives a single application version. Therefore, a format needs an evolution strategy.

### 15.1 Adding fields

A new version adds:

~~~json
{
  "id": 42,
  "name": "An",
  "preferredLocale": "vi-VN"
}
~~~

If older consumers ignore unknown fields, the change can be forward-compatible under that contract. If consumers reject unknown fields, the change can cause errors.

### 15.2 Removing or renaming fields

Removing a field can leave older consumers missing data. Renaming a field can break the contract unless aliases or migration are supported.

A strategy:

1. Add the new field.
2. During the transition period, read both old and new names.
3. Writers begin writing the new name.
4. Monitor that consumers have migrated.
5. Discontinue support for the old name in an appropriate major version.

### 15.3 Changing types

Changing an integer to a string or changing units from seconds to milliseconds can be a breaking change even if the data still parses.

One should not rely solely on whether a parser accepts the data to conclude compatibility.

### 15.4 Version in payload

An explicit version can be added:

~~~json
{
  "schemaVersion": 2,
  "id": 42,
  "name": "An"
}
~~~

Versioning helps select the appropriate migration or parser. It is necessary to specify whether the version belongs to the schema, message, or application contract.

### 15.5 Reader and writer compatibility

This can be analyzed as:

- Backward compatibility: a new reader can read old data.
- Forward compatibility: an old reader can handle new data according to conventions.
- Full compatibility: both directions are supported.

The outcome depends on policies for unknown fields, defaults, required fields, enum values, and null representation.

## 16. Canonicalization and text stability

Two files can represent the same data yet differ in key order, whitespace, or line endings.

JSON example:

~~~json
{"a":1,"b":2}
~~~

and:

~~~json
{
  "b": 2,
  "a": 1
}
~~~

They may be structurally equivalent under the JSON object contract, even though the bytes differ.

### 16.1 Canonical form

Canonicalization transforms data into a standard representation according to deterministic rules, such as:

- Sorting keys.
- Normalizing encoding.
- Standardizing escapes.
- Standardizing numbers and decimal signs.
- Standardizing line endings.
- Removing insignificant whitespace.

There is no single canonical form for all formats. A canonicalization specification or algorithm appropriate to the format and purpose must be used.

### 16.2 Hashes and digital signatures

Hashes are computed over bytes. If two files differ in bytes yet share the same structure, their hashes can still differ.

If data must be signed by semantics rather than raw bytes, the system must canonicalize according to an agreed rule before hashing and signing.

One must not arbitrarily reorder or normalize data before verifying a signature if the signing algorithm specifies a different byte representation. Canonicalization discrepancies can invalidate signatures or create verification vulnerabilities.

### 16.3 Stable serialization

Stable serialization is useful for:

- Cache keys.
- Snapshot tests.
- Version control.
- Content-addressed storage.
- Digital signatures.

Writers should use deterministic field ordering and number formatting if the system relies on byte comparison.

## 17. Safe persistence of text files

When writing files, avoid producing partially written files if a process stops midway.

### 17.1 Atomic write

A common strategy:

1. Write the new content to a temporary file on the same filesystem.
2. Flush data according to durability requirements.
3. Close the file.
4. Rename or replace the target file using an atomic mechanism supported by the filesystem.

~~~text
write temp file
      |
      v
flush / close
      |
      v
atomic replace
      |
      v
new file visible
~~~

Atomic rename does not guarantee identical semantics across all systems. One must understand the filesystem, permissions, and durability requirements of the application.

### 17.2 Overwriting and backups

If data is critical, backups, version history, or transactions may be needed. One should not assume a write operation always completes entirely or leaves nothing changed.

### 17.3 Concurrent writers

Two processes writing to the same file can cause lost updates. Locks, version-based compare-and-swap, atomic replace, or a storage service managing concurrency may be needed.

### 17.4 File encoding and metadata

Writers should explicitly specify:

- Encoding.
- BOM policy.
- Line endings.
- Trailing newline at end of file.
- File permissions.
- Content type if exchanged over a network.

These values should not be left to depend accidentally on the runtime environment.

## 18. Network exchange and Content-Type

When sending text over HTTP, `Content-Type` indicates the media type of the content.

Example:

~~~http
Content-Type: application/json
~~~

Or:

~~~http
Content-Type: application/xml
~~~

For plain text:

~~~http
Content-Type: text/plain; charset=utf-8
~~~

### 18.1 Content-Type and file extensions

Extensions like `.json` or `.xml` are only hints. Actual content and `Content-Type` must be consistent. User-supplied file extensions should not be trusted as proof that the content is safe or properly formatted.

### 18.2 Charset

If a protocol allows or requires a charset, the encoding must be declared accurately. UTF-8 is a common choice. Clients and servers must handle bytes and headers correctly.

### 18.3 Content negotiation

A client can send `Accept` to describe desired formats:

~~~http
Accept: application/json, application/xml;q=0.8
~~~

The server selects an appropriate representation or reports unsupported. Format selection must not alter the semantics of the resource.

### 18.4 Compression

Text can be compressed during transmission to reduce bandwidth. `Content-Encoding` such as `gzip` describes the compression layer. Decompressed size must be limited to prevent resource exhaustion.

## 19. Performance and streaming

Text formats are easy to inspect, yet can consume significant CPU and memory when parsing or serializing.

### 19.1 DOM-style parsing

A parser can build the entire object tree in memory. This is convenient when data is moderate in size and random access is needed.

### 19.2 Event-based or streaming parsing

A parser reads incrementally and emits events or records. This is suitable for large files or continuous data streams.

### 19.3 Buffering

Buffering reduces the number of small I/O operations but requires size limits. A streaming parser does not mean it is immune to attacks via an excessively large record or overly deep nesting.

### 19.4 Backpressure

In a streaming pipeline, a producer must regulate its rate when the consumer processes slowly. Otherwise, queues can grow unbounded and exhaust memory.

### 19.5 Parser limits

Consider configuring:

- Maximum file size.
- Maximum string/field size.
- Maximum number of elements.
- Maximum nesting depth.
- Number of entities or references.
- Parse timeout.
- Number of accumulated errors.

Limits must match the actual workload and be explicitly configured.

## 20. Security when reading and writing text formats

Text can originate from users, external services, or downloaded files. Parsers and consumers must treat input as untrusted data.

### 20.1 Injection

If text data is embedded into another context without proper serialization, it can cause:

- SQL injection.
- HTML/script injection.
- XML injection.
- Shell injection.
- Log forging.

The right solution is to use parameterized APIs or context-appropriate serializers rather than arbitrary string concatenation.

### 20.2 XML External Entity

XXE can arise when an XML parser processes external entities unsafely. Disable unnecessary features and limit resources.

### 20.3 YAML deserialization

Do not use an unsafe loader for untrusted files. Allow only required types and tags.

### 20.4 JSON resource exhaustion

Deeply nested JSON, huge strings, or massive numbers of elements can exhaust resources. Parser limits are needed.

### 20.5 CSV formula injection

User-supplied values can be executed by spreadsheets as formulas. An export policy appropriate for the consumer is needed.

### 20.6 Paths and filenames

If a text format contains paths, do not concatenate untrusted paths directly into storage directories. Normalize, check for traversal, and restrict accessible regions.

### 20.7 Log injection

Newlines or control characters in fields can forge new log lines. Loggers should use structured logging or encode values by convention.

## 21. Choosing the right format

Start from the needs of the data and its users.

### 21.1 Questions to answer

- Is the data a document, configuration, table, or message?
- Who produces and who reads it: humans, machines, or both?
- Is a strict schema required?
- Are comments needed?
- Is the data deeply nested?
- Is streaming or appending required?
- Must field order be preserved?
- Is it necessary to represent null, missing, binary, or timestamps?
- Is long-term compatibility across multiple versions needed?
- Is canonicalization required for hashing or signing?
- Are there special security requirements?

### 21.2 Selection suggestions

| Need | Suitable format | Reason |
|---|---|---|
| Common web API | JSON | Broad support, objects/arrays |
| Readable multi-level configuration | YAML | Concise syntax, nested structure |
| Simple application configuration | TOML | Explicit tables and data types |
| System integration needing XML schema | XML | Namespaces and XSD |
| Tabular data import/export | CSV | Simple and spreadsheet-compatible |
| Large record-based logs/events | JSONL | Line-by-line processing, convenient append |
| User guides/documentation | Markdown | Easy to read and lightly structured |
| Simple text logs | Plain text | Easy to search and inspect |

These are suggestions, not mandatory rules. An API might use XML due to a partner contract; a configuration file might use JSON if tooling requires a strict format.

### 21.3 Do not choose a format just for brevity

A format with fewer characters is not necessarily easier to maintain. Balance readability, parser behavior, schema, ecosystem, security, and compatibility.

### 21.4 Avoid creating unnecessary custom formats

A custom format may be appropriate when a DSL needs domain-specific syntax. However, it incurs costs:

- Lexer/parser.
- Formatter.
- Schema or validation.
- Tooling.
- Documentation.
- Versioning.
- Migration.
- Interoperability.

If an existing format meets the requirements, using a standard format usually reduces integration costs.

## 22. Text formats in a DSL

A DSL system may use multiple formats at different layers:

| Layer | Format example | Purpose |
|---|---|---|
| Source language | Custom DSL, YAML, or JSON | Users describe logic |
| Configuration | TOML, YAML, JSON | Configure compiler/runtime |
| Schema | JSON Schema, XSD | Validate data structure |
| Intermediate exchange | JSON, XML, Protobuf text view | Exchange models |
| Documentation | Markdown | Guides and specifications |
| Logs | Plain text, JSONL | Operational monitoring |
| Diagnostics | JSON or LSP payload | Report errors to tooling |

### 22.1 Do not mix layers

A compiler configuration file does not have to use the same format as the DSL source. An API exchanging semantic models also does not have to use the syntax written by DSL authors.

Each layer has its own users and requirements. Separating them makes it possible to change exchange formats without changing the source grammar.

### 22.2 Symmetric parsers and serializers

If a system supports both reading and writing the same format, it must define:

- Does parsing preserve order?
- Does serialization preserve comments?
- Are unknown fields preserved or dropped?
- Are defaults written out?
- Are null and missing distinguished?
- Do numbers preserve precision and notation?

Not every parser and serializer round-trips verbatim. Distinguish semantic round-trip from textual round-trip.

### 22.3 Round-trip

Semantic round-trip:

\[
parse(serialize(model)) \equiv model
\]

Textual round-trip is stronger:

\[
serialize(parse(text)) = text
\]

The textual round-trip condition is harder because serializers may normalize whitespace, key order, or escapes. If preserving user comments and formatting is needed, a concrete syntax tree or lossless parser may be required.

## 23. Process for designing an exchange format

When designing or selecting a text format, one can follow:

1. **Identify the purpose:** configuration, source, documentation, table, log, or API.
2. **Identify consumers:** humans, internal programs, partners, or third-party tools.
3. **Select a standard format:** evaluate JSON, XML, YAML, TOML, CSV, JSONL, or a custom DSL.
4. **Lock down encoding:** typically UTF-8; specify BOM and Unicode normalization.
5. **Define syntax:** escaping, newlines, delimiters, indentation, and duplicate keys.
6. **Define schema:** fields, types, required, nullable, defaults, and bounds.
7. **Define versioning:** how to add, remove, rename, and change types.
8. **Define canonicalization:** if hashes, signatures, or stable diffs are needed.
9. **Define security:** parser limits, safe loading, injection, and access control.
10. **Define transport:** `Content-Type`, charset, compression, and streaming.
11. **Write examples and tests:** valid data, invalid data, Unicode, escapes, and old versions.
12. **Document the contract:** specify what parsers and writers must guarantee.

A good format must be clear enough for two independent implementations to read and write the same data without guessing implicit conventions.

## 24. Comprehensive example: exchanging service configuration

Suppose a DSL manages the configuration of a service:

~~~text
service billing {
  retry_count = 3
  timeout = 5 seconds
  enabled = true
}
~~~

Semantic model:

~~~text
ServiceConfig {
  name: String
  retryCount: Integer
  timeout: Duration
  enabled: Boolean
}
~~~

### 24.1 JSON representation

~~~json
{
  "schemaVersion": 1,
  "name": "billing",
  "retryCount": 3,
  "timeout": {
    "value": 5,
    "unit": "seconds"
  },
  "enabled": true
}
~~~

JSON has no dedicated `Duration` type, so the contract represents `Duration` as an object with `value` and `unit`.

### 24.2 YAML representation

~~~yaml
schemaVersion: 1
name: billing
retryCount: 3
timeout: 5s
enabled: true
~~~

Here `timeout` uses a scalar form `5s`. The parser needs a schema or domain converter to convert it into `Duration`.

### 24.3 CSV representation

~~~csv
name,retry_count,timeout_value,timeout_unit,enabled
billing,3,5,seconds,true
~~~

CSV requires a header and an external schema to understand the type of each column.

### 24.4 Contracts to preserve

- `retryCount` is a non-negative integer.
- `timeout` is a positive `Duration`.
- `enabled` is a Boolean.
- `schemaVersion` determines parsing rules.
- Encoding is UTF-8.
- Unknown fields are handled per published policy.
- Missing and null are distinguished if required by the contract.

The representations differ, yet must convert to the same semantic model according to deterministic rules. If a format cannot represent complete information, structures must be added or lossy conversions rejected.

## 25. Self-check questions

1. Distinguish plain text from structured text.
2. Why does a text format not inherently define business meaning?
3. Distinguish Unicode code points from encoding.
4. How do UTF-8 BOM, line endings, and Unicode normalization affect file exchange?
5. Why must escaping depend on context?
6. What data types and limitations does JSON have?
7. Distinguish well-formed XML from valid XML.
8. What risks does YAML pose when deserializing untrusted data?
9. Why should CSV not be parsed by splitting on commas?
10. In what scenarios is JSONL well suited for streaming?
11. How does a schema distinguish `required`, `nullable`, and `default`?
12. How do backward and forward compatibility differ?
13. How is canonicalization necessary when hashing or signing data?
14. How do atomic writes reduce the risk of incomplete files?
15. What roles do `Content-Type` and `charset` play when exchanging over HTTP?
16. What measures help a parser handle untrusted input safely?
17. Distinguish semantic round-trip from textual round-trip.
18. How do you choose a suitable format for configuration, APIs, logs, and tabular data?

A text format is a contract between the producer and the reader of data. When encoding, syntax, schema, versioning, escaping, and security are clearly defined, data can be stored, exchanged, and interpreted consistently across multiple tools and systems.
