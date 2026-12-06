# Sending a Source, Receiving a Result, and Handling XML Without a JAXB Model

## 1. Why doesn't a Spring-WS client have to use JAXB?

When integrating with SOAP systems using **Spring Web Services (Spring-WS)**, the standard approach is generating Java classes from XSD/WSDL, configuring `Jaxb2Marshaller`, and calling `WebServiceTemplate.marshalSendAndReceive(...)`. That works well when contracts are stable, types are cleanly modeled, and the application wants strongly typed Java objects.

However, there are scenarios where **direct XML handling** is preferable:

- The application acts as a gateway/adapter forwarding payloads per an existing contract.
- A system only needs to extract a few fields from a SOAP response without generating an entire JAXB class tree.
- A partner supports multiple XSD versions and the client needs exact control over QNames, namespaces, and element order.
- Part of the XML uses `xs:any`, `xs:anyType`, or extensibility elements that are awkward to model as Java objects.
- A service requires JAXP `DOM`, `StAX`, `SAX`, or `Transformer` manipulation instead of JAXB/OXM.

Spring-WS supports this via `WebServiceTemplate` through two primary approaches:

- **`sendSourceAndReceiveToResult(...)`**: takes a `Source` as the SOAP request payload and writes the SOAP response payload into a `Result`.
- **`sendSourceAndReceive(...)`**: sends a `Source` and uses a `SourceExtractor<T>` to turn the response XML into a client-chosen value.

**Skipping JAXB does not mean skipping the contract.** XSD/WSDL, SOAP Envelope/Header/Fault, bindings, SOAPAction, validation, XML security, WS-Security, TLS/certificates, and interoperability testing must still be enforced.

This lesson belongs to the **Spring-WS Client** chapter in the **SPRING_WEB_SERVICES** module, building on contract-first SOAP design, endpoints, JAXB, interceptors, SOAP Faults, and XML security.

### Objectives

After this lesson, you will be able to:

1. Distinguish JAXP `Source`/`Result` from `WebServiceMessage`, SOAP Envelopes, and JAXB models.
2. Select the right `WebServiceTemplate.sendSourceAndReceiveToResult(...)` overload and understand its `boolean` return value.
3. Use `StreamSource`/`StreamResult` to run a SOAP call without a marshaller/unmarshaller.
4. Safely build payloads with `DOMSource` and read responses with `DOMResult` while verifying QNames.
5. Use `SourceExtractor<T>` to decode XML while the connection remains open.
6. Add SOAPAction and SOAP Headers via callbacks without embedding an Envelope inside `Source`.
7. Handle Faults, timeouts, invalid XML, and WS-Security independently.
8. Write contract, mock client, security, and interoperability tests for enterprise integration.

## 2. Where `Source`/`Result` fit in the Spring-WS client pipeline

Abbreviated processing flow:

```mermaid
flowchart LR
    A[Application client] --> B[DOM / XML Source]
    B --> C[WebServiceTemplate]
    C --> D[SOAP message factory]
    D --> E[Client interceptors / security]
    E --> F[HTTPS transport]
    F --> G[SOAP server]
    G --> H[SOAP response]
    H --> I[Fault handling]
    I --> J[Source -> Result / SourceExtractor]
    J --> K[XML adapter / domain result]
```

`WebServiceTemplate` still orchestrates SOAP: creating the message, invoking callbacks, running client interceptors, sending/receiving over transport, detecting SOAP Faults, and passing the **XML payload** to `Result` or `SourceExtractor`. It does not need a `Marshaller`/`Unmarshaller` bean for these `Source`/`Result` methods.

A typical call proceeds as follows:

1. Build a `Source` containing the **business root element** per the XSD.
2. Call a template overload, optionally passing a URI and request callback.
3. Spring-WS creates a SOAP message and copies the XML from `Source` into the **SOAP Body**.
4. The callback may set SOAPAction or add SOAP Headers.
5. Client interceptors, transport, and security policies are applied as configured.
6. On a normal response, the framework wraps the SOAP Body payload as a `Source` and writes it to `Result` or passes it to the extractor.
7. On a Fault or transport error, the template follows its error-handling branch rather than treating the Fault as a normal business response.

Exact internal ordering depends on the framework/stack version, yet the invariant **“payload XML ≠ full SOAP Envelope”** is crucial when using this API.

## 3. `Source` and `Result` are JAXP interfaces, not JAXB

`Source` and `Result` belong to **Java API for XML Processing (JAXP)**:

```java
import javax.xml.transform.Source;
import javax.xml.transform.Result;
```

This remains in the `javax.xml.transform` package in modern Java. Do not change it to `jakarta.xml.transform` when upgrading Spring/Jakarta: JAXP lives in the JDK and is separate from JAXB's `jakarta.xml.bind`.

| Type | Package | Role | Characteristics |
| --- | --- | --- | --- |
| `StreamSource` | `javax.xml.transform.stream` | XML source from `Reader`, `InputStream`, or system URI | Concise, common for strings/streams |
| `DOMSource` | `javax.xml.transform.dom` | XML source from a DOM `Node` | Easy namespace control and tree construction |
| `SAXSource` | `javax.xml.transform.sax` | XML source via SAX parser/`InputSource` | Can reduce DOM memory overhead; requires parser config |
| `StAXSource` | `javax.xml.transform.stax` | XML source from a StAX reader | Useful for event-stream reading |
| `StreamResult` | `javax.xml.transform.stream` | Writes XML to `Writer`, `OutputStream`, or target | Handy for sanitized logs, XML strings, files |
| `DOMResult` | `javax.xml.transform.dom` | Writes XML into a DOM tree | Element/attribute lookup by QName |
| `SAXResult` | `javax.xml.transform.sax` | Streams output into SAX handlers | Useful for event-based pipelines |
| `StAXResult` | `javax.xml.transform.stax` | Writes XML via a StAX writer | Requires managing writer/stream and encoding |

Not every combination pairs smoothly with every message factory or `Transformer` provider. Start with `StreamSource/StreamResult` or `DOMSource/DOMResult`, and adopt StAX only when performance measurements justify it and compatibility is verified.

### 3.1. `Source` and `Result` are typically single-use

A `StreamSource` wrapping a `StringReader` or `InputStream` tracks a **read position** and must not be shared across concurrent calls or retries. Create a fresh `Source` per request. Likewise, `DOMResult` or `StreamResult` should be a fresh instance per response.

A properly configured `WebServiceTemplate` can be safely shared across requests, but never reuse non-thread-safe readers, writers, or transformers across calls.

## 4. Distinguishing SOAP Envelope and payload `Source`

Suppose the application invokes `GetShipmentStatus`, whose XSD contract uses namespace `urn:example:shipment:v1`.

**Payload `Source` to send:**

```xml
<sh:GetShipmentStatusRequest
    xmlns:sh="urn:example:shipment:v1">
  <sh:shipmentId>SHP-2026-1042</sh:shipmentId>
</sh:GetShipmentStatusRequest>
```

