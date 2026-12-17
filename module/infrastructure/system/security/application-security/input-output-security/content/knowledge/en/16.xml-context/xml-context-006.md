# Do Not Serialize XML via String Concatenation

## Objectives

XML is a structured format. Angle brackets, ampersands, quotes, element names, attribute names, and namespaces all carry syntactic meaning to an XML parser. When an application builds XML using string concatenation, untrusted data can alter the document structure, inject extra elements or attributes, break well-formedness, or introduce content interpreted differently by downstream systems.

The safe approach is to construct an XML tree or use a dedicated XML writer/serializer. The application supplies element names, attribute names, and values through structured APIs; the library handles proper syntax escaping and serialization. Business data must still be validated against schemas and business rules before being placed into the document.

This lesson falls within the scope of controlling untrusted data entering and leaving an application. It focuses on why string concatenation must not be used to generate XML, how to use serializers, the distinction between text nodes and attribute values, handling namespaces and special content, as well as testing output XML and hardening parsers when receiving external XML.

After this lesson, learners will be able to:

1. Explain why XML string concatenation creates XML injection risks and structural bugs.
2. Distinguish XML escaping from serialization and validation.
3. Use an XML writer, DOM, or schema-driven serializer instead of string concatenation.
4. Control element names, attribute names, namespaces, and syntax-sensitive positions.
5. Properly handle text, attributes, CDATA, comments, encoding, and invalid XML characters.
6. Avoid double-escaping and never insert untrusted raw XML.
7. Test well-formedness, schemas, content, and parser behavior in XML-receiving systems.

## 1. XML Is Structure, Not Plain Text Templates

### 1.1. Parsers Distinguish Markup from Data

An XML document consists of nested elements, attributes, namespaces, text nodes, and potentially comments, processing instructions, or CDATA sections. Parsers inspect delimiters to determine what constitutes structure versus data.

Example:

    <customer id="C-1042">
      <displayName>Lan</displayName>
      <active>true</active>
    </customer>

In this document:

- `customer`, `displayName`, and `active` are element names.
- `id` is an attribute name.
- `C-1042`, `Lan`, and `true` are data values.
- Less-than signs, greater-than signs, quotes, and tag-closing delimiters form the syntax.

If an application builds the document via string concatenation, a value containing characters meaningful to the XML parser can break out of its intended position and become markup. A comment intended as a text node can be interpreted as new elements or render the document non-well-formed.

### 1.2. String Concatenation Mixes Syntax and Data

Dangerous pattern:

    // Do not build XML via string concatenation:
    const xml =
      "<customer><displayName>" +
      userDisplayName +
      "</displayName></customer>";

The application assumes `userDisplayName` contains only plain text. Yet data coming from forms, APIs, databases, or external services can contain XML delimiters, control characters, or content crafted to alter structure.

Common issues:

- A text node value can close the current element and open new elements.
- An attribute value can close quotes and inject extra attributes.
- Data can introduce nested tags, namespaces, or structures deviating from the schema.
- A single invalid character can cause the parser to reject the entire document.
- Data may be interpreted differently by a hand-rolled serializer versus the receiving system's parser.
- A minor template change can break manually written escaping logic.

Do not attempt to fix this by replacing a few characters before concatenating strings. XML has multiple contexts and specific rules; manual handling is error-prone.

### 1.3. Security and Business Consequences

XML injection can result in:

- Altering the content or structure of messages sent to other systems.
- Modifying field values, identifiers, statuses, or business attributes.
- Injecting elements or attributes outside the schema that the receiver processes unexpectedly.
- Corrupting digitally signed data or data used in authentication workflows.
- Breaking documents and causing batch processing jobs to fail.
- Creating parsing discrepancies between components using different parsers or namespace rules.
- Feeding untrusted XML content into a receiving system with an insecurely configured parser.

Impact depends on the type of XML and the privileges of the receiving system. XML may represent configuration files, integration messages, invoices, business commands, metadata, or SOAP requests. Never assess risk solely by whether the document is rendered in a browser.

## 2. Distinguishing Validation, Escaping, and Serialization

These three activities answer different questions.

