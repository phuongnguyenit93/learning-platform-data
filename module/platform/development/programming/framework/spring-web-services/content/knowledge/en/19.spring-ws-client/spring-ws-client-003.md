# Configuring the Message Factory, Message Sender, and OXM Mapper

When building a **SOAP client** with **Spring Web Services (Spring-WS)**, many developers start with a `WebServiceTemplate.marshalSendAndReceive(...)` call. The call looks simple, yet to communicate successfully, the client must solve three concerns at once: **creating/reading SOAP messages**, **sending/receiving messages over a transport**, and **converting XML payloads to and from Java objects**. In Spring-WS, those three responsibilities correspond to the **message factory**, **message sender**, and **OXM marshaller/unmarshaller**.

For example, suppose a partner publishes a WSDL using SOAP 1.1, requiring an mTLS certificate, and accepting `GetOrderRequest` in namespace `urn:example:orders:v1`. If the client uses a SOAP 1.2 factory, the Envelope/Content-Type will be wrong; if the sender lacks a truststore or sensible timeouts, the connection fails; if the JAXB context uses a package generated from XSD v2, the payload has the wrong QName. These three failures manifest very differently despite originating from the same `marshalSendAndReceive(...)` line.

This lesson belongs to the **Spring-WS Client** chapter of the **SPRING_WEB_SERVICES** module. Following a **contract-first** approach, XSD/WSDL is the source of truth for messages; JAXB/OXM maps Java ↔ XML; Spring-WS endpoints and clients communicate over SOAP. In enterprise integrations, clients must also handle SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing. This lesson focuses on **configuring the three core components of `WebServiceTemplate` and verifying they work together**, rather than merely listing setters.

## 1. The big picture: three independent configuration axes

~~~mermaid
flowchart LR
    A["Java request<br/>GetOrderRequest"] --> O["OXM / JAXB<br/>Marshaller"]
    O --> X["XML Payload<br/>per XSD"]
    X --> F["WebServiceMessageFactory<br/>SOAP Envelope / Headers"]
    F --> S["WebServiceMessageSender<br/>HTTPS + TLS/mTLS"]
    S --> W["Partner SOAP<br/>endpoint"]
    W --> S
    S --> R["SOAP response / Fault"]
    R --> F
    F --> U["OXM / JAXB<br/>Unmarshaller"]
    U --> D["Java response<br/>or fault handling"]
~~~

| Component | Main job | Common choice | What not to expect |
| --- | --- | --- | --- |
| **`WebServiceMessageFactory`** | Creates and reads SOAP messages, Envelope/Header/Body, selects SOAP version | `SaajSoapMessageFactory` | Does not perform HTTP/TLS or map Java fields |
| **`WebServiceMessageSender`** | Connects and sends messages over transport | `HttpUrlConnectionMessageSender`, Apache HTTP client-based sender | Does not transform JAXB objects into XML payloads |
| **`Marshaller`/`Unmarshaller`** | Converts Java objects ↔ XML payloads | Spring OXM's `Jaxb2Marshaller` | Does not choose URL, SOAP version, or WS-Security policy |
| **`WebServiceTemplate`** | Orchestrates the three stages and handles request/response/Fault | Spring bean or gateway using a template | Cannot satisfy the contract if the three stages are misconfigured |

**An easy rule of thumb:** the message factory governs **message format**, the message sender governs **message transport**, and OXM governs **how payload content maps to Java**.

The three components must be compatible, yet they can be configured, swapped, and tested relatively independently. Across multiple SOAP endpoints using the same stack, compatible configuration can be shared; for partners with different SOAP versions or certificates, maintain separate beans/client settings.

## 2. Distinguishing WSDL URL, SOAP endpoint URL, and payload QName

Suppose a partner provides:

~~~text
Public WSDL:
  https://partner.example.org/ws/orders.wsdl

SOAP endpoint in wsdl:service/wsdl:port:
  https://partner.example.org/ws

Request payload QName:
  {urn:example:orders:v1}GetOrderRequest

Response payload QName:
  {urn:example:orders:v1}GetOrderResponse
~~~

Each plays a different role:

- **WSDL URL** is where the contract description is fetched; the client may use it for code generation or inspecting bindings.
- **SOAP endpoint URL** is the actual target where requests are posted, typically recorded in `soap:address` or `soap12:address` in the WSDL.
- **Payload QName** comes from global elements in the XSD; they must appear verbatim inside the SOAP Body.
- **SOAPAction**, if required by the WSDL/binding, is action metadata; it **does not replace** the payload QName.

A common mistake is setting `WebServiceTemplate.defaultUri` to the `orders.wsdl` URL and POSTing SOAP there. A server may serve the WSDL on GET to `.wsdl` while rejecting POSTs to that same URL. Therefore, take the real target from the **published WSDL port/binding** and verify the address behind any reverse proxy.

### 2.1. Sample XSD used throughout

