# Input Sources, Schema, Size, and Normalization Checklist

Input controls must be implemented at every trust boundary of an application. Data does not only come from browser forms or query strings; it can also arrive from APIs, webhooks, message queues, file uploads, bulk imports, cookies, headers, configurations, caches, partner services, and background jobs. A source considered internal or already passed through a gateway may still contain malformed, stale, modified data, or data produced by a different producer version.

This checklist helps development and operations teams identify all input sources, validate schemas, enforce size limits, and standardize normalization rules before deployment. The checks need to be verified across the application, reverse proxy, API gateway, workers, data stores, and file storage systems. The goal is for every component to interpret the same data, consistently reject invalid or oversized payloads, and use the exact same normalized value for validation, authorization, and final operations.

## 1. Inventory All Input Sources

Before release, create an inventory of data sources and processing flows. For each source, explicitly document the producer, transport, parser, consumer, data owner, and trust boundary.

| Source | Examples | Controls to Define |
|---|---|---|
| Browser request | Path, query, form, JSON body, header, cookie. | Authentication, schema, request limits, parser, and per-endpoint validation. |
| External API | Partners, identity providers, payment providers. | TLS, source authentication, schema version, timeouts, response validation, and data limits. |
| Webhook | Events from payment or SaaS systems. | Signature verification on exact payload bytes, replay protection, schema, and idempotency. |
| Message queue/event bus | Business events, background jobs, streams. | Producer identity, schema registry/version, message limits, retry, and dead-letter policy. |
| File upload/import | CSV, JSON, XML, images, documents, archives. | Size, content type, safe parser, malware scan, and isolated storage area. |
| Database/cache | Legacy records, cache entries, replicas. | Data provenance, schema migration, freshness, tenant scope, and validation on read. |
| Configuration/secret store | Environment variables, config files, secret manager. | Read/write permissions, config schema, version, release source, and keeping secrets separate from public input. |
| CLI/admin tool | Command-line arguments, operational scripts, manual imports. | Operator permissions, parser, validation, and audit trail. |
| Internal system | Service-to-service requests, RPC, gRPC. | Service identity, contract, limits, and independent verification at the consumer. |

Do not overlook rarely used data sources. An administrative endpoint, an infrequent webhook, or a scheduled worker can still become an entry point for untrusted data. When a flow has multiple producers, list each producer and the supported contract versions.

### 1.1 Define Trust Boundaries

- [ ] Every source has a clearly documented owner and intended purpose.
- [ ] Distinguish data created by users, partners, internal services, and operational systems.
- [ ] Do not treat internal data as implicitly trustworthy; consumers must still authenticate, parse, and validate.
- [ ] Document where TLS terminates, where identity authentication occurs, and where payloads are decoded/decrypted.
- [ ] Identify which data can be modified by proxies, queues, caches, or middleware.
- [ ] Identify which data contains tenant, user, owner, or permission identifiers; do not trust client-asserted fields to make authorization decisions.
- [ ] Define where raw payloads are stored for investigation and the retention/deletion policy for that data.
- [ ] Ensure raw payloads used for auditing are protected, access-restricted, and do not contain unnecessary secrets.

### 1.2 Do Not Confuse Provenance with Validity

A valid webhook signature only proves the payload came from the key holder according to the protocol; it does not prove all fields conform to the schema or business rules. A message from an internal queue can still be produced by a buggy producer or an older version. Data from a cache may be syntactically valid yet expired or belong to another tenant.

Therefore, provenance verification and validation are two separate concerns. Verify transport, signatures, or service identity first; then parse, check schema, limits, freshness, and permissions before using the data.

## 2. Standardize Schema Contracts

Every API, event, file import, and configuration should have a versioned schema or contract. A schema describes the data structure; business validation adds conditions that the schema cannot fully express.

Schema checklist:

- [ ] Every endpoint or message type has a clear schema and an accountable owner.
- [ ] Schema versioning or compatibility rules exist when producers and consumers are deployed independently.
- [ ] Data types are explicitly declared; reject arbitrary type coercion from strings to numbers, booleans, or dates.
- [ ] Required fields, optional fields, null values, and defaults have unambiguous semantics.
- [ ] String lengths, element counts, numeric ranges, precision, and scale are bounded.
- [ ] Enums and states use allowlists; unrecognized values are handled according to the contract.
- [ ] Cross-field relationships and business invariants are validated after parsing.
- [ ] Read-only or administrative fields are not accepted from clients unless through a dedicated privileged flow.
- [ ] Unknown fields are rejected or ignored per a published compatibility policy; never automatically bind them into internal objects.
- [ ] Duplicate keys, duplicate parameters, and ambiguous data have well-defined behavior.
- [ ] Parsers and schema validators are version-managed; version changes include compatibility testing.

### 2.1 Validate with Allowlists

For fields with a finite value domain, prefer allowlists. For example, order status only accepts defined states; document type only accepts supported formats; region codes or account types must belong to an approved list.

Do not rely on denylists of a few dangerous strings such as quotes, angle brackets, SQL keywords, or script tags. Data can be represented in many ways, and stripping characters can alter legitimate values. For free-text fields, define length limits, Unicode rules, and context-safe output handling rather than attempting to remove every character that looks dangerous.

### 2.2 Prevent Mass Assignment

Mass assignment occurs when an application directly maps all fields in a request onto a domain object or database model. A client can add unauthorized fields such as `role`, `ownerId`, `tenantId`, `isApproved`, `price`, or `internalStatus`.

- [ ] Use a dedicated request DTO with an allowlist of fields the client is permitted to modify.
- [ ] Do not bind requests directly to entities, ORM models, or objects containing administrative fields.
- [ ] Separate regular profile update operations from privileged operations.
- [ ] Have the server determine `owner`, `tenant`, `role`, and controlled state fields.
- [ ] Test sending extra fields outside the schema and verify they are rejected or ignored per the contract.
- [ ] Enforce authorization on sensitive individual fields, not only on endpoint invocation.

### 2.3 Duplicate Keys and Parameters

JSON, query strings, and forms can contain duplicate keys or parameter names. Different parsers may pick the first value, the last value, keep all values, or raise an error. If a gateway inspects one value while the backend uses another, validation bypass or authorization discrepancies can occur.

- [ ] JSON parsers detect or reject duplicate object keys per policy.
- [ ] APIs define how duplicate query parameters are handled; reject when values could alter security decisions.
- [ ] Do not allow proxies and backends to use different value-selection rules.
- [ ] Test identifier, tenant, role, redirect URL, and filter fields with duplicate parameters.

## 3. Content-Type and Parser Controls

The parser must match the declared format and the endpoint's contract. Do not use a permissive parser to attempt reading arbitrary payload types.

- [ ] Check `Content-Type` and `charset` before parsing the body.
- [ ] JSON endpoints only accept supported media types; do not automatically parse XML, forms, or arbitrary text.
- [ ] Do not trust a client-supplied `Content-Type` as sole proof of the actual file type.
- [ ] Reject malformed byte sequences or unsupported charsets per the contract.
- [ ] Use standard format-specific parsers rather than regexes or hand-written string manipulation.
- [ ] Disable unnecessary parser features, such as external entities in XML if there is no legitimate requirement.
- [ ] Limit nesting depth, token count, element count, and parse duration.
- [ ] Clearly define behavior for BOM, newlines, whitespace, and control characters.
- [ ] Do not decode the same protocol layer in both the proxy and the application when the contract designates a single responsible component.
- [ ] Do not automatically try multiple charsets or multiple parsers until one accepts the payload.

For XML, disable external entities and features capable of file or network access unless the application requires them; limit entity expansion and depth. For JSON, limit size, nesting, element count, and detect duplicate keys when sensitive fields could be affected. For CSV, define delimiter, quote, escape, encoding, and malformed-row handling; do not treat CSV as harmless plain text when data may be opened in a spreadsheet.

