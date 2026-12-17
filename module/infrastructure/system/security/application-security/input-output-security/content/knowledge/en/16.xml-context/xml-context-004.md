# Namespaces and Canonicalization in XML Data

Within the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` module, XML is a structured data format with its own interpretation rules. Secure XML handling requires distinguishing two concepts: **namespaces** establish the identity of element and attribute names; **canonicalization (C14N)** converts an XML node-set into a standard serialized form according to a specific algorithm. Both mechanisms are critical in validation, data comparison, digital signing, and signature verification.

An XML document can use multiple prefixes for the same namespace, declare a default namespace, or redeclare a prefix in a child scope. If an application compares tag names merely as strings or ignores the namespace URI, it may mistakenly accept an element with the same local name from a different namespace. If a system signs XML but canonicalizes the wrong node-set or uses the wrong algorithm, the signer and verifier may compute digests over different data. These bugs can lead to misprocessed data, schema check bypasses, signature wrapping, or business decisions executed on unsigned nodes.

This lesson focuses on reading XML names by namespace URI and local name, canonicalizing XML for the right purpose, configuring parsers securely, and protecting XML Signature flows. Canonicalization is not sanitization, does not replace validation, and does not by itself make XML trustworthy.

## 1. Namespaces Establish XML Name Identity

Namespaces allow XML to combine different vocabularies without confusing names that share the same spelling. A namespaced element name is identified by its **expanded name**, consisting of a namespace URI and a local name. A prefix is merely an alias declared within document scope.

Example:

```xml
<inv:Invoice xmlns:inv="urn:example:billing:v1">
  <inv:InvoiceNumber>INV-1007</inv:InvoiceNumber>
</inv:Invoice>
```

The root element has the expanded name:

- Namespace URI: `urn:example:billing:v1`
- Local name: `Invoice`
- Prefix in the document: `inv`

The prefix `inv` is not the business identity of the element. Another document can use the prefix `bill` and still represent the exact same expanded name:

```xml
<bill:Invoice xmlns:bill="urn:example:billing:v1">
  <bill:InvoiceNumber>INV-1007</bill:InvoiceNumber>
</bill:Invoice>
```

The two documents above use different prefixes, but the corresponding elements share the same namespace URI and local name. Applications should compare expanded names rather than requiring a fixed prefix, unless a specific protocol imposes lexical constraints.

Conversely, two elements with the same local name but different namespace URIs are two distinct names:

```xml
<a:Invoice xmlns:a="urn:example:billing:v1"/>
<b:Invoice xmlns:b="urn:attacker:unexpected"/>
```

Both have the local name `Invoice`, yet only the element in namespace `urn:example:billing:v1` belongs to the supported billing contract. Comparing only the local name can cause the application to accept an element outside the expected vocabulary.

## 2. Prefixes, Default Namespaces, and Unprefixed Attributes

A namespace declaration scopes over the element where it is declared and its descendants, unless redeclared. A prefix can be rebound within a nested scope. A default namespace applies to unprefixed element names, but **does not automatically apply to unprefixed attributes**.

Example:

```xml
<Invoice xmlns="urn:example:billing:v1"
         xmlns:meta="urn:example:metadata">
  <InvoiceNumber>INV-1007</InvoiceNumber>
  <meta:source>partner-api</meta:source>
  <Invoice id="record-7" meta:reviewed="true"/>
</Invoice>
```

In this example:

| Name in XML | Expanded Name |
|---|---|
| `Invoice` | `{urn:example:billing:v1}Invoice` |
| `InvoiceNumber` | `{urn:example:billing:v1}InvoiceNumber` |
| `meta:source` | `{urn:example:metadata}source` |
| `id` | `{}id` — unnamespaced attribute |
| `meta:reviewed` | `{urn:example:metadata}reviewed` |

The default namespace applies only to unprefixed element names. The `id` attribute does not automatically belong to `urn:example:billing:v1`; to place it in that namespace, the document must use a declared prefix. This is a common pitfall when code assumes every unprefixed name belongs to the default namespace.

A prefix can be redeclared inside a document:

```xml
<root xmlns:x="urn:example:one">
  <x:item>one</x:item>
  <section xmlns:x="urn:example:two">
    <x:item>two</x:item>
  </section>
