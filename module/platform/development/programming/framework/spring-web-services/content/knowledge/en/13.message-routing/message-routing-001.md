# Content-Based Routing vs. HTTP URL Routing

## 1. The problem: one URL, multiple SOAP operations

When designing REST APIs, developers usually distinguish actions by **HTTP method and path**, such as `GET /orders/123` or `POST /orders/123/cancel`. For **contract-first SOAP services using Spring Web Services (Spring-WS)**, operation selection usually works differently: the HTTP URL delivers the request to the **SOAP servlet**, while the content of the **SOAP Envelope**—especially the root element inside the **SOAP Body**—can determine which endpoint method is invoked.

Suppose an order service exposes two operations:

- `GetOrder`: queries an order.
- `CancelOrder`: cancels an order according to business rules.

Both requests can be sent via HTTP POST to the **same URL**:

`https://api.example.test/ws/orders`

However, the first element of the SOAP Body differs:

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <o:orderId>ORD-1001</o:orderId>
</o:GetOrderRequest>
~~~

and:

~~~xml
<o:CancelOrderRequest xmlns:o="urn:example:orders:v1">
    <o:orderId>ORD-1001</o:orderId>
</o:CancelOrderRequest>
~~~

Spring-WS can select two different handlers based on the **QName** (namespace URI + local name) of the request element. This is **content-based routing** (*content-based dispatch*) at the SOAP processing layer; it is not the same as HTTP URL routing.

Confusing these two layers commonly leads integration teams to errors such as: publishing the WSDL at `/ws/orders.wsdl` and having the client POST to it; using the right HTTP URL while `@PayloadRoot` fails to match; changing `SOAPAction` without changing the root QName; or applying path-based authorization and accidentally allowing a sensitive operation to be invoked through an unexpected URL.

**Lesson objectives:** accurately read the routing layers, configure `MessageDispatcherServlet` and `@PayloadRoot`, understand the role of `SOAPAction`, connect XSD/WSDL/JAXB with QNames, and establish security rules and compatibility testing.

## 2. Two primary routing layers in SOAP over HTTP

~~~mermaid
flowchart TD
    A["SOAP client"] --> B["HTTPS / proxy / load balancer"]
    B --> C{"Host + URL path + HTTP method"}
    C -->|"/ws/* routed to SOAP"| D["MessageDispatcherServlet"]
    C -->|"URL mismatch"| X["404 / 405 / other route depending on infrastructure"]
    D --> E["Create WebServiceMessage, read SOAP Envelope"]
    E --> F["MessageDispatcher + EndpointMapping"]
    F --> G{"Configured Payload QName / SOAP action / mapping"}
    G -->|"GetOrderRequest"| H["@Endpoint: getOrder"]
    G -->|"CancelOrderRequest"| I["@Endpoint: cancelOrder"]
    G -->|"No mapping found"| J["SOAP dispatch error, depending on configuration"]
    H --> K["SOAP response"]
    I --> K
~~~

The diagram above illustrates the case using **`@PayloadRoot`**; in practice, an `EndpointMapping` may select based on SOAP action or another criterion if registered. Interceptors for security/validation and exception handling mechanisms may also run before or after invoking the endpoint.

| Characteristic | HTTP Routing | Content-Based SOAP Routing |
| --- | --- | --- |
| Occurs at | Proxy, web server, Servlet container, Servlet mapping | Spring-WS `MessageDispatcher` and `EndpointMapping` instances |
| Deciding data | Host, port, URL path, method, sometimes headers | Payload QName, SOAP action, or message metadata per strategy |
| Example | `/ws/*` to `MessageDispatcherServlet` | `{urn:example:orders:v1}GetOrderRequest` to `getOrder` |
| Unmatched handling | 404, 405, or server/gateway route | No SOAP endpoint found; specific response depends on stack/config |
| XSD/WSDL relation | `soap:address` describes the service URL | `wsdl:message`/`wsdl:operation` and XSD describe the payload |
| Security boundary | TLS, HTTP auth, gateway policy | SOAP/WS-Security, XSD validation, per-operation authorization |

**A correct URL only brings the request to the right HTTP entry point.** It does not guarantee that the SOAP Body element conforms to the contract, that the action matches, that the signature is valid, or that the operation is authorized.

## 3. HTTP URL delivers the message to `MessageDispatcherServlet`

### 3.1. Role of servlet mapping

