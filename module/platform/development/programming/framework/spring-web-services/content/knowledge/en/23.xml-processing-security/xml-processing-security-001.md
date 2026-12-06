# Trust Boundaries from Received Bytes to the Application Data Model

In **Spring Web Services (Spring-WS)**, a SOAP request can travel from an HTTP packet through an XML parser, SOAP message factory, endpoint mapping, XSD validation, JAXB unmarshalling, WS-Security, and finally become a Java object used by an application service. Each step provides **a different kind of check**; no single step automatically makes all client-supplied information trustworthy.

For example, well-formed XML does not mean XSD-compliant; XSD-compliant XML does not prove the sender is authorized to read an order; a valid XML signature does not automatically allow the signer to access every tenant; and a successfully instantiated JAXB object can still contain business-invalid data. Confusing these boundaries can lead to **XXE, XML Signature Wrapping, cross-tenant reads, logging secrets, processing duplicate messages**, or excessive resource consumption.

This lesson belongs to the **XML Processing Security** chapter, module `SPRING_WEB_SERVICES`. The focus is on designing the path **untrusted bytes → safely parsed XML → protocol-valid SOAP → XSD/WSDL contract-compliant payload → verified identity/signature → checked permissions and business invariants → accepted application data**. Examples are tied to JAXB/OXM, endpoints, SOAP clients, interceptors, SOAP Faults, WS-Security, certificates, and interoperability testing in enterprise integrations.

> **Core principle:** Treat external data as **untrusted at every boundary** until the exact property being relied upon has been verified. "Parsed", "validated", "signed", and "authorized" are **four different assertions**.

## 1. Trust Boundary Map of a SOAP Request

A typical request is processed through multiple layers, though security checks, schema validation, and unmarshalling may be arranged differently depending on Spring-WS configuration and the SOAP message factory.

```mermaid
flowchart TD
    A["Bytes from network: HTTP/TLS/MIME"] --> B["Size limits, transport authentication"]
    B --> C["XML/SOAP message factory and parser"]
    C --> D["SOAP version, Header and Body QName"]
    D --> E["XSD validation / contract checks"]
    E --> F["WS-Security verification / authenticated actor"]
    F --> G["JAXB / Source / DOM -> Java model"]
    G --> H["Authorization + business invariants"]
    H --> I["Application service / database"]
    I --> J["JAXB/serialization response + outbound policy"]
    J --> K["SOAP response or Fault"]
    C -. "XXE/entity expansion" .-> X["Do not automatically trust XML content"]
    F -. "Signature scope / identity" .-> Y["Only trust the verified portion"]
    H -. "Tenant + resource policy" .-> Z["Only use the accepted model"]
```

The diagram represents **verification gates**, not an absolute ordering. For instance, in an **encrypted** message, decryption according to policy must occur before validating the cleartext payload schema; in a **signed** message, the relationship between the node verified by WS-Security and the node actually used by the endpoint must be preserved. Do not arbitrarily transform or reorder signed nodes just to "make validation easier".

All layers must be protected together:

| Boundary | Newly Received Data | Assertion Achievable After Check | Cannot Yet Be Inferred |
| --- | --- | --- | --- |
| Transport | Bytes from client/proxy | Connection/network layer satisfies TLS and corresponding limits | Sender has permission for the tenant or operation |
| XML parser | Byte or character stream | XML is well-formed, parser does not access forbidden resources | Valid SOAP/XSD, business safety |
| SOAP processing | Envelope, Header, Body | Version, SOAP structure/header rules are applied | All client-declared headers are genuine |
| XSD validation | XML payload/schema | Data matches the structure/types of a specific XSD | Identity, access rights, or data state |
| WS-Security | Signatures, tokens, timestamps | Evidence verified according to **scope/policy** | Permission to perform arbitrary operations |
| JAXB/OXM | XML and Java binding | Java object exists per mapping | All business fields are acceptable |
| Authorization/domain | Principal, tenant, resource, Java model | Permitted to perform specific action, invariants maintained | All external side effects are automatically atomic |
| Outbound | Java response, SOAP Fault | Response serialized per contract/policy | Client definitely received the response |

**There is no shared "trusted flag" for all fields.** You may trust an authenticated `principal` and still not trust a `TenantId` value from a SOAP Header; you may trust the integrity of a signed Body segment and still need to check token expiration, permissions, or header values outside the signature scope.

## 2. Threat Model: What Can the Sender Control?

For a SOAP service exposed to partners, a caller can control the following parts unless blocked by policy:

- Bytes of the SOAP Envelope, namespace prefixes, element names, ordering, and text content.
- HTTP headers such as `SOAPAction`, `Content-Type`, `X-Tenant-ID`, `X-Forwarded-For`, correlation ID.
- SOAP Headers such as `wsa:Action`, `wsa:ReplyTo`, `wsse:Security`, `ctx:Role`, `ctx:TenantHint`.
- Injecting duplicate elements, nodes with duplicate IDs, special attributes, or spoofed namespaces.
- Size, depth, and element count of XML; extremely long string values; attachments/MTOM if permitted by the profile.
- Request frequency, replaying messages, retrying on timeout, or sending multiple identical requests concurrently.

A client **already permitted to establish a TLS connection** can still send malformed content or intentionally deceive business logic. TLS protects the transport **up to the TLS termination point**; if terminated at a reverse proxy, the proxy-to-application path is the next boundary that must be securely configured.

### Asset Groups Requiring Protection

1. **Confidentiality:** tokens/certificates, tenant data, orders, customer information, and attachments.
2. **Integrity:** signed Body, business data, tenant permissions, transaction state.
3. **Availability:** CPU, heap, connection pool, parser threads, database, and broker.
4. **Contract conformance:** QName, XSD/WSDL, SOAP version, SOAP Fault, XML Signature, and client interoperability.
5. **Auditability:** trusted identity source, managed correlation IDs, logs free from injection/spoofing.

## 3. The HTTP/TLS Byte Boundary: Do Not Start at JAXB

A typical SOAP HTTP request looks like this:

```http
POST /ws HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
X-Tenant-ID: tenant-b
X-Correlation-ID: partner-7281
```

The sender can write `X-Tenant-ID` and `X-Correlation-ID` themselves. Even if the HTTP parser reads those strings, **do not use them as an effective identity or tenant** without an independent verification policy.

Actions required **before or right at the byte-reception boundary**:

| Control | Objective |
| --- | --- |
| HTTPS/TLS and mTLS if required | Authenticate channel/peer per trust policy and protect bytes in transit |
| Request body and header size limits | Prevent oversized messages from exhausting parser resources |
| Read timeout, connection, and concurrency limits | Prevent clients from holding threads/connections indefinitely |
| MIME part count / attachment size limits | Protect SOAP with Attachments/MTOM from oversize payloads |
| Content-Type, charset, SOAP version checks | Reject unsupported media types/bindings |
| Gateway/proxy header hygiene | Strip or overwrite client-injected identity headers |
| Egress/redirect policy | Avoid sending data to unknown hosts when handling ReplyTo/callbacks |

**Do not rely on `Content-Length` as the sole limit.** Requests may use different transfer encodings, proxies may decompress payloads, or bodies may be chunked; limits should be enforced on the **actual bytes received/decompressed**, per container/gateway configuration. If compression is enabled, manage the risk of **compression bombs**: small on the wire, huge when decompressed.

### Charset and the Byte-to-Character Boundary

XML has an encoding declaration, HTTP has a charset, and parsers have rules for detecting byte order marks/encodings. Incorrect decoding by an intermediate layer can alter content, causing signatures or application data to mismatch.

- Let the **SOAP parser** handle XML bytes according to standards and the appropriate message factory; do not convert the raw body into `new String(bytes)` using the default charset and re-parse it.
- Do not "fix" input XML with regex on bytes or strings before verifying signatures.
- Enforce length limits both **before** and **after** decoding/decompression/materialization at the necessary layers.
- Avoid logging raw requests verbatim, especially when they contain secrets or oversized XML.

## 4. The Parser Boundary: Well-Formed XML Can Still Be Dangerous

An XML parser can accept valid syntax while processing **Document Type Definitions (DTD)**, entities, or external resource references. When configured insecurely, client XML can cause:

- **XXE (XML External Entity):** the parser accesses internal files or external URLs via external entities.
- **SSRF via the XML parser:** loading resources from internal hosts through DTDs, schemas, or stylesheets.
- **Entity expansion:** string amplification consuming CPU and heap.
- **Excessive XML depth/scale:** stack/memory/CPU exhaustion even without a DTD.
- **External schema/stylesheet access:** `xsi:schemaLocation` or XSLT `document()` abused to access unauthorized resources if permitted by the parser/transformer.

Example of **malicious XML for recognition and testing**, not a permitted request:

```xml
<?xml version="1.0"?>
<!DOCTYPE doc [
  <!ENTITY external SYSTEM "file:///etc/hostname">
]>
<doc:Probe xmlns:doc="https://example.com/testing/v1">
    <doc:value>&external;</doc:value>
</doc:Probe>
```

If the parser carelessly resolves external entities, it can leak system information or trigger network side effects. A properly hardened parser must **reject DTDs/external entities** unless the application has a genuine requirement for them.

**Prefer rejecting DTDs** for partner SOAP payloads if the contract does not use DTDs. Having XSD/WSDL files managed on the server classpath is not a reason to allow clients to specify arbitrary external DTD or XSD URLs.

## 5. Fail-Closed JAXP DOM Parser Example

The example below is for **XML fragments that the application explicitly parses**, not an automatic replacement for the internal parser of a SOAP message factory.

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SafeXmlReader {
    private SafeXmlReader() {}

    public static Document parseBoundedPayload(InputStream input)
            throws Exception {

        // Preconditions: transport/stream wrapper has already bounded the bytes.
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        // For untrusted input XML: disallow DTDs.
        f.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true);
        f.setFeature(
            "http://xml.org/sax/features/external-general-entities", false);
        f.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false);
        f.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false);

        // Restrict external access when supported by the JAXP provider.
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = f.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("External entities are forbidden");
        });
        return builder.parse(input);
    }
}
```

Key points not to overlook:

1. The feature URIs above are common JAXP/Xerces configurations; **support depends on the parser provider**. If a security requirement is unsupported and throws `ParserConfigurationException`/`IllegalArgumentException`, you must **fail closed** or select a supporting parser implementation; do not catch and proceed with the default parser.
2. `FEATURE_SECURE_PROCESSING` is an additional defense layer, **not a replacement** for disabling DTDs/external access and bounding resources.
3. The code assumes `input` is already **size-bounded** and the caller manages closing the stream. DOM materializes the entire XML tree, so heap usage can be several times larger than wire bytes.
4. `setExpandEntityReferences(false)` should not be treated as the sole XXE mitigation. DTDs and external entities must be disabled/rejected per policy.
5. If the system uses another XML processor provider, run **security regression tests** against the actual runtime/dependencies.
6. Do not re-parse the entire SOAP Envelope with DOM inside an endpoint if Spring-WS has already parsed the message; that wastes memory, can cause parser discrepancies, and can break WS-Security processing.

### Do Not Only Harden Parsers Inside Endpoints

If the request has already been parsed by `MessageDispatcherServlet`/`SoapMessageFactory` **before reaching the endpoint**, any parser configuration inside the endpoint method is **too late** to prevent effects occurring during the initial parse. You must verify the security properties of the **message factory, SAAJ/JAXP runtime, XML transformers, schema validators, and WS-Security library** in use. One well-hardened helper cannot protect another unguarded parser.

## 6. StAX and Transformer: XML Entry Points Are Not Limited to DOM

When handling `Source` directly, an application may use StAX or `TransformerFactory`. They also require configuration.

### StAX: Pull Parser

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import java.io.InputStream;

public final class SafeStaxFactory {
    public static XMLStreamReader create(InputStream input)
            throws XMLStreamException {

        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External XML resource forbidden");
        });

        return f.createXMLStreamReader(input);
    }
}
```

StAX `XMLStreamReader` is typically **forward-only**: an interceptor that reads to the end of the payload can leave no data for the endpoint. **Streaming does not automatically protect against XML bombs**; you still need limits on bytes, element count, depth, text size, time, and concurrency.

### Transformer: Prevent Stylesheets from Reading Files or Network

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

TransformerFactory tf = TransformerFactory.newInstance();
tf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

