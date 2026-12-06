# `WebServiceMessageCallback` and Customizing Messages Before Sending

> **Chapter:** Spring-WS Client  
> **Context:** SPRING_WEB_SERVICES — developing **contract-first** SOAP services with Spring Web Services, XSD/WSDL, JAXB/OXM, endpoints, and SOAP clients; while managing SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing in enterprise system integration.

## 1. The problem `WebServiceMessageCallback` solves

A SOAP client does more than send a Java object. Partners may require a WSDL-compliant SOAPAction, a SOAP Header carrying a correlation ID or protocol version, WS-Addressing headers, WS-Security credentials, and attachments. Simply calling `WebServiceTemplate.marshalSendAndReceive(request)` may marshal the **payload** properly yet fail to satisfy requirements at the **SOAP message** level.

`org.springframework.ws.client.core.WebServiceMessageCallback` is a **callback invoked on the outgoing request message before sending**. It lets you add or customize `WebServiceMessage` details as the client prepares a SOAP call:

- Set **SOAPAction** per the binding/contract.
- Add **application SOAP Headers** with exact namespaces and structure.
- Attach technical metadata agreed in the contract without altering the SOAP Body's XSD.
- Combine multiple customizations within a **single** `WebServiceTemplate` invocation.
- Clearly separate **request payload**, **Envelope/Header**, and **HTTP transport** configuration.

This callback does **not** replace JAXB/OXM, WS-SecurityPolicy, schema validation, certificate trust, HTTP authentication, SOAP Fault handling, or long-lived client interceptors. Using the right extension point is critical to avoid altering XML after signing or accidentally leaking sensitive data.

**Learning objectives:** after this lesson, you will be able to distinguish callbacks from interceptors; implement SOAPAction and custom headers in Java; coordinate callbacks with JAXB; identify the pre-send intervention point; test SOAPAction/headers/responses; and avoid pitfalls with digital signatures, MTOM attachments, and cross-platform partner interoperability.

## 2. Where does a callback sit in the Spring-WS client lifecycle?

Typical `WebServiceTemplate` call flow with JAXB:

~~~mermaid
sequenceDiagram
  participant App as Business caller
  participant T as WebServiceTemplate
  participant M as JAXB Marshaller
  participant C as WebServiceMessageCallback
  participant I as ClientInterceptor(s)
  participant H as HTTP MessageSender
  participant S as SOAP server
  App->>T: marshalSendAndReceive(request, callback)
  T->>M: Marshal Java object into SOAP Body
  M-->>T: Request WebServiceMessage
  T->>C: doWithMessage(request)
  C-->>T: Custom SOAPAction/Header
  T->>I: Process request through client interceptor chain
  I-->>T: Request proceeds
  T->>H: Send SOAP message
  H->>S: HTTP/SOAP request
  S-->>H: HTTP/SOAP response or Fault
  H-->>T: Response WebServiceMessage
  T->>I: Response/Fault processing
  T->>M: Unmarshal response payload
  M-->>App: Java response object
~~~

This diagram is a **logical model** for marshalling, callbacks, and interceptors. Exact ordering across multiple interceptors, message senders, fault handling, and security must be verified on the **Spring-WS version you run**. The callback focuses on preparing the **request**, not reading the full response or SOAP Fault.

### 2.1. Callback interface

~~~java
import java.io.IOException;
import javax.xml.transform.TransformerException;

import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceMessageCallback;

public final class ExampleCallback
        implements WebServiceMessageCallback {

    @Override
    public void doWithMessage(WebServiceMessage message)
            throws IOException, TransformerException {
        // Operate only on the outgoing WebServiceMessage.
    }
}
~~~

The signature accepts `WebServiceMessage`, a generic message abstraction not necessarily SOAP. When you need `SoapHeader` or SOAPAction, check and cast to `SoapMessage`. The `javax.xml.transform.*` classes here belong to JDK JAXP; in modern Spring Boot/Jakarta applications, they do **not** mean you are using legacy `javax.xml.bind` JAXB.

For simple tasks, `WebServiceMessageCallback` is a functional interface so a lambda works cleanly:

~~~java
WebServiceMessageCallback callback = message -> {
    if (!(message instanceof SoapMessage soap)) {
        throw new IllegalStateException("SOAP message required");
    }
    soap.setSoapAction("urn:example:orders:v1/GetOrder");
};
~~~

Import `org.springframework.ws.soap.SoapMessage` and `WebServiceMessageCallback`. Java 17 supports `instanceof ... soap` pattern matching as shown.

### 2.2. How does a callback differ from `ClientInterceptor`?

| Criterion | `WebServiceMessageCallback` | `ClientInterceptor` |
|---|---|---|
| Primary scope | Single send/marshal-send call when passed in | Configured on `WebServiceTemplate` across calls |
| Timing | Request preparation before sending | Lifecycle hooks for request, response, and fault |
| Target object | Outgoing `WebServiceMessage` | `MessageContext` and processing state |
| Typical purpose | Operation-specific SOAPAction or business headers | Safe metadata logging, security, validation, cross-cutting tracing |
| Response handling | Not directly | Has hooks for response/Fault |
| Granularity | Easy to customize per operation | Easy to apply uniformly across many operations |
| Risks | Mutating Body/Header breaks contract/signatures | Can also break streaming/signatures if reading/mutating at the wrong stage |

**Selection rule:** if you only need to set SOAPAction or headers **for one request**, prefer a callback. If you need to enforce a cross-cutting policy across calls (such as WS-Security, tracing, or response auditing), use dedicated client configuration/interceptors and test the exact ordering.

## 3. Start from XSD/WSDL, not Java method names

Suppose the order service defines an XSD in namespace `urn:example:orders:v1`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

In document/literal WSDL 1.1, the input message can point to the global element via `wsdl:part/@element`:

~~~xml
<wsdl:message name="GetOrderInput">
  <wsdl:part name="parameters" element="ord:GetOrderRequest"/>
</wsdl:message>
~~~

A SOAP 1.1 binding can declare the `SOAPAction` for the operation:

~~~xml
<wsdl:binding name="OrdersSoapBinding" type="ord:OrdersPort">
  <soap:binding style="document"
      transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="GetOrder">
    <soap:operation soapAction="urn:example:orders:v1/GetOrder"/>
    <wsdl:input>
      <soap:body use="literal"/>
    </wsdl:input>
    <wsdl:output>
      <soap:body use="literal"/>
    </wsdl:output>
  </wsdl:operation>
</wsdl:binding>
~~~

This is only a **WSDL fragment**; a complete WSDL also declares namespaces, `portType`, `types`, `service`, and corresponding messages. Always use the **exact `SOAPAction` defined by the real binding**—never assume it always equals the operation name or request QName.

Under this contract:

