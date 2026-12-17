# Encoding, DTD, and Schema Validation

## Objectives and Scope

XML is commonly used in enterprise integrations, SOAP, configuration files, document exchange, and data import/export. An XML document passes through multiple stages: bytes are decoded according to an encoding, the parser checks syntax and namespaces, a DTD or schema may apply structural rules, and the application maps the content into business objects. If these stages use different encodings, load DTDs from untrusted sources, or validate against client-specified schemas, an apparently valid document can trigger local file reads, unintended network access, resource exhaustion, or data distortion.

This lesson belongs to the **XML context** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain focuses on designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. For XML, it is essential to understand how encoding is determined, the roles of DTD and schema validation, and how to configure parsers so they neither process external resources nor handle overly expensive structures.

Three control layers must be kept distinct:

- **Encoding and decoding:** converting bytes into XML text under a valid encoding consistent with the protocol.
- **Well-formedness and DTD/schema validation:** verifying that the document conforms to XML syntax and a trusted structural contract.
- **Parser and application security policy:** enforcing resource limits, disabling unnecessary external access, running business validation, and enforcing authorization.

Successful XML parsing or passing XSD validation does not mean the data is trustworthy. Content can still contain malicious URLs, disallowed paths, unsafe HTML, or unauthorized action requests. Each verification layer must be performed separately.

## 1. XML Encoding

XML is transmitted and stored as bytes. Before a parser can interpret tags and attributes, it must determine the encoding to decode bytes into characters. An XML document can declare its encoding in the XML declaration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<profile>
  <displayName>Nguyễn An</displayName>
</profile>
```

The `encoding="UTF-8"` declaration describes how the document's bytes are encoded. It does not convert bytes that were produced in a different encoding. If the actual content is Windows-1252 while the declaration claims UTF-8, the parser may reject it or misinterpret the characters.

### 1.1. Byte Encoding and the XML Declaration

The safe workflow is to pass the raw byte stream to the XML parser and let it determine encoding according to XML rules and protocol metadata. Do not read the body into a string using the machine's default charset and then pass that string to the XML parser; doing so strips the parser of its ability to check consistency between bytes, the BOM, and the XML declaration.

When handling XML over HTTP or files:

- Specify accepted encodings in the protocol/media type contract; for new systems, UTF-8 is the simplest and most broadly compatible choice.
- If an endpoint only supports UTF-8, configure the parser/reader to accept only UTF-8 and reject other encodings per contract.
- If multiple legacy encodings must be supported, explicitly enumerate allowed encodings, validate metadata, and test each path; never sequentially try multiple charsets until a "readable" string emerges.
- If transport metadata, BOM, and XML declaration conflict, reject the document rather than letting different layers pick different interpretations.
- When outputting XML, use a serializer that writes bytes in the chosen encoding and emits matching XML declaration/HTTP metadata.

XML parsers follow encoding detection rules based on leading bytes, BOM/signature, and XML declaration; HTTP media types can also carry relevant metadata. The application must clearly define precedence according to the protocol in use. Never invent ad-hoc heuristics per endpoint.

### 1.2. UTF-8 and Invalid Byte Sequences

For UTF-8 XML, byte sequences must be valid UTF-8 and decoded characters must be permitted in the corresponding XML version. Malformed bytes, truncated sequences, overlong encodings, surrogate encodings, or code points outside Unicode range must be rejected.

XML 1.0 also restricts which characters may appear in a document. Certain control characters are invalid even when they have valid UTF-8 byte representations. Thus, two verification layers apply:

1. The decoder checks whether byte sequences are valid UTF-8.
2. The XML parser checks whether code points are allowed in XML 1.0 and whether document syntax is valid.

Do not use replacement decoding to substitute malformed bytes with `U+FFFD` and continue parsing a document that affects business logic or security. Substitution can alter names, IDs, lookup keys, or signed content. On invalid data, return a structured parse error and never use repaired strings for security decisions.

### 1.3. BOM and Encoding Consistency

A UTF-8 BOM consists of the three bytes `EF BB BF` at the start of a stream. XML can use a BOM to aid encoding detection; exact handling must follow the XML parser and protocol. Never blindly strip the first three bytes: data might lack a BOM or another format might follow different rules.

For API systems, pick one consistent convention: producers emit UTF-8, serializers declare UTF-8, consumers parse bytes with a standard XML parser, and test cases cover both BOM-present and BOM-absent inputs per contract. Never allow reverse proxies, middleware, and applications to decode the same body using different charsets.

## 2. Well-Formed XML and Validation

### 2.1. Well-Formedness

Well-formed XML must obey basic syntax rules, for example:

- Exactly one top-level document element.
- Tags are opened and closed properly and nested in correct order.
- Attributes are quoted and attribute names are not duplicated on the same element.
- XML names and namespaces follow syntax rules.
- Special characters are escaped or placed in an appropriate construct.

Example of non-well-formed XML:

```xml
<user>
  <name>An</user>