In Spring-WS, `MessageDispatcherServlet` is the servlet that receives SOAP HTTP requests, creates a `WebServiceMessage` representation, and delegates to the Spring-WS processing infrastructure. In a Spring Boot application with Web Services auto-configuration, a typical configuration looks like:

~~~properties
server.port=8080
spring.webservices.path=/ws
~~~

In Boot versions that support this property, `spring.webservices.path` sets the root path of the SOAP servlet. If the servlet serves `/ws/*`, requests to `/ws/orders` and `/ws/customers` **can enter the same servlet**. The specific POST path does not automatically become the operation name.

When you need to register the servlet manually instead of using Boot-managed registration, for example:

~~~java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
public class SoapServletConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            soapServletRegistration(ApplicationContext context) {
        MessageDispatcherServlet servlet =
                new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
~~~

This is an **alternative approach** when you need control over registration, not a snippet to add unconditionally alongside Boot's auto-configured servlet. You should verify the back-off behavior and keep only one active servlet mapping for the intended URL.

### 3.2. `@PostMapping` does not replace `@PayloadRoot`

Spring MVC has `DispatcherServlet`, `@RestController`, `@RequestMapping`, and `@PostMapping`. Spring-WS uses `MessageDispatcherServlet`, `@Endpoint`, and **SOAP message** mapping mechanisms.

For instance, a Spring MVC declaration:

~~~java
@PostMapping("/ws/orders")
public ResponseEntity<String> postOrder(@RequestBody String body) {
    // This is a Spring MVC handler, not an automatic SOAP @Endpoint.
    return ResponseEntity.ok(body);
}
~~~

does not replace Spring-WS's Envelope/Header/Fault processing infrastructure. If a system intentionally uses Spring MVC to receive raw XML, that is a different design and must manually handle the SOAP rules that Spring-WS provides out of the box.

### 3.3. WSDL URL vs. SOAP request URL

Suppose a WSDL bean named `orders` is published at:

`http://localhost:8080/ws/orders.wsdl`

and the WSDL contains:

~~~xml
<soap:address
    location="http://localhost:8080/ws/orders"/>
~~~

The `.wsdl` URL is used to **fetch the contract definition**, whereas `/ws/orders` is the **address that receives SOAP requests**. Do not POST to `.wsdl` just because the client downloaded the document there; use the `soap:address` location or an equivalent verified endpoint URL.

## 4. Routing by the `QName` of the SOAP Body root element

### 4.1. A QName is not just a short name

In namespace-aware XML, the expanded name of an element is:

`{namespace URI}localName`

For example:

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1"/>
~~~

has the expanded name:

`{urn:example:orders:v1}GetOrderRequest`

Whereas:

~~~xml
<GetOrderRequest/>
~~~

with no default namespace has the name `{}GetOrderRequest` — **different** from the element above.

Changing the prefix from `o` to `ord` while keeping the same URI **does not change the QName**:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1"/>
~~~

With `@PayloadRoot`, Spring-WS routes based on the namespace URI and local name, not by matching the prefix string in the XML.

### 4.2. XSD defines the request QName

A contract-first schema should explicitly declare global elements:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

    <xs:complexType name="OrderKeyType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetOrderRequest"
                type="tns:OrderKeyType"/>
    <xs:element name="CancelOrderRequest"
                type="tns:OrderKeyType"/>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="CancelOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="cancelled" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Both requests share `OrderKeyType` but are **two distinct global elements with different names**, so Spring-WS can route them to two different endpoint methods. `elementFormDefault="qualified"` specifies that the child element `orderId` carries the application namespace; global elements take the `targetNamespace` regardless of the default form.

Java DTOs can be generated from XSD using JAXB/XJC; however, **the Java class name is not the routing key**. The key for `@PayloadRoot` remains the actual QName sent in the SOAP Body.

## 5. Configuring Spring-WS for two operations on the same URL

### 5.1. Enabling endpoints and publishing the WSDL

Example Java config for an application that already has `MessageDispatcherServlet`:

~~~java
import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class OrderWsConfig {

    private static final String NS = "urn:example:orders:v1";

    @Bean("orderSchema")
    public XsdSchema orderSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(
            XsdSchema orderSchema) {
        DefaultWsdl11Definition definition =
                new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setServiceName("OrderService");
        definition.setTargetNamespace(NS);
        definition.setSchema(orderSchema);
        definition.setLocationUri("/ws/orders");
        definition.setCreateSoap11Binding(true);
        definition.setCreateSoap12Binding(false);

        Properties actions = new Properties();
        actions.setProperty(
                "GetOrder", "urn:example:orders:GetOrder");
        actions.setProperty(
                "CancelOrder", "urn:example:orders:CancelOrder");
        definition.setSoapActions(actions);
        return definition;
    }
}
~~~

This code assumes `xsd/orders.xsd` is placed on the classpath and matches the example in section 4. With the `Request` and `Response` suffix convention, `DefaultWsdl11Definition` can infer the two operations `GetOrder` and `CancelOrder`. Always **inspect the actual generated WSDL** to verify operation names, bindings, actions, and address; this mechanism does not guarantee every custom WSDL will be generated as expected.

`setLocationUri("/ws/orders")` publishes the endpoint address; it **does not create a separate HTTP handler per operation**. If the application manually registers a servlet and Boot also auto-registers one on the same path, resolve the registration conflict before sending SOAP requests.

### 5.2. Two different `@PayloadRoot` methods

Example endpoint using DOM `Element` to avoid depending on JAXB-generated code in this routing illustration:

~~~java
import javax.xml.transform.Source;
import org.w3c.dom.Element;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.xml.transform.StringSource;

@Endpoint
public class OrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source getOrder(@RequestPayload Element request) {
        return new StringSource(
                "<o:GetOrderResponse " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:status>FOUND</o:status>" +
                "</o:GetOrderResponse>");
    }