| Element | Value | Role |
|---|---|---|
| Endpoint URI (example) | `https://partner.example.test/soap/orders` | Target URL used by HTTP transport |
| SOAP Body root | `{urn:example:orders:v1}GetOrderRequest` | Contract-first global element |
| WSDL operation | `GetOrder` | Operation published to clients |
| SOAPAction | `urn:example:orders:v1/GetOrder` | SOAP 1.1 binding action in this example |
| Java client method | `findById` or `getOrder` | Internal name; does not determine wire contract |
| Application SOAP Header | `{urn:example:meta:v1}CorrelationId` | Out-of-Body metadata if required by partner |

**Do not confuse `SOAPAction` with `@PayloadRoot`:** `@PayloadRoot` on the server matches the QName of the first child inside the SOAP Body; SOAPAction is a separate signal. A server may route by SOAPAction or WS-Addressing Action, so keep values synchronized with the WSDL.

## 4. Using `SoapActionCallback`: the simplest, clearest approach

Spring-WS supplies `SoapActionCallback`, a built-in implementation of `WebServiceMessageCallback`:

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public class OrderSoapClient {
    private final WebServiceTemplate webServiceTemplate;

    public OrderSoapClient(WebServiceTemplate webServiceTemplate) {
        this.webServiceTemplate = webServiceTemplate;
    }

    public Object getOrder(Object jaxbRequest) {
        return webServiceTemplate.marshalSendAndReceive(
            "https://partner.example.test/soap/orders",
            jaxbRequest,
            new SoapActionCallback("urn:example:orders:v1/GetOrder"));
    }
}
~~~

This is an **API placement example**: `jaxbRequest` must be a JAXB root object that `Jaxb2Marshaller` can marshal, and the endpoint URI must be configured for the real environment. When XJC generates `JAXBElement` instead of `@XmlRootElement`, wrap the request with `ObjectFactory`.

Prefer `SoapActionCallback` when you **only** need to set SOAPAction, avoiding manual message casting and boilerplate callbacks. It also makes the call's intent immediately clear during code review.

### 4.1. `SOAPAction` over HTTP

A SOAP 1.1 HTTP request typically looks like:

~~~http
POST /soap/orders HTTP/1.1
Host: partner.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
~~~

The message body holds the SOAP Envelope itself. How the library encodes or quotes the `SOAPAction` header depends on the message factory/transport; **capture actual wire requests** in integration tests rather than concatenating header strings or adding quotes manually in Java without knowing the framework contract.

Never use a callback to manually write HTTP `Content-Type`, `Host`, or `Authorization`. Those belong to the **message factory / HTTP transport / message sender** (and TLS/credential policies). XML SOAP Headers and HTTP headers live on different layers.

### 4.2. SOAP 1.1 and SOAP 1.2

- SOAP 1.1 typically uses the `SOAPAction` HTTP header per the binding.
- SOAP 1.2 uses media type `application/soap+xml` and its binding's action parameter/mechanism; do not mechanically apply SOAP 1.1 conventions to SOAP 1.2.
- `SoapMessage.setSoapAction(...)` is Spring-WS's abstraction API, yet wire output and support depend on the SOAP version and message factory.

Before setting an action, confirm `WebServiceTemplate` uses a message factory producing the SOAP version the partner accepts. Never edit only an HTTP header hoping to turn a SOAP 1.1 Envelope into SOAP 1.2.

## 5. Customizing SOAP Headers with `WebServiceMessageCallback`

Suppose a partner requires an **application** SOAP Header, distinct from a WS-Security Header:

~~~xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:m="urn:example:meta:v1">
  <m:CorrelationId>TRACE-1001</m:CorrelationId>
</soapenv:Header>
~~~

`TRACE-1001` is test data only. Real correlation IDs should be generated or validated at the system's **trust boundary** with character and length constraints; never embed PII or secrets inside them.

### 5.1. Build elements via DOM instead of concatenating XML strings from input

~~~java
package com.example.orders.soap;

import java.io.IOException;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerException;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMSource;

import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

public final class OrderHeaderCallback
        implements WebServiceMessageCallback {

    private static final String META_NS = "urn:example:meta:v1";
    private static final String ACTION =
            "urn:example:orders:v1/GetOrder";

    private final String correlationId;

    public OrderHeaderCallback(String correlationId) {
        if (correlationId == null
                || !correlationId.matches("[A-Za-z0-9-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid correlation ID format");
        }
        this.correlationId = correlationId;
    }

    @Override
    public void doWithMessage(WebServiceMessage message)
            throws IOException, TransformerException {
        if (!(message instanceof SoapMessage soap)) {
            throw new IllegalStateException("SOAP message required");
        }

        soap.setSoapAction(ACTION);

        // Build only an application-owned DOM fragment; do not parse external XML.
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);

        try {
            Document doc =
                    factory.newDocumentBuilder().newDocument();

            Element headerValue = doc.createElementNS(
                    META_NS, "m:CorrelationId");
            headerValue.setAttributeNS(
                    "http://www.w3.org/2000/xmlns/",
                    "xmlns:m", META_NS);
            headerValue.setTextContent(correlationId);
            doc.appendChild(headerValue);

            Transformer transformer =
                    TransformerFactory.newInstance()
                            .newTransformer();

            transformer.transform(
                    new DOMSource(headerValue),
                    soap.getSoapHeader().getResult());
        } catch (ParserConfigurationException ex) {
            throw new IllegalStateException(
                    "Cannot create SOAP header DOM", ex);
        }
    }
}
~~~

**Why use `setTextContent`?** It guarantees proper XML escaping for text values rather than injecting raw input into markup. Here the value is also restricted to an allowed character set. `DOMSource` wraps a **fresh document built by the application** rather than parsing XML from the network, so it is not parsing untrusted XML input.

`SoapHeader#getResult()` exposes a JAXP `Result` sink for writing header content into the SOAP message. Never write an enclosing `<soapenv:Header>...</soapenv:Header>` into this result: the SOAP message factory already manages the SOAP Envelope and Header. The example writes **one child element** `m:CorrelationId` without nesting Headers.

**Compatibility note:** this snippet illustrates one approach with SOAP message factories supporting `SoapHeader#getResult()` and JAXP `Transformer`. Test against your project's **real message factory/version** (SAAJ/Axiom or equivalent), as buffering and transformation capabilities vary.

### 5.2. Invoking the callback from the client

~~~java
Object response = webServiceTemplate.marshalSendAndReceive(
    "https://partner.example.test/soap/orders",
    requestJaxbRoot,
    new OrderHeaderCallback("TRACE-1001"));
~~~

`requestJaxbRoot` is the prepared JAXB request; the callback handles **both `SOAPAction` and the custom header** in a single call. It does not alter the Body structure generated from XSD and does not supply WS-Security signatures.

### 5.3. Headers need their own namespace