</user>
```

The `name` tag is not closed properly before `user`. An XML parser must report an error instead of auto-correcting structure the way some HTML parsers might.

### 2.2. DTD Validation

A Document Type Definition (DTD) describes XML structure through declarations of elements, attributes, entities, and content rules. A DTD can be inline within the document or referenced externally:

```xml
<!DOCTYPE note SYSTEM "https://schemas.example/note.dtd">
<note>
  <to>Team</to>
  <body>Hello</body>
</note>
```

A DTD can define external entities or parameter entities. When a parser fetches and processes a DTD, it may read local files, call URLs from the server, or expand entities. This creates a broad attack surface if the document is controlled by the client.

### 2.3. XML Schema (XSD)

XML Schema Definition (XSD) describes XML structure and data types in greater detail than DTD. XSD can specify:

- Allowed, required, or optional elements and attributes.
- Data types such as string, integer, decimal, date, and boolean.
- Min/max bounds, length, patterns, enums, and occurrence counts.
- Namespaces and relationships between elements.
- Nested structures and complex types.

Simple schema example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:element name="profile">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="displayName" type="xs:string"/>
        <xs:element name="age" type="xs:positiveInteger"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

XSD is useful when a strongly typed data contract is needed, but the schema itself is a resource that must be trusted. Never load an XSD from a client-specified URL or automatically follow `xsi:schemaLocation` inside the document.

### 2.4. Validation Does Not Replace Business Checks

XSD can confirm that `age` is a positive integer, yet it does not know whether the sender is authorized to edit that profile or whether the age satisfies business policy. Nor does XSD verify that a URL inside an element is safe for redirects or server-side requests.

Distinguish the layers:

| Layer | Question | Example |
| --- | --- | --- |
| XML well-formedness | Is the XML syntax valid? | Closing tags match, attributes are properly quoted. |
| DTD/XSD validation | Does the document match the contracted structure and types? | `age` is a positive integer, required elements are present. |
| Input/business validation | Do values satisfy application rules? | Name is non-empty, quantity is within limits. |
| Authorization | Is the actor permitted to operate on the resource? | User may only edit profiles belonging to their tenant. |
| Output encoding | Is the data safe in the downstream sink? | Encode XML/HTML/URL per context on output. |

## 3. DTDs and XXE Risks

XML External Entity (XXE) occurs when a parser processes external entities declared in a DTD. An untrusted document can cause the server to read local resources or send network requests to addresses the client cannot reach directly.

Example illustrating an external entity:

```xml
<!DOCTYPE user [
  <!ENTITY external SYSTEM "file:///sensitive/path">
]>
<user>
  <name>&external;</name>
