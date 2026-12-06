# @PayloadRoot, namespace, and localPart of the root element

> **Chapter:** Message Routing  
> **Module:** SPRING_WEB_SERVICES — designing and developing contract-first SOAP services with Spring Web Services (Spring-WS), XSD/WSDL, JAXB, endpoints, SOAP clients, and interoperability testing in enterprise integration.

## 1. The problem to solve: which endpoint does a SOAP request go to?

A Spring-WS application can receive dozens of SOAP operations through a single URL, such as `POST /ws`. The HTTP URL only delivers the request to the **SOAP servlet**; Spring-WS still has to decide **which Java method** will handle the payload.

`@PayloadRoot` is a method-level annotation on an `@Endpoint` class. It declares the pair:

- **`namespace`** — the URI identifying the XML namespace of the **root element inside the SOAP Body**.
- **`localPart`** — the local name of that element itself, without a prefix.

Spring-WS typically uses `PayloadRootAnnotationMethodEndpointMapping` to associate this pair with the matching method. The Java method name, class name, XML prefix, and HTTP URL **do not substitute for** these two values.

By the end of this lesson, you will be able to:

1. Identify the payload root element of a SOAP Envelope and write its standard QName.
2. Distinguish a namespace URI from an XML prefix, and a localPart from a qualified element name.
3. Design contract-first XSD/WSDL so request roots have clear, stable QNames.
4. Write two endpoints routed via `@PayloadRoot` and send real SOAP requests.
5. Diagnose wrong-namespace errors, case sensitivity issues, missing `@Endpoint`, mapping conflicts, and `SOAPAction` configuration.
6. Write tests to guard behavior across schema changes, JAXB, interceptors, and WS-Security.

## 2. SOAP Envelope, Body, and payload root are three different layers

An illustrative SOAP 1.1 request:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Here:

- `soapenv:Envelope` is the outer SOAP wrapper element; it is not the payload root targeted by `@PayloadRoot`.
- `soapenv:Body` is the SOAP body container; it is also **not** the operation's payload root.
- `ord:GetOrderRequest` is the payload root element — the first XML element of the request payload inside the Body.
- `ord:orderId` is a **child element** of the request root; `@PayloadRoot` does not match child element names to locate an endpoint.

Model:

~~~mermaid
flowchart TD
    A["SOAP Envelope"] --> H["SOAP Header (optional)"]
    A --> B["SOAP Body"]
    B --> R["Payload root: ord:GetOrderRequest"]
    R --> C["ord:orderId"]
    R --> Q["QName = {urn:example:orders:v1}GetOrderRequest"]
    Q --> M["PayloadRootAnnotationMethodEndpointMapping"]
    M --> E["&#64;Endpoint method"]
~~~

For the request above, the annotation should read:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest")
~~~

**Do not** declare `localPart="ord:GetOrderRequest"`; `ord` is an XML instance prefix, not part of the local name. Nor should you declare `namespace="ord"` — `namespace` must be the **URI** that the prefix points to.

> **Rule for reading SOAP:** find the first element inside `SOAP Body`, determine its **actual namespace URI** and **local name**, and compare them against `@PayloadRoot`. Never guess the endpoint from the tag name alone.

## 3. QName: the true identity of an XML element

A **QName (qualified name)** is a pair consisting of a **namespace URI** and a **local name**. A convenient readable notation is:

~~~text
{urn:example:orders:v1}GetOrderRequest
└──── namespace URI ────┘└localPart─┘
~~~

Examples:

| XML Syntax | Actual QName | Matches `@PayloadRoot` above? |
|---|---|---|
| `<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1"/>` | `{urn:example:orders:v1}GetOrderRequest` | Yes |
| `<x:GetOrderRequest xmlns:x="urn:example:orders:v1"/>` | `{urn:example:orders:v1}GetOrderRequest` | Yes |
| `<GetOrderRequest xmlns="urn:example:orders:v1"/>` | `{urn:example:orders:v1}GetOrderRequest` | Yes |
| `<GetOrderRequest/>` | `{}GetOrderRequest` (no namespace) | No |
| `<ord:GetOrderRequest xmlns:ord="urn:example:orders:v2"/>` | `{urn:example:orders:v2}GetOrderRequest` | No |
| `<ord:getOrderRequest xmlns:ord="urn:example:orders:v1"/>` | `{urn:example:orders:v1}getOrderRequest` | No |
| `<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1"/>` | `{urn:example:orders:v1}GetOrderResponse` | No |

Conclusions:

- **Prefixes can change**, as long as they map to the same namespace URI.
- **A default namespace** can put unprefixed elements into the contract's namespace.
- **No namespace** is different from having namespace URI `urn:example:orders:v1`.
- **Local names are case-sensitive**. `GetOrderRequest` differs from `getOrderRequest`.
- **Namespace URIs are matched as identifiers**, not URLs for Spring-WS to fetch over HTTP. Both `urn:...` and `https://...` can be used as namespace URIs, and the value itself does not publish a service.
- Changing the URI from `v1` to `v2` **changes the QName**, even if the inner XML stays identical.

### 3.1. Default namespace and its scope

The request below still matches the same annotation:

~~~xml
<GetOrderRequest xmlns="urn:example:orders:v1">
  <orderId>ORD-1001</orderId>
</GetOrderRequest>
~~~

A default namespace on the root applies to unprefixed child elements within that scope. Conversely, declaring a default namespace only on a **child** element does not change the namespace of the already-parsed parent root.

~~~xml
<GetOrderRequest>
  <orderId xmlns="urn:example:orders:v1">ORD-1001</orderId>