**Actual SOAP request on the wire** might be:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:sh="urn:example:shipment:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <sh:GetShipmentStatusRequest>
      <sh:shipmentId>SHP-2026-1042</sh:shipmentId>
    </sh:GetShipmentStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

These two snippets differ because `WebServiceTemplate` and the SOAP message factory own creating `Envelope`/`Header`/`Body`.

If you pass an entire `<soapenv:Envelope>...</soapenv:Envelope>` into the `Source` of `sendSourceAndReceiveToResult`, the framework can nest that Envelope **inside another SOAP Body**, producing a contract-invalid payload. Never use the payload Source API to carry a full Envelope.

### 4.1. QName matters more than prefix

The elements:

```xml
<a:GetShipmentStatusRequest xmlns:a="urn:example:shipment:v1"/>
```

and

```xml
<x:GetShipmentStatusRequest xmlns:x="urn:example:shipment:v1"/>
```

share the exact same QName: `{urn:example:shipment:v1}GetShipmentStatusRequest`.

Changing a prefix does not change the contract version. Conversely, keeping the same localPart under a different namespace can cause a Spring-WS server to fail `@PayloadRoot` routing.

## 5. Contract-first: XSD and WSDL for the example

Even when the client skips JAXB, you still extract QNames, SOAPAction, output shapes, and Faults from the contract.

### 5.1. Minimal XSD

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:sh="urn:example:shipment:v1"
    targetNamespace="urn:example:shipment:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="ShipmentIdType">
    <xs:restriction base="xs:token">
      <xs:minLength value="1"/>
      <xs:maxLength value="40"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="GetShipmentStatusRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="shipmentId"
                    type="sh:ShipmentIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetShipmentStatusResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="shipmentId"
                    type="sh:ShipmentIdType"/>
        <xs:element name="status" type="xs:string"/>
        <xs:element name="updatedAt"
                    type="xs:dateTime"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Both global elements have well-defined QNames. `updatedAt` is optional, and `xs:dateTime` does not inherently require a timezone in XSD 1.0; partners need explicit time rules when the application compares or persists absolute instants.

### 5.2. SOAP response payload

```xml
<sh:GetShipmentStatusResponse
    xmlns:sh="urn:example:shipment:v1">
  <sh:shipmentId>SHP-2026-1042</sh:shipmentId>
  <sh:status>IN_TRANSIT</sh:status>
  <sh:updatedAt>2026-11-27T02:00:00Z</sh:updatedAt>
</sh:GetShipmentStatusResponse>
```

This is the XML that `StreamResult` receives on a normal reply. It does **not** include `Envelope`, `Header`, HTTP status, SOAP Faults, or certificate/TLS metadata.

### 5.3. WSDL sections to verify

In document/literal WSDL 1.1:

```xml
<wsdl:message name="GetShipmentStatusInput">
  <wsdl:part name="parameters"
             element="tns:GetShipmentStatusRequest"/>
</wsdl:message>

<wsdl:message name="GetShipmentStatusOutput">
  <wsdl:part name="parameters"
             element="tns:GetShipmentStatusResponse"/>
</wsdl:message>

<wsdl:portType name="ShipmentPortType">
  <wsdl:operation name="GetShipmentStatus">
    <wsdl:input message="tns:GetShipmentStatusInput"/>
    <wsdl:output message="tns:GetShipmentStatusOutput"/>
  </wsdl:operation>
</wsdl:portType>

<soap:operation
    soapAction="urn:example:shipment:v1/GetShipmentStatus"/>
```

This is an **illustrative snippet**, assuming namespaces `wsdl`, `soap`, and `tns` are declared in the enclosing WSDL. A full WSDL also includes `wsdl:definitions`, `types` importing the XSD, bindings, service addresses, and faults/policies if required.

Never guess SOAPAction by appending a Java method name if the partner WSDL specifies a different action.

## 6. `WebServiceTemplate` and `Source`/`Result` overloads

`WebServiceTemplate` offers four key `sendSourceAndReceiveToResult` overloads:

```java
boolean sendSourceAndReceiveToResult(
        Source requestPayload,
        Result responseResult);

boolean sendSourceAndReceiveToResult(
        String uri,
        Source requestPayload,
        Result responseResult);

boolean sendSourceAndReceiveToResult(
        Source requestPayload,
        WebServiceMessageCallback requestCallback,
        Result responseResult);

boolean sendSourceAndReceiveToResult(
        String uri,
        Source requestPayload,
        WebServiceMessageCallback requestCallback,
        Result responseResult);
```

These signatures document the framework API, not methods you declare yourself.

**Parameter semantics:**

- `requestPayload`: XML document/fragment representing the **SOAP Body payload**.
- `responseResult`: target where Spring-WS writes the **response payload** on a normal SOAP reply.
- `uri`: explicit endpoint when overriding the default URI.
- `requestCallback`: allows modifying the SOAP message **after the payload is written**, e.g., setting SOAPAction or Headers.
- `boolean`: `true` if a **response message was received**, `false` if no response message was received.

Overloads without `uri` require a **default URI** or compatible destination provider configured. Otherwise, the call fails before completion.

### 6.1. Do not confuse `boolean` with "business success"

Returning `true` only indicates a SOAP response was received; it does **not** guarantee:

- Payload validity against the XSD.
- That `status` is `COMPLETED` or the business operation succeeded.
- That the caller has resource authorization.
- That WS-Security signatures on the response passed.
- That the `Result` content carries the expected root QName.

Returning `false` means no SOAP response message was received; it **does not prove** the server never received or processed the request. For state-creating commands, timeouts/no-response outcomes must be handled as **unknown outcomes** using idempotency or status queries.

### 6.2. SOAP Faults are not poured into `Result` as normal responses

Under default configuration, `WebServiceTemplate` detects a SOAP Fault and delegates to `FaultMessageResolver`. The client typically receives `SoapFaultClientException` rather than `boolean true` with Fault XML inside `Result`. If a custom resolver is configured differently, test its behavior explicitly.

Similarly, HTTP/TLS/connection failures can throw transport exceptions before `Result` is ever written. **Never catch all exceptions and return an empty XML string as a valid response.**

## 7. First example: `StreamSource` → `StreamResult`

This is the shortest way to see the API working **without JAXB**.

```java
import java.io.StringReader;
import java.io.StringWriter;

import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;

import org.springframework.ws.client.core.WebServiceTemplate;

public final class ShipmentXmlClient {
    private final WebServiceTemplate template;

    public ShipmentXmlClient(WebServiceTemplate template) {
        this.template = template;
    }

    public String getStatusXml() {
        String xml = """
            <sh:GetShipmentStatusRequest
                xmlns:sh="urn:example:shipment:v1">
              <sh:shipmentId>SHP-2026-1042</sh:shipmentId>
            </sh:GetShipmentStatusRequest>
            """;

        StreamSource source =
                new StreamSource(new StringReader(xml));

        StringWriter output = new StringWriter();
        StreamResult result = new StreamResult(output);

        boolean hasResponse =
                template.sendSourceAndReceiveToResult(source, result);

        if (!hasResponse) {
            throw new IllegalStateException(
                    "No SOAP response message received");
        }

        return output.toString();
    }
}
```

