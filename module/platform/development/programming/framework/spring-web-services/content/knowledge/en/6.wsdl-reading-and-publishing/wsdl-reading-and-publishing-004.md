# Separating the Abstract Interface from Deployment Address Configuration in WSDL

In SOAP systems, the same business capability may run on `localhost`, a staging environment, behind an API Gateway, or across multiple production servers. **The business contract should not change simply because the deployment URL changes.** WSDL is designed to separate what **operations and data the service provides** from **what protocol and address to call it at**.

This lesson belongs to the **Reading and Publishing WSDL** chapter in the **SPRING_WEB_SERVICES** module. The context is developing *contract-first* SOAP services with Spring Web Services (Spring-WS): designing XSD/WSDL, JAXB mapping, building endpoints and SOAP clients, handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing in enterprise integration. Examples use **WSDL 1.1 with SOAP 1.1 over HTTP** unless noted otherwise. WSDL 2.0 uses different terminology and a different component model.

## 1. Distinguishing Abstract Interface, Binding, and Deployment Address

Suppose a client application needs the `SubmitOrder` operation:

- **Abstract interface** answers: what operations exist, what messages are received, what messages are returned, and what XSD does the data conform to?
- **Binding** answers: how is that operation packaged as SOAP, using SOAP 1.1 or SOAP 1.2, document/literal or another style, and what SOAPAction?
- **Deployment** answers: which URL to call, which environment, and where is the port/service published?

In WSDL 1.1, this separation is expressed by the following components:

| WSDL Component | Role | Does It Need to Change When Moving Servers/URLs? |
| --- | --- | --- |
| `wsdl:types` | Declares/imports XSD describing data | Usually **no**, if business logic is unchanged |
| `wsdl:message` | Declares message parts (`part`) | Usually **no** |
| `wsdl:portType` | Set of abstract operations and input/output/fault messages | Usually **no** |
| `wsdl:binding` | Maps portType to a concrete protocol and exchange format | **No**, if SOAP version/binding style/transport remain the same |
| `wsdl:service` | Groups one or more deployment ports | May change by environment |
| `wsdl:port` | Port tied to a binding and address info | May change by environment |
| `soap:address location` | Network SOAP connection address | **Yes**, when the endpoint changes |

```mermaid
flowchart TD
    X["types: XSD"] --> M["message: input/output"]
    M --> P["portType: abstract operations"]
    P --> B["binding: SOAP 1.1, document/literal"]
    B --> S["service / port"]
    S --> U1["soap:address — staging"]
    S --> U2["soap:address — production"]
```

**Distinction:** `portType` is an *abstract interface*, whereas `port` is a *published access point* referencing a concrete binding. Similar names easily cause confusion. In WSDL 1.1, `portType` does not directly contain a URL, while the actual address normally resides in `soap:address` inside `wsdl:port`.

## 2. The Abstract Part: `types`, `message`, and `portType`

Let us design an order submission service:

- Request: order ID and customer ID.
- Response: order ID and acceptance status.
- Operation: `SubmitOrder`.

Business XSD definitions should be independent of hostnames or HTTP ports. A WSDL document containing **only the abstract part** can be written as follows.

### 2.1. Example `orders-contract.wsdl`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="https://schemas.example.org/orders/contract/v1"
    xmlns:m="https://schemas.example.org/orders/model/v1"
    name="OrdersContract"
    targetNamespace="https://schemas.example.org/orders/contract/v1">

    <wsdl:types>
        <xs:schema
            targetNamespace="https://schemas.example.org/orders/model/v1"
            elementFormDefault="qualified">
            <xs:element name="SubmitOrderRequest">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="orderId" type="xs:string"/>
                        <xs:element name="customerId" type="xs:string"/>
                    </xs:sequence>
                </xs:complexType>
            </xs:element>
            <xs:element name="SubmitOrderResponse">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="orderId" type="xs:string"/>
                        <xs:element name="accepted" type="xs:boolean"/>
                    </xs:sequence>
                </xs:complexType>
            </xs:element>
        </xs:schema>
    </wsdl:types>

    <wsdl:message name="SubmitOrderInput">
        <wsdl:part name="parameters" element="m:SubmitOrderRequest"/>
    </wsdl:message>
    <wsdl:message name="SubmitOrderOutput">
        <wsdl:part name="parameters" element="m:SubmitOrderResponse"/>
    </wsdl:message>

    <wsdl:portType name="OrdersPortType">
        <wsdl:operation name="SubmitOrder">
            <wsdl:input message="tns:SubmitOrderInput"/>
            <wsdl:output message="tns:SubmitOrderOutput"/>
        </wsdl:operation>
    </wsdl:portType>
