# Import and Export

A Domain-Specific Language (DSL) is commonly used to describe configurations, workflows, rules, or business models. Data in a DSL can be loaded from files, converted from other systems, stored in repositories, exported as JSON/YAML, or generated into configuration for a target platform. **Import and export** are the two groups of operations that bring external data into a DSL model and output that model to other formats or systems.

Importing data requires converting external content into a structured domain model, checking types and business rules, resolving references, and reporting actionable errors. Exporting data requires transforming the model into a target format, preserving information per the contract, producing stable output, and writing data safely. Both directions are related yet not always completely reversible: the target format may not represent all capabilities of the DSL, or importing may have to apply default values and normalize data.

A good import/export design clearly answers where data comes from, which formats are supported, which schema version applies, how invalid data is handled, whether unknown fields are preserved, and how results are stored or transmitted. Those rules allow a DSL to exchange data with other tools without losing domain meaning or creating inconsistent states.

## 1. Import and export in the DSL lifecycle

In a typical pipeline, importing begins from an external source, passes through decoding and parsing, and becomes a validated model. Exporting goes in the opposite direction: taking a confirmed model, converting it into the target format's structure, and writing it to a storage destination.

~~~mermaid
flowchart TD
    A[External file or system] --> B[Decode and parse]
    B --> C[Import representation]
    C --> D[Map to domain model]
    D --> E[Validate and resolve references]
    E --> F[Accepted model]
    F --> G[Export mapping]
    G --> H[Encode target format]
    H --> I[File or external system]
~~~

Import steps typically include:

1. Identify source and format.
2. Read bytes or data stream.
3. Decode characters per supported encoding.
4. Parse data into an intermediate structure.
5. Map fields and values to the domain model.
6. Apply defaults or migrations if permitted.
7. Resolve references and validate constraints.
8. Return the model with diagnostics or save to target storage.

Export steps typically include:

1. Obtain the validated model.
2. Select target schema and format.
3. Convert model to serialization structure.
4. Normalize ordering, literals, and value representations.
5. Encode into bytes or write via a writer.
6. Finalize the file or transaction at the target system.
7. Return result, metadata, and errors if any.

Not every application needs all steps. A small DSL may read JSON directly and create a model; a large platform may have dedicated adapters for each source and destination. Whether simple or complex, the boundaries between reading data, transforming, and validating should be clearly defined.

## 2. Distinguishing import/export from parse/serialize

These terms are related yet carry different meanings:

- **Parsing:** converting text per a grammar into a CST or AST.
- **Serialization:** converting an object or model into a storable or transmittable representation.
- **Import:** bringing data from a source into the current model or system; typically includes parsing, mapping, migration, and validation.
- **Export:** taking data from the current model and generating a representation for a target format or system; typically includes selecting schemas, mapping, and encoding.

For example, a parser can read DSL syntax into an AST without knowing whether `customerId` exists in the system. A full import must map references and check domain rules. Similarly, a serializer can produce JSON from an object, yet business export must also decide which fields may be exposed, which schema version to use, and whether internal data must be stripped.

## 3. Potential import data sources

A DSL can receive data from multiple sources:

- Human-written DSL files.
- JSON, YAML, XML, TOML, or CSV.
- Databases or configuration stores.
- REST APIs, message queues, or event streams.
- Visual modeling tools.
- Files generated from templates or other systems.
- Older versions of the DSL itself.

Each source has different characteristics. DSL files have grammars and clear error positions; JSON/YAML have general-purpose data structures; CSV is usually flat tables lacking domain types; APIs may paginate or stream data in batches; databases may have foreign keys and separate transactions.

Never assume all sources share the same semantics. For instance, an empty CSV cell can mean an empty string, a missing value, or not applicable. A JSON field not appearing also differs from a field with value `null`. Import adapters must specify how each case is mapped.

## 4. Common export formats

The target format should be chosen based on exchange purpose and data characteristics.

| Format | Suitable for | Points to note |
|---|---|---|
| DSL text | Human editing and Git management | Needs grammar and versioning rules |
| JSON | APIs, apps, and nested structures | No comments in basic JSON standard; date/time types need conventions |
| YAML | Human-readable configuration | Many syntactic features; needs schema limits and safe parsers |
| XML | Integration systems and rich schemas | Namespaces, schema validation, and parser security |
| TOML | Relatively simple app configuration | More limited data model than JSON/YAML |
| CSV | Tabular exchange and data analysis | Does not naturally express nested relations or complex types |
| Binary formats | Compact and efficient transmission | Hard to read directly; needs schemas and compatibility management |

