# SOAP binding, transport, action, and Service Address

## 1. Four Pieces of Information That Determine How a SOAP Service Is Called

When receiving a **WSDL** document, a SOAP client needs to determine not only what operations the service exposes, but also **what protocol to use, how to package messages, what action to send, and what address to connect to**. This is the core of **Reading and Publishing WSDL** in the **Spring Web Services (Spring-WS)** module under a **contract-first** approach.

For example, a system needs to call the `GetOrder` operation on an order service. Four pieces of information must work together:

| Information | Typical Location in WSDL 1.1 | Question Answered |
| --- | --- | --- |
| **SOAP binding** | `wsdl:binding` and `soap:binding` | Over SOAP and in what document style are the abstract operations transmitted? |
| **Transport** | `soap:binding/@transport` | What transport mechanism does SOAP use, such as SOAP over HTTP? |
| **Action** | `soap:operation/@soapAction` | What action value does this SOAP operation advertise to clients? |
| **Service address** | `wsdl:service/wsdl:port/soap:address/@location` | Which actual URL receives the HTTP POST? |

**Do not equate these three URI strings:** `transport="http://schemas.xmlsoap.org/soap/http"` is the SOAP-over-HTTP identifier, `soapAction="urn:example:orders:GetOrder"` is the action identifier, and `location="https://api.example.test/soap/orders"` is the network address to connect to. Each serves a distinct purpose.

In contract-first service design, WSDL defines the public interface, XSD describes XML structure, JAXB maps to Java, Spring-WS endpoints handle business logic, and SOAP clients send messages matching the binding. When any of these four pieces of information is wrong, clients may receive HTTP 404/415, SOAP Faults, operation-not-found errors, or connection failures.

## 2. From Abstract Description to Concrete Configuration in WSDL 1.1

WSDL 1.1 separates **what the service can do** from **how and where to call it**:

~~~mermaid
flowchart TD
    A["wsdl:types — request/response XSD"] --> B["wsdl:message — data elements"]
    B --> C["wsdl:portType — abstract operations"]
    C --> D["wsdl:binding — SOAP + transport + action"]
    D --> E["wsdl:service / wsdl:port — binding and endpoint URL"]
    E --> F["SOAP client: builds XML and sends request"]
~~~

| WSDL 1.1 Element | Role | Is It an Endpoint URL? |
| --- | --- | --- |
| `wsdl:types` | Defines/embeds or references XSDs for payloads | No |
| `wsdl:message` | Declares input/output/fault messages | No |
| `wsdl:portType` | Transport-independent collection of operations | No |
| `wsdl:binding` | Maps portType to concrete SOAP and transport details | No |
| `wsdl:service` | Groups related service ports | No |
| `wsdl:port` | Pairs a concrete binding with an endpoint | Contains address in extension element |
| `soap:address` | URL address accessed by SOAP clients | **Yes** |

A `portType` can have multiple `binding`s (e.g., SOAP 1.1 and SOAP 1.2); a binding can be used by multiple `port`s at different URLs. **Operation name**, **SOAP action**, and **endpoint URL** are three separate concepts even if their names or paths look similar.

This lesson uses **WSDL 1.1** because it is the standard format in Spring-WS integrations. WSDL 2.0 has a different component model and syntax; do not directly apply WSDL 1.1 paths such as `wsdl:portType` and `wsdl:port` to WSDL 2.0 documents.

## 3. Complete WSDL 1.1 Example: OrderService

Let us look at a document/literal contract for the `GetOrder` operation. The example below shares the namespace `urn:example:orders:v1` for WSDL definitions and business elements to make it easy to follow; in real systems, the two target namespaces may differ.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    name="OrderService"
    targetNamespace="urn:example:orders:v1">

    <wsdl:types>
        <xs:schema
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
        </xs:schema>
    </wsdl:types>

    <wsdl:message name="GetOrderInput">
        <wsdl:part name="parameters"
                   element="tns:GetOrderRequest"/>
    </wsdl:message>

    <wsdl:message name="GetOrderOutput">
        <wsdl:part name="parameters"
                   element="tns:GetOrderResponse"/>
    </wsdl:message>

    <wsdl:portType name="OrderPortType">
        <wsdl:operation name="GetOrder">
            <wsdl:input message="tns:GetOrderInput"/>
            <wsdl:output message="tns:GetOrderOutput"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="OrderSoap11Binding"
                  type="tns:OrderPortType">
        <soap:binding
            style="document"
            transport="http://schemas.xmlsoap.org/soap/http"/>

        <wsdl:operation name="GetOrder">
            <soap:operation
                soapAction="urn:example:orders:GetOrder"/>
            <wsdl:input>
                <soap:body use="literal"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"/>
            </wsdl:output>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="OrderService">
        <wsdl:port
            name="OrderSoap11Port"
            binding="tns:OrderSoap11Binding">
            <soap:address
                location="https://api.example.test/soap/orders"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