Example `src/main/resources/xsd/orders.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="PENDING"/>
            <xs:enumeration value="CONFIRMED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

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
                <xs:element name="status" type="ord:OrderStatusType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

This is an **illustrative** contract, not a complete WSDL. XJC can generate the Java model containing `GetOrderRequest`, `GetOrderResponse`, `OrderStatusType`, `ObjectFactory`, and `package-info.java`. This lesson assumes generated classes are built with the application; JAXB code generation should be managed by a build tool—never hand-edit generated Java files.

### 2.2. Expected SOAP request

For SOAP 1.1, the message might look like this:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Header/>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1024</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
~~~

JAXB is responsible for generating **`ord:GetOrderRequest` inside the Body**. The SOAP factory is responsible for Envelope/Header/Body using the **SOAP 1.1 namespace**. The sender is responsible for delivering that message to the endpoint over HTTPS. All three must align with the WSDL/binding.

## 3. What is `WebServiceMessageFactory`?

`WebServiceMessageFactory` in Spring-WS creates new `WebServiceMessage` instances and reads messages from transport data. For SOAP, `SoapMessage` provides APIs such as `getSoapHeader()`, `getSoapBody()`, and `getSoapAction()`.

The factory is **not where developers hand-build business data** when JAXB is available. OXM writes the XML payload into the SOAP Body of the message created by the factory. The message factory controls the SOAP wire-format details at the message layer.

### 3.1. `SaajSoapMessageFactory`

`SaajSoapMessageFactory` integrates with SAAJ (SOAP with Attachments API for Java) to create and manipulate SOAP messages. A common setup:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class SoapMessageConfig {
    @Bean
    public SaajSoapMessageFactory soap11MessageFactory() {
        return new SaajSoapMessageFactory();
    }
}
~~~

In standard configurations, the SAAJ factory defaults to SOAP 1.1. However, **do not treat defaults as a contract**; verify the actual SOAP version of the factory, SAAJ dependencies, and the partner's WSDL. If the application relies on Spring Boot auto-configuration, registering your own factory bean must stay consistent with the client/server beans in use.

### 3.2. Explicitly configuring SOAP 1.2

A standalone configuration for SOAP 1.2:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Bean
public SaajSoapMessageFactory soap12MessageFactory() {
    SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
    factory.setSoapVersion(SoapVersion.SOAP_12);
    return factory;
}
~~~

When the SOAP 1.2 factory is properly selected, the SOAP Envelope uses the namespace:

~~~xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope">
    <env:Body>
        <!-- Business payload -->
    </env:Body>
</env:Envelope>
~~~

SOAP 1.1 uses namespace `http://schemas.xmlsoap.org/soap/envelope/` and typically HTTP Content-Type `text/xml`, whereas SOAP 1.2 uses namespace `http://www.w3.org/2003/05/soap-envelope` and typically HTTP media type `application/soap+xml`. SOAP 1.1 and SOAP 1.2 WSDLs also have corresponding binding elements. **Never switch the SOAP version just to bypass a server error** without cross-checking the WSDL and partner policy.

### 3.3. SAAJ implementation, Javax, and Jakarta

Modern Java applications should not assume the JDK supplies full JAXB and SAAJ support out of the box. With Spring Framework 6 / Jakarta-era Spring-WS, the relevant APIs belong to `jakarta.xml.soap.*` and `jakarta.xml.bind.*`; older Spring applications may use `javax.xml.soap.*` and `javax.xml.bind.*`.

**Avoid mixing Javax and Jakarta versions**:

- Generated JAXB classes with `javax.xml.bind.annotation.*` annotations are not compatible with classes generated for Jakarta JAXB.
- The SAAJ API and implementation/provider must belong to the same compatible stack.
- Adding a JAXB dependency **does not automatically supply** the SAAJ implementation required by the SOAP factory.
- Missing an SAAJ implementation can cause errors when initializing the message factory, before the client even sends a request.

In Maven, use the dependency management/BOM matching Spring Boot/Spring-WS, and confirm that both **JAXB API/runtime** and **SAAJ API/implementation** are present. Never pin random versions just because JAR names look similar.

### 3.4. Axiom and strategies for large XML messages

Spring-WS has/had integrations with alternative message factories such as Axiom in certain version lines. Some options provide more flexible XML/attachment streaming, but **availability, class names, and configuration depend on the Spring-WS version**. Only choose Axiom after checking your project's dependencies and documentation.

For large XML payloads, do not assume switching factories alone solves everything: JAXB object graphs, DOM transformations, MTOM, and server limits still impact memory. Measure and load-test with realistic SOAP messages.

## 4. `WebServiceMessageSender` manages connections to the endpoint

`WebServiceMessageSender` defines how a `WebServiceMessage` is delivered to a destination. For SOAP over HTTP(S), implementations handle opening the connection, writing request bytes, and reading the response.

In Spring-WS, clients should not manually use `HttpURLConnection` to concatenate XML strings and bypass the message factory/OXM mechanisms. `WebServiceTemplate` orchestrates the sender and provides the needed extension points.

### 4.1. Basic HTTP sender

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

@Bean
public HttpUrlConnectionMessageSender basicHttpSender() {
    return new HttpUrlConnectionMessageSender();
}
~~~

This sender uses Java's HTTP URL connection and works well for learning core concepts or simple network setups. It **does not provide** high-throughput connection pooling, complex TLS/mTLS trust configuration, proxy authentication, or retry policies on its own.

### 4.2. Timeouts must be explicitly designed

Two common timeouts must be distinguished:

| Timeout | Meaning | Typical failure |
| --- | --- | --- |
| **Connect timeout** | Time limit to establish a connection to the endpoint | Unresponsive host, firewall drop |
| **Read/response timeout** | Time limit waiting for/reading the response after connecting | Slow server processing, stalled response |
| **Pool acquisition timeout** (pooled senders) | Waiting to borrow a connection from the pool | Pool exhaustion under load or connection leaks |
| **Overall/deadline** | Total time budget for a business call | Cumulative DNS/connect/TLS/write/read exceeds SLA |

Setter names and value types (`int` milliseconds, `Duration`, or Apache HTTP client config) **differ across senders and library versions**. Verify the Javadoc of your chosen sender before applying timeout settings. Do not set a single `readTimeout` and assume it bounds the **entire** exchange under all conditions.

Illustrative configuration intent for a sender supporting both timeouts:

~~~text
connect timeout:       3 s
response/read timeout: 10 s
total business budget: 12 s
~~~

These numbers are illustrative, not universal recommendations. In real integrations, factor in partner SLAs, retry/backoff, connection limits, and service processing time.

### 4.3. Pooled HTTP senders

When high throughput or controlled connection reuse is required, a project may choose a sender backed by **Apache HttpClient**. Note that **Spring-WS 3.x, 4.x, and HttpClient 4/5 integrations do not necessarily share the same classes or APIs**. Check the exact artifact, adapter, and configuration for your version; avoid copying class names from examples targeting a different HttpClient generation.

A pool configuration needs explicit limits:

| Setting | Why it matters |
| --- | --- |
| Max total connections | Prevents connection storms against the partner |
| Max connections per route | Prevents one endpoint from starving the pool |
| Connection acquisition timeout | Surfaces pool contention promptly |
| Connection idle/TTL/eviction | Limits stale connections and manages resources |
| TLS context + trust/identity | Applies the right certificate per partner |
| Request/response timeout | Prevents threads from hanging indefinitely |