| Activity | Question | Example |
|---|---|---|
| Validation | Does the data satisfy the contract and business rules? | Does the customer ID match the required format and length? |
| XML escaping | How are data characters represented within a given XML context? | An ampersand in a text node is serialized as an entity |
| XML serialization | How do we produce a structurally valid XML document? | Creating elements, attributes, namespaces, and text via an XML writer |

Escaping a string is not equivalent to serializing a document. A text-node escaping function cannot be used to construct element names, attribute names, or nested structures. Similarly, a serializer producing well-formed XML does not validate schema conformance or verify that the sender is authorized for the business action.

The workflow should be:

1. Parse input according to the source format.
2. Validate types, lengths, value ranges, and business rules.
3. Check authorization on the target object or action.
4. Build the XML structure using typed APIs.
5. Let the serializer handle escaping and encoding.
6. Validate the document against the schema if required by the contract.
7. Send or store the document with the appropriate media type and encoding.

## 3. Using an XML Writer or Serializer

### 3.1. Prefer Structured APIs

XML libraries provide APIs to create elements, attributes, and text nodes. Common examples:

- .NET: `XmlWriter`, `XDocument`, `XElement`, or `XmlSerializer`.
- Java: `XMLStreamWriter`, DOM API, JAXB, or equivalent binding libraries.
- JavaScript in DOM environments: `document.implementation.createDocument`, `createElementNS`, `createTextNode`, and `XMLSerializer`.
- Other languages: standard XML libraries or maintained platform serializers.

Choose the API suited to the task. An XML writer fits sequential streaming with controlled memory; a DOM or XML tree fits building, querying, and transforming structures; a schema-based serializer fits mapping business objects to predefined XML.

Never build a custom serializer using string concatenation or regex.

### 3.2. Example with an XML Writer

C# example using `XmlWriter`:

    var settings = new XmlWriterSettings
    {
        Encoding = new UTF8Encoding(false),
        Indent = true,
        OmitXmlDeclaration = false
    };

    using var writer = XmlWriter.Create(outputStream, settings);

    writer.WriteStartDocument();
    writer.WriteStartElement("customer");
    writer.WriteAttributeString("id", customerId);

    writer.WriteStartElement("displayName");
    writer.WriteString(userDisplayName);
    writer.WriteEndElement();

    writer.WriteStartElement("active");
    writer.WriteString(isActive ? "true" : "false");
    writer.WriteEndElement();

    writer.WriteEndElement();
    writer.WriteEndDocument();

Each call has a clear responsibility:

- `WriteStartElement` creates an element name from trusted code or an allowlisted value.
- `WriteAttributeString` creates an attribute and serializes its value for attribute context.
- `WriteString` writes data as text content rather than treating it as markup.
- `WriteEndElement` closes the structure managed by the writer.
- The writer manages escaping and document syntax according to XML rules.

Never call `WriteRaw` with untrusted data. Raw APIs bypass structural protections because they are designed for emitting already-controlled markup.

### 3.3. Example with DOM

In a JavaScript environment with XML DOM:

    const xmlDoc = document.implementation.createDocument(
      "",
      "customer",
      null
    );

    const root = xmlDoc.documentElement;
    root.setAttribute("id", customerId);

    const nameNode = xmlDoc.createElement("displayName");
    nameNode.textContent = userDisplayName;
    root.appendChild(nameNode);

    const serializer = new XMLSerializer();
    const xmlText = serializer.serializeToString(xmlDoc);

`textContent` sets data as a text node. `setAttribute` sets the attribute value via the DOM API. `XMLSerializer` converts the XML tree into an XML string. Never construct elements by assigning raw strings to `innerHTML` or similar properties.

Element and attribute names in the example are application-defined constants. If business logic must pick from a few element types, map the selection to a predefined allowlist of names.

### 3.4. Schema-Driven Serializers and Object Binding

For integration XML with a stable schema, you can use JAXB, `XmlSerializer`, or an object-to-XML mapping library. Explicitly declare:

- Which element or attribute corresponds to each field.
- Contracted namespaces and prefixes.
- Required, optional, nil fields, and default values.
- Number, date/time, boolean types, and culture-independent formatting.
- Rules for handling undeclared fields.
- Element ordering if required by the protocol or receiving system.

Do not directly serialize an entire request object if it contains internal fields or fields the client must not control. Create a DTO or view model containing only permitted output fields. Validation and authorization must still run prior to serialization.