// Only use controlled input Sources and stylesheets.
```

As with parsers, if the provider does not support the required policy, do not ignore the error and process untrusted XML. `Transformer` can **consume** a `StreamSource`/`StAXSource`; do not blindly reuse the same source for a validator, logger, and endpoint unless the message backend supports replay.

## 7. SOAP Envelope and SOAP Header Boundaries

A valid SOAP message must conform to the SOAP version/Envelope namespace, Body structure, and Header rules of SOAP 1.1 or SOAP 1.2. SOAP 1.1 example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1"
    xmlns:ctx="https://example.com/soap/context/v1">
    <soap:Header>
        <ctx:TenantHint soap:mustUnderstand="1">tenant-b</ctx:TenantHint>
        <ctx:CorrelationId>external-7291</ctx:CorrelationId>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

**Trust boundary:** `ctx:TenantHint`, `CorrelationId`, and even `SOAPAction` are declared by the sender. They do not become trusted claims simply because they appear in the SOAP Header or carry `mustUnderstand="1"`.

| Signal | What It Actually States | What It Does Not Prove |
| --- | --- | --- |
| HTTP `SOAPAction` | Action declared by client per SOAP binding | Caller is authorized to perform the action |
| `wsa:Action` | WS-Addressing message action | Message is authenticated or delivered exactly once |
| `@PayloadRoot` / Body QName | Payload has root matching the operation | Request satisfies full schema or is permitted |
| `mustUnderstand` | Matching header must be understood/processed by target node | Header contains truthful data |
| `TenantHint` | Client suggests target tenant | Principal is permitted to access that tenant |
| `wsse:Security` present | A Security header exists in the XML | Signature/token has been verified |
| `wsa:ReplyTo` | Client suggests where to send the reply | Server is permitted to connect to that URL |

If a client provides two `TenantHint` elements with the same QName, or uses different prefixes for the same namespace, the server must enforce an explicit **cardinality and selection rule**. Never let a security interceptor read the first occurrence while the application reads the second.

### The Namespace URI Defines XML Identity

An element `<evil:GetOrderRequest>` with namespace `https://attacker.example/ns` is **not** `{https://example.com/orders/v1}GetOrderRequest`, even though the local name matches. When inspecting XML, compare the `QName` consisting of **namespace URI and local name**, not prefix or local name alone.

## 8. The XSD Boundary: Valid Structure Does Not Mean Authorized Access

A contract-first XSD for `GetOrder` can define types and ordering clearly:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.com/orders/v1"
           xmlns:ord="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderNumber">
        <xs:restriction base="xs:long">
            <xs:minInclusive value="1"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderNumber"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderNumber"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

With this XSD:

- `orderId=-2` violates `minInclusive`.
- `orderId=abc` violates type `xs:long`.
- Adding an undeclared field violates the sequence.
- A different namespace or wrong root QName is a contract error.
- `orderId=42` can be **XSD-valid** while the caller **has no permission to read** order 42.

**XSD is a contract for XML structure/semantics expressible in schema, not an authorization policy or database state check.**

### What XSD Should Constrain Early

| Constraint | Purpose | What Remains for Business Logic |
| --- | --- | --- |
| `minOccurs/maxOccurs` | Specifies whether missing/repeated elements are valid | What the field means to the caller |
| `nillable` | Distinguishes nil from absent element at XML level | Rules for accepting "no value" |
| `xs:minLength/maxLength` | Bounds text length at schema level | Byte/heap limits prior to parsing |
| `xs:pattern` / `enumeration` | Constrains value format | Policy and current state |
| `xs:positiveInteger`, numeric facets | Rejects numerically invalid values | Whether the number belongs to an authorized resource |
| `xs:sequence` | Ordering/structural framing | Does not prevent duplicates in nodes outside the validated scope |
| `targetNamespace` | Distinguishes exact QName | Sender's permission for the operation |

Note: **Schema-valid XML** depends on the **exact XSD version deployed on the server**. If the server runs an older JAXB model while the WSDL publishes a newer schema, a client can send a request matching the published contract and still fail on the server. That can be a **deployment/server contract bug**, not automatically a sender error.

## 9. Where to Place Payload Validation in Spring-WS?

Spring-WS provides `PayloadValidatingInterceptor` to validate the **SOAP Body payload** against an XSD. Typical configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrderSchemaConfiguration {

    @Bean
    public XsdSchema orderSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean
    public PayloadValidatingInterceptor orderPayloadValidator(
            XsdSchema orderSchema) {

        PayloadValidatingInterceptor interceptor =
                new PayloadValidatingInterceptor();
        interceptor.setXsdSchema(orderSchema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);
        return interceptor;
    }
}
```

**A validator bean does not automatically participate in every request.** It must be registered in the endpoint interceptor chain actually used, for example via `WsConfigurer#addInterceptors` under `@EnableWs`.

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class WsInterceptors implements WsConfigurer {
    private final PayloadValidatingInterceptor validator;

    public WsInterceptors(PayloadValidatingInterceptor validator) {
        this.validator = validator;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(validator);
    }
}
```

**Validator boundaries:**

1. `setValidateRequest(true)` does not protect the XML parser **that already parsed the request earlier**. Parser/message factory configuration must still be secured.
2. `PayloadValidatingInterceptor` focuses on the **payload**, meaning not all SOAP Headers, WS-Security headers, or MTOM attachments are validated by it.
3. `setValidateResponse(true)` helps detect when the server produces a response violating the contract; **an XSD-invalid response is a server-side issue**, not to be blamed on the client.
4. Ordering between validation and security interceptors must suit **encrypted/signed data** and the specific pipeline; there is no single default order valid for every WS-* profile.
5. With `xs:include`/`xs:import`, schemas must be loaded and resolved **from controlled resources**; never fetch arbitrary schema URLs supplied by a client.

## 10. JAXP `SchemaFactory` and External Schema Risks

Some applications perform additional XML validation outside `PayloadValidatingInterceptor`. When using JAXP directly, control the XSD source and external access:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import javax.xml.transform.stream.StreamSource;
import java.io.InputStream;

public final class SafeSchemaValidation {

    public static void validate(
            InputStream trustedSchema,
            InputStream untrustedXml) throws Exception {

        SchemaFactory sf = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);

        sf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        sf.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        sf.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        Schema schema = sf.newSchema(
                new StreamSource(trustedSchema));

        Validator validator = schema.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        validator.validate(new StreamSource(untrustedXml));
    }
}
```

This example only suits schemas that are **self-contained** or pre-resolved. With multiple XSD files using `import/include`, you need a **controlled offline catalog/resource resolver**; blocking all external schema access without providing a resolver can prevent valid imports from resolving. Do not fix that by enabling unrestricted network URL fetching.

Notes:

- `trustedSchema` and `untrustedXml` are caller-supplied streams, and the caller is responsible for closing them. Never open schemas from a request's `xsi:schemaLocation`.
- Limit XML size before validating; parsers/validators can still consume significant resources.
- A `StreamSource` may only be readable **once**. Running validation and then JAXB unmarshalling on **the same exhausted InputStream** can cause the second step to hit EOF. Use a replay-capable message backend, a bounded snapshot, or a single-pass pipeline supported by the framework.
- Supported APIs/properties depend on the JAXP provider; fail closed if required settings are unavailable.

## 11. JAXB/OXM: Converting to a Java Object Does **Not** Raise Trust Level

After the parser and endpoint adapter, a request may become a JAXB class:

```java
// Example class generated by XJC; exact shape depends on binding.
GetOrderRequest request = ...;
long orderId = request.getOrderId();
```

Even when Java code sees a `long` type, you must still ask:

- Did **XSD validation actually run** beforehand against the right version?
- Does the JAXB mapping accept extra elements outside the schema, nil, defaults, or missing values in a way the application does not intend?
- Is any field defaulted in code and later mistaken by the application for a client-supplied value?
- Does the numeric type in XSD/Java match the actual limits of the database?
- Does any component modify the object/DOM after validation or verification?
- Does the request have permission to read/write **the specific resource**?

**Successful unmarshalling does not prove "XSD-valid".** Some JAXB unmarshalling setups do not enable schema validation and can construct objects from data that violates XSD constraints. If structural validation is required before business logic, apply appropriate validation at the right stage.

### JAXB Marshaller and Validation

Spring OXM's `Jaxb2Marshaller` can be configured with a JAXB context and schema validation depending on version:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Bean
public Jaxb2Marshaller ordersMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("com.acme.orders.soap.v1");
    marshaller.setSchemas(
            new ClassPathResource("xsd/orders.xsd"));
    return marshaller;
}
```

This is a **complementary option** when the application explicitly manages OXM; it does not guarantee coverage of the entire SOAP Envelope/Header. When choosing to validate in `PayloadValidatingInterceptor`, in JAXB, or both, measure the cost of multi-pass XML reading, keep schemas consistent, and **test the one-shot Source path**.

**Do not use a JAXB object as an authorization token.** `request.getTenantId()` — if present — is still a sender-suggested value; the permitted tenant must be determined after authentication/authorization, not derived automatically from generated Java types.

## 12. WS-Security: Verify **Which Node** and **Which Identity**

A SOAP Header can contain `wsse:Security` with UsernameToken, Timestamp, BinarySecurityToken, XML Signature, or encrypted parts. **The mere presence of the Header is not proof.**

Questions that must be answered before concluding a message is verified:

1. Is the token/certificate **verified** against the appropriate truststore/issuer/audience/usage policy?
2. Does the XML signature verify using an accepted algorithm/key and current cryptographic algorithm policy?
3. **Which exact SOAP Body/Header nodes** are covered by the signature scope?
4. Is the timestamp/nonce valid and protected against replay within the defined window?
5. Does the endpoint use **the exact verified node** or a duplicate/same-named sibling element?
6. Is the principal mapped from the verified credential permitted to invoke the specific operation/resource?

A valid signature only proves the integrity/origin of **the content actually protected under policy**, not that all HTTP headers, SOAP Headers, or attachments are trustworthy.

### XML Signature Wrapping Attacks

A dangerous class of attack creates two Bodies or two functionally similar nodes:

- Node **A** is referenced and properly verified by the signature.
- Node **B** is added/modified by the attacker and lies outside the signature scope.
- Endpoint code looks up the node by local name and processes **B** instead of **A**.

Defenses:

- Use a maintained WS-Security implementation, such as the **WSS4J integration** supported by your current Spring-WS version.
- Bind ID references, node positions, and the element processed by the application to the **security verification result**.
- Reject duplicate IDs, anomalous SOAP structures, and duplicate headers/Bodies forbidden by policy.
- Do not modify or copy signed nodes between the security interceptor and the endpoint.
- Never implement signature verification by searching for a `<ds:Signature>` string or checking a client-sent `signed` flag.
- Test wrapping with duplicate Body/Headers, spoofed QNames/namespaces, and multiple references.

If a profile requires signing `wsa:Action`, `TenantHint`, or attachments, verify that **they are included in the protected scope**. Signing only the SOAP Body does not protect a SOAP Header outside the reference list.

## 13. Authenticated Identity Differs from Business Operation Permission

After checking TLS/tokens/WS-Security, the server can identify a `VerifiedActor`, such as a partner service account. Yet an authenticated partner can still request a tenant or order they do not own.

```mermaid
flowchart TD
    A["Credential from transport or WS-Security"] --> B{"Verification valid?"}
    B -->|"No"| C["Reject authentication"]
    B -->|"Yes"| D["VerifiedPrincipal"]
    D --> E["Requested tenant/order/operation from payload/header"]
    E --> F{"Authorized on specific resource?"}
    F -->|"No"| G["Access denied / SOAP Fault per contract"]
    F -->|"Yes"| H["Check business invariants"]
    H --> I{"Business rules valid?"}
    I -->|"No"| J["Business Fault"]
    I -->|"Yes"| K["Execute application service"]
```

Examples:

| Value | Source | What Can It Be Used For? |
| --- | --- | --- |
| `ctx:TenantHint=tenant-b` | Client-sent SOAP Header | Select **suggested** tenant, then verify permission |
| `@PayloadRoot` | Body request QName | Route to endpoint/operation, **not** grant permission |
| `SOAPAction=CancelOrder` | Client-sent HTTP header | Routing metadata, not a role |
| `principal=partner-A` | Verified token/certificate | Basis for authenticating the actor |
| `authorization.canRead(partner-A, tenant-b, order-42)` | Internal policy/ACL | Allow or deny specific access |

Never overwrite authorities from `ctx:Role=ADMIN`. If a client uses an acting-on-behalf-of/delegation mechanism, there must be **server-verified delegation proof and policy**, not just a string.

## 14. Endpoint Example: From JAXB Model to Checked Business Command

A Spring-WS `GetOrder` example must verify identity, tenant, and order before reading data:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class OrdersEndpoint {
    private static final String NS =
            "https://example.com/orders/v1";

    private final VerifiedActorProvider actors;
    private final OrderAuthorization authorization;
    private final OrderQueries queries;

    public OrdersEndpoint(
            VerifiedActorProvider actors,
            OrderAuthorization authorization,
            OrderQueries queries) {
        this.actors = actors;
        this.authorization = authorization;
        this.queries = queries;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        // 1. Do not take the actor from a self-declared SOAP Header.
        VerifiedActor actor = actors.requireAuthenticated();

        // 2. JAXB only represents input data; it grants no permissions.
        long requestedOrderId = request.getOrderId();
        if (requestedOrderId < 1L) {
            throw new InvalidOrderRequestException();
        }

        // 3. Policy uses the verified actor and actual resource.
        if (!authorization.mayRead(actor, requestedOrderId)) {
            throw new OrderAccessDeniedException();
        }

        // 4. Database query must also enforce the permission boundary.
        OrderView view = queries.findVisibleOrder(
                actor, requestedOrderId);

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(view.orderId());
        response.setStatus(view.status());
        return response;
    }
}
```

