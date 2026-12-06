# Choosing the Message Factory SOAP Version and Checking the Corresponding Content-Type

## 1. Real-world scenario: valid XML, yet the partner still rejects requests

A team builds an order-lookup service using **Spring Web Services (Spring-WS)** following a **contract-first** approach. The XSD declares `GetOrderRequest` and `GetOrderResponse`, JAXB generates the Java classes properly, and the endpoint already has `@PayloadRoot`. Requests from an internal SOAP client succeed, yet an ERP partner reports an error during integration:

```text
HTTP/1.1 415 Unsupported Media Type
Content-Type: text/plain

Unsupported SOAP media type
```

On another test run, the server returns a SOAP Fault indicating the Envelope version is not supported. Notably, the business data `orderId` and the namespace of `GetOrderRequest` are both correct. The issue lies in the **SOAP protocol version and HTTP transport headers**, which are determined by the SOAP binding and message factory configuration.

For the exact same operation, the following two request styles can carry the same payload while belonging to two different SOAP versions:

- **SOAP 1.1**: Envelope has namespace `http://schemas.xmlsoap.org/soap/envelope/`, HTTP `Content-Type` is typically `text/xml`, and per the SOAP 1.1 HTTP binding there is a `SOAPAction` header.
- **SOAP 1.2**: Envelope has namespace `http://www.w3.org/2003/05/soap-envelope`, HTTP `Content-Type` is typically `application/soap+xml`; the action may appear as an `action` parameter on the media type per the binding.

In the **SPRING_WEB_SERVICES** module, this lesson belongs to the **Server Configuration** chapter: selecting the right SOAP version on `SaajSoapMessageFactory`, reconciling HTTP `Content-Type` with Envelope and WSDL, configuring endpoints/clients, and testing over real transport. This is the basis for properly handling SOAP Faults, interceptors, JAXB, XML security, WS-Security, certificates, and enterprise interoperability.

**After this lesson, you will be able to:**

1. Identify SOAP 1.1 and SOAP 1.2 by namespace, media type, action, and Fault structure.
2. Configure `SaajSoapMessageFactory` in Spring-WS for the agreed version.
3. Explain why `@Endpoint`/JAXB do not decide the SOAP version on their own.
4. Inspect HTTP requests/responses directly, including parameterized `Content-Type` and MTOM cases.
5. Diagnose mismatches among SOAP Envelope, factory, WSDL binding, gateway, and SOAP client.

## 2. Four layers that must align

For a SOAP request to be processed reliably, check **four perspectives**:

| Layer | Information to reconcile | Example |
|---|---|---|
| **Contract** | Does the WSDL binding advertise SOAP 1.1 or 1.2, and what are the operation and action? | `soap:binding` or `soap12:binding` |
| **Message** | Do the `Envelope` namespace and `Fault` format match the version? | `http://www.w3.org/2003/05/soap-envelope` |
| **HTTP transport** | Are `Content-Type`, `charset`/`action` parameters, and `SOAPAction` compatible with the binding? | `application/soap+xml; charset=utf-8` |
| **Spring-WS runtime** | Which configuration are the message factory, dispatcher, and client template actually using? | `SaajSoapMessageFactory#setSoapVersion(SoapVersion.SOAP_12)` |

```mermaid
flowchart TD
    W["WSDL: operation and SOAP binding"] --> H["Client emits HTTP Content-Type/action"]
    W --> E["Client builds Envelope with right SOAP version"]
    H --> T["Servlet / transport"]
    E --> T
    T --> F["SaajSoapMessageFactory: parses SOAP message"]
    F --> V["Interceptors: security / schema"]
    V --> P["@PayloadRoot: selects payload by QName"]
    P --> J["JAXB ↔ application service"]
    J --> R["SOAP response / Fault"]
```

For a valid SOAP message, `MessageDispatcherServlet` receives the HTTP request and uses Spring-WS infrastructure to create/read the message, dispatch to the endpoint, and write the response. If the media type or Envelope is incompatible with the parser, an error can occur **before `@PayloadRoot` is ever reached**.

**Key distinction:** `SaajSoapMessageFactory` chooses the SOAP representation and version for messages; it **does not replace publishing the WSDL, XSD validation, JAXB mapping, or business authorization**. Those responsibilities belong to separate components.

## 3. How do SOAP 1.1 and SOAP 1.2 differ?

### 3.1. Core comparison table

| Criterion | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Typical HTTP media type | `text/xml` | `application/soap+xml` |
| HTTP `SOAPAction` | Defined in the SOAP 1.1 HTTP binding | Not the equivalent standard action mechanism in the SOAP 1.2 HTTP binding |
| Action at HTTP layer | `SOAPAction: "urn:example:orders:GetOrder"` | Typically via `action="urn:example:orders:GetOrder"` in `Content-Type` |
| Basic SOAP Fault | `Client`, `Server`, `faultstring`, `detail` | `Sender`, `Receiver`, `Reason`, `Detail` |
| Common WSDL 1.1 SOAP extension | `http://schemas.xmlsoap.org/wsdl/soap/` | `http://schemas.xmlsoap.org/wsdl/soap12/` |
| Switching between versions | Not directly compatible just by changing one HTTP header | Must align Envelope, binding, message factory, and Fault behavior |