## 4. Text Nodes and Attribute Values in XML

### 4.1. XML Text Nodes

In text nodes, ampersands and less-than signs must be encoded so the parser does not treat them as syntax. Greater-than signs may also be serialized as entities to avoid the special closing sequence of two closing square brackets followed by a greater-than sign appearing inside content. Standard serializers handle all required cases.

Example data:

    R&D < test environment >

When written via `WriteString` or a DOM text node, the serializer generates valid XML representation so the parser reads back the exact original data value. Do not replace characters manually before calling the API.

### 4.2. XML Attribute Values

Attribute values are enclosed in single or double quotes. The serializer must handle delimiter quotes, ampersands, and characters significant under XML grammar.

Example:

    <customer displayName="Lan &amp; Minh" />

This is the XML representation; after parsing, the attribute value is `Lan & Minh`. Do not pre-escape and then pass the string into `WriteAttributeString`, because the serializer will escape it again and cause double-escaping.

Always use dedicated attribute APIs. Never construct an attribute string by concatenating the name, equals sign, quotes, and value.

### 4.3. Element Names and Attribute Names

Element names and attribute names are XML syntax. An arbitrary name cannot be made safe by XML-escaping the string.

If the application must dynamically select an element or attribute name:

- Map an enum or business key to a fixed list of QNames.
- Validate namespace and local name against the schema.
- Reject names not present in the allowlist.
- Never accept raw QNames or arbitrary prefixes from requests.
- Use namespace-aware APIs such as `createElementNS` or namespace-supporting writers.

Never let user data dictate node names just because a library API accepts a string. Structure-building APIs do not substitute for controlling structural selection.

## 5. Namespaces and QNames

### 5.1. Namespaces Are Part of XML Semantics

Namespaces distinguish element and attribute names sharing the same local name across different vocabularies. A prefix is only a document-scoped alias; the namespace URI is the true namespace identifier.

Example:

    <order xmlns="urn:example:orders"
           xmlns:meta="urn:example:metadata">
      <id>O-1042</id>
      <meta:source>portal</meta:source>
    </order>

When creating XML, use namespace-aware APIs instead of concatenating prefix and local name into a string. Never take arbitrary namespace URIs or prefixes from the client. A prefix redeclared in a nested scope can cause a name to be interpreted differently than intended.

### 5.2. Do Not Concatenate Strings to Form QNames

A QName may consist of a prefix and a local name. Never construct it by concatenating user data:

    // Do not construct a QName from request input:
    const qName = userPrefix + ":" + userLocalName;

Instead, map the selection to a defined namespace URI and local name, then use a namespace-aware API. In JavaScript DOM:

    const node = xmlDoc.createElementNS(
      "urn:example:orders",
      "order"
    );

If an attribute must be created inside a namespace, use `setAttributeNS` with a controlled namespace URI and qualified name.

### 5.3. Namespaces Affect the Receiving System

A document can be well-formed yet fail to match the vocabulary expected by the receiving system. For example, the same local name `id` in a different namespace may be treated as a different field or ignored.

Therefore, verify schemas and namespaces after serialization if required by the contract. Do not merely check whether the XML string contains an expected tag name.

## 6. CDATA, Comments, and Processing Instructions

### 6.1. CDATA Is Not a Substitute for a Serializer

A CDATA section allows representing a character region where the parser does not treat ordinary markup inside as XML syntax, yet it has its own rules and cannot contain the literal CDATA closing sequence. If data contains that sequence, manually wrapping it in CDATA can break document structure.

Do not use CDATA to evade escaping. For ordinary text data, use text nodes and a serializer. If a protocol requires CDATA, use an API capable of creating CDATA nodes and handling unrepresentable sequences per specification; if no suitable API exists, split content according to the specification and test thoroughly rather than concatenating arbitrarily.

### 6.2. Comments and Processing Instructions

XML comments have syntax restrictions—for example, they cannot contain two consecutive hyphens under XML rules. Processing instructions have their own targets and delimiters. Never interpolate untrusted data into these regions via string concatenation.

Typically, user content does not belong inside comments or processing instructions. If metadata is truly needed, prefer elements or attributes defined in the schema. When comments or PIs must be used, use dedicated APIs and validate values against that node type's syntax rules.

