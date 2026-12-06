# No Matching Endpoint, Duplicate Configuration, and Routing Diagnostics

A common issue when building SOAP services with **Spring Web Services (Spring-WS)** is that clients send requests to the right URL—even downloading the WSDL successfully—yet the server still logs something like **"No endpoint mapping found"**. In other cases, after adding a new endpoint, the application reports duplicate mappings, fails at startup, or routes requests to an unexpected handler.

These two symptoms are not necessarily caused by XSD, JAXB, or business bugs. They usually occur at the **message routing layer**: how far did the request travel, what signal is Spring-WS using to select an endpoint, how many mappings are competing, and which component actually invokes the selected method?

This lesson belongs to the **Message Routing** chapter of the **SPRING_WEB_SERVICES** module. Across the module, SOAP contracts are built **contract-first** with XSD/WSDL; JAXB maps XML to Java; `@Endpoint` executes business logic; and SOAP clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility tests ensure reliable enterprise integration. Here, the focus is on **no matching endpoint, duplicate routing configurations, and systematic diagnostics**, rather than blindly tweaking annotations or WSDLs.

## 1. SOAP routing is a chain of decisions, not a single URL lookup

Suppose a system publishes:

~~~text
Public WSDL:     https://api.example.org/soap/orders.wsdl
SOAP endpoint:   https://api.example.org/soap
Backend servlet: http://orders-app:8080/ws
Payload QName:   {urn:example:orders:v1}GetOrderRequest
~~~

A successful request must pass through these stages:

~~~mermaid
flowchart TD
    A["SOAP client"] --> B["Gateway / reverse proxy<br/>URL, TLS, HTTP method"]
    B --> C["MessageDispatcherServlet<br/>servlet mapping /ws/*"]
    C --> D["WebServiceMessageFactory<br/>SOAP Envelope + Body"]
    D --> E["EndpointMapping<br/>QName / SOAPAction / strategy"]
    E --> F["EndpointAdapter<br/>@RequestPayload arguments"]
    F --> G["@Endpoint method<br/>application service"]
    G --> H["Response marshalling<br/>or SOAP Fault"]
    H --> I["HTTP/SOAP response to client"]
~~~

| Layer | Question | Typical Failure |
| --- | --- | --- |
| **Gateway/transport** | Are URL, method, TLS, and internal routing right? | HTTP 404 from proxy, TLS handshake failure |
| **Message factory** | Can SOAP version, Content-Type, and Envelope be parsed? | SOAP 1.1/1.2 mismatch, malformed XML |
| **Endpoint mapping** | Does Payload QName or action match a handler? | No mapping found, or competing mappings |
| **Endpoint adapter** | Are the selected method's parameter/return types supported? | No matching adapter, unsupported JAXB type |
| **Interceptor/security** | Does the request pass validation, signatures, tokens, and policy? | Rejected before endpoint runs |
| **Endpoint/business** | Did the handler succeed? | Exception, SOAP Fault, schema-invalid response |

**First principle:** never blame `@PayloadRoot` for every HTTP 404/500 or SOAP Fault. Identify **the first layer that failed**.

## 2. `@PayloadRoot` routes by QName, not class name or URL

In Spring-WS, a common mechanism is `PayloadRootAnnotationMethodEndpointMapping`, which maps `@PayloadRoot`-annotated methods by the expanded name (**QName**) of the payload's root element inside the SOAP Body.

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderService service;

    public OrderEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        OrderStatusType status = service.findStatus(request.getOrderId());
        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(status);
        return response;
    }
}
~~~

This example assumes `GetOrderRequest`, `GetOrderResponse`, and `OrderStatusType` were generated from XSD, `OrderService` is implemented, and Spring-WS has matching endpoint adapters/JAXB bindings enabled. Do not infer from this snippet that every XJC-generated class has `@XmlRootElement`: mapping depends on the schema and toolchain.

Matching request:

~~~xml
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

QName used for mapping: `{urn:example:orders:v1}GetOrderRequest`.

### 2.1. Prefixes do not determine mapping

The following XML still has the **same QName**:

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <o:orderId>ORD-1024</o:orderId>
</o:GetOrderRequest>
~~~

However, these cases have **different QNames**:

~~~xml
<!-- Different namespace URI -->
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v2"/>

<!-- Different local name because XML is case-sensitive -->
<ord:getOrderRequest xmlns:ord="urn:example:orders:v1"/>

<!-- No namespace, even though the tag name looks identical -->
<GetOrderRequest/>
~~~

**Do not edit `@PayloadRoot` to match a prefix shown in XML.** Prefixes are aliases; what gets compared is the **exact namespace URI** and **exact local name**. Changing namespace `v1` to `v2` changes the contract's identity and can impact WSDL, JAXB, and clients alike.