    @PayloadRoot(namespace = NS, localPart = "CancelOrderRequest")
    @ResponsePayload
    public Source cancelOrder(@RequestPayload Element request) {
        return new StringSource(
                "<o:CancelOrderResponse " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:cancelled>true</o:cancelled>" +
                "</o:CancelOrderResponse>");
    }
}
~~~

This is a **routing verification example**, not a production order service: both methods intentionally return fixed results without checking `orderId` or performing an actual cancellation. In a real application, you must validate against the XSD, authenticate/authorize, enforce idempotency or duplicate-execution guards, and then call the business service. With JAXB, `Element`/`Source` can be replaced with XSD-generated DTOs once argument resolvers and JAXB marshalling are configured accordingly.

Notice that **there is no `@PostMapping("/ws/orders/get")` or `@PostMapping("/ws/orders/cancel")`**. Both methods are selected via the SOAP Body content.

### 5.3. The HTTP endpoint does not know the operation until reading the message

Suppose both requests are sent to:

~~~http
POST /ws/orders HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"
~~~

With SOAP Body:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
    <soap:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

A second request still goes to `/ws/orders` but has a different action and Body:

~~~http
POST /ws/orders HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:CancelOrder"
~~~

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
    <soap:Body>
        <o:CancelOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:CancelOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

With `@PayloadRoot` and the corresponding mapping in place, the Body's root element is what distinguishes the two methods. Both requests use **HTTP POST and the same URL**; changing the operation does not require changing the URL.

## 6. `SOAPAction` is another routing criterion, not a URL

In SOAP 1.1 over HTTP, `SOAPAction` is a header indicating the request's action. WSDL 1.1 can publish its value at:

~~~xml
<wsdl:operation name="GetOrder">
    <soap:operation
        soapAction="urn:example:orders:GetOrder"/>
    <!-- input / output binding -->
</wsdl:operation>
~~~

For example:

`SOAPAction: "urn:example:orders:GetOrder"`

**This value is not:**

- A URL for the client to send HTTP POST requests to.
- The QName of the element in the SOAP Body.
- A Java method name that must match `getOrder`.
- Trustworthy data for authorizing the operation.
- Automatically synonymous with the WS-Addressing `wsa:Action` element.

Spring-WS supports mapping by SOAP action using the `@SoapAction` annotation when the corresponding endpoint mapping is configured:

~~~java
import javax.xml.transform.Source;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;
import org.springframework.xml.transform.StringSource;

@Endpoint
public class ActionBasedOrderEndpoint {

    @SoapAction("urn:example:orders:GetOrder")
    @ResponsePayload
    public Source byAction(@RequestPayload Source request) {
        return new StringSource(
                "<o:GetOrderResponse " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:status>FOUND</o:status>" +
                "</o:GetOrderResponse>");
    }
}
~~~

This is an **alternative illustration** to the `GetOrder` routing in section 5.2, not an extra endpoint to register alongside the same operation without explicitly defining the order and strategy of `EndpointMapping` beans. If multiple mappings could select different handlers, define an explicit routing strategy rather than relying on untested implicit ordering.

### 6.1. What if `SOAPAction` and Body are inconsistent?