**Having a pool does not make SOAP calls idempotent.** If a request times out after the server processed it, the client cannot tell whether side effects occurred; retries require a dedicated business policy.

### 4.4. HTTPS, truststores, and mTLS

TLS/mTLS is configured at the **transport layer**, usually on the sender/HTTP client and runtime environment:

- **Truststore:** verifies the server certificate and trust chain, along with hostname verification.
- **Keystore/client certificate:** used when the partner requires **mTLS** to authenticate the client at the connection layer.
- **Certificate rotation:** requires material-update workflows, expiration monitoring, and testing when partners rotate certificates.
- **Proxy TLS termination:** ensure trust boundaries across client, gateway, and backend are explicitly designed.

Never disable certificate/hostname verification or install a trust-all SSL context to "fix" production connection errors. On handshake failures, verify the chain, SAN/hostname, trust anchor, supported algorithms, and the client certificate provisioned for that environment.

**TLS is not WS-Security:** TLS protects the transport channel; SOAP signature/encryption via WS-Security protects messages per policy. Both may be required, potentially using distinct certificates and keys.

## 5. OXM: converting XML payloads into Java objects

**OXM** (Object/XML Mapping) in Spring defines abstractions for marshalling and unmarshalling XML data. For **XSD-first, code-second** contracts, `Jaxb2Marshaller` is usually the direct choice: XJC generates the Java model, and the JAXB runtime maps objects ↔ XML using annotations and `ObjectFactory`.

### 5.1. `Marshaller` and `Unmarshaller`

| Direction | Term | Example |
| --- | --- | --- |
| Java → XML | **Marshalling** | `GetOrderRequest` → `<ord:GetOrderRequest>...` |
| XML → Java | **Unmarshalling** | `<ord:GetOrderResponse>...` → `GetOrderResponse` |

For `WebServiceTemplate`, configure both the **marshaller for requests** and the **unmarshaller for responses** when calling `marshalSendAndReceive(...)`. Usually a single `Jaxb2Marshaller` handles both directions, provided the configured package/classes cover all required types.

### 5.2. JAXB from XSD, not relying on XML prefixes

Files generated by XJC might look like:

~~~text
target/generated-sources/jaxb/
└── org/example/orders/v1/
    ├── GetOrderRequest.java
    ├── GetOrderResponse.java
    ├── OrderStatusType.java
    ├── ObjectFactory.java
    └── package-info.java
~~~

This layout is **illustrative**, not a fixed default XJC package name. `package-info.java` typically declares namespace mappings, while `ObjectFactory` holds global element factory methods.

Example:

~~~java
// Illustrative generated metadata output:
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "urn:example:orders:v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED)
package org.example.orders.v1;
~~~

A client **should not change prefixes** from `ord` to `o` and assume the XML breaks the contract. Prefixes can vary; **the QName consisting of namespace URI and local name** is what determines whether an XML element conforms to the XSD.

### 5.3. Configuring `Jaxb2Marshaller`

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrderOxmConfig {

    @Bean
    public Jaxb2Marshaller orderJaxb2Marshaller() {
        Jaxb2Marshaller oxm = new Jaxb2Marshaller();
        oxm.setContextPath("org.example.orders.v1");
        return oxm;
    }
}
~~~

`setContextPath(...)` expects a context path matching a generated package with metadata recognized by the JAXB provider (typically `ObjectFactory` or equivalent JAXB metadata). **Never pass the XSD namespace URI as the context path**: `urn:example:orders:v1` is an XML namespace, whereas `org.example.orders.v1` is a Java package.

In other setups, `Jaxb2Marshaller` supports specifying classes/packages via `setClassesToBeBound(...)` or `setPackagesToScan(...)` depending on the version. Pick one consistent strategy; if schemas span multiple namespaces, ensure the context includes **all required classes** rather than collapsing distinct namespaces into an arbitrary package.

### 5.4. `@XmlRootElement`, `ObjectFactory`, and `JAXBElement`

XJC does not always generate a root class annotated with `@XmlRootElement`. For a named complex type referenced by a global element, code may need `JAXBElement<T>` from `ObjectFactory`:

~~~java
// Illustrative snippet for generated models with matching factory methods.
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-1024");

ObjectFactory factory = new ObjectFactory();
JAXBElement<GetOrderRequest> root =
        factory.createGetOrderRequest(request);
~~~

When calling `marshalSendAndReceive(...)` with a root object, **you must pass a JAXB object that marshals to a global element with the expected QName**. If the class carries the right `@XmlRootElement`, pass it directly; if it only represents a type without an element declaration, use the factory/`JAXBElement`.

When reading the response, depending on the binding, the result may be `GetOrderResponse` or `JAXBElement<GetOrderResponse>`. Do not hard-cast before knowing the actual JAXB binding; write an adapter handling both forms if your project's contracts/toolchain require it.

### 5.5. Do not confuse a valid JAXB object with XSD-valid XML

A generated setter `setOrderId(null)` may accept Java `null` even though the XSD requires `orderId`. JAXB marshalling **does not automatically enforce** every `xs:pattern`, `minOccurs`, `xs:sequence`, and constraint unless schema validation is configured.

The same applies to `xs:decimal`, `xs:dateTime`, enums, absent/nil/default values. If the contract demands strict compliance, add XSD validation for inbound/outbound payloads at the appropriate boundary.

## 6. Complete configuration of all three components in Spring

The following example configures a SOAP 1.1 client using SAAJ, HTTP URLConnection, and JAXB. **This is an illustrative configuration that can be completed into a working application**, assuming generated JAXB classes from the XSD and compatible Spring-WS/Jakarta dependencies:

~~~java
package org.example.orders.client;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

@Configuration
public class OrdersSoapClientConfiguration {

    @Bean
    public SaajSoapMessageFactory ordersSoapMessageFactory() {
        return new SaajSoapMessageFactory(); // SOAP 1.1 in typical defaults
    }