### 2.2. Only the payload root is examined—do not confuse with SOAP Headers

`@PayloadRoot` typically routes by the root element **inside the SOAP Body**. It does not use:

- The names `soapenv:Envelope` or `soapenv:Body`.
- A SOAP Header containing `CorrelationId` or `wsse:Security`.
- The Java class name or method name `getOrder`.
- The WSDL `portType` or `operation` name via automatic string matching.
- The URL `/ws` or `orders.wsdl`.

WSDL and XSD define the contract's root elements; annotations in Spring-WS must align with the root QName that SOAP clients actually send.

## 3. Contract-first example: from XSD/WSDL to routing key

An abbreviated XSD for order lookup:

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

In document/literal WSDL 1.1, `wsdl:part` can reference a global element:

~~~xml
<!-- WSDL excerpt; wsdl/ord/tns are declared on definitions. -->
<wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="ord:GetOrderRequest"/>
</wsdl:message>
<wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters" element="ord:GetOrderResponse"/>
</wsdl:message>
<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
    </wsdl:operation>
</wsdl:portType>
~~~

Here `GetOrder` is the **WSDL operation name**, while `GetOrderRequest` is the **payload root name**. With `@PayloadRoot`, Spring-WS uses `GetOrderRequest` and its namespace, rather than inferring `getOrder` from `wsdl:operation`.

Beyond `portType` and `message`, a real published WSDL also needs a `binding`, `service`, and `port` matching SOAP 1.1/1.2, a reachable `soap:address`, and resolvable XSD imports/includes. A syntactically valid WSDL pointing to the wrong backend still causes clients to fail **before** reaching endpoint routing.

## 4. When no matching endpoint is found, where could the system have failed?

Messages like **"No endpoint mapping found for [...]"** are informative because they usually indicate Spring-WS reached the handler lookup stage yet **found no matching mapping in the current configuration**. However, the exact HTTP status a client sees depends on Spring-WS version, message receiver, SOAP binding, and error configuration; never assume "no endpoint" always produces one specific SOAP Fault automatically.

### 4.1. The request never reached Spring-WS

Example:

~~~text
Client POST https://api.example.org/soap
Proxy wrongly rewrites to /orders
MessageDispatcherServlet only maps /ws/*
→ request never enters the SOAP servlet.
~~~

The symptom might be an HTTP 404 from the gateway/container or a different servlet handling the request. **Do not touch `@PayloadRoot`** here. Verify public URL → proxy rewrite → servlet mapping.

### 4.2. SOAP parsing failed

A client sends a SOAP 1.2 Envelope with incompatible SOAP 1.1 headers, sends JSON instead of XML, or sends a malformed XML Envelope. The message factory may reject it before the endpoint mapping receives a valid root payload.

Inspect **`Content-Type`**, SOAP Envelope namespace, encoding, and the actual HTTP status/SOAP Fault. Changing mapping annotations cannot fix broken XML.

### 4.3. Payload QName differs from configuration

`@PayloadRoot` declares:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest")
~~~

Yet the client sends:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v2">
    <ord:orderId>ORD-1024</ord:orderId>
</ord:GetOrderRequest>
~~~

The local name matches, while the `v2` namespace URI differs from `v1`. From a QName perspective, **this is a different operation payload**. The fix is either having the client send the `v1` contract or intentionally releasing `v2` with a new endpoint/schema—never silently accept both namespaces without a compatibility review.

### 4.4. The endpoint bean is not in the application context

A class annotated with `@Endpoint` may still not be Spring-managed if:

- Its package lies outside **component scanning**.
- It was instantiated manually with `new` instead of registered as a bean.
- A profile or condition excluded the bean in the active environment.
- The endpoint lives in a **different application context** from the one `MessageDispatcherServlet` accesses.
- Spring-WS support/endpoint mapping configuration was not enabled or was overridden.

Never assume "the class exists in the repository" means the bean is registered **in the runtime serving SOAP requests**.

### 4.5. Method lacks annotations or uses another mapping strategy

Class-level `@Endpoint` **does not automatically assign QNames to every method**. Each method needs the mapping rule active in the application, such as `@PayloadRoot` or `@SoapAction` per its corresponding strategy.

A method with `@RequestPayload` that lacks the right mapping annotation will not be selected even if its Java parameter type looks like a matching JAXB class.

## 5. Required Spring-WS configuration for routing to work

Example Spring Boot/Servlet app mapping SOAP endpoints at `/ws/*`:

~~~java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@EnableWs
@Configuration
public class SoapWebServiceConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> soapServlet(
            ApplicationContext context) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
~~~

**Assumption:** the project uses a compatible Spring Boot stack and does not have auto-configuration or another `MessageDispatcherServlet` registration creating overlapping mappings. In real apps, check your Spring Boot/Spring-WS version's auto-configuration before adding manual registration.

To pick up `@Endpoint` via component scanning:

~~~java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.SpringApplication;

@SpringBootApplication(scanBasePackages = "org.example.orders")
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

This only works if `OrderEndpoint` actually resides in `org.example.orders` or a subpackage. If the endpoint is in `org.example.integration.soap`, expand scanning intentionally or move the package accordingly.

### Distinguishing `@Endpoint` from other annotations

| Annotation / Class | Common Purpose | Automatically Creates Spring-WS SOAP Mapping? |
| --- | --- | --- |
| `@Endpoint` | Marks a Spring-WS endpoint | Discovered by Spring-WS endpoint mappings when methods carry mapping annotations |
| `@RestController` | REST/HTTP MVC controller | **Does not** create `@PayloadRoot` SOAP routing |
| `@Service` | Business logic bean | Does not create SOAP method mappings |
| `@PayloadRoot` | Maps payload QName | Yes, when the matching endpoint mapping is registered |
| `@SoapAction` | Maps SOAP action per strategy | Yes, if action-based endpoint mapping is active |
| `@RequestPayload` | Binds XML data to method parameter | Does not select the endpoint |
| `@ResponsePayload` | Binds method return value to XML | Does not select the endpoint |

Publishing a WSDL via `DefaultWsdl11Definition` or a static WSDL **does not guarantee** Java methods exist implementing every operation in it. WSDL is the contract; mappings and endpoint implementations are separate runtime configurations.

## 6. SOAPAction is also a routing strategy — but different from QName

Spring-WS can route by action via `SoapActionAnnotationMethodEndpointMapping` and `@SoapAction`. This criterion is distinct from `@PayloadRoot`.

~~~java
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import javax.xml.transform.Source;

@Endpoint
public class ActionBasedOrderEndpoint {
    @SoapAction("urn:example:orders:actions:GetOrder")
    @ResponsePayload
    public Source process(@RequestPayload Source payload) {
        // Signature illustration. Real implementations must process/validate
        // payload and build an XSD-compliant response Source.
        throw new UnsupportedOperationException("SOAPAction routing example");
    }
}
~~~

This snippet **only illustrates annotation mapping**, not a finished endpoint to deploy alongside a `@PayloadRoot` handler. When using it in practice, implement business logic, SOAP Fault handling, validation, and an explicit mapping strategy.

### Commonly confused action types

| Field | Where Is It? | Is It the Payload QName? |
| --- | --- | --- |
| `SOAPAction` in SOAP 1.1 HTTP binding | HTTP header, tied to `soap:operation soapAction` in WSDL | No |
| `action` parameter of `application/soap+xml` | Media type parameter in SOAP 1.2 HTTP binding | No |
| WS-Addressing `wsa:Action` | SOAP Header per WS-Addressing | No |
| `@PayloadRoot` | Root element QName of the SOAP Body | Payload-based routing criterion |

Never conflate the three action forms or silently expect them to hold identical values. Which mechanism Spring-WS uses depends on the **actual registered endpoint mappings** and how requests are processed.

Example SOAP 1.1 request with an action header:

~~~http
POST /ws HTTP/1.1
Host: orders.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:actions:GetOrder"
~~~

If the app routes solely via `@PayloadRoot`, changing `SOAPAction` does not alter the Body root QName. If the app uses action-based mapping, a client omitting or mistyping the action can hit **no handler for that strategy**. The final result depends on mapping order and any other active mappings.

### Multiple EndpointMappings running together

Spring-WS can have multiple `EndpointMapping` beans. `MessageDispatcher` searches for a handler by checking mappings in **priority order**, choosing the matching mapping per runtime configuration. One QName might be served by payload-based mapping while another uses `SOAPAction`; if configurations overlap, **the chosen handler can depend on mapping order**.

That does not mean "putting `@Order` on an endpoint class resolves duplicate QNames." **Mapping strategy** precedence is different from having two methods register the same routing key **within a single mapping**. The solution is designing an explicit dispatch rule and checking registration/lookup at startup.

## 7. Duplicate configuration: common collision patterns

### 7.1. Two endpoints with the same `namespace + localPart`

Conflict example:

~~~java
@Endpoint
public class OrderReadEndpoint {
    @PayloadRoot(
        namespace = "urn:example:orders:v1",
        localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse handle(
            @RequestPayload GetOrderRequest request) {
        // ...
        return null;
    }
}

@Endpoint
public class LegacyOrderEndpoint {
    @PayloadRoot(
        namespace = "urn:example:orders:v1",
        localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse legacy(
            @RequestPayload GetOrderRequest request) {
        // ...
        return null;
    }
}
~~~

**Two methods map the same QName** under the same payload-root strategy. Never expect Spring-WS to guess the right method from class name `Legacy`, Java DTO version, declaration order, or method signatures.

Depending on Spring-WS version and endpoint mapping implementation, the system may **detect duplicate registrations at startup** and fail, or produce unexpected lookup behavior. Never rely on ambiguous behavior like "whichever method registers last wins" for a public contract.

**Sustainable fix:** every routing key has exactly one owner within each strategy. When two behaviors differ:

- Use **two distinct root elements/QNames** (`GetOrderRequest` vs. `GetOrderHistoryRequest`).
- For a `v2` contract, use versioned namespaces or element names per approved policy.
- Place valid **business branching** inside internal services behind one single endpoint rather than registering two endpoints with the same key.
- If separate action-based routing is genuinely required, redesign mapping strategies and priority with tests—never as a patch masking an accidental collision.

### 7.2. Duplicate methods in the same class

~~~java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
public GetOrderResponse handleV1(GetOrderRequest input) { /* ... */ }

