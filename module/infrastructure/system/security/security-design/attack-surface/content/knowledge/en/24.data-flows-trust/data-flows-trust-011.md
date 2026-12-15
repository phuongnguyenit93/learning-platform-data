# Data transformation: inventorying and protecting the data transformation surface

**Data transformation** is the set of operations that alter the representation, structure, type, semantics, granularity, or location of data as it moves through applications, APIs, integration services, cloud infrastructure, and processing pipelines. Common operations include parsing, deserializing, validating, normalizing, mapping, enriching, joining, filtering, aggregating, redacting, tokenizing, encrypting, compressing, serializing, encoding, decoding, and converting formats.

In attack surface management, the **data transformation surface** encompasses every component that accepts input data and interprets or produces a new representation: parsers, serializers, schema registries, mapping rules, template engines, ETL jobs, stream processors, API gateways, message brokers, data lakes, file-processing libraries, document conversion services, decoders, and scheduled jobs. A flaw at any stage can alter data meaning, bypass controls, expose information, break an entire pipeline, or turn untrusted data into data trusted by the system.

This surface directly touches multiple trust boundaries. Data may come from users, partners, devices, webhooks, other services, uploaded files, or legacy systems. After parsing or normalization, the data retains its original provenance and trust level. Converting JSON to an object, CSV to a table, text to HTML, or one schema to another does not automatically make the data safe.

## 1. Data Transformation in the Attack Surface

A system typically transforms data many times before storing it or executing business logic. For example, an API request may be decoded, parsed into an object, schema-validated, identifier-normalized, mapped to an internal model, enriched with tenant context, persisted to a database, emitted as a JSON event, and converted by a consumer into an analytics record.

Every step can introduce a new interpretation. If components disagree on encoding, data types, normalization rules, or schemas, attackers can exploit those discrepancies to bypass checks, access the wrong resources, inject content, or distort business outcomes.

Common operation categories:

| Operation Group | Examples | Security Risks to Consider |
|---|---|---|
| Parse and deserialize | JSON, XML, YAML, CSV, Protobuf | Parser ambiguity, parser exploits, unsafe object construction |
| Normalize and canonicalize | Unicode, URL, path, email, hostname | Checking one form while processing another |
| Validate and coerce | Schemas, type casting, enums, dates | Missing boundary checks, overflows, type confusion |
| Mapping and enrichment | DTO to domain model, adding tenant/owner | Misassigned fields, mass assignment, untrusted lookup sources |
| Join and aggregate | SQL joins, stream aggregation, ETL | Cross-tenant leaks, wrong scopes, lost lineage |
| Encode and serialize | JSON, HTML, XML, CSV, URL | Injection, blurred boundaries between data and syntax |
| Redact and tokenize | Masking PII, tokenizing accounts | Leakage via secondary fields, re-linking risks |
| Encrypt and sign | Encrypting payloads, signing events | Signing wrong representation, wrong verification order, weak key management |
| Compress and archive | gzip, ZIP, Parquet | Decompression bombs, path traversal on extraction |
| Convert files/media | PDF, images, office docs, OCR | Parser bugs, metadata leakage, hidden active content |

Do not evaluate transformations solely by asking "is the input valid?" Determine where data originates, who controls it, which component interprets it, what each transformation can alter, and which decisions downstream consumers base on the output.

### 1.1. Transformation Is Not a Trust Upgrade

Successful parsing proves only that the parser built a structure according to its rules. Successful validation proves only that the data satisfies declared constraints. Successful normalization produces only a canonical form per a chosen algorithm. None of these outcomes proves the sender is authorized to submit the data, that the data is truthful, or that it may be used for every purpose.

For example, a request containing `tenant_id` may be a valid UUID yet unauthorized for that tenant. A CSV file with valid headers can still contain another customer's records. A syntactically valid JSON event can still carry a spoofed actor or resource.

Track these attributes separately throughout the pipeline:

- **Provenance:** user, partner, workload, system job, or verified source.
- **Trust level:** untrusted, validated, internally generated, or verified via a specific mechanism.
- **Accountable principal:** principal or service identity that created/sent the data.
- **Scope:** tenant, project, region, environment, and permitted purpose.
- **Classification:** public, internal, confidential, restricted, or internal equivalents.
- **Transformation history:** steps, rule versions, schemas, and processing timestamps.

### 1.2. Scope to Inventory

The inventory must cover synchronous transformations on the request path, asynchronous transformations in queues/streams, scheduled batch/ETL jobs, and manual actions through consoles or ops tools. Do not overlook migration scripts, data imports, exports, reporting, backup restores, and customer support tools.

A single application may use multiple libraries for the same format. An API gateway parses JSON, a service re-parses JSON, an ORM maps to models, a worker serializes events, and a data warehouse ingests those events. Each parser or serializer may carry different defaults.

## 2. Pipeline Architecture and Trust Boundaries

A typical pipeline receives data, checks transport, parses, validates, normalizes, enriches, applies business transformations, persists data, and emits results to consumers. Model error paths, retries, dead-letter queues, and generated copies as well.

~~~mermaid
flowchart LR
    A[User, partner, device] --> B[API gateway or file ingress]
    B --> C[Decode and parse]
    C --> D[Schema and semantic validation]
    D --> E[Normalize and canonicalize]
    E --> F[Map and enrich]
    F --> G[Business transformation]
    G --> H[Persist or publish]
    H --> I[Downstream consumer]
    I --> J[Report, search or analytics]
    C --> X[Reject and quarantine]
    D --> X
    F --> Y[Audit and lineage]
    G --> Y
    H --> Y
    K[Transformation config and schema registry] --> C
    K --> D
    K --> E
    K --> F
~~~

Trust boundaries to identify:

- Client, partner, or file upload to ingress.
- Byte stream to parser and in-memory objects.
- Parsed data to validated data.
- Client-supplied values to system-enriched values.
- One schema/version to another schema/version.
- One service or tenant to another service or tenant.
- Transformation engine to databases, object storage, queues, and external APIs.
- Raw data to redacted, aggregated, or exported copies.
- Mapping/rule authors to runtime transformation execution.
- Primary pipeline to retries, dead-letter queues, replays, and backfills.

At each boundary, document identity, permissions, data classification, protocols, parsers, schemas, validation, encryption, logging, failure behavior, and consumers. Boundaries still exist when two services share a VPC or cluster; network location does not replace authentication and authorization.

## 3. Inventorying the Transformation Surface

Start with a list of all data flows and the transformation steps along each flow. Transformations may be declared in code, configs, schema registries, SQL, notebooks, workflow engines, templates, plugins, or admin UIs.