A project can support multiple formats yet should maintain a canonical domain model as the convergence point. If each format has separate business logic, rules get duplicated and easily diverge.

## 5. Decoupling format adapters from the domain model

A maintainable architecture has a dedicated adapter for each format. Adapters handle reading or writing format syntax, while a mapping layer converts data structures into the domain model.

~~~mermaid
flowchart TD
    A[DSL text] --> P[DSL adapter]
    B[JSON] --> J[JSON adapter]
    C[YAML] --> Y[YAML adapter]
    D[CSV] --> C2[CSV adapter]
    P --> M[Canonical import model]
    J --> M
    Y --> M
    C2 --> M
    M --> V[Domain validation]
    V --> Dm[Domain model]
    Dm --> X[Export mapping]
    X --> O1[DSL]
    X --> O2[JSON]
    X --> O3[YAML]
    X --> O4[CSV]
~~~

Benefits of this separation:

- Each adapter can be tested independently.
- Domain rules are shared across all sources.
- New formats can be added without modifying the entire domain model.
- Syntax errors are separated from mapping and business errors.
- Formats can share the same internal schema.

A conceptual interface in Java:

~~~java
interface ImportAdapter<S> {
    ImportResult importData(S source, ImportContext context);
}

interface ExportAdapter<T> {
    ExportResult<T> exportData(DomainModel model, ExportContext context);
}
~~~

`S` may be `InputStream`, `Path`, a JSON tree, or an API response. `T` may be `byte[]`, `String`, `OutputStream`, or a request structure. In a real system, explicitly define stream ownership and closing, encoding, I/O errors, and size limits.

## 6. Intermediate models during import

External data rarely matches the domain model directly. An import DTO or canonical import model can serve as an intermediate structure.

JSON example from a sales system:

~~~json
{
  "order_code": "O-1042",
  "buyer": "C-22",
  "items": [
    { "sku": "BOOK-1", "qty": 2, "unit_price": "12.50" }
  ],
  "state": "paid"
}
~~~

The internal model can use domain types:

~~~java
record OrderImportDto(
    String orderCode,
    String buyerCode,
    List<ItemImportDto> items,
    String state
) {}

record ItemImportDto(
    String sku,
    int quantity,
    String unitPrice
) {}
~~~

After parsing JSON, the mapping layer converts the DTO into `Order`, `CustomerId`, `Quantity`, `Money`, and `OrderStatus`. This step may need to resolve `buyerCode` to an actual customer and check whether the SKU exists.

DTOs prevent field names and structures of an external system from leaking into the domain model. If an external API renames `buyer` to `customer_ref`, only the adapter or mapping needs updating if the business model is unchanged.

## 7. Field mapping and data rules

Mapping defines how source fields correspond to target attributes. A mapping table should describe:

- Source field name and target field name.
- Source data type and target type.
- Required or optional field.
- Default value if missing.
- Conversion or normalization rules.
- How invalid values are handled.
- Whether unknown fields are preserved.

Example:

| Source field | Model field | Rule |
|---|---|---|
| `order_code` | `OrderId` | Normalize and check ID format |
| `buyer` | `CustomerId` | Resolve customer |
| `qty` | `Quantity` | Positive integer |
| `unit_price` | `Money.amount` | Parse exact decimal |
| `state` | `OrderStatus` | Map status name via lookup table |

Do not use arbitrary implicit type casting. For instance, if a source sends the string `12.50`, mapping must parse decimals per explicit locale and rules. Do not use `double` and round arbitrarily for monetary data.

## 8. Missing values, nulls, and default values

One of the hardest problems in importing is distinguishing data states:

- Field absent.
- Field present with `null`.
- Field present with empty string.
- Field with default value.
- Field not applicable.
- Field unknown because the source did not provide it.

For example, empty JSON differs from an `enabled` field with `null`, and differs from `enabled` equal to `false`.

If the importer maps all three cases to `false`, it can lose the source's intent. An import DTO can use distinct states such as `Missing`, `NullValue`, and `Present(value)` if the business requires distinguishing them.