| Mistake | Why it is wrong |
|---|---|
| Writing `CorrelationId` without a namespace | Partner may expect `{urn:example:meta:v1}CorrelationId` |
| Using prefix `m` without declaring its URI | Header XML is not namespace-well-formed |
| Setting namespace URI equal to endpoint URL | Changes the header's QName |
| Putting `CorrelationId` inside the SOAP Body | Breaks payload root/structure per XSD |
| Sending credentials/passwords as a custom header | Provides no authentication, integrity, or confidentiality on its own |
| Building XML via string concatenation on input | Risks XML injection or broken escaping |

Use the exact QName from the WSDL/header contract or agreed integration specification. If the partner requires SOAP Headers with `mustUnderstand`, `actor`/`role`, or WS-Addressing, configure them per the **right SOAP version and policy**—never guess these attributes.

## 6. Combining multiple customizations in a single request

Some operations require both `SOAPAction` and metadata headers, while others need only `SOAPAction`. Because `marshalSendAndReceive(...)` takes **a single `WebServiceMessageCallback`** parameter, you cannot pass multiple callbacks as independent arguments; build a **composite callback** or a single callback performing all required steps.

### 6.1. Composite lambda

~~~java
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;

WebServiceMessageCallback callback = message -> {
    if (!(message instanceof SoapMessage soap)) {
        throw new IllegalStateException("SOAP message required");
    }

    soap.setSoapAction("urn:example:orders:v1/GetOrder");

    // Add valid request SOAP headers here.
    // If DOM manipulation is needed, reuse a helper creating headers
    // from validated data—never concatenate raw XML.
};
~~~

To avoid duplicating logic from `OrderHeaderCallback` in section 5, the cleanest approach is keeping all customizations for that operation in one class. Avoid scattering multiple callbacks across different stages, which risks breaking signing order or adding duplicate headers.

### 6.2. Reusing `SoapActionCallback`

If you want to reuse the built-in implementation:

~~~java
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.client.core.SoapActionCallback;

SoapActionCallback action =
        new SoapActionCallback("urn:example:orders:v1/GetOrder");

WebServiceMessageCallback callback = message -> {
    action.doWithMessage(message);

    // Application helper that adds only contract-defined metadata headers.
    // Never construct security tokens manually inside this helper.
    addBusinessMetadataHeader(message, "TRACE-1001");
};
~~~

`addBusinessMetadataHeader(...)` is an **illustrative application helper**. It should perform SOAP Header manipulation similar to section 5, validate inputs and namespaces, and have dedicated tests. This snippet explains composition mechanics rather than providing a standalone compilable Java file.

Note that the callback may run again on each retry attempt if the application uses a retry wrapper, or a fresh callback can be constructed per attempt. Avoid callbacks holding mutable cross-request state like `currentInvoiceId` or `currentToken` inside a singleton.

### 6.3. `SoapActionCallback` vs. custom callbacks

| Need | Suitable choice |
|---|---|
| `SOAPAction` only | `new SoapActionCallback(actionFromWsdl)` |
| `SOAPAction` + 1 metadata header | Composite callback such as `OrderHeaderCallback` |
| Multiple headers under one contract | Helper building each element from QName/schema; one callback |
| WS-Addressing Action/MessageID/ReplyTo | Dedicated WS-Addressing API or framework-supported callback |
| UsernameToken, signatures, encryption | WS-Security interceptor and security policy—**never hand-build XML** |
| HTTP Authorization, proxy, TLS | Message sender/transport or client credential mechanism |
| Reading/transforming SOAP responses | `ClientInterceptor` or appropriate response extractor/handler |

Less customization is usually safer: do not write a custom callback just to set `SOAPAction` when Spring-WS already provides `SoapActionCallback`.

## 7. Configuring JAXB/OXM on `WebServiceTemplate`

In contract-first applications, XSD/WSDL is the source of truth. From the XSD, use XJC/JAXB tooling to generate models or build compatible JAXB root objects. Spring OXM provides `Jaxb2Marshaller` for marshalling and unmarshalling.

### 7.1. Configuration beans

~~~java
package com.example.orders.client;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersClientConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller m = new Jaxb2Marshaller();

        // Package must exist after generating JAXB models from the XSD.
        m.setContextPath("com.example.orders.contract");
        return m;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        return template;
    }
}
~~~

This assumes **version-compatible** Spring Boot/Spring-WS/JAXB runtimes and that package `com.example.orders.contract` contains `ObjectFactory` or required JAXB metadata. Modern Jakarta-based Spring Boot versions typically require JAXB API/runtime under `jakarta.xml.bind.*`; never mix legacy `javax.xml.bind.*` with newer runtimes.

This configuration omits default endpoint URL, HTTP timeouts, TLS truststore, proxy, WS-Security, connection pooling, and retry mechanisms. Do not copy it verbatim to production assuming it is a complete client configuration.

### 7.2. JAXB request: class or `JAXBElement`?

Some XSDs generate classes with `@XmlRootElement`, while others generate `JAXBElement` via `ObjectFactory`. If the root element cannot marshal directly, use the generated factory:

~~~java
// Illustration with generated JAXB types; exact class/method names depend on XJC.
GetOrderRequestType body = new GetOrderRequestType();
body.setOrderId("ORD-1001");

ObjectFactory factory = new ObjectFactory();
JAXBElement<GetOrderRequestType> requestRoot =
        factory.createGetOrderRequest(body);

Object result = webServiceTemplate.marshalSendAndReceive(
        "https://partner.example.test/soap/orders",
        requestRoot,
        new SoapActionCallback("urn:example:orders:v1/GetOrder"));
~~~

This example **only runs** when your schema's XJC output actually generates `GetOrderRequestType` and `createGetOrderRequest(...)` accepting that type. Because the sample XSD in section 3 uses an *anonymous complex type*, codegen may produce a `GetOrderRequest` class carrying `@XmlRootElement` instead of `GetOrderRequestType`. Always inspect **actual generated code** rather than guessing signatures from operation names.

**Key takeaway:** a callback customizes the SOAP message, yet **never fixes a wrong payload root QName** if the marshaller already emitted the global element. Renaming Java methods or wrapper DTOs does not change the wire contract if the emitted XML is unchanged.

### 7.3. Ordering between payload marshalling and callback

During `marshalSendAndReceive`, the request payload is marshalled first and then the callback runs on the outgoing message. Consequently, you can:

- Set `SOAPAction` and add Headers without touching the Body.
- Read contract-allowed metadata if genuinely needed (though avoid parsing/re-serializing the Body merely for logging).
- Add WS-Addressing headers via supported APIs when required per message.

**Do not use a callback to redefine request XML by replacing the DOM Body after JAXB marshalling.** Doing so can break `@XmlRootElement`/JAXB invariants, violate the XSD, or invalidate signatures if security runs at an incompatible stage.

### 7.4. If using `Source` instead of JAXB

Spring-WS also supports `Source`-based call paths with separate overloads accepting payloads and callbacks. Without JAXB, still distinguish:

1. `Source` represents the **XML payload**.
2. `WebServiceMessageCallback` modifies the **message** before sending.
3. The message factory wraps the **SOAP Envelope** and HTTP transport sends the bytes.