For example:

~~~http
SOAPAction: "urn:example:orders:GetOrder"
~~~

but the Body is:

~~~xml
<o:CancelOrderRequest xmlns:o="urn:example:orders:v1">
    <o:orderId>ORD-1001</o:orderId>
</o:CancelOrderRequest>
~~~

**There is no single outcome true for every Spring-WS application.** With QName-based mapping, the Body may cause `cancelOrder` to be selected. With action-based mapping or a gateway routing by action, the request may take another branch or be rejected. If consistency checks are enabled in middleware or the endpoint, the request may fail with an error.

Therefore:

1. Identify the **mapping strategy** actually in use.
2. Keep `soapAction` in the WSDL, the client-sent action header, and the XSD request element synchronized.
3. Add tests that intentionally send **action of A + Body of B**, especially for operations with side effects.
4. Never use a client-supplied `SOAPAction` value as proof that an action is authenticated or authorized.

### 6.2. SOAP 1.2 and WS-Addressing

SOAP 1.2 uses the Envelope namespace `http://www.w3.org/2003/05/soap-envelope` and typically the HTTP media type `application/soap+xml`. The action, when present, is usually expressed via the media type's `action` parameter:

~~~http
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:GetOrder"
~~~

Do not mechanically apply the SOAP 1.1 `SOAPAction` header to all SOAP 1.2 clients. Additionally, `wsa:Action` is a WS-Addressing SOAP Header element governed by its own specification/policy rules. The SOAP 1.2 action and WS-Addressing action may need to match per contract, but they **do not live in the same place**.

## 7. Reading WSDL to find URL, binding, and operations

In WSDL 1.1, distinguish **abstract definitions** from **concrete invocation details**:

~~~mermaid
flowchart TD
    A["wsdl:types — XSD elements"] --> B["wsdl:message"]
    B --> C["wsdl:portType — GetOrder / CancelOrder"]
    C --> D["wsdl:binding — document/literal, HTTP transport, SOAP action"]
    D --> E["wsdl:service / wsdl:port"]
    E --> F["soap:address — endpoint URL"]
~~~

Example WSDL 1.1 excerpt:

~~~xml
<wsdl:binding name="OrdersSoap11Binding"
              type="tns:OrdersPort">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>

    <wsdl:operation name="GetOrder">
        <soap:operation
            soapAction="urn:example:orders:GetOrder"/>
        <wsdl:input><soap:body use="literal"/></wsdl:input>
        <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>

    <wsdl:operation name="CancelOrder">
        <soap:operation
            soapAction="urn:example:orders:CancelOrder"/>
        <wsdl:input><soap:body use="literal"/></wsdl:input>
        <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
</wsdl:binding>

<wsdl:service name="OrderService">
    <wsdl:port name="OrdersSoap11Port"
               binding="tns:OrdersSoap11Binding">
        <soap:address
            location="https://api.example.test/ws/orders"/>
    </wsdl:port>
</wsdl:service>
~~~

This is an **excerpt**, not a complete WSDL document. In an actual `wsdl:definitions`, you need prefix declarations for `wsdl`, `soap`, `tns`, along with the corresponding `types`, `message`, and `portType` sections. `type="tns:OrdersPort"` must reference a portType with the matching name and namespace.

Meaning:

| WSDL Field | Illustrative Value | Layer Described |
| --- | --- | --- |
| `wsdl:binding/@type` | `tns:OrdersPortType` | Binds the binding to abstract operations |
| `soap:binding/@style` | `document` | SOAP packaging style |
| `soap:body/@use` | `literal` | Schema/literal payload |
| `soap:binding/@transport` | `http://schemas.xmlsoap.org/soap/http` | SOAP-over-HTTP transport binding |
| `soap:operation/@soapAction` | Two distinct URIs for two operations | Action |
| `soap:address/@location` | `https://api.example.test/ws/orders` | Actual HTTP(S) URL |

**Two operations sharing one `soap:address` is a completely normal configuration.** The WSDL messages and XSD provide the payload shape so the client sends the proper SOAP Body. A client generated from the WSDL may have two distinct Java methods while both use the URL in `soap:address`.

## 8. Proxy or gateway routing is not necessarily the same as Spring-WS

In enterprise systems, requests may pass through an ingress, API gateway, or reverse proxy before reaching Spring-WS:

~~~text
Client
  POST https://api.example.test/soap/orders
    |
    v
Gateway:
  /soap/orders -> http://order-service:8080/ws/orders
    |
    v