The values in the table describe **SOAP over HTTP without complex MIME packaging**. When using MTOM/XOP or SOAP attachments, the outer HTTP `Content-Type` can be `multipart/related`; you must inspect the root MIME part's media type and associated parameters.

### 3.2. SOAP 1.1 Envelope

```xml
<soap11:Envelope
    xmlns:soap11="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soap11:Header/>
  <soap11:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soap11:Body>
</soap11:Envelope>
```

A simple HTTP request:

```http
POST /ws HTTP/1.1
Host: orders.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"

<soap11:Envelope xmlns:soap11="http://schemas.xmlsoap.org/soap/envelope/"
                 xmlns:ord="urn:example:orders:v1">
  <soap11:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soap11:Body>
</soap11:Envelope>
```

`SOAPAction` here is an **example** value and must match the binding and partner agreement. The SOAP 1.1 HTTP binding defines this header; the value may be a URI, an empty string, or a specific usage per the WSDL. Never assign an arbitrary URI assuming every client treats it identically.

### 3.3. SOAP 1.2 Envelope

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="urn:example:orders:v1">
  <env:Header/>
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

HTTP request with the same payload in SOAP 1.2:

```http
POST /ws HTTP/1.1
Host: orders.example.org
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:GetOrder"

<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:ord="urn:example:orders:v1">
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

In SOAP 1.2, `action` is a **media type parameter** when used per the corresponding binding; do not blindly carry over SOAP 1.1's HTTP `SOAPAction`. Some legacy systems have non-standard action header requirements, in which case document that as a **partner interoperability convention** with dedicated tests.

**Important:** the business element `{urn:example:orders:v1}GetOrderRequest` can be identical across both messages. SOAP version is determined by the **Envelope and binding**, not the operation name or the Java request type.

### 3.4. Media type matching is not an exact whole-string comparison

Both forms below carry the SOAP 1.2 media type:

```text
application/soap+xml
application/soap+xml; charset=UTF-8; action="urn:example:orders:GetOrder"
```

Thus, writing a proxy rule `Content-Type == "application/soap+xml"` as a full-string equality check can reject valid requests carrying `charset` or `action`. Parse **media type and parameters** per HTTP rules; type/subtype and parameter names should not be treated as arbitrarily case-sensitive.

Similarly, `text/xml; charset=utf-8` is still media type `text/xml`. However, **`text/xml` and `application/soap+xml` are not equivalent**, even when the business payload is identical.

## 4. How does `SaajSoapMessageFactory` choose the SOAP version?

SAAJ (SOAP with Attachments API for Java) provides `SOAPMessage`, `SOAPPart`, `SOAPEnvelope`, `SOAPHeader`, and `SOAPBody`. Spring-WS uses `SaajSoapMessageFactory` as a bridge to the SAAJ API; the factory creates and parses messages using a compatible SAAJ provider.

Components to remember:

| Component | Role |
|---|---|
| `SoapVersion.SOAP_11` / `SoapVersion.SOAP_12` | Constants specifying the desired SOAP version in Spring-WS |
| `SaajSoapMessageFactory` | Spring-WS message factory implementation backed by SAAJ |
| `jakarta.xml.soap.MessageFactory` | Underlying Jakarta SAAJ factory used by Spring-WS |
| `SaajSoapMessage` | Spring-WS wrapper around `SOAPMessage` |
| `MessageDispatcherServlet` | Server-side receiver for SOAP over HTTP |
| `WebServiceTemplate` | Client-side coordinator for SOAP requests/responses |

In modern Jakarta-based Spring-WS, the SAAJ API lives in `jakarta.xml.soap.*`. Do not mix `javax.xml.soap.*` classes from older stacks with new Jakarta dependencies. A successful compile does not guarantee a consistent runtime provider; inspect the dependency tree when upgrading Spring Boot/Spring-WS.

### 4.1. Configuring a SOAP 1.1 factory

Spring Boot / Spring-WS example on the Jakarta stack:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class SoapServerMessageConfiguration {

    @Bean(name = "messageFactory")
    public SaajSoapMessageFactory messageFactory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }
}
```

Spring manages bean lifecycle, including factory initialization via framework callbacks. If instantiating a factory outside a Spring container, ensure the corresponding initialization step (such as `afterPropertiesSet()`) is called before use per the implementation's contract.

### 4.2. Configuring a SOAP 1.2 factory

If partners and the WSDL have agreed on SOAP 1.2, switch the version in configuration:

```java
@Bean(name = "messageFactory")
public SaajSoapMessageFactory messageFactory() {
    SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
    factory.setSoapVersion(SoapVersion.SOAP_12);
    return factory;
}
```

This is a **message version configuration**, not a switch that transforms the entire contract automatically:

- The WSDL binding must advertise SOAP 1.2.
- Clients must generate SOAP 1.2 Envelope namespaces and send the matching media type.
- Faults and interceptors must use APIs compatible with the version.
- Gateways/proxies must allow `application/soap+xml` and required parameters.
- Partner SOAP clients must genuinely support SOAP 1.2.

**Do not treat this setting as automatic SOAP 1.1/1.2 negotiation.** A `SaajSoapMessageFactory` instance set to SOAP 1.2 is normally meant to handle SOAP 1.2 messages; if you need to support both versions concurrently, design cleanly at the binding/endpoint/dispatch layer or use a framework-supported architecture and test thoroughly. Never rely on undocumented provider behavior.

### 4.3. Pointing to the exact bean the servlet uses

With Spring-WS, `MessageDispatcherServlet` must use the intended message factory from the Spring application context. The bean name `messageFactory` is a common convention the servlet looks up in its context. Still, the exact lookup depends on servlet configuration, context, and Spring Boot version.

For example, if the project chooses manual servlet registration:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
public class SoapServletConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> soapServlet(
            ApplicationContext context) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

Before using this, check whether **Spring Boot auto-configuration** for your active version already registers the servlet and message factory. If suitable auto-configuration is active, do not create a duplicate servlet mapped to `/ws/*`. Renaming the bean or declaring multiple factories without wiring the right one to the servlet can leave the server using a different version than expected.

## 5. WSDL binding configuration must align with the factory

In contract-first, `SaajSoapMessageFactory` **does not generate the WSDL**. XSD defines payloads; WSDL defines operations, messages, SOAP bindings, and access addresses. Two common approaches exist:

1. **Static WSDL:** manage an approved WSDL file and publish it via `SimpleWsdl11Definition`, preserving bindings and actions signed off by partners.
2. **WSDL generated from XSD:** use `DefaultWsdl11Definition`, configure the needed rules, and inspect the actual generated WSDL. Convention-based element names like `GetOrderRequest`/`GetOrderResponse` can produce the `GetOrder` operation.

### 5.1. WSDL 1.1 extension for SOAP 1.1

Snippet illustrating the **binding section** (not a complete WSDL):

```xml
<wsdl:binding name="OrdersSoap11Binding" type="tns:OrdersPort">
  <soap:binding style="document"
                transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="GetOrder">
    <soap:operation soapAction="urn:example:orders:GetOrder"/>
    <wsdl:input>
      <soap:body use="literal"/>
    </wsdl:input>
    <wsdl:output>
      <soap:body use="literal"/>
    </wsdl:output>
  </wsdl:operation>
</wsdl:binding>
```

This assumes `xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"`, `xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"`, and `tns` is the published WSDL's namespace. `style="document"` and `use="literal"` are the standard binding style in contract-first Spring-WS design.

### 5.2. WSDL 1.1 extension for SOAP 1.2

Similarly, with the SOAP 1.2 extension namespace:

```xml
<wsdl:binding name="OrdersSoap12Binding" type="tns:OrdersPort">
  <soap12:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="GetOrder">
    <soap12:operation soapAction="urn:example:orders:GetOrder"/>
    <wsdl:input>
      <soap12:body use="literal"/>
    </wsdl:input>
    <wsdl:output>
      <soap12:body use="literal"/>
    </wsdl:output>
  </wsdl:operation>
</wsdl:binding>
```

The `soap12` namespace here is `http://schemas.xmlsoap.org/wsdl/soap12/`, not the SOAP 1.2 Envelope namespace. WSDL describes a SOAP 1.2 binding using this extension; the corresponding HTTP media type for plain SOAP XML remains `application/soap+xml`.

**Common mistake:** the server switches to SOAP 1.2 while the WSDL still advertises SOAP 1.1; clients generating stubs from the WSDL build Envelopes and HTTP headers for the old binding. Runtime returns version mismatches even though `@Endpoint` and JAXB are both right.

### 5.3. Inspect the final WSDL rather than only configuration code

Behind a proxy or API gateway, fetch the WSDL from the exact URL partners use and verify:

- `wsdl:binding` uses the right SOAP extension and document/literal policy.
- `wsdl:operation` specifies the agreed action.
- `wsdl:service/wsdl:port` references the right binding.
- `soap:address`/`soap12:address` publishes the right public HTTPS host and path.
- Any `xsd:import`/`xsd:include` is reachable by authorized consumers.
- Security metadata and fault contracts are fully represented if required by the system.

`setTransformWsdlLocations(true)` helps adjust addresses in the WSDL based on the request, yet forwarded headers and reverse proxy settings must be verified. It does not automatically guarantee every environment produces valid URLs.

## 6. `Content-Type` and `SOAPAction` at the HTTP layer

### 6.1. Request and response Content-Type

The client must send HTTP requests with a content type matching the binding and serialized payload. The server must return HTTP responses with a consistent content type and Envelope. For example:

```text
SOAP 1.1 request:  Content-Type: text/xml; charset=utf-8
SOAP 1.1 response: Content-Type: text/xml; charset=utf-8

SOAP 1.2 request:  Content-Type: application/soap+xml; charset=utf-8
SOAP 1.2 response: Content-Type: application/soap+xml; charset=utf-8
```