### 6.3. Do Not Treat Raw XML as Safe Text

If a business field contains a string that looks like XML, serialize it as a text node. Never use `WriteRaw`, `innerHTML`, or insert strings into a document assuming the content is valid markup.

If business logic must accept an externally provided XML fragment, parse it with a securely configured XML parser, validate against an allowed schema or vocabulary, enforce resource limits, and import only permitted nodes into the target document. Never mix unverified fragments into a document merely because they parse cleanly.

## 7. Encoding, Valid XML Characters, and Declarations

### 7.1. Encoding Declarations Must Match Actual Bytes

An XML declaration can specify version and encoding:

    <?xml version="1.0" encoding="UTF-8"?>

If the declaration states UTF-8, emitted bytes must actually be UTF-8. Do not construct strings in one charset and write bytes in another. Use a writer configured with an explicit encoding and let the writer manage the declaration consistently.

When transmitting XML over HTTP, `Content-Type` should reflect the appropriate XML media type, typically `application/xml` or a protocol-specific media type. If a system uses `text/xml` for compatibility, agree on it explicitly in the contract. Headers and actual bytes must match.

### 7.2. Not Every Unicode Character Is Valid in XML

XML restricts permitted code points. Certain control characters are invalid even though they can appear in programming language strings. Standard serializers may reject data containing invalid characters.

Never silently strip or substitute characters if business logic requires data integrity. Define a clear policy: reject with an explicit validation error, normalize per contract, or convert to a permitted representation if specified by the protocol. Log errors appropriately without placing sensitive payloads in logs.

### 7.3. Do Not Pre-Escape Before Serializing

A common bug is replacing ampersands with entities in data and then calling a serializer. The serializer escapes the ampersand again, producing nested entities. Upon parsing, the recipient receives an entity string instead of the original value.

Keep data in its business representation. Pass raw domain values into the serializer's text or attribute APIs; let the serializer escape exactly once. Never call XML unescape to "fix" already-serialized data before passing it to another context.

## 8. XML Injection and Integrated Systems

### 8.1. XML in Messages and APIs

XML is often used between services, in SOAP, message queues, file imports/exports, or enterprise systems. A malformed or structurally altered message can break processing or change how the receiving system interprets data.

Message design should:

- Use explicit schemas or contract versions.
- Construct XML using a serializer.
- Export only permitted fields from dedicated DTOs.
- Validate types and business rules before serializing.
- Use contracted namespace URIs and element names.
- Enforce message size and structural depth limits.
- Validate received responses or messages with appropriate parsers and schemas.
- Log correlation IDs and error codes instead of entire sensitive payloads.

### 8.2. Do Not Let Data Control Message Structure

Do not let users control:

- Arbitrary element names or attribute names.
- Undefined namespace URIs or prefixes.
- Field ordering when ordering is significant in the protocol.
- Operation names or SOAP actions outside an allowlist.
- Raw XML embedded directly.
- Permission, status, or identifier fields that the server must decide.

If a message requires a dynamic operation, map an operation code to a fixed operation name and verify caller authorization for that action. Never treat an XML serializer as an authorization layer.

### 8.3. Schema Control and Versioning

XSD validation can catch non-contract structures, but it does not replace authorization or business checks. Schemas must also be managed as part of the protocol:

- Use only trusted, version-controlled schemas.
- Never fetch arbitrary schemas from client-supplied URLs.
- Explicitly define handling for unknown fields, missing fields, defaults, and extension points.
- Test compatibility between producer and consumer versions.
- Never allow a new schema to silently expand message permissions or semantics.

## 9. Protecting the XML Parser on Input

This lesson focuses on safely generating XML, yet systems producing messages often also receive XML from clients or other services. A good output serializer does not protect the parser on the input side.

### 9.1. XXE and External Entities

XML parsers can support DTDs and external entities. If a parser allows resolving entities or loading external resources, an untrusted document can cause the application to read local resources or make unexpected outbound network requests.

For untrusted XML:

- Disable DTD processing if not required by business logic.
- Disable external general entities and external parameter entities.
- Disable automatic external schema or stylesheet resolution.
- Use restricted resolvers or resolvers that reject external access.
- Never fetch schemas or DTDs from sender-specified URLs.
- Limit size, depth, node count, and parse time.
- Use updated parser versions with tested configurations.