MessageDispatcherServlet (/ws/*)
    |
    v
EndpointMapping by SOAP payload QName
~~~

Gateways typically choose upstreams using **host/path/method**. Some products also support routing by HTTP header, SOAP action, or XML inspection, but **that is product-specific configuration**, not default behavior for every reverse proxy.

Suppose a gateway forwards all `/soap/*` traffic to a Spring-WS application whose servlet mapping is `/ws/*`. Without extra rules, the external path only determines **where the request is delivered**, while Spring-WS inside can still select `CancelOrderRequest` by QName, even if the client used a path resembling another operation's name.

### 8.1. A hazard: mistaking a URL for an operation restriction

Suppose an application exposes:

- `/soap/orders-read` for read-only clients.
- `/soap/orders-write` for clients with write permissions.

If both URLs are forwarded by the gateway to the **same `MessageDispatcherServlet` and the same set of endpoint mappings**, sending `CancelOrderRequest` to `/soap/orders-read` **can still be dispatched by Spring-WS to the cancel operation**, unless the infrastructure enforces constraints binding URL, operation, and access rights.

A URL name like `orders-read` cannot be treated as a sufficient authorization mechanism. You must enforce **authorization based on identity and the actual operation/business semantics**, combining gateway policy, endpoint security, and WS-Security as required.

### 8.2. Do not let WSDL publish internal addresses

If the WSDL is fetched through a gateway while `soap:address` says:

~~~xml
<soap:address
    location="http://order-service:8080/ws/orders"/>
~~~

external clients may be unable to call it. Configure the public URL, handle forwarded headers from trusted proxies, and verify WSDL location rewriting if using `MessageDispatcherServlet.setTransformWsdlLocations(true)`.

Note: **rewriting the location in the WSDL** does not automatically create a gateway route or change the servlet mapping. The published WSDL and actual infrastructure must be verified together.

## 9. Consistency between routing, validation, and JAXB

A message can hit the right HTTP URL and the right endpoint mapping yet still be **invalid against the XSD**:

~~~xml
<o:CancelOrderRequest xmlns:o="urn:example:orders:v1">
    <!-- missing orderId required by the schema -->
</o:CancelOrderRequest>
~~~

`@PayloadRoot` only matches the QName of the request element; it **does not automatically validate** `xs:sequence`, data types, `minOccurs`, `nillable`, or facets of child elements. XSD validation must be registered explicitly, for example via `PayloadValidatingInterceptor` in Spring-WS.

Similarly, JAXB unmarshalling turns XML into Java objects based on the generated mapping, but successfully instantiating an object **does not replace full schema validation**. For document/literal SOAP, verify at least:

1. **SOAP version and Envelope namespace** match the binding.
2. **Root QName** in the Body matches a published operation.
3. **XML payload structure** conforms to the XSD.
4. **Headers/action** comply with the service policy.
5. **Operation permissions and business preconditions** are checked before any side-effecting action.

In Spring-WS, the interceptor chain can perform XSD validation, WS-Security, tracing, and cross-cutting checks before the endpoint. However, processing order and SOAP Fault rendering must be configured and tested: do not assume every validator or security error turns into the same business Fault.

## 10. SOAP Faults, HTTP errors, and routing failures

When a client "cannot invoke an operation", determine whether the failure occurred **before** or **after** the request entered Spring-WS.

| Symptom | First Layer to Check | Interpretation and Action |
| --- | --- | --- |
| HTTP 404 from gateway | URL/gateway/servlet mapping | Route not found; does not prove payload is wrong |
| HTTP 405 | HTTP method/servlet | Possibly wrong GET or POST sent to the WSDL URL |
| HTTP 415 | Content-Type/SOAP binding | Check SOAP 1.1 `text/xml` vs. SOAP 1.2 `application/soap+xml` |
| SOAP `VersionMismatch` | SOAP processor | Incompatible Envelope namespace |
| Log "No endpoint mapping found" | `EndpointMapping` | Compare root QName, action, and registered mappings |
| XSD validation error | Interceptor/schema | Root may match while child elements are invalid or missing |
| SOAP `MustUnderstand` | SOAP Header processing | Required header not understood/processed by target node |
| HTTP 500 + SOAP Fault | SOAP/endpoint/security layer | Read Fault code, reason, and detail per SOAP version |
| HTTP 500 + HTML | Web server/proxy | Do not attempt to parse HTML as a `SoapFault` |
| HTTP 502/504 | Gateway/upstream | Check connectivity and timeouts between gateway and service |
| DNS/TCP/TLS failure | Pre-HTTP connection | No valid SOAP response to read |

In SOAP 1.1 over HTTP, a SOAP Fault normally carries HTTP 500 per the binding; SOAP 1.2 has different HTTP status rules. **Do not infer from HTTP 500 alone that a SOAP Fault is definitely present.** Nor can you conclude whether a write operation succeeded or failed in business logic solely from a read timeout.

### 10.1. Two different kinds of "not found"

**Case A — HTTP URL is not served:**

~~~http
POST /unknown/orders HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
~~~

The gateway or Servlet container may return HTTP 404 before the SOAP dispatcher reads the Body. Fix the URL or route rather than just changing `GetOrderRequest` to `CancelOrderRequest`.

**Case B — reached the SOAP dispatcher but no matching endpoint:**

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v2">
    <soap:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

The HTTP URL may correctly be `/ws/orders`, but the root QName is `{urn:example:orders:v2}GetOrderRequest`, which does not match an annotation expecting `v1`. The system may report no SOAP endpoint found and return an error response depending on implementation/configuration; **do not assume every such case returns HTTP 404**.

## 11. Security: never trust URL or SOAPAction instead of operation checks

For read-only operations, routing errors may cause the wrong query. For operations with side effects such as `CancelOrder`, `CreateInvoice`, or `TransferFunds`, security flaws from mixing up routing layers can be far more severe.

Principles to follow:

- **Authenticate identity** at the appropriate layer: TLS/mTLS, HTTP authentication, WS-Security tokens/signatures per contract.
- **Authorize by operation/business semantics**, not solely by path `/ws/orders` or the client-sent `SOAPAction` string.
- **Verify message integrity** when required by policy; if relying on WS-Security signatures, trust only the parts that are signed and properly verified.
- **Validate against XSD** to reject malformed data, without confusing schema validation with authentication/authorization.
- **Limit XML size and harden the parser** against external entities/DTDs or unauthorized external resources.
- **Do not log full SOAP Headers/Bodies by default**: messages may contain tokens, signatures, personal data, or payment details.
- **Guard against duplicate execution** on write operations when clients retry after read timeouts; a correlation ID aids tracing but does not guarantee idempotency.

If a reverse proxy enforces URL-based security while the Spring-WS app routes by payload without path constraints, design a unified policy and **test sending forbidden operations through every URL that can reach the servlet**. A clean URL or split WSDL does not replace runtime authorization.

## 12. Layered routing diagnostic workflow

Suppose a client invokes `CancelOrder` and does not get the expected response. Check in order:

1. **Network path:** DNS, TCP, TLS, HTTP Host, port, and the actual request URL.
2. **Gateway/Servlet mapping:** does the request reach `MessageDispatcherServlet`? If using Spring Boot, which servlet does `spring.webservices.path` apply to?
3. **Published WSDL:** what is `soap:address`? Is the WSDL binding SOAP 1.1 or SOAP 1.2? What action does `CancelOrder` declare?
4. **HTTP metadata:** do POST method, `Content-Type`, and `SOAPAction` or SOAP 1.2 action match the contract?
5. **SOAP Envelope:** does the Envelope namespace match the version, and what is the Body root QName?
6. **EndpointMapping:** is the `@Endpoint` scanned by the app? Does `@PayloadRoot` or `@SoapAction` match? Are multiple mapping strategies competing?
7. **Interceptors:** was the request blocked by WS-Security, `mustUnderstand`, or XSD validation before entering the endpoint?
8. **Business logic and response:** how far did the operation execute? Was there a SOAP Fault, HTTP error, or timeout? If a write operation's outcome is unknown, reconcile before retrying.

Log controlled metadata including **request/correlation ID, host/path, SOAP version, payload QName, action, HTTP status, fault code, and duration**. These fields are typically sufficient to pinpoint the failing layer without dumping full XML containing sensitive data.

## 13. Testing: separate SOAP routing tests from HTTP routing tests

### 13.1. Testing Spring-WS endpoints with mocks

`MockWebServiceClient` can verify how Spring-WS selects an endpoint based on the SOAP payload without starting a real HTTP port. Test mindset:

~~~text
Given:
  - Spring context contains @Endpoint for GetOrder and CancelOrder.
  - Payload QName endpoint mapping is enabled.
When:
  - Send {urn:example:orders:v1}GetOrderRequest.
Then:
  - Receive GetOrderResponse.

When:
  - Send {urn:example:orders:v1}CancelOrderRequest.
Then:
  - Receive CancelOrderResponse.
~~~

To test realistic behavior, use XSD request/response payloads and namespace-aware XML assertions. Tests that directly invoke Java methods **do not test** Spring-WS's `EndpointMapping` mechanism.

### 13.2. HTTP testing in an integration environment

The following scenarios require sending requests through a Servlet container or test gateway:

| Test Case | What to Verify |
| --- | --- |
| POST `/ws/orders` with `GetOrderRequest` | Reaches SOAP servlet, selects `getOrder` |
| POST `/ws/orders` with `CancelOrderRequest` | Same URL, selects `cancelOrder` |
| POST `/unknown/orders` | Fails at URL routing if no route exists |
| Erroneous POST to `/ws/orders.wsdl` | Do not assume the WSDL URL accepts SOAP POSTs |
| Change prefix `o` while keeping namespace URI | Does not change QName; routing unaffected |
| Change namespace `v1` to `v2` | No longer matches `v1` `@PayloadRoot` |
| `GetOrder` SOAPAction + `CancelOrderRequest` Body | Reveals mapping strategy and consistency rules |
| Send SOAP 1.2 to a SOAP 1.1-only endpoint | Reports SOAP version/binding compatibility error |
| Valid root payload with invalid child structure | Rejected by validator if validation is enabled |
| Request missing WS-Security token/signature | Rejected by policy before business logic |
| Route URL through gateway with prefix rewrite | Public WSDL and reachable URL must match |
| Send write operation to read-only URL | System **must not** allow privilege bypass via content routing |
| Read timeout after write operation | Do not auto-retry while outcome is uncertain |

Payload mock tests do not replace HTTP tests because they typically bypass Servlet URL mapping, gateways, DNS, TLS, and real HTTP status codes.

### 13.3. Example of two `curl` requests

Save the `GetOrder` SOAP request in `get-order.xml` and `CancelOrder` in `cancel-order.xml`, then run:

~~~bash
curl -i -X POST "http://localhost:8080/ws/orders" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:GetOrder"' \
  --data-binary @get-order.xml
~~~

~~~bash
curl -i -X POST "http://localhost:8080/ws/orders" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:CancelOrder"' \
  --data-binary @cancel-order.xml
~~~

Both commands POST to the **same URL**, differing only in action and Body content. When using only `@PayloadRoot` as in section 5, the highlighted deciding factor is the **request QName**. When action verification policies or action-based mappings are used, the outcome also depends on configuration.

On PowerShell, depending on the environment, `curl` may be an alias; you can use `curl.exe` when the standard cURL binary is needed. These are practical instruction commands, not commands executed within this lesson.

## 14. Case study: why changing the URL did not change the operation

A project registers `MessageDispatcherServlet` on `/soap/*` and has two handlers:

~~~java
@PayloadRoot(namespace = "urn:example:bank:v1",
             localPart = "GetBalanceRequest")
public Source getBalance(@RequestPayload Source request) { /* ... */ }