These are **common reference formats**, not a claim that every implementation prints parameters in the exact same order or casing. When checking, parse the media type and verify the SOAP version; actual `charset` must match the XML encoding.

**Why check the response too?** A server might accept SOAP 1.2 while a downstream proxy or adapter still emits a `text/xml` response. A SOAP 1.2 client can treat that as an invalid media type or fail parsing. Testing requests one-way is not enough for integration.

### 6.2. Action is not a Java method name

For example, WSDL operation `GetOrder` maps to `@PayloadRoot(namespace = "...", localPart = "GetOrderRequest")`. In Spring-WS, payload-QName endpoint mapping can work independently of HTTP `SOAPAction` if action-based mapping is not configured. Nevertheless, **the WSDL contract and clients may still require an exact action**.

Items to distinguish:

- **WSDL operation name:** `GetOrder`.
- **Payload QName:** `{urn:example:orders:v1}GetOrderRequest`.
- **SOAP 1.1 `SOAPAction` or SOAP 1.2 `action` parameter:** URI agreed in the binding.
- **Java method:** implementation name, which may be `getOrder` or anything else.

Never fabricate one of these values by string concatenation assuming every system agrees. For some partners, an empty action is valid; for others, a missing or mismatched action is rejected.

### 6.3. Content-Type differs from Accept

`Content-Type` describes **the data being sent in the HTTP entity body**. `Accept` describes the representation the client wants back. An HTTP request carrying `Accept: application/soap+xml` whose body is actually SOAP 1.1 with `Content-Type: text/xml` must still be evaluated by the incoming content and binding; `Accept` does not convert a request into SOAP 1.2.

Do not substitute `Accept` for `Content-Type` when debugging protocol version mismatches.

## 7. SOAP endpoints are still designed around payloads

Suppose the XSD contract has two global elements:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:orders:v1"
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
```

An endpoint is written as follows:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderQueryService queryService;
    private final OrderContractMapper mapper;

    public OrderEndpoint(
            OrderQueryService queryService,
            OrderContractMapper mapper) {
        this.queryService = queryService;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        var order = queryService.findById(request.getOrderId());
        return mapper.toResponse(order);
    }
}
```

`GetOrderRequest` and `GetOrderResponse` are JAXB classes generated from the schema; `OrderQueryService` and `OrderContractMapper` are application-implemented classes. This is an illustrative skeleton requiring the corresponding components to compile.

Switching `SaajSoapMessageFactory` from SOAP 1.1 to SOAP 1.2 **does not change `@PayloadRoot` for the business payload** if the XSD and business namespace remain unchanged. It changes the **SOAP Envelope format, transport media type, and Fault structure**. Therefore version mismatches must be resolved at the message factory/WSDL/HTTP layer, without arbitrarily altering business QNames.

### 7.1. JAXB and schema validation are separate layers

`Jaxb2Marshaller` maps payloads to Java objects and back. `PayloadValidatingInterceptor` validates payloads against the XSD. A valid SOAP 1.2 body with elements out of `xs:sequence` order can still be rejected by schema validation.

Conversely, an XSD-valid `GetOrderRequest` wrapped in the wrong SOAP Envelope version can fail at the message parser before reaching JAXB. These are two independent failure modes that should be tested separately.

## 8. Configuring a SOAP client with the right version

A Spring-WS application may serve SOAP 1.1 inbound while calling a SOAP 1.2 partner outbound. Do not force one message factory onto every client when bindings differ.

SOAP 1.2 client example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class PartnerSoapClientConfiguration {

    @Bean
    public SaajSoapMessageFactory partnerSoap12Factory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_12);
        return factory;
    }

    @Bean
    public WebServiceTemplate partnerWebServiceTemplate(
            SaajSoapMessageFactory partnerSoap12Factory,
            Jaxb2Marshaller partnerMarshaller) {
        WebServiceTemplate template =
                new WebServiceTemplate(partnerSoap12Factory);
        template.setMarshaller(partnerMarshaller);
        template.setUnmarshaller(partnerMarshaller);
        template.setDefaultUri("https://partner.example.org/soap");
        return template;
    }
}
```

`partnerMarshaller` is a project-configured JAXB bean pointing to the partner's schema/classes. `partner.example.org` is an example; production must externalize URI, timeouts, TLS/truststore, authentication, and WS-Security into environment configuration.

When multiple `SaajSoapMessageFactory` beans exist, distinguish server and client factories with bean names or qualifiers. In real projects, use `@Qualifier` whenever ambiguous injection could occur. For factories constructed outside a Spring container, ensure lifecycle initialization is invoked per API requirements before use.

### 8.1. Setting SOAP action on the client side

Spring-WS provides `SoapActionCallback` when an action needs to be set on an outbound request:

```java
import org.springframework.ws.soap.client.core.SoapActionCallback;

var callback =
        new SoapActionCallback("urn:example:orders:GetOrder");