    @Bean
    public HttpUrlConnectionMessageSender ordersHttpSender() {
        return new HttpUrlConnectionMessageSender();
    }

    @Bean
    public Jaxb2Marshaller ordersOxm() {
        Jaxb2Marshaller oxm = new Jaxb2Marshaller();
        oxm.setContextPath("org.example.orders.v1");
        return oxm;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            SaajSoapMessageFactory ordersSoapMessageFactory,
            HttpUrlConnectionMessageSender ordersHttpSender,
            Jaxb2Marshaller ordersOxm) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMessageFactory(ordersSoapMessageFactory);
        template.setMessageSender(ordersHttpSender);
        template.setMarshaller(ordersOxm);
        template.setUnmarshaller(ordersOxm);
        template.setDefaultUri("https://partner.example.org/ws");
        return template;
    }
}
~~~

**Key configuration lines explained:**

| Setting | Why it is needed |
| --- | --- |
| `setMessageFactory(...)` | Determines the SOAP message/Envelope structure created |
| `setMessageSender(...)` | Chooses how connections are made and requests sent over HTTP(S) |
| `setMarshaller(...)` | Turns the Java request into the SOAP Body XML payload |
| `setUnmarshaller(...)` | Turns the XML response payload into the Java response |
| `setDefaultUri(...)` | Default SOAP destination when a call omits an explicit URI |

In practice, **never hardcode endpoint URLs in source code**. Use environment configuration, secret/config management, and environment profiles to supply the provisioned URLs for dev/staging/production instead of `https://partner.example.org/ws`. Certificates, passwords, and private keys must never appear in source or logs.

### 6.1. Why verify bean lifecycle?

`SaajSoapMessageFactory` and `Jaxb2Marshaller` can initialize internal resources during the Spring bean lifecycle. When managed by Spring as beans, the framework invokes the appropriate lifecycle callbacks. If you instantiate objects manually outside the container, verify their initialization API/lifecycle before use; never assume the factory/provider is ready or `JAXBContext` is initialized automatically.

If the project already uses Spring Boot auto-configuration creating `WebServiceTemplateBuilder` or preconfigured client beans, **integrate with the existing configuration** instead of adding duplicate beans with conflicting names or purposes.

### 6.2. Multiple SOAP clients or multiple endpoints?

If an application calls two partners:

~~~text
Partner A: SOAP 1.1, HTTPS + mTLS certificate A, JAXB package A
Partner B: SOAP 1.2, HTTPS + WS-Security policy B, JAXB package B
~~~

Do not use a single singleton `WebServiceTemplate` and repeatedly **swap its factory, sender, marshaller, and `defaultUri`** before each request. That causes race conditions and makes configuration hard to audit. Instead, define **two separate client beans** with explicit qualifiers, configured immutably after initialization.

## 7. Sending a SOAP request with `WebServiceTemplate`

With a generated `GetOrderRequest` carrying `@XmlRootElement`, the client can be written as:

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersClient {
    private final WebServiceTemplate template;

    public OrdersClient(WebServiceTemplate template) {
        this.template = template;
    }

    public GetOrderResponse getOrder(String orderId) {
        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(orderId);

        Object raw = template.marshalSendAndReceive(
                request,
                new SoapActionCallback("urn:example:orders:GetOrder"));

        if (!(raw instanceof GetOrderResponse response)) {
            throw new IllegalStateException(
                    "Response type does not match JAXB contract");
        }
        return response;
    }
}
~~~

This class uses Java 16+ (`instanceof` pattern matching) and assumes project-specific generated model imports. **The SOAPAction here is an illustrative value**: always use the exact value required by the WSDL/binding. If the JAXB response unmarshals as `JAXBElement<GetOrderResponse>`, adapt the extraction logic to match the generated model.

### 7.1. What actually happens during the call

~~~mermaid
sequenceDiagram
    participant App as Application code
    participant T as WebServiceTemplate
    participant O as Jaxb2Marshaller
    participant F as SaajSoapMessageFactory
    participant S as MessageSender
    participant P as SOAP partner
    App->>T: marshalSendAndReceive(request)
    T->>F: Create SOAP request message
    T->>O: Marshal request into Body
    T->>S: Send message to endpoint
    S->>P: HTTPS POST SOAP
    P-->>S: HTTPS SOAP response / Fault
    S-->>T: Response data
    T->>F: Read SOAP response message
    alt SOAP success
        T->>O: Unmarshal response payload
        O-->>App: GetOrderResponse
    else SOAP Fault
        T-->>App: Fault handling / exception
    end
~~~

This diagram illustrates responsibilities rather than every internal callback, interceptor, or exception path of a specific Spring-WS version.

### 7.2. Passing a different URI for a single call

`WebServiceTemplate` supports overloads taking an **explicit URI**, bypassing `defaultUri`:

~~~java
Object response = template.marshalSendAndReceive(
        "https://partner-staging.example.org/ws",
        request,
        new SoapActionCallback("urn:example:orders:GetOrder"));
~~~

**Never make the URI an arbitrary input from untrusted users.** Letting callers choose arbitrary HTTP destinations risks SSRF and leaking client certificates, bearer tokens, or SOAP security headers to the wrong host. Always pick endpoints from a **managed allowlist/configuration**.

### 7.3. Do not confuse SOAPAction with a SOAP Header

SOAP 1.1 uses the HTTP `SOAPAction` header per binding. SOAP 1.2 typically uses the `action` parameter on media type `application/soap+xml`, while WS-Addressing places `wsa:Action` inside the SOAP Header. They are **not inherently identical**.

If a partner requires a separate `CorrelationId` header, use the SOAP header API/callback rather than putting the correlation value into `SOAPAction`.

## 8. Adding headers when sending a request

`marshalSendAndReceive(...)` accepts a `WebServiceMessageCallback` to modify the message after the payload is marshalled and before sending. Example:

~~~java
import javax.xml.namespace.QName;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