Default values must be applied at an intentional step. Defaults can be applied when creating a new model from a source lacking fields, migrating old documents to a new schema, or normalizing configurations before validation.

Record which fields were inferred so diagnostics or exports can explain them. If defaults change across versions, data lacking fields can be interpreted differently, making versioning crucial.

## 9. Data types and safe conversions

Importers must convert data according to the DSL's type contract.

| Source data | Target domain type | Checks required |
|---|---|---|
| JSON integer | `Integer` or `Quantity` | Bounds and value domain |
| Decimal string | `BigDecimal` or `Money` | Locale, scale, and precision |
| Date string | `LocalDate` | Format and valid calendar date |
| Timestamp string | `Instant` or `OffsetDateTime` | Offset, timezone, and precision |
| Code string | `CustomerId` | Format and reference existence |
| Status string | `Enum` | Whether value is supported |
| Array | `List` or `Set` | Element type, ordering, and duplicates |

Conversions should be classified:

- **Safe conversions:** lossless per contract, e.g., small integer to wider numeric type.
- **Conditional conversions:** require range or format checks.
- **Lossy conversions:** may round, truncate, or drop info; require warnings or rejection.
- **Unsupported:** no corresponding representation in the target model.

For currency, use `BigDecimal` or an exact decimal type, and preserve the currency code. For time, decide whether to retain instant, offset, or regional timezone. For measurements, store the unit or normalize under an explicit convention.

## 10. Importing from CSV

CSV suits tabular data such as lists of users, products, or simple records. However, CSV lacks built-in data types and standard relational structures like JSON. Each field is initially read as a string.

Example:

~~~csv
sku,name,quantity,unit_price
BOOK-1,Domain Modeling,2,12.50
PEN-3,Blue Pen,10,1.20
~~~

The importer must specify:

- Whether headers are required.
- Whether column names are case-sensitive.
- Whether the delimiter is comma, semicolon, or tab.
- Quoting and escaping rules.
- Encoding and BOM.
- Handling rows with missing or extra columns.
- Handling delimiters inside quoted values.
- Locale rules for decimals and dates.

CSV can contain newlines inside quoted fields. Do not split files by newline and split columns by comma if standard CSV support is needed. Use a vetted CSV library or a parser conforming to the published dialect.

### 10.1. Handling faulty rows

A large import may have some invalid rows. The system must choose one of these policies:

- Reject the entire file if any row fails.
- Skip faulty rows and import valid rows.
- Import into a staging area, let users review, and then commit.
- Allow certain warnings while rejecting integrity-breaking errors.

Results must report rows read, valid rows, rejected rows, and diagnostics by row/column number.

## 11. Importing from JSON and YAML

JSON and YAML commonly suit nested structures and APIs. JSON has a relatively constrained syntax; YAML supports aliases, anchors, tags, and many shorthands depending on version. Therefore, importers must define the supported profile or subset.

YAML example:

~~~yaml
application: shop
services:
  - name: catalog
    replicas: 3
  - name: checkout
    replicas: 2
    depends_on:
      - catalog
~~~

After parsing, the structure can map to `Application` and a list of `Service`. `depends_on` references must be resolved after collecting services.

Restrict YAML features if the DSL does not need them. For instance, recursive aliases or custom tags complicate validation and security. Never assume every YAML construct automatically maps cleanly to the domain model.

### 11.1. Unknown fields

When a new schema contains fields unknown to an old importer, it can:

- Reject to avoid misinterpretation.
- Ignore and warn.
- Retain as extension/unknown fields for re-export.

Policy depends on purpose. For command APIs, strict mode is usually safer. For document editing tools, preserving unknown fields may be needed to avoid data loss on save.

## 12. Importing from XML

XML can express nested structures, namespaces, attributes, and text content. When importing XML, determine the schema, namespaces, and how elements/attributes map to the model.

Example:

~~~xml
<service name="catalog">
    <replicas>3</replicas>
    <dependsOn>database</dependsOn>
</service>
~~~

An adapter can map `service/@name` to service name, `replicas` to an integer, and `dependsOn` to a reference. If XSD is used, schema validation can run before or during mapping.