This snippet assumes the template already has a default URI and appropriate message factory/transport. The XML uses a **fixed literal** for clarity; never interpolate user-supplied `shipmentId` directly into XML strings without escaping or using a proper XML writer.

`StreamResult` receives the **response payload**; if the server returns a Fault, the default flow goes through the Fault resolver rather than writing Fault XML to `StringWriter`.

### 7.1. Specifying an explicit endpoint URI

```java
String endpoint = "https://soap.example.invalid/ws/shipments";

boolean hasResponse = template.sendSourceAndReceiveToResult(
        endpoint,
        new StreamSource(new StringReader(requestXml)),
        new StreamResult(responseWriter));
```

`example.invalid` is a placeholder address. In production, URIs, TLS trust, keystores, proxies, timeouts, and message senders should come from environment configuration—never hardcode secrets or arbitrary endpoints.

### 7.2. Minimal template configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class ShipmentClientConfig {

    @Bean
    public WebServiceTemplate shipmentXmlTemplate() {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setDefaultUri(
                "https://soap.example.invalid/ws/shipments");
        return template;
    }
}
```

This is a **minimal configuration to explain the API**. Real projects require a message factory/transport matching the SOAP version, timeouts, pooling, proxy settings, TLS/mTLS, WS-Security, and connectivity tests. `sendSourceAndReceiveToResult` does not require calling `setMarshaller`/`setUnmarshaller`.

## 8. Sending a `Source` with `SOAPAction`

SOAPAction is SOAP binding metadata, not a Java field or an element automatically injected into the XML Body.

For the sample SOAP 1.1 binding:

```java
import org.springframework.ws.soap.client.core.SoapActionCallback;

boolean hasResponse = template.sendSourceAndReceiveToResult(
        "https://soap.example.invalid/ws/shipments",
        new StreamSource(new StringReader(requestXml)),
        new SoapActionCallback(
            "urn:example:shipment:v1/GetShipmentStatus"),
        new StreamResult(responseWriter));
```

`SoapActionCallback` is a `WebServiceMessageCallback` executed by the framework after copying `requestPayload` into the SOAP Body.

**Binding notes:**

- SOAP 1.1 typically uses the `SOAPAction` HTTP header per WSDL `soap:operation`.
- SOAP 1.2 uses `application/soap+xml` media type and the binding's Action mechanism.
- The action value can differ from both the operation name and the payload namespace.
- `@PayloadRoot` on a Spring-WS server typically routes by Body QName; it does not automatically validate SOAPAction unless policy checks it.

Do not send a v2 SOAPAction alongside a v1 Body QName unintentionally; test mismatched action/Body cases.

## 9. Never build dynamic XML via string concatenation

Wrong example:

```java
String xml = "<shipmentId>" + userInput + "</shipmentId>";
```

If `userInput` contains `&`, `<`, quotes, or attacker-controlled XML fragments, the request may become malformed, inject unauthorized elements, or alter data semantics.

For dynamic XML payloads, use:

- **DOM API**: `createElementNS` and `setTextContent`.
- **StAX `XMLStreamWriter`**: `writeStartElement` / `writeCharacters`.
- **SAX/Transformer pipelines** configured securely.
- A dedicated XML library for complex contracts, backed by QName and XSD tests.

Never hand-roll string `.replace("&", ...)` logic expecting to handle all XML escaping edge cases. Escaping XML is the job of a standards-compliant XML writer or DOM serializer.

## 10. Building a namespace-correct `DOMSource` without JAXB

Here is how to build a request from a dynamic `shipmentId` without generating Java DTOs from the XSD:

```java
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.XMLConstants;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

public final class ShipmentXmlPayloads {
    private static final String NS = "urn:example:shipment:v1";

    public static DOMSource getStatusRequest(String shipmentId)
            throws Exception {

        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);

        // newDocument() creates an empty DOM; no external XML is parsed.
        Document doc =
                factory.newDocumentBuilder().newDocument();

        Element root = doc.createElementNS(
                NS, "sh:GetShipmentStatusRequest");
        root.setAttributeNS(
                XMLConstants.XMLNS_ATTRIBUTE_NS_URI,
                "xmlns:sh", NS);

        Element id = doc.createElementNS(NS, "sh:shipmentId");
        id.setTextContent(shipmentId);

        root.appendChild(id);
        doc.appendChild(root);

        return new DOMSource(doc);
    }
}
```

`setTextContent` writes the value as a **text node**, not as XML markup. For instance, a `shipmentId` containing `A&B` is serialized with proper character escaping rather than producing malformed XML.

### 10.1. Two mandatory rules when constructing DOM

1. Always use `createElementNS(namespaceURI, qualifiedName)` instead of `createElement("sh:...")` when elements belong to a namespace. A prefixed name without namespace binding does not establish a valid QName.
2. Validate business inputs before sending—for example, non-empty `shipmentId` with length ≤40 per the XSD. Escaping ensures syntactic safety, **not** XSD validation, authorization, or idempotency.

In tests, you can transform the DOM to XML to validate against the XSD prior to sending. Avoid logging full requests containing sensitive data by default.

## 11. Receiving a `DOMResult` and reading responses by QName

`DOMResult` is well-suited when the application wants to read XML by element name and namespace without generating a JAXB model.

Usage pattern:

```java
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.dom.DOMResult;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

public final class ShipmentDomGateway {
    private static final String NS = "urn:example:shipment:v1";
    private final WebServiceTemplate template;

    public ShipmentDomGateway(WebServiceTemplate template) {
        this.template = template;
    }

    public String fetchStatus(String shipmentId) throws Exception {
        DOMSource request =
                ShipmentXmlPayloads.getStatusRequest(shipmentId);

        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);

        Document responseDoc =
                factory.newDocumentBuilder().newDocument();
        DOMResult result = new DOMResult(responseDoc);

        boolean received = template.sendSourceAndReceiveToResult(
                request,
                new SoapActionCallback(
                    "urn:example:shipment:v1/GetShipmentStatus"),
                result);

        if (!received || responseDoc.getDocumentElement() == null) {
            throw new IllegalStateException(
                    "No response payload received");
        }

        Element root = responseDoc.getDocumentElement();

        if (!NS.equals(root.getNamespaceURI())
                || !"GetShipmentStatusResponse"
                    .equals(root.getLocalName())) {
            throw new IllegalStateException(
                    "Unexpected response payload QName");
        }

        return requiredDirectChildText(root, NS, "status");
    }
}
```

`WebServiceTemplate`, `SoapActionCallback`, and `ShipmentXmlPayloads` were introduced in earlier sections; `requiredDirectChildText` is defined right below. This pattern **creates an empty document** rather than parsing user XML via `DocumentBuilder.parse(...)`.

### 11.1. Read direct child elements to avoid nested XML confusion

`getElementsByTagName("status")` searches by name and descends into nested elements. In complex contracts, a `<status>` inside `<history>` could be mistaken for the primary status.

A clearer helper:

```java
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