## 4. Multi-Layer Size Limits

Size limits must be enforced before a parser consumes excessive memory or CPU. Limiting only at the controller is insufficient if a reverse proxy, framework, or middleware has already buffered the entire body beforehand.

| Layer | Limits to Configure |
|---|---|
| CDN / edge | Request size, rate, timeout, header size, and behavior when limits are exceeded. |
| Reverse proxy / gateway | Body size, header size, header count, body-read timeout, and upload limits. |
| Web server / framework | Request body, form fields, multipart parts, file count, and buffers. |
| Parser | JSON/XML depth, token count, element count, string length, and parse time. |
| Application | Business limits, record count, field count, and total data size. |
| Queue / event bus | Message size, batch size, retention, and consumer limits. |
| File processing | File size, decompressed size, entry count, archive depth, and processing time. |
| Database / storage | Column length, object size, quota, and transaction limits. |

### 4.1 Bytes, Characters, and Actual Size

Do not confuse byte limits with character limits. A Unicode string can use multiple UTF-8 bytes per code point; emojis or non-BMP characters may also be counted differently depending on the runtime. If an API limits content by character count, the backend still needs byte limits to protect memory and transport.

- [ ] Define the unit for each limit: byte, code point, UTF-16 code unit, grapheme cluster, element, or record.
- [ ] Limit both the total request body and each individual field.
- [ ] Check size after decoding if encoding expands the data size.
- [ ] Account for header, query string, and cookie sizes, not just the body.
- [ ] Limit field counts, array element counts, and object depth.
- [ ] Return clear errors when limits are exceeded; do not silently truncate if truncation could alter identifiers or security decisions.

### 4.2 Compression and Archives

Compressed payloads can be small in transit yet expand into huge datasets. Archives can also contain many entries, deep paths, or nested content.

- [ ] Limit both compressed and decompressed sizes.
- [ ] Limit compression ratio, entry count, directory depth, and total bytes written.
- [ ] Apply timeouts and CPU/memory limits to decompression.
- [ ] Block path traversal, absolute paths, and unsafe symlinks.
- [ ] Do not extract into the web root or an executable area.
- [ ] Reject archives nested too deeply or exceeding resource budgets.
- [ ] Test archive bombs and files whose metadata size does not match actual content.

## 5. Time, Rate, and Resource Limits

Small payloads can still cause resource exhaustion if a parser takes too long to process them or an endpoint is called repeatedly.

- [ ] Set timeouts for request reading, parsing, upstream calls, and file processing.
- [ ] Enforce rate limits by principal, IP, API key, or tenant according to the risk model.
- [ ] Limit concurrent requests and active background jobs.
- [ ] Limit retry counts and retry duration; do not infinitely retry malformed payloads.
- [ ] Offload heavy tasks to bounded queues with backpressure.
- [ ] Enforce quotas for imports, exports, uploads, and bulk operations.
- [ ] Return controlled overload errors without leaking stack traces or internal details.
- [ ] Monitor parse latency, request size, rejection rate, and resource consumption.

Rate limiting does not replace size limits, and size limits do not replace timeouts. Both must be applied because small payloads can exhaust CPU, while large payloads can cause memory pressure even when sent only once.

## 6. Field-Specific Normalization

Normalization helps components interpret the same meaning, but a single rule must not be applied uniformly to all inputs. Choose normalization based on field semantics and document it in the contract.