Because `sendSourceAndReceive...` overloads differ from `marshalSendAndReceive(...)`, check the exact signatures of your **Spring-WS `WebServiceTemplate` version** and never pass a `Source` into an overload meant for JAXB objects expecting it to marshal properly.

## 8. SOAP Headers and WS-Addressing are not `SOAPAction`

Three easily confused mechanisms:

| Mechanism | Location on wire | Meaning |
|---|---|---|
| SOAPAction (SOAP 1.1) | HTTP header | Action per SOAP 1.1 binding |
| WS-Addressing `wsa:Action` | SOAP Header | Addressing/action per WS-Addressing profile |
| Business header `m:CorrelationId` | SOAP Header | Business metadata defined by a custom contract |

One request can carry **all three**, and their values need not be identical. WSDL, WS-Addressing metadata/policy, and partner docs define their relationship.

### 8.1. WS-Addressing `ActionCallback`

Spring-WS provides `org.springframework.ws.soap.addressing.client.ActionCallback` for configuring WS-Addressing actions through supported APIs:

~~~java
import java.net.URI;
import org.springframework.ws.soap.addressing.client.ActionCallback;

// Illustration: action URI must match the real WS-Addressing contract.
ActionCallback callback =
        new ActionCallback(URI.create("urn:example:orders:v1/GetOrder"));
~~~

`ActionCallback` operates at the WS-Addressing layer and is not synonymous with `SoapActionCallback`. When combining WS-Addressing and SOAPAction on the same client:

- Confirm the WS-Addressing namespace (2005/08 or a legacy profile if the partner uses one).
- Verify `Action`, `To`, `MessageID`, and `ReplyTo` per contract and policy.
- Never hand-inject a string `<wsa:Action>` header just to silence a server error.
- Check consistency between `SOAPAction` and `wsa:Action` **when the partner requires it**; never assume every stack synchronizes them automatically.
- If these headers fall under a WS-Security signature scope, ensure they are created **before signing** per your configuration.

Note: when composing a WS-Addressing callback with another callback, make sure they do not overwrite each other and that the active message factory supports the WS-Addressing profile in use.

### 8.2. Illustrative SOAP Envelope

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:m="urn:example:meta:v1"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:o="urn:example:orders:v1">
  <soapenv:Header>
    <wsa:Action>urn:example:orders:v1/GetOrder</wsa:Action>
    <m:CorrelationId>TRACE-1001</m:CorrelationId>
  </soapenv:Header>
  <soapenv:Body>
    <o:GetOrderRequest>
      <o:orderId>ORD-1001</o:orderId>
    </o:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

This is a **structural example**, not a complete SOAP message satisfying every WS-Addressing or WS-Security policy. Depending on the contract, `wsa:To`, `MessageID`, `ReplyTo`, and security headers may be required. Never assume an enterprise partner will accept this example without reading its WSDL/policy.

## 9. Avoiding mistakes: SOAP Headers, HTTP Headers, and security

A callback touches `WebServiceMessage`. Several requirements belong in **HTTP transport**, not SOAP Headers:

| Requirement | Configuration layer |
|---|---|
| HTTP Basic authentication or bearer token over HTTPS | HTTP message sender / credential mechanism |
| mTLS client certificate | TLS/SSL context, keystore, message sender |
| Truststore and hostname verification | TLS transport policy |
| Proxy, connect timeout, read timeout | HTTP message sender |
| SOAPAction | `SoapActionCallback` or `SoapMessage.setSoapAction` |
| Business SOAP Header | `WebServiceMessageCallback` or SOAP-specific helper |
| WS-Security signature/token/encryption | WSS4J/security interceptor per policy |
| SOAP 1.1/1.2 Content-Type | SOAP message factory + HTTP transport |
| SOAP Fault response interpretation | `WebServiceTemplate` fault handling / `ClientInterceptor` |

**Critical security rule:** manually injecting an XML header named `Authorization` or `UsernameToken` does **not** provide signatures, replay protection, encryption, or key trust. Real WS-SecurityPolicy requires WSS4J or a compatible implementation, configured and tested with the partner's certificates.

### 9.1. Callbacks do not replace XML security

If a callback turns untrusted raw XML into a SOAP header, harden parsers/transformers against XXE, external entities, SSRF, and XML injection. Section 5's example only constructs a fresh DOM from validated text rather than parsing network XML.

When you genuinely must parse XML input:

- Disable unnecessary DTDs and external entities.
- Restrict external access on `TransformerFactory`/`SchemaFactory` per provider.
- Limit size, depth, and element/attribute counts.
- Never allow users to pass arbitrary schema URIs or XPaths that trigger external fetches.
- Use namespace-aware processing and XSD type/field validation.

Do not assume merely "HTML-escaping" a string makes it safe inside a SOAP Header; XML has its own namespace, attribute, character escaping, and schema rules.

### 9.2. WSDL and certificates serve different roles

WSDL describes the SOAP contract; certificates/TLS/WS-Security govern authenticity and exchange security. A client may send a payload QName and SOAPAction that match the WSDL yet still be rejected because:

- The TLS certificate chain is untrusted.
- The certificate hostname fails verification.
- The client failed to present an mTLS certificate.
- The WS-Security timestamp expired or the token is invalid.
- The SOAP signature used the wrong algorithm, reference, or profile.
- The user or service principal lacks authorization for the operation.

Never infer that a callback "configured security" just because it successfully added an XML header or set `SOAPAction`.

## 10. Customizing before signing: avoiding breaking WS-Security

### 10.1. Distinguishing states of a SOAP message

In enterprise systems, an outgoing message typically progresses through these stages:

~~~mermaid
flowchart LR
    M["JAXB marshals Body"] --> C["Callback: SOAPAction + app headers"]
    C --> V["Contract / policy checks"]
    V --> S["WS-Security: sign/encrypt per policy"]
    S --> T["Transport: HTTP/TLS"]
    T --> R["Partner verifies + processes"]
~~~

This is a **desired responsibility diagram**, not a guarantee that every implementation follows the same sign/encrypt/validation sequence. A SecurityPolicy may require sign-then-encrypt, encrypt-then-sign, or protecting specific parts. Rely on your version's WSS4J/security configuration and inspect actual wire messages.

Callbacks typically **prepare required headers before client interceptors process the request** in `WebServiceTemplate`. When signing SOAP Headers or Body, verify the callback completes before signing occurs. If security is attached via another mechanism or custom transport hooks, verify actual execution order.

### 10.2. Changes that can break an XML Signature

| Action | Risk |
|---|---|
| Changing `orderId` inside a signed Body | Digest of the referenced Body changes |
| Changing `amount` from `100.00` to `100` after signing | XSD decimal considers them equal, yet XML Signature verification fails |
| Altering namespace declarations/prefixes/whitespace | May break canonicalization depending on transforms and signed scope |
| Changing `wsu:Id` or moving a referenced element | Verifier may fail to locate the signed part |
| Adding a header inside signed/policy scope after signing | May break digests or violate policy |
| Modifying bytes of a signed MTOM attachment | Signature/attachment integrity fails when covered |
| Adding a header outside signed references | May not break the digest, yet can still violate WS-SecurityPolicy |