~~~

**Contract reading flow:**

1. `GetOrderRequest` and `GetOrderResponse` are XSD **global elements**. The XML structure is described inside `wsdl:types`.
2. `GetOrderInput` and `GetOrderOutput` are **WSDL messages**, each pointing to a global XSD element.
3. `OrderPortType` defines an operation named `GetOrder` with its corresponding input and output.
4. `OrderSoap11Binding` references `tns:OrderPortType`, specifying **SOAP 1.1 document/literal over HTTP** and the action for `GetOrder`.
5. `OrderSoap11Port` points to that binding and declares the **actual invocation URL**.

When troubleshooting errors, trace dependencies in order: `service → port → binding → portType → message → XSD`. If you only open `wsdl:portType`, you see the operation name but **not yet the transport, action, or endpoint URL**.

## 4. `wsdl:binding` Connects Operations to Concrete SOAP Details

The key section:

~~~xml
<wsdl:binding name="OrderSoap11Binding"
              type="tns:OrderPortType">
    <soap:binding
        style="document"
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
~~~

### 4.1. Distinguishing Two Elements Both Named "binding"

- `wsdl:binding` belongs to namespace **`http://schemas.xmlsoap.org/wsdl/`**. It defines a named binding linked to a portType via `type="tns:OrderPortType"`.
- `soap:binding` belongs to namespace **`http://schemas.xmlsoap.org/wsdl/soap/`**. This is the **WSDL SOAP 1.1 extension element**, providing `style` and `transport` for the binding.

Prefixes can change from `wsdl` to `w` or `soap` to `s` without altering meaning, as long as the namespace URIs are right.

### 4.2. `style="document"` vs. `style="rpc"`

`soap:binding/@style` indicates the representation style of the SOAP message:

| Style | Core Meaning | Impact on Payload |
| --- | --- | --- |
| `document` | SOAP Body contains XML documents per schema/contract | Typically uses a request/response element described by XSD |
| `rpc` | SOAP Body is interpreted under procedure-call conventions, with RPC wrapper/parameter structure | Parameter representation and wrapper names follow RPC rules |

`soap:operation` can also declare `style` to override the binding-level default for individual operations. Do not guess style solely from names like `GetOrderRequest`.

### 4.3. `use="literal"` vs. `use="encoded"`

`soap:body/@use` describes how SOAP Body content is encoded:

- **`literal`:** XML elements/types are expressed directly per the schema definition; suited for contract-first design and cross-platform interoperability.
- **`encoded`:** uses SOAP encoding rules; appeared in legacy services but often causes interoperability issues and does not comply with common WS-I Basic Profile rules for document/literal.

In new Spring-WS projects, design with **document/literal** using request/response elements with clear XSD structure. Still, `document` and `literal` are **two independent attributes**; seeing only one of them is not enough to conclude the whole model.

## 5. `transport`: Transport Mechanism Identifier, Not Server Address

Example:

~~~xml
<soap:binding
    style="document"
    transport="http://schemas.xmlsoap.org/soap/http"/>
~~~

The string `http://schemas.xmlsoap.org/soap/http` is the **standard URI identifying the SOAP HTTP transport binding** in WSDL SOAP 1.1. It is **not a path for sending requests**, not a WSDL download URL, and does not need to open in a browser.

### 5.1. HTTPS Still Uses the Same Transport URI

These two values:

~~~xml
transport="http://schemas.xmlsoap.org/soap/http"
~~~

and:

~~~xml
<soap:address
    location="https://api.example.test/soap/orders"/>
~~~

**Do not conflict.** The `transport` attribute specifies the SOAP-over-HTTP mechanism; the `https://...` address indicates HTTP protected by TLS on the wire. Do not replace `transport` with `https://api.example.test/soap/orders`, and do not invent an "upgraded" transport URI like `https://schemas.xmlsoap.org/...` just because the endpoint uses HTTPS.