Object response = partnerWebServiceTemplate.marshalSendAndReceive(
        request, callback);
```

`request` is a client-constructed JAXB request object, and the template is already configured. Spring-WS/SAAJ represents the action according to its capabilities and active SOAP version; verify the **actual HTTP headers/media type** against your stack and the partner's WSDL. Do not assume this callback handles every SOAP 1.2 `action` parameter edge case across all providers.

If the partner requires WS-Addressing `wsa:Action` in the SOAP Header, that is yet another mechanism. `SOAPAction`/media-type `action` and `wsa:Action` may need to align by policy, yet occupy different parts of the message.

## 9. SOAP Faults, HTTP status, and Content-Type on errors

When the server receives a wrong-version request, it may generate a `VersionMismatch`-related SOAP Fault depending on parser/runtime capabilities; or it may return a direct HTTP error if the message cannot be parsed. **There is no guarantee every malformed request receives a well-formed SOAP Fault.**

### 9.1. Illustrative SOAP 1.1 Fault

```xml
<soap11:Envelope
    xmlns:soap11="http://schemas.xmlsoap.org/soap/envelope/">
  <soap11:Body>
    <soap11:Fault>
      <faultcode>soap11:Client</faultcode>
      <faultstring>Invalid order request</faultstring>
    </soap11:Fault>
  </soap11:Body>
</soap11:Envelope>
```

### 9.2. Illustrative SOAP 1.2 Fault

```xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope">
  <env:Body>
    <env:Fault>
      <env:Code>
        <env:Value>env:Sender</env:Value>
      </env:Code>
      <env:Reason>
        <env:Text xml:lang="en">Invalid order request</env:Text>
      </env:Reason>
    </env:Fault>
  </env:Body>
</env:Envelope>
```

SOAP 1.1 uses `faultcode`/`faultstring`, whereas SOAP 1.2 uses `Code`/`Reason`; a client expecting only the other version's Fault structure can fail when parsing the error.

In practice:

| HTTP outcome | Appropriate interpretation |
|---|---|
| `200 OK` with SOAP response | Usually indicates SOAP-layer success; still check business outcome |
| `500 Internal Server Error` with SOAP Fault | Likely a SOAP-represented error; parse Fault according to version |
| `400 Bad Request` or `415 Unsupported Media Type` | Likely a transport/media type/Envelope error; body may be a SOAP Fault or plain text/HTML |
| Timeout or connection reset | Cannot determine with certainty whether the server processed the command |

Do not classify all Faults by HTTP status alone. Exact HTTP mapping depends on SOAP binding, error scenario, and server/client stack. Clients must handle non-SOAP HTTP errors gracefully, especially errors originating at a gateway or servlet.

### 9.3. Faults and schema validation do not replace each other

`SaajSoapMessageFactory` has no idea whether `orderId` exists in the database. The message factory creates/parses SOAP; `PayloadValidatingInterceptor` checks XSD; application services decide business logic; exception resolvers like `SoapFaultMappingExceptionResolver` map errors into appropriate SOAP Faults.

A schema-valid SOAP 1.2 endpoint can still return a `Sender` Fault when the caller lacks permission. Conversely, an unsupported media type can reject the request before the application ever runs.

## 10. Exception cases: MTOM, XOP, and MIME multipart

For SOAP payloads without attachments, the `text/xml` vs. `application/soap+xml` table is a key checkpoint. However, some SOAP systems transfer binaries using **MTOM/XOP** or MIME attachments.

Example HTTP headers of an MTOM request:

```http
POST /ws HTTP/1.1
Host: documents.example.org
Content-Type: multipart/related; type="application/xop+xml"; start="<root@example.org>"; start-info="application/soap+xml"; boundary="MIME_boundary_01"
MIME-Version: 1.0

--MIME_boundary_01
Content-Type: application/xop+xml; charset=UTF-8; type="application/soap+xml"
Content-ID: <root@example.org>

... SOAP Envelope and xop:Include ...
--MIME_boundary_01--
```

This is an **illustrative format**; real MIME bodies must include complete MTOM/XOP parts, references, and binary attachments—this snippet cannot be used verbatim as a complete request.

In this case, the outer HTTP `Content-Type` is `multipart/related`, not simply `application/soap+xml`. To check the SOAP version accurately, inspect the **root MIME part**, `start-info`, or corresponding parameters along with the Envelope namespace and binding.

A network filter rejecting every request with outer `Content-Type != application/soap+xml` can block valid MTOM traffic. Conversely, allowing arbitrary multipart payloads without validating structure and size limits is unsafe.

**Distinguish:**

- **Inline base64:** binary embedded as text inside the SOAP Body.
- **SOAP with Attachments:** MIME parts alongside the SOAP part.
- **MTOM/XOP:** binary optimization governed by contract and stack support; not enabled automatically just by using SAAJ `AttachmentPart`.

For very large documents, test heap usage, real streaming, attachment limits, SOAP signatures, and client compatibility. Tree-based SAAJ message factories can consume substantial memory for SOAP XML; do not assume having an attachment means zero binary buffering.

## 11. Gateways and reverse proxies: places where Content-Type easily changes

Many enterprise SOAP services run behind an API gateway, load balancer, reverse proxy, or Web Application Firewall. They can:

- Reject media types not on an allowlist.
- Drop or rewrite `SOAPAction`/`Content-Type`.
- Disallow the `action` parameter in `application/soap+xml`.
- Enforce payload/attachment size limits and timeouts, failing before the server sees the request.
- Publish the WSDL with internal HTTP URLs instead of public HTTPS.

When debugging, trace the **request at each hop** rather than reading only endpoint logs:

```mermaid
flowchart LR
    C["Partner SOAP client"] -->|Content-Type / Envelope| G["Gateway / proxy"]
    G -->|Forwarded request| S["MessageDispatcherServlet"]
    S --> F["SaajSoapMessageFactory"]
    F --> I["Interceptor / Endpoint"]
    I --> R["SOAP response"]
    R --> G
    G --> C