</root>
```

Both `x:item` elements have the same prefix and local name, yet different namespace URIs because the binding changes by scope. Never cache prefix mappings globally or infer a namespace solely from a prefix name.

Rules to remember:

- A prefix is a local alias; never use a prefix as a security identity.
- Namespace URI and local name together identify an element or attribute name.
- Default namespaces apply to unprefixed elements, not to unprefixed attributes.
- Prefixes can be redeclared within a subtree.
- A namespace URI is an identifier defined by the XML contract; it does not need to be fetched—and should not be fetched—as a URL.
- Do not lowercase, strip trailing slashes from, or URL-normalize namespace URIs unless the vocabulary specification explicitly defines that transformation.

## 3. A Namespace URI Is an Identifier, Not a URL to Fetch

Namespace names often look like URLs, but the value primarily acts as an identifier. An XML parser does not need network access to resolve a namespace. Two URIs that differ as strings are not implicitly the same namespace just because they point to similar content or redirect to the same server.

For example, the following namespaces must be treated as distinct identifiers unless the vocabulary specifies otherwise:

- `https://schemas.example.test/order`
- `https://schemas.example.test/order/`
- `http://schemas.example.test/order`
- `urn:example:order`

Do not automatically normalize schemes, hosts, case, percent-encoding, or trailing slashes to "find" equivalent namespaces. Compare the exact namespace URI published in the schema/contract. If a product supports multiple namespace versions, explicitly enumerate accepted URIs and version-conversion rules.

Never dereference a namespace URI to decide whether to trust a document. Fetching a resource from a URI does not authenticate the origin of the XML and can introduce SSRF or unintended network access risks. Namespace resolution is the mapping of prefixes to namespace names within the document; it is distinct from loading external entities or schemas.

## 4. Parsing XML in Namespace-Aware Mode

Parsers must be configured in namespace-aware mode to provide accurate expanded names. If a parser does not handle namespaces properly, downstream code may end up splitting `prefix:localName` strings manually, which easily breaks with prefix rebinding, default namespaces, or nested namespace declarations.

After parsing, validate element names by namespace URI and local name. Example logic:

```text
expectedNamespace = "urn:example:billing:v1"
expectedLocalName = "Invoice"

root = parsedDocument.documentElement

accept only if:
    root.namespaceURI == expectedNamespace
    AND root.localName == expectedLocalName
```

Do not accept the root merely because `nodeName` equals `inv:Invoice`, since the prefix can change. Also do not accept merely because `localName` equals `Invoice`, because an attacker can supply an element with the same name in an unexpected namespace.

For critical fields, specify the full permitted expanded name. For example, `InvoiceNumber` must reside in the billing namespace; `source` is only accepted in the metadata namespace if allowed by the schema. Reject duplicate fields or unexpected structures per the contract; do not allow different layers to select the first or last matching element inconsistently.

## 5. XPath and Namespace Mapping

XPath resolves namespaces through the XPath expression's prefix mapping. Prefixes used in XPath do not need to match prefixes in the XML document. The application declares prefixes in the XPath context to point to the expected namespace URIs.

Example document using a default namespace:

```xml
<Invoice xmlns="urn:example:billing:v1">
  <InvoiceNumber>INV-1007</InvoiceNumber>
</Invoice>
```

The XPath expression `//Invoice` typically fails to select that element in XPath 1.0 because an unprefixed `Invoice` in XPath denotes an unnamespaced name. Register a prefix for the namespace URI and use it in the expression:

```text
XPath namespace mapping:
  b -> urn:example:billing:v1

XPath:
  /b:Invoice/b:InvoiceNumber
```

The prefix `b` in XPath is an application-defined alias and need not match the prefix in the XML source. What matters is the exact URI mapping.

Do not use expressions such as `//*[local-name()='Invoice']` as a general validation strategy. It ignores the namespace URI and can match elements outside the expected vocabulary. If a business requirement genuinely needs to search by local name across multiple namespaces, explicitly constrain the set of supported namespaces and verify each match before use.

If an XPath expression incorporates user-supplied components, never concatenate input directly into the XPath source string. Use the XPath engine's variable-binding API for values; node/namespace names and expression structure should remain under application control. Namespace checks do not substitute for XPath injection controls.

## 6. Namespaces in XML Schema and API Contracts

XML Schema defines vocabularies, namespaces, data types, and permitted structures. When validating XML, use a trusted schema managed by the application. Never automatically fetch schema locations or external resources directed by an untrusted document.

Points to control:

- Enable namespace-aware parsing and validate against the exact schema version.
- Use only schemas packaged with the application or retrieved from trusted configuration sources.
- Disable external schema access and external DTD resolution if not required by business logic.
- Define a strict policy for `xsi:schemaLocation`; never implicitly fetch URLs suggested by the document.
- Limit document size, node count, depth, and validation time.
- Handle `minOccurs`, `maxOccurs`, `choice`, `sequence`, and data types strictly according to the schema.
- Reject unsupported namespaces or versions instead of guessing the structure.