</wsdl:definitions>
```

This file describes **the data and operation requirements**, but does not yet tell clients which URL to send requests to. Several details must be understood accurately:

1. The WSDL `targetNamespace` is used for `message` and `portType`; the XSD payload namespace in this example is **different** from that namespace. This organization is valid as long as QNames and imports resolve properly.
2. `wsdl:part element="m:SubmitOrderRequest"` references an **XSD global element**; it does not describe a network address.
3. `wsdl:portType` declares the abstract operation `SubmitOrder` linked to input/output messages.
4. Without `wsdl:binding` and `wsdl:service`, this document is not yet sufficient for a client to know the concrete SOAP format or connect to an endpoint.

**The abstract part is what should be stably version-controlled.** Changing `SubmitOrderRequest`, QNames, elements, data types, or response messages is a contract change that can affect JAXB and existing clients.

## 3. The Concrete Part: `binding`, `service`, `port`, `soap:address`

A deployment WSDL can import the abstract contract, declare bindings, and attach the environment's SOAP address.

### 3.1. Example `orders-deployment.wsdl`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:c="https://schemas.example.org/orders/contract/v1"
    xmlns:tns="https://schemas.example.org/orders/deployment/v1"
    name="OrdersDeployment"
    targetNamespace="https://schemas.example.org/orders/deployment/v1">

    <wsdl:import
        namespace="https://schemas.example.org/orders/contract/v1"
        location="orders-contract.wsdl"/>

    <wsdl:binding name="OrdersSoap11Binding" type="c:OrdersPortType">
        <soap:binding style="document"
            transport="http://schemas.xmlsoap.org/soap/http"/>

        <wsdl:operation name="SubmitOrder">
            <soap:operation
                soapAction="https://schemas.example.org/orders/SubmitOrder"/>
            <wsdl:input>
                <soap:body use="literal"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"/>
            </wsdl:output>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="OrdersService">
        <wsdl:port name="OrdersSoap11Port"
                   binding="tns:OrdersSoap11Binding">
            <soap:address
                location="https://api.example.org/soap/orders"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

This is a **complete deployment WSDL when the imported documents are accessible and resolve properly**. If `orders-deployment.wsdl` is published over HTTP, the relative path `orders-contract.wsdl` in `wsdl:import` must resolve to the contract document fetchable at the corresponding URL; merely having the file on the classpath does not automatically ensure external clients can download it.

Breakdown of key links:

| Declaration | Meaning |
| --- | --- |
| `wsdl:import namespace=... location=...` | Loads abstract definitions belonging to the contract namespace |
| `wsdl:binding type="c:OrdersPortType"` | Maps abstract portType to a SOAP binding |
| `soap:binding style="document"` | Uses document style for the SOAP Body |
| `soap:body use="literal"` | Represents messages literally per schema |
| `soap:operation soapAction=...` | Sets the action for the SOAP 1.1 operation under the HTTP binding |
| `wsdl:port binding="tns:OrdersSoap11Binding"` | A concrete port using the declared binding |
| `soap:address location="https://api.example.org/soap/orders"` | URL for executing SOAP calls in the current environment |

`soap:binding` sits in namespace `http://schemas.xmlsoap.org/wsdl/soap/` for **WSDL 1.1 binding extensions**. It differs from the SOAP 1.1 Envelope namespace `http://schemas.xmlsoap.org/soap/envelope/` appearing in XML exchanged on the wire.