@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
public GetOrderResponse handleAnother(GetOrderRequest input) { /* ... */ }
~~~

This is abbreviated **pseudocode**, omitting `@RequestPayload`, `@ResponsePayload`, and full method bodies. Even though method names differ, both register the **same QName**. Java method overloading is not a mechanism for SOAP endpoint mapping to choose between two handlers sharing a root.

### 7.3. Duplicate beans from component scan and `@Bean` registration

If an `@Endpoint` class is component-scanned **and** also declared manually via `@Bean` or another imported configuration, you can accidentally create **multiple beans** of the same endpoint. Depending on bean registration rules, the app may fail on duplicate bean names, hold two instances, or trigger duplicate mappings.

When investigating, do not just grep for `@PayloadRoot`; inspect the **runtime count of endpoint beans** and where each was declared. A mapping key appearing once in source code does not prove it was registered only once.

### 7.4. Same operation across two servlets or application contexts

Two `MessageDispatcherServlet` instances with overlapping URL mappings, or a root context and child servlet context holding different endpoints, can cause:

- Requests to enter a servlet lacking the required beans.
- WSDL to be served by one context while SOAP POSTs enter another.
- Endpoint registration running twice, or an endpoint existing only in an unused context.

Never conflate **HTTP servlet mapping** with **SOAP endpoint mapping**. Check **both**.

### 7.5. Overlap between payload mapping and action mapping

A single request may match `@PayloadRoot` on handler A and `@SoapAction` on handler B when both strategies are active. This is not "duplicate keys in one map"; it is **competition between strategies**. Which handler runs depends on mapping order and priority. For public APIs, define a consistent policy and write integration tests so framework upgrades cannot silently switch handlers.

## 8. Endpoint organization strategies to prevent collisions by design

A maintainable design for distinct operations:

~~~java
@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse get(
            @RequestPayload GetOrderRequest request) {
        // ...
        return null;
    }

    @PayloadRoot(namespace = NS, localPart = "CancelOrderRequest")
    @ResponsePayload
    public CancelOrderResponse cancel(
            @RequestPayload CancelOrderRequest request) {
        // ...
        return null;
    }
}
~~~

This skeleton illustrates mapping; both methods need real implementations, business services, and matching JAXB types. The key is that the two root local names differ.

You can also split by domain:

~~~text
urn:example:orders:v1
  {namespace}GetOrderRequest    → OrderQueryEndpoint
  {namespace}CancelOrderRequest → OrderCommandEndpoint

urn:example:payments:v1
  {namespace}GetPaymentRequest  → PaymentEndpoint
~~~

Identical Java names like `GetRequest` in two packages can still route cleanly if their **QName namespaces differ**. Still, clients must fetch the right WSDL/XSD and send the exact QName defined in the contract.

### Do not version by arbitrarily changing namespaces

Changing `urn:example:orders:v1` to `v2` may technically resolve a naming collision, but it also changes the **XML identity** and can break deployed clients. Versioning should only happen as a managed contract change with a parallel-run plan and compatibility tests.

## 9. Distinguishing missing EndpointMapping from missing EndpointAdapter

These two errors occur at **two different stages**:

| State | Meaning | How to Investigate |
| --- | --- | --- |
| **No endpoint mapping** | No endpoint method found for the QName/action across active mappings | QName, `@PayloadRoot`, `@SoapAction`, bean scanning, servlet context |
| **Mapping found, no adapter** | Handler selected, but no `EndpointAdapter` supports invoking that method | Method signature, `@RequestPayload`/`@ResponsePayload`, JAXB processor, Spring-WS config |
| **Adapter runs, unmarshalling fails** | Endpoint selected; XML cannot bind to Java types | XSD, `@XmlRootElement`, `JAXBElement`, package/namespace, Jakarta/Javax |
| **Method runs and throws** | Routing succeeded; failure is in business logic or infrastructure | Service logs, exception resolvers, SOAP Faults |