| Field Type | Rules to Define | What to Avoid |
|---|---|---|
| Username / Unicode identifier | Choose NFC or a specific rule; apply consistently on create, store, lookup, and uniqueness checks. | Normalizing differently across services or applying global NFKC without justification. |
| Email | Use a published parser and domain/local-part policy; avoid hand-written speculative canonicalizers. | Blindly lowercasing the entire address if the system has not defined those semantics. |
| Hostname / domain | Use an IDNA library and consistent DNS rules. | Simple string suffix comparison or custom Unicode domain handling. |
| URL | Parse into scheme, host, port, path, query; normalize and validate each part. | Decoding the entire URL with generic string operations. |
| Filesystem path | Use platform path APIs, resolve under a fixed root, then verify containment. | Prefix string comparison or only stripping traversal segments with regex. |
| Enum / technical code | Use an ASCII allowlist and explicit case rules. | Accepting arbitrary characters and auto-correcting to the closest match. |
| Password / token / signature | Preserve exact bytes or strings per protocol; only transform if required by the authentication standard. | Automatic trimming, lowercasing, or Unicode normalization. |
| Free text | Preserve original content; create an auxiliary form for search if needed. | Mutating original data or treating normalization as output encoding. |

### 6.1 Decode Exactly Once

Each protocol encoding layer must have a designated component responsible for decoding. For example, the URL parser handles URL percent-encoding; the JSON parser handles JSON escapes; the multipart parser handles boundaries and headers. Do not manually decode before calling a parser that already decodes the same layer.

- [ ] Identify which layer decodes and which value is passed to the next step.
- [ ] Reject malformed escapes, invalid UTF-8 bytes, or unsupported charsets per the contract.
- [ ] Do not loop decoding until the string no longer contains percent signs or entities.
- [ ] Test proxies, gateways, and backends to ensure no unintended repeated decoding occurs.
- [ ] Preserve raw bytes when verifying signatures, MACs, or hashes defined over wire bytes.

### 6.2 Unicode and Length

Two strings can look identical visually while having different code points. If an identifier field uses normalization, both uniqueness checks and lookups must operate on the canonical form. NFC/NFD handle canonical equivalence; NFKC/NFKD also fold compatibility characters and can lose meaningful distinctions.

- [ ] Define the canonical form for each Unicode field.
- [ ] Test NFC/NFD, composed characters, non-BMP characters, combining marks, and invisible characters.
- [ ] Enforce uniqueness on the canonical value with an appropriate database constraint.
- [ ] Do not treat normalization as a defense against homoglyphs or name spoofing.
- [ ] Define length in bytes, code points, or grapheme clusters and enforce consistently on client and server.
- [ ] Do not truncate strings in the middle of a byte sequence or surrogate pair.

## 7. Standard Input Processing Order

The execution order must be explicit to avoid validating one representation while using another:

1. **Transport limits:** check request size, headers, timeouts, and rate before buffering or fully parsing.
2. **Source and protocol verification:** verify TLS, webhook signatures, or service identity when required by the contract; check `Content-Type` and `charset`.
3. **Parse once:** use the format-appropriate parser and reject malformed or ambiguous structures.
4. **Field-specific canonicalization:** apply only the rules specified for each data type.
5. **Schema and business validation:** check types, value ranges, lengths, cross-field relationships, and invariants.
6. **Authorize:** verify the principal has permission for the resource represented by the canonical value.
7. **Business processing:** use the exact parsed, normalized, and validated value; never fall back to raw input.
8. **Output protection:** when returning data, build a DTO and encode appropriately for the target context.

~~~mermaid
flowchart TD
    A[Input source] --> B[Transport size and rate limits]
    B --> C[Source identity and Content-Type]
    C --> D[Protocol parser]
    D --> E[Field-specific canonicalization]
    E --> F[Schema and business validation]
    F --> G[Authentication and authorization]
    G --> H[Business operation using checked value]
    H --> I[DTO filtering and output encoding]
~~~

Not every source requires the exact same transport verification steps, but every applicable step must have a clear owner and contract. If a step fails, data must not fall through to a less-controlled processing branch.

## 8. Dedicated Checklist for APIs and Webhooks

### API