</GetOrderRequest>
~~~

In the second example, `GetOrderRequest` **has no namespace**, while `orderId` does; `@PayloadRoot(namespace="urn:example:orders:v1", ...)` will not match. This is a subtle bug if you only search for the `xmlns` string without checking declaration scope.

### 3.2. Attributes do not determine the payload root

`@PayloadRoot` does not use `orderId`, an attribute like `requestId`, SOAP Headers, or text content to select a handler. For instance:

~~~xml
<ord:GetOrderRequest
    xmlns:ord="urn:example:orders:v1"
    requestId="REQ-123">
  <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
~~~

The root QName remains unchanged. Those other fields may require XSD validation or business processing, but they are **not mapping criteria for this annotation**.

## 4. Contract-first XSD determines the SOAP Body QName

Spring-WS is commonly used **contract-first**: design the XSD/WSDL before naming Java methods or generating JAXB DTOs. Consider a minimal XSD:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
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
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CancelOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="reason" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CancelOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="accepted" type="xs:boolean"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

</xs:schema>
~~~

There are two input/output global element pairs. From this schema, we already know the request QNames:

~~~text
{urn:example:orders:v1}GetOrderRequest
{urn:example:orders:v1}CancelOrderRequest
~~~

With `elementFormDefault="qualified"`, **child** elements like `orderId` and `reason` also belong to that namespace. However, **`@PayloadRoot` only matches the root element**, not child structures. If the SOAP Body has the right root but `orderId` is missing, mapping can still find the endpoint; catching invalid data depends on XML parsing/unmarshalling, schema validation, and application logic.

### 4.1. Global elements vs. named types

If the XSD declares:

~~~xml
<xs:complexType name="GetOrderRequestType">
  <xs:sequence>
    <xs:element name="orderId" type="xs:string"/>
  </xs:sequence>
</xs:complexType>

<xs:element name="GetOrderRequest" type="tns:GetOrderRequestType"/>
~~~

then the SOAP root is still **`GetOrderRequest`**, not `GetOrderRequestType`. The **global element** name is what appears in the SOAP Body; the type name only defines the data structure. In JAXB, a Java class may take its name from the type, but `@PayloadRoot` must still use the wire element's local name.

### 4.2. Which element does a WSDL message part point to?

With document/literal WSDL 1.1, an input message might look like:

~~~xml
<wsdl:message name="GetOrderInput">
  <wsdl:part name="parameters"
             element="tns:GetOrderRequest"/>
</wsdl:message>

<wsdl:message name="GetOrderOutput">
  <wsdl:part name="parameters"
             element="tns:GetOrderResponse"/>
</wsdl:message>
~~~

This is a **WSDL fragment**, not a complete WSDL. A full contract also includes `wsdl:types`, `portType`, `binding`, `service`, and namespace declarations. When reading an existing WSDL, follow `wsdl:part/@element` to find the payload root QName; **`part name="parameters"` does not create a `<parameters>` tag in the SOAP Body**.

In particular, `wsdl:operation name="GetOrder"` does not make Spring-WS automatically match the operation name against the Java method. Payload root mapping is a relationship between the **request XML** and `@PayloadRoot` — you can perfectly well name the Java method `handleLookup` as long as the annotation is right.

## 5. Spring-WS endpoint: routing two different requests

### 5.1. Class and method names are just Java code organization

An endpoint using DOM to illustrate routing and XML responses, avoiding dependence on JAXB classes not yet generated from the schema:

~~~java
package com.example.orders.endpoint;

import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import javax.xml.transform.Source;
import javax.xml.transform.dom.DOMSource;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source handleLookup(@RequestPayload Element request)
            throws ParserConfigurationException {
        String orderId = readSingleElement(request, "orderId");

        Document document = newDocument();
        Element root =
                document.createElementNS(NS, "ord:GetOrderResponse");
        root.setAttributeNS("http://www.w3.org/2000/xmlns/",
                "xmlns:ord", NS);
        document.appendChild(root);

        Element status = document.createElementNS(NS, "ord:status");
        status.setTextContent(
                "ORD-1001".equals(orderId) ? "PROCESSING" : "NOT_FOUND");
        root.appendChild(status);

        return new DOMSource(root);
    }

    @PayloadRoot(namespace = NS, localPart = "CancelOrderRequest")
    @ResponsePayload
    public Source handleCancellation(@RequestPayload Element request)
            throws ParserConfigurationException {
        readSingleElement(request, "orderId");
        readSingleElement(request, "reason");

        Document document = newDocument();
        Element root =
                document.createElementNS(NS, "ord:CancelOrderResponse");
        root.setAttributeNS("http://www.w3.org/2000/xmlns/",
                "xmlns:ord", NS);
        document.appendChild(root);

        Element accepted =
                document.createElementNS(NS, "ord:accepted");
        accepted.setTextContent("true");
        root.appendChild(accepted);

        return new DOMSource(root);
    }

    private static String readSingleElement(
            Element request, String localName) {
        NodeList matches = request.getElementsByTagNameNS(NS, localName);
        if (matches.getLength() != 1) {
            throw new IllegalArgumentException(
                    "Expected one element: " + localName);
        }
        return matches.item(0).getTextContent().trim();
    }

    private static Document newDocument()
            throws ParserConfigurationException {
        return DocumentBuilderFactory.newInstance()
                .newDocumentBuilder()
                .newDocument();
    }
}
~~~

Takeaways:

- `@Endpoint` marks the class as a **Spring-WS endpoint** when component scanning and annotation-driven infrastructure are enabled.
- `@PayloadRoot` binds **one request QName** to one method. The method names `handleLookup` and `handleCancellation` do not need to match the request root names at all.
- `@RequestPayload Element` provides the payload's DOM element; `@ResponsePayload Source` returns the XML payload for Spring-WS to wrap in a SOAP Envelope.
- `readSingleElement` is only a demo helper; it searches descendant elements at any depth and therefore does not replace strict XSD validation. In production, use JAXB/XSD models and proper validation.
- The response has its own QName, `GetOrderResponse` or `CancelOrderResponse`, not the request root. `@PayloadRoot` **is used to select the endpoint from the request**, not to auto-define the response QName.
- `DocumentBuilderFactory.newDocumentBuilder().newDocument()` here only **creates a blank DOM**, without parsing XML from an untrusted source. If an application parses input XML manually, configure it safely against XXE.

The `javax.xml.parsers` and `javax.xml.transform` imports come from JAXP in the JDK, including Java 17+/Jakarta apps. They do not imply the app uses legacy `javax.xml.bind` JAXB; in Spring Boot 3/Jakarta, JAXB belongs to `jakarta.xml.bind`.

### 5.2. Why not put the annotation on the class instead of the method?

`@PayloadRoot` maps **endpoint methods**. One `@Endpoint` class can contain many methods for different request QNames. If you forget the annotation on a method, or misspell the namespace/localPart, this mapping will not select the method for the expected request. Class-level `@Endpoint` **does not automatically supply** a localPart or WSDL global element.

In a sample app, place the endpoint package under the package scanned by `@SpringBootApplication`, enable `@EnableWs`, or use appropriate annotation-driven Spring-WS configuration. If the Spring bean is not registered in the context used by `MessageDispatcherServlet`, having the annotation in source code will not let the mapping find the handler.

## 6. Minimal configuration for routing to actually work

Correct annotations are not enough if the Spring context lacks `MessageDispatcherServlet`, endpoint mappings, and adapters. In Spring Boot integrated with Spring-WS, an illustrative configuration that explicitly registers the servlet and publishes the WSDL looks like:

~~~java
package com.example.orders.config;

import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class OrdersWsConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            soapServlet(ApplicationContext context) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition wsdl =
                new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setTargetNamespace("urn:example:orders:v1");
        wsdl.setLocationUri("/ws");
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
~~~

This example assumes `src/main/resources/orders.xsd` contains the schema from section 4 and compatible Spring Boot/Spring-WS/WSDL4J dependencies are present in the project. Do not add a manual servlet bean **a second time** if Spring Boot's auto-configuration already registers `MessageDispatcherServlet` properly. Inspect the bean registry and actual URLs instead of blindly copying all config into a running application.

Several independent layers:

| Component | Check | Failure if Misconfigured |
|---|---|---|
| `MessageDispatcherServlet` | HTTP mapping `/ws/*` | POST to `/ws` returns 404 or misses Spring-WS |
| `@EnableWs` and endpoint config | Endpoint mappings/adapters registered | `@PayloadRoot` is not recognized |
| `@Endpoint` and component scanning | `OrderEndpoint` bean exists in servlet context | Requests with valid QName still find no handler |
| `orders.xsd` | Global elements in `v1` namespace | WSDL/XSD does not match XML expected by the endpoint |
| `DefaultWsdl11Definition` | GET `/ws/orders.wsdl` returns right contract | Client cannot fetch/generate proxy or gets wrong contract |
| `@PayloadRoot` | Request QName matches one method | Dispatcher finds no matching endpoint |

`DefaultWsdl11Definition` can infer operations from global elements ending in `Request` and `Response`. With the sample schema, operations `GetOrder` and `CancelOrder` may be generated. **Always read the actual published WSDL** to verify `portType`, message parts, SOAP binding, and endpoint address; do not infer them with certainty from filenames alone.

### 6.1. Request processing flow

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as MessageDispatcherServlet
    participant D as MessageDispatcher
    participant M as PayloadRootAnnotationMethodEndpointMapping
    participant A as EndpointAdapter
    participant E as OrderEndpoint

    C->>S: POST /ws, SOAP Body root GetOrderRequest
    S->>D: SOAP message
    D->>M: Find endpoint for request
    M-->>D: handleLookup
    D->>A: Invoke matching handler
    A->>E: @RequestPayload Element
    E-->>A: @ResponsePayload Source
    A-->>D: XML response
    D-->>S: SOAP response
    S-->>C: HTTP response + SOAP Envelope
~~~

The diagram above omits interceptors, Fault paths, security, and transport details. In a real application, there may be multiple `EndpointMapping` and `EndpointAdapter` beans; the infrastructure selects based on registered mappings along with their order/applicability conditions. `@PayloadRoot` only describes one **mapping approach**, not the entire dispatcher.

## 7. Sending SOAP requests and verifying routing over HTTP

### 7.1. GetOrderRequest

Save `get-order.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
  <soapenv:Body>
    <o:GetOrderRequest>
      <o:orderId>ORD-1001</o:orderId>
    </o:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Send SOAP 1.1 over HTTP POST:

~~~bash
curl -i -sS \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: ""' \
  --data-binary @get-order.xml \
  http://localhost:8080/ws
~~~

In PowerShell on Windows, invoke `curl.exe` and keep the command on one line if needed. The `SOAPAction: ""` header only illustrates an empty SOAPAction for a test environment and is not necessarily valid for a partner contract. If the WSDL binding requires a specific action, the client must follow it.

A structurally successful response might look like:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
  <soapenv:Body>
    <o:GetOrderResponse>
      <o:status>PROCESSING</o:status>
    </o:GetOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

`@PayloadRoot` itself only explains why `handleLookup` was chosen. The `PROCESSING` content comes from demo logic, not automatically from the mapping. Prefixes like `o` or `soapenv` may differ in the response while preserving the same XML semantics.

### 7.2. CancelOrderRequest

Save `cancel-order.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
  <soapenv:Body>
    <o:CancelOrderRequest>
      <o:orderId>ORD-1001</o:orderId>
      <o:reason>Customer request</o:reason>
    </o:CancelOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Send to the same URL:

~~~bash
curl -i -sS \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: ""' \
  --data-binary @cancel-order.xml \
  http://localhost:8080/ws
~~~

The result from `handleCancellation` may contain:

~~~xml
<o:CancelOrderResponse xmlns:o="urn:example:orders:v1">
  <o:accepted>true</o:accepted>
</o:CancelOrderResponse>
~~~

**Key observation:** Both requests go to the **same URL** yet are dispatched by **two different QNames**:

| HTTP URL | Payload QName | Java method |
|---|---|---|
| `POST /ws` | `{urn:example:orders:v1}GetOrderRequest` | `handleLookup` |
| `POST /ws` | `{urn:example:orders:v1}CancelOrderRequest` | `handleCancellation` |

This is the core advantage of message routing: a single transport endpoint serves multiple SOAP operations without creating a separate HTTP URL for each method.

### 7.3. Do not mix SOAP 1.1 with SOAP 1.2

In the examples above, SOAP 1.1 uses the Envelope namespace:

~~~text
http://schemas.xmlsoap.org/soap/envelope/
~~~

SOAP 1.2 uses a different namespace:

~~~text
http://www.w3.org/2003/05/soap-envelope
~~~

SOAP 1.2 typically uses media type `application/soap+xml`; actions are specified according to the relevant profile/binding. If an HTTP request is rejected due to SOAP version or Content-Type, `@PayloadRoot` may **never even get a chance** to process the message. Check the protocol layer before blaming QNames.

## 8. @PayloadRoot and JAXB: a Java class is not a QName

In production projects, endpoints usually accept JAXB objects instead of DOM. With the `GetOrderRequest` schema, code generation tools may produce a class such as `GetOrderRequest` or `GetOrderRequestType`, sometimes via `ObjectFactory` and `JAXBElement`.

Endpoint sketch:

~~~java
@Endpoint
public class OrderJaxbEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse lookup(
            @RequestPayload GetOrderRequest request) {
        GetOrderResponse response = new GetOrderResponse();
        response.setStatus("PROCESSING");
        return response;
    }
}
~~~

This is an **illustrative snippet**. To run in a specific project, you need JAXB classes, adapters, and root-element annotations matching your tooling/version. Some XSDs generate `JAXBElement<GetOrderRequestType>` instead of a `GetOrderRequest` class; the method signature must then be adjusted to match what the endpoint adapter supports.

Even when Java code changes:

- `@PayloadRoot(namespace, localPart)` **still matches the XML payload QName**.
- Renaming the Java method from `lookup` to `getOrder` does not alter the wire protocol.
- Renaming the Java class/DTO does not alter the QName **if** the JAXB binding preserves the global element.
- Changing `@XmlRootElement(name=...)` or the root `JAXBElement` can cause marshalled XML to diverge from the XSD even when request routing still works.
- Successful JAXB unmarshalling does not guarantee that all `minOccurs`, `pattern`, or `maxInclusive` facets have been enforced by an XSD validator.

When using `Jaxb2Marshaller`, context paths/packages/annotated classes must align with the JAXB-generated model. On Jakarta-based Spring stacks, choose `jakarta.xml.bind` runtime and APIs consistently; never mix them randomly with legacy `javax.xml.bind`.

## 9. SOAPAction, WS-Addressing Action, and PayloadRoot are distinct

Spring-WS offers mapping options beyond payload root, such as `@SoapAction` and WS-Addressing Action mapping when configured. These signals refer to **different aspects** of a request:

| Signal | Where is it found? | Strengths / Limitations |
|---|---|---|
| HTTP URL | HTTP request line + servlet mapping | Selects servlet/transport; does not select Java method by QName |
| `@PayloadRoot` | QName of root element in SOAP Body | Clear under contract-first XSD; independent of XML prefixes |
| SOAPAction | SOAP 1.1 HTTP header per binding | Useful for legacy contracts; may be empty/vary across partners |
| WS-Addressing Action | WS-Addressing SOAP Header | Fits contracts/policies using WS-Addressing; must be enabled and configured |

For example, in one XSD contract, both `GetOrderRequest` and `CancelOrderRequest` may share `/ws` while having different actions. `@PayloadRoot` still differentiates requests by the XML Body. If multiple endpoint mappings are configured simultaneously, **ordering and match conditions** affect the final selection; do not assume one mapping always overrides another.

A safe design approach:

1. Pick one **primary routing source** suited to the contract.
2. Keep WSDL operations, message elements, and actions consistent.
3. Do not create two competing handlers for the same QName without an explicit purpose and clear rules.
4. Test cases where the action is right but the payload root is wrong, and where the payload is right but the action is wrong.
5. Never use `SOAPAction` or payload QName as a substitute for caller **authentication/authorization**.

### 9.1. When should you choose payload-root routing?

`@PayloadRoot` is especially well suited when:

- The SOAP contract is **document/literal** and input messages bind to stable global XSD elements.
- A single endpoint URL serves multiple operations with distinct request roots.
- The system has polyglot clients: Java, CXF/JAX-WS, .NET, ESB; all can exchange identical XML.
- You want dispatch testing driven clearly by SOAP Body rather than Java method names.
- Operation names and internal Java service names may evolve while keeping the XML contract stable.