| Component | Details to Record | Inventory Questions |
|---|---|---|
| Data source | Owner, identity, tenant, origin, classification | Who creates or controls the data? |
| Entry point | API, webhook, upload, queue, database, batch | Where does data enter the system? |
| Parser | Library, version, format, options | How are raw bytes interpreted? |
| Schema | Name, version, compatibility, owner | What structure is accepted? |
| Validation | Syntax, type, range, business rules | Which rules are enforced where? |
| Normalization | Unicode, case, path, date, number | Which canonical form are values normalized to? |
| Mapping | Source fields, target fields, defaults | Which fields are copied or substituted? |
| Enrichment | Lookup sources, caches, external calls | Are enrichment sources trustworthy? |
| Transformation code | Runtime, package, image, commit | What logic runs and who modifies it? |
| Destination | Database, object store, topic, API | Where are results written or sent? |
| Identity and access | Service account, role, secret | What permissions does the transformation hold? |
| Failure path | Retry, quarantine, DLQ, fallback | How is invalid data handled? |
| Observability | Metrics, logs, traces, audits | Are drift or data losses detected? |
| Lineage | Input ref, rule version, output ref | Are origins and transformations traceable? |
| Lifecycle | Owner, review, deprecation, expiry | Are rules/schemas still in use? |

Discovery sources include API contracts, routes/controllers, serializers, DTO/model mappers, ORMs, database views/triggers, migrations, event schemas, message consumers, ETL workflows, scheduled jobs, notebooks, serverless functions, container images, object storage events, cloud data-processing services, and gateway configs.

Capture both automated transformations and transformations executed only during incidents or support requests. Rarely used paths often lack testing while still holding access to critical data.

### 3.1. Effective Transformations

Declared configurations can differ from runtime behavior due to defaults, overrides, version drift, or execution order. Observe the effective configuration per instance/job, including:

- Actual parsers and serializers loaded.
- Actual schemas/versions used by consumers.
- Exact order of decoding, normalization, validation, and mapping.
- Rule precedence across defaults, environments, tenants, and requests.
- Feature flags, plugins, custom functions, and runtime expressions.
- Locales, timezones, encodings, and runtime options.
- Package/image digests and dependency versions.
- Permissions to read sources, write destinations, and call external services.

Never deduce behavior from filenames or rule names alone. Inspect deployed configs, call paths, and output data in authorized environments.

## 4. Provenance, Classification, and Data Lineage

Transformations often create multiple copies with different sensitivity levels and access rights. A PII field may be copied into events, caches, search indexes, data lakes, dashboards, or export files. Classifying only the source database overlooks copies spawned along the pipeline.

Each flow should define:

- Data owner and business purpose.
- Source system, source identity, and receipt time.
- Tenant, region, environment, and data residency.
- Classification of each field or field group.
- Consumers authorized to receive data.
- Which fields are retained, stripped, masked, tokenized, or aggregated.
- Retention and deletion propagation for each copy.
- How outputs link back to inputs and transformation versions.

Lineage should record source identifiers, schema versions, rule/code versions, processing timestamps, job/run IDs, and output identifiers. Avoid storing raw sensitive payloads inside lineage metadata; use controlled references or appropriate hashes for reconciliation.

### 4.1. Do Not Trust Provenance Merely Because Metadata Exists

Fields such as `source`, `tenant`, `created_by`, `verified`, `is_internal`, or `trusted` can be submitted by clients. Mark provenance as verified only when derived from an authenticated principal, valid signature, workload identity, or verified data source.

When propagating provenance across message brokers, protect metadata inside an authenticated envelope or generate fresh metadata at trusted boundaries. Consumers must distinguish producer-controlled metadata from platform-attached metadata.

### 4.2. Step-by-Step Data Minimization

Pass only fields needed by the next step. Blindly mapping whole source objects to destination objects easily leaks newly added fields when upstream schemas expand. Use field allowlists and review schema changes to prevent sensitive fields from silently reaching new consumers.

## 5. Parsing and Deserializing Input Data

Parsing converts bytes or text into structures programs can manipulate. Parsers form a critical attack surface because they directly touch externally controlled data.

Common risks:

- Parsers or libraries with memory corruption, denial-of-service, or code-execution vulnerabilities.
- Deeply nested structures, oversized objects, or excessive element counts.
- JSON with duplicate keys interpreted differently across parsers.
- XML external entities, entity expansion, or external resource fetching.
- YAML allowing unsafe tags/object construction or excessive alias expansion.
- CSV with malformed quoted fields, newlines, delimiters, or encodings.
- Binary formats with invalid length fields, offsets, or nesting.
- Parsers accepting trailing data after a valid object.
- Mismatches among MIME type, file extension, and actual format.

Controls:

- Choose actively maintained parsers, patch promptly, and monitor advisories.
- Disable unnecessary features such as external entities, remote schema fetching, or arbitrary object construction.
- Enforce limits on byte size, nesting depth, field count, record count, and processing time.
- Set timeouts and CPU/memory caps for parsers handling files or complex payloads.
- Reject duplicate keys or enforce a single consistent handling rule.
- Check for trailing bytes, malformed input, and unsupported formats.
- Distinguish parse errors from valid empty values.
- Run high-risk parsers inside least-privilege workers/containers.
- Never execute macros, scripts, templates, or embedded code from untrusted files.

### 5.1. Real File Verification

Never rely solely on client-sent extensions or `Content-Type` headers. Combine file-type allowlists, magic-byte signatures, real parser checks, and size limits. If a file passes through multiple tools, re-verify format after each conversion step.

For PDFs, images, audio/video, and office documents, parsers may process metadata, fonts, embedded objects, attachments, or compressed streams. Enforce time and resource limits, isolate workers, keep libraries patched, and strip active content when unneeded.

### 5.2. JSON and Duplicate Keys

Some parsers keep the first value while others keep the last when a JSON object repeats a key. If a gateway inspects one value while a backend uses the other, attackers can exploit the parser differential.

Illustrative payload with duplicate keys:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

Adopt one consistent policy—preferring rejecting duplicate keys at the ingress boundary. Test gateway, service, and consumer parsers against the same fixture suite.

### 5.3. XML and YAML

Configure XML parsers safely: disable external entities and external DTDs unless explicitly justified; cap entity expansion and schema retrieval. For YAML, use safe loaders, bound alias/nesting depth, and disallow arbitrary object-instantiation tags. Schema validation never replaces parser hardening.

## 6. Normalization and Canonicalization

Normalization converts multiple representations of the same value into a standard form under defined rules. Canonicalization picks a unique representation for comparison, identification, signing, or authorization checks.

Fields commonly needing normalization:

- Unicode text, case folding, and whitespace.
- URLs, hostnames, paths, and query parameters.
- Emails, phone numbers, and account identifiers.
- Timestamps, timezones, and locales.
- Currencies, decimals, and units of measure.
- MIME types, filenames, and archive paths.
- JSON/XML when producing content for signing or hashing.
- Identifiers used in cache keys, database keys, and authorization.