public static String requiredDirectChildText(
        Element parent,
        String namespace,
        String localName) {

    String value = null;
    NodeList children = parent.getChildNodes();

    for (int i = 0; i < children.getLength(); i++) {
        Node child = children.item(i);
        if (!(child instanceof Element element)) {
            continue;
        }
        if (namespace.equals(element.getNamespaceURI())
                && localName.equals(element.getLocalName())) {
            if (value != null) {
                throw new IllegalStateException(
                    "Duplicate XML element: " + localName);
            }
            value = element.getTextContent();
        }
    }

    if (value == null) {
        throw new IllegalStateException(
                "Missing XML element: " + localName);
    }
    return value;
}
```

In a real project, place this helper inside an XML adapter or utility class rather than as a standalone top-level method. This helper illustrates **QName matching and cardinality checking**; it does not validate the full schema, attributes, nested complex elements, or size limits.

### 11.2. When is `DOMResult` a poor fit?

- Responses containing huge lists, thousands of nodes, or many megabytes of XML.
- Cases where you only need one value near the top of the document, yet DOM builds the entire tree.
- Systems with strict memory/GC budgets.
- Binary attachments/MTOM or SOAP Headers needing special handling.

In those cases, consider StAX or a `SourceExtractor` reading within the connection lifetime; always benchmark and enforce equivalent parser security.

## 12. Complete example: `DOMSource` → `DOMResult` → domain result

Rather than returning raw XML strings to the business layer, define a neutral result type:

```java
import java.time.Instant;

public record ShipmentStatusView(
        String shipmentId,
        String status,
        Instant updatedAt) {}
```

Adapter implementation:

```java
public ShipmentStatusView parseStatusResponse(Element root) {
    String namespace = "urn:example:shipment:v1";

    if (!namespace.equals(root.getNamespaceURI())
            || !"GetShipmentStatusResponse"
                .equals(root.getLocalName())) {
        throw new InvalidPartnerResponseException(
                "Unexpected SOAP payload root");
    }

    String shipmentId = requiredDirectChildText(
            root, namespace, "shipmentId");
    String status = requiredDirectChildText(
            root, namespace, "status");

    String updated = optionalDirectChildText(
            root, namespace, "updatedAt");

    return new ShipmentStatusView(
            shipmentId,
            status,
            updated == null ? null : Instant.parse(updated));
}
```

`optionalDirectChildText` and `InvalidPartnerResponseException` belong in the adapter implementation; the optional helper must enforce **at most one** matching element and distinguish absent from empty. `Instant.parse(...)` here expects an instant format such as UTC `Z`; for offsets like `+07:00`, use `OffsetDateTime.parse(updated).toInstant()` or an equivalent policy. Never interpret timezone-less `xs:dateTime` values using the host's local timezone.

This is a vital boundary: **the domain receives `ShipmentStatusView`**, never `DOMResult` or `org.w3c.dom.Element`, keeping transport and XML mechanics isolated from business use cases.

## 13. `sendSourceAndReceive` with `SourceExtractor<T>`

`sendSourceAndReceiveToResult` works well when the output sink is already known. When you want to **convert the payload into a result directly inside a callback**, Spring-WS also provides:

```java
<T> T sendSourceAndReceive(
        Source requestPayload,
        SourceExtractor<T> responseExtractor);

<T> T sendSourceAndReceive(
        String uri,
        Source requestPayload,
        SourceExtractor<T> responseExtractor);

<T> T sendSourceAndReceive(
        Source requestPayload,
        WebServiceMessageCallback requestCallback,
        SourceExtractor<T> responseExtractor);

<T> T sendSourceAndReceive(
        String uri,
        Source requestPayload,
        WebServiceMessageCallback requestCallback,
        SourceExtractor<T> responseExtractor);
```

`SourceExtractor<T>` exposes `extractData(Source source)` to process the **response payload**. It can return any application-chosen type `T` (or `null` if designed to). When there is no SOAP response message, the template may also return `null`.

### 13.1. Why is an extractor well-suited to streaming data?

A `Source` can back onto an **open network connection**. Returning the `Source` outside and trying to read it after `WebServiceTemplate` closes the connection can fail on a closed stream.

The `SourceExtractor` Javadoc advises extracting data **inside the callback**, while the message and connection are still live. Convert it into the needed string, object, or domain value before returning.

### 13.2. Example extracting XML text without JAXB

```java
import java.io.StringWriter;
import javax.xml.transform.Source;
import javax.xml.transform.stream.StreamResult;

String responsePayload = template.sendSourceAndReceive(
    ShipmentXmlPayloads.getStatusRequest("SHP-2026-1042"),
    new SoapActionCallback(
        "urn:example:shipment:v1/GetShipmentStatus"),
    (Source source) -> {
        if (source == null) {
            throw new IllegalStateException(
                    "SOAP response contains no payload");
        }

        StringWriter writer = new StringWriter();
        secureTransformer().transform(
                source, new StreamResult(writer));
        return writer.toString();
    }
);

if (responsePayload == null) {
    throw new IllegalStateException(
            "No SOAP response message received");
}
```

`secureTransformer()` is shown in section 15. This example **buffers the entire response payload in memory** for downstream work—not an optimal streaming strategy for huge payloads.

### 13.3. Choosing `Result` vs. `SourceExtractor`

| Criterion | `sendSourceAndReceiveToResult` | `sendSourceAndReceive` + extractor |
| --- | --- | --- |
| Output | Writes into a `Result` | Returns `T` from callback |
| Method return value | `boolean` | Generic `T` or `null` |
| Direct conversion to domain type | Requires post-processing `Result` | Can parse into domain type right inside the callback |
| Live connection during parse | Framework populates `Result` during response handling | Extractor runs before the connection closes |
| Best suited for | String/DOM/StAX `Result`, XML transforms | Streaming parsers, selective extraction, conversion |
| Common pitfall | Assuming `true` means business success | Returning an unread `Source` outside |

Neither approach requires JAXB. However, you take full responsibility for parsing, validation, and data-type mapping instead of relying on generated JAXB models.

## 14. Reading SOAP Envelope/Headers rather than just the payload

`sendSourceAndReceiveToResult` operates on the **SOAP Body payload**. If you need:

- Response SOAP Headers such as `CorrelationId` or WS-Addressing.
- Technical metadata from `SoapMessage`.
- SOAP attachments/MTOM.
- Envelope/Header control beyond the payload.
- Inspecting security headers or testing message-level behavior.

consider `WebServiceTemplate.sendAndReceive(...)` with `WebServiceMessageCallback` / `WebServiceMessageExtractor<T>`, which expose the **entire `WebServiceMessage`/`SoapMessage`**, not just the payload `Source`.

### 14.1. `SOAPAction` and custom SOAP Headers

A request callback can add XML Headers to the SOAP message; skeletal example:

```java
String headerXml = """
    <ctx:RequestContext
        xmlns:ctx="urn:example:shipment:context:v1">
      <ctx:CorrelationId>CORR-1042</ctx:CorrelationId>
    </ctx:RequestContext>
    """;