It is less suitable when **multiple logical operations intentionally share the same payload root QName** and must be distinguished via an action or header mechanism. In that case, design appropriate message routing and bindings; you cannot register two identical `@PayloadRoot` annotations and expect the framework to tell them apart by child data.

## 10. QName collisions and contract versioning

A core design rule: **each request QName within an endpoint mapping's scope should map unambiguously to one handler**.

Example to avoid within the same mapping context:

~~~java
@PayloadRoot(namespace = "urn:example:orders:v1",
             localPart = "GetOrderRequest")
public Source lookupA(@RequestPayload Element request) { /* ... */ }

@PayloadRoot(namespace = "urn:example:orders:v1",
             localPart = "GetOrderRequest")
public Source lookupB(@RequestPayload Element request) { /* ... */ }
~~~

Both methods declare the same request QName; the mapping lacks enough information to tell them apart. Depending on framework detection, the system may fail while building the mapping or behave unpredictably. Never rely on one method being chosen "by accident."

### 10.1. When releasing v2

A v2 contract might use:

~~~text
{urn:example:orders:v1}GetOrderRequest
{urn:example:orders:v2}GetOrderRequest
~~~

These are **two different QNames**. If you want to support both:

~~~java
@PayloadRoot(namespace = "urn:example:orders:v1",
             localPart = "GetOrderRequest")
@ResponsePayload
public Source handleV1(@RequestPayload Element request) { /* ... */ }

@PayloadRoot(namespace = "urn:example:orders:v2",
             localPart = "GetOrderRequest")
@ResponsePayload
public Source handleV2(@RequestPayload Element request) { /* ... */ }
~~~

Each method must also return an XML response in the matching namespace/version with compatible logic. The snippet omits method bodies. Adding a v2 method alone is not enough: you must manage **WSDL/XSD v2**, SOAP Faults, JAXB, security policies, and client migration.

You can use two separate URLs or a single URL; that is a **transport/deployment** decision and does not alter QName matching principles. If sharing a servlet/context, v1 and v2 requests can enter the same dispatcher unless additional separation is configured.

### 10.2. Commonly overlooked breaking changes

| Change | Can break `@PayloadRoot` routing? | Why |
|---|---|---|
| Rename prefix `ord` to `x`, keep URI | No | Prefix is not part of the QName |
| Switch to default namespace with right URI | No | QName does not change |
| Change `targetNamespace` from `v1` to `v2` | Yes | Request QName changes |
| Change case of the root element | Yes | `localPart` changes |
| Change XSD type while keeping global element QName | Not necessarily routing; can still break binding/validation | Root QName stays the same, inner content may change |
| Rename Java endpoint method | No, if annotation stays unchanged | Routing does not use the Java method name |
| Rename WSDL operation while keeping request root | Not necessarily payload mapping; can break client generation | Operation contract and SOAPAction may change |
| Rename XML child `orderId` to `orderCode` | Not necessarily routing; can break XSD/JAXB | Root QName is unchanged but schema changed |

**Just because a request found an endpoint does not mean it is valid against the contract.** Routing is one step; unmarshalling, schema validation, authorization, and business processing are separate steps.

## 11. Diagnosing "no endpoint found" by layer

When a SOAP request is not handled, there can be many causes. **Not every HTTP 404 or SOAP Fault is caused by a wrong `@PayloadRoot`.**

### 11.1. Diagnostic flowchart

~~~mermaid
flowchart TD
    A["Send SOAP request"] --> B{"Did HTTP URL reach servlet?"}
    B -->|No| C["Check /ws/* mapping, context path, port"]
    B -->|Yes| D{"Can SOAP Envelope be parsed?"}
    D -->|No| E["Check SOAP version, XML, Content-Type"]
    D -->|Yes| F{"Is Payload QName correct?"}
    F -->|No| G["Compare namespace URI and localPart"]
    F -->|Yes| H{"Is @Endpoint in context?"}
    H -->|No| I["Check component scan, @EnableWs, bean context"]
    H -->|Yes| J{"Do mapping/adapter support it?"}
    J -->|No| K["Check EndpointMapping, EndpointAdapter"]
    J -->|Yes| L["Check unmarshalling, XSD, security, business logic"]
~~~

Step-by-step checks in order:

1. **HTTP URL:** verify the request POSTs to the right servlet path (e.g., `/ws`), port, and context path; `GET /ws/orders.wsdl` is a different operation.
2. **SOAP Envelope:** check well-formed XML, SOAP 1.1/1.2, media type, and `SOAPAction`.
3. **Root QName:** extract the first element inside Body; compare its **actual** namespace URI and local name against the annotation.
4. **Bean registration:** confirm the `@Endpoint` class is within component scan and in `MessageDispatcherServlet`'s application context.
5. **Endpoint mapping:** check that `PayloadRootAnnotationMethodEndpointMapping` exists; other mappings may also participate in handler selection.
6. **Endpoint adapter:** once a handler is found, are its method parameter and return types supported?
7. **XSD/JAXB/security/business:** if the right handler was found, the failure may lie in XML data or another policy.

### 11.2. XML errors that are hard to spot visually