Schema validation confirms that the document conforms to declared structure and types. It does not prove that the sender is authorized to perform the operation, that text content is safe for HTML output, or that the document lacks resource-exhausting payloads. Authorization, output encoding, and resource limits remain separate control layers.

## 7. What Is XML Canonicalization (C14N)?

XML Canonicalization, commonly abbreviated C14N, is the process of converting an XML node-set into a standard serialized representation according to a specified algorithm. A common purpose is allowing two parties to compute a digest or signature over the same representation even if the source XML has minor syntactic differences.

Lexical variations that canonicalization may normalize according to the algorithm include:

- Line-ending conventions.
- Attribute ordering within start tags.
- Empty-element representation (self-closing tags converted to start/end tag pairs).
- CDATA sections represented as plain text.
- Character references and entity references resolved according to parsed content.
- Namespace declarations and attributes sorted per C14N rules.
- Output encoded in UTF-8 according to canonical XML rules.
- XML declarations and document type declarations omitted from standard canonical form.
- Retaining or stripping comments depending on whether the C14N variant is "with comments" or "without comments."

For example, the two snippets below can represent the same XML content:

```xml
<item b="2" a="1"></item>
```

```xml
<item a="1" b="2"/>
```

Applying the same canonicalization algorithm to the corresponding node-sets can produce identical serialized output, since attribute order and empty-element syntax are normalized. However, never infer that any two documents that "look equivalent" produce the same canonical bytes.

C14N operates on a parsed XML structure, not via raw string replacement. Never write a custom canonicalizer by sorting attributes or stripping whitespace with regex.

## 8. Canonicalization Is Not Semantic Normalization

C14N normalizes certain XML representational differences, but it does not infer business meaning and does not turn every application-equivalent document into the exact same string.

Important limitations:

- Child element order is preserved; elements are not reordered to suit application logic.
- Whitespace inside text content can be significant and is not arbitrarily removed.
- Namespace prefixes are typically preserved per the node-set/algorithm; two documents using different prefixes do not automatically canonicalize to identical bytes.
- Namespace URIs are not URL-normalized to produce a new identifier.
- C14N does not validate schemas, ownership, signatures, or business rules.
- C14N does not sanitize markup, remove dangerous elements, or prevent XXE.
- C14N does not protect data when inserted into HTML, JavaScript, SQL, shells, or logs.

For example, the following content contains spaces between words:

```xml
<message>Hello   team</message>
```

If an application arbitrarily collapses multiple spaces into one before signing or verifying, the canonical bytes and/or business meaning can change. Never pretty-print, trim text nodes, or re-serialize with a different library between signing and verification.

Keep these operations distinct:

| Operation | Goal | Replaces C14N? |
|---|---|---|
| XML parsing | Convert bytes into an XML tree and resolve namespaces | No |
| Schema validation | Verify structure/types against XSD | No |
| Unicode normalization | Normalize certain Unicode representations per field policy | No |
| XML C14N | Serialize a node-set according to a standard algorithm | Cannot be replaced by the steps above |
| Sanitization | Remove/preserve a subset of content per a security policy | No |
| Output encoding | Preserve data semantics in HTML/URL/JSON sinks | No |

## 9. Inclusive and Exclusive Canonicalization

Multiple XML canonicalization algorithms exist, identified by algorithm URIs in XML Signature and XML security standards. Two common families are Inclusive C14N and Exclusive C14N.

**Inclusive canonicalization** considers the broader namespace context of a node-set according to algorithm rules. When signing only a subtree, namespace declarations on ancestor elements can affect canonical output because context outside the subtree may be pulled in.

**Exclusive canonicalization** is designed to canonicalize a subtree with less dependency on unused surrounding namespace context. It includes only namespaces deemed necessary under "visibly utilized" rules and may use `InclusiveNamespaces PrefixList` to specify prefixes that must be preserved in certain cases.

Algorithm selection depends on the protocol and signature profile. Never switch between inclusive and exclusive arbitrarily just to "make verification pass." Both signer and verifier must use the exact algorithm, node-set, and transforms declared and permitted by the contract.