boolean received = template.sendSourceAndReceiveToResult(
        requestSource,
        message -> {
            if (!(message instanceof SoapMessage soap)) {
                throw new IllegalStateException(
                    "SOAP message factory required");
            }

            soap.setSoapAction(
                "urn:example:shipment:v1/GetShipmentStatus");

            secureTransformer().transform(
                new StreamSource(new StringReader(headerXml)),
                soap.getSoapHeader().getResult());
        },
        responseResult);
```

`SoapMessage` is `org.springframework.ws.soap.SoapMessage`. This example uses a **fixed literal** XML header; for dynamic data, construct DOM/StAX safely or use a properly escaping builder. Transform/marshal the header root **directly into `SoapHeader.getResult()`**; creating an element first and then transforming another root inside it risks producing duplicate nested Header wrappers.

### 14.2. WS-Security is not an arbitrary custom Header

WS-Security encompasses signature, encryption, timestamp, token, certificate, and replay-protection policies. Never hand-craft `<wsse:Security>` expecting WSS4J-level guarantees. Use a security interceptor/stack configured to match the WSDL/policy; test **real signed messages** as well as invalid signatures and timestamps.

If any middleware alters signed regions **after signing**, XML Signature verification will fail. Verify callback/interceptor ordering and the scope of signed parts.

## 15. XML Transformers and parsers must be configured securely

Avoiding JAXB does not eliminate risks of **XXE, external entity resolution, XML entity expansion, XSLT extensions, or external resource loading**.

### 15.1. Minimal Transformer with JAXP hardening

```java
import javax.xml.XMLConstants;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerConfigurationException;
import javax.xml.transform.TransformerFactory;

public static Transformer secureTransformer()
        throws TransformerConfigurationException {

    TransformerFactory factory =
            TransformerFactory.newInstance();

    factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);

    factory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

    return factory.newTransformer();
}
```

This template targets JAXP providers supporting these attributes. If a provider throws an exception because a property is unsupported, **fail closed** and configure an appropriate parser/Transformer provider—never swallow the error and run unprotected. The Spring-WS message factory itself must also be hardened; creating a secure transformer in your adapter does not automatically harden parsers across the entire pipeline.

### 15.2. Parser hardening when reading XML from untrusted sources

Reference configuration for `DocumentBuilderFactory`:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();

factory.setNamespaceAware(true);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities", false);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities", false);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

Some XML feature URIs are provider-specific; test against your actual JDK and XML parser. If a mandatory security feature cannot be applied, **never catch and ignore the exception**. Pair this with limits on request/response sizes, XML depth, parse duration, element counts, and resource quotas.

With `StAX`, set `XMLInputFactory.SUPPORT_DTD=false`, disable external entities, and supply a safe resolver if needed. With `SAX`, configure `XMLReader` equivalently. Never assume "using StAX instead of DOM" makes parsing automatically safe.

### 15.3. Never use an XML parser to verify digital signatures

An XML parser only reads and interprets XML. Verifying WS-Security signatures requires cryptographic verification of references, certificate trust, timestamps, and replay policies. Never conclude a message is "signed" merely because an XML element named `Signature` is present.

## 16. Validating returned data without a JAXB model

A client handling XML directly must **explicitly** verify that the response obeys the contract.

A minimal verification plan:

1. Enforce the right SOAP version and never mistake a Fault for a normal reply.
2. Verify the root QName `GetShipmentStatusResponse` in the v1 namespace.
3. Validate the response payload against the XSD (at the boundary or in integration tests).
4. Read child elements with exact namespaces and cardinality checks.
5. Parse `xs:dateTime` into timezone-aware types; never compare timestamps as strings.
6. Bound lengths of `status`/IDs and list sizes when the contract permits repetition.
7. Never treat successful XML parsing as proof that the server is authorized or that WS-Security signatures passed.

### 16.1. XSD validation is a separate step

In Java, JAXP `SchemaFactory`/`Validator` can validate a `DOMSource` or `StreamSource` against a trusted XSD:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.dom.DOMSource;
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;

Schema schema = loadTrustedShipmentSchema();
Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

validator.validate(new DOMSource(responseDoc));
```

`loadTrustedShipmentSchema()` is an application helper loading the v1 XSD from the classpath or controlled resources, using a `SchemaFactory` hardened against external entity/schema access. This snippet only shows **where validation belongs**; do not copy it as runnable code without implementing that helper.

If the WSDL/XSD uses `xs:import`, configure a resolver/catalog pointing **strictly to trusted schemas**. Never let a SOAP response supply an arbitrary schema URL that the client downloads from the Internet via `xsi:schemaLocation`.

### 16.2. A subtle trap: `boolean true` + empty `Result`

An operation may return a SOAP response message whose Body payload is empty or has an unexpected root. Therefore:

```java
boolean got = template.sendSourceAndReceiveToResult(source, result);
if (!got) {
    throw new NoSoapResponseException();
}
if (responseDoc.getDocumentElement() == null) {
    throw new InvalidPartnerResponseException(
        "SOAP response has no expected payload");
}
```

`NoSoapResponseException` and `InvalidPartnerResponseException` are custom application/client adapter exception types to define. Test missing SOAP messages, empty SOAP Bodies, and wrong-QName responses separately.

## 17. SOAP Faults: `Source`/`Result` does not eliminate the error branch

Even without JAXB, `WebServiceTemplate` runs the same SOAP Fault handling pipeline. By default, the framework uses `SoapFaultMessageResolver`; applications receive `SoapFaultClientException` when the server returns a Fault.

Example:

```java
import org.springframework.ws.soap.client.SoapFaultClientException;
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.ws.client.WebServiceTransportException;

try {
    boolean received =
        template.sendSourceAndReceiveToResult(
            requestSource, soapActionCallback, responseResult);

    if (!received) {
        handleUnknownOutcome();
    }
} catch (SoapFaultClientException fault) {
    // Classify Fault code/reason/detail per SOAP version + WSDL.
    handleSoapFault(fault);
} catch (WebServiceTransportException httpFailure) {
    // Transport/HTTP error from sender, not necessarily a SOAP Fault.
    handleTransportFailure(httpFailure);
} catch (WebServiceIOException ioFailure) {
    // Other send/receive I/O error; may have no SOAP reply.
    handleNetworkFailure(ioFailure);
}
```

This is a structural skeleton clarifying boundaries; `handleUnknownOutcome`, `handleSoapFault`, `handleNetworkFailure`, and `handleTransportFailure` are application logic that **must not be left empty** in production. `WebServiceTransportException` extends `WebServiceIOException`, so the more specific `catch` block **must precede** the broader one above. Exact exception classes depend on the transport sender and Spring-WS version.