With this document/literal contract, the SOAP payload contains **`m:SubmitOrderRequest`**, with no need to manually add an outer wrapper element named `SubmitOrder` based on `portType`. Moving from SOAP 1.1 to SOAP 1.2 or from document/literal to RPC requires revisiting the binding and tool compatibility. That is no longer merely changing an address.

### 3.2. Where Does an Actual SOAP Call Happen?

A client can fetch the WSDL from a published URL such as:

```text
GET https://api.example.org/soap/orders.wsdl
```

After resolving `wsdl:service/wsdl:port/soap:address`, the client sends the SOAP 1.1 request to the **runtime address**:

```http
POST /soap/orders HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "https://schemas.example.org/orders/SubmitOrder"

<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:m="https://schemas.example.org/orders/model/v1">
    <soapenv:Header/>
    <soapenv:Body>
        <m:SubmitOrderRequest>
            <m:orderId>ORD-1001</m:orderId>
            <m:customerId>C-100</m:customerId>
        </m:SubmitOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

The HTTP example shows a quoted SOAPAction header, appropriate for SOAP 1.1. SOAP 1.2 uses a different media type and action rules. **The WSDL download URL is not necessarily the URL receiving SOAP POSTs**: WSDL is the description document, while `soap:address` points to the service invocation endpoint. Inspect the exact path per environment rather than assuming `.wsdl` is the POST endpoint.

A successful SOAP response may carry:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:m="https://schemas.example.org/orders/model/v1">
    <soapenv:Body>
        <m:SubmitOrderResponse>
            <m:orderId>ORD-1001</m:orderId>
            <m:accepted>true</m:accepted>
        </m:SubmitOrderResponse>
    </soapenv:Body>
</soapenv:Envelope>
```

## 4. Changing Deployment Addresses While Preserving the Contract

Suppose three environments all execute the `SubmitOrder` operation with the same XSD and SOAP binding.

| Environment | Example `soap:address location` | What Stays the Same |
| --- | --- | --- |
| Local | `http://localhost:8080/ws/orders` | XSD, `message`, `portType`, and binding |
| Staging | `https://staging-api.example.org/soap/orders` | XSD, `message`, `portType`, and binding |
| Production | `https://api.example.org/soap/orders` | XSD, `message`, `portType`, and binding |

Across deployment WSDL variants, only the address value in `soap:address` needs to change **if** the new endpoint actually exposes the same binding, SOAP version, message schema, and communication policy. You must still verify firewalls, TLS, access permissions, certificates, and required headers. Changing a URL does not automatically stand up a running service at that URL.

### 4.1. Example of a Small Change

Before:

```xml
<soap:address xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
              location="https://staging-api.example.org/soap/orders"/>
```

After:

```xml
<soap:address xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
              location="https://api.example.org/soap/orders"/>
```

When only the address changes, JAXB classes representing `SubmitOrderRequest` and `SubmitOrderResponse` **do not need to change because of the network address**. The client may only need to configure the new endpoint, as long as binding and schema remain unchanged. If regenerating the client from WSDL, ensure the tool does not accidentally generate code from a different WSDL/XSD version.

### 4.2. One Service Can Have Multiple Ports

In WSDL 1.1, a `wsdl:service` can publish multiple `wsdl:port`s:

```xml
<wsdl:service xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
              xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
              xmlns:tns="https://schemas.example.org/orders/deployment/v1"
              name="OrdersService">
    <wsdl:port name="OrdersPrimary"
               binding="tns:OrdersSoap11Binding">
        <soap:address
            location="https://api-a.example.org/soap/orders"/>
    </wsdl:port>
    <wsdl:port name="OrdersSecondary"
               binding="tns:OrdersSoap11Binding">
        <soap:address
            location="https://api-b.example.org/soap/orders"/>
    </wsdl:port>
</wsdl:service>
```