Pay special attention when a subtree is moved or signed within a different namespace context. A prefix might appear inside a QName-valued text or attribute value per an application vocabulary; if the algorithm omits the required namespace binding from the canonical form, moving the subtree can alter how the recipient interprets it. When data contains QName-valued content, understand the schema and canonicalization profile rather than assuming parsers only care about prefixes on element names.

## 10. XML Signature: Canonicalization Tied to Signed Data

XML Signature uses canonicalization to produce deterministic bytes for digesting and signing. A typical flow includes:

1. Identify the nodes or resources referenced by `Reference`.
2. Apply declared and permitted transforms.
3. Canonicalize the node-set using the specified algorithm if required by the transforms.
4. Compute the digest over the canonical bytes.
5. Canonicalize `SignedInfo` using the `CanonicalizationMethod` algorithm.
6. Verify `SignatureValue` using a key/certificate and algorithm accepted by policy.
7. Confirm the application consumes the exact node that was verified and that it represents the expected business object.

Never verify a signature by taking a raw XML string, sorting attributes manually, and hashing. Use a maintained XML Signature library, configure an allowlist of permitted algorithms and transforms, and validate reference targets against the exact profile.

A valid signature only proves that the signed data matches the key and verification procedure used. It does not by itself prove that the signer has business approval authority, that the document is fresh, that data is not replayed, or that the node consumed by the application is the signed node.

## 11. Preventing XML Signature Wrapping

XML Signature Wrapping (XSW) occurs when an application verifies a signed node but subsequently reads and processes a different node because the XML structure was rearranged or nested in a misleading way. The signature may be valid for the portion verified by the library, while business logic picks another element with the same name/local name or similar ID.

Key controls:

- Explicitly define which node is expected to be signed and which node business logic will consume.
- After verification, retrieve the exact node object verified by the library and pass that very node to business logic.
- Enforce uniqueness of IDs and reference targets; reject documents with duplicate IDs or ambiguous references.
- Never locate business elements by grabbing "the first element with local name `Invoice`" across the entire document.
- Verify expanded name, structural position, and parent/child relationships against the schema.
- Allow only reference URIs, transforms, and canonicalization algorithms defined in the configured profile.
- Never let the document select an untrusted schema or verification key.
- Validate timestamps, nonces, audience, issuer, and anti-replay checks per protocol when signatures protect authentication messages.

Example of a logic flaw:

```text
1. XML contains a signed Invoice inside a SignedData element.
2. XML also contains another Invoice in the default location searched by the application.
3. The library verifies the signature on the Invoice inside SignedData.
4. The application uses XPath/local-name and grabs the other Invoice.
5. The signature is valid, yet the processed business data is not the signed data.
```

The fix is not merely checking that signature verification succeeded. You must bind the verification result to the exact node and structural position used by business logic.

## 12. Configuring the XML Parser Securely Before Canonicalization

Canonicalization runs only after XML has been parsed. If the parser allows unnecessary DTDs or external entities, a document can trigger XXE, local file/network access, or resource exhaustion before C14N ever executes.

For XML from untrusted sources:

- Disable DTD processing if the application does not need DTDs.
- Disable external general entities and external parameter entities.
- Disable XInclude if unused.
- Configure resolvers to prevent unintended external resource loading.
- Block external schema/DTD access; perform schema validation using preconfigured trusted schemas.
- Limit input bytes, depth, node count, attribute count, text length, and parse time.
- Keep parsers and XML security libraries updated.
- Enable namespace-aware processing.
- Reject malformed XML and invalid encodings instead of silently fixing data.

Java example illustrating strict DOM parser configuration (verify that features/properties are supported by the specific runtime and fail closed if mandatory protection settings cannot be applied):

```java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true
);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities",
    false
);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities",
    false
);

factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

DocumentBuilder builder = factory.newDocumentBuilder();
builder.setEntityResolver((publicId, systemId) -> {
    throw new SAXException("External entities are not allowed");
});
```

This snippet is an example configuration, not a drop-in wrapper suitable for every JAXP implementation. Confirm that features/properties are supported at runtime; if the parser cannot enforce mandatory policy, do not fall back to parsing with a weaker configuration. Size and depth limits must be enforced at the appropriate reading/parsing layer, because secure processing does not automatically supply every required quota.

## 13. Canonicalization in Signing and Verification Pipelines

A secure XML signature pipeline must remain consistent end to end:

```mermaid
flowchart TD
    A[Receive XML bytes] --> B[Enforce byte limits and parse securely]
    B --> C[Validate namespaces and schema]
    C --> D[Select node per contract and verify unique IDs]
    D --> E[XML Signature library applies transforms and C14N]
    E --> F[Verify digest and SignatureValue]
    F --> G{Signature valid and node correct?}
    G -->|No| H[Reject]
    G -->|Yes| I[Authorization, freshness, and replay checks]
    I --> J[Business logic uses exact verified node]
    J --> K[Serialize or encode output per sink]
```

The critical point is that namespace/schema validation, signature verification, and business processing must operate on the exact same structure. If an application parses the document twice with different parsers/settings, or canonicalizes one node-set while processing another node, interpretation discrepancies can arise.

Do not serialize a document back to a string and re-parse it to "clean" it prior to verification unless the profile explicitly specifies that step. Serializing and re-parsing can alter namespace context, whitespace, ID typing, or node identity. Maintain a single consistent data model and rely on the XML security library for transforms.

## 14. XML Output and Entity Escaping

When generating XML output from untrusted data, use an XML serializer or DOM API instead of string concatenation. The serializer handles escaping appropriate to text node or attribute positions and preserves XML structure.

DOM-style example:

```java
Element message = document.createElementNS(
    "urn:example:billing:v1",
    "b:Message"
);
message.appendChild(document.createTextNode(untrustedText));
root.appendChild(message);
```

`untrustedText` is added as a text node. The serializer escapes characters necessary in XML text. Do not manually HTML-encode XML content; HTML entity rules and XML entity rules are not identical. An XML serializer also does not make content safe if later embedded into HTML, JavaScript, or URLs; the final sink still requires appropriate output handling.

If XML is built with a string builder, input can break out of text nodes, attributes, or document structure. Never use regex to replace `&`, `<`, and `>` across all contexts. Attributes must be serialized using attribute APIs; text must be added as text nodes. For structured data, construct a DOM/object model and serialize it.

## 15. Canonicalization, Signatures, and Encoding Do Not Replace Validation

These controls serve distinct purposes and must work together:

| Control | Role | Does Not Solve |
|---|---|---|
| Namespace validation | Identifies the right vocabulary via namespace URI + local name | Sender authorization or business validity |
| XML Schema validation | Checks structure and types against a trusted schema | XXE if parser still permits external entities; authorization |
| Secure XML parsing | Restricts DTD/XXE and parser resource abuse | Business correctness or signature validity |
| XML C14N | Produces canonical bytes per algorithm | Sanitization, schema validation, or output encoding |
| XML Signature | Verifies integrity and signing source via key | Approval authority, freshness, replay, or correct node selection |
| Domain validation | Validates business rules and value domains | Safe serialization into HTML/SQL/shell |
| Output serialization/encoding | Keeps data in its data role within XML/HTML/JSON contexts | Authorization and business validity |

Never mark a document as "safe" simply because C14N succeeded or a signature verified. Always validate namespaces, schemas, permissions, state, and resource limits before performing impactful operations.

## 16. End-to-End Example: Receiving a Signed XML Invoice

Suppose an API receives XML invoices from a partner. The document has root `Invoice` in the billing namespace, containing an invoice ID, total amount, and an XML signature.

**At the network/API boundary:** enforce request byte limits, timeouts, and `Content-Type`. Read bytes using the supported charset; reject invalid encodings or non-XML formats per the contract.

**At the XML parser:** use a namespace-aware parser, disable DTDs/external entities and XInclude if unused, block external schema access, and enforce depth/node/text limits. Never fetch partner-supplied `schemaLocation` URLs.

**At the namespace/schema boundary:** verify the root expanded name matches the billing namespace and supported version. Validate with a trusted XSD; check required fields, currency type, amount, and signature structure. Do not use local-name-only XPath.

**At the signature boundary:** use a maintained XML Signature library; allow only canonicalization/transform/algorithm URIs from the partner profile. Verify reference targets, ID uniqueness, and the signed node. After verification, retain and pass the exact verified node forward.

**At the authorization/domain boundary:** verify the partner is permitted to submit invoices for the target tenant/account; check that the invoice ID has not already been processed, the total amount is within limits, the currency is supported, and workflow state permits acceptance. A valid signature does not automatically grant approval authority.

**At persistence:** store parsed domain fields and required audit metadata. Do not treat the canonical XML string as the sole business record; retain the original document per archival/evidence policy if needed.

**At the output boundary:** if returning the invoice as XML, serialize with an XML library; if rendering in HTML, use text APIs/template auto-escaping; when logging, use structured logging and avoid writing full sensitive documents.

## 17. Testing Namespaces and Canonicalization

Tests should cover valid, ambiguous, and lexically distinct cases:

- Same namespace URI and local name with different prefixes; the application must handle them equivalently per contract.
- Same local name with different namespace URIs; the application must reject unsupported namespaces.
- Default namespace on elements alongside unprefixed attributes; confirm attributes do not inherit the default namespace.
- Prefix rebinding inside subtrees; confirm expanded names reflect the scoped declarations.
- Namespace URIs differing in case, scheme, or trailing slash; accept only published identifiers.
- XPath using dedicated prefix mappings; verify independence from prefixes in the source XML.
- Document with `xsi:schemaLocation` pointing to an external source; verify the parser/validator does not fetch outside policy.
- DTD, external entities, XInclude, and entity expansion; confirm rejection or safe policy handling.
- Same node-set canonicalized with the exact algorithm; compare bytes/digests against library/standard test vectors.
- C14N with/without comments, inclusive/exclusive modes, and namespace contexts; confirm the algorithm matches the profile.
- Whitespace in text nodes, child element order, CDATA, and empty elements; confirm no arbitrary trimming or reordering occurs.
- Duplicate XML Signature reference IDs, unexpected references, disallowed transforms, and signature wrapping; confirm verification and business logic operate on the same node.
- XML output containing `&`, `<`, `>`, and quotes; confirm the serializer produces valid text/attribute representations.

For XML Signature, use test vectors from standards/libraries and run integration tests with the production parser, canonicalization algorithm, transforms, and profile. Do not inspect XML strings visually alone. Whenever upgrading the parser or signature library, re-run regression suites for namespaces, canonical bytes, ID resolution, and signature wrapping.

## 18. Common Design Mistakes

- Comparing `nodeName` or fixed prefixes instead of namespace URI and local name.
- Comparing only `localName` while ignoring namespace URI.
- Assuming the default namespace applies to unprefixed attributes.
- Assuming prefixes are globally unique or cannot be redeclared inside a subtree.
- URL-normalizing namespace URIs or attempting to fetch a namespace URI to determine vocabulary.
- Using XPath `local-name()` as a shortcut to ignore all namespaces.
- Hand-rolling C14N with string replacement, attribute sorting, or whitespace stripping.
- Believing C14N sanitizes XML, removes XXE, or validates schemas.
- Using the wrong inclusive/exclusive canonicalization mode or switching algorithms arbitrarily when verification fails.
- Pretty-printing, trimming text, or serializing/re-parsing between signing and verification.
- Verifying a signature on one node while business logic reads another node.
- Allowing duplicate IDs or unrestricted reference URIs/transforms.
- Enabling DTDs/external entities/schema retrieval for untrusted XML.
- Treating a valid signature as sole proof of authorization and business state validity.
- Concatenating strings to build XML output or embedding XML directly into HTML without sink handling.

## 19. Design Checklist

- [ ] Parser runs in namespace-aware mode using a maintained parser library.
- [ ] Element and attribute names are checked using namespace URI + local name.
- [ ] Default namespaces and unprefixed attributes are handled properly.
- [ ] Prefix rebinding and QName-valued content are interpreted within namespace context.
- [ ] Namespace URIs are matched exactly per contract; never URL-normalized or dereferenced.
- [ ] XPath uses application-declared namespace mappings and variable binding for dynamic values.
- [ ] Schemas come from trusted sources; external schemas are never fetched from input hints.
- [ ] DTDs, external entities, XInclude, and external access are disabled when unused.
- [ ] Limits are enforced on bytes, depth, node count, text size, and parse/validation time.
- [ ] C14N uses a library with the exact algorithm URI/profile; never hand-rolled.
- [ ] Differences between inclusive/exclusive C14N, comments, and namespace context are understood for the signed node-set.
- [ ] XML Signature checks reference/ID uniqueness, and business logic uses the exact verified node.
- [ ] Signature verification is paired with authorization, freshness, and replay checks.
- [ ] XML output is produced with DOM/serializers; HTML/JSON/log outputs are handled per target sink.
- [ ] Regression and integration tests cover namespaces, C14N, XXE, XSW, and XML Signature.

Namespaces and canonicalization are two foundational mechanisms that solve different problems. Namespaces identify exact names within an XML vocabulary; C14N produces a standard byte representation for a node-set under a chosen algorithm. Parse XML safely, check expanded names, use trusted schemas and namespace mappings, and apply C14N through a library matching your profile when signing or verifying. Always bind the verified node to the processed node and continue enforcing authorization, freshness, domain rules, and output handling at downstream boundaries.