### 5.2. Transport Does Not Describe All Security

An `https://...` URL tells the client to expect TLS, but **does not by itself guarantee** valid certificates, client authentication, or WS-Security message signatures. Those aspects may be further governed by TLS/mTLS configuration, WS-SecurityPolicy, or operational agreements.

For example, an `SSLHandshakeException` due to an untrusted certificate in the truststore occurs **before the Spring-WS endpoint reads the SOAP Body**. That is a TLS connection failure; you cannot infer a SOAP Fault from that symptom alone.

## 6. `soapAction`: Identifying the Intent of the Operation

In WSDL 1.1 with a SOAP 1.1 binding:

~~~xml
<wsdl:operation name="GetOrder">
    <soap:operation soapAction="urn:example:orders:GetOrder"/>
    <!-- input / output ... -->
</wsdl:operation>
~~~

`soapAction` specifies the **`SOAPAction` HTTP header** value advertised for that operation when using SOAP 1.1 over HTTP. It may be a `urn:...` URI, an HTTP URI, or an empty string per the contract. It is an **action identifier**, not necessarily a reachable URL.

SOAPAction is **not**:

- The URL clients POST to. That URL lives in `soap:address/@location`.
- The QName of the request root element. That QName is defined in the XSD/WSDL message.
- The Java method name of the Spring-WS endpoint.
- An authentication or authorization mechanism; the server must enforce security independently.
- Automatically synonymous with WS-Addressing `wsa:Action`, though they may be configured to relate per contract.

### 6.1. Example HTTP SOAP 1.1 Request

~~~http
POST /soap/orders HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"
~~~

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
    <soap:Header/>
    <soap:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

Three values must align:

| On-the-Wire Component | Value | Determined By |
| --- | --- | --- |
| HTTP request target | `/soap/orders` on host `api.example.test` | `soap:address/@location` |
| HTTP `SOAPAction` | `"urn:example:orders:GetOrder"` | `soap:operation/@soapAction` |
| SOAP Body root | `{urn:example:orders:v1}GetOrderRequest` | Global XSD element referenced by `wsdl:message` |

Spring-WS can map endpoints by **payload QName** with `@PayloadRoot` or by action with `@SoapAction` when the corresponding mapping mechanism is configured. So do not assume changing HTTP `SOAPAction` automatically makes `@PayloadRoot` pick a different endpoint: you must understand how the application configures endpoint mappings.

### 6.2. Empty Action, Missing Action, and Partner Differences

In the SOAP 1.1 HTTP binding, `SOAPAction` is a protocol-defined header. Common variations include:

~~~http
SOAPAction: "urn:example:orders:GetOrder"
~~~

~~~http
SOAPAction: ""
~~~

~~~http
SOAPAction:
~~~

Under SOAP 1.1 semantics, **a URI string**, **a quoted empty string**, and **a header with no value** can carry different meanings. For SOAP 1.1, HTTP clients must follow header rules in the binding and WSDL contract; meanwhile, some legacy stacks require very specific formatting. When a WSDL advertises an empty action, do not assume sending an arbitrary URI will be compatible.

Practical errors that can occur when action mismatches:

- A proxy or gateway routing by action fails to find the operation.
- The service framework requires a specific action and returns an HTTP error/SOAP Fault.
- A legacy client matches a different action than the newly published WSDL.
- The SOAP Body has the right QName, yet the system is configured to route by action, causing the call to fail anyway.

Inspect both the **published WSDL**, the **actual outgoing HTTP headers**, and the server's routing configuration. Action may be mere metadata for a payload-routed endpoint; an action mismatch does not always cause a failure.

## 7. `soap:address/@location`: The Endpoint URL

In WSDL 1.1:

~~~xml
<wsdl:service name="OrderService">
    <wsdl:port
        name="OrderSoap11Port"
        binding="tns:OrderSoap11Binding">
        <soap:address
            location="https://api.example.test/soap/orders"/>
    </wsdl:port>
</wsdl:service>
~~~

This is where **`wsdl:port` pairs a binding with an endpoint URL**. A SOAP client generated from WSDL usually uses `location` as its default request destination, though many client libraries allow overriding the URL via runtime configuration.

**Distinctions:**