### 17.1. Four error categories to separate

| Category | Examples | Handling |
| --- | --- | --- |
| **Contract** | Wrong response QName, invalid schema, SOAPAction mismatch | Fix contract/version; never retry verbatim |
| **Business** | Typed Fault `SHIPMENT_NOT_FOUND` or `REJECTED` response | Read published WSDL codes; handle semantically |
| **Technical** | SOAP `Receiver/Server` Fault, downstream unavailable | Conditional retry with backoff and observability |
| **Security** | Invalid WS-Security signature, expired timestamp, mTLS cert failure | Fix policy/certificates; never retry blindly |

DNS/TLS/timeout errors may not produce a SOAP Fault. Application authorization denials may appear either as a SOAP Fault or as an HTTP/gateway denial depending on security policy; never assume one exception class fits every deployment.

### 17.2. Never “parse a Fault as a normal payload”

SOAP 1.1 Faults carry `faultcode`, `faultstring`, and optional `detail`; SOAP 1.2 Faults carry `Code`, `Reason`, and `Detail`. When the client receives a Fault, do not look for `GetShipmentStatusResponse` and conclude the response failed schema validation: this is the **SOAP error branch**.

If typed Fault details are needed, read them via the SOAP fault/message API or a custom `FaultMessageResolver` designed around the WSDL, with the right QName and fault XSD version. Never parse business error codes from free-form message text.

## 18. Transport errors, retries, and unknown outcomes

Because `GetShipmentStatus` is a pure query, bounded retries on transient errors can be reasonable. For state-mutating operations like `CreateShipment`, however:

```mermaid
sequenceDiagram
    participant C as XML SOAP client
    participant S as SOAP server
    participant DB as Database
    C->>S: CreateShipment(requestId=REQ-1042)
    S->>DB: Insert shipment + idempotency record
    DB-->>S: COMMIT OK
    Note over C,S: Connection lost before SOAP response
    C--xS: Timeout / connection reset
    Note over C: Cannot know outcome from transport error alone
    C->>S: QueryByRequestId(REQ-1042)
    S-->>C: Already created shipment SHP-51042
```

No SOAP response **does not prove** the transaction failed to commit. Retrying commands requires:

- Preserving the same idempotency key and payload.
- Proper server-side uniqueness/transaction handling.
- Distinguishing same-key/same-payload from same-key/different-payload.
- Status query or reconciliation when the outcome is unknown.
- Bounded retries, backoff, and operation-specific safety policies.

`Source`/`Result` does not provide exactly-once delivery. The underlying risks are identical to JAXB.

## 19. `SourceExtractor` and safe stream reading

When using `SourceExtractor<T>`, **never return a raw `StreamSource` out of the callback** to read later after the connection may already be closed.

Recommended pattern:

```java
ShipmentStatusView view =
    template.sendSourceAndReceive(
        requestSource,
        new SoapActionCallback(
            "urn:example:shipment:v1/GetShipmentStatus"),
        source -> {
            if (source == null) {
                throw new InvalidPartnerResponseException(
                    "Missing response payload");
            }
            return parseAndValidateWithinCallback(source);
        });
```

`parseAndValidateWithinCallback(Source)` is an application helper that must consume the source and build a **connection-independent Java value** inside the callback. It can parse with StAX/DOM, verify QNames, validate against the schema, and construct `ShipmentStatusView` without JAXB.

For large streams, still enforce size, depth, and time limits; never allow unbounded responses merely because you are "streaming". Maintain parser protections against external entities and clean up XML reader/writer resources.

### 19.1. Never share the same `Result` across concurrent requests

`StreamResult(StringWriter)` and `DOMResult` belong to a single invocation. If two threads write into the same `StringWriter` or DOM node, XML will interleave or corrupt. Use local variables with clear per-request lifetimes.

## 20. Comparing Stream, DOM, and StAX in a SOAP client

| Choice | When to use | Advantages | Trade-offs |
| --- | --- | --- | --- |
| `StreamSource` + `StreamResult` | Quick prototypes, small XML, simple gateways | Minimal code, no JAXB classes | Often buffers strings; requires separate parsing afterward |
| `DOMSource` + `DOMResult` | Medium XML, accessing multiple elements | XML tree API, QName queries, easy transforms | Higher memory/GC pressure on large payloads |
| `StAXSource` + `StAXResult` | Large XML or sequential processing | Avoids building full DOM and allocations | Complex parser lifecycle, easier to get namespaces wrong |
| `SourceExtractor<T>` | Direct Java results with connection-safe extraction | Returns application types directly while connection is open | Requires explicit parser and validation code |
| JAXB/OXM | Stable contracts, strongly typed multi-field DTOs | Generated models, type safety, less manual XML code | Toolchain/codegen, mapping, and versioning overhead |

No technology is automatically "fastest". Benchmark under **identical SOAP payloads, validation, WS-Security, TLS, request rates, heap, and concurrency**. For most enterprise integrations, contract stability, safety, and testability outweigh unmeasured micro-optimizations.

### 20.1. When using StAX

An `XMLStreamReader`/`XMLStreamWriter` must be created and closed with a **clear single-request lifecycle**, closing client-owned resources, never sharing across requests, and keeping DTDs/external entities disabled. When configuring `XMLInputFactory`, verify the provider honors `SUPPORT_DTD=false` and `IS_SUPPORTING_EXTERNAL_ENTITIES=false`.

Do not assume using `StAXSource` guarantees end-to-end streaming in the SOAP message factory; the stack may materialize payloads depending on the message factory, interceptors, or security processing.

## 21. Contract validation and interoperability remain mandatory

Skipping JAXB does not exempt you from checking:

| Aspect | What to verify |
| --- | --- |
| WSDL 1.1 | Messages, operations, document/literal bindings, SOAPAction, faults |
| XSD | QNames, namespaces, `xs:sequence`, cardinality, optional/nil |
| SOAP 1.1/1.2 | Envelope namespaces, Content-Type, Action, Fault format |
| XML encoding | UTF-8, escaped entities, Unicode character handling |
| XML timestamps | Timezones/offsets and `xs:dateTime` semantics |
| XML numbers | `xs:decimal`, scale, currency, very large numbers |
| Namespaces | Different prefixes sharing the same URI must interoperate |
| SOAP Headers | Custom context, WS-Addressing, `mustUnderstand`/role |
| Security | TLS/mTLS, WS-Security signatures/encryption/tokens/certificates |
| Errors | Typed Fault details, HTTP-only errors, timeouts without response |
| Cross-platform clients | Java and .NET/ESB/Python interoperate on published XML |

### 21.1. Compare XML by QName, not raw strings

Two semantically identical payloads can differ in prefixes, attribute order, whitespace, and serialization formatting. Brittle tests using `assertEquals(expectedXmlString, actualXmlString)` produce false failures or miss namespace bugs if string normalization is done poorly.

Prefer XML-aware comparisons, schema validation, namespace-aware XPath, or DOM traversal. For XML Signatures, respect canonicalization and signed references; never re-serialize and use string equality instead of signature verification.