XML Signature verifies **referenced data after canonicalization and transforms**, not Java DTO equality. Therefore, callbacks and other interceptors must respect signed parts. Never insert "pretty-print XML" steps after a message has been signed.

### 10.3. Use the proper library for UsernameToken, signatures, and encryption

When the partner requires WS-Security, configure WSS4J and matching policies to handle:

- Private keys, certificates, keystores, and truststores.
- Signed references for SOAP Body/Headers, Timestamps, and protected security headers.
- Signature/encryption algorithms, canonicalization, and timestamp tolerances.
- Replay protection, token validation, and business authorization.
- MTOM/attachment signing when required by policy.

Never write:

~~~java
// NOT how to implement WS-Security:
String xml = "<wsse:UsernameToken><wsse:Password>"
        + rawPassword
        + "</wsse:Password></wsse:UsernameToken>";
~~~

This is an **illustrative anti-pattern**, neither compliant XML nor secure. It invites injection and skips key derivation, nonces, timestamps, and password digests required by the profile. Never log secrets or insert plaintext passwords if policy forbids it.

### 10.4. TLS and WS-Security do not replace each other

- **TLS:** secures the transport link between two connection endpoints; requires certificate chain/hostname validation and optionally mTLS.
- **WS-Security:** protects SOAP message parts across intermediaries via signing/encryption/tokens per policy.
- **Business authorization:** verifies the caller is permitted to execute the operation and access that specific order.

`SOAPAction` and callback-added headers only satisfy protocol/routing needs; they **never prove** the caller is authenticated.

## 11. MTOM, attachments, and callback overhead

SOAP can carry binaries inline as `xs:base64Binary` or via MIME attachments using MTOM/XOP. Because a callback runs on `WebServiceMessage` just before sending, inspecting or mutating the message can affect streaming.

### 11.1. Warning: reading the entire message inside a callback

Here is what **not to do** in a callback sending large files:

~~~java
// Anti-pattern: serializing the entire SOAP message just to log it.
ByteArrayOutputStream buffer = new ByteArrayOutputStream();
message.writeTo(buffer);
logger.debug("SOAP outgoing: {}",
        buffer.toString(StandardCharsets.UTF_8));
~~~

Harms:

1. Allocates extra copies of XML, Base64, or MIME packages on the heap.
2. Defeats streaming or triggers temporary I/O when handling attachments.
3. Exposes PII, SOAP Headers, and tokens/secrets in logs.
4. For single-pass streams, reading/serializing can cause the subsequent send to fail or behave differently.
5. Increases GC, latency, and memory pressure under concurrent load.

Do not claim `writeTo(...)` **always** consumes the stream or **always** breaks signatures: exact behavior depends on the message factory, attachment implementation, and signing timing. Still, it is a high-risk operation to avoid unless strictly needed.

### 11.2. Using `DataHandler` properly

For JAXB models generated from XSDs with `xmime:expectedContentTypes`, some toolchains emit `DataHandler` instead of `byte[]`:

~~~java
import jakarta.activation.DataHandler;
import jakarta.activation.FileDataSource;

// Example only: DTO must expose matching accessor from XJC.
DataHandler pdf =
        new DataHandler(new FileDataSource("sample.pdf"));
uploadRequest.setDocument(pdf);
~~~

This requires trusted file sources, clear stream lifecycles, and properly configured JAXB/MTOM runtimes. Never pass user-supplied file paths directly into `FileDataSource` (avoiding path traversal); verify real MIME types, sizes, file-scanning policies, and cleanup.

Enabling MTOM on `Jaxb2Marshaller`:

~~~java
Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath("com.example.documents.contract");
marshaller.setMtomEnabled(true);
~~~

is **one precondition** for optimized marshalling; it does not guarantee every blob is externalized into a MIME part or that endpoints/gateways support it. To prove it, capture the actual HTTP multipart package and verify bytes and signatures across a real client and server.

### 11.3. Should a callback modify attachments?

Only when required by a specific protocol, supported by the message factory API, and guaranteed that:

- Attachment Content-ID, MIME headers, and XOP references stay consistent.
- Binary bytes match the contract and are untouched after signing.
- If the security policy signs attachments, the required transforms/profiles are supported.
- Limits on **wire bytes** and **decoded bytes** are enforced.
- Streams and temporary files are closed and cleaned up on both success and Fault paths.
- Raw attachments and sensitive filenames are never logged.

A callback adding a correlation ID has no reason to touch attachments. **The less you touch sensitive payloads, the easier it is to preserve performance and integrity.**

## 12. Thread safety, per-request callbacks, and retries

### 12.1. Callbacks should hold immutable state

A `WebServiceTemplate` bean is normally reused across many requests. A callback can be instantiated per call, for example:

~~~java
public Object fetchOrder(
        Object requestRoot, String correlationId) {
    WebServiceMessageCallback callback =
            new OrderHeaderCallback(correlationId);

    return webServiceTemplate.marshalSendAndReceive(
            "https://partner.example.test/soap/orders",
            requestRoot, callback);
}
~~~

`OrderHeaderCallback` keeps `correlationId` in a `final` field validated in the constructor rather than storing a mutable `currentRequestId` on a singleton Spring bean. Under concurrency, this prevents request A from accidentally inheriting request B's ID.

If callbacks share common settings, keep **immutable configuration** (namespace URI, contract SOAPAction, trust policy), while passing per-request metadata per invocation rather than writing to static variables.

### 12.2. Watch out for retries

A retry may **re-invoke the callback** to prepare a fresh request. Do not assume a callback executes only once per business operation if a retry wrapper is present. This matters especially for:

- WS-Addressing `MessageID`: policies may require a distinct message identifier per attempt or specific correlation rules.
- Correlation ID: one business request across multiple attempts must distinguish individual attempts for observability.
- Timestamps/nonces/security tokens: never reuse stale values or violate profile rules.
- Side-effecting SOAP operations like `SubmitPayment`: blind retries can create duplicate transactions.

Design **idempotency keys** and retry policies from the contract—never treat `SOAPAction` or an ad-hoc correlation ID as proof of idempotency.

### 12.3. Callback failures happen before sending

If `doWithMessage(...)` throws an exception, the request may abort **before transport sends anything**. Applications should distinguish:

- Callback/serialization failure: client-side config or data issue; do not assume the partner received it.
- Connection/TLS failure: may not have reached the server or connected only partially, depending on timing.
- Response timeout: uncertain whether the server executed the operation.
- SOAP Fault: partner processed the request at the SOAP layer and returned a Fault; inspect fault code/detail per policy.