For example, the method below can be **selected properly** by QName yet lack a matching argument resolver if the adapter configuration misses the required support:

~~~java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse get(
        @RequestPayload CustomXmlRecord request) {
    // CustomXmlRecord is not automatically supported by every adapter.
    return null;
}
~~~

Do not edit the root QName to "fix" a method adapter error. Fix the **parameter type supported by the endpoint adapter**, JAXB bindings, or payload conversion mechanism.

Conversely, if a method takes `Source` instead of JAXB with a supporting processor, the difference lies in **how the payload is read**, not the routing key in `@PayloadRoot`.

## 10. A repeatable diagnostic workflow

### Step 1 — Capture the actual failing client request

Record at minimum:

- Public URL the client POSTs to, HTTP method, Content-Type, and SOAP 1.1/1.2.
- SOAP Envelope namespace and Body root QName.
- `SOAPAction` header (if SOAP 1.1) or SOAP 1.2 action/WS-Addressing headers if used by the contract.
- Timestamp, correlation ID, HTTP status code, and sanitized Fault/response payload.

**Never log raw passwords, tokens, private keys, credit cards, or sensitive data** just to debug routing. When SOAP is signed/encrypted, observe requests in a controlled way that never alters the message.

### Step 2 — Confirm the request reaches the right servlet

Environment example:

~~~text
Public:  https://api.example.org/gateway/ws
Proxy:   /gateway/ws → http://orders-app:8080/ws
Servlet: /ws/*
~~~

Verify proxy rewrites, virtual hosts, TLS termination, HTTP POST allowance, ingress allowlists, and `MessageDispatcherServlet` mapping. A successful `GET orders.wsdl` **does not prove** SOAP POSTs reach the same backend/service context.

### Step 3 — Compare the message QName against the annotation

Write both in canonical form:

~~~text
Request QName   = {urn:example:orders:v1}GetOrderRequest
Annotation QName= {urn:example:orders:v1}GetOrderRequest
~~~

If they differ:

- Different namespace URI? Check the default namespace on the root element.
- Different local name or casing?
- Which XSD/WSDL version is the client using?
- Did a gateway or transform alter the XML body?

**Never compare prefixes** like `ord`/`o` to conclude namespaces differ.

### Step 4 — Inspect registered beans and mappings

Verify:

1. The `@Endpoint` bean exists in the **ApplicationContext serving SOAP POSTs**.
2. `@EnableWs` or equivalent Spring-WS configuration registered the needed mappings and adapters.
3. The method has the exact mapping annotation, namespace, and `localPart`.
4. No duplicate beans or methods register the same key.
5. If payload/action/WS-Addressing mappings coexist, priority order and criteria are intentionally configured.

If the class exists in source code yet is not a runtime bean, fix component scanning or bean registration—not the WSDL.

### Step 5 — Check logs at the right packages and environment

Temporary logging config example in a **test environment**:

~~~yaml
# application.yml — example; logger names may vary by version.
logging:
  level:
    org.springframework.ws.server.MessageDispatcher: DEBUG
    org.springframework.ws.server.endpoint.mapping: TRACE
    org.springframework.ws.server.endpoint.adapter: DEBUG
    org.springframework.ws.transport.http: DEBUG
~~~

Exact logger names and effective levels depend on your Spring-WS/SLF4J version; inspect actual output. Never leave full-payload TRACE logging enabled long-term in production. The goal is seeing **which dispatcher ran, which mapping returned a handler, which adapter accepted the method, and which stage raised the exception/fault**.

### Step 6 — Check response/Fault and compare against the source contract

If the endpoint ran, inspect JAXB marshalling, response QName, schema validation, SOAP Faults, and security interceptors. If **no endpoint was selected**, do not start debugging `OrderService` or editing JAXB-generated classes first.

## 11. Sending a minimal SOAP request to reproduce the failure

Create a test file `get-order.xml`:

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

Corresponding test command (illustrative, not executed in this lesson):

~~~bash
curl --verbose --request POST \
  "https://api.example.org/gateway/ws" \
  --header "Content-Type: text/xml; charset=utf-8" \
  --header 'SOAPAction: "urn:example:orders:actions:GetOrder"' \
  --data-binary @get-order.xml
~~~

This command uses SOAP 1.1. `SOAPAction` here is illustrative; in a real system it must match your WSDL/operation and active mapping. Do not reuse this request to test SOAP 1.2 merely by swapping the Envelope namespace: SOAP 1.2 uses a different media type/binding and requires a corresponding message factory configuration.

**Create two test variants:**

1. Change `ord` to `x` while keeping URI `urn:example:orders:v1`. With proper QName routing, endpoint selection should not change.
2. Change the URI to `urn:example:orders:v2` while keeping `GetOrderRequest`. With no `v2` mapping, the request must not invoke the `v1` handler.

When testing, distinguish **HTTP results** from **SOAP results**: HTTP status alone does not reveal the Body; SOAP Faults follow version and policy structure, whereas reverse-proxy errors may return HTML, JSON, or an empty body.

## 12. Subtle discrepancies that break routing

| Symptom | Common Cause | Evidence-Based Fix |
| --- | --- | --- |
| `No endpoint mapping found` with `v2` namespace | Client uses wrong version or server hasn't deployed `v2` | Check XSD/WSDL namespaces and version strategy |
| Same local name yet fails to dispatch | Wrong `targetNamespace`, default namespace, or casing | Log the exact root QName |
| Changing prefix breaks custom code | Code relies on prefix instead of QName | Use namespace-aware XML APIs, not regex on tags |
| GET WSDL works, POST SOAP returns 404 | Proxy only routes GET, or POST uses wrong path/context | Check servlet mapping and reverse-proxy POST rules |
| SOAP 1.2 request rejected | Message factory/binding configured for SOAP 1.1 | Check Envelope NS, Content-Type, and factory config |
| `@Endpoint` never selected | Bean not scanned / wrong context | Inspect runtime beans and mapping registrations |
| Multiple handlers share one QName | Two methods or duplicate bean registrations | Keep one owner per routing key |
| Mapping picks unintended method | Multiple strategies and different ordering | Inspect `EndpointMapping` orders and criteria |
| Method selected but fails to invoke | Missing adapter or argument resolver | Inspect method signature and JAXB/OXM setup |
| Right `SOAPAction`, wrong payload QName | Action does not change Body QName | Pick a clear strategy; check contract and validation |
| Endpoint runs, client receives Fault | Post-routing exception, schema, or security error | Inspect fault resolvers, validation, WS-Security |
| Routing fails only in production | Ingress rewrite, deployment/profile/context differs from staging | Diff deployed configuration and captured wire requests |

### Avoiding "fixing the symptom, breaking the cause"

If a client sends a `v2` namespace while the server only serves `v1`, changing all `@PayloadRoot` annotations to `v2` will **break all existing `v1` clients**. That is not a simple routing bugfix—it is an API contract change requiring compatibility analysis and a versioning plan.

If an endpoint bean is missing, adding `@PayloadRoot` to another method without fixing component scanning will not help. If the failure sits in an HTTPS proxy, editing the JAXB model achieves nothing.

## 13. SOAP Faults: a routing error is not a business error

A SOAP Fault is a **structured SOAP error message**, e.g., SOAP 1.1:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Request is invalid against contract</faultstring>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
~~~

This illustrates SOAP Fault structure; it is **not guaranteed** that Spring-WS returns this exact Fault when no endpoint mapping matches. How pre- or post-mapping errors translate into Faults, HTTP statuses, or empty bodies depends on the message dispatcher, exception resolvers, message sender/receiver, and SOAP version.

| Error | Can Occur Before Endpoint? | Resolving Layer |
| --- | --- | --- |
| Proxy misroute | Yes, outside Spring-WS | Gateway/transport, no Spring SOAP Fault guaranteed |
| Malformed XML Envelope | Yes | Message factory/parser and SOAP error handling |
| No mapping for QName | Yes, at endpoint mapping | Dispatcher/mapping configuration |
| Invalid XSD payload | Depends on interceptor/validator placement | Schema validation and SOAP fault policy |
| No matching adapter | After endpoint mapping selects handler | Endpoint adapter configuration |
| Business rule rejects order | After endpoint method is called | Service + exception resolver / typed fault |
| Invalid signature/timestamp | Typically before method | WS-Security interceptor / security policy |

If the WSDL declares **typed faults** or a specific error contract, ensure business errors map to the matching Fault detail element. A missing handler is **never** a valid reason to fabricate a business fault like `ORDER_NOT_FOUND`.

## 14. Interceptors and WS-Security during routing

Some interceptors execute inside the chain selected by an endpoint mapping. Consequently:

- Interceptors attached to an endpoint mapping/endpoint chain **should not be the sole line of defense** for requests that **match no endpoint**.
- If a SOAP message is blocked by TLS, a reverse proxy, or the XML parser before reaching an endpoint, endpoint-level interceptors may **never run**.
- When SOAP security runs prior to the endpoint method, verification/decryption/validation order must follow actual policy and configuration. Never treat "an endpoint was found" as proof of authentication.
- Values in SOAP Headers, `SOAPAction`, or QNames are merely **routing hints**; callers control them. Authorization must still rely on verified identities and claims.

### Why never authorize solely by SOAPAction?

An untrusted client can send:

~~~http
SOAPAction: "urn:example:orders:actions:AdminCancel"
~~~

The action header does not prove the caller has `AdminCancel` permission. Even if action mapping selects a handler, the service must still enforce **authentication and authorization**; with WS-Security, verify tokens, signatures, timestamps, and policies. With mTLS, verify certificates and identity bindings at the transport layer.

### XML security can also block before routing

The SOAP parser must process untrusted XML under policies blocking XXE/DTDs or external entities, while bounding size, nesting depth, and processing time. "Seeing `@Endpoint` never run" may mean the request was rejected **before a valid QName could even be read**, not that Spring-WS failed to scan a bean.

Never weaken XML security settings just to force an anomalous request into an endpoint; identify which input violates policy and fail per contract.

## 15. Testing routing with Spring-WS and real clients

Calling a Java method successfully in a unit test **does not prove** `MessageDispatcher` finds that method from a SOAP request. Routing must be tested with **SOAP messages at the boundary**.

### 15.1. `MockWebServiceClient` for server-side endpoints

Spring-WS provides `MockWebServiceClient` to send test payloads to endpoints in the application context and assert responses.

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

String req = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
        <ord:orderId>ORD-1024</ord:orderId>
    </ord:GetOrderRequest>
    """;

String expected = """
    <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
        <ord:orderId>ORD-1024</ord:orderId>
        <ord:status>CONFIRMED</ord:status>
    </ord:GetOrderResponse>
    """;

MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);

client.sendRequest(withPayload(new StringSource(req)))
      .andExpect(payload(new StringSource(expected)));
~~~

This snippet assumes the test context contains `OrderEndpoint` and a mock service returning `CONFIRMED`, Java text blocks (Java 15+), and Spring-WS Test dependencies. This is an **endpoint-layer integration test**; it does not test HTTP reverse proxies, TLS, or public WSDL publishing.

### 15.2. Minimum routing test matrix

| Test | Payload or Config | Expectation |
| --- | --- | --- |
| Happy path `v1` | `{urn:example:orders:v1}GetOrderRequest` | Selects `OrderEndpoint`, XSD-valid response |
| Prefix changed | `<o:GetOrderRequest>` with `v1` URI | Selects same handler, prefix-independent |
| Different namespace | `v2` URI, no `v2` endpoint | Does not select `v1` handler |
| Different local name | `getOrderRequest` instead of `GetOrderRequest` | Does not select `v1` handler |
| Unscanned bean | Endpoint class exists outside scan | Not registered; test catches misconfig |
| Identical mappings | Two methods sharing one QName | Startup or test catches competing/duplicate config |
| Unsupported method argument | Handler mapped, parameter type unsupported by adapter | Distinguish adapter failure from missing mapping |
| Missing/wrong `SOAPAction` | App uses `@SoapAction` | Verify behavior of the action mapping strategy |
| Invalid XSD | Right QName, Body missing field | Handler mapping may succeed; validation rejects |
| Business fault | Right QName, order nonexistent | Contract Fault, not "no endpoint" |
| Security rejection | Invalid token or signature | Sensitive business logic never executes |
| Same WSDL, POST via proxy | Public URL → backend servlet | Routing and transport succeed across the network |

**Note on negative tests:** the concrete output of "no mapping" may be an exception, Fault, or distinct HTTP status depending on version/config. Assert the **business invariant** that the `v1` handler was never invoked, and test your system's documented error policy—never hardcode an unverified status/Fault.

### 15.3. Catching duplicate mappings in CI

When a team adds an endpoint:

1. Boot a real test application context with `@Endpoint` beans.
2. Fail on duplicate mapping registrations or inspect all registered routing keys.
3. Verify which owner owns each QName/action key.
4. Test that a given request executes only the intended method.
5. On Spring-WS upgrades, compare registered mappings against an approved baseline.

The goal is **never letting a library change, component scan tweak, or config import silently change handlers**.

### 15.4. SOAP client tests and interoperability

`MockWebServiceServer` tests the **SOAP client** using `WebServiceTemplate`: checking that requests marshal the right QName/headers and responses/Faults are handled properly. It does not replace `MockWebServiceClient` on the server side.

An interoperability test pass should generate Java/.NET/ESB clients from the **public WSDL**, send real SOAP requests through the proxy, and verify XML messages, `SOAPAction`, SOAP version, certificates/WS-Security, Faults, and mappings. Reading a WSDL locally never proves the endpoint is deployed on the right public route.

## 16. Real-world investigation case: valid WSDL, no v1 endpoint match

Suppose:

~~~text
GET  https://api.example.org/soap/orders.wsdl → 200, valid WSDL
POST https://api.example.org/soap             → error calling GetOrder
~~~

Initially the team suspects JAXB or schema validation. Yet wire capture shows:

~~~xml
<p:GetOrderRequest xmlns:p="urn:example:orders:v2">
    <p:orderId>ORD-1024</p:orderId>
</p:GetOrderRequest>
~~~

While the runtime endpoint has:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest")
~~~

**Evidence-based analysis:** the request carries a `v2` QName, while the endpoint maps the `v1` QName. Spring-WS should not guess `v2` equals `v1` simply because the local name matches.

Resolution steps:

1. Confirm whether the WSDL the client **actually used for code generation** references `v1` or `v2` XSD.
2. Identify which side changed the namespace: a newly published contract or a client built against the wrong artifact.
3. If the `v1` contract is still authoritative, fix the client to send `v1`; never arbitrarily switch the `v1` server to `v2`.
4. If `v2` business functionality truly exists, release `v2` per policy, register a `v2` handler, and test `v1`/`v2` in parallel.
5. Add regression tests for both QNames, ensuring `v1` requests still reach `v1` and `v2` requests reach `v2` only once officially deployed.

**Investigation takeaway:** diagnosing from the **actual QName** avoids breaking existing `v1` clients just to accommodate an unapproved `v2` request.

## 17. Self-check exercises

### Exercise A — Locate the failing layer

For each symptom, identify the first layer to investigate and the verification step:

1. Client receives HTTP 404 from the gateway with no logs in `MessageDispatcherServlet`.
2. Logs show "No endpoint mapping found" even though the `@Endpoint` class exists in source.
3. `@PayloadRoot` method is selected, then the framework reports no adapter supports its parameter.
4. JAXB unmarshalling fails because the request uses `urn:example:orders:v2`.
5. Client downloads WSDL over HTTPS, yet POST requests go to a different backend.
6. A SOAP Fault occurs for an invalid WS-Security signature even though the QName matches the annotation.

### Exercise B — Spot duplicate keys

An application has two classes:

~~~java
@PayloadRoot(namespace = "urn:example:orders:v1",
             localPart = "GetOrderRequest")
public GetOrderResponse getCurrent(GetOrderRequest req) { /* ... */ }