## 22. Testing a non-JAXB Spring-WS client

Spring-WS provides `MockWebServiceServer` to simulate a SOAP server for a configured `WebServiceTemplate`. You can test exact outgoing `Source` payloads, `Result` handling, and errors without opening real network sockets.

### 22.1. Testing a normal request/response

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import java.io.StringReader;
import java.io.StringWriter;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;

import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

@Test
void sendsXmlPayloadAndReceivesXmlWithoutJaxb() {
    WebServiceTemplate template = new WebServiceTemplate();
    template.setDefaultUri("https://soap.example.invalid/ws");

    MockWebServiceServer mock =
            MockWebServiceServer.createServer(template);

    String request = """
        <s:GetShipmentStatusRequest
            xmlns:s="urn:example:shipment:v1">
          <s:shipmentId>SHP-2026-1042</s:shipmentId>
        </s:GetShipmentStatusRequest>
        """;
    String response = """
        <s:GetShipmentStatusResponse
            xmlns:s="urn:example:shipment:v1">
          <s:shipmentId>SHP-2026-1042</s:shipmentId>
          <s:status>IN_TRANSIT</s:status>
        </s:GetShipmentStatusResponse>
        """;

    mock.expect(payload(new StringSource(request)))
        .andRespond(withPayload(new StringSource(response)));

    StringWriter output = new StringWriter();
    boolean received = template.sendSourceAndReceiveToResult(
            new StreamSource(new StringReader(request)),
            new StreamResult(output));

    assertTrue(received);
    assertTrue(output.toString().contains("IN_TRANSIT"));
    mock.verify();
}
```

This is a **test method snippet** to place inside an appropriate test class with matching JUnit/Spring-WS test dependencies. `StringSource` is used for matchers/mocks, while `StreamSource` serves as the actual request payload. For stronger assertions, parse `output.toString()` with a secure XML parser and assert QNames and fields rather than only `contains("IN_TRANSIT")`.

### 22.2. Testing a SOAP Fault

Use `withClientOrSenderFault(...)` or `withServerOrReceiverFault(...)` matching your Spring-WS test version:

```java
mock.expect(payload(new StringSource(request)))
    .andRespond(
        withClientOrSenderFault(
            "Invalid shipment request", java.util.Locale.ENGLISH));

assertThrows(
    SoapFaultClientException.class,
    () -> template.sendSourceAndReceiveToResult(
            new StreamSource(new StringReader(request)),
            new StreamResult(new StringWriter())));