Never log the raw SOAP Body inside a `catch` block just to investigate a callback exception; controlled operation codes, exception categories, and correlation/tracing IDs are usually enough to start diagnosing.

## 13. SOAP Faults, exceptions, and responses do not pass through the request callback

`WebServiceMessageCallback#doWithMessage` processes **outgoing requests only**. It is not a hook for receiving SOAP Faults or modifying incoming responses.

### 13.1. Sample SOAP Fault

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Request validation failed</faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
~~~

This is a **SOAP 1.1 illustration**, without `Detail` or a modeled fault; SOAP 1.2 uses a different Fault structure. Partners choose fault codes, reasons, and details per the agreed WSDL/profile.

In Spring-WS, `WebServiceTemplate` handles fault detection; applications typically catch `SoapFaultClientException` and separate it from transport exceptions, marshalling errors, and callback failures:

~~~java
try {
    Object response = webServiceTemplate.marshalSendAndReceive(
            endpointUri,
            requestRoot,
            new SoapActionCallback(action));

    // Convert JAXB response per contract model.
    return response;
} catch (SoapFaultClientException ex) {
    // Do not log verbatim faultstring/detail if the partner might
    // include sensitive data or caller-controlled content.
    throw new PartnerSoapCallException(
            "Partner returned a SOAP Fault", ex);
}
~~~

`PartnerSoapCallException` is an **application-defined exception**; `endpointUri` and `action` must be real configured values. This snippet shows a handling boundary, not complete retry/error mapping. Never treat every SOAP Fault as retryable.

### 13.2. `ClientInterceptor` vs. callbacks for observing responses

When measuring latency, classifying SOAP Faults, or emitting client metrics, `ClientInterceptor` exposes hooks for request, response, and fault. Still:

- Interceptor logging must also remain **metadata-only** by default.
- Avoid parsing the whole response just for metrics when fault categories or protocol metadata already exist.
- Ensure WS-Security response verification runs before trusting sensitive data.
- Some transport/TLS failures happen before any SOAP response exists for an interceptor to inspect.
- Interceptors do not replace schema validation or service-layer business error handling.

**Conclusion:** callbacks prepare outgoing messages; interceptors and fault handlers manage cross-cutting or response/fault concerns within their respective scopes.

## 14. Common mistakes and identifying root causes

| Symptom | Likely cause | Check first |
|---|---|---|
| WSDL downloads, yet SOAP POST is rejected | Wrong SOAPAction, wrong payload QName, wrong SOAP version | Compare WSDL binding, Body root, Content-Type |
| SOAPAction sent, yet server says "no endpoint" | Server routes by `@PayloadRoot` or WS-Addressing Action | Actual QName / WS-A action |
| SOAP Header element present, yet partner ignores it | Wrong namespace URI/QName, wrong Header/Body level, wrong `mustUnderstand` | Capture actual Envelope, check WSDL/header contract |
| Header XML not well-formed | Unescaped string concatenation, undeclared prefix | Use DOM/JAXB with namespace-aware APIs |
| Signed message rejected for signature failure | Another callback/interceptor altered a signed part, wrong order | Inspect security references and callback/interceptor order |
| Fails only on SOAP 1.2 | Envelope and media type/action out of sync | Message factory and WSDL binding |
| Small requests work, large MTOM fails | Buffering, single-read stream, attachment references/limits | MIME package/Content-ID, memory/disk usage |
| Callback writes header, yet HTTP Basic auth returns 401 | Confused SOAP Header with HTTP `Authorization` | Message sender credentials and TLS |
| TLS handshake fails before SOAP | Truststore/keystore/hostname/mTLS issue | Transport/certificates, not `SOAPAction` |
| JAXB marshal error | Missing root element, wrong package, or javax/jakarta mismatch | Generated model, `JAXBElement`, marshaller |
| SOAP Fault detail leaks secret in logs | Exception logger dumps raw response | Redact per policy or log fault category |
| Retries duplicate operations | Missing idempotency or timeout mistaken for "unprocessed" | Business operation semantics and request keys |

### 14.1. Layered diagnostic workflow

~~~mermaid
flowchart TD
    A["Call marshalSendAndReceive"] --> B{"JAXB marshalled?"}
    B -->|No| C["JAXB root / context path / type"]
    B -->|Yes| D{"Callback succeeded?"}
    D -->|No| E["SOAP message type / DOM / header / action"]
    D -->|Yes| F{"Transport connected?"}
    F -->|No| G["URL, DNS, proxy, TLS, auth, timeout"]
    F -->|Yes| H{"Partner returned SOAP Fault?"}
    H -->|Yes| I["Binding/action/QName, XSD, WS-Security, business"]
    H -->|No| J["Unmarshal response / validate business result"]
~~~

Record **operation code, attempt number, phase, and error category** rather than dumping raw SOAP messages at every step. A valid WSDL file or a standalone HTTP 200 is not enough to prove contract and business correctness.

## 15. Testing callbacks on the client

Good tests prove that **the actual outgoing message** carries the right `SOAPAction`, Header QName/content, and XSD payload—not merely that the callback constructor runs without throwing.

### 15.1. Using `MockWebServiceServer`

Spring-WS test support provides `org.springframework.ws.test.client.MockWebServiceServer`, which intercepts a `WebServiceTemplate` call to inspect the outgoing request message and return a stub response without network calls.

Example illustrating how to assert **`SOAPAction` and header presence** (requires `spring-ws-test` in test scope, real JAXB models, and a configured `WebServiceTemplate`):

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import java.util.Iterator;
import javax.xml.namespace.QName;

import org.junit.jupiter.api.Test;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

class OrderHeaderCallbackTest {

    @Test
    void sendsExpectedSoapActionAndHeader() {
        WebServiceTemplate template = configuredTemplate();
        MockWebServiceServer server =
                MockWebServiceServer.createServer(template);

        server.expect((WebServiceMessage requestMessage) -> {
            assertInstanceOf(SoapMessage.class, requestMessage);
            SoapMessage soap = (SoapMessage) requestMessage;

            assertEquals(
                "urn:example:orders:v1/GetOrder",
                soap.getSoapAction());

            QName expected = new QName(
                "urn:example:meta:v1", "CorrelationId");

            boolean found = false;
            Iterator<SoapHeaderElement> headers =
                    soap.getSoapHeader().examineAllHeaderElements();

            while (headers.hasNext()) {
                if (expected.equals(headers.next().getName())) {
                    found = true;
                }
            }
            assertTrue(found, "CorrelationId header is missing");
        }).andRespond(withPayload(new StringSource("""
            <o:GetOrderResponse xmlns:o="urn:example:orders:v1">
              <o:orderId>ORD-1001</o:orderId>
              <o:status>PROCESSING</o:status>
            </o:GetOrderResponse>
            """)));

        Object request = generatedJaxbRequest("ORD-1001");
        template.marshalSendAndReceive(
                "https://partner.example.test/soap/orders",
                request,
                new OrderHeaderCallback("TRACE-1001"));

        server.verify();
    }