Exact configuration names depend on the library. Never assume a default parser is safe; verify actual runtime settings.

### 9.2. Entity Expansion and Parser Exhaustion

An XML document can exhaust CPU or memory if the parser must expand entities, process overly deep structures, or allocate excessive numbers of nodes. Disabling DTDs/external entities is essential, alongside parser resource limits.

Enforce pre-parse body limits, nesting depth, element counts, text length, attribute counts, and processing timeouts. For large imports, use a streaming parser where suitable and process in quota-bounded workers. Never run parsers with broader filesystem or network privileges than necessary.

### 9.3. Parse and Validate Before Using

After the parser builds the XML tree:

1. Confirm the root element and namespace match the contract.
2. Validate against the schema if required by the protocol.
3. Check field types, counts, lengths, and values.
4. Check caller permissions on the resource and operation.
5. Map into an internal DTO containing only permitted fields.
6. Never pass raw nodes or fragments directly into commands, file paths, or HTML output.

Well-formed XML only means syntactic validity. It does not mean the data is trustworthy or valid for business logic.

## 10. Digitally Signed XML and Canonicalization

Some protocols apply XML Signature or hashes over XML. In those cases, serialization and canonicalization must strictly follow the specification. Two documents may look identical visually yet differ in bytes due to whitespace, namespace declarations, attribute order, or encoding.

Principles:

- Use a maintained XML Signature library supporting the exact protocol profile.
- Never re-serialize documents between signing and verification if doing so alters the node-set or canonical form.
- Use the exact canonicalization algorithm permitted by the protocol.
- Verify the scope of signed nodes, reference URIs, and transforms; never assume the entire document is protected.
- Verify signatures before trusting business data.
- After verification, still run schema checks, authorization, and business rules.
- Never log private keys, secrets, or entire sensitive documents.

Using string concatenation to build signed XML is especially risky because a tiny serialization difference can invalidate the signature or cause another component to verify a different node than the one consumed by the application.

## 11. Testing XML Serialization

Tests should verify the parsed document structure, not just compare an XML string byte-for-byte. Attribute order or whitespace may vary while remaining semantically equivalent; conversely, a string that looks right visually may parse into the wrong structure.

### 11.1. Test Data Suites

| Category | Test Case | Expected Result |
|---|---|---|
| Text node | Ampersands, less-than/greater-than signs, quotes | Re-parsing yields the exact original value |
| Attribute | Single/double quotes, ampersands, whitespace | Attribute value is preserved accurately |
| XML characters | Invalid control characters | Validation or serializer explicitly rejects |
| Node names | Out-of-allowlist element/attribute names | Rejected or mapped to fixed names |
| Namespaces | Disallowed prefixes or URIs | Does not produce out-of-contract structure |
| CDATA | Content containing CDATA closing sequence | Safely represented via text node or proper API |
| Comment/PI | Invalid delimiters | Rejected or handled via dedicated API |
| Encoding | UTF-8 declaration and byte output | Match; parser reads Unicode accurately |
| Schema | Missing, extra, or mistyped fields | Handled per contract, not silently accepted |
| Parser | DTD/external entities or excessive depth | Disabled or bounded per policy |

### 11.2. Round-Trip Testing

A useful test pattern:

1. Construct test data containing special characters and Unicode.
2. Build XML using the serializer.
3. Parse it back using a standard parser in the test configuration.
4. Compare text values, attributes, namespaces, and structure against the original data.
5. Verify no unexpected nodes, attributes, or namespaces exist.
6. Validate against the schema if the contract specifies an XSD.
7. Verify byte encoding and `Content-Type` of actual HTTP responses.

Round-trip tests prove your serializer and parser read back data accurately, though they do not replace independent testing against the receiving system's parser. For critical integrations, use contract tests between producer and consumer.

### 11.3. Auditing for String Concatenation and Raw XML

Review code for XML construction via:

- String concatenation or interpolation.
- `StringBuilder` appending less-than signs, greater-than signs, closing tags, and quotes.
- `WriteRaw` or equivalent APIs accepting uncontrolled content.
- XML templates marking content as raw.
- Inserting XML fragments from databases or requests without parsing and validating.
- Serializing objects containing internal or disallowed fields.