### 6.1. Processing Order

A classic bug is validating one representation and consuming another—for instance, checking a path before URL decoding while the filesystem receives the decoded path, or normalizing once at the gateway while the backend decodes a second time.

Define a standard pipeline per data type. Decoding steps must have an explicit count and order; reject malformed encodings or out-of-contract double encoding. Normalize once at the designated boundary, then propagate the canonical value with necessary metadata.

~~~mermaid
flowchart TD
    A[Raw input] --> B[Decode once under a defined format]
    B --> C[Reject malformed or ambiguous form]
    C --> D[Canonicalize for the field type]
    D --> E[Validate canonical value]
    E --> F[Authorize using canonical identity]
    F --> G[Use the same canonical value downstream]
~~~

### 6.2. Unicode and Lookalike Characters

Unicode allows multiple representations of visually identical characters. Normalization forms (`NFC`/`NFKC`), case folding, and combining marks can alter comparison outcomes. Never apply a blanket normalization rule to every field, as it may corrupt valid content or business meaning.

For usernames, domains, or identifiers, define allowed alphabets, normalization forms, and uniqueness rules. For free-form text, preserve business-required content and encode safely at output sinks. Account for confusable characters in domain names, accounts, and administrative labels.

### 6.3. URLs and Paths

URLs can contain percent-encoding, mixed separators, dot segments, duplicate query parameters, and Unicode hostnames. Path traversal occurs when checks precede decoding, run across multiple decodes, or combine paths from multiple sources.

Controls:

- Use standard platform URL/path parsers.
- Specify percent-decoding rules and reject malformed strings.
- Normalize separators and dot segments before containment checks.
- Verify the canonical path sits inside the allowed root after resolving symlinks.
- Never make authorization decisions on raw URL strings.
- Never build hostnames, paths, or queries via string concatenation.
- For outbound URLs, validate scheme, hostname, port, DNS resolution, and redirects per policy.

### 6.4. Emails, Hostnames, and Identifiers

Do not use custom regexes as the source of truth for all email/hostname standards. Define normalization per identifier type, enforce uniqueness on canonical forms, and protect rename workflows. Avoid blindly lowercasing values if target systems are case-sensitive.

## 7. Syntactic, Type, and Business Validation

Divide validation into clear layers with distinct purposes:

1. **Syntax validation:** does the data match the required format?
2. **Structural validation:** are required fields, types, nesting depth, and cardinality valid?
3. **Semantic validation:** are values meaningful within the domain?
4. **Authorization validation:** is the principal permitted to use the value or modify the resource?
5. **State validation:** is the operation valid given the current state?
6. **Destination validation:** is the data permitted to be sent to that consumer or storage zone?

For example, `amount` may be a valid decimal within bounds, yet the principal may lack permission to modify an already-paid order. `account_id` may exist yet belong to another tenant. Never collapse all checks into a single `isValid` helper that obscures security boundaries.

### 7.1. Allowlists and Limits

Use allowlists for enums, fields, formats, destinations, and operations. Enforce min/max bounds on lengths, counts, ranges, precision, nesting, batch size, and execution time. Bounds should align with business needs and run before allocating heavy resources.

Do not rely on stripping a few dangerous characters to sanitize every input. Validation should reject invalid forms per contract; encoding/escaping belongs at the output sink context.

### 7.2. Schema Validation Does Not Replace Authorization

A schema can verify `owner_id` is a UUID, not whether the sender is allowed to change ownership. Never map whole requests directly onto sensitive entities. Use request DTOs with field allowlists, then assign mutable fields only after authorization and state checks.

### 7.3. Multi-Layer Validation

Gateways can enforce sizes and generic formats; services enforce business rules and authorization; databases enforce constraints and referential integrity. Never treat gateway validation as sufficient, since requests can also arrive via internal callers, queues, batch imports, or alternate paths.

## 8. Type Coercion, Precision, and Numeric Representation

Implicit type coercion can silently alter data. Strings may convert to numbers, booleans, or dates differently across languages, databases, and serializers.

Common risks:

- Integer overflow or underflow.
- Truncation when converting decimals to integers.
- Precision loss using floating point for money.
- `NaN`, `Infinity`, or extreme exponents beyond expectations.
- Booleans parsed inconsistently from strings.
- Timestamps interpreted in machine default timezones or locales.
- Large integers losing precision in JavaScript numbers or JSON consumers.
- Unit conversion errors from mismatched units or repeated rounding.

For financial data, use decimal/fixed-point types with defined scale and rounding modes. For integers, specify signedness and bounds. For timestamps, require explicit timezones, normalize to UTC where appropriate, and preserve required precision. For measurements, carry units explicitly or enforce them in schemas.

Reject special values like `NaN`/`Infinity` unless explicitly permitted by business contracts. Validate both before and after coercion; never let out-of-range inputs wrap around or truncate into seemingly valid numbers.

### 8.1. Example Money Validation

~~~python
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

def parse_amount(raw_value):
    if not isinstance(raw_value, str) or len(raw_value) > 32:
        raise ValueError("invalid amount representation")

    try:
        amount = Decimal(raw_value)
    except InvalidOperation:
        raise ValueError("invalid amount")

    if not amount.is_finite():
        raise ValueError("amount must be finite")

    if amount < Decimal("0") or amount > Decimal("1000000"):
        raise ValueError("amount outside allowed range")

    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
~~~

This is an illustrative example. Ranges, currencies, scales, and rounding modes must come from business requirements; type checks never replace transaction authorization.

## 9. Mapping, Projection, and Mass Assignment

Mapping copies fields from source structures to target structures. Projection selects a subset of fields; enrichment merges data from external sources. Automated or overly broad mappings frequently introduce vulnerabilities.

Common errors:

- Copying every request field directly onto internal entities.
- Mapping identically named fields with differing meanings or trust levels.
- Overwriting `owner`, `tenant`, `role`, `status`, `price`, or `approval_state`.
- Applying defaults that blur "omitted" versus "explicitly empty."
- Newly added source schema fields leaking into destination schemas automatically.
- Enrichment querying unverified sources or tenant-unscoped caches.
- Joining on non-unique identifiers or omitting tenant checks.
- Mapping errors falling back to higher-privilege defaults.

Controls:

- Use explicit mappings and field allowlists.
- Separate input DTOs, domain models, and persistence models.
- Populate governance fields from authenticated context or trusted sources.
- Distinguish absent, `null`, empty, and default values.
- Define precedence among client, server, and enrichment sources.
- Enforce tenant/owner relationships in queries and database constraints where appropriate.
- Review mappings whenever source or target schemas change.
- Test that sensitive fields cannot be overwritten by clients.