    // configuredTemplate() and generatedJaxbRequest() are helpers
    // the application provides from its real XSD/JAXB model and config.
}
~~~

This test will not compile standalone without `configuredTemplate()` and `generatedJaxbRequest()`. Those helpers avoid coupling the lesson to one specific XJC output. `MockWebServiceServer` attaches to `WebServiceTemplate` without performing real TLS/HTTP traffic, so it **does not** prove mTLS, proxies, Content-Type, or WS-Security interoperability.

For custom SOAP headers, also assert the **content** of `CorrelationId` and child namespaces, not just element presence. Write a custom `RequestMatcher` using namespace-aware XPath or traverse the SOAP Header DOM via your message factory API. Avoid comparing raw XML strings based on prefix `m`, since prefixes can change while the QName stays valid.

### 15.2. Testing `SoapActionCallback` alone

If an operation only needs an action:

~~~java
MockWebServiceServer server =
        MockWebServiceServer.createServer(template);

server.expect(message -> {
    SoapMessage soap = (SoapMessage) message;
    assertEquals("urn:example:orders:v1/GetOrder",
                 soap.getSoapAction());
}).andRespond(withPayload(new StringSource("""
    <o:GetOrderResponse xmlns:o="urn:example:orders:v1">
      <o:orderId>ORD-1001</o:orderId>
      <o:status>PROCESSING</o:status>
    </o:GetOrderResponse>
    """)));

template.marshalSendAndReceive(
        "https://partner.example.test/soap/orders",
        generatedJaxbRequest("ORD-1001"),
        new SoapActionCallback("urn:example:orders:v1/GetOrder"));

server.verify();
~~~

This snippet belongs inside a configured test class reusing imports from section 15.1. It verifies the client sets SOAPAction on the `SoapMessage` seen by the mock server, but does not replace live tests verifying how the HTTP sender formats the wire header.

### 15.3. Integration testing over real HTTP

An integration environment test should inspect:

| Layer | What to observe |
|---|---|
| HTTP URL | POST reaches the exact endpoint, path, and proxy rewrites |
| SOAP version | Envelope namespace and HTTP media type match |
| SOAPAction | Wire header value matches WSDL binding |
| Business Header | Single `{urn:example:meta:v1}CorrelationId` element, right text, properly escaped |
| WS-Addressing | `wsa:Action`/`To`/`MessageID` match contract when required |
| SOAP Body | `GetOrderRequest` root QName and `orderId` conform to XSD |
| WS-Security | Signatures/tokens/timestamps/attachments verify cleanly |
| TLS | Certificate chain, hostname verification, mTLS if required |
| Response | Response JAXB unmarshals and passes business validation |
| Fault | Returns profile-compliant SOAP Fault on invalid requests |
| Logging | No raw SOAP Body/Header, secrets, or attachments exposed |

To inspect real wire HTTP/SOAP traffic, use a test server with matching TLS/SOAP bindings, test-environment instrumentation, or a partner-provided sandbox. When saving fixtures, use **synthetic values** with zero real secrets. Mock tests can pass while a production gateway still blocks WS-Addressing Headers, MIME multipart requests, or TLS certificates.

### 15.4. Testing invalid headers and actions

Include negative cases:

- Wrong header namespace URI with matching local name → must not be accepted as valid.
- Missing header or duplicate `CorrelationId` when contract specifies exactly one → handle error.
- `SOAPAction` mismatching WSDL binding → receiver rejects or routes differently depending on stack.
- Body root QName v1/v2 mismatching operation → mapping/XSD failure.
- Header containing `&` or `<` in business values where allowed → XML must escape properly.
- `mustUnderstand` header unsupported by target service → handled per SOAP version/profile.
- WS-Addressing Action differing from SOAPAction when policy requires consistency → detected.
- Valid signature followed by header mutation → verifies integrity/reference protection.
- Large MTOM attachment paired with raw XML logging callback → tests memory leaks/stream consumption in sandbox.
- Retrying after timeout once partner processed request → tests idempotency and no duplicate side effects.

No single fixed HTTP status covers all of these failures; observe actual SOAP Faults, transport behavior, and WSDL/policy rules on both sides.

## 16. Real-world scenario: integrating multiple SOAP partners

### 16.1. Context

A Java application calls two systems:

- **Partner A:** SOAP 1.1, WSDL requires `SOAPAction` `urn:partner-a:orders:GetOrder` and Header `a:CorrelationId`.
- **Partner B:** SOAP 1.2, WS-Addressing Action, signs SOAP Body and a SOAP Header under WS-SecurityPolicy, and requires mTLS.

Both expose an "order lookup" business request, yet **you cannot reuse the same XML callback**, message factory, or client settings across them.

A clean design:

~~~mermaid
flowchart TB
    Service["OrderIntegrationService"]
    Service --> A["Partner A client adapter"]
    Service --> B["Partner B client adapter"]
    A --> A1["JAXB model + WebServiceTemplate A"]
    A1 --> A2["SoapActionCallback / business header"]
    A2 --> A3["SOAP 1.1 sender + HTTPS"]
    B --> B1["JAXB model + WebServiceTemplate B"]
    B1 --> B2["WS-Addressing callback + WS-Security interceptor"]
    B2 --> B3["SOAP 1.2 sender + mTLS"]
~~~

Required decisions:

1. **Separate contracts:** maintain each partner's WSDL/XSD/version and message policies.
2. **Separate client beans:** dedicated message factories, marshallers, interceptors, and message senders.
3. **Operation-scoped callbacks:** set only contract-required headers; never copy Partner A headers to Partner B.
4. **Security:** sign/encrypt per B's policy, protect certificates/private keys, and support rotation.
5. **Error mapping:** translate each partner's SOAP Faults into a stable internal error model without leaking raw Faults.
6. **Tests:** capture wire requests from both clients and run independent client/server interoperability tests.

### 16.2. Why not handle everything in one giant callback?

A single callback inspecting partner URIs, switching SOAP versions, adding headers, building UsernameTokens, rewriting Bodies, and handling retries will:

- Blur payload, transport, and security responsibilities.
- Make unit tests hard to isolate from WSDL specifics.
- Invite namespace and WS-Addressing Action bugs.
- Risk executing security steps in the wrong order.
- Increase the risk of logging secrets or buffering huge documents in memory.
- Complicate versioning whenever one partner changes its policy.

Prefer **separately configured client adapters**, small callbacks, and specialized interceptors/transport/security components. While you can share a clean Java interface at the domain layer, the SOAP contract layer must respect each partner's differences.

## 17. Hands-on exercises with answers

### Exercise 1 — Choosing an extension point

An operation only requires `SOAPAction="urn:orders:GetOrder"`. Should you write a 100-line custom callback class?

**Answer:** No. Use `SoapActionCallback` with the action from the WSDL binding. Write a custom callback only when you have requirements not covered by built-in callbacks.