- [ ] Every endpoint has managed request/response schemas and versions.
- [ ] HTTP method and `Content-Type` match the endpoint's function.
- [ ] Headers, query parameters, path parameters, and body are all validated.
- [ ] Do not bind requests directly into domain entities or ORM models.
- [ ] Unknown fields, duplicate keys, and wrong data types have deterministic behavior.
- [ ] Pagination, filtering, sorting, and bulk sizes are bounded.
- [ ] Do not trust client-sent `tenantId`, `ownerId`, or `role` for authorization decisions.
- [ ] Responses contain only fields the client is authorized to see.

### Webhook

- [ ] Verify signatures over exact payload bytes using the published algorithm.
- [ ] Check timestamps, nonces, or replay-protection mechanisms if supported by the protocol.
- [ ] Validate event type, schema version, and identifiers.
- [ ] Enforce idempotency to prevent duplicate event processing.
- [ ] Limit body size, timeouts, and ingestion rate.
- [ ] Do not call arbitrary URLs or hosts supplied inside the payload.
- [ ] Verify permissions and business state before performing actions.
- [ ] Do not log signing secrets or full sensitive payloads.

## 9. Dedicated Checklist for File Uploads and Imports

- [ ] Limit total request size, individual file size, file count, and decompressed size.
- [ ] Check extensions against an allowlist, but do not treat extensions as proof of file type.
- [ ] Inspect MIME type and content signature using appropriate libraries.
- [ ] Parse with updated parsers; isolate processing of complex formats.
- [ ] Scan for malware or keep files quarantined while scan status is incomplete.
- [ ] Generate server-managed storage names; never use client-sent paths for direct writes.
- [ ] Block path traversal, absolute paths, and unsafe symlinks inside archives.
- [ ] Store outside the web root or executable locations.
- [ ] Limit row count, column count, depth, and total records during imports.
- [ ] Check for formula injection if CSV data may be opened in spreadsheets.
- [ ] Do not serve uploaded files as active HTML/SVG on a trusted origin without isolation mechanisms.
- [ ] Record scan status, checksum, and provenance so downstream services consume the exact same file version.

Client-sent filenames, MIME types, and `Content-Type` headers can be spoofed. Accepting a file must rely on multi-layered inspection and business policy rather than a single metadata field.

## 10. Deployment Configuration and Change Management

Limits and schemas must be managed as production configuration rather than letting each instance or environment pick different values ad hoc.

- [ ] Store schemas, size limits, timeouts, rate limits, and normalization policies in versioned configuration.
- [ ] Review limit changes alongside API changes or new data types.
- [ ] Synchronize limits across CDN, proxy, gateway, framework, queue, and workers.
- [ ] Enforce limits at the earliest possible layer while retaining validation at the consumer.
- [ ] Maintain a compatibility plan for schema upgrades; define support windows for older producers.
- [ ] Do not allow production to run permissive parsers solely for temporary compatibility.
- [ ] Manage configurations with least privilege; validate configs before applying.
- [ ] Do not place secrets in public config files or environment variables bundled into the frontend.
- [ ] Maintain a rollback plan for schema/limit changes without opening limits indefinitely to mitigate incidents.
- [ ] Verify live deployed configuration after deployment rather than only reviewing source files.

When changing size limits, assess the impact on clients, proxies, queues, storage, and downstream consumers. Relaxing limits at the gateway without increasing parser or storage budgets can shift failures downstream. Raising limits requires justification, resource bounds, and load testing.

## 11. Post-Deployment Testing and Monitoring

### 11.1 Mandatory Test Suite

| Category | Test Data | Expected Result |
|---|---|---|
| Schema | Missing fields, extra fields, wrong types, nulls, and unknown enums. | Rejected or handled per contract; non-allowlisted fields are not bound. |
| Duplicate | Duplicate JSON keys, duplicate query parameters, repeated headers. | Rejected or selected consistently across all layers. |
| Size | Just below, exactly at, and exceeding the limit. | Boundaries enforced consistently; no silent truncation. |
| Unicode | NFC/NFD, combining marks, emojis, homoglyphs, zero-width characters. | Field-appropriate canonicalization and length calculated in defined units. |
| Encoding | Malformed UTF-8, invalid escapes, double encoding, and charset mismatches. | Consistently rejected; no repeated decoding. |
| Archive | Many entries, path traversal, symlinks, high compression ratios. | Bounded or rejected; nothing written outside the root. |
| Import | Many rows/columns, CSV formulas, overly long values. | Limits enforced; imported content is not executed. |
| Authorization | Spoofed tenant/owner, privileged role or status fields. | Cannot alter permissions via input; checked against canonical resource. |
| Resource exhaustion | Slow requests, deep nesting, repeated messages, continuous retries. | Timeouts, quotas, backpressure, and rate limits engage. |