| Concept | Example | Purpose |
| --- | --- | --- |
| WSDL download URL | `https://api.example.test/ws/orders.wsdl` | Fetch the contract description |
| SOAP endpoint URL | `https://api.example.test/soap/orders` | Receive POST SOAP messages |
| SOAP transport URI | `http://schemas.xmlsoap.org/soap/http` | Identify transport type |
| SOAP action URI | `urn:example:orders:GetOrder` | Identify action |
| Business namespace | `urn:example:orders:v1` | Identify XML elements and types |

The WSDL path and endpoint path **can be different**, and often are. Do not POST SOAP requests to the `.wsdl` URL just because that is the address the client generator read. Likewise, do not assume sending GET to the endpoint URL will return the WSDL.

### 7.1. One Service with Multiple Ports or URLs

A WSDL can describe multiple `wsdl:port`s, for example:

~~~xml
<wsdl:service name="OrderService">
    <wsdl:port name="OrderSoap11Port"
               binding="tns:OrderSoap11Binding">
        <soap:address
            location="https://api.example.test/soap/orders"/>
    </wsdl:port>

    <wsdl:port name="OrderSoap11BackupPort"
               binding="tns:OrderSoap11Binding">
        <soap:address
            location="https://backup.example.test/soap/orders"/>
    </wsdl:port>
</wsdl:service>
~~~

These two ports use the same binding but different endpoint URLs. Having multiple ports **does not automatically** mean failover: clients need a policy to choose or switch ports. In production, avoid putting unready backup URLs or internal URLs into a public WSDL.

### 7.2. Reverse Proxies and Mis-Published Addresses

When Spring-WS runs behind an API gateway, ingress, or reverse proxy, the internal address may differ from the public address:

~~~text
Client
  -> https://api.example.test/soap/orders
  -> gateway / reverse proxy
  -> http://orders-service:8080/ws/orders
  -> Spring-WS MessageDispatcherServlet
~~~

If the WSDL instead contains:

~~~xml
<soap:address location="http://orders-service:8080/ws/orders"/>
~~~

external clients may fail to call it, even if the WSDL page downloads fine. When publishing WSDL, ensure `soap:address/@location` is a **URL actually reachable by target clients**, with the right HTTPS scheme, domain, port, and path.

Spring-WS provides **request-based WSDL location transformation** via `MessageDispatcherServlet` configuration, such as `setTransformWsdlLocations(true)`. However, results also depend on servlet mappings, how the server/proxy supplies host/scheme/context, and forwarded header handling configuration. Test the WSDL via the **actual public URL through the gateway**, not only by hitting the internal container directly. Never blindly trust Host/Forwarded headers from untrusted sources when generating published addresses.

## 8. SOAP 1.1 and SOAP 1.2 Have Different WSDL Bindings

WSDL 1.1 can use separate extension elements for SOAP 1.1 and SOAP 1.2. Common prefixes:

| Item | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| WSDL binding extension namespace | `http://schemas.xmlsoap.org/wsdl/soap/` | `http://schemas.xmlsoap.org/wsdl/soap12/` |
| Binding declaration element | `soap:binding` | `soap12:binding` |
| SOAP operation element | `soap:operation` | `soap12:operation` |
| Endpoint address | `soap:address` | `soap12:address` |
| SOAP Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Typical HTTP media type | `text/xml` | `application/soap+xml` |
| Typical action over HTTP | `SOAPAction` header | `action` parameter of `application/soap+xml` when used |

**The WSDL binding extension namespace is not the SOAP Envelope namespace.** For example, `xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"` in WSDL is **different** from `xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"` in a SOAP message.

### 8.1. SOAP 1.2 Binding Fragment in WSDL 1.1

Suppose `wsdl:definitions` also declares:

~~~xml
xmlns:soap12="http://schemas.xmlsoap.org/wsdl/soap12/"
~~~

You can define **another binding** for the same `OrderPortType`:

~~~xml
<wsdl:binding name="OrderSoap12Binding"
              type="tns:OrderPortType">
    <soap12:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>

    <wsdl:operation name="GetOrder">
        <soap12:operation
            soapAction="urn:example:orders:GetOrder"/>
        <wsdl:input>
            <soap12:body use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap12:body use="literal"/>
        </wsdl:output>
    </wsdl:operation>
</wsdl:binding>
~~~