XML parsers must be configured securely. Do not enable external entities or DTD resolution unless necessary, as unsafe settings can create XXE vulnerabilities, read local files, or query network resources. Limit size, depth, and node counts when processing untrusted documents.

## 13. Exporting models to DSL

Exporting to DSL typically uses a pretty printer or grammar-driven serializer. Decide:

- Ordering of declarations and properties.
- Literal formatting and string escaping.
- Whether default values are written.
- Representation of enums, units, and timestamps.
- Representation of references: name, qualified name, or ID.
- Formatting of lists and nested blocks.
- Preserving or generating comments/metadata.

Model example:

~~~text
Application(name = "shop")
  Service(name = "catalog", replicas = 3)
  Service(name = "checkout", replicas = 2, dependsOn = [catalog])
~~~

Can export as:

~~~text
application "shop" {
    service "catalog" {
        replicas = 3
    }

    service "checkout" {
        replicas = 2
        depends_on = ["catalog"]
    }
}
~~~

The serializer must guarantee output conforms to the grammar and preserves model meaning. If the model contains states not expressible in the DSL, export must report an error or require a defined extension format.

## 14. Exporting JSON/YAML and schema selection

When exporting to JSON or YAML, use an explicit target schema. Never serialize all internal fields of domain objects directly, as doing so can expose caches, internal IDs, circular references, or sensitive data.

A dedicated export DTO helps control exposure:

~~~java
record ServiceExportDto(
    String name,
    int replicas,
    List<String> dependsOn
) {}
~~~

Mapping from model to DTO governs which fields are public. Thereafter, the JSON/YAML serializer handles only the DTO structure.

Key decisions:

- Field names using `camelCase`, `snake_case`, or another convention.
- Whether default-valued fields are written.
- Whether `null` values are written or omitted.
- Enums exported as names, stable codes, or numbers.
- Dates/times using ISO 8601 or custom format.
- Decimals keeping scale or normalized.
- Whether collections have deterministic ordering.
- Where extension fields are written.

Export schemas should be versioned if external consumers exist. Changing field names or types can break consumers even when the internal domain model remains compatible.

## 15. Exporting CSV and structural limitations

When exporting nested models to CSV, decide how to flatten data. For example, an application has multiple services and each service has multiple dependencies. One can export one row per service repeating the application name, or create one file for services and another for dependencies.

One representation:

~~~csv
application,service,replicas,dependency
shop,catalog,3,
shop,checkout,2,catalog
~~~

Specify headers and column order, escaping of commas/quotes/newlines, representation of lists in a single cell, `null` vs. empty string, encoding and newlines, and whether internal IDs or only display names are exported.

CSV cannot naturally represent every relationship. If rich structure must be preserved, JSON, YAML, or DSL text is more suitable. Do not flatten data without documenting how to reconstruct it.

## 16. Schema versioning and migration during import

Interchange formats typically outlive a single application version. Schemas can change:

- Adding new fields.
- Renaming or splitting fields.
- Changing data types.
- Changing enum values.
- Changing relationships or cardinality.
- Removing an old feature.

A document can carry version metadata:

~~~json
{
  "schemaVersion": 2,
  "application": "shop",
  "services": []
}
~~~

During import, the system reads `schemaVersion` and selects the corresponding parser, mapping, or migration. Do not guess versions solely from whether a field is present if versions can overlap.

A migration pipeline:

~~~mermaid
flowchart LR
    A[Input schema v1] --> B[Parse v1]
    B --> C[Migration v1 to v2]
    C --> D[Canonical model v2]
    D --> E[Validate]
~~~

Migrations should be explicit, testable, and logged. If a change loses information, the importer must warn or reject per policy. For critical data, keep the original source or backup before migrating.

## 17. Backward compatibility and forward compatibility

Two common concepts:

- **Backward compatibility:** a new version can read data produced by an old version.
- **Forward compatibility:** an old version can process data produced by a new version to a committed extent, such as preserving unknown fields or safely ignoring extensions.

Not every format can achieve both. If a new version adds a mandatory field that the old version does not understand, forward compatibility may be unachievable.

Strategies:

- Assign default values for new fields.
- Retain unknown fields when preservation is needed.
- Use namespaced extensions for new features.
- Decouple public API schemas from internal domain models.
- Provide versioned migrations.
- Use capability negotiation when two systems communicate directly.
- Reject explicitly when a version is unsupported.