| Symptom | Cause | Fix |
|---|---|---|
| `<GetOrderRequest/>` does not match | Root has no namespace | Attach the right namespace via prefix or default `xmlns` |
| `<ord:GetOrderRequest>` fails as undeclared prefix | Malformed XML | Declare `xmlns:ord="urn:example:orders:v1"` |
| Prefix changed and routing started failing | Namespace URI was accidentally altered when changing prefix | Compare URIs with a namespace-aware parser |
| `urn:example:orders:v1/` does not match `urn:example:orders:v1` | Trailing `/` is a different URI character | Use the exact published URI |
| `http://...` does not match `https://...` | Namespace URIs differ | Do not change namespace scheme to match TLS |
| `getOrderRequest` does not match `GetOrderRequest` | XML local names are case-sensitive | Preserve exact `localPart` casing |
| Right root, wrong child namespace | Routing may still match; XSD/JAXB fails afterward | Check `elementFormDefault` and child QNames |
| SOAP Header holds `GetOrderRequest`, Body has something else | Header is not the payload root | Place the request element directly inside Body |
| Multiple top-level elements in Body | Ambiguous contract / violates expected profile | Design clean document/literal messages, validate against WSDL/XSD |
| `@Endpoint` class outside component scan | Annotation is not registered as a bean | Fix package scanning or bean configuration |

A practical tip: **compare URI + local name using a namespace-aware XML parser**. Grepping for `<GetOrderRequest>` or comparing raw XML text breaks easily with different prefixes, default namespaces, or formatting.

### 11.3. Right root, still failing

Suppose the server expects:

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
  <o:orderId>ORD-1001</o:orderId>
</o:GetOrderRequest>
~~~

Yet the client sends:

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
  <o:orderCode>ORD-1001</o:orderCode>
</o:GetOrderRequest>
~~~

Both have the **same root QName**, so `@PayloadRoot` can route successfully. However, the XSD specifies `orderId`, so:

- If `PayloadValidatingInterceptor` is enabled, the request should be caught as schema-invalid.
- With JAXB binding, an unmarshalling error or missing field may occur, depending on the JAXB model and configuration.
- If a DOM endpoint reads fields manually, `readSingleElement("orderId")` in the example will throw an exception.
- Without proper checks, invalid data could travel deeper into the business service.

This is the difference between **message routing** and **contract validation**.

## 12. Validation, SOAP Faults, and routing-related interceptors

### 12.1. Validate schema after identifying request type

`@PayloadRoot` does not replace `PayloadValidatingInterceptor`. To validate requests/responses against XSD, a Spring-WS configuration commonly implements `WsConfigurer`:

~~~java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class ValidationWsConfig implements WsConfigurer {

    private final XsdSchema ordersSchema;

    public ValidationWsConfig(XsdSchema ordersSchema) {
        this.ordersSchema = ordersSchema;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validation =
                new PayloadValidatingInterceptor();
        validation.setXsdSchema(ordersSchema);
        validation.setValidateRequest(true);
        validation.setValidateResponse(true);
        interceptors.add(validation);
    }
}
~~~

**This is an intentionally organized alternative/supplementary configuration**—do not paste a second `@EnableWs` class into the same application context if you already have the configuration from section 6. In practice, merge `WsConfigurer` into the existing configuration class, inject the appropriate `XsdSchema`, and ensure requests/responses across all served namespaces are validated against the proper schemas. A global validator that only knows one service's schema can reject valid messages for another contract.

### 12.2. SOAP Faults when mapping fails

"No matching endpoint found" happens at **dispatch/mapping**; XSD/JAXB data errors occur at other stages. A setup may return a SOAP Fault or an HTTP error response depending on SOAP version, message factory, and resolvers. Do not instruct clients to rely on an English string in a fault reason to infer QName errors.

A well-designed fault mechanism should only expose permitted information, such as:

- Invalid XML or request data: caller-side error when SOAP version/profile is valid.
- Internal error: server error, without leaking stack traces, bean names, file paths, or security keys.
- Declared business error: SOAP Fault detail matching the XSD/WSDL contract.
- Security error: policy-compliant error, avoiding excessive authentication details.

Spring-WS provides `EndpointExceptionResolver` implementations that map exceptions to SOAP Faults, but **not every parsing, routing, transport, or WS-Security error goes through the same endpoint resolver**. Test failures directly at each layer.

### 12.3. Interceptors are not a prerequisite for @PayloadRoot to work

`EndpointInterceptor` can handle XSD validation, correlation IDs, logging, authorization context, or WS-Security depending on design. However:

- Endpoint mapping selects the handler by QName; interceptors are generally additional steps in the dispatch chain.
- Interceptor ordering across request, response, and fault paths can matter.
- Do not log sensitive SOAP Bodies, tokens, or attachments at debug level in production.
- If mappings change, verify that security interceptors still apply to the new handlers.
- A SOAP request malformed at the parser level may be rejected before endpoint interceptors even run.

**Never treat a namespace URI or localPart as proof of authentication.** A caller can craft XML with the right QName; only security/authentication and business authorization decide whether an operation is allowed to proceed.

## 13. XML security and WS-Security with QName routing

### 13.1. QName matching does not solve XML parser security

Even just to inspect the root element, the server must read SOAP XML off the wire. Risks like XXE, DTDs/external entities, deeply nested XML, oversized payloads, or memory-heavy attachment decoding must be controlled at the **parser, message factory, HTTP, and resource-limit** layers—not in `@PayloadRoot`.

Minimum checklist:

- Configure XML parsers and schema resolution with a secure profile, restricting disallowed external entities/DTDs.
- Limit HTTP body size, XML nesting depth, element/attribute counts, and processing timeouts.
- Control multipart/MTOM attachment sizes, total decoded bytes, and resource lifecycles.
- Never trust client-supplied MIME types, namespaces, or QNames to grant access.
- Protect logs, tracing, and Fault details from leaking sensitive data.