String correlationId = "req-8f21";
Object response = template.marshalSendAndReceive(
    request,
    message -> {
        if (!(message instanceof SoapMessage soap)) {
            throw new IllegalStateException("SOAP message factory required");
        }
        SoapHeaderElement block = soap.getSoapHeader()
                .addHeaderElement(new QName(
                        "urn:example:headers:v1", "CorrelationId"));
        block.setText(correlationId);
        soap.setSoapAction("urn:example:orders:GetOrder");
    });
~~~

This is a SOAP 1.1 example with a **text-only** application header. `SoapHeaderElement` holds the QName and SOAP-specific attributes, while `SoapMessage.setSoapAction(...)` sets action metadata per the implementation/binding.

Several things to verify:

- A `CorrelationId` header is not proof of authentication; any client can put an arbitrary string there.
- If the contract requires `mustUnderstand` or actor/role attributes, configure them to match the SOAP version and receiver capabilities.
- For complex structured headers, use JAXB or XML `Source` instead of raw text concatenation; verify the header's namespace and XSD.
- If a **WS-Security outbound interceptor** is active, signing/encrypting Headers and Body must run in the order required by the policy. Modifying XML regions after signing can invalidate the signature.

## 9. Do you need `WebServiceGatewaySupport`?

Spring-WS provides `WebServiceGatewaySupport` as a convenience base class for SOAP clients. It wraps `WebServiceTemplate` and configuration helpers so business methods can call `getWebServiceTemplate()`:

~~~java
import org.springframework.ws.client.core.support.WebServiceGatewaySupport;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public class OrdersGateway extends WebServiceGatewaySupport {
    public Object getOrder(GetOrderRequest request) {
        return getWebServiceTemplate().marshalSendAndReceive(
                request,
                new SoapActionCallback("urn:example:orders:GetOrder"));
    }
}
~~~

When choosing this pattern, configure the marshaller/unmarshaller, factory/sender, and default URI for the gateway's internal `WebServiceTemplate`, or attach a preconfigured template per your version's API. **Never mix multiple configuration styles simultaneously without knowing which one wins**.

Comparison:

| Client style | Advantages | Trade-offs |
| --- | --- | --- |
| Inject `WebServiceTemplate` directly | Explicit dependencies, easy to swap in tests, favors composition | Requires writing a small wrapper/service for calls |
| Extend `WebServiceGatewaySupport` | Offers helper APIs, idiomatic in classic Spring-WS | Ties the class to the framework via inheritance |
| Raw HTTP client + XML strings | Full control at byte/transport level | Easy to break SOAP versions, XML namespaces, Faults/security; rarely needed |

For large services integrating multiple partners, **composition with clearly named template beans** is usually easier to manage and test; `WebServiceGatewaySupport` remains a valid choice if your team standardizes on it.

## 10. Enabling schema validation on the OXM mapper

An application needs to catch contract-invalid payloads before sending and upon receipt. `Jaxb2Marshaller` supports schema configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Bean
public Jaxb2Marshaller validatedOrdersOxm() {
    Jaxb2Marshaller oxm = new Jaxb2Marshaller();
    oxm.setContextPath("org.example.orders.v1");
    oxm.setSchema(new ClassPathResource("xsd/orders.xsd"));
    return oxm;
}
~~~

When a schema is supplied, the JAXB provider can validate XML during marshalling/unmarshalling according to your Spring-WS/OXM version's setup. **Test both request and response directions**, especially `minOccurs`, `nillable`, `default`/`fixed`, namespaces, and enums.

Do not overlook:

1. **XSD import/include:** resolve the entire schema graph from trusted classpath/catalog/resource locations.
2. **XML security:** harden the parser/schema factory against DTDs and external entities; `schemaLocation` from untrusted input must never trigger arbitrary network fetches.
3. **CPU cost:** validating every message consumes CPU; weigh against SLAs and consider sampling in observability, though never drop critical contract guarantees.
4. **Validation vs. business rules:** an `orderId` matching `xs:string` does not prove the order exists or the caller is authorized to view it.
5. **Headers:** validating the Body payload does not validate application SOAP Headers or `wsse:Security` compliance.

### Do not rely on getters/setters for validation

Even if the XSD requires `orderId`, Java code calling `request.setOrderId(null)` will still execute. Only when validating the final XML against the schema is the missing `orderId` reliably caught. For critical outbound requests, failing fast on the client before HTTP POST is valuable; however, the server **must still validate** input and never trust client validation.

### Nullable, nil, and absent remain distinct states

A `null` Java property may cause JAXB to omit the element or emit `xsi:nil="true"` depending on the binding; `JAXBElement<T>` can distinguish absent vs. nilled elements when the contract requires it. Never assume a request object "with the right Java types" automatically produces contract-valid XML.

## 11. SOAP 1.1/1.2, Content-Type, and error messages

| Setting | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Typical HTTP Content-Type | `text/xml` | `application/soap+xml` |
| Action | HTTP `SOAPAction` per SOAP binding | `action` parameter, plus WS-Addressing if agreed |
| SOAP Fault child elements | `faultcode`, `faultstring`, `detail` | `Code`, `Reason`, `Detail` |
| Client message factory | SOAP 1.1 factory | SOAP 1.2 factory |
| SOAP security | Per service policy | Per service policy, never inferred from version |

A partner may expose **multiple WSDL ports** with different bindings. Pick the port, endpoint, and binding matching **the exact same SOAP version**, then test Content-Type, Envelope namespace, SOAPAction/WS-Addressing, and Fault structure. Never infer the SOAP version from Java method names.

**Do not manually override Content-Type** in the HTTP sender to mask a misconfigured message factory. If a SOAP 1.2 factory emits a 1.2 Envelope and you force HTTP Content-Type to `text/xml`, client/server failures become even harder to diagnose.

## 12. SOAP Faults and client-side exceptions

`WebServiceTemplate` inspects the response to distinguish a normal SOAP reply from a Fault. Under typical default configuration, a SOAP Fault is translated into `SoapFaultClientException`; transport or serialization errors produce different exception types.

~~~java
import org.springframework.ws.soap.client.SoapFaultClientException;
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.oxm.XmlMappingException;