This is an **architectural example**, not a standalone compilable project: `VerifiedActorProvider`, `OrderAuthorization`, `OrderQueries`, `OrderView`, and the exceptions are application-defined types. `GetOrderRequest`/`GetOrderResponse` are assumed to be generated from the example XSD with `OrderNumber` mapped to `long`; if actual JAXB bindings yield `BigInteger` or `JAXBElement`, perform range-checked conversion and proper unwrapping.

Critical boundaries:

1. `actors.requireAuthenticated()` must obtain identity from a **security context populated by a trusted server mechanism**. If the security context is populated from a raw `X-User` header from a public client, this pattern is **unsafe**.
2. `authorization.mayRead` must check current entitlement/ownership. `queries.findVisibleOrder` should enforce scope safely directly within the query or use a mechanism to prevent **TOCTOU**, rather than checking permission once and then querying globally by an unconstrained ID.
3. XSD validation must run **before business logic**, yet the endpoint still checks critical invariants when needed; never treat XSD as a permission control mechanism.
4. On failure, translate exceptions to SOAP Faults per policy; never leak stack traces or order details belonging to another tenant.
5. For state-changing operations, separate idempotency/transaction and concurrency checks are also required.

**Do not turn an "instantiated Java object" into a "trusted business object".** Separate generated inbound DTOs from domain commands/value objects that are constructed **only after** passing authentication, authorization, and business validation.

## 15. Separating Request DTO, Validated Command, and Domain Model

In a larger application, you can explicitly separate three data representations:

```text
GetOrderRequest (JAXB/XJC, untrusted request DTO)
    -> validate structural contract
    -> VerifiedActor from security infrastructure
    -> authorize (actor, operation, orderId)
    -> ReadOrderCommand(actorId, authorizedScope, orderId)
    -> application service
    -> OrderView (domain read model)
    -> GetOrderResponse (JAXB/XJC, outbound contract)
```

`ReadOrderCommand` should be a type **constructed by the server from verified values**, preventing callers from deserializing directly into privileged domain entities. This also prevents **mass assignment**: never map an untrusted object with arbitrary fields into an entity containing `role`, `isAdmin`, `tenantOwner`, or internal state fields.

Illustrative immutable class example:

```java
public record ReadOrderCommand(
        String verifiedActorId,
        String authorizedTenantId,
        long orderId) {

    public ReadOrderCommand {
        if (verifiedActorId == null || verifiedActorId.isBlank()
                || authorizedTenantId == null
                || authorizedTenantId.isBlank()
                || orderId < 1L) {
            throw new IllegalArgumentException(
                    "Invalid authorized order query");
        }
    }
}
```

The code only enforces certain **structural** invariants. `authorizedTenantId` must originate from a **trusted authorization step**, not merely by renaming `requestTenantId` to `authorizedTenantId`. To protect this boundary in the codebase, restrict construction of sensitive command types, place policy-checking factories/services in the proper module, and write unit tests for provenance.

## 16. Unprotected SOAP Headers and Data: Avoiding "Confused Deputy"

A SOAP server can become a **confused deputy** if it uses its own network privileges or credentials to execute an action specified by an insufficiently trusted client, for example:

- Reading `ctx:TargetTenant` and using a service credential to read that tenant's data.
- Taking `wsa:ReplyTo` as a callback URL without an allowlist, causing SSRF.
- Reading `ctx:Role=ADMIN` and calling a backend with admin credentials.
- Trusting `X-Forwarded-User` when the gateway fails to strip client-supplied identity headers.
- Accepting a client-supplied `xsi:schemaLocation` or XSLT URL while the parser has internal network access.

**General mitigation:** Distinguish *what the caller is requesting*, *what technical privileges the server holds*, and *whether policy permits exercising those technical privileges on the caller's behalf*. The server's database/network privileges are not permissions granted to the request.

### Preventing SSRF from WS-Addressing `ReplyTo`

If a service supports asynchronous replies, prefer mapping **authenticated principal/partner → pre-registered callback endpoint**. When dynamic URIs are allowed, enforce controls on scheme/hostname/port/DNS/redirects/egress, blocking loopback/link-local/private networks per policy, and validate the **destination after resolution and across redirects**. Never send credentials or sensitive SOAP Bodies in outbound requests to unapproved hosts.

## 17. Streaming, Caching, and "One Payload, Multiple Readers"

In Spring-WS, a SOAP Body may be exposed as a `Source`. Re-readability depends on the backend:

| Source Type | Characteristics | Watch Out For |
| --- | --- | --- |
| `StreamSource` | Wraps a forward-only `InputStream` or `Reader` | Reading once can exhaust the stream |
| `StAXSource` | Wraps an `XMLStreamReader` with a cursor | Does not automatically reset to start |
| `SAXSource` | Based on callbacks/input source | Replay depends on source and parser |
| `DOMSource` | Materialized XML tree | Traversable repeatedly, but increases memory/cost |
| Caching SOAP message backend | Can supply a fresh source for replay | Capability/configuration depends on version/implementation |

**Incorrect example:**

```java
// Pseudocode: do not use with a one-shot Source.
Source body = messageContext.getRequest().getPayloadSource();
transformer.transform(body, logBuffer);  // Consumed the source.
return true; // Downstream endpoint may fail to read the Body again.
```

If a logging interceptor reads the Body before WS-Security, the validator, or the endpoint, a valid message can break when downstream hits EOF. For signed payloads, improper re-serialization/re-parsing can also break node/ID alignment or canonicalization.

**Safe approach:**