@PayloadRoot(namespace = "urn:example:bank:v1",
             localPart = "TransferFundsRequest")
public Source transfer(@RequestPayload Source request) { /* ... */ }
~~~

In practice, the code above is only an **illustrative excerpt**: a method returning `Source` must have a valid implementation and `@ResponsePayload` when returning a payload. The context assumes the enclosing class is registered as an `@Endpoint`.

The client sends:

~~~http
POST /soap/balance HTTP/1.1
Host: bank.example.test
Content-Type: text/xml
SOAPAction: "urn:example:bank:GetBalance"
~~~

but the SOAP Body is:

~~~xml
<b:TransferFundsRequest xmlns:b="urn:example:bank:v1">
    <b:transactionId>TX-1001</b:transactionId>
    <b:amount>100.00</b:amount>
</b:TransferFundsRequest>
~~~

Answer the following:

1. If `/soap/balance` is served by the same `/soap/*` servlet and mapped by `@PayloadRoot`, which operation is likely selected?
2. Is changing the URL to `/soap/transfer` required to select `transfer`?
3. Can a transfer be authorized solely based on `SOAPAction` or the `/soap/transfer` path?
4. What tests and safeguards should be added before deploying the funds transfer feature?

**Suggested answers:**

1. **`transfer`** will likely be selected because the root QName is `{urn:example:bank:v1}TransferFundsRequest`. However, additional interceptors/mappings could block the mismatch or select by another criterion.
2. **No.** With QName-based content routing, the URL primarily selects the servlet; the operation is chosen from the payload.
3. **No.** Path and `SOAPAction` are client-controlled inputs and are insufficient proof of identity or authorization. Authentication and authorization must be enforced per operation and protected data.
4. You must check WS-Security/TLS, payload validation, permission to invoke transfer, integrity, action–Body consistency, duplicate prevention via transaction ID/idempotency, safe logging, and testing through the real gateway.