### 9.1. Example Safe Mapping

~~~python
def create_profile(request, authenticated_user):
    profile = {
        "display_name": validate_display_name(request.get("display_name")),
        "timezone": validate_timezone(request.get("timezone")),
        "owner_id": authenticated_user.subject_id,
        "tenant_id": authenticated_user.tenant_id,
        "role": "member",
        "status": "pending",
    }
    return profile
~~~

This example copies only permitted fields from the request and takes owner/tenant from the authenticated principal. Update flows must check permissions, mutable fields, and current state before writing.

### 9.2. Enrichment and Lookups

Enrichment may query directories, billing services, CRMs, metadata APIs, or other databases. Verify source identity, tenant scope, freshness, cache keys, and fallbacks. Never serve tenant A's cached enrichment result to tenant B because the cache key omitted the tenant dimension.

If enrichment fetches input-derived URLs or endpoints, apply outbound request and SSRF controls. Never let arbitrary mapping rules read metadata endpoints, filesystems, or secret stores.

## 10. Joins, Aggregations, and Tenant Partitioning

Joins combine data from multiple sources. Faulty join conditions can leak data, misattribute ownership, or corrupt reports. Aggregations can expose individuals via small groups or repeated queries.

Verify:

- Join keys have clear uniqueness and semantics.
- Tenant, region, and classification remain in join conditions.
- Authorization is enforced at both source and consumer.
- Untrusted records cannot dictate tenant IDs.
- Null/missing keys cannot turn joins into unintended cross products.
- Aggregations enforce minimum group sizes and inference resistance where needed.
- Caches, materialized views, and indexes are properly partitioned.
- Export permissions reflect the classification of the combined dataset.

Example SQL illustrating tenant binding on both sides:

~~~sql
SELECT o.order_id, c.display_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = :authorized_tenant_id;
~~~

`authorized_tenant_id` must come from a verified principal or context—never from client-supplied values. For large datasets, also check query plans, row-level security, and direct table/view access permissions.

## 11. Serialization, Encoding, and Output Contexts

Serialization turns objects into bytes or text for storage, network transit, or delivery to consumers. Encoding formats data safely for a specific target context. A common error is applying one escaping scheme everywhere.

| Output Context | Required Control |
|---|---|
| HTML text | HTML text encoding |
| HTML attribute | Attribute encoding and proper quoting |
| JavaScript | Safe literal serialization; avoid string concatenation |
| URL component | URL component encoding |
| SQL value | Parameterized queries |
| Shell argument | Avoid shell; use safe argument APIs |
| CSV | Quote/delimiter escaping and formula-injection handling |
| JSON | Standard serializers, schemas, and field limits |
| XML | Standard serializers, entity and namespace controls |
| Logs | Structured logging, field allowlists, redaction |

Never serialize by manual string concatenation when standard serializers exist. Never use HTML escaping to protect SQL or shells. Output encoding must match the exact context where data will be interpreted.

### 11.1. CSV and Spreadsheet Formula Injection

CSV exports may be opened in spreadsheet software. Cells starting with `=`, `+`, `-`, or `@` may be evaluated as formulas depending on the viewer. When exporting untrusted data, apply spreadsheet-safe export policies, escape per format conventions, and verify outputs in real consumer tools.

Never silently mutate original stored data. If producing a spreadsheet-safe representation, treat it as an explicit export transformation documented in the contract.

### 11.2. Content Types and Response Negotiation

Never let clients freely dictate serializers or templates via `Accept`, query parameters, or arbitrary headers. Allowlist supported formats, verify export permissions, cap sizes, and enforce format-specific data protections.

## 12. Context-Mismatch Injection During Transformation

A value safe in its source context can become executable syntax in another—for instance, text concatenated into HTML, SQL, shell commands, LDAP filters, XPath, templates, or log messages.

Principles:

- Keep data and syntax strictly separated.
- Use parameterized APIs for SQL and similar queries.
- Use serializers/template engines with context-aware auto-escaping.
- Never allow user input to become class, module, expression, or function names.
- Never build shell commands from strings containing untrusted data.
- Validate column names, sort keys, and identifiers via allowlists, since parameter binding does not cover all identifiers.
- Validate post-transformation data before sending it to execution-capable consumers.

Template engines, expression languages, and mapping DSLs can become code execution environments. Disable reflection, arbitrary function calls, file/network access, and dynamic imports unless strictly required. If custom rules are supported, run them in sandboxes with resource, permission, and time limits.

## 13. Redaction, Masking, and Tokenization

Transformations are widely used to minimize sensitive data prior to sharing or analytics. Each technique carries different semantics:

- **Masking:** obscures part of a display value, e.g., keeping only the last four characters.
- **Redaction:** removes or replaces sensitive data.
- **Pseudonymization:** replaces identifiers with pseudonyms linkable using auxiliary information.
- **Tokenization:** substitutes tokens whose mappings reside in a controlled vault.
- **Hashing:** produces one-way digests; does not automatically anonymize data.
- **Aggregation:** combines multiple records into counts or groups.

Risks:

- Masking only the UI while raw values remain in APIs, exports, or logs.
- Redacting only after raw data hits queues or temporary files.
- Sensitive fields copied into aliases or unredacted nested objects.
- Tokens re-linkable through exposed mapping stores.
- Unsalted hashes of emails or phone numbers cracked via dictionaries.
- Overly small aggregate groups enabling individual inference.
- Backups, caches, and dead-letter queues keeping unredacted copies.
- Redaction policies updating while legacy consumers still receive raw data.

Controls:

- Classify fields before transforming.
- Enforce minimization at the source and redaction prior to sharing points.
- Use schema-aware policies rather than regexes alone.
- Inspect nested objects, arrays, exceptions, metadata, and attachments.
- Isolate token mappings, salts, and keys.
- Restrict re-identification permissions.
- Identify which copies require deletion when source data is edited or deleted.
- Verify leakage prevention end-to-end using synthetic canary values.

### 13.1. Hashing Does Not Equal Anonymization

Deterministic hashes of low-entropy inputs can still be brute-forced. For controlled correlation, consider keyed HMACs or tokenization with separately managed keys. Define who may re-link, how key rotation impacts linkages, and which public datasets could assist re-identification.

### 13.2. Redaction Order

If data is serialized or fanned out to multiple sinks before redaction, one branch may retain raw values. Establish a single enforced redaction point ahead of fan-out; audit queues, retries, local spools, archives, and error paths.

## 14. Encryption, Signing, and Canonical Representation

Encryption protects confidentiality; signing/MACs protect integrity and key-bound authenticity. Transformations before or after cryptographic operations can alter bytes, field ordering, encodings, or semantics.