1. Log **filtered metadata** rather than the full Body/Header.
2. If repeated reads are needed, verify that the actual message factory supports caching/replay in your version, with heap/byte limits.
3. If materialization is unavoidable, do it **once** and pass the controlled representation via the proper API without reusing an exhausted stream.
4. Test both one-shot `Source` and DOM/caching backends; do not unit test solely with `StringSource`.
5. For MTOM/XOP, binary attachments have **their own lifecycle/streams**; caching the Body does not automatically make attachments replayable.

Replay caching **does not make XML safe** and increases memory footprint; it must be combined with XML bomb protections and concurrency limits.

## 18. SOAP with Attachments/MTOM: Binary Bytes Have Their Own Boundaries

A SOAP request can use MTOM/XOP to attach files. The XML Body may contain `xop:Include` referencing a MIME multipart section whose binary size is many times larger than the XML text.

Required controls:

- Limit **total request size**, individual MIME parts, and part counts; do not limit only the SOAP Body XML.
- Validate MIME type/extension by **content and policy** if downstream processes the file.
- Do not blindly trust client-declared `Content-ID` or `Content-Type`; guard against duplicate/ambiguous references.
- Manage `DataHandler`/attachment streams, temporary resources, disk usage, and lifecycle; do not read twice if the backend does not support it.
- If the application feeds the file into another XML/PDF/zip/image processor, apply **a dedicated security policy for that processor**.
- Only trust WS-Security signatures on the Body/Header/attachment parts **actually included in the verified signature scope**.
- Do not log raw attachments or retain unbounded copies.

**XSD validation of the SOAP Body does not prove binary attachment content is safe.** An XML payload with a valid `xop:Include` is not sufficient to conclude the attachment is safe to store, open, execute, or forward.

## 19. Outbound Boundary: Responses Must Also Be Contract-Compliant and Safe

After the application service returns a domain result, the system typically marshals a JAXB response. Outbound data may originate from a database or another system and still needs checks before entering the SOAP response.

Examples:

- Strings containing special characters must be properly **escaped by the XML serializer**, never concatenated into raw XML strings.
- Data belonging to another tenant must never be inadvertently attached to the response, even if marshalling succeeds.
- The JAXB model and response XSD must match: namespace, element order, required fields, numeric types.
- If the profile requires signing/encrypting responses, outbound WS-Security must run using the right key/certificate/policy.
- SOAP Faults must not leak exception classes, stack traces, SQL, tokens, or sensitive resource names.

`setValidateResponse(true)` on `PayloadValidatingInterceptor` can catch XSD-invalid response XML, but **does not automatically check for data leakage or business correctness**. A schema-valid response can still contain another user's data.

Never use string concatenation to build SOAP XML from untrusted data. Prefer JAXB, a StAX XML writer, or an XML serializer with safe APIs; check XML output before signing/sending as appropriate.

## 20. SOAP Faults: Classifying Errors at the Right Boundary

Not every failure comes from an endpoint, and not every failure can produce a SOAP Envelope.

| Detection Point | Example | Error Handling Direction |
| --- | --- | --- |
| Transport/gateway | TLS fail, HTTP 413, dropped connection | May only produce HTTP/transport error, **no SOAP Fault** |
| XML parser | Malformed XML, rejected DTD | Protocol/parser failure; if a Fault can be returned, use appropriate response |
| SOAP processing | Wrong SOAP version, unhandled `mustUnderstand` | `VersionMismatch`/`MustUnderstand` per SOAP version |
| XSD validation | Missing `orderId`, wrong data type | Request error typically maps to `Client/Sender` |
| WS-Security | Invalid signature/token/timestamp | Security Fault/transport response per profile, without leaking secrets |
| Authentication | Principal unverified | Authentication rejection, possibly before endpoint |
| Authorization | User not allowed to read order/tenant | Access-denied Fault per contract/policy |
| Business rule | Resource not in permitted state | Business Fault with stable code/detail |
| JAXB outbound | Server fails to build XSD-valid response | Server error/`Server/Receiver` if a Fault can be returned |
| Server dependency | Database/downstream error | Server/Receiver or business error depending on stage and contract |

SOAP 1.1 uses `Client/Server`, SOAP 1.2 uses `Sender/Receiver`; `MustUnderstand` and `VersionMismatch` carry specific protocol semantics. Published business Faults should define **an XSD detail element and `wsdl:fault`** under WSDL 1.1 if clients need automated handling. Do not require clients to parse `faultstring`/`Reason` text to infer errors.

### Do Not Confuse Client Request Errors with Server Bugs

An `UnmarshalException` might result from invalid client XML, **or from server JAXB classes generated from an older XSD** while the request matches the new WSDL. Inspect the request QName, published schema, generated bindings, and root cause. Mapping every `RuntimeException` to `Client` masks server bugs and frustrates partners.

## 21. Securing Logs, Traces, and Correlation IDs

A SOAP request may carry a sender-declared `ctx:CorrelationId` or `wsa:MessageID`. These help correlate logs, **not serve as trusted authentication tokens or unique business transaction IDs**.

Logging models should separate:

```text
internalTraceId    = server-generated and controlled
externalMessageId  = value from WS-Addressing (untrusted until policy checks)
authenticatedActor = verified principal from trusted security mechanism
authorizedTenant   = scope that passed authorization
requestQName       = {https://example.com/orders/v1}GetOrderRequest
decision           = REJECTED / ACCEPTED / FAULT
reasonCategory     = XML_PARSER / CONTRACT / SECURITY / AUTHZ / BUSINESS
```

Logging policy:

1. Do not log full SOAP Envelopes in production by default.
2. **Never log WS-Security UsernameToken/passwords, private keys, bearer tokens, secrets, sensitive certificate material**, or attachments.
3. Normalize/bound external correlation IDs, stripping control characters/newlines to prevent log injection.
4. Do not take tenant/user from a SOAP Header as an "authenticated" metric label.
5. Limit metric cardinality; never use raw orderIds, tokens, or XML strings as labels.
6. Restrict log access according to approved permissions, retention, and masking.
7. Provide internal correlation for troubleshooting without returning stack traces to clients.

## 22. Testing Architecture: Proving Every Gate Is Safe

Testing the XML data path should span multiple levels:

| Level | Tool/Method | What to Verify |
| --- | --- | --- |
| Unit parser | JAXP/StAX/SAX with controlled XML fixtures | DTD, XXE, external access, limits, namespaces |
| Unit validator | `SchemaFactory`/XSD fixtures | Valid/invalid types, structure, XSD imports, schema version |
| Spring-WS endpoint | `MockWebServiceClient` | QName mapping, interceptors, JAXB, Faults, permissions |
| Spring-WS client | `MockWebServiceServer` | Outbound payload, SOAPAction, response/Fault unmarshalling |
| Security integration | WS-Security/WSS4J with test certificates | Signatures, scope, trust, timestamp/replay, wrapping |
| HTTP integration | `MessageDispatcherServlet` + real gateway/TLS | Body limits, proxy headers, Content-Type, streaming |
| MTOM integration | Multipart + attachment fixtures | Limits/lifecycle, MIME, signature scope |
| Authorization/data | Database + test users/tenants | Cross-tenant isolation, authorized data retrieval |
| Resilience | Timeout/retry/fault injection | No duplicate business effects when response is lost |

**Passing mock tests is not enough to prove the first parser in the HTTP stack is safe.** For example, `MockWebServiceClient` can construct SOAP messages in memory, bypassing certain byte-reception/HTTP decoding steps. Add integration tests with **the actual message factory and runtime**.

### Also Assert That "Business Logic Did Not Run"

For inputs rejected due to parser, schema, security, or authorization checks, tests must assert that **application services/repositories were not invoked in violation of policy**. Observing a SOAP Fault alone does not prove the server avoided side effects before throwing.

## 23. Matrix of 36 XML Trust Boundary Test Cases

| ID | Input / Scenario | Required Proof |
| --- | --- | --- |
| X01 | SOAP 1.1 Envelope and XSD-valid payload | Endpoint processes for valid principal/tenant |
| X02 | XML missing a closing tag | Parser rejects; application service not called |
| X03 | XML containing DTD/external entity pointing to file | Parser blocks before file access |
| X04 | XML containing external DTD pointing to internal HTTP | No outbound XML resource request made |
| X05 | Massive entity expansion | Blocked by DTD policy/resource limits |
| X06 | Deeply nested / high element-count XML | Rejected within CPU/heap bounds |
| X07 | Body exceeds request size limit | Rejected at transport/gateway without full parse |
| X08 | Compressed HTTP expanding to huge decompressed size | Post-decompression limit triggers |
| X09 | SOAP Body with wrong Envelope namespace | Not routed as a valid SOAP request |
| X10 | SOAP 1.2 sent to SOAP 1.1-only endpoint | Proper version mismatch/protocol handling |
| X11 | Body root has same local name but spoofed namespace | `@PayloadRoot` does not match wrong endpoint |
| X12 | XSD requires positive number but receives `-2` | Payload validation rejects |
| X13 | XSD missing required element | Validation rejects before business logic |
| X14 | XSD with `xs:import` requiring offline schema | Resolver uses only permitted resources |
| X15 | XML containing unknown `xsi:schemaLocation` URL | Does not download client-specified schema |
| X16 | Spoofed SOAP Header `TenantHint` | Authorization does not trust client-declared tenant |
| X17 | SOAP Header contains two conflicting `TenantHint` elements | Ambiguity rejected, neither first nor last blindly picked |
| X18 | `SOAPAction` set to privileged operation | Does not bypass operation/resource policy |
| X19 | `mustUnderstand` on header targeted at node that does not understand it | Fault per SOAP version/rules |
| X20 | `wsse:Security` present but signature invalid | Not treated as authenticated |
| X21 | Valid signature covers Body only, tenant Header tampered | Header not elevated to signed trust level |
| X22 | XML Signature Wrapping with signed node and fake node | Endpoint processes only verified node or rejects |
| X23 | Expired or untrusted token/certificate | Authentication rejects |
| X24 | Valid token but principal lacks order permission | Authorization rejects before unauthorized query |
| X25 | Client supplies loopback `wsa:ReplyTo` | No outbound callback to internal address |
| X26 | Interceptor reads `StreamSource` before JAXB | Test detects one-shot consumption and pipeline is fixed |
| X27 | Parser/caching under large payloads and concurrency | Heap/GC/latency remain within bounds |
| X28 | MTOM attachment exceeds limit | Oversized attachment not stored/fully processed |
| X29 | Spoofed MTOM attachment type | Does not trust client-declared MIME type alone |
| X30 | JAXB unmarshal succeeds but domain rule fails | Business validation still rejects |
| X31 | Response JAXB missing XSD-required field | Response validation catches server contract error |
| X32 | SOAP Fault containing stack trace/token | Security test rejects sensitive data exposure |
| X33 | Correlation ID containing newlines/log control chars | Normalized/rejected, no log injection |
| X34 | Gateway forwards client-spoofed `X-Authenticated-User` | Proxy strips/overwrites, server does not trust |
| X35 | HTTP timeout after server commits state-changing operation | Idempotency/reconciliation prevents duplicate side effects |
| X36 | Java and .NET clients consuming published WSDL/policy | QName, Fault, security, and parser interoperate |

Cases **X03–X08, X20–X22, X25, X28–X29, and X34** should run in an isolated environment using dummy filesystems/networks/credentials, without sensitive production paths or secrets. Security tests must verify **no dangerous side effect occurred**, not merely that an exception was thrown.

## 24. Diagnostics: When "Valid" Input Is Still Dangerous

| Symptom | Suspected Boundary | Investigation Direction |
| --- | --- | --- |
| SOAP with DTD triggers outbound request | XML parser/message factory | Check DTD/external entity settings of the **first parser** |
| XML parses but violates schema | XSD validation not running | Verify interceptor/Marshaller schema registration |
| Schema-valid request leaks another tenant's order | Authentication/authorization | Check principal, tenant scope, DB query |
| Signed SOAP Header present but endpoint reads different node | WS-Security Signature Wrapping | Inspect signed references and application-read node |
| Identical SOAP Header read differently by two layers | Duplicate/QName/role/caching | Reject ambiguity, verify source/roles |
| Endpoint parser secured yet XXE still occurs | Parsing happens before endpoint | Harden `SaajSoapMessageFactory`/JAXP backend in use |
| Large XML causes heap spike | DOM/cache/concurrency | Size limits, pooling, controlled streaming |
| One attachment scanned while another is not | MTOM/MIME handling | Part count, Content-ID, ownership, scanning policy |
| SOAP Fault exposes exception class | Fault mapping/logging | Fix resolver and response details |
| Valid signature yet unauthorized client action | Authorization | Separate signer identity from operation permission |
| Spoofed `X-Forwarded-For`/`X-User` alters permissions | Reverse proxy/header trust | Block identity spoofing at gateway |
| Client times out while server still writes data | Transport vs business commit | Check idempotency key and DB state |