Both ports use **the same binding**, so they must provide the same invocation style and message format even though the addresses differ. However, WSDL only lists the ports; it **does not define default failover, load-balancing, or address selection mechanisms** for clients. Clients/gateways must implement port selection, retry, and timeout handling aligned with business rules, especially for operations with side effects such as creating orders.

A service can also publish **two different bindings** for the same `portType`, e.g., SOAP 1.1 and SOAP 1.2, provided the corresponding bindings and ports are explicitly declared. Do not take a SOAP 1.2 address and assume SOAP 1.1 payloads/headers will still be accepted.

## 5. Splitting Contracts into Reusable Documents

There are multiple ways to organize documents depending on integration constraints.

### 5.1. Single WSDL

```text
orders.wsdl
  types
  message
  portType
  binding
  service / port / address
```

Advantage: a single URL is easy to download, with fewer external resources for clients to resolve. Disadvantage: environment-specific addresses live inside the contract document; when publishing for local/staging/production, transformation or separate deployment variants are needed.

### 5.2. Splitting Abstract WSDL and Deployment WSDL

```text
orders-contract.wsdl
  types + message + portType
           ▲
           │ wsdl:import
orders-deployment.wsdl
  binding + service + port + address
```

Advantage: easy to keep the abstract interface version stable while deployment documents vary by environment. Disadvantage: clients must **fetch and resolve all WSDL/XSD imports**; relative paths must be published accurately, and code generation tools must support the chosen document layout.

`wsdl:import` imports WSDL definitions; `xs:import` or `xs:include` handles XSD structures according to XML Schema namespace/schema rules. They are not interchangeable. For external documents, especially over HTTP, verify declared namespaces, URL stability, access permissions, and reachability from the client network. Do not point imports to file paths existing only on the server if clients cannot download them.

### 5.3. Version Management

Store immutable contract versions or clearly control changes:

```text
/contracts/orders/v1/orders-contract.wsdl
/contracts/orders/v1/orders.xsd
/deployments/staging/orders-deployment.wsdl
/deployments/prod/orders-deployment.wsdl
```

This is a **logical organization example**, not a mandate that applications use this exact directory layout. Changing the hostname/path of an endpoint with the same contract may not require bumping the XSD version. Conversely, changing QNames, request/response structures, SOAP binding, or interaction rules may require a new version and compatibility testing.

Do not infer that keeping the same `targetNamespace` means two documents are always compatible: a namespace can be reused even when the schema changes. Inspect actual contract contents, versioning policies, and real messages.

## 6. Publishing WSDL with Spring Web Services

Spring-WS supports both **pre-written (static) WSDL** and **WSDL generated from XSD (dynamic)**. This is a choice of how metadata is served; the SOAP endpoint must still be implemented and listening at the published URL.

### 6.1. Publishing a Pre-Written WSDL

When you need exact control over message, operation, binding, and port names and imports, publish a static WSDL with `SimpleWsdl11Definition`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@EnableWs
@Configuration
public class OrdersWsdlConfiguration {