Explicitly define:

- Which data is encrypted and at which boundaries.
- Encryption algorithm, mode, nonce/IV, and key source.
- Key ownership, rotation, revocation, and access policies.
- Signing format and canonicalization algorithm.
- Which component verifies signatures and around which decoding steps.
- Which metadata is covered inside the authenticated envelope.
- Replay protection, timestamps, sequences, and event identity.
- Behavior when signatures are invalid or keys are unavailable.

Never verify a signature over one representation and authorize against another without standardized canonicalization. For JSON/XML signatures, use protocol-standard canonicalization and trusted libraries. Never sort fields or re-serialize ad hoc without mutual agreement.

### 14.1. Encrypt-Then-Transform

If ciphertext is parsed, normalized, or text-converted prior to decryption, data can corrupt or invite misinterpretation. Authenticate the envelope, inspect metadata, and decrypt per protocol before processing contents. Transform only after verifying integrity.

### 14.2. Do Not Leave Metadata Unprotected

Encrypting payloads while leaving tenant, owner, routing key, or classification unauthenticated allows tampering with how payloads are handled. Use Authenticated Additional Data (AAD) or signatures covering critical metadata wherever protocols support them.

## 15. Compression, Archives, and Resource Limits

Compression and archives reduce size but can hide huge ratios between compressed and uncompressed sizes. ZIP/TAR files also introduce paths, symlinks, nested archives, and metadata.

Risks:

- Decompression bombs exhausting CPU, memory, or disk.
- Archive path traversal writing outside target directories.
- Symlinks inside archives pointing to sensitive locations.
- Nested archives bypassing inspection limits.
- Extracted files overwriting existing files.
- Metadata or filenames containing control characters.
- Compression side channels in protocols mixing secrets with attacker-controlled input.

Controls:

- Limit compressed size, uncompressed size, expansion ratio, and entry count.
- Limit nesting depth, extraction time, and resources.
- Resolve canonical paths and confirm containment inside the destination root.
- Reject absolute paths, traversal, symlinks, and hardlinks outside policy.
- Never overwrite existing files without safe procedures.
- Keep archive libraries patched.
- Scan and parse inside isolated workers.
- Never compress secrets together with attacker-controlled content where side channels apply.

## 16. ETL, Batch Jobs, and Data Warehouses

ETL/ELT pipelines typically read from many sources, apply transformation rules, and write to data warehouses or lakes. This forms a massive surface because jobs run with broad read rights, handle high volumes, and create long-lived copies.

Inventories must record:

- Source connectors, identities, scopes, and read permissions.
- Job definitions, code/images, packages, and owners.
- Transformation SQL, notebooks, UDFs, stored procedures, and dependencies.
- Secrets/credentials used for source and destination access.
- Staging buckets, temporary tables, checkpoints, and outputs.
- Partitions, tenant keys, regions, and classifications.
- Schedules, triggers, retries, backfills, and replays.
- Data quality rules, reconciliation, and lineage.
- Retention, deletion, and warehouse access rights.

Controls:

- Separate service identities per job and data domain.
- Restrict sources, destinations, and egress.
- Use dedicated staging areas with encryption and clear lifecycles.
- Never grant warehouse admin rights to every job.
- Parameterize queries and restrict dynamic SQL.
- Enforce tenant isolation across staging, intermediate tables, and outputs.
- Version jobs, schemas, and transformation code.
- Review UDF, notebook, and package changes.
- Verify record counts, checksums, or reconciliations where needed.
- Audit data accesses and pipeline modifications.
- Quarantine invalid records rather than dropping them silently.

### 16.1. Batch Imports and Exports

Batch files rely on submitter-declared headers, encodings, delimiters, and schemas. Verify manifests, checksums, or signatures per protocol; authenticate senders; cap record counts and file sizes; validate every record; and log total received, accepted, rejected, and written counts.

Exports must enforce dataset- and field-level permissions rather than assuming anyone viewing a dashboard may download raw data. Download links require expirations, scopes, and audits.

### 16.2. Backfills and Replays

Backfills may rerun legacy logic on new data or new logic on historical data. Check schema compatibility, side effects, idempotency, and access rights. Never replay dead-letter messages using overly broad principals or unverified destinations.

## 17. Stream Processing and Message Transformations

Stream processors routinely parse events, enrich, filter, aggregate, route, and republish to downstream topics. Events can be processed multiple times due to retries or consumer rebalances.

Controls:

- Authenticate producers and enforce topic ACLs.
- Bind tenant, event type, and schema version.
- Use bounded buffers, timeouts, and backpressure.
- Cap event size, key size, and batch size.
- Design idempotency and duplicate handling.
- Manage ordering, sequences, and late-arriving events.
- Never trust arbitrary producer-set routing keys or tenant fields.
- Protect schema registries and schema-publishing permissions.
- Audit rule changes, topic changes, and consumer group access.
- Limit retries; enforce dedicated permissions and retention on dead-letter topics.

### 17.1. Schema Evolution

New schemas can add fields, change types, alter meanings, or make prior fields optional. Legacy consumers may ignore new fields, misapply defaults, or deserialize differently. Define backward/forward compatibility, version policies, and migration windows; test the producer/consumer matrix prior to rollout.

Never let consumers guess semantics from field names. Document units, enums, nullability, timestamp precision, and default behavior in the schema contract.

### 17.2. Idempotency and Duplicates

Retries can cause events to execute multiple times. When transformations create payments, entitlements, or account states, duplicates cause business harm. Use idempotency keys from trusted sources, persist processing state, and align transaction boundaries. Never use raw payload hashes alone as idempotency keys if payloads vary across deliveries or hash collisions matter.

## 18. API Gateway and Service-to-Service Transformations

Gateways commonly decode, validate, rewrite headers, map paths, transform bodies, and forward requests. Discrepancies between gateway and backend enable request smuggling, authorization bypass, or validation bypass.

Inspect:

- `Content-Length` and `Transfer-Encoding` parsing.
- Duplicate headers and header case normalization.
- Path rewrites, percent-decoding, and duplicate query parameters.
- JSON duplicate keys, content types, and charsets.
- Proxy-added headers versus client-spoofable headers.
- Request/response body transformations and streaming limits.
- Redirects, retries, and outbound destinations.
- Identity propagation and tenant context.
- Authorization before versus after rewrites.
- Error mapping and response filtering.

Gateways must strip or overwrite trust-sensitive headers sent by clients, then attach metadata from authenticated context. Backends must authenticate gateway identity rather than trusting any request arriving over the internal network.

### 18.1. Request Smuggling and Parser Differentials

If proxies and backends disagree on framing, headers, or body length, they can see different requests. Standardize parser configurations, reject ambiguous framing, patch proxies/backends, and test across real proxy boundaries. Do not test only application handlers when vulnerabilities live in the proxy chain.