@PayloadRoot(namespace = "urn:example:orders:v1",
             localPart = "GetOrderRequest")
public GetOrderResponse getLegacy(GetOrderRequest req) { /* ... */ }
~~~

This is pseudocode. Propose three **explicit contract options** to eliminate the collision, then explain why renaming the Java methods does not fix routing.

### Exercise C — Write routing tests

For `GetOrderRequest`:

1. Write a valid `v1` request and a `v2` request with a different namespace.
2. Write a `MockWebServiceClient` test proving `v1` is handled by `OrderEndpoint`.
3. Write a negative test ensuring the `v1` handler does **not** process the `v2` request.
4. Write a test changing the XML prefix while keeping the URI, verifying the endpoint stays the same.
5. Add a duplicate-QName handler in a test context and observe your Spring-WS version's actual registration behavior.
6. If the app uses `SOAPAction` mapping, test valid/invalid actions and check precedence against payload-root mapping.
7. Test through a public proxy to separate HTTP route failures from SOAP endpoint mapping failures.

### Exercise D — Security and operations

A partner sends `SOAPAction=CancelOrder` with an invalid WS-Security token. Why might the handler **be selected** yet must **never execute order cancellation**? Outline the roles of transport/mTLS, XML parser, endpoint mapping, security interceptor, schema validation, and authorization in your deployment design.