```

If the gateway returns 415, `@Endpoint` never runs, so tweaking Java annotations solves nothing. If the servlet receives the HTTP request yet the factory reports a version mismatch, inspect the Envelope namespace, wired factory, and binding. Only once the message reaches the application service should you look for business faults.

Logs should record only diagnostic fields such as method, path, parsed media type, SOAP version, operation QName, correlation ID, status, and duration. **Never** log raw SOAP Headers containing tokens, signatures, passwords, or personal data.

## 12. Security when changing SOAP version or media type

Sending the right `Content-Type` **does not prove a request is safe**. Protection layers must be established independently:

| Layer | Rules to enforce |
|---|---|
| **TLS/mTLS** | Verify certificates, hostname, truststore/keystore, and client identity |
| **XML parser security** | Block unnecessary DTD/external entities; limit entity expansion, size, and depth |
| **WS-Security** | Verify signatures, timestamps, tokens, and encryption per partner policy |
| **Authorization** | Partners access only orders or data they are permitted to see |
| **XSD validation** | Payloads obey published namespaces, data types, element order, and constraints |
| **Availability** | Enforce payload limits, timeouts, attachment counts/sizes, and concurrency bounds |

`SaajSoapMessageFactory` delegates to an SAAJ provider at the XML layer; parser hardening depends on the provider and runtime. No single `setSoapVersion` call automatically turns on XXE or DoS defenses. Test that XML with DTDs/external entities is rejected and prevent unauthorized external resource fetching.

When SOAP messages include `wsse:Security`, `wsu:Timestamp`, or XML Signatures, changing SOAP versions can affect Envelope namespaces, canonicalization context, security policies, and client signing/verification. Test with real certificates/keys and policies; never mutate Body/Header directly after signing.

**SOAP version and TLS version are independent concepts.** SOAP 1.2 does not inherently provide stronger TLS than SOAP 1.1; both can be carried over HTTPS according to transport configuration.

## 13. Testing to verify version and Content-Type

A unit test instantiating `SaajSoapMessageFactory` can prove the factory builds an Envelope of the right version, yet **cannot prove the HTTP response carries the right media type**. To cover the full problem, test at all levels:

1. **Factory-level test:** the factory creates SOAP messages with the expected Envelope namespace.
2. **Spring-WS endpoint integration:** `MockWebServiceClient` checks payloads, dispatch, validation, and Faults within the Spring context.
3. **SOAP client unit/integration:** `MockWebServiceServer` verifies outbound XML and how the SOAP client handles responses.
4. **Live HTTP test:** call the endpoint over real HTTP or HTTPS, observing raw `Content-Type`, `SOAPAction`, and Envelope.
5. **Interoperability test:** a partner client or independent tool consumes the WSDL and exchanges requests/responses/Faults.

### 13.1. Factory-level test with JUnit

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

class SaajSoapVersionTest {

    @Test
    void newMessageUsesSoap12Envelope() throws Exception {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_12);
        factory.afterPropertiesSet();

        SoapMessage message =
                (SoapMessage) factory.createWebServiceMessage();

        assertEquals(
                SoapVersion.SOAP_12.getEnvelopeNamespaceUri(),
                message.getEnvelope().getName().getNamespaceURI());
    }
}
```

This test shows how to verify SOAP 1.2 at the message level. If using another provider/version, verify the corresponding `SoapEnvelope` QName access API. It also assumes SAAJ/JUnit dependencies are configured. More importantly, it involves no HTTP transport: to verify `Content-Type`, run an HTTP test.

### 13.2. Creating XML fixtures for live tests

Save two independent test messages (in a real test project, keep them under `src/test/resources/soap/`):

**`get-order-soap11.xml`**

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:ord="urn:example:orders:v1">
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

**`get-order-soap12.xml`**

```xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:ord="urn:example:orders:v1">
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

### 13.3. Using curl to inspect HTTP response headers

For a test environment accepting SOAP 1.1:

```bash
curl -i --request POST "http://localhost:8080/ws" \
  --header 'Content-Type: text/xml; charset=utf-8' \
  --header 'SOAPAction: "urn:example:orders:GetOrder"' \
  --data-binary @get-order-soap11.xml