### Exercise 2 — Wrong header QName due to missing namespace

Client sends:

~~~xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <CorrelationId>TRACE-1001</CorrelationId>
</soapenv:Header>
~~~

The partner expects `{urn:example:meta:v1}CorrelationId`. What is wrong?

**Answer:** The outgoing header has no namespace. You must create the child element with the exact QName using `createElementNS` or equivalent XML marshalling rather than matching only the local name.

### Exercise 3 — `SOAPAction` vs. WS-Addressing

The client sets `SoapActionCallback`, yet the partner reports a missing `wsa:Action`. Is there a contradiction?

**Answer:** No. `SOAPAction` belongs to the SOAP 1.1 HTTP binding, whereas WS-Addressing Action is a SOAP Header under the WS-Addressing profile. You may need `ActionCallback` or corresponding WS-Addressing configuration per the contract.

### Exercise 4 — Distinguishing SOAP Header from HTTP `Authorization`

The client adds `<Authorization>Bearer ...</Authorization>` to the SOAP Header, yet the server still returns HTTP 401. Why?

**Answer:** HTTP `Authorization` is an HTTP transport header managed by the transport/credential layer. Adding a custom SOAP Header neither replaces it nor constitutes valid WS-Security authentication.

### Exercise 5 — Header mutated after signing

The client signs the SOAP Body and header, and a subsequent interceptor normalizes the correlation ID value. Will the signature remain valid?

**Answer:** Likely not. If that header is part of the signed references, changing its text node breaks the digest. Complete all header creation and normalization **before signing** and verify with real signature validation tests.

### Exercise 6 — SOAP 1.2

An application updates `SOAPAction` yet keeps a SOAP 1.1 Envelope and `Content-Type: text/xml`. The partner accepts only SOAP 1.2. Is that enough?

**Answer:** No. Configure the SOAP message factory/binding and transport for SOAP 1.2, including the 1.2 Envelope namespace, Content-Type, and profile-compliant action semantics.

### Exercise 7 — JAXB request class fails to marshal

XJC generates `GetOrderRequestType` and `ObjectFactory#createGetOrderRequest(...)`, yet the client passes the type instance straight into `marshalSendAndReceive`. What is wrong?

**Answer:** A complex type class is not automatically a root element; wrap it in the corresponding `JAXBElement` or use the proper XSD-generated root model. `SoapActionCallback` cannot fix a missing JAXB root.

### Exercise 8 — MTOM impacted by a debug callback

A callback serializes an entire 30 MiB SOAP request into a `ByteArrayOutputStream` for logging. Production suffers OOM errors and attachment reads fail. What should be done?

**Answer:** Remove raw payload logging; never buffer entire messages/attachments just for tracing. Measure memory/temp disk usage, verify MTOM bytes/checksums, and inspect message factory/stream lifecycle behavior.

### Exercise 9 — Retries and idempotency

`SubmitPayment` times out. The client automatically retries with the same correlation ID without an idempotency contract. Is this safe?

**Answer:** No, you cannot assume it is safe. A timeout does not prove the server failed to complete the payment. You need an agreed idempotency key/policy, status query capability, and controlled retries; a correlation ID is not automatically an idempotency key.

### Exercise 10 — Are callback tests sufficient?

A unit test constructs `new OrderHeaderCallback("TRACE-1001")` and sees no exception. Does that prove the SOAP request is valid?

**Answer:** Not yet. Use `MockWebServiceServer` or a message factory to verify `SOAPAction`, Header QName/text, and payload. Also test HTTP/TLS/WS-Security/MTOM against a real compatible server or client.

## 18. Final checklists and decision table

### When writing a callback

- [ ] Identify `SOAPAction` and SOAP Header requirements from the real WSDL/policy.
- [ ] Choose `SoapActionCallback` when only setting the action.
- [ ] Use `WebServiceMessageCallback` for per-call outgoing message customization.
- [ ] Cast to `SoapMessage` only when the message factory actually creates SOAP messages.
- [ ] Create SOAP Header children with the right QName/namespace; never nest Envelope/Header.
- [ ] Never concatenate raw XML from untrusted input; use DOM/JAXB with proper escaping.
- [ ] Keep callbacks free of mutable cross-request shared state.
- [ ] Do not alter a JAXB-marshalled SOAP Body without contract justification and tests.
- [ ] Never assume a callback handles responses or Faults.

### When integrating enterprise systems

- [ ] Align SOAP 1.1/1.2, Content-Type, SOAPAction, and WS-Addressing consistently.
- [ ] Place HTTP credentials, mTLS, proxies, timeouts, and hostname verification in the transport layer.
- [ ] Let a dedicated security stack handle WS-Security tokens/signatures/encryption.
- [ ] Ensure callbacks create headers before signing in verified execution order.
- [ ] Never alter signed references or attachments after signing.
- [ ] Configure XML parser/transformer security and resource limits.
- [ ] Never log SOAP Bodies, SOAP Headers, credentials, private keys, or MIME attachments.
- [ ] Enforce controlled retries and idempotency for side-effecting operations.
- [ ] Handle SOAP Faults per profile without echoing or logging sensitive details.
- [ ] Maintain clear client adapters/configurations per partner and contract version.

### When testing

- [ ] `MockWebServiceServer` verifies outgoing `SOAPAction` and Header QNames.
- [ ] Test header values, differing prefixes sharing the same namespace, and character escaping.
- [ ] Test JAXB payload roots, schemas, and real WSDL operations.
- [ ] Test SOAP Faults separately from transport and callback errors.
- [ ] Test WS-Addressing Action, Timestamps, and valid/invalid signatures.
- [ ] Test MTOM/XOP bytes and memory behavior for large documents.
- [ ] Test HTTP/TLS/mTLS against real or representative endpoints.
- [ ] Verify logs/traces contain no synthetic secrets across success, fault, and timeout paths.
- [ ] Test retries, concurrency, and regressions when upgrading Spring-WS/JAXB.

| Question | Choice |
|---|---|
| Need only to set `SOAPAction`? | `SoapActionCallback` |
| Need a business SOAP Header on one call? | `WebServiceMessageCallback` |
| Need policy-defined WS-Addressing? | `ActionCallback` / appropriate addressing API |
| Need signatures/encryption? | WS-Security / WSS4J interceptor |
| Need HTTP auth, TLS, and timeouts? | Message sender / transport |
| Need to inspect responses or SOAP Faults? | `ClientInterceptor` / fault handling |
| Need XSD-compliant request/response objects? | JAXB/OXM + validation |

**Remember:** `WebServiceMessageCallback` is the hook for **customizing a `WebServiceMessage` before sending**, ideal for per-request `SOAPAction` and SOAP Headers. It does not replace JAXB, establish security policies, or handle transport and response Faults. A reliable Spring-WS client starts from **XSD/WSDL as the contract**, uses small callbacks, preserves signing order, protects sensitive data, and validates against real messages.