This binding can only be invoked when a `wsdl:port` references it and uses `soap12:address`, such as:

~~~xml
<wsdl:port name="OrderSoap12Port"
           binding="tns:OrderSoap12Binding">
    <soap12:address
        location="https://api.example.test/soap12/orders"/>
</wsdl:port>
~~~

These are **additional extension fragments**, not a standalone complete WSDL. To integrate into the section 3 example, declare the `soap12` prefix on `wsdl:definitions`, add the new binding at definitions level, and add the port to the existing `wsdl:service`.

### 8.2. Illustrative SOAP 1.2 HTTP Request

~~~http
POST /soap12/orders HTTP/1.1
Host: api.example.test
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:GetOrder"
~~~

~~~xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:o="urn:example:orders:v1">
    <env:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </env:Body>
</env:Envelope>
~~~

In SOAP 1.2, action when present can be passed via the `action` parameter of the `application/soap+xml` media type; do not mechanically apply SOAP 1.1 HTTP `SOAPAction` rules to every client. The relationship between action, WSDL, and target policy must be verified against the concrete binding/framework.

**Changing Content-Type alone is not enough to convert SOAP 1.1 to SOAP 1.2.** The Envelope namespace, WSDL binding, Fault handling mechanism, and server/client support must also be compatible.

## 9. Spring-WS Publishing WSDL from XSD with `DefaultWsdl11Definition`

In Spring-WS, contract-first development often starts with an XSD containing global elements such as `GetOrderRequest` and `GetOrderResponse`. The application can publish a WSDL 1.1 generated from the XSD and configuration properties.

Java configuration example (illustrative):

~~~java
import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@EnableWs
@Configuration
public class OrderWsConfig {

    private static final String NS = "urn:example:orders:v1";

    @Bean
    public XsdSchema orderSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("order.xsd")
        );
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema orderSchema) {
        DefaultWsdl11Definition definition =
            new DefaultWsdl11Definition();

        definition.setPortTypeName("OrderPortType");
        definition.setServiceName("OrderService");
        definition.setTargetNamespace(NS);
        definition.setLocationUri("/ws/orders");
        definition.setSchema(orderSchema);
        definition.setCreateSoap11Binding(true);
        definition.setCreateSoap12Binding(false);

        Properties actions = new Properties();
        actions.setProperty("GetOrder", "urn:example:orders:GetOrder");
        definition.setSoapActions(actions);

        return definition;
    }
}
~~~

Assumptions accompanying the example:

- The file `order.xsd` actually exists on the classpath, declaring the corresponding namespace and `GetOrderRequest`/`GetOrderResponse` elements; these are sample names to be replaced with your real contract.
- Spring-WS uses default `Request`/`Response` suffix naming conventions to infer operations when generating WSDL; inspect the resulting WSDL to verify the operation named `GetOrder` was generated as intended.
- `setLocationUri("/ws/orders")` sets the **address published in the SOAP binding**, and does not automatically create a new HTTP route. The POST path must actually be configured and served by the servlet/application.
- `setSoapActions` is how actions are set when generating the binding. Operation names in `Properties` must match the generated operation names.
- The illustrative configuration does not include registering `MessageDispatcherServlet` and project handlers; the published WSDL path depends on servlet mappings.

If `MessageDispatcherServlet` is registered under `/ws/*`, the WSDL bean named `orders` is typically accessed at `/ws/orders.wsdl`. **The WSDL download URL** remains distinct from **`/ws/orders`, which is the URL for sending SOAP messages**. Depending on whether the application has a context path/gateway, verify the actual public address.

### 9.1. Configuring Published Address Updates Behind a Proxy

In Servlet configuration:

~~~java
MessageDispatcherServlet servlet =
    new MessageDispatcherServlet();
servlet.setApplicationContext(applicationContext);
servlet.setTransformWsdlLocations(true);
~~~

This is only the part related to **transforming addresses in the WSDL**. The code must be placed in the servlet registration configuration appropriate for your Spring Boot/Spring-WS version; `applicationContext` is provided by the application. This mechanism does not replace public URL configuration, forwarded headers, and reverse proxy routing.

When using dynamic WSDL, always inspect the published WSDL **after the latest deployment**, especially when changing host, context path, TLS, or gateway paths. Clients that generated code from an older WSDL may still hold the old endpoint URL; updating the server does not necessarily make clients pick up the new address automatically.