### 18.2. Header and Context Propagation

Never blindly forward headers such as `X-User`, `X-Tenant`, `X-Role`, `Forwarded`, or internal headers. Define trusted proxies, strip client-supplied headers, and regenerate values from verified identities. Cap header lengths and counts to prevent resource exhaustion.

## 19. Post-Transformation Authorization

Transformations can change resource identifiers, owners, tenants, roles, paths, or states. Authorization must execute against the final canonical resource and semantics that the operation acts on.

For example, checking permissions on a raw path string before normalizing and resolving a symlink hits a different file; checking `tenant_id` before enrichment swaps the tenant breaks isolation. In both cases, the authorization decision no longer matches the final target.

Principles:

- Establish canonical resource identity before making authorization decisions.
- Enforce permissions against the target object after mapping/enrichment.
- Never allow clients to assign owner, tenant, role, or approval state.
- Re-check authorization whenever transformations change the resource or destination.
- Enforce tenant boundaries inside queries and storage layers.
- Protect cache keys against omitting tenant or classification dimensions.
- Audit actor, pre/post resources, transformation version, and outcome.
- Never treat signatures or checksums as authorization proof.

If a transformation alters the destination, verify permissions to send data there and check data residency. If a transformation elevates sensitivity or merges datasets, apply the highest matching output classification.

## 20. Transformation Configs, Rule Engines, and Supply Chain

Mappings, schemas, templates, UDFs, and transformation packages may deploy as config or code. Anyone permitted to modify rules can impact data across many tenants or systems.

Risks:

- Rules invoking files, networks, environment variables, or secrets.
- Templates executing unintended expressions.
- Dependency packages replaced or containing malicious code.
- Schema registries allowing malicious producers to break consumers.
- Rules edited directly in production without review.
- Dynamic configs altering execution order or disabling validation.
- Build discrepancies across workers causing inconsistent results.

Controls:

- Version transformation code, configs, schemas, and packages.
- Review and approve changes proportionate to data impact.
- Pin dependencies and image digests; verify provenance/signatures.
- Restrict runtime file/write/network permissions.
- Sandbox UDFs, templates, and custom rules.
- Never embed secrets in rules or notebooks.
- Separate author, approve, deploy, and execute duties.
- Maintain rollbacks, immutable revisions, and before/after audits.
- Test with synthetic data before production runs.
- Monitor drift between running instances/jobs and source of truth.

### 20.1. Rule Administration Privileges

A single rule can read multiple sources and write multiple destinations. Treat rule-editing access like production code access impacting data integrity. Record author, reviewer, ticket, version, deployment timestamp, and which jobs adopted each version.

### 20.2. Secrets and Credentials

Use secret managers or workload identities; scope per job; rotate and revoke on suspected exposure. Keep credentials out of debug outputs, exceptions, notebook outputs, and artifacts. Clean temporary files, environment dumps, and caches when jobs end.

## 21. Error Handling, Quarantine, and Fallbacks

Transformation errors can cause data loss, misprocessing, or unintended privilege exposure. Design error paths as part of the main pipeline.

Error categories:

- Parse errors or unsupported formats.
- Schema/type mismatches.
- Business validation failures.
- Authorization failures.
- Unavailable dependencies/lookups.
- Unavailable destinations or timeouts.
- Partial writes or transaction conflicts.
- Transformation rule exceptions.
- Data quality anomalies.

Controls:

- Reject invalid data with stable error codes.
- Quarantine failed records with minimal metadata and restricted access.
- Never write raw sensitive payloads into error logs.
- Never fall back to weaker validation rules when dependencies fail.
- Never default tenant, owner, or destination to privileged fallback values.
- Enforce bounded retries, backoff, and idempotency.
- Separate transient errors from permanent data errors.
- Enforce dead-letter retention, access controls, and replay procedures.
- Ensure partial processing is detectable and reconcilable.
- Alert on abnormal spikes in rejections, drops, or retries.

Fallbacks must preserve security invariants. If identity, schema, or destination cannot be verified, halt sensitive actions and route records to controlled handling. Never silently skip validation just to keep a pipeline running.

## 22. Observability and Auditing for Transformations

Monitor both technical health and data integrity/quality. Useful metrics include:

- Records received, parsed, rejected, quarantined, and published.
- Error rates by schema/version, source, and transformation rule.
- Input/output bytes, expansion ratios, and processing duration.
- Retries, duplicates, timeouts, backlog, and dead-letter counts.
- Record count or reconciliation mismatches across stages.
- Running transformation versions and schema versions.
- Changes to destinations, permissions, rules, and secret references.
- Sensitive data detected in output tests or policy checks.

Logs should capture job/run ID, event ID, source reference, rule version, schema version, outcome, and reason code. Avoid logging raw payloads or full sensitive fields. Bound correlation ID sizes and never use them in place of identity.

Administrative transformation audits should log actor, action, object, before/after or revision reference, approval, timestamp, and outcome. Store audits where pipeline editors cannot erase their own trails.

### 22.1. Data Quality and Security Signals

A minor change can abruptly spike or drop output record counts. Establish baselines and alert on volume drift, null rates, unique key counts, distribution shifts, new fields, missing fields, and tenant distributions. Data quality anomalies do not prove an attack on their own, but surface mapping bugs, schema drift, or unusual data accesses.

### 22.2. Avoid Over-Logging Data for Debugging

Use synthetic fixtures, masked samples, or controlled record references. If raw records must be viewed during an incident, require time-bounded, scoped, audited access. Delete temporary debug copies once resolved per retention policy.

## 23. Scoped Transformation Testing

Testing must specify in-scope sources, principals, tenants, formats, parsers, schemas, rules, destinations, and consumers. Prefer test environments, synthetic data, isolated destinations, and test accounts.

Verification steps:

1. Reconcile the inventory against actual parsers, schemas, mappings, rules, and versions.
2. Verify size, nesting, record count, and timeout limits at ingress boundaries.
3. Test malformed inputs, duplicate keys, bad encodings, and trailing data.
4. Test normalization with Unicode, percent-encoding, casing, and path edge cases.
5. Test overflow, underflow, `NaN`, `Infinity`, precision, and timezones.
6. Verify field allowlists and attempt mass assignment on `owner`, `tenant`, `role`, and `status`.
7. Verify join conditions, tenant partitions, and cache keys.
8. Test output encoding across HTML, JSON, CSV, SQL, and log contexts.
9. Use canary values to verify end-to-end redaction/tokenization.
10. Verify signatures, canonicalization, replay protection, and metadata integrity.
11. Simulate archive expansion, nested archives, and path traversal in a sandbox.
12. Verify retries, duplicates, idempotency, partial writes, and dead-letter queues.
13. Test schema evolution across supported producer/consumer versions.
14. Verify permissions of service accounts, jobs, rule editors, and destinations.
15. Confirm audits and lineage link input, rule version, and output.
16. Reconcile record counts and checksums across stages.
17. Verify rollbacks and replays cause no unintended side effects.
18. Confirm logs/errors contain no secrets or raw PII.