## 18. Pre-release checklist for a new endpoint

| Check | Completion Criterion |
| --- | --- |
| **XSD/WSDL** | Clear global request/response elements, QNames, and bindings; schema dependencies resolve |
| **Servlet/public URL** | GET WSDL and POST SOAP route properly; never confuse endpoint URL with WSDL URL |
| **Bean registration** | `@Endpoint` resides in the right Spring application context; no duplicate registrations |
| **Mapping** | Each QName/action key has one intentional handler; strategy precedence is known |
| **Adapter/JAXB** | Method signature is supported, Javax/Jakarta aligned, marshalling/unmarshalling works |
| **Validation** | XML input/output conforms to schema and business rules |
| **Fault** | Errors classified properly: transport, mapping, schema, business, security |
| **Security** | TLS/mTLS, WS-Security, certificate trust, XML parser, and authorization enforced |
| **Regression** | Tests cover `v1`/`v2` QNames, prefixes, unknown requests, duplicate registrations, and `SOAPAction` if used |
| **Interop** | Independent clients generated from public WSDL call real SOAP successfully |

**Conclusion:** When Spring-WS reports **no matching endpoint**, inspect the HTTP/servlet path, SOAP parsing, and the **actual QName or action** before suspecting JAXB or business logic. When encountering **duplicate configuration**, find every registered endpoint bean, method, and mapping strategy, and give each routing key one clear owner. Finally, **finding a handler does not mean the request is valid or authenticated**: adapters, XSD validation, SOAP Faults, WS-Security, and interoperability testing remain distinct layers. Diagnosing across clear boundaries keeps **SPRING_WEB_SERVICES** services stable and maintainable in enterprise integrations.