```

For a test environment configured for SOAP 1.2:

```bash
curl -i --request POST "http://localhost:8080/ws" \
  --header 'Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:GetOrder"' \
  --data-binary @get-order-soap12.xml
```

`curl -i` prints response headers and body so you can verify:

- HTTP status.
- Response `Content-Type` (`text/xml` or `application/soap+xml`, possibly with parameters).
- SOAP Envelope namespace in the response.
- SOAP Fault and Fault structure on errors.
- Whether dispatch actually reached the endpoint.

Commands use HTTP localhost in development. Production requires HTTPS, certificates, and matching policies. On Windows PowerShell, invoke `curl.exe` explicitly to avoid the legacy PowerShell `curl` alias; Windows shell line-continuation syntax also differs from Bash.

### 13.4. Negative test matrix

| Case | Request `Content-Type` | Actual Envelope | Test expectation |
|---|---|---|---|
| A | `text/xml` | SOAP 1.1 | Accepted if binding/server supports SOAP 1.1 |
| B | `application/soap+xml` | SOAP 1.2 | Accepted if binding/server supports SOAP 1.2 |
| C | `text/xml` | SOAP 1.2 | Media type and Envelope mismatch detected; not dispatched as valid |
| D | `application/soap+xml` | SOAP 1.1 | Mismatch detected; reply may be HTTP error or SOAP Fault per stack |
| E | `application/json` | SOAP XML | Rejected per transport/media-type policy |
| F | `application/soap+xml; charset=UTF-8; action="..."` | SOAP 1.2 | Not rejected merely for carrying valid parameters |
| G | `text/xml` | XML without SOAP Envelope | Parse/transport error; business endpoint not called |
| H | `multipart/related; ...` | SOAP MTOM | Evaluate MIME root part and binding, not simple media type match |
| I | `application/soap+xml` | SOAP 1.2 with wrong payload QName | Envelope parses, yet endpoint mapping/validation must reject |

**Realistic expectations must be verified by tests:** exact HTTP codes and whether a SOAP Fault body is included vary by SAAJ provider, servlet container, proxy, and error handler. Never write contract tests expecting HTTP 415 for every mismatch unless the system guarantees that behavior.

### 13.5. Testing through proxies and independent clients

Once localhost tests pass, call again via the public HTTPS endpoint provided to partners. Verify the proxy neither drops `action` nor alters media types; WSDL `soap:address` has the right public hostname; and another .NET/Java client can generate stubs and call per the published binding.

For systems requiring WS-Security, add tests for signatures, timestamps, certificate trust, and replay; having the right media type does not excuse skipping these checks.

## 14. Diagnosing failures by symptom

| Symptom | Common error source | Check first |
|---|---|---|
| HTTP 415 before reaching endpoint | Gateway/servlet rejects media type | Actual `Content-Type` after proxy, allowlists, multipart cases |
| SOAP `VersionMismatch` | Envelope namespace differs from factory version or binding | `Envelope` namespace and `setSoapVersion` |
| Server still expects SOAP 1.1 after editing code to SOAP 1.2 | A different message factory bean is active | Bean name `messageFactory`, servlet context, and Boot auto-config |
| SOAP 1.2 body is valid yet client rejects it | Response still uses `text/xml` or SOAP 1.1 Fault | Response `Content-Type`/Envelope/Fault on the wire |
| JAXB reports wrong namespace | Wrong payload/schema QName | `@PayloadRoot`, generated JAXB bindings, and XSD |
| Request with wrong action still invokes endpoint | Dispatch relies on payload QName | Compare action against WSDL/client policy, not just endpoint execution |
| Legacy clients fail after server switches SOAP 1.1 to 1.2 | WSDL or client stubs not upgraded | WSDL `binding`, generated clients, and media type |
| Proxy returns HTML error yet client tries to parse SOAP Fault | Error happened before Spring-WS | Inspect raw HTTP response body and status before unmarshalling |
| MTOM request fails with wrong Content-Type | Rule allows only `text/xml`/`application/soap+xml` on outer header | Check `multipart/related`, MIME root part, `start-info` |
| XML signature fails after version change | Incompatible policy, header, or canonicalization | Trace marshal/sign order and WS-Security configuration |
| Client calls SOAP 1.2 yet WSDL says SOAP 1.1 | Changed factory only, forgot WSDL binding | Read the actual WSDL from the partner URL |

## 15. Practical decision and implementation workflow

When creating or upgrading a SOAP service:

1. **Receive the contract:** identify SOAP version, WSDL binding, operation QNames, `SOAPAction`/action, faults, and partner security policy.
2. **Reconcile XSD/WSDL:** ensure payload schema and SOAP binding are distinct yet consistent.
3. **Choose compatible SAAJ provider and Spring-WS stack:** align JDK, Spring Boot, Spring-WS, Jakarta SAAJ, and JAXB dependencies.
4. **Configure `SaajSoapMessageFactory`:** select `SOAP_11` or `SOAP_12` per contract and ensure the servlet/client uses that exact bean.
5. **Publish WSDL with matching binding:** use a reviewed static WSDL or configure WSDL generation for the right version; check the public URL.
6. **Configure separate clients if needed:** each partner may require a different SOAP version; set up dedicated `WebServiceTemplate` and JAXB marshaller beans.
7. **Test HTTP on the wire:** verify raw `Content-Type`, action, request and response Envelopes, SOAP Faults, charsets, and multipart cases.
8. **Test security and validation:** TLS/mTLS, XML parser limits, XSD, WS-Security signatures/timestamps, and authorization.
9. **Test interoperability:** use an independent client and production-like environment; test both version errors and business errors.
10. **Monitor post-deployment:** log diagnostic metadata without exposing sensitive payloads; track 400/415/500 and Fault rates per operation.

### Pre-partner-integration review checklist

- [ ] WSDL publishes the right SOAP 1.1/1.2 binding, operations, and actions.
- [ ] `SaajSoapMessageFactory` has the right `SoapVersion` configured and the servlet actually uses that bean.
- [ ] Outbound SOAP clients have dedicated factories if partners require a different version.
- [ ] Request/response SOAP Envelope namespaces match the version.
- [ ] Request/response HTTP `Content-Type` matches the media type, including `charset`/`action` parameters.
- [ ] SOAP 1.1 `SOAPAction` or SOAP 1.2 `action` is handled per binding, not guessed from Java methods.
- [ ] Gateways accept the right media types; MTOM is checked by MIME root part.
- [ ] XSD/JAXB mapping, schema validation, and Fault handling are tested independently of SOAP version.
- [ ] XML security, TLS/mTLS, WS-Security, and business permissions operate per policy.
- [ ] Live HTTP tests and interoperability client tests exist—not just `MockWebServiceClient`.

## 16. Practice exercises

### Exercise 1 — Identifying version from raw requests

Given three HTTP requests:

```text
A. Content-Type: text/xml; charset=UTF-8
   SOAPAction: "urn:example:orders:GetOrder"
   Envelope xmlns="http://schemas.xmlsoap.org/soap/envelope/"

B. Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:GetOrder"
   Envelope xmlns="http://www.w3.org/2003/05/soap-envelope"

C. Content-Type: application/soap+xml
   Envelope xmlns="http://schemas.xmlsoap.org/soap/envelope/"
```

Determine which request follows SOAP 1.1, which follows SOAP 1.2, and which has a mismatch. Explain why reading only `orderId` in the SOAP Body is insufficient to identify the version.

### Exercise 2 — Configuring a Spring-WS server

Create a Spring Boot project with `spring-boot-starter-web-services`, declare `GetOrderRequest`/`GetOrderResponse` in an XSD, generate JAXB classes, and implement `@Endpoint`. Configure a SOAP 1.2 factory and ensure the WSDL binding is also SOAP 1.2.

Write tests verifying:

- The factory creates a SOAP 1.2 Envelope namespace.
- Successful HTTP responses have the corresponding `application/soap+xml` media type.
- Clients sending SOAP 1.1 are handled per mismatch policy.
- SOAP 1.2 requests with valid Envelopes yet XSD violations are rejected by validation.

### Exercise 3 — Separating inbound and outbound configurations

Suppose the server exposes SOAP 1.1 for a legacy partner, while the application must call SOAP 1.2 on a new provider. Design two independent message factories, clear bean names/qualifiers, an outbound `WebServiceTemplate`, and two HTTP test suites. Explain why you cannot switch the entire application to `SOAP_12` just because one partner requires it.

### Exercise 4 — Diagnosing through a gateway

A gateway returns 415 for a SOAP 1.2 request carrying `Content-Type: application/soap+xml; charset=utf-8; action="..."`, while the same request sent directly to the backend succeeds. Check:

1. Does the gateway parse media types or compare the entire string?
2. Are `action`/`charset` parameters misconfigured in an allowlist?
3. Are SOAP headers modified or stripped?
4. Does the public WSDL endpoint point to the right path through the gateway?
5. Which metadata can be logged for diagnostics without logging tokens/signatures or customer data?

### Exercise 5 — SOAP Faults and MTOM

Produce a valid SOAP 1.2 Fault response and compare it with a SOAP 1.1 Fault. Then simulate an MTOM HTTP request and explain why an outer `Content-Type: multipart/related` is not enough to conclude a version mismatch; you must verify the MIME root part and Envelope.

---

**Key takeaway:** Choosing SOAP 1.1 or SOAP 1.2 in Spring Web Services is a **contract and transport decision**: `SaajSoapMessageFactory`, `Envelope` namespace, HTTP `Content-Type`/action, WSDL binding, responses/Faults, and SOAP clients must align. **XSD/JAXB and `@PayloadRoot` define the business payload**, while the message factory handles the SOAP layer. Verify actual requests/responses traversing HTTP, proxies, and the security stack to keep enterprise integrations reliable.