Not every `StringBuilder` is dangerous; the issue is using it to construct XML syntax from dynamic data. Using one to assemble a plain text value before passing it to a serializer still requires contract validation, though it does not replace the serializer itself.

## 12. Comprehensive Example: Exporting Order Information

Suppose an API must generate XML to send to a partner system:

    <order xmlns="urn:example:orders">
      <orderId>O-1042</orderId>
      <customerName>Lan</customerName>
      <note>Deliver during business hours</note>
    </order>

Appropriate workflow:

1. Authenticate caller and verify permission to export the order.
2. Retrieve order data from an authoritative source; never trust client-supplied status or tenant ID fields.
3. Validate order ID, customer name, and note against the business schema, including length limits.
4. Create the root element with the fixed namespace URI `urn:example:orders`.
5. Create each child element via structured XML APIs.
6. Write customer name and note through text node APIs; never concatenate strings.
7. Serialize using a writer configured for UTF-8.
8. Validate the XML against the partner's XSD if required by contract.
9. Transmit with the right `Content-Type` and charset while protecting data in transit.
10. Emit an audit event with order ID, partner ID, correlation ID, and outcome; avoid logging full payloads if sensitive data is present.

If `note` contains an ampersand or less-than sign, the serializer encodes it for XML so the receiver parses back the exact intended content. If `note` contains an invalid XML character, validation or the serializer returns a controlled error; the application does not silently strip characters and transmit altered data.

## 13. Common Mistakes

- **Concatenating strings to build elements:** data can break out of text nodes and alter structure.
- **Concatenating strings to build attributes:** quotes can terminate the value and inject attributes.
- **Manually escaping a few characters:** misses contexts, special characters, or XML rules.
- **Confusing escaping with serialization:** escaping a text value does not create a complete XML document.
- **Pre-escaping before serializing:** causes double-escaping and corrupts round-trip values.
- **Calling `WriteRaw` with untrusted data:** bypasses the writer's protective mechanisms.
- **Letting users control element/attribute names:** node names are syntax and require an allowlist.
- **Concatenating namespace prefixes:** can create unintended QNames or namespace mappings.
- **Using CDATA to avoid escaping:** CDATA has its own delimiter and does not solve every context.
- **Inserting raw XML fragments into documents:** parseability does not mean a fragment is permitted.
- **Checking only well-formedness:** a document may still violate schemas or business rules.
- **Treating the serializer as authorization:** serializers do not decide whether the caller may export data.
- **Ignoring encoding and invalid XML characters:** declarations and byte output can mismatch.
- **Failing to protect input parsers:** safe XML output does not prevent XXE or parser exhaustion on input.
- **Arbitrarily re-serializing signed XML:** canonicalization and signatures can be invalidated.

## 14. Review Checklist

Before releasing any feature that generates or exports XML, confirm:

- [ ] XML is built using an XML writer, DOM, or dedicated serializer.
- [ ] No string concatenation or interpolation is used to build XML markup.
- [ ] `WriteRaw` or raw fragments are never used for untrusted data.
- [ ] Element names, attribute names, QNames, and namespaces come from trusted code or an allowlist.
- [ ] Text and attribute values are passed through dedicated APIs.
- [ ] Data is validated against schemas and business rules prior to serialization.
- [ ] Data is not pre-escaped before serializing.
- [ ] CDATA, comments, and processing instructions are used only when necessary and via proper APIs.
- [ ] XML declaration, byte encoding, and `Content-Type` are consistent.
- [ ] Invalid XML characters are handled under an explicit policy.
- [ ] Exported XML DTOs contain only permitted fields after authorization checks.
- [ ] Namespace URIs and schema versions match the consumer contract.
- [ ] Input XML parsers disable DTDs/external entities when unused and enforce resource limits.
- [ ] XML Signatures use maintained libraries and protocol-compliant canonicalization.
- [ ] Round-trip, schema, integration, and regression tests are in place.
- [ ] Logs record only necessary metadata without secrets or unnecessary sensitive payloads.

XML must be constructed as a data structure. Use writers, DOMs, or serializers to preserve the boundary between syntax and values; use allowlists for node names and namespaces; validate data against the contract; and test documents by re-parsing them. This approach prevents XML injection, reduces integration failures, and ensures business content is transmitted accurately without relying on error-prone string concatenation.