mock.verify();
```

This example assumes static imports from `ResponseCreators` and a fresh `MockWebServiceServer` for this test. A Fault matcher does not automatically validate typed details or WS-Security; when the contract defines fault details, inspect the SOAP Fault XML against the XSD/WSDL.

### 22.3. Other error cases to test

- No SOAP response message: verify `boolean false` or null extractor behavior per method.
- Response message present, yet Body lacks the expected payload: the application adapter must reject it.
- Wrong response root QName: must not be treated as `GetShipmentStatusResponse`.
- Schema-invalid XML: validation must reject it.
- Wrong SOAPAction: integration/contract test per binding.
- Invalid WS-Security signature/timestamp: security stack rejects it with no side effects.
- Timeout after commit: status query/idempotency; never retry the command under a new key.
- Java client and .NET client sending equivalent messages: compatible namespaces and typed Faults.
- Oversized response: client stops or bounds resources per policy.

### 22.4. What mocks cannot prove

`MockWebServiceServer` verifies payloads, SOAP headers, and errors at the client template layer, but cannot prove:

- Real TLS certificate chains and mTLS handshakes.
- Proxies, load balancers, DNS, and HTTP keep-alive.
- Real network timeouts.
- WS-Security policy interoperability with the partner stack.
- WSDL/XSD publication and imports at real URLs.
- SOAP 1.1/1.2 bindings operating across production infrastructure.

These require integration and interoperability tests beyond mocks.

## 23. Debugging: is the bug in `Source`, `Result`, or SOAP transport?

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| SOAP Body contains a nested `Envelope` | Passed an entire SOAP Envelope into `Source` | Send only the XSD global payload element |
| Server returns "No endpoint found" | Wrong root QName/namespace | Compare XML QName with WSDL and `@PayloadRoot` |
| SOAPAction mismatch | Missing callback or wrong action | Check WSDL binding and actual HTTP/SOAP traffic |
| `boolean false` | No SOAP response message received | Check one-way operations, transport, and timeouts |
| `boolean true` yet empty `Result` | Response lacks the expected payload | Inspect Body, response QName, XML validation |
| `SoapFaultClientException` | Server returned a SOAP Fault | Read code/reason/detail per SOAP version |
| HTTP 401/403 or TLS error | Gateway/certificate/security policy failure | Check TLS/mTLS, credentials, truststore; never coerce to Fault XML |
| XML parser rejects external entity/DTD | Unsafe XML or parser policy enforcement | Never enable DTDs indiscriminately; check input/partner |
| `NamespaceAware=false` causes missing child | DOM parser not namespace-aware | Enable namespace awareness; match namespace URIs |
| `updatedAt` fails to parse | Offset/timezone format unhandled | Use `OffsetDateTime`/`Instant` per contract |
| XML string test fails despite valid QName | Different prefix/whitespace/attribute order | Use XML-aware/XPath/XSD comparison |
| `OutOfMemoryError` with `DOMResult` | Huge XML response | Cap payload size; consider StAX/`SourceExtractor` |
| Invalid WS-Security signature | Altered after signing / canonicalization / policy mismatch | Check signer, references, interceptor order, live client |

### 23.1. Never disable validation "just to make it pass"

If the server rejects XML with the wrong QName or schema, do not work around it by disabling interceptors or skipping signature verification. Review the XSD/WSDL, generated/handwritten XML, namespace versions, element ordering, and security policy.

## 24. Designing a client adapter without leaking XML into the domain

A SOAP adapter should return business types or neutral integration results:

```java
public interface ShipmentStatusGateway {
    ShipmentStatusView findStatus(String shipmentId);
}
```

An XML-only implementation can:

1. Safely build a `DOMSource` from `shipmentId`.
2. Call `WebServiceTemplate.sendSourceAndReceiveToResult`.
3. Rely on framework handling for SOAP Faults/transport errors.
4. Check the `boolean` received flag.
5. Verify QName, schema, and read `DOMResult`.
6. Map XML fields to `ShipmentStatusView`.
7. Translate errors into application exceptions/results.
8. Record metrics and correlation IDs safely.

Domain services need not know about `StreamSource`, `DOMResult`, `SoapActionCallback`, TLS classes, or SOAP Fault types. If you switch to JAXB later, changes stay localized inside the adapter without touching business use cases.

### 24.1. Separate boundary for business rejections

If a normal SOAP response returns `state=REJECTED`, the adapter must read and interpret that state properly—`boolean true` does not mean "business success". If the server returns a SOAP Fault, handle it at the fault boundary; never fabricate a `REJECTED` status unless the WSDL defines it that way.

## 25. Should you use XML `Source`/`Result` or JAXB?

Choose **`Source`/`Result`** when:

- Payloads have few fields and XML logic is genuinely simple.
- You need a gateway forwarding or transforming XML by QName.
- You want to avoid generating models for many partner schemas just to extract a small slice.
- You need explicit control over DOM/StAX, namespaces, and extension elements.
- You are prepared to own parser security, validation, mapping, and testing.

Choose **JAXB/OXM** when:

- XSD/WSDL contracts are stable with many complex types.
- Business code benefits from typed DTOs and IDE/compiler support.
- There are many operations and large contract models.
- You want to reuse XJC/JAXB adapters, schema validation, and mapping conventions.
- Maintaining manual XML handling would cost more than the codegen toolchain.

An application can combine **both**: JAXB for core operations and `Source`/`Result` for a dynamic XML gateway. There is no need to force the entire system into one choice.

## 26. Hands-on exercises

### Exercise 1 — `StreamSource` and `StreamResult`

Configure `WebServiceTemplate` with a test default URI. Send a literal `GetShipmentStatusRequest` payload using `StreamSource` and receive into `StreamResult(StringWriter)`. Check the `boolean` return value, verify the response QName, and test the missing-SOAP-response case.

### Exercise 2 — `DOMSource` to prevent XML injection

Build a `DOMSource` from a `shipmentId` containing `A&B<42`. Verify the serializer escapes characters properly and keeps the XML well-formed. Then run XSD validation to see why syntactic escaping does **not** guarantee every business constraint passes.

### Exercise 3 — `DOMResult` and namespaces

Create two SOAP responses using prefixes `sh` and `x` with the same namespace URI. Read `status` via namespace-aware DOM traversal and show both responses behave identically. Test a wrong root QName and duplicate `status` elements to confirm the adapter rejects them.

### Exercise 4 — `SourceExtractor` and connection lifecycle

Implement `sendSourceAndReceive(..., SourceExtractor<ShipmentStatusView>)` that immediately extracts the payload into a Java record. Compare this with returning a raw `StreamSource` out of the callback and explain how connection lifecycle affects stream reading.

### Exercise 5 — `SOAPAction` and Headers

Use `SoapActionCallback` to send the WSDL-specified action. Then write a callback adding a `CorrelationId` SOAP Header using DOM/Transformer without JAXB. Inspect the actual Envelope to ensure no nested duplicate Header roots exist and the Body retains the expected QName.

### Exercise 6 — Security and Faults

Simulate a SOAP `Client/Sender` Fault, an HTTP 401 without a SOAP message, a TLS trust failure, and an invalid WS-Security signature. Implement a client adapter that classifies each cleanly and logs no tokens or certificate secrets.

### Exercise 7 — Performance and interoperability

Benchmark `DOMResult` and StAX/`SourceExtractor` with 10 KB, 1 MB, and 10 MB XML payloads (sizes chosen strictly for benchmarking, with safe limits enforced). Measure latency/GC/heap while running the XML contract test suite across both a Java client and a partner stack.

## 27. Implementation checklist

- [ ] `Source` contains only the QName-correct XML payload, never a nested SOAP Envelope.
- [ ] `Result` is treated as the target for the response payload, not the entire HTTP/SOAP response.
- [ ] Default URI or explicit URI overloads are wired properly.
- [ ] `boolean` is interpreted as "SOAP response received", not business success.
- [ ] Fresh `Source`/`Result` instances are created per request; readers/writers/DOMs are never shared across threads.
- [ ] SOAPAction, SOAP 1.1/1.2 bindings, and Headers are tested against the WSDL.
- [ ] Dynamic XML is constructed via DOM/StAX/escape-safe APIs, never unescaped string concatenation.
- [ ] DOM parsers, Transformers, SAX/StAX, and schema loaders enforce safe XXE/external-entity policies.
- [ ] XSD validation and QName checks are not skipped just because JAXB is not used.
- [ ] Optional/empty/nil, datetime timezones, decimals, and field cardinality are handled properly.
- [ ] SOAP Faults are separated from normal replies; typed details are read per WSDL when present.
- [ ] HTTP/TLS/timeouts are classified separately, with unknown-outcome/idempotency policies.
- [ ] WS-Security signatures, timestamps, tokens, and certificate trust are enforced by the security stack.
- [ ] Custom SOAP Headers and signatures are not broken by post-signing transforms.
- [ ] `SourceExtractor` never returns a connection-backed `Source` to be read later.
- [ ] `MockWebServiceServer` tests verify payloads/responses/Faults/URIs; HTTP integration tests verify TLS/proxies/timeouts.
- [ ] Java clients and .NET/ESB partners share an XML/WSDL interoperability test suite.
- [ ] Logs/traces do not capture sensitive payloads by default or emit high-cardinality metric labels.
- [ ] The domain receives SOAP/JAXP-independent result types; XML logic stays inside the client adapter.

## 28. Reference documentation

- [Spring Web Services — WebServiceTemplate Javadoc](https://docs.spring.io/spring-ws/docs/4.0.x/api/org/springframework/ws/client/core/WebServiceTemplate.html): `sendSourceAndReceiveToResult`, `sendSourceAndReceive` overloads, return values, Fault handling.
- [Spring Web Services — SourceExtractor Javadoc](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/client/core/SourceExtractor.html): reading `Source` while the connection is open and returning application objects.
- [Spring Web Services — MockWebServiceServer and test client](https://docs.spring.io/spring-ws/docs/4.0.x/reference/html/): contract/mocking tests for SOAP clients.
- [Oracle Java — javax.xml.transform.Source](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/transform/Source.html) and [Result](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/transform/Result.html): JAXP contracts.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): parser security, DTD, and external entity protections.
- [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl.html) and [SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/): contract and protocol behavior aligned with real SOAP 1.1/1.2 bindings.

Verify exact APIs and dependencies against the Spring-WS/Java/HTTP sender versions used in your project. Examples use Java 17+ to illustrate text blocks and pattern matching, without implying every Spring-WS version requires Java 17 specifically.

## 29. Summary

**`WebServiceTemplate.sendSourceAndReceiveToResult(...)` lets you send a SOAP payload via `Source` and receive the response payload into a `Result` without generated JAXB classes or a `Marshaller`/`Unmarshaller`.** `StreamSource`/`StreamResult` enable a fast start; `DOMSource`/`DOMResult` build and query XML by namespace, while `SourceExtractor<T>` extracts domain results while the connection remains open.

However, skipping JAXB **does not mean skipping contracts or security**. Clients must still honor XSD/WSDL, SOAPAction, SOAP Envelope/Header/Fault, XML parser hardening, TLS/mTLS, WS-Security, and retry/idempotency rules. Good design keeps XML inside the SOAP client adapter, enforces real QName/schema checks, separates Faults from network errors, and returns neutral Java results to the domain for reliable enterprise integration.