Never send malicious payloads to production systems outside authorized scope. Use controlled fixtures and isolated workers for parser/file tests. Tests must inspect outputs and side effects, not just HTTP status codes.

### 23.1. Property-Based and Fuzz Testing

Property-based testing verifies invariants across broad inputs—for example, normalization must be idempotent, parse-serialize must preserve contract semantics, or outputs must stay within bounds. Fuzz testing uncovers crashes, hangs, and parser differentials on malformed inputs.

Cap CPU, memory, and execution time for fuzz targets. Save seeds and minimal reproducers; triage bugs across parsers, transformation rules, and consumers.

### 23.2. Differential Testing

When multiple components parse the same format, run identical fixtures through gateway, service, worker, and consumer. Compare parsed structures and semantics. Where results diverge, align parser options or reject ambiguous inputs before they cross multiple trust boundaries.

### 23.3. Metamorphic Testing

Metamorphic testing checks input-output relationships when exact outputs are hard to enumerate—for instance, normalizing twice must equal normalizing once, reordering JSON fields must not alter semantics, or retrying an event must not create a second side effect under idempotent contracts.

## 24. Common Attack Paths

| Entry Condition | Weakness | Potential Impact Path |
|---|---|---|
| Request with duplicate JSON keys | Gateway and backend pick different values | Validation bypass or altered role/tenant |
| Multi-decoded URL/path | Authorization runs before canonicalization | Path traversal or out-of-scope resource access |
| Imported file with nested archive | Unbounded expansion and nesting | Resource exhaustion or arbitrary file write |
| Client supplies `owner`/`tenant` fields | Mass assignment and whole-object mapping | Ownership takeover or cross-tenant access |
| Producer schema changes | Legacy consumer misinterprets fields/types | Logic errors, policy bypass, or crashes |
| CSV export contains formulas | Spreadsheet context unescaped | Formula injection when users open file |
| ETL join omits tenant key | Broad query rights and flawed partitioning | Cross-tenant data leakage |
| Rule engine accepts arbitrary expressions | File/network/secret access enabled | Code execution or data exfiltration |
| Redaction applied only in UI | Queues/archives keep raw values | PII leakage via copies |
| Unsalted hashed identifiers | Predictable values | Dictionary-based re-identification |
| Signature verified on wrong canonical form | Parties canonicalize differently | Forgery or false event rejections |
| Non-idempotent retries | Consumer repeats side effects | Double charges or duplicate entitlements |
| Enrichment cache lacks tenant scope | Cache key omits tenant dimension | Returning another tenant's data |
| Unsafe XML/YAML parser | External entities or object construction | SSRF, file read, or code execution |
| Transformation fallback skips validation | Dependency failure enables permissive mode | Corrupt data or out-of-scope privilege |

## 25. Prioritizing Findings and Initial Remediation

| Finding | Potential Impact | Initial Remediation |
|---|---|---|
| Unbounded parser resources | Denial of service | Cap bytes, depth, counts, CPU, and timeouts |
| Outdated parser/serializer versions | Parser exploits or semantic bugs | Patch, pin versions, monitor advisories |
| Gateway/backend parse mismatches | Validation or authorization bypass | Reject ambiguous inputs, align parsers |
| Normalization after authorization | Acting on different resource than checked | Canonicalize prior to authorization decisions |
| Whole-object automatic mapping | Mass assignment | Explicit allowlists and dedicated DTOs |
| Joins lacking tenant boundaries | Cross-tenant disclosure | Enforce tenant keys in queries/storage |
| Over-privileged rule engines | RCE, SSRF, or exfiltration | Sandboxing and least privilege |
| Redaction after fan-out | Raw PII in downstream copies | Redact before fan-out and audit all sinks |
| Missing schema versioning | Consumers misinterpret data | Enforce contract/version compatibility |
| Non-idempotent retries | Duplicate side effects | Idempotency keys and transactional design |
| Missing lineage/audits | Inability to trace changes | Log rule version, actor, and run references |
| Uncontrolled exports | Large-scale data leaks | Scoping, approvals, expirations, and audits |

Prioritize transformation paths capable of altering identity, tenant, owner, permissions, destinations, or sensitive data. Code-executing parsers, over-privileged rule engines, cross-tenant joins, and broken redaction also demand urgent attention.

## 26. Example Transformation Pipeline Policy

The following YAML illustrates a baseline policy for a pipeline ingesting partner events, normalizing them, and forwarding them internally. This structure is illustrative; actual schemas must align with your deployment platform.

~~~yaml
transformation_policy:
  pipeline: partner-order-events
  owner_team: integration-platform
  environment: production

  source:
    type: authenticated-webhook
    allowed_partners:
      - partner-a
    max_payload_bytes: 1048576
    accepted_content_types:
      - application/json

  parser:
    format: json
    reject_duplicate_keys: true
    reject_trailing_data: true
    max_depth: 32
    max_fields: 200
    timeout_ms: 500

  schema:
    name: partner-order-event
    version: 3
    unknown_fields: reject
    compatibility: explicit

  normalization:
    decode_policy: once
    text_form: NFC
    timestamp_timezone: UTC
    reject_malformed_encoding: true

  validation:
    required_fields:
      - event_id
      - order_reference
      - event_type
    max_string_length: 2048
    reject_non_finite_numbers: true
    business_rules: versioned

  mapping:
    mode: explicit_allowlist
    client_controls:
      - order_reference
      - event_type
    server_controls:
      - tenant_id
      - received_at
      - source_identity
    prohibit_mass_assignment: true

  privacy:
    raw_credentials: prohibited
    redact_personal_fields_before_publish: true
    token_mapping_access: restricted

  destination:
    topic: internal-order-events
    allowlist_only: true
    tenant_partition_required: true
    transport: tls

  execution:
    service_identity: partner-event-transformer
    network_egress: approved-destinations-only
    max_runtime_seconds: 10
    idempotency_required: true

  failure:
    invalid_record: quarantine
    retry_transient_only: true
    max_attempts: 5
    dead_letter_access: restricted

  audit:
    record_actor_and_rule_version: true
    record_schema_version: true
    record_input_output_reference: true
    raw_payload_logging: prohibited
~~~

Declaring a policy does not prove runtime enforcement. Verify actual parser options, mapping code, service identities, topic ACLs, tenant partitions, redaction points, retry behavior, and quarantine access rights.