### 11.2 Telemetry

- [ ] Record request sizes by endpoint and source without logging sensitive payloads.
- [ ] Track schema validation failures, parser errors, and unknown fields.
- [ ] Track requests rejected due to size, timeout, rate, or quota.
- [ ] Track dead-lettered queue messages and their reasons.
- [ ] Track parse, decompression, scan, and import durations.
- [ ] Alert when a source starts sending older schema versions or anomalous payloads.
- [ ] Logs include correlation IDs and necessary metadata without recording secrets, tokens, or full bodies.
- [ ] Provide dashboards by endpoint, tenant, or producer aligned with data-access permissions.

Error messages returned to clients should indicate the violated field or limit only to the extent necessary. Do not return stack traces, parser internals, server paths, or raw payloads. For message queues and batch imports, log record indices or correlation IDs for investigation without exposing sensitive data.

## 12. Consolidated Release Checklist

### Input Sources

- [ ] Inventoried browser, API, webhook, queue, file, database/cache, config, and operational tool inputs.
- [ ] Documented owner, transport, parser, and trust boundary for each source.
- [ ] Internal and partner sources are still authenticated and validated at the consumer.
- [ ] Signatures, service identity, and replay protection are applied where required.

### Schema

- [ ] Contracts and versions are managed.
- [ ] Types, required fields, enums, lengths, and business invariants are validated.
- [ ] Unknown fields, duplicate keys, and duplicate parameters have well-defined behavior.
- [ ] DTO allowlists prevent mass assignment and privileged fields.
- [ ] Parsers match formats and disable unnecessary dangerous features.

### Size and Resources

- [ ] Limits configured at edge, proxy, framework, parser, application, queue, file, and storage layers.
- [ ] Distinguished bytes, code points, grapheme clusters, elements, and records.
- [ ] Limits enforced on compressed/decompressed sizes, archive entries, and nesting.
- [ ] Timeouts, rate limits, concurrency, quotas, and retries are bounded.
- [ ] Limit violations are rejected explicitly without silent truncation.

### Normalization

- [ ] Each field has dedicated decode, normalization, and comparison rules.
- [ ] Each encoding layer is decoded once at its designated component.
- [ ] Unicode normalization is applied only where field semantics require it.
- [ ] Passwords, tokens, signatures, and opaque data are preserved verbatim per contract.
- [ ] Validation, authorization, and final operations use the same canonical value.
- [ ] Compatibility tested across proxy, gateway, and consumer.

### Release Evidence

- [ ] Schema, size boundary, Unicode, encoding, and parser differential tests PASSED.
- [ ] Upload/import/archive and resource exhaustion tests PASSED.
- [ ] Production configuration verified post-deployment.
- [ ] Telemetry and alerts active without collecting secrets.
- [ ] Owner and review process established for schema, limit, or normalization policy changes.

## 13. Conclusion

Robust input control begins with knowing where data originates and which component is responsible for parsing it. Schemas define structure and types; size limits protect memory, CPU, storage, and downstream systems; normalization aligns components on how multi-representation fields are interpreted. These three control groups must work together with authentication, authorization, and output encoding.

Before deploying, verify that every input source has an owner and a contract, every parser has bounds, every sensitive field has an allowlist and appropriate normalization rules, and every operation uses the validated value. When a layer cannot verify data or when limits are exceeded, the system must fail safely and record sufficient metadata for investigation.