</user>
```

If the parser permits resolving this entity, local resource contents can be injected into the XML tree or error messages. An external entity pointing to a network URL can cause the server to issue requests to internal services—this is SSRF via an XML parser.

### 3.1. Impact of XXE

XXE can lead to:

- Reading local files accessible to the application process, potentially including configurations, credentials, or system data.
- SSRF targeting metadata services, admin endpoints, or internal services.
- Data exfiltration via responses, parser errors, logs, or out-of-band channels.
- Resource exhaustion if entities expand recursively or repeat in high volume.
- Bypassing application-layer network controls because requests originate from the server's network position rather than the client's.

A parser does not need to return file contents directly for a risk to exist. Blind XXE can trigger network side effects or exfiltrate data via indirect channels. Therefore, disable dangerous features in the parser itself rather than merely filtering `DOCTYPE` strings in input.

### 3.2. External General Entities and Parameter Entities

DTDs support multiple entity types. External general entities can be referenced inside document content; external parameter entities are used within DTDs to expand declarations. Disabling only one entity type may be insufficient if the parser still fetches external subsets or processes parameter entities.

A safe baseline policy for untrusted XML generally includes:

- Disabling DTDs completely if the application does not need DTDs.
- Disabling external general entities and external parameter entities.
- Disabling external DTD/subset loading.
- Disabling XInclude if there is no business requirement.
- Blocking file/network access by the parser via external access/resolver properties.
- Enabling secure processing and limiting entity expansion/depth/size per parser capabilities.

If business logic strictly requires a specific DTD set, allow only packaged resources or a local allowlist; never resolve arbitrary URLs. Perform dedicated review and test the configuration on the exact parser implementation.

### 3.3. Entity Expansion and XML Bombs

Even internal DTD entities can be nested or multiplied to generate massive amounts of text from a tiny document. This is commonly known as an entity expansion attack or Billion Laughs. The parser can exhaust CPU and memory before the application ever receives the document.

Mitigations:

- Disable DTDs/entities when not needed.
- Set limits on entity count, nesting depth, total expanded characters, and parse time.
- Limit request bytes before parsing; limit decompressed document size if content coding is used.
- Prefer parsers that support secure processing and well-documented resource limits.
- Use timeouts/cancellation and isolated workers for large or complex documents.
- Monitor parse time, peak memory, entity counts, and limit-exceeded errors.

Do not rely on a single limit. A body byte limit does not stop entity expansion; an entity limit does not stop an XML tree with millions of nodes; a container memory limit does not replace parser hardening.

## 4. Secure XML Parser Configuration

### 4.1. Deny DTD by Default for Untrusted Input

If the feature only needs ordinary XML, the easiest policy to enforce is prohibiting DOCTYPE/DTD. The parser must reject documents with a DOCTYPE instead of fetching DTDs or silently processing entities.

Illustrative Java configuration example using `DocumentBuilderFactory`:

```java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities", false);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities", false);
factory.setFeature(
    "http://apache.org/xml/features/nonvalidating/load-external-dtd", false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

This is an example using common Java XML APIs; supported features/attributes may vary by parser implementation and version. The application must verify that the configuration actually takes effect. If the parser does not support a mandatory security setting, fail closed and pick a supported implementation/configuration; never catch the exception and continue with default parser settings.

`setExpandEntityReferences(false)` does not replace disabling DTDs or external access. `FEATURE_SECURE_PROCESSING` likewise does not replace explicit limits on size, entities, and execution time.

### 4.2. Restricting Resolvers and Resource Access

A parser may use a resolver to fetch DTDs, schemas, or referenced resources. For untrusted input:

- Never let the resolver access `file://`, HTTP, or arbitrary schemes.
- Never let the document dictate which schema/DTD URL is loaded.
- If internal resources are needed, map identifiers to a fixed set of packaged or allowlisted resources.
- Reject any external identifier outside the list; never fall back to a default resolver.
- Run the parser with least-privilege OS permissions and restrict outbound network access at the infrastructure layer where possible.

Do not merely block a few hostnames or IPs in application code. DNS rebinding, redirects, and alternative address representations can weaken allowlists. Ideally, the parser should have no network or external file access at all when unneeded.

### 4.3. XML Parsers Across Other Platforms

Configuration names differ by library, but the objectives remain the same:

| Control | Desired Behavior |
| --- | --- |
| DTD | Prohibit/disable for untrusted input |
| External entities | Disable general and parameter entities |
| External DTD loading | Disable |
| XInclude | Disable if unused |
| External schema/resource resolver | Allow only trusted resources, ideally no external access |
| Secure processing | Enable and combine with explicit limits |
| Document limits | Limit bytes, depth, nodes, entity expansion, and time |

For example, in .NET, a secure `XmlReaderSettings` typically sets `DtdProcessing = Prohibit`, `XmlResolver = null`, and `MaxCharactersInDocument` according to the application budget. If DTDs or schema `import`/`include` must be supported, use an allowlisted resolver and dedicated entity limits. Never copy property names from examples without verifying the exact framework version in use.

## 5. Secure Schema Validation

### 5.1. Selecting Schemas Server-Side

Never automatically load schemas from `xsi:schemaLocation` or `xsi:noNamespaceSchemaLocation` attributes sent by the client. These attributes are only location hints inside the XML instance; they are not trusted sources.

The workflow should be:

1. The endpoint determines the schema from the server-configured document type/function.
2. Schemas are packaged inside the application or retrieved from a trusted repository with version and integrity controls.
3. The schema compiler/validator is configured to forbid external DTD and external schema access.
4. If the XSD contains `include` or `import`, the resolver maps only to allowlisted schemas; never fetch URLs provided by the instance.
5. Validate XML against the selected schema; reject errors and never switch automatically to another schema.

Never allow a client to submit an XSD URL for the server to download and use as validation rules. That simultaneously introduces SSRF and lets the sender define the very structure the server intends to check.

### 5.2. XSD Import/Include and Resolvers

An XSD can use `xs:include` or `xs:import` to reference other schemas. If the compiler allows arbitrary resource loading, even a trusted root schema could lead to external resources if schema contents are altered or a source is compromised.

Apply controls both when compiling schemas and when validating instances:

- Set `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` to disallow external access where supported by the API.
- Provide a resolver mapping namespaces/system IDs to controlled local schema files if `import`/`include` is required.
- Never allow the resolver to fall back to arbitrary URLs or file paths.
- Verify schema hashes/versions when loading from an artifact store; never load schemas from requests.
- Cache compiled schemas from trusted sources to avoid repeated compilation and reduce overhead.

### 5.3. Strict Validation and Namespace Handling

An XML namespace is part of an expanded element/attribute name. Two different prefixes can represent the same namespace URI; the same local name in two different namespaces represents two distinct names. Therefore:

- Enable namespace-aware parsing.
- Verify both namespace URI and local name, not merely prefixes or displayed tag name strings.
- Define permitted namespaces in the schema and reject out-of-contract structures.
- Never ignore unexpected namespaces on fields affecting permissions, routing, or business state.

Schema validation must run on the exact document and exact schema. Avoid `lax` or `skip` wildcards on critical elements. If extension namespaces are permitted, specify exactly where extensions are allowed and ensure business code never misinterprets an extension as a privileged field.

### 5.4. Schemas Are Not Sanitizers

XSD confirms structure and data types, not that content is safe for every sink. An `xs:string` element can still contain `</script>`, URLs with dangerous schemes, SQL metacharacters, or XML-valid control characters.

After schema validation, the application still needs to:

- Check business rules and value domains.
- Check access permissions and tenant ownership for every referenced ID/resource.
- Allowlist schemes/hosts if a field contains a URL.
- Use prepared statements when inserting values into SQL.
- Use safe process APIs instead of interpolating data into shells.
- Encode appropriately for the target sink when outputting to HTML, JavaScript, URLs, JSON, or logs.

## 6. Processing Input XML as a Pipeline

A pipeline accepting untrusted XML can be structured as follows:

```text
HTTP/file/message bytes
        │
        ▼
Enforce byte, time, and content-coding limits
        │
        ▼
Check media type / encoding contract
        │
        ▼
Hardened XML parser (DTD/entity/external access disabled)
        │
        ▼
Well-formedness + namespace checks
        │
        ▼
XSD validator using trusted schema (if needed)
        │
        ▼
Input/business validation
        │
        ▼
Authentication + authorization
        │
        ▼
DTO/domain operation and persistence
```

Exact ordering may differ if the parser integrates schema validation during parsing, but security constraints must still be enforced before a document can trigger external access or consume unbounded resources.

### 6.1. Size and Complexity Limits

Set limits for:

- Total request bytes and decompressed size.
- Element nesting depth and total node count.
- Length of text nodes and attribute values.
- Number of attributes per element.
- Number of entities and total entity-expansion characters if entities are supported.
- Parse/validation time and worker memory.
- Number of concurrently processed documents.

Do not rely solely on regex to limit XML depth. XML involves namespaces, entities, comments, CDATA, processing instructions, and nested syntax; use a parser to read the structure and enforce limits. Regex does not replace an XML parser.

### 6.2. Parser Error Handling

XML parsers may return error positions, resource names, or content snippets. Client responses should use stable error codes such as `invalid_xml`, `unsupported_encoding`, or `schema_validation_failed`; never return stack traces, file paths, resolver URLs, or payload bytes.

Internal logs should include request ID, error category, parser/schema version, and error location if appropriate. Never log raw full XML if it could contain passwords, tokens, personal data, or malicious content. If samples must be kept for investigation, store them in an isolated area with clear access controls and retention limits.

## 7. Safe XML Output

When generating XML responses or file exports, use an XML serializer instead of manual string concatenation. The serializer is responsible for context-appropriate escaping:

- Inside text nodes, `&` and `<` must be escaped; the serializer handles any additional required characters.
- Inside attributes, the enclosing quote characters must be properly escaped.
- Never place untrusted data into element names, attribute names, namespace prefixes, or structural markup.
- Do not use CDATA as a general way to avoid encoding; CDATA has its own syntax and cannot contain the literal closing sequence `]]>`.
- Never concatenate raw user-supplied XML into another document unless it has been parsed, validated, and governed by an explicit fragment policy.

Conceptual example:

```ts
const xml = xmlBuilder
  .element("profile")
  .element("displayName", displayName)
  .end();

response
  .type("application/xml")
  .send(xml);
```

`xmlBuilder` is an illustrative name for an XML builder library; use a maintained library and verify serializer output. When emitting bytes, configure UTF-8 explicitly and ensure any XML declaration matches the actual bytes. Do not HTML-escape data before passing it to an XML serializer; HTML and XML have different context rules.

XML responses also require DTO allowlists, authorization, and cache policies. Never serialize entire internal objects or confidential data.

## 8. Common Implementation Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Decoding body with default charset before XML parsing | BOM/declaration may be ignored; layers interpret bytes differently | Pass the byte stream to the XML parser with a clear encoding contract |
| Believing XML declaration fixes wrong bytes | Declaration only states encoding; it does not transcode bytes | Producer emits the right encoding; consumer rejects mismatches |
| Leaving external entities enabled by default | XXE can read files or cause SSRF | Disable DTDs/external entities and external resource access |
| Only disabling external general entities | Parameter entities or external DTDs may still be processed | Disable all DTDs/external subsets when not needed |
| Blocking `DOCTYPE` strings with regex | Can miss alternative encodings/representations and leaves parser resolvers uncontrolled | Configure parser to prohibit DTDs; never rely on regex as primary defense |
| Enabling DTDs to validate all documents | Entity expansion and external resource loading can cause DoS/XXE | Prefer trusted XSDs or tightly controlled local DTD allowlists |
| Trusting client-supplied `xsi:schemaLocation` | Can fetch external schemas, causing SSRF or altering validation rules | Select schemas from server configuration and allowlisted resolvers |
| Enabling XSD validation without parser limits | Documents can still exhaust CPU/RAM or allocate excessive nodes | Limit bytes, depth, nodes, time, and concurrency |
| Checking only local name while ignoring namespace | May accept elements from an unintended namespace | Enable namespace-aware mode and check namespace URI |
| Assuming XSD makes data safe to use | Valid strings can still contain malicious URLs/scripts/SQL | Run business validation, authorization, and sink-specific output encoding |
| Building XML by string concatenation | Special characters break syntax or inject unintended markup | Use an XML serializer/builder |
| Logging raw XML | May expose sensitive data and cause log injection | Use structured logging, redaction, and content limits |

## 9. Testing Parsers, DTDs, and Schemas

Tests must exercise real XML documents and byte streams, not only post-parse objects. The test suite should cover:

- Valid UTF-8 XML with Vietnamese characters, emoji, and multibyte characters.
- XML declaration mismatching actual byte encoding; transport charset mismatching declaration.
- Invalid UTF-8 bytes, truncated sequences, with/without BOM, and characters disallowed by XML 1.0.
- Non-well-formed XML: mismatched closing tags, missing attribute quotes, duplicate attributes, and multiple root elements.
- DOCTYPE, external general entities, external parameter entities, and external DTDs.
- Nested entity expansion, high entity counts, and oversized text nodes/attributes.
- XInclude if supported by the parser; confirm it is disabled when unneeded.
- `xsi:schemaLocation` pointing to external URLs or file paths; confirm the parser does not access them.
- XSD `import`/`include` and resolvers; confirm only allowlisted resources are used.
- Different namespace prefixes with the same URI; same local name across different namespaces.
- Schema-valid document that violates business rules or references a resource the actor cannot access.
- XML output containing `&`, `<`, quotes, `]]>`, and Unicode; confirm the serializer generates well-formed documents.

For XXE/SSRF tests, use an isolated test endpoint or mock resolver to confirm zero file/network access occurs. Never target real secret files or production metadata services in tests. Inspect logs, DNS/network egress, and parser errors to detect side effects.

### 9.1. Fail-Closed Testing

If a parser does not support a feature to disable DTDs or cannot apply `ACCESS_EXTERNAL_DTD`, the application must not continue with default settings. Create startup tests confirming the parser initializes successfully with every mandatory security feature; if any feature is missing, the service must fail startup or reject XML functionality per policy.

Tests must run against the exact parser implementation and version deployed. A setting with a matching name that is ignored or unsupported provides no real protection.

## 10. Review Checklist

- [ ] XML encoding is defined by contract; producer and consumer use the same encoding, preferring UTF-8.
- [ ] XML parser receives a byte stream or explicitly decoded string; never relies on default machine charset.
- [ ] Mismatches across BOM, XML declaration, and transport metadata are handled consistently.
- [ ] Invalid byte sequences and characters disallowed by the XML version are rejected.
- [ ] DTDs are prohibited for untrusted input unless required by business logic.
- [ ] External general/parameter entities, external DTD loading, and XInclude are disabled when unused.
- [ ] External resource access is forbidden; resolvers cannot read arbitrary files or call arbitrary URLs.
- [ ] Secure processing is paired with limits on bytes, depth, nodes, entity expansion, time, memory, and concurrency.
- [ ] Schemas are selected server-side; `xsi:schemaLocation` or client-sent URLs are never trusted.
- [ ] XSD `import`/`include` uses allowlisted resolvers with no fallback to arbitrary network/file access.
- [ ] Namespace-aware parsing is enabled; validation checks both namespace URI and local name.
- [ ] Schema validation, business validation, and authorization are distinct steps.
- [ ] XML output uses a serializer; data is never concatenated directly into markup.
- [ ] Responses use an appropriate XML media type, actual UTF-8 bytes, and DTO allowlists.
- [ ] Logs exclude raw XML and unnecessary secrets; parser errors do not leak stack traces or internal paths.
- [ ] Tests cover byte encoding, malformed XML, XXE, entity expansion, schema resolution, namespaces, and output escaping.

## Conclusion

XML must be treated as untrusted data from the very first byte to the final sink. Let a standard parser decode according to a defined encoding—preferring UTF-8—and reject invalid byte sequences or malformed XML. For untrusted input, forbid DTDs and external entities unless clearly required; limit entity expansion, size, depth, execution time, and memory. When schema validation is needed, select XSDs from trusted server sources and lock resolvers to an allowlist rather than loading schemas specified by the client. Well-formedness and XSD only verify syntax and structure; the application must still run business validation, enforce authorization, and serialize/encode properly when outputting XML or passing data to HTML, URLs, JSON, SQL, shells, and logs.