try {
    GetOrderResponse response = ordersClient.getOrder("ORD-1024");
    // Use response in business logic.
} catch (SoapFaultClientException ex) {
    // SOAP Fault received.
    var faultCode = ex.getFaultCode();
    String reason = ex.getFaultStringOrReason();
    logSoapFault(faultCode, reason);
} catch (XmlMappingException ex) {
    // XML/JAXB binding failure, e.g., unmappable response.
    logMappingFailure(ex);
} catch (WebServiceIOException ex) {
    // Transport I/O error; uncertain whether server processed the request.
    logTransportFailure(ex);
}
~~~

This is an illustrative handling structure: helper log methods are application-defined, and **exact exception types depend on context and version**. Do not collapse everything into a single `catch` block. `SoapFaultClientException` exposes fault code/reason; if the client must read typed Fault details, build an XML detail reader aligned with the XSD/WSDL.

### Retries should not rely solely on Fault Code

- SOAP 1.1 `Client` / SOAP 1.2 `Sender` usually means the request needs fixing; retrying the same payload rarely helps.
- SOAP 1.1 `Server` / SOAP 1.2 `Receiver` may indicate a transient failure, yet does not automatically make retrying **side-effecting** operations safe.
- A timeout or connection reset **does not prove** the server never received the request. The order may already be recorded even though the client missed the reply.
- Operations like `PlaceOrder` require idempotency keys, status lookup capabilities, and proper transaction boundaries.
- For read-only `GetOrder`, retrying is more reasonable, though timeouts, backoff, and retry limits are still needed.

Never turn an HTTP 502 from a proxy into `SoapFaultClientException`, and never drive retry logic off localized `faultstring` text.

## 13. `ClientInterceptor` and full-call observability

`ClientInterceptor` lets you hook into request sending, response/Fault receipt, and completion. It is well-suited for attaching application headers, correlation IDs, measuring latency, or enforcing security policies at the **SOAP client layer**.

Simple timing interceptor example:

~~~java
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.context.MessageContext;

public final class SoapClientTraceInterceptor implements ClientInterceptor {
    private static final String START =
            SoapClientTraceInterceptor.class.getName() + ".start";

    @Override
    public boolean handleRequest(MessageContext context) {
        context.setProperty(START, System.nanoTime());
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context) {
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context) {
        return true;
    }

    @Override
    public void afterCompletion(MessageContext context, Exception ex) {
        Object started = context.getProperty(START);
        if (started instanceof Long value) {
            long elapsedNanos = System.nanoTime() - value;
            // Record metrics with controlled tags; never log raw SOAP/tokens.
            recordDuration(elapsedNanos, ex != null);
        }
        context.removeProperty(START);
    }

    private void recordDuration(long elapsedNanos, boolean hadException) {
        // Hook into the application's Micrometer/observability system.
    }
}
~~~

This snippet uses Java 16+; `hadException` only tells you whether `afterCompletion` received an exception, **not whether the exchange ended in a SOAP Fault vs. full success**. Faults may be handled on a separate branch by the framework. For production metrics, combine response/fault/transport outcomes with exceptions according to your actual pipeline.

Registration:

~~~java
template.setInterceptors(new ClientInterceptor[] {
    new SoapClientTraceInterceptor()
});
~~~

This configuration runs when creating the template bean. When using **multiple interceptors**, verify the ordering of `handleRequest`, `handleResponse`, `handleFault`, and the behavior when an interceptor returns `false` on your Spring-WS version. Never treat an interceptor as a place to mutate arbitrary XML after WS-Security has already signed the message.

## 14. Outbound and inbound WS-Security on the SOAP client

A partner may require:

~~~text
Request:
  SOAP Header with UsernameToken + Timestamp
  SOAP Body signed by the client certificate
  Possibly Body encrypted with the partner's public key

Response:
  Client verifies server signature and timestamp
  Client decrypts encrypted parts per policy
~~~

The **message factory** builds the SOAP container and exposes Header/Body. The **message sender** handles transport (potentially TLS/mTLS). The **security interceptor** performs WS-Security; signing and encryption do not appear automatically from `Jaxb2Marshaller` or `SaajSoapMessageFactory`.

In Spring-WS, you can use WSS4J-based security such as `Wss4jSecurityInterceptor` on compatible stacks. Configure these specifics:

- Trust/key material, username token/nonce, and secure password handling.
- Signature algorithms, digests, canonicalization, certificate chains, and private keys.
- **Which SOAP parts/Headers must be signed**; guard against signature wrapping.
- Timestamp validity, clock skew, and replay cache/nonce per policy.
- Encryption/decryption, recipient certificates, and proper processing order.
- Security SOAP Faults and redacted audit/logging.

**Do not replace signature verification with hand-written `wsse:Security` XML text.** An XML header named Security proves nothing about integrity, signer identity, or authorization.

### WS-Security and TLS/mTLS are distinct layers

| Mechanism | Typical configuration site | Purpose |
| --- | --- | --- |
| TLS trust/hostname verification | HTTP sender/SSL context/gateway | Authenticates server and protects the channel |
| mTLS client certificate | Sender/SSL context | Authenticates client at connection layer |
| SOAP Signature | WS-Security stack/interceptor | Verifies message integrity/authenticity per policy |
| SOAP Encryption | WS-Security stack/interceptor | Protects SOAP content across designed hops |
| Business authorization | Server application/domain | Verifies caller permission for the operation |

Certificates may differ in purpose and lifecycle. A TLS handshake error is not an "invalid SOAP signature" and usually occurs before any SOAP Fault can be read.

## 15. MTOM/attachments and large messages

When the XSD carries binary data, how payloads are encoded strongly impacts message size. JAXB can map `xs:base64Binary` to `byte[]` or other representations depending on binding; inline Base64 bloats SOAP XML. **MTOM/XOP** optimizes binary attachments when supported by the binding and both sides.

`Jaxb2Marshaller` provides an option to enable MTOM:

~~~java
Jaxb2Marshaller oxm = new Jaxb2Marshaller();
oxm.setContextPath("org.example.orders.v1");
oxm.setMtomEnabled(true);
~~~