### 13.2. WS-Security must protect the routed message itself

In enterprise integrations, WS-Security may require XML signatures, encryption, Timestamps, tokens, and certificates. When the SOAP Body is signed, changing the root QName, namespace, or XML canonicalization can affect the signature; a request matching `@PayloadRoot` does not prove the signature is valid.

Questions to verify with partners:

1. Which Body/Header parts must be signed or encrypted?
2. Which algorithms, profiles, canonicalization, and WS-SecurityPolicy are used?
3. How are keystores, truststores, certificate chains, rotation, and timestamp tolerance configured?
4. Do all endpoint mappings apply the proper security interceptor or security policy?
5. Are SOAP 1.1/1.2, MTOM/XOP, and attachment signing supported on both sides?
6. Are clients with missing signatures or expired tokens rejected **before business logic runs**?

**TLS and WS-Security are different:** TLS protects the transport connection; WS-Security protects message parts per policy and can span intermediaries. Never assume HTTPS satisfies a client's WS-Security requirements.

### 13.3. Interoperability with CXF/JAX-WS and .NET

Spring-WS endpoint mapping does not require Spring on the client. A JAX-WS/CXF proxy generated from WSDL or a .NET SOAP client sends the right XML payload QName, and a Spring-WS server routes it normally if:

- The client follows global elements, namespaces, SOAP binding/version, and XSD types.
- WSDL operations/bindings match the published document.
- Action headers, WS-Addressing/WS-Security, and transport align.
- SOAP Faults follow a profile the client understands.
- The client actually emits the expected XML — not merely a Java method signature with the right name.

With code-first clients, annotations and code-generation tools can produce a different root QName if wrapper names or namespaces are inferred differently from the contract-first WSDL. Always **capture the actual request XML** and inspect the QName rather than assuming all tools emit the same wire message.

## 14. Testing QName-based routing

A solid test suite must cover both **QName-equivalent cases** (changing prefix without changing URI) and **non-equivalent cases** (changing namespace or localPart). Do not test only one happy path.

### 14.1. MockWebServiceClient sending XML payloads

Once the endpoint and context from earlier sections are in place, use `spring-ws-test`:

~~~java
import javax.xml.transform.Source;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

@SpringBootTest
class OrderRoutingTest {

    @Autowired
    ApplicationContext context;

    @Test
    void routesGetOrderByNamespaceAndLocalPart() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(context);

        Source request = new StringSource("""
            <x:GetOrderRequest xmlns:x="urn:example:orders:v1">
              <x:orderId>ORD-1001</x:orderId>
            </x:GetOrderRequest>
            """);