## 27. Example Post-Transformation Event

The JSON below illustrates a normalized event enriched with metadata from trusted ingress. Identifiers are dummy data.

~~~json
{
  "event_id": "evt-example-7f2a",
  "schema_version": 3,
  "event_type": "order.status_changed",
  "source": {
    "partner_ref": "partner-a",
    "identity_verified": true
  },
  "context": {
    "tenant_ref": "tenant-example-18",
    "received_at": "2026-11-28T10:15:30Z",
    "transformation_version": "order-event-map-12"
  },
  "data": {
    "order_reference": "order-example-42",
    "status": "confirmed",
    "amount": "125.50",
    "currency": "USD"
  },
  "privacy": {
    "raw_payload_retained": false,
    "personal_fields_redacted": true
  }
}
~~~

In production systems, `identity_verified`, `tenant_ref`, `received_at`, and `transformation_version` must be generated or verified by trusted components. Never allow partners to set these metadata fields in payloads and let consumers treat them as proof.

## 28. Example Controlled Pipeline

The following pseudocode illustrates processing order at an ingress point. Actual implementations must align with platform protocols, frameworks, and business rules.

~~~python
def handle_partner_event(raw_body, authenticated_partner):
    enforce_size_limit(raw_body, max_bytes=1_048_576)

    parsed = parse_json_rejecting_duplicate_keys(raw_body)
    validate_schema(parsed, schema_name="partner-order-event", version=3)

    normalized = normalize_event_once(parsed)
    validate_semantics(normalized)

    tenant = resolve_partner_tenant(authenticated_partner)
    authorize_partner_event(authenticated_partner, tenant, normalized)

    domain_event = map_explicit_fields(
        normalized,
        trusted_partner=authenticated_partner,
        trusted_tenant=tenant,
    )

    enriched = enrich_from_authorized_sources(domain_event, tenant)
    output = redact_fields_for_destination(enriched)

    publish_idempotently(
        output,
        destination=approved_topic_for(tenant),
        idempotency_key=output["event_id"],
    )

    record_transformation_audit(
        partner=authenticated_partner.subject_id,
        tenant=tenant.id,
        schema_version=3,
        rule_version="order-event-map-12",
        event_id=output["event_id"],
    )
~~~

Each function represents an independent control. Avoid collapsing everything into an opaque helper with unclear semantics. `authenticated_partner` must come from verified transport/token/signature authentication; `tenant` must resolve from managed relationships; `destination` must come from an approved registry.

## 29. Lifecycle and Change Management

Transformations change when sources add fields, schemas bump versions, business rules evolve, new consumers onboard, or destinations move. One edit can affect copies and consumers invisible to the rule author.

Reference lifecycle:

1. **Register:** record source, destination, owner, purpose, and data classification.
2. **Design:** specify schema, trust boundaries, mapping, and canonicalization.
3. **Assess:** identify threats, runtime permissions, sensitive data, and side effects.
4. **Approve:** review code, rules, schemas, dependencies, and destinations.
5. **Test:** run fixtures, fuzzing, differential tests, and tenant isolation tests.
6. **Deploy:** release immutable versions with controlled rollouts.
7. **Verify:** reconcile effective configs, outputs, lineage, and record counts.
8. **Monitor:** track error rates, drift, duplicates, drops, and data quality.
9. **Review:** periodically audit permissions, dependencies, consumers, and retention.
10. **Decommission:** revoke identities/secrets, halt jobs, and dispose of copies per policy.

Changes requiring review include updates to parsers, serializers, normalization, schemas, field mappings, join keys, redaction, encryption, destinations, service accounts, retries, UDFs, packages, or data retention. Exceptions need owners, justifications, scopes, expirations, and compensating controls.

## 30. Data Transformation Inventory Checklist

- [ ] Sources, entry points, parsers, schemas, transformations, and destinations are listed for every flow.
- [ ] Owners, principals, tenants, regions, purposes, and classifications are identified.
- [ ] Parsers/serializers, versions, and actual runtime configs are inventoried.
- [ ] Payload size, nesting, record count, runtime, and resource limits are enforced.
- [ ] Parsers reject malformed inputs, duplicate keys, or ambiguous forms per policy.
- [ ] XML/YAML and file parsers disable unnecessary dangerous features.
- [ ] Decoding, normalization, and canonicalization have explicit order and counts.
- [ ] Authorization uses canonical resource identity post-transformation.
- [ ] Type coercion, numeric ranges, precision, timezones, and units are defined.
- [ ] Schema validation is separated from semantic validation and authorization.
- [ ] Mappings use allowlists; `owner`, `tenant`, `role`, and `status` fields are protected.
- [ ] Enrichment, joins, caches, and aggregations preserve tenant boundaries.
- [ ] Output encoding matches HTML, SQL, shell, URL, CSV, JSON, and log contexts.
- [ ] Rules, templates, and UDFs lack unnecessary file, network, or secret access.
- [ ] Redaction occurs before fan-out; queues, retries, archives, and exports are verified.
- [ ] Tokenization, hashing, and pseudonymization include re-identification controls.
- [ ] Encryption/signatures use clear canonicalization and authenticated metadata.
- [ ] Archives/compression enforce expansion, nesting, and path-traversal limits.
- [ ] ETL/stream jobs use dedicated identities, versioning, lineage, and tenant isolation.
- [ ] Retries, replays, duplicates, and partial writes enforce idempotency/reconciliation.
- [ ] Error paths enforce quarantine, dead-letter handling, retention, and access policies.
- [ ] Transformation configs, schemas, and dependencies are versioned, reviewed, and audited.
- [ ] Observability logs rule versions, schema versions, run IDs, and outcomes.
- [ ] Logs/errors exclude raw secrets or sensitive payloads outside policy.
- [ ] Tests cover malformed inputs, parser differentials, fuzzing, properties, and regressions.
- [ ] Input references, transformation versions, and output references are traceable.
- [ ] Rollbacks, backfills, and replays produce no unintended side effects.
- [ ] Offboarding revokes credentials, stops jobs, and handles copies per retention.

## Conclusion

Data transformation spans an attack surface stretching from input parsers through mapping, normalization, enrichment, serialization, ETL, stream processing, and final consumers. Every stage can alter data representation or meaning, create new copies, and influence authorization decisions. Inventory all sources, parsers, schemas, rules, identities, destinations, and failure paths; preserve provenance and lineage; bound resources; canonicalize before comparing or authorizing; use allowlist mappings; protect tenant boundaries; encode per output context; redact before fan-out; and govern rules/dependencies as code. When effective transformations, outputs, and access rights are verified end-to-end, organizations maintain data integrity and reduce risks of injection, disclosure, privilege bypass, resource exhaustion, and business logic errors.