**Enabling MTOM on OXM alone is not enough**: the message factory/provider, sender, JAXB mapping, receiver, and partner contract/policy must all support it consistently. Verify `multipart/related` Content-Type, attachment boundaries, SOAP Body XOP references, and response decoding in integration tests.

For large files:

- Avoid creating redundant `byte[]` or DOM copies in memory.
- Enforce body/attachment size limits, streaming, and timeouts at the transport/message factory layer.
- Perform virus scanning, content-type checks, and access control on user-uploaded data.
- Check whether the WS-Security signature/encryption policy covers attachments; **MTOM does not secure attachments by itself**.

## 16. Testing the client without calling a real partner

Spring-WS provides **`MockWebServiceServer`** to verify that `WebServiceTemplate` emits the right payload and handles fixture responses/Faults.

### 16.1. Testing marshal/send/unmarshal

~~~java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.springframework.xml.transform.StringSource;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;

WebServiceTemplate template = ordersWebServiceTemplate;
MockWebServiceServer mock =
        MockWebServiceServer.createServer(template);

String expectedRequest = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
      <ord:orderId>ORD-1024</ord:orderId>
    </ord:GetOrderRequest>
    """;

String stubResponse = """
    <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
      <ord:orderId>ORD-1024</ord:orderId>
      <ord:status>CONFIRMED</ord:status>
    </ord:GetOrderResponse>
    """;

mock.expect(payload(new StringSource(expectedRequest)))
    .andRespond(withPayload(new StringSource(stubResponse)));

Object response = template.marshalSendAndReceive(
        newOrderRequest("ORD-1024"));

mock.verify();
~~~

This is an **abbreviated test snippet**: `ordersWebServiceTemplate`, `newOrderRequest`, and relevant imports must be defined in your test fixture; Java text blocks require Java 15+. Assert the returned response as `GetOrderResponse` or `JAXBElement` matching your generated bindings; calling `mock.verify()` alone does not verify the unmarshalled Java content.

The mock server tests **Java ↔ XML payloads**, but does not run a real TLS handshake, verify mTLS, proxy timeouts, or production certificate trust.

### 16.2. Testing matrix for the three components

| Test group | What to verify | Components involved |
| --- | --- | --- |
| **SOAP 1.1** | 1.1 Envelope namespace, `text/xml` Content-Type | Message factory + sender |
| **SOAP 1.2** | 1.2 Envelope namespace, `application/soap+xml` Content-Type | Message factory + sender |
| **SOAPAction** | Action per WSDL, not confused with Body QName | Callback/message factory |
| **JAXB marshal** | Request XML root, namespace, element order | OXM |
| **JAXB unmarshal** | Response unmarshals to expected Java type | OXM |
| **Schema invalid** | Missing request field or bad response enum caught when validation enabled | OXM/schema |
| **SOAP Header** | `CorrelationId` QName, WS-Security policy applied | Callback/interceptor |
| **SOAP Fault** | Client separates Fault code/reason/detail | `WebServiceTemplate` |
| **HTTP timeout** | Sender fails cleanly without hanging forever | Message sender |
| **TLS trust** | Untrusted server certificate rejected | Sender/SSL |
| **mTLS** | Valid client cert accepted; missing/bad cert rejected | Sender/SSL + server |
| **WS-Security** | Signature, timestamp, encryption match policy | Security interceptor |
| **MTOM** | Multipart/XOP attachments match contract | OXM + factory + sender |
| **Interop** | Java/.NET/ESB clients/servers share WSDL and SOAP messages | Full pipeline |

### 16.3. Distinguishing client-side vs. server-side tests

- **`MockWebServiceServer`** tests **SOAP client** code using `WebServiceTemplate`.
- **`MockWebServiceClient`** tests **SOAP server endpoints** registered in the Spring-WS test context.
- Pure JAXB unit tests only verify OXM; they cannot confirm SOAP Envelopes, senders, or Faults.
- Real integration tests must use the public WSDL, the real URL behind reverse proxies, TLS/mTLS, and the integration environment's WS-Security policy.

### 16.4. Testing multiple SOAP versions

Do not take one XML fixture and swap only the prefix. Configure **two separate message factories/bindings** when supporting both SOAP 1.1 and SOAP 1.2, and verify:

1. Envelope namespace.
2. HTTP Content-Type and action semantics.
3. SOAP Fault structure (`faultcode` vs. `env:Code`).
4. Whether the sender reads responses in the matching SOAP version.
5. Matching WSDL port and endpoint URL.

If a partner only supports one version, avoid "automatic fallback" to another version without contractual agreement.

## 17. Common errors and pinpointing the responsible component

| Symptom | Likely cause | Check first |
| --- | --- | --- |
| `SOAP Fault: VersionMismatch` | Message factory builds Envelope in wrong SOAP version for server | Envelope namespace, WSDL SOAP binding, Content-Type |
| `415 Unsupported Media Type` | SOAP 1.1/1.2 Content-Type mismatch | SOAP factory and actual HTTP headers |
| `404/405` when calling service | POSTing to `.wsdl` URL or wrong proxy route | `defaultUri` and public `soap:address` |
| `JAXBException: class ... not known to context` | Context path omits generated type | `ObjectFactory`, package, JAXB config |
| `missing @XmlRootElement` | Marshalling named type without direct global root element | Generated `JAXBElement`/factory |
| `javax.xml.bind` vs. `jakarta.xml.bind` error | Mixing XJC/API/runtime generations | Dependency graph, generated annotations |
| `SAAJ provider not found` | Missing or incompatible SAAJ implementation | Message factory/API/provider dependencies |
| SOAP request has wrong QName | Generated package/binding namespace mismatch | XSD, `package-info.java`, serialized payload |
| SSL handshake/PKIX error | Wrong truststore/cert chain/hostname/mTLS | Sender TLS/SSL context and certificates |
| Connection timeout | Endpoint unreachable, firewall/DNS/proxy | Network + sender connect timeout |
| Response timeout | Slow server or read timeout too short | Sender/read timeout, SLA, and server tracing |
| Pool exhausted | Pool sizing/connection leak or high load | Apache sender/pool metrics |
| Response unmarshal failure | XML response violates XSD or uses different binding version | OXM, schema validation, actual SOAP XML |
| Client throws `SoapFaultClientException` | Server returned a SOAP Fault | Fault Code/Detail, business/security cause |
| HTTP 502 without a Fault | Gateway/proxy failed to produce a SOAP Envelope | Transport logs, upstream health |
| Invalid SOAP signature | Header/Body altered after signing, wrong signed parts | WS-Security interceptor order |
| Attachment unreadable | Mismatched MTOM configuration on the two sides | OXM, factory, multipart binding |

### A repeatable diagnostic flow

~~~mermaid
flowchart TD
    A["Client calls SOAP"] --> B{"HTTPS connection succeeded?"}
    B -->|No| C["Sender / DNS / proxy / TLS/mTLS"]
    B -->|Yes| D{"Server recognizes SOAP version?"}
    D -->|No| E["Message factory, Content-Type, WSDL binding"]
    D -->|Yes| F{"Payload QName/XSD valid?"}
    F -->|No| G["JAXB/OXM, ObjectFactory, generated types"]
    F -->|Yes| H{"WS-Security and SOAPAction pass?"}
    H -->|No| I["Security interceptor, header/action policy"]
    H -->|Yes| J{"SOAP response or Fault?"}
    J -->|Fault| K["Inspect Fault Code/Detail, classify error"]
    J -->|Success| L["JAXB unmarshal, response validation"]
~~~

This is a **client-side diagnostic diagram**, not a fixed server callback sequence. If the client receives a SOAP Fault yet Java response casting breaks, inspect OXM; if TLS fails to establish, editing generated JAXB classes will not fix it.

## 18. Self-assessment exercises

### Exercise 1 — Configure a SOAP 1.1 client

Use `orders.xsd` to generate the JAXB model and create three separate beans: SOAP 1.1 `SaajSoapMessageFactory`, `HttpUrlConnectionMessageSender`, and `Jaxb2Marshaller`. Wire them into `WebServiceTemplate` with a SOAP endpoint URL. Send `GetOrderRequest` and verify the XML Body QName.

### Exercise 2 — SOAP 1.2 and `VersionMismatch`

Create a SOAP 1.2 message factory and call a test endpoint supporting only SOAP 1.1. Record the Envelope namespace/Content-Type and the resulting Fault or transport error. Explain why changing `SOAPAction` or XML prefixes cannot fix this error.

### Exercise 3 — Pick the right JAXB root

Modify the XSD so a global element references a named complex type; regenerate the model and inspect `ObjectFactory`. If the class lacks `@XmlRootElement`, wrap it with `JAXBElement<T>` carrying the right QName and verify marshalling.

### Exercise 4 — Distinguish transport, OXM, and Faults

Given three failures: missing SAAJ provider, TLS handshake failure, and a response containing an `ord:status` outside the enum. Assign each to factory/sender/OXM and outline appropriate logging and tests.

### Exercise 5 — Configure mTLS and WS-Security

Design a sender using a client certificate and trusted truststore. Also identify where to configure WS-Security signatures, timestamps, and signed parts checks. Explain why mTLS alone does not satisfy a SOAP signature policy.

### Exercise 6 — Run `MockWebServiceServer`

Write a `MockWebServiceServer` test verifying the `GetOrderRequest` payload and returning `GetOrderResponse`. Assert the Java response, add a SOAP Fault test, and then add verification for the `CorrelationId` SOAP Header. Do not test only generated getters/setters.

### Exercise 7 — Timeouts and retries

A slow partner causes client timeouts after a `PlaceOrder` operation. Design a retry policy with backoff, an idempotency key, and a status query fallback. Explain why a timeout does not prove the server never processed the command.

### Exercise 8 — Comparing two partners

For Partner A (SOAP 1.1, mTLS) and Partner B (SOAP 1.2, WS-Security + MTOM), design separate template beans. Identify which components can be shared, which must stay separate, and what integration tests are required.

## 19. Checklist before promoting a SOAP client to production

| Check area | Passing criteria |
| --- | --- |
| **Contract** | WSDL/XSD versions match, all imports/includes present, SOAP port/operation verified |
| **Endpoint** | `defaultUri` points to public SOAP endpoint, not `.wsdl`; proxy routes verified |
| **Message factory** | SOAP 1.1/1.2, Envelope namespace, compatible SAAJ provider |
| **Transport sender** | Connect/read/pool timeouts, proxy, TLS trust, hostname verification, mTLS configured |
| **OXM** | Generated JAXB types, context path, `ObjectFactory`, `JAXBElement`, consistent Javax/Jakarta |
| **Validation** | Request/response XML valid against XSD; null/nil/default behavior matches contract |
| **SOAP Headers** | SOAPAction/WS-Addressing/CorrelationId match binding and QNames |
| **Security** | WS-Security tokens, signature, encryption, timestamp, certificates, replay, and signed parts verified |
| **Faults** | Clear separation of SOAP Faults, HTTP errors, timeouts, and unmarshalling errors |
| **Reliability** | Idempotent retries, backoff, circuit breaker, and concurrency limits where appropriate |
| **MTOM** | Enabled only when both sides support it, with attachment limits and security checks |
| **Testing** | `MockWebServiceServer`, schema tests, SOAP versions, TLS/mTLS, and live interop tests |
| **Observability** | Correlation IDs, error-tagged metrics, sanitized logs without tokens/passwords/sensitive raw XML |

**Conclusion:** Configuring a SOAP client in **SPRING_WEB_SERVICES** requires three clear building blocks: the **message factory** to build/parse the right SOAP Envelope version, the **message sender** to carry messages over HTTP(S) with TLS/mTLS, timeouts, and connection management, and **OXM** to map XSD-defined XML payloads to and from JAXB classes. `WebServiceTemplate` ties those pieces into a working client, yet does not replace the WSDL contract, schema validation, SOAP Fault handling, or WS-Security. By separating responsibilities clearly, isolating per-partner configurations, and testing real XML/SOAP traffic, teams can build reliable, observable, enterprise-compatible SOAP clients.