Key takeaway: **"reaching the right URL" and "being authorized to run the right operation" are two independent conditions** in many SOAP deployments.

## 15. Design rules for enterprise systems

When designing a Spring-WS SOAP service with multiple operations and partners:

1. **Design XSD/WSDL first**: each operation has request/response global elements with clear QNames and consistent bindings and actions.
2. **Choose mapping strategies intentionally**: `@PayloadRoot` for content QName, `@SoapAction` when the contract requires action-based dispatch; avoid untested overlaps.
3. **Keep endpoint URLs consistent**: `soap:address`, Servlet mapping, and gateway routes must align; distinguish WSDL URLs from SOAP POST URLs.
4. **Do not use URLs as an implicit "operation firewall"** if multiple paths can enter the same dispatcher. Design authorization around the caller and operation.
5. **Validate XML against XSD**, namespaces, SOAP version, and header policies using appropriate validation and WS-Security interceptors.
6. **Classify errors by layer**: HTTP routing, SOAP dispatch, XSD validation, SOAP Faults, HTTP proxies, and TLS connections have distinct symptoms and fixes.
7. **Keep sensitive data out of full logs**; log enough metadata to trace the route and diagnose failures.
8. **Test discrepancies between path, action, and Body** using both Spring-WS mocks and real HTTP(S) tests, especially for operations with side effects.
9. **Manage contract versioning**: changing a namespace or root element changes the QName and can break existing clients even if the HTTP URL stays the same.
10. **Control retries/idempotency** for write operations; a timeout does not prove a request was not executed.