## 10. How Do Spring-WS Endpoints and SOAP Clients Use the Binding?

### 10.1. Endpoint Receiving Requests by Payload QName

An endpoint can select the operation based on the root element of the SOAP Body:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderService orderService;

    public OrderEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return orderService.findById(request.getOrderId());
    }
}
~~~

`OrderService`, `GetOrderRequest`, and `GetOrderResponse` are hypothetical application types, typically implemented/generated from XSD and business logic. The code illustrates **how payload QName mapping works**; actual JAXB unmarshalling also requires beans/adapters matching your project runtime.

Here, `@PayloadRoot` uses the **namespace and local name of the XSD global element**, not `soapAction` as the `namespace` parameter value. If a client sends a root element in a different namespace, endpoint mapping may fail to match the request even if the HTTP URL and action are right.

Spring-WS also provides the `@SoapAction` annotation to map by action when the corresponding mapping mechanism is configured. Choosing payload-based or action-based mapping must be consistent with the contract and the project's endpoint management approach.

### 10.2. Client Sending Action with `WebServiceTemplate`

On the Java SOAP client side, an example using `WebServiceTemplate`:

~~~java
import org.springframework.ws.soap.client.core.SoapActionCallback;

GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-1001");

GetOrderResponse response = (GetOrderResponse)
    webServiceTemplate.marshalSendAndReceive(
        "https://api.example.test/soap/orders",
        request,
        new SoapActionCallback("urn:example:orders:GetOrder")
    );
~~~

`webServiceTemplate` must be configured with an appropriate message factory, marshaller, and unmarshaller; request/response classes come from the project's contract. The example uses the overload taking **endpoint URL**, **request object**, and **message callback**, suited to illustrating SOAP 1.1.

Meaning of the three configuration sources:

| Client Side | Value in Example | Link to WSDL |
| --- | --- | --- |
| URL passed to `marshalSendAndReceive` | `https://api.example.test/soap/orders` | `soap:address/@location` |
| `SoapActionCallback` | `urn:example:orders:GetOrder` | `soap:operation/@soapAction` |
| `GetOrderRequest` object after JAXB marshal | XML element `{urn:example:orders:v1}GetOrderRequest` | `wsdl:message` and XSD |

`SoapActionCallback` only handles the action at the message layer. It does not turn a schema-invalid object into a valid one, does not guarantee a successful HTTP status, and does not fix an unreachable endpoint URL. For SOAP 1.2, configure the message factory/version and verify how the HTTP sender actually serializes the action.

### 10.3. WSDL Is Not an Automatic Runtime Router

Publishing a WSDL **does not automatically implement business logic**. The endpoint must actually run, the URL must be properly mapped by the servlet/gateway, and SOAP message configuration must match. Likewise, editing `soap:address` in the WSDL does not necessarily change the servlet path listening for requests; both configurations must stay synchronized.

## 11. Distinguishing Wrong Binding, Wrong Action, Wrong URL, and Wrong Payload

Common errors have similar symptoms yet require different fixes:

| Symptom | Possible Cause | Check First |
| --- | --- | --- |
| HTTP 404 | SOAP request sent to WSDL URL, wrong path, or proxy not routing | `soap:address/@location`, HTTP request target, and gateway route |
| HTTP 405 | GET sent to a POST-only endpoint, or wrong method | HTTP method and servlet mapping |
| HTTP 415 | `Content-Type` mismatches SOAP version/binding | SOAP 1.1 `text/xml` vs. SOAP 1.2 `application/soap+xml` |
| HTTP 401/403 | HTTP auth, gateway, or TLS policy blocked the call | Auth headers, access policies, and proxy |
| SOAP Fault `VersionMismatch` | Envelope namespace mismatches SOAP version | SOAP 1.1/1.2 binding and Envelope |
| SOAP Fault `MustUnderstand` | Required SOAP Header not processed | Headers, WS-Security/Addressing, and policies |
| Endpoint mapping not found | Root QName mismatches `@PayloadRoot` or action mapping mismatches | Payload root QName, action, and mappings |
| Client fails to unmarshal response | Response element/type differs from XSD or wrong SOAP version | `wsdl:output`, XSD, unmarshalling |
| DNS/connect/TLS error | Host fails to resolve, port closed, invalid certificate | Endpoint URL, DNS, network, truststore/mTLS |
| WSDL loads but client cannot call service | `soap:address` contains internal URL or wrong scheme | WSDL fetched through public gateway, published address |