        Source expected = new StringSource("""
            <r:GetOrderResponse xmlns:r="urn:example:orders:v1">
              <r:status>PROCESSING</r:status>
            </r:GetOrderResponse>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(payload(expected));
    }
}
~~~

Meaning of the test:

- The request uses prefix `x` instead of `ord` from the annotation/sample, yet the URI is unchanged so it still routes to `handleLookup`.
- The expected response uses prefix `r` rather than `x`, while XML semantics remain identical.
- The test confirms the request is handled and the returned payload matches the expected structure; it **does not** yet prove HTTP servlet mapping, proxies, TLS, or WSDL publication.

This test snippet requires `spring-ws-test` (test scope), JUnit, Spring test, the endpoint, and XML config from previous sections. Do not run it directly unless those pieces exist in the project.

### 14.2. Mandatory test cases table

| Case | SOAP Body Root | Expected |
|---|---|---|
| Valid GetOrder | `{urn:example:orders:v1}GetOrderRequest` | `handleLookup` |
| Different prefix, right URI | `{urn:example:orders:v1}GetOrderRequest` | Still `handleLookup` |
| Right default `xmlns` | `{urn:example:orders:v1}GetOrderRequest` | Still `handleLookup` |
| Valid CancelOrder | `{urn:example:orders:v1}CancelOrderRequest` | `handleCancellation` |
| No namespace | `{}GetOrderRequest` | Does not match `v1` `@PayloadRoot` |
| Unsupported v2 namespace | `{urn:example:orders:v2}GetOrderRequest` | Does not match `v1` `@PayloadRoot` |
| Wrong casing | `{urn:example:orders:v1}getOrderRequest` | Does not match |
| Valid root, missing `orderId` | `{urn:example:orders:v1}GetOrderRequest` | Mapping may match; schema/business must reject |
| Wrong HTTP URL | Request never reaches servlet | Endpoint does not run despite right QName |
| Wrong SOAP protocol | Parsing/message factory rejects | Do not blame mapping |

For negative cases, send SOAP over HTTP tests and verify **no business side effects occur**, along with appropriate fault/status responses. If the environment has other mappings such as `SOAPAction`, verify there is no unexpected fallback routing a wrong-QName request by action.

### 14.3. Testing with curl and XML capture

Command to send a SOAP request to a dev server:

~~~bash
curl -i -sS \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: ""' \
  --data-binary @get-order.xml \
  http://localhost:8080/ws
~~~

Capture and verify:

- HTTP status and SOAP version.
- Request QName emitted after serialization.
- Response payload QName and child data.
- SOAP Fault for wrong-namespace or malformed XML requests.
- Correlation ID (if present), without logging sensitive info.

Run similar checks from real partner clients (CXF/JAX-WS/.NET) to verify **interoperability**. `MockWebServiceClient` is great for testing Java endpoints, while HTTP/client tests confirm packaging and transport.

## 15. Practice exercises with answers

### Exercise 1. Must @PayloadRoot be changed when the prefix changes?

Server uses:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest")
~~~

Client A sends:

~~~xml
<a:GetOrderRequest xmlns:a="urn:example:orders:v1"/>
~~~

Client B sends:

~~~xml
<b:GetOrderRequest xmlns:b="urn:example:orders:v1"/>
~~~

**Question:** Do both requests reach the same method?

**Answer:** Yes, considering `@PayloadRoot` alone; both share the QName `{urn:example:orders:v1}GetOrderRequest`. Whether the XML instance uses prefix `a` or `b` does not alter the element's namespace URI. Of course, request content must still be XSD-valid; these empty samples only illustrate QNames.

### Exercise 2. Why does placing the default namespace elsewhere break routing?

Two XMLs:

~~~xml
<!-- A -->
<GetOrderRequest xmlns="urn:example:orders:v1">
  <orderId>ORD-1001</orderId>
</GetOrderRequest>
~~~

~~~xml
<!-- B -->
<GetOrderRequest>
  <orderId xmlns="urn:example:orders:v1">ORD-1001</orderId>
</GetOrderRequest>
~~~

**Question:** Which sample matches `@PayloadRoot(namespace="urn:example:orders:v1", localPart="GetOrderRequest")`?

**Answer:** Only sample A. Sample B has a namespaceless `GetOrderRequest` root; `orderId`'s namespace cannot alter its parent element's QName.

### Exercise 3. Is the WSDL operation name the localPart?

WSDL declares operation `GetOrder`, input message uses part `element="tns:GetOrderRequest"`. The Java method is named `handleLookup`. What is the right `localPart`?

**Answer:** `GetOrderRequest`, because that global element sits in the SOAP Body. The operation name `GetOrder` and Java method `handleLookup` are not the payload root name.

### Exercise 4. Why does the same URL handle two methods?

Send `GetOrderRequest` and `CancelOrderRequest` to `POST /ws`. Both belong to namespace `urn:example:orders:v1`.

**Answer:** Each request has a different QName local part; `PayloadRootAnnotationMethodEndpointMapping` selects the corresponding method based on the element even though the servlet URL is identical.

### Exercise 5. Right root, schema-invalid payload

Client sends `GetOrderRequest` with `orderCode` instead of `orderId`. Can we conclude the mapping failed?

**Answer:** No. The root QName can still match; the error belongs to **schema validation**, JAXB/unmarshalling, or business logic. Check which stage rejected the request and the corresponding SOAP Fault.

### Exercise 6. A v2 changes the namespace

v1 is `urn:example:orders:v1`; v2 is `urn:example:orders:v2`. A v2 client sends the same root name `GetOrderRequest`. The server only has the v1 annotation. What happens?

**Answer:** The v1 `@PayloadRoot` does not match. To support v2, map the v2 QName and publish the matching contract; if both run concurrently, test responses, faults, security, and JAXB for each version.

### Exercise 7. SOAPAction does not replace security

A partner sends the right `SOAPAction` and right root QName without the required SOAP signature. Should the business service be allowed to run?

**Answer:** No. `SOAPAction` and `@PayloadRoot` select a handler; they **do not verify authenticity or authorization**. Requests must pass authentication/WS-Security and business authorization per policy.

## 16. Design and operations checklist

### Before writing @PayloadRoot

- [ ] Inspect WSDL input message `wsdl:part/@element` or global elements in the XSD.
- [ ] Record the full QName `{namespaceURI}localPart` for every request.
- [ ] Keep `targetNamespace` consistent across XSD, WSDL, and endpoints.
- [ ] Understand `elementFormDefault` and child element namespaces without confusing them with the root QName.
- [ ] Ensure each request QName maps unambiguously to one handler within the mapping scope.
- [ ] Do not rely on Java method names, JAXB type names, or `SOAPAction` in place of element QNames.

### When configuring Spring-WS

- [ ] `@Endpoint` is component-scanned into a bean.
- [ ] `@EnableWs`/annotation-driven config is active in the servlet's context.
- [ ] `MessageDispatcherServlet` receives POSTs at the expected URL.
- [ ] `@PayloadRoot(namespace, localPart)` uses exact URI and case-sensitive local name.
- [ ] `@RequestPayload` and `@ResponsePayload` have matching JAXB/DOM/Source adapters.
- [ ] WSDL is published and contains accurate input/output elements, SOAP version, and `soap:address`.
- [ ] If using `@SoapAction` or WS-Addressing, verify mapping order and overlap cases.

### During testing and release

- [ ] Test changing prefixes/default namespace while keeping QName; must route identically.
- [ ] Test changing URI or localPart; must not match the unintended mapping.
- [ ] Test right root with invalid child; XSD/JAXB validation must catch it.
- [ ] Test duplicate mappings or multiple mappings so the wrong handler is never picked.
- [ ] Test SOAP 1.1/1.2 and `Content-Type` per contract.
- [ ] Test SOAP Faults for routing, validation, security, and business errors.
- [ ] Harden XML parser and resource limits; do not log sensitive payloads.
- [ ] Verify WS-Security signatures/tokens/certificates across every dispatch path.
- [ ] Include tests over HTTP and from independent clients generated from the WSDL.
- [ ] Treat every namespace/version change as a contract change with a client migration plan.

**Key takeaway:** In Spring Web Services, `@PayloadRoot` binds a **Java method** to the **QName of the first element inside the SOAP Body**. A QName is the `{namespaceURI}localPart` pair; XML prefixes, WSDL operation names, Java class names, and HTTP paths are no substitute. A resilient contract-first SOAP service starts with clear XSD/WSDL, unambiguous routing, and thorough testing across validation, Faults, security, and client interoperability.