    @Bean(name = "orders")
    public SimpleWsdl11Definition ordersWsdl() {
        return new SimpleWsdl11Definition(
                new ClassPathResource("wsdl/orders.wsdl"));
    }
}
```

With `MessageDispatcherServlet` mapped under `/ws/*`, a WSDL bean named `orders` is typically published at a URL like `/ws/orders.wsdl`. That is the **metadata URL**. The SOAP address inside `soap:address` may be `/ws`, `/ws/orders`, or another URL depending on servlet, router, and deployment configuration.

If the WSDL contains `wsdl:import location="orders-contract.wsdl"` as in section 3, the imported document **must be served at an actual URL** that clients can resolve; merely registering `SimpleWsdl11Definition` for the main file does not ensure the imported file is automatically published. You can serve imported resources via an appropriate document-serving route or publish a consolidated WSDL if tooling and workflows require it. Avoid publishing WSDLs with internal import paths such as `file:/...`.

### 6.2. Generating WSDL from XSD

Spring-WS offers `DefaultWsdl11Definition` to generate WSDL 1.1 from a schema and naming conventions. Suppose an XSD defines global elements `SubmitOrderRequest` and `SubmitOrderResponse` in namespace `https://example.org/orders/v1`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;

@EnableWs
@Configuration
public class OrdersGeneratedWsdlConfiguration {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition wsdl =
                new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPortType");
        wsdl.setTargetNamespace("https://example.org/orders/v1");
        wsdl.setLocationUri("/ws");
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
```

This example is a **separate alternative** to the static WSDL in section 6.1; do not declare both beans with the same name `orders` simultaneously. When using dynamic generation, Spring-WS relies on request/response suffix conventions (typically `Request` and `Response`) to build operations. Therefore, do not assume the generated WSDL has the exact same binding, message, and namespace names as the hand-written contract example in sections 2–3.

`setLocationUri("/ws")` defines the endpoint path in the generated WSDL; it must match actual servlet/proxy mappings. This value **does not create a servlet or API Gateway route by itself**. If the WSDL advertises a different path than the URL receiving POSTs, clients may send requests to the wrong destination even with a valid schema.

### 6.3. Mapping `MessageDispatcherServlet` and Transforming Published Addresses

In a Spring Boot application using Spring-WS, you can register the servlet:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Bean
public ServletRegistrationBean<MessageDispatcherServlet>
        messageDispatcherServlet(ApplicationContext context) {
    MessageDispatcherServlet servlet = new MessageDispatcherServlet();
    servlet.setApplicationContext(context);
    servlet.setTransformWsdlLocations(true);
    return new ServletRegistrationBean<>(servlet, "/ws/*");
}
```

This snippet is partial configuration and should sit inside a `@Configuration` class alongside related beans. `setTransformWsdlLocations(true)` instructs the servlet to rewrite SOAP addresses in the returned WSDL based on the request URL. Depending on how the application is placed behind a reverse proxy, results may depend on hostname, scheme, and forwarded info received by Spring. **Do not enable this flag and assume the published URL is automatically right from the Internet.** Download the WSDL via the exact public URL and inspect the actual `soap:address`.

When you need to **preserve a static, signed-off, or fixed-allocation WSDL verbatim**, decide explicitly whether runtime address transformation should be allowed; publish controlled content if required by contract. Prevent the system from accidentally advertising internal hostnames or `http` scheme when external clients require `https`.

### 6.4. Spring-WS Endpoint Routing Still Relies on Payload

An endpoint example:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS =
            "https://schemas.example.org/orders/model/v1";

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {
        SubmitOrderResponse result = new SubmitOrderResponse();
        result.setOrderId(request.getOrderId());
        result.setAccepted(true);
        return result;
    }
}
```

`SubmitOrderRequest` and `SubmitOrderResponse` are illustrative JAXB types generated or mapped from the corresponding XSD; an appropriate marshaller/unmarshaller must be configured. `@PayloadRoot` routes by **payload QName**, namely the XSD namespace and local name of the root element in the SOAP Body. That value **does not need to be the endpoint hostname** and is not taken directly from `soap:address`.

Moving from `https://staging-api.example.org/soap/orders` to `https://api.example.org/soap/orders` does not require editing `@PayloadRoot` while the XML QName and operation stay the same. Conversely, changing the XSD namespace from `/model/v1` to `/model/v2` may require updating JAXB and mappings, even if the SOAP URL does not change.

## 7. Spring-WS Client: Configuring Endpoint Separately from Business Code

A contract-first client typically keeps JAXB classes and data marshalling intact while receiving the URL from deployment configuration:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersClient {
    private final WebServiceTemplate template;
    private final String endpointUri;

    public OrdersClient(WebServiceTemplate template, String endpointUri) {
        this.template = template;
        this.endpointUri = endpointUri;
    }

    public SubmitOrderResponse submit(SubmitOrderRequest request) {
        return (SubmitOrderResponse) template.marshalSendAndReceive(
            endpointUri,
            request,
            new SoapActionCallback(
                "https://schemas.example.org/orders/SubmitOrder"));
    }
}
```

`WebServiceTemplate` must be configured with a JAXB marshaller/unmarshaller compatible with the XSD. `endpointUri` can be injected from environment config or service discovery (if the application uses one). Do not hardcode the staging hostname in Java code and recompile just to promote to production.

Environment-based configuration example:

```yaml
# application-staging.yml
orders:
  soap:
    endpoint: "https://staging-api.example.org/soap/orders"
```

```yaml
# application-prod.yml
orders:
  soap:
    endpoint: "https://api.example.org/soap/orders"
```

These two YAML snippets only illustrate **configuration values**; the application must bind the property to the `OrdersClient` bean itself (such as with `@ConfigurationProperties` or `@Value`). The key `orders.soap.endpoint` itself is not a built-in Spring-WS property.

In the sample code, `SoapActionCallback` sets SOAPAction for SOAP 1.1 per the WSDL in section 3. **SOAPAction is not the endpoint URL** and does not replace pointing the request at the right address. Some systems require an exact action match, while others route by Body QName; adhere to the binding and concrete deployment policy.

## 8. Risks When Publishing WSDL Behind Proxies and Gateways

Common topology example:

```mermaid
flowchart LR
    A["External SOAP client on Internet"] --> B["https://api.example.org"]
    B --> C["Reverse proxy / API Gateway"]
    C --> D["Internal Spring-WS: http://orders-svc:8080/ws"]
    E["Public WSDL"] --> A
    E --> F["soap:address must point to public endpoint"]
```

The internal application might only know `http://orders-svc:8080/ws`. If the WSDL publishes that raw address externally, clients may be unable to resolve hostname `orders-svc` or may use the wrong HTTP protocol. Consider:

1. **Public scheme, hostname, and path:** `soap:address` must be the URL actually reachable by external clients and forwarded by the gateway to the application.
2. **Forwarded headers:** When using WSDL URL transformation, configure the gateway/framework to process forwarded info from **trusted proxies**. Never blindly trust client-supplied hostname headers to build published URLs.
3. **TLS and certificates:** The `https` address must match the server certificate, SNI/hostname, and client trust chain. Changing hostnames may require new certificates or trust configuration even when XSD and binding stay identical.
4. **Import paths:** Any WSDL/XSD imports/includes must be reachable from public URLs, not pointing to internal machine addresses or local file paths.
5. **Metadata access permissions:** Some systems allow public WSDL downloads while others require authentication. Clients and codegen tools must have appropriate permissions to fetch imported documents as well.
6. **Caching and versions:** Gateways/CDNs may cache an older WSDL containing an outdated `soap:address`. Check cache policies and invalidation when switching addresses.
7. **Consistency:** The published WSDL must accurately describe the SOAP version, headers, action, policy, and endpoint actually served at runtime.

Beyond HTTPS, a system may require **WS-Security** such as digital signatures, XML encryption, tokens, or certificates. Those requirements may be documented in accompanying policy files or integration agreements; `soap:address` **does not capture** WS-Security rules. Switching URLs does not automatically migrate keys, certificates, truststores, keystores, or authentication policies.

A message that conforms to WSDL/XSD can still be rejected due to an untrusted certificate or invalid signature. Conversely, verifying a signature does not prove the client is calling the right endpoint or the right contract version.

## 9. Is Changing the Address a Contract Change?

From the WSDL model perspective, network addresses are separated from interfaces and bindings. However, real-world impact also depends on client implementation and operational conditions.

| Change | Expected Impact | Required Actions |
| --- | --- | --- |
| Change `soap:address` hostname, keep SOAP binding and XSD | No abstract interface change; may affect client connectivity | Update endpoint config, DNS/gateway, TLS, and connectivity |
| Change SOAP endpoint path | Does not necessarily change `portType`; client URL must update | Verify servlet/proxy mapping and published WSDL |
| Switch HTTP to HTTPS, keep SOAP over HTTP | Operations/schema may stay the same; connection security changes | Verify certificates, trust, and transport policies |
| Switch SOAP 1.1 to SOAP 1.2 | Changes binding/wire protocol | Reconfigure client, content type/action, and test |
| Switch `document/literal` to `rpc/literal` | Changes wire representation of request/response | Design and test binding, JAXB/tooling |
| Rename `wsdl:operation` or request QName | Can break existing clients/endpoints | Version contract, regenerate clients, run contract tests |
| Add a required field to XSD | Changes data constraints | Assess compatibility and update consumers |
| Add a new `wsdl:port` with same binding | Publishes an additional address option | Define client port selection/failover policy |
| Point WSDL import to unreachable URL | Clients cannot resolve the contract | Fix paths, access permissions, and public URLs |

The three-layer model helps scope changes: **changing a URL does not require editing XSD**, yet deployment and connection flow verification are still mandatory. Do not declare a change "safe" merely because `portType` stays untouched.

## 10. Workflow for Reading a Partner's WSDL

When onboarding an unfamiliar WSDL, follow this order:

1. **Locate `wsdl:service` and `wsdl:port`:** record the port name and actual `soap:address location`.
2. **Trace `port binding=...` back to `wsdl:binding`:** identify SOAP 1.1/1.2, transport, style, use, and operation actions.
3. **Trace `binding type=...` to `wsdl:portType`:** list operations, inputs, outputs, and faults.
4. **Read `wsdl:message`:** find which XSD element/type each `wsdl:part` references.
5. **Read `wsdl:types` and XSD imports/includes:** determine payload QNames, ordering, cardinalities, and namespaces.
6. **Distinguish metadata URL from runtime URL:** identify WSDL GET URL, SOAP HTTP POST URL, and access permissions for each.
7. **Check proxy/TLS/WS-Security:** verify reachable address from the client environment, certificates, and required headers/policies.
8. **Send a test SOAP request from a real environment:** compare wire format, SOAP Faults, and logs on both sides; do not rely solely on WSDL download success.

**Diagnostic example:** A client downloads `https://api.example.org/soap/orders.wsdl` but calls fail because the WSDL contains `soap:address location="http://orders-svc:8080/ws"`. The issue lies in **address publication and proxy setup**, not necessarily in `wsdl:portType` or the schema. Fix the address publication mechanism or client endpoint override, and still verify the URL actually routes to the Spring-WS handler.

## 11. Test Matrix When Separating Contract from Deployment

| Test Case | Verification Goal |
| --- | --- |
| Fetch WSDL from public URL | HTTP succeeds; WSDL document is valid and the right version |
| Fetch `wsdl:import` / `xs:import` / `xs:include` | All supporting documents resolve from the client environment |
| Inspect `soap:address location` | Matches public SOAP URL, exposes no internal hostnames |
| Generate SOAP client from WSDL on external machine | Tooling resolves and generates code from the entire contract |
| Send valid request to `soap:address` | Endpoint actually receives and processes SOAP 1.1/document-literal |
| Send request with wrong QName or XSD order | Schema validation or error handling responds appropriately with configured SOAP Fault |
| Switch staging → production via URL config | No JAXB request/response changes needed when contract is unchanged |
| Check response and SOAP Fault | Client reads payload and Fault in the right SOAP version |
| Check SOAPAction and related headers | Gateway and server accept/route operation properly |
| Test HTTPS and different hostnames | Certificates/trust chains and proxy forwarding are valid |
| Check WS-Security (if applicable) | Signatures, keys, certificates, and policies still align |
| Check multiple ports in a service | Client chooses right port; clear retry/failover strategy if needed |
| Compare staging/prod metadata | XSD and abstract interface match version; endpoint differences are controlled |
| Test WSDL after deploy/restart | No bad addresses emitted due to hostname, scheme, proxy, or cache |

In Spring-WS, you can use `MockWebServiceClient` to test endpoints, `MockWebServiceServer` to test how `WebServiceTemplate` sends XML, and contract tests to validate XSD/WSDL. These mock tests are very useful for message structure, but they **do not replace** end-to-end testing of public URLs, TLS, gateways, and imported documents after deployment.

## 12. Self-Check Exercises

### Exercise 1: Identifying Abstract Parts and Address

Given:

```xml
<wsdl:portType name="CustomerPortType">...</wsdl:portType>
<wsdl:binding name="CustomerSoapBinding"
              type="tns:CustomerPortType">...</wsdl:binding>
<wsdl:service name="CustomerService">
    <wsdl:port name="CustomerPort"
               binding="tns:CustomerSoapBinding">
        <soap:address location="https://api.example.org/soap/customers"/>
    </wsdl:port>
</wsdl:service>
```

*Assume* namespace prefixes are already declared on `wsdl:definitions`.

**Question:** If you only move the endpoint to `https://new-api.example.org/soap/customers` while supporting the same binding/messages, do you need to modify `CustomerPortType`?

**Answer:** No. Update `soap:address location` and related connection configuration. Ensure the new endpoint implements the same contract and clients use the new address.

### Exercise 2: Why Does WSDL Download Succeed While Sending SOAP Fails?

The WSDL is downloaded from a public domain, yet `soap:address` points to `http://order-service:8080/ws` on an internal network. Can an external client call it?

**Answer:** Normally no, if the internal name cannot be resolved or there is no network route. You must publish the public SOAP URL and configure the gateway/proxy or override the endpoint on the client per the agreed architecture.

### Exercise 3: Can You Pick a Different Port While Reusing the Same JAXB Classes?

A WSDL has two ports sharing a document/literal binding with different addresses. Must you regenerate JAXB classes for each port?

**Answer:** Not just because the address differs, if schema and binding are identical. Still, you must choose the right port/URL and handle permissions, TLS, and retries for each endpoint.

### Exercise 4: How Do `portType` and `port` Differ?

**Answer:** `portType` describes a set of abstract operations. `port` is a concrete access point in a service, referencing a binding and containing address info such as `soap:address`.

### Exercise 5: Is Changing SOAP Version Just Changing `soap:address`?

**Answer:** No. SOAP 1.1 and SOAP 1.2 differ in envelope namespaces, bindings, media types, and action rules. Compatible bindings, clients, and servers matching the published version are required.

### Exercise 6: Why Might a Split-File WSDL Still Be Unusable?

The deployment file has `wsdl:import location="orders-contract.wsdl"`, but the corresponding URL on the server returns 404.

**Answer:** Client tools cannot resolve the imported `OrdersPortType` definition. Publish the imported document at an accessible address or repackage metadata per workflow requirements.

### Exercise 7: What Must Still Be Tested When Only Changing Hostname?

**Answer:** Public URL in the WSDL, gateway routing, reachability, TLS/certificates, authentication/authorization, imported documents, SOAPAction, and responses/Faults from the new endpoint. If WS-Security is used, also test signatures and trust configuration.

## Key Takeaways

- **`wsdl:types`, `wsdl:message`, and `wsdl:portType`** describe the abstract contract; **`wsdl:binding`** describes protocol and format; **`wsdl:service/wsdl:port/soap:address`** publishes the access point.
- **`portType` differs from `port`.** A portType does not hold URLs; a port links a binding to a deployment address.
- **The WSDL download URL differs from the SOAP request URL**, even if a system places them at similar paths. Clients must send requests to the actual endpoint.
- **Keep XSD/JAXB stable when only switching environments** via URL configuration and proper WSDL publishing. Binding/schema changes require dedicated compatibility review.
- **Spring-WS can publish static WSDL or generate WSDL from XSD.** Behind a proxy, inspect `soap:address`, imports, public scheme/host/path, and security configuration from the client's perspective.
- **Compatibility must be verified on the wire.** WSDL, SOAP XML, SOAP Faults, validation interceptors, and WS-Security must align with the live runtime.