A SOAP Fault may be accompanied by HTTP 500 in SOAP 1.1. **HTTP 500 is not enough to conclude** the server produced a SOAP Fault, because a gateway or web server might return HTML. Likewise, a connection error with no HTTP response cannot be attributed to a Fault code without seeing a SOAP Envelope.

### 11.1. Three Easily Confused Scenarios

**Scenario A — Right URL, wrong action:** The HTTP request reaches `/soap/orders`, the XML root is properly `GetOrderRequest`, but the header is `SOAPAction: "urn:example:orders:CancelOrder"`. If the server routes by action, the operation may fail to match; if it routes by payload QName, the request might still reach the endpoint. Check the actual configuration.

**Scenario B — Right action, wrong URL:** The client sends `SOAPAction: "urn:example:orders:GetOrder"` but POSTs to `/ws/orders.wsdl`. The server may return 405/404/HTML; the action header **does not turn a WSDL URL into a SOAP endpoint**.

**Scenario C — Right URL and action, wrong SOAP version:** The client sends a SOAP 1.2 Envelope while the binding expects SOAP 1.1. The result may be 415, a SOAP Fault, or a parse error depending on the framework. Changing action alone will not fix it: binding, media type, and Envelope namespace must be aligned.

## 12. Contract-First Testing Before Enterprise Integration

Testing should cover not just Java objects, but also **the published WSDL, HTTP transport, and XML on the wire**. With Spring-WS, you can test endpoints using `MockWebServiceClient` and clients using `MockWebServiceServer`; to verify reverse proxies, TLS, and public URLs, include integration tests over a real network or an appropriate test environment.

| Test Case | Outcome to Verify |
| --- | --- |
| GET public WSDL URL | Returns valid WSDL 1.1, with no unintended internal URLs |
| Inspect `wsdl:service/wsdl:port` | Each port points to the right binding and a client-usable address |
| Inspect `wsdl:binding/@type` | References the right `wsdl:portType` by QName |
| Inspect `soap:binding` | `style="document"` and transport URI match contract |
| Inspect `soap:operation` | Operation has the right action; if empty, client is configured consistently |
| Send valid SOAP 1.1 | `text/xml`, SOAP 1.1 Envelope, right SOAPAction, XSD-valid response |
| Send valid SOAP 1.2 to dedicated port if supported | `application/soap+xml`, SOAP 1.2 Envelope, right action |
| Change payload prefix while keeping URI | Server accepts as before since QName is unchanged |
| Root QName has different target namespace | Validation or routing detects mismatch per configuration |
| POST mistakenly to `.wsdl` URL | Clear URL/method error detected |
| Supply wrong SOAPAction | Behavior matches published routing/policy mechanism |
| Run behind HTTPS reverse proxy | WSDL publishes public HTTPS host/path and endpoint is actually reachable |
| Invalid TLS/mTLS certificate | Client reports clear connection/auth error; not mistaken for a business SOAP Fault |
| SOAP Fault from service | Client recognizes Fault in SOAP Body and binding-appropriate HTTP status |
| Client generated from WSDL | Successfully calls real operation and marshals/unmarshals with right namespace |

When logging for integration, include **correlation ID**, operation name, HTTP status, endpoint host/path, SOAP version, action value, and **root element QName**. Do not log passwords, tokens, full SOAP Bodies containing personal data, or WS-Security Header contents indiscriminately. HTTP error codes, SOAP Faults, and DNS/TLS errors should be categorized separately.

## 13. WSDL Reading Workflow When Onboarding a Partner System

When a partner provides a WSDL URL, proceed step by step:

1. **Fetch the actual WSDL** via the URL the client will use and confirm it is WSDL 1.1. Check that related XSD imports/includes are also accessible or resolvable.
2. **Find the appropriate `wsdl:service` and `wsdl:port`**, read the `binding` QName and `soap:address/@location`. Do not overlook choosing between SOAP 1.1/1.2 ports if both are published.
3. **Follow `binding/@type` to `wsdl:portType`**, identifying the operation name to call, input/output message names, and Faults if any.
4. **Read binding extensions `soap:binding`/`soap12:binding`** to determine style and transport; read `soap:body/@use` to identify literal/encoded.
5. **Read the operation's action** at `soap:operation`/`soap12:operation`, recording it exactly—including empty values.
6. **Follow `wsdl:message/wsdl:part` to global XSD elements**, identifying root QName, child elements, namespaces, and data types.
7. **Generate/configure the SOAP client** per the WSDL, explicitly setting endpoint URL, message factory/SOAP version, marshaller, and action.
8. **Send a sample request in a test environment**, inspecting actual HTTP method, Content-Type, action, Envelope, and SOAP Body; compare response/Fault against the contract.
9. **Verify operation outside internal environments:** public host/path, TLS certificates, gateway routing, timeout limits, authentication, and WS-Security if required by the contract.

For a service with long-term stability requirements, save a **versioned** copy of the WSDL/XSD and track changes to namespace URIs, operations, bindings, actions, and endpoints; do not assume a dynamically generated WSDL today is identical to the version a partner client used to generate code months ago.

## 14. Scenario Exercise

A partner provides a WSDL containing:

~~~xml
<wsdl:binding name="InvoiceSoapBinding"
              type="tns:InvoicePortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="CreateInvoice">
        <soap:operation
            soapAction="urn:example:invoice:CreateInvoice"/>
        <wsdl:input>
            <soap:body use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
    </wsdl:operation>
</wsdl:binding>

<wsdl:service name="InvoiceService">
    <wsdl:port name="InvoiceSoapPort"
               binding="tns:InvoiceSoapBinding">
        <soap:address
            location="https://partners.example.test/soap/invoices"/>
    </wsdl:port>
</wsdl:service>
~~~

*This is an excerpt inside `wsdl:definitions`; prefixes `wsdl`, `soap`, and `tns` are assumed to be properly declared.*

**Questions:**

1. Which URL must the SOAP client POST to?
2. Is the `transport` value the request destination URL? Why or why not?
3. For SOAP 1.1, what is the corresponding `SOAPAction` value?
4. Under what style/use is the body transmitted?
5. If a client sends the right action but POSTs to `https://partners.example.test/ws/invoices.wsdl`, does the action guarantee the operation executes?
6. If the endpoint returns `HTTP 500`, can you conclude with certainty that it is a SOAP Fault?

**Suggested Answers:**

1. `https://partners.example.test/soap/invoices`.
2. **No.** `http://schemas.xmlsoap.org/soap/http` specifies the SOAP-over-HTTP transport, not the service host address.
3. `"urn:example:invoice:CreateInvoice"` in the HTTP `SOAPAction` header per the SOAP 1.1 binding and partner compatibility requirements.
4. `document/literal` according to `style="document"` and `use="literal"`.
5. **No.** The `.wsdl` URL may only allow GET for the WSDL document and reject SOAP POSTs. The client must use the `soap:address` location or an equivalently configured endpoint.
6. **No.** You must inspect `Content-Type`, SOAP Envelope, and the `Fault` element; an HTTP 500 could be an infrastructure error returning HTML.

## 15. Key Takeaways

- **`wsdl:portType`** describes abstract operations, whereas **`wsdl:binding`** provides concrete SOAP invocation details and **`wsdl:service/wsdl:port`** points to the address.
- **`soap:binding/@transport`** identifies the SOAP-over-HTTP mechanism, **not the endpoint URL**; an HTTPS endpoint can still use the transport URI `http://schemas.xmlsoap.org/soap/http`.
- **`soap:operation/@soapAction`** is the action at the SOAP 1.1 HTTP binding layer; do not automatically equate it with operation name, payload QName, WS-Addressing action, or service address.
- **`soap:address/@location`** is where clients send SOAP requests. The `.wsdl` download URL can be completely different from the URL receiving SOAP POSTs.
- **SOAP 1.1 and SOAP 1.2** differ in binding extensions, Envelope namespaces, and HTTP media types; clients must pick the right port/binding and action representation.
- In **contract-first Spring-WS**, publishing WSDL from XSD via `DefaultWsdl11Definition` is one option; verify the actual published WSDL, endpoint mappings, JAXB payloads, client configuration, and public URL behind reverse proxies.
- When diagnosing integrations, check **address → SOAP version/Content-Type → action → root QName → schema/operation → response/Fault** to pinpoint the failing layer and avoid fixing the wrong thing.