Do not silently drop new fields if they affect business behavior. Ignoring is only safe when the contract confirms the field does not impact older consumers.

## 18. Importing large data and streaming

Reading an entire file into memory is simple yet unsuitable for large datasets. A multi-million-row CSV or huge JSON file can cause memory pressure if the parser builds the entire tree before processing.

Streaming import processes data incrementally:

~~~mermaid
flowchart LR
    A[Input stream] --> B[Streaming parser]
    B --> C[Record mapper]
    C --> D[Validate record]
    D --> E[Batch or transaction]
    E --> F[Destination]
~~~

Benefits:

- Reduces peak memory.
- Begins processing before reading the entire source.
- Well suited for CSV or record-oriented formats.
- Supports batching and backpressure when the source is a stream.

In return, streaming complicates global relationship checks. For instance, a record may reference an object appearing at the end of the file. Staging tables, temporary indexes, two passes, or deferring reference validation until all records are loaded can be used.

Not every format supports streaming easily. Deeply nested JSON can use a streaming parser, yet mapping still needs parent-child state. For XML, SAX or StAX can process event-by-event; DOM usually holds the entire tree in memory.

## 19. Batch imports and transactions

When importing multiple records into a database or service, determine transaction boundaries.

Common policies:

- **All-or-nothing:** if one record fails, roll back the entire batch.
- **Per-record:** each record is its own transaction.
- **Batch transaction:** split data into small batches; each batch commits independently.
- **Staging then promote:** import into a temporary area, validate everything, then promote to production data.

All-or-nothing preserves strong consistency yet can consume heavy resources for large batches. Per-record continues easily when one row fails yet can produce a partially imported dataset. Staging fits workflows needing review before publishing.

Import results should report records read, valid, committed, rejected, and pending. If interrupted midway, clarify whether it is safe to re-run.

## 20. Repeated imports and handling duplicate records

A source may be imported multiple times due to retries, periodic syncing, or user re-runs. If every import creates new records, data becomes duplicated.

Define an identity key for each object type, such as `OrderId`, customer code, or `(tenant, externalId)`. Policies when encountering an existing record can be:

- **Insert-only:** skip or error if ID already exists.
- **Upsert:** insert if missing, update if present.
- **Replace:** overwrite the entire record from the new source.
- **Merge:** update only fields owned by the source, keeping internal fields intact.
- **Reject conflict:** reject if current data and imported data differ.

Upsert is not automatically safe. Specify which fields may be updated, how versions are handled, and conflicts with user edits. Where possible, use stable external IDs and source revisions/versions to detect stale data.

## 21. Consistent data exports

Exporting while a model is being modified can yield a file containing data from multiple revisions. To avoid inconsistent snapshots, export from a consistent snapshot or transaction.

Options:

- Read the model within a database transaction at an appropriate isolation level.
- Take an immutable snapshot before serializing.
- Attach a revision ID or logical timestamp to the export.
- If paginating from an API, use a cursor/snapshot token so all pages reflect the same data version.

Large exports can stream to a temporary file and rename upon completion. If an error occurs midway, never leave a target file looking like a complete export when it holds only partial data.

## 22. Writing export files safely

When exporting to a file, write to a temporary file and replace the destination upon completion. This reduces the risk of partially overwriting old files if the process fails.

Simplified Java example:

~~~java
static void exportAtomically(Path target, byte[] bytes) throws IOException {
    Path parent = target.toAbsolutePath().getParent();
    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, ".export-", ".tmp");
    boolean moved = false;
    try {
        Files.write(temp, bytes);
        Files.move(
            temp,
            target,
            StandardCopyOption.REPLACE_EXISTING,
            StandardCopyOption.ATOMIC_MOVE
        );
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

This example assumes a single file and a filesystem supporting atomic moves. If the environment lacks support, decide whether to fall back or report an error. For multi-file exports, write to a staging directory and publish a manifest or versioned directory once all files finish.

## 23. Encoding, BOM, and newlines

Text import/export must specify encoding. UTF-8 is typically suitable for multilingual DSLs, yet importers must explicitly handle:

- Files with or without a BOM.
- Declared vs. configured encodings.
- Invalid byte sequences.
- LF, CRLF, or CR newlines.
- Unicode normalization if identifiers need consistent comparison rules.

Do not silently guess encodings for critical data. If an encoding is unsupported, report a clear error identifying the source. For exports, use a fixed encoding or record appropriate metadata so consumers know how to decode.

Newlines also affect diffs and source locations. If exports feed into Git, normalize newlines per project conventions. If original text must be preserved, store newlines in metadata or use an unnormalized mode.

## 24. Security during data import

Imports handle potentially untrusted data. Control size, structure, and parser behavior.

Common risks:

- Oversized files exhausting memory.
- Deeply nested structures causing stack overflow.
- JSON/YAML/XML containing anomalous constructs driving high processing costs.
- XML external entities or DTDs accessing unintended resources.
- Filenames or paths containing `..` causing path traversal when extracting or saving attachments.
- Imported strings containing scripts or expressions executed unsafely.
- CSV formula injection when exported data is opened in spreadsheets.
- Secrets or personal data leaked into logs and diagnostics.
- Imports referencing resources outside tenant/project boundaries.

Controls:

- Limit file sizes, record counts, depth, and field counts.
- Use safe parsers with unnecessary features disabled.
- Do not execute DSL contents during the import phase.
- Validate paths after normalization and handle symlinks.
- Authorize sources and destinations by execution identity.
- Redact sensitive data from logs.
- For CSV, handle values starting with `=`, `+`, `-`, or `@` under anti-formula-injection policies when exporting for spreadsheets.
- Enforce permissions and resource limits at runtime rather than relying solely on static validation.

## 25. Import/export errors and diagnostics

Errors must be categorized so users know whether to fix data, configuration, or the system.

| Error group | Example | Info to return |
|---|---|---|
| I/O | Cannot read file | Path, operation, and system cause |
| Encoding | Invalid bytes | Expected encoding and offset |
| Syntax | Malformed JSON/YAML/DSL | Line, column, and relevant token/construct |
| Mapping | Required field not found | Source field name and target field |
| Conversion | String is not a valid number | Value, target type, and record location |
| Reference | Customer ID does not exist | Reference key and declaration source |
| Validation | Negative quantity | Domain rule and related object |
| Compatibility | Unsupported schema version | Current version and supported versions |
| Conflict | Record changed from another revision | ID, revision, and resolution options |
| Export | Model unrepresentable in target format | Unsupported field or feature |

An import result can be structured as:

~~~java
record ImportResult<T>(
    T value,
    List<Diagnostic> diagnostics,
    int recordsRead,
    int recordsAccepted,
    int recordsRejected
) {}
~~~

`value` may be a complete model, a staging model, or absent per policy. Do not return a partial model without marking its status clearly, as callers might accidentally use it as valid data.

## 26. Strict, lenient, and preview modes

Importers can support multiple modes:

- **Strict:** reject immediately on unknown fields, wrong types, or critical constraint violations.
- **Lenient:** ignore or convert non-critical fields while emitting warnings.
- **Preview/dry-run:** read, map, and validate to show expected outcomes without committing data.
- **Partial:** accept valid records and report rejected records separately if business rules permit.

Never let lenient mean "ignore all errors". Each error category needs a concrete policy. For instance, an unknown description field might be preserved as an extension, whereas a nonexistent customer reference must be rejected to protect domain integrity.

Preview is helpful for large datasets or migrations. Users can review record counts, warnings, conflicts, and changes before committing. Previews should bind to source revisions so stale results are not misapplied if data changes.

## 27. Typed and controllable import/export APIs

A good API makes formats, contexts, and error outcomes explicit.

~~~java
record ImportOptions(
    boolean strict,
    boolean preserveUnknownFields,
    String targetSchemaVersion
) {}

record ExportOptions(
    String format,
    String schemaVersion,
    boolean includeDefaults
) {}

interface ModelExchangeService {
    ImportResult<DomainModel> importFrom(
        InputStream input,
        ImportOptions options
    );

    ExportResult<byte[]> exportTo(
        DomainModel model,
        ExportOptions options
    );
}
~~~

This is a conceptual API. A real implementation must determine who closes `InputStream` or `OutputStream`, charsets and media types, size limits and timeouts, cancellation and backpressure, returning diagnostics and partial results, writing transactions or commits, and supported versions and formats.

Avoid APIs accepting only `Object` or `Map<String, Object>` for all data when explicit DTOs/schemas can be defined. Clear types catch errors early and reduce unsafe casting.

## 28. CLI for import and export operations

A DSL tool can expose explicit CLI commands:

~~~text
dsl import orders.json --format json --schema v2 --dry-run

dsl import products.csv --format csv --mapping product-import.yml

dsl export application.dsl --format yaml --output application.yaml

dsl export application.dsl --format json --schema v3 --check
~~~

The CLI should return meaningful exit codes:

- `0`: operation completed per policy.
- Non-zero: syntax, mapping, validation, I/O, or conflict error.
- Dedicated codes can distinguish partial imports if pipelines need them.

Output messages should report record counts and output paths without printing sensitive data. `dry-run` must not commit changes. `check` should verify that current output matches expected output without rewriting data.

## 29. Testing import and export

Testing should cover adapters, mapping, validation, and I/O operations.

### 29.1. Format testing

Use fixtures for JSON, YAML, XML, CSV, and DSL; verify parsers read structure, encoding, and newline/escape cases properly.

### 29.2. Mapping testing

Verify field names, types, defaults, enums, units, references, and unknown fields map per contract.

### 29.3. Invalid data testing

Cover missing fields, `null`s, wrong-type values, out-of-range decimals, nonexistent references, unsupported schema versions, and overly deep structures.

### 29.4. Export testing

Verify valid output format, deterministic ordering, proper encoding, stripped sensitive fields, and emitted required fields.

### 29.5. Integration testing

Import data into the model, validate, export to target formats, and re-import if the contract requires. Compare by semantic equality or published preservation criteria.

### 29.6. Streaming and mid-flight failure testing

Simulate interrupted streams, full disk destinations, failed transactions, or killed processes. Confirm incomplete export files are never published as complete outputs.

### 29.7. Security testing

Use oversized files, deeply nested structures, XML with external entities, traversal paths, symlinks, and CSV formulas. Verify limits and policies are enforced.

## 30. Process for designing an import/export flow

It can be implemented in these steps:

1. **Identify use case:** import to create, update, sync, or migrate; export for reading, deployment, or interchange.
2. **Choose format and schema:** publish format, version, encoding, and limits.
3. **Define mapping:** field names, types, defaults, enums, references, and unknown fields.
4. **Create DTO or canonical model:** separate external structure from the domain model.
5. **Parse and convert:** handle syntax, encoding, and data types.
6. **Resolve references:** link IDs and object relationships.
7. **Validate:** check invariants, uniqueness, and domain policies.
8. **Choose transaction policy:** all-or-nothing, batch, per-record, or staging.
9. **Export from snapshot:** avoid generating output from mixed revisions.
10. **Write safely:** use staging/atomic replace where appropriate.
11. **Report diagnostics:** specify errors by file, line, column, or record.
12. **Test compatibility:** maintain fixtures for each schema version and consumer.

## 31. Design principles

- **Explicit schemas and versions:** consumers must know which contract data follows.
- **Decouple adapters from domain models:** prevent external formats from dictating business logic.
- **No arbitrary type casting:** conversions must have rules, ranges, and loss handling.
- **Distinguish missing, null, and default:** avoid altering data meaning.
- **Manage unknown fields intentionally:** strict, preserve, or drop per policy.
- **Resolve references after collecting needed data:** avoid record-order dependencies unless required.
- **Validate before committing:** invalid data must not become the official model.
- **Pick transactions by use case:** clearly report partial imports and retry safety.
- **Export from consistent snapshots:** avoid mixing revisions.
- **Write files safely:** never publish partial output as complete.
- **Protect parsers and filesystems:** limit resources, validate paths, and configure parsers securely.
- **Keep diagnostics useful:** separate I/O, syntax, mapping, conversion, reference, and validation errors.
- **Test versions and edge cases:** ensure old/new consumers remain supported per contract.

Import and export serve as the bridge between DSL models and external files, APIs, and storage systems. When formats and schemas are clearly published; adapters are separated from domain models; mappings, data types, missing values, and references are handled explicitly; and appropriate transactions, streaming, security, and diagnostics are in place, data can flow across systems while retaining its intended meaning and consistency.