## 16. Self-check

**Question 1.** Two SOAP requests both POST to `/ws/orders` with `GetOrderRequest` and `CancelOrderRequest` in their respective Bodies. Must they invoke the same Java endpoint method?

**Question 2.** If prefix `o` is changed to `x` while keeping `urn:example:orders:v1`, must `@PayloadRoot` be changed?

**Question 3.** If the WSDL is downloaded at `/ws/orders.wsdl`, must the client POST to that URL?

**Question 4.** If the HTTP URL and `SOAPAction` are both correct but the payload root namespace is wrong, can `@PayloadRoot` select the intended method?

**Question 5.** Can `SOAPAction` be used as proof that the caller is permitted to run `CancelOrder`?

**Question 6.** Does a passing `MockWebServiceClient` test prove the gateway and TLS are configured correctly?

**Short answers:**

1. **No.** Content-based mapping can select different methods based on payload QName.
2. **No.** The prefix does not identify the QName; the namespace URI and local name are what matter.
3. **No.** Use `soap:address/@location` from the WSDL or a verified endpoint URL.
4. **Does not match the expected QName**; check the mapping strategy and actual namespace.
5. **No.** Independent authentication/authorization and appropriate security policies are required.
6. **No.** Mock SOAP tests do not replace Servlet URL mapping, proxy, and real HTTPS tests.

## 17. Key takeaways

- **HTTP routing** delivers requests to the web server/`MessageDispatcherServlet` based on URL, method, and infrastructure rules; **SOAP routing** selects a handler from message content or action via `EndpointMapping`.
- With **`@PayloadRoot`**, the deciding factor is the **QName of the root element in the SOAP Body**: `{namespace URI}localName`, not the prefix or Java method name.
- **One URL can serve multiple SOAP operations**. Conversely, multiple URLs can enter the same dispatcher; never infer operation restrictions solely from the path.
- **`SOAPAction` is not an endpoint URL and does not replace payload QName**. Action-based mapping is a separate strategy whose interaction with content-based mapping must be tested.
- **XSD/WSDL, JAXB, Servlet mapping, SOAP version, and security interceptors** participate at different stages. Design and test them consistently to avoid integration failures.
- When diagnosing, separate **HTTP 404/405/415**, **missing SOAP endpoint mapping**, **XSD validation**, **SOAP Fault**, and **DNS/TLS/timeout errors**.
- In enterprise services, **per-operation authorization, message validation, and testing through a real gateway** are essential, especially for SOAP requests with side effects.