### Ordered Investigation Workflow

1. Identify the **byte entry point** and TLS termination/gateway; did the request reach the SOAP parser?
2. Identify the **actual SOAP message factory and JAXP provider** performing the first XML parse.
3. Check SOAP version, Envelope/Body QNames, and `mustUnderstand`/role headers.
4. Verify the **XSD version** active on the server and the WSDL actually downloadable by clients.
5. Verify WS-Security **on the exact node/header used by the endpoint**, not just a "signature OK" log line.
6. Check the principal and permissions against the **actual tenant/operation/resource**.
7. Separate the JAXB request DTO from the business command; verify invariants before database/upstream calls.
8. Inspect outbound Faults/responses for masking and absence of data leaks.
9. Reproduce with a test **right at the failing boundary**, and add corresponding transport/parser/security regression tests.

## 25. Exercise: XSD-Valid SOAP Request That Bypasses Authorization

**Scenario:** Service `GetOrder` uses `@RequestPayload GetOrderRequest` with the XSD from Section 8 and a SOAP Header `ctx:TenantHint`. The system has `PayloadValidatingInterceptor` and TLS. In the current code:

```java
// Anti-pattern: client-supplied tenant is treated as effective authorization.
String tenant = readTenantHintFromSoapHeader(messageContext);
return ordersRepository.findByTenantAndId(
        tenant, request.getOrderId());
```

An account belonging to tenant A sends `TenantHint=tenant-b` and an `orderId` belonging to B. The XML is XSD-valid, TLS is valid, and the endpoint returns B's data. The development team claims "we already validated the request before entering the endpoint" is enough.

**Task:** Identify at least five misunderstood boundaries, write the fix, and define test cases.

**Solution approach:**

1. **TLS** secures the channel but does not grant tenant permissions based on headers.
2. **XSD validation** checks the structure of `GetOrderRequest`, not whether `TenantHint` belongs to the actor.
3. **SOAP Headers** are self-declared client data; `mustUnderstand` adds no trustworthiness.
4. **JAXB objects** only hold deserialized data, not a security principal.
5. **`@PayloadRoot`/SOAPAction** only assist routing, not authorization.
6. A **verified principal** from security infrastructure is required; if using WS-Security, verify token/signature/timestamp and appropriate signed scope.
7. Enforce `principal–tenant–operation–orderId` at the authorization layer, combined with a **query constrained to permitted tenants**.
8. Use `TenantHint` only as a selector within the set of already-authorized tenants, never as the source of permissions.
9. Return an access-denied Fault with contract-compliant code/detail without revealing whether the order exists if policy requires confidentiality.
10. Add tests running the same request under different principals, spoofed tokens, duplicate headers, signed Body with unsigned tenant header, and tests asserting the repository **never reads out-of-scope data**.

**Acceptance criteria:** Structurally valid requests from unauthorized actors are rejected; the domain service executes only when schema, identity, permissions, and business invariants are all satisfied.

## 26. Implementation Checklist for XML Boundary Security in Spring-WS

1. **Set byte boundaries at HTTP/TLS/gateway**, limiting size, concurrency, timeouts, and decompression before parsing.
2. **Identify the first XML parser**, rather than hardening only parsers invoked manually in endpoints.
3. **Reject DTDs/external entities** for untrusted XML when not legitimately required; use fail-closed JAXP/StAX/Transformer policies.
4. **Bound XML depth, node/text sizes, and time/heap**, without treating `FEATURE_SECURE_PROCESSING` as a complete shield.
5. **Never load schemas dynamically from clients**; control XSD imports/includes with resolvers/catalogs and released resources.
6. **Verify SOAP Envelope namespace/version, Body QName, and header rules** per SOAP 1.1/1.2.
7. **Do not use SOAPAction, `wsa:Action`, or `mustUnderstand` for authorization**.
8. **Validate XSD against the active contract** and confirm the interceptor is registered/applied.
9. **Remember validation scope:** SOAP Body payload validation does not automatically cover every SOAP Header, MTOM attachment, or domain invariant.
10. **JAXB unmarshalling does not verify permissions or XSD**; perform structural validation and post-mapping checks.
11. **Use maintained and properly configured WS-Security**, verifying tokens/trust/algorithms/signed nodes.
12. **Defend against XML Signature Wrapping and duplicate IDs/nodes**, ensuring the endpoint processes the exact verified data.
13. **Separate the authenticated principal from tenant hints**, checking operation/resource permissions and database query predicates.
14. **Do not map raw DTOs directly into sensitive entities**; construct domain commands after verification.
15. **Do not let clients specify arbitrary outbound callback/schema URLs**, preventing SSRF and credential forwarding.
16. **Do not consume one-shot Sources in logging interceptors**; control caching/replay/memory and signed XML integrity.
17. **Protect attachments and binary streams separately**, checking limits/MIME/scanning/security scope.
18. **Validate outbound responses and generate safe SOAP Faults**, keeping business error info aligned with WSDL/XSD.
19. **Keep logs minimal and filtered**, excluding tokens, signature material, private data, and arbitrary raw XML.
20. **Distinguish transport errors, parser errors, contract faults, security faults, and business faults** in metrics.
21. **Test parsers, endpoints, security, HTTP, MTOM, and client interoperability**, including asserting zero side effects on rejection.
22. **Re-verify when upgrading Spring-WS/JAXP/JAXB/WSS4J**, as providers, SOAP factories, and interceptor ordering may change.
23. **For operations with side effects, add idempotency/reconciliation**, because valid XML and response timeouts do not guarantee once-only execution.

**Conclusion:** From inbound HTTP bytes to Java objects in Spring-WS lies **a chain of trust boundaries**, not a single "parsed means safe" step. The XML parser must block dangerous features and bound resources; the SOAP layer must properly enforce Envelope/Header/QName rules; XSD/JAXB must enforce structural contracts; WS-Security must verify credentials and **the exact signed XML region**; and the application must enforce tenant/resource permissions and business invariants. Only when these layers work together, with tests at **the right stages** and sensitive data kept out of logs/Faults, is a contract-first SOAP service secure and ready for resilient enterprise integration.
