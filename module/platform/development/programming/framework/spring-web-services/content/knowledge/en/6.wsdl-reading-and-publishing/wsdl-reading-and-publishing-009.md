# Bean Names, WSDL URLs, and Schema Resource Paths

In **contract-first** SOAP systems built with **Spring Web Services (Spring-WS)**, XSD describes request/response data, WSDL describes how to call the service, and `MessageDispatcherServlet` handles incoming HTTP requests. A Java endpoint may run cleanly while clients still hit **404 errors when fetching the WSDL**, or the WSDL downloads yet `soap:address` points to localhost. The cause usually lies in bean names, servlet mappings, XSD resource paths, or deployment configuration.

This lesson in the **Reading and Publishing WSDL** chapter explains how Spring bean names map to `.wsdl` URLs, how schemas load from the runtime classpath, the role of `locationUri`, and how to verify contracts behind a reverse proxy. Examples connect to XSD/WSDL design, JAXB, SOAP endpoints/clients, interceptors, SOAP Faults, XML security, and WS-Security to support stable enterprise integrations.

## 1. Distinguishing Four Types of Names and Paths

Suppose an order service has the following configuration:

| Component | Illustrative Value | Role |
| --- | --- | --- |
| XSD file in source | `src/main/resources/xsd/orders.xsd` | File edited in the project. |
| Resource path at runtime | `xsd/orders.xsd` | Location on the **classpath** for Spring to read the XSD. |
| Schema bean name | `ordersSchema` | Bean of type `XsdSchema`. |
| WSDL bean name | `orders` | Bean of type `Wsdl11Definition`, determining the published document name. |
| Servlet mapping | `/ws/*` | HTTP requests routed into `MessageDispatcherServlet`. |
| Local WSDL URL | `http://localhost:8080/ws/orders.wsdl` | Client **GET**s this to fetch the contract. |
| Local SOAP endpoint | `http://localhost:8080/ws` | Client **POST**s the SOAP Envelope here. |
| Payload QName | `{urn:example:orders:v1}CreateOrderRequest` | Element name used by Spring-WS to locate the matching handler. |

These values do not have to match one another. The WSDL bean name is not the operation name; the XSD filename does not determine the WSDL URL; the XML namespace URI is neither a file path nor a web address.

~~~mermaid
flowchart TD
    A["src/main/resources/xsd/orders.xsd"] --> B["ClassPathResource: xsd/orders.xsd"]
    B --> C["XsdSchema bean: ordersSchema"]
    C --> D["DefaultWsdl11Definition bean: orders"]
    D --> E["MessageDispatcherServlet /ws/*"]
    E --> F["GET /ws/orders.wsdl"]
    E --> G["POST /ws"]
    G --> H["SOAP Body: CreateOrderRequest"]
~~~

HTTP `GET /ws/orders.wsdl` fetches the service description; it does not invoke the business endpoint. HTTP `POST /ws` carries the SOAP Envelope and can produce a response or SOAP Fault. When using HTTPS, external URLs must reflect the exact TLS, host, and path exposed by the proxy.

## 2. Designing the XSD Before Publishing the WSDL

The example file `src/main/resources/xsd/orders.xsd` is a self-contained XSD 1.0 schema with two request/response global elements:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

  <xs:element name="CreateOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="clientOrderId" type="xs:string"/>
        <xs:element name="amount" type="xs:decimal"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CreateOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

The two global elements ending with `Request` and `Response` let Spring-WS's default WSDL generator identify the message pair for an operation named `CreateOrder`. When switching to other suffixes like `Input`/`Output`, revisit `DefaultWsdl11Definition`'s recognition settings; the schema may be valid yet the generated WSDL will lack the expected operation.

`targetNamespace` attaches a logical identifier to XML elements/types; it does not decide which folder the XSD file sits in. `elementFormDefault="qualified"` requires locally declared child elements in the example to use the business namespace when appearing in XML instances.

## 3. Configuring Spring Boot and Spring-WS to Publish WSDL

A Spring Boot configuration combining `MessageDispatcherServlet` and `DefaultWsdl11Definition` can be written as:

~~~java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class SoapWebServiceConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
    messageDispatcherServlet(ApplicationContext applicationContext) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean(name = "ordersSchema")
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition definition =
                new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setLocationUri("/ws");
        definition.setTargetNamespace("urn:example:orders:v1");
        definition.setSchema(ordersSchema);
        return definition;
    }
}
~~~

The example assumes the application already has compatible Spring Boot/Spring-WS dependencies, the XSD file is on the runtime classpath, and the context path is empty. This is WSDL publication configuration only and does not yet include endpoints, schema validation, JAXB marshallers, TLS, or WS-Security.

### 3.1. Why Does the Bean Name Create the `orders.wsdl` URL?

~~~java
@Bean(name = "orders")
public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
    // ...
}
~~~

Within the servlet handling `/ws/*` URLs, Spring-WS uses the `WsdlDefinition` bean name to publish the document as `orders.wsdl`. With a server running on port 8080 at root context:

~~~text
WsdlDefinition bean: orders
mapping:             /ws/*
GET URL:             http://localhost:8080/ws/orders.wsdl
~~~

The Java method name `ordersWsdl` **does not determine the URL name** here because `@Bean(name = "orders")` explicitly specifies the bean name. Conversely, with `@Bean` without `name`, the bean is typically named after the method, e.g., `ordersWsdl`, resulting in `/ws/ordersWsdl.wsdl`.

| Bean Definition | Bean Name | URL Under `/ws/*` Mapping |
| --- | --- | --- |
| `@Bean(name="orders")` on `ordersWsdl(...)` | `orders` | `/ws/orders.wsdl` |
| `@Bean` on `ordersWsdl(...)` | `ordersWsdl` | `/ws/ordersWsdl.wsdl` |
| `@Bean(name="billing")` on any method | `billing` | `/ws/billing.wsdl` |

The bean name must also be visible to `MessageDispatcherServlet` in the `ApplicationContext` it inspects. If the bean is excluded by a profile or conditional check, or the servlet runs in a different context, the expected URL may still return 404.

### 3.2. Schema Bean and WSDL Bean Have Different Responsibilities

~~~java
@Bean(name = "ordersSchema")
public XsdSchema ordersSchema() {
    return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd"));
}
~~~

The `ordersSchema` bean supplies the schema to the WSDL generator via `definition.setSchema(ordersSchema)`. The schema bean name **does not** cause the WSDL to become `ordersSchema.wsdl`. The published WSDL name still depends on `@Bean(name="orders")`.

With `MessageDispatcherServlet` and properly detected `XsdSchema` beans, Spring-WS can publish the schema under the bean name with a `.xsd` extension, such as `/ws/ordersSchema.xsd`. This is an **HTTP URL publishing the schema**, completely different from `ClassPathResource("xsd/orders.xsd")`. Do not assume a URL like `/ws/xsd/orders.xsd` just because the resource resides in an `xsd` folder.

Verify schema URLs via HTTP and actual references inside the WSDL, especially if the schema uses `xs:include` or `xs:import`.

### 3.3. `setPortTypeName` and `setTargetNamespace` Do Not Change the WSDL Download URL

~~~java
definition.setPortTypeName("OrdersPort");
definition.setTargetNamespace("urn:example:orders:v1");
~~~

`OrdersPort` is the abstract port name (WSDL `portType`); `urn:example:orders:v1` is the target namespace of the WSDL contract. They describe the service and QNames in the contract, while the document URL in the example remains `/ws/orders.wsdl`.

To route SOAP requests, Spring-WS can use `@PayloadRoot(namespace = "urn:example:orders:v1", localPart = "CreateOrderRequest")` on the endpoint. This annotation relies on the payload QName in the SOAP Body, not the WSDL bean name or XSD filename.

## 4. `ClassPathResource` Differs from File Paths and HTTP URLs

In the project structure:

~~~text
project/
└── src/
    └── main/
        ├── java/
        │   └── .../SoapWebServiceConfig.java
        └── resources/
            └── xsd/
                └── orders.xsd
~~~

The path `new ClassPathResource("xsd/orders.xsd")` resolves from the **runtime classpath root**. During builds, `src/main/resources` is typically placed into `target/classes`, `build/resources/main`, or packaged inside an executable JAR under `BOOT-INF/classes`. Consequently, reading `new File("src/main/resources/xsd/orders.xsd")` usually fails in deployed environments.

| Value | Meaning | When Used |
| --- | --- | --- |
| `src/main/resources/xsd/orders.xsd` | Source project path | Editing files in an IDE. |
| `xsd/orders.xsd` | Path from runtime classpath | `ClassPathResource` reading XSD inside a JAR. |
| `ordersSchema` | `XsdSchema` bean name | Bean registration; may also be the schema publication name. |
| `/ws/ordersSchema.xsd` | HTTP URL of schema bean if exposed by servlet | Clients fetching schema via the corresponding publication mechanism. |
| `/ws/orders.wsdl` | WSDL publication URL by bean name | Clients GETting WSDL. |
| `/ws` | SOAP endpoint per example's `locationUri` | Clients POSTing SOAP Envelopes. |

When encountering `FileNotFoundException` or schema bean startup failures, verify the file was actually packaged, folder names, letter casing, and the `ClassPathResource` path. On Linux environments, `Orders.xsd` and `orders.xsd` are distinct names. If the source file sits at `src/main/resources/schemas/orders.xsd`, use `new ClassPathResource("schemas/orders.xsd")`.

Do not call `getFile()` on a `ClassPathResource` when the resource may live inside a JAR: it does not necessarily exist as a separate physical file on the filesystem.

## 5. WSDL URL Formed from Host, Context Path, Servlet Mapping, and Bean Name

In a local Spring Boot environment, the URL breaks down as:

~~~text
http://localhost:8080/ws/orders.wsdl
|____ scheme, host, port ___| |_____ path _____|
                              /ws/ + orders + .wsdl
~~~

The typical recognition formula is:

~~~text
scheme://host:port
  + application context path (if any)
  + path handled by servlet mapping
  + WsdlDefinition bean name + ".wsdl"
~~~

For example, if the app is configured with context path `/integration`, servlet mapping `/ws/*`, and bean name `orders`, the external URL (without proxy rewriting) is usually `http://localhost:8080/integration/ws/orders.wsdl`. Changing the bean name to `billing` changes the corresponding URL to `billing.wsdl`.

| Configuration | Expected WSDL URL |
| --- | --- |
| Port 8080, root context, bean `orders` | `http://localhost:8080/ws/orders.wsdl` |
| Port 9090, root context, bean `orders` | `http://localhost:9090/ws/orders.wsdl` |
| Context path `/integration` | `http://localhost:8080/integration/ws/orders.wsdl` |
| Servlet mapping `/soap/*` | `http://localhost:8080/soap/orders.wsdl` |
| WSDL bean named `billing` | `http://localhost:8080/ws/billing.wsdl` |
| Public reverse proxy with path rewrite | URL per proxy config, e.g., `https://partner.example.test/api/soap/orders.wsdl` |

These URLs are merely outcomes of **configuration assumptions**, not guaranteed live addresses. When deployed behind a reverse proxy, ingress, or API gateway, the public URL can differ significantly from the internal URL seen by the application.

### 5.1. WSDL Download Address Differs from SOAP Invocation Address

In code:

~~~java
definition.setLocationUri("/ws");
~~~

`locationUri` sets the service address used for `soap:address` inside `wsdl:service/wsdl:port` of the generated WSDL; it **does not name the WSDL download URL**.

Two HTTP requests to the same service in the example:

~~~http
GET /ws/orders.wsdl HTTP/1.1
Host: localhost:8080
~~~

~~~http
POST /ws HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/CreateOrder"
~~~

GET downloads the contract, while POST sends the SOAP Envelope. The POST snippet shows only **HTTP header excerpts**, omitting the body and `Content-Length`/framing. `SOAPAction` is shown as an illustrative value; the exact action must be taken from the system's WSDL binding, since the WSDL generator does not necessarily produce the action shown in the example.

Not every Spring-WS app POSTs to `/ws`. Another service might use `setLocationUri("/ws/orders")` or a custom path; clients must follow the published `soap:address` and actual routing config.

### 5.2. When Is `setTransformWsdlLocations(true)` Used?

In `MessageDispatcherServlet`:

~~~java
servlet.setTransformWsdlLocations(true);
~~~

This option allows Spring-WS to rewrite the service address in the returned WSDL according to the HTTP request context. It is useful if the WSDL is accessed via multiple hostnames/ports. However, **there is no guarantee** this option automatically knows how an API gateway rewrites paths, hosts, or schemes if the proxy does not forward complete metadata.

For example, partners access:

~~~text
https://partner.example.test/api/soap/orders.wsdl
~~~

Yet the app behind the proxy receives the internal request at:

~~~text
http://localhost:8080/ws/orders.wsdl
~~~

If the returned WSDL contains:

~~~xml
<soap:address location="http://localhost:8080/ws"/>
~~~

external clients can download the WSDL yet fail to call the SOAP operation. The actual publication target is usually a usable public address, such as:

~~~xml
<soap:address location="https://partner.example.test/api/soap"/>
~~~

To achieve this, inspect **both** `locationUri`, proxy routing/rewrite rules, forwarded headers, and the forwarded-header handling mechanism of your Spring Boot/Spring Framework version. Only trust `Forwarded` or `X-Forwarded-*` headers from trusted reverse proxies; clients must never be allowed to dictate host/scheme in the WSDL by spoofing headers.

After adjusting the proxy, test the WSDL via GET **from an external network** and inspect `soap:address` directly. A 200 response on localhost does not prove the externally published SOAP address is accurate.

## 6. Reading Published WSDL: Which Parts Are Driven by Configuration?

After GETting `orders.wsdl`, a standard WSDL 1.1 contains these sections:

~~~text
wsdl:definitions
├── wsdl:types        — XSD types / schema reference
├── wsdl:message      — input/output messages
├── wsdl:portType     — abstract operations
├── wsdl:binding      — protocol, style/use, SOAPAction
└── wsdl:service
    └── wsdl:port
        └── soap:address — URL for sending SOAP requests
~~~

An excerpt illustrating only the service structure (not a complete WSDL because `types/message/portType/binding` are omitted):

~~~xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1">
  <!-- types, message, portType, binding... -->
  <wsdl:service name="OrdersService">
    <wsdl:port name="OrdersPort"
               binding="tns:OrdersPortBinding">
      <soap:address location="http://localhost:8080/ws"/>
    </wsdl:port>
  </wsdl:service>
</wsdl:definitions>
~~~

| Component | Check | Configuration Link |
| --- | --- | --- |
| `wsdl:types` | Are needed schemas present, are there imports/includes? | `XsdSchema` bean and `setSchema`. |
| `wsdl:message` | Which elements do request/response reference? | Global elements in XSD. |
| `wsdl:portType` | Is operation `CreateOrder` present? | Request/response suffixes, `setPortTypeName`. |
| `wsdl:binding` | SOAP 1.1/1.2, `document/literal`, action? | WSDL generator config or static contract. |
| `wsdl:service`/`soap:address` | Which URL must clients POST to? | `setLocationUri`, transform, and proxy. |

Do not confuse `soap:address` with the URL you just used to GET the WSDL. `wsdl:service` specifies the service call address, while the bean name routes the HTTP GET for the contract. If `wsdl:types` has the schema yet the request QName differs from `@PayloadRoot` on the Spring-WS endpoint, requests can miss the handler even though the WSDL published cleanly.

### 6.1. Operation Name Is Independent of Bean Name

Example:

~~~text
WSDL Bean                    orders
WSDL URL                     /ws/orders.wsdl
WSDL port type               OrdersPort
Operation                    CreateOrder
Global request element       CreateOrderRequest
Global response element      CreateOrderResponse
SOAP POST path               /ws
~~~

Renaming bean `orders` to `purchase` changes the URL to `purchase.wsdl`, yet **does not automatically rename** operation `CreateOrder`. Changing `setPortTypeName("OrdersPort")` likewise does not alter the bean name or WSDL download URL. Changing request/response global elements affects dynamically generated messages/operations and endpoint QNames, requiring full contract testing.

## 7. `xs:include`, `xs:import` Paths and Client Schema Fetching

With the simple XSD in section 2, the schema may be embedded into the WSDL by the generator without requiring clients to fetch extra files. In enterprise projects, schemas often have multiple dependencies:

~~~text
src/main/resources/xsd/
├── orders.xsd
├── common-types.xsd
└── audit.xsd
~~~

For example, `orders.xsd` contains:

~~~xml
<xs:include schemaLocation="common-types.xsd"/>
~~~

`xs:include` is used for schemas with compatible namespaces, typically the same `targetNamespace` or an included schema with no `targetNamespace` per XSD rules. For different namespaces, use `xs:import` with matching `namespace` and `schemaLocation`.

There are **two path-resolution phases**:

1. **On the server at startup/WSDL generation:** parsers and schema loaders must find `common-types.xsd` from configured classpath/URI resources. Multi-schema layouts may require a schema collection and appropriate resource resolver.
2. **On the client when fetching WSDL/XSD:** every URL still referenced by published documents must be reachable from the client's environment. The server's `classpath:xsd/common-types.xsd` resource is not a public HTTP URL.

For example, if a client downloads the schema from:

~~~text
https://partner.example.test/api/soap/ordersSchema.xsd
~~~

and the published schema contains `schemaLocation="common-types.xsd"`, the client will typically try:

~~~text
https://partner.example.test/api/soap/common-types.xsd
~~~

If this URL returns 404, the distributed contract is incompletely published. Do not assume files sitting side by side under `src/main/resources/xsd` automatically get side-by-side URLs on the web.

**When using a static WSDL**, `wsdl:import` and `xs:import` references must be verified the same way. With dynamic WSDL, depending on the schema provider and inlining/collection config, the WSDL may inline schemas or keep external references. Always inspect the **actual XML WSDL returned**, rather than relying on assumptions.

### 7.1. Distinguishing Disk Paths from Relative Paths in XML

| Path | Resolved By | Reference Base |
| --- | --- | --- |
| `xsd/orders.xsd` in `ClassPathResource` | Java class loader/resource abstraction | Server runtime classpath. |
| `common-types.xsd` in `xs:include` | XML Schema resolver/parser | Base URI of the schema being processed. |
| `https://.../common-types.xsd` in public WSDL | SOAP client/HTTP client | Network, public URL, TLS, auth. |
| `/ws/ordersSchema.xsd` | `MessageDispatcherServlet` or resource handler | Servlet mapping and published bean/resource. |

If a schema fails to load, determine whether the error occurred at **server startup** or **client fetch**. The same "schema not found" message may require two different fixes.

## 8. Dynamic WSDL Generation or Static WSDL Publication?

### 8.1. `DefaultWsdl11Definition`: Generating WSDL from Schema and Configuration

The configuration in section 3 uses:

~~~java
@Bean(name = "orders")
public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
    DefaultWsdl11Definition definition =
            new DefaultWsdl11Definition();
    definition.setPortTypeName("OrdersPort");
    definition.setLocationUri("/ws");
    definition.setTargetNamespace("urn:example:orders:v1");
    definition.setSchema(ordersSchema);
    return definition;
}
~~~

This fits when the schema and global element naming conventions suffice to derive operations. Keep in mind that changing request/response elements, suffixes, or data types can alter the published WSDL. Specific SOAPAction values, complex bindings, WS-Policy, or multi-schema setups may require extra configuration or a static WSDL.

### 8.2. `SimpleWsdl11Definition`: Exposing an Agreed WSDL File

A project can store a complete WSDL 1.1 at:

~~~text
src/main/resources/wsdl/orders.wsdl
~~~

Then replace the `DefaultWsdl11Definition` bean with `SimpleWsdl11Definition`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@Bean(name = "orders")
public SimpleWsdl11Definition ordersWsdl() {
    return new SimpleWsdl11Definition(
            new ClassPathResource("wsdl/orders.wsdl"));
}
~~~

This is an **alternative option**—do not declare both beans named `orders` simultaneously. If the servlet mapping remains `/ws/*`, the WSDL URL remains `/ws/orders.wsdl`. A static WSDL file must fully declare `types/message/portType/binding/service`, SOAP address, namespaces, and schema references; do not assume the framework fills in missing sections automatically.

| Characteristic | Dynamic WSDL | Static WSDL |
| --- | --- | --- |
| WSDL source | XSD and generator configuration | Complete `.wsdl` file. |
| Published URL | `WsdlDefinition` bean name | `WsdlDefinition` bean name |
| Changing operations | Can arise from changing global elements/suffixes | Intentional edits to WSDL. |
| Contracts with complex imports/policies | May need extra handling | Direct control over every reference. |
| Primary risk | XSD edits unexpectedly alter WSDL | Static WSDL drifts from XSD or implementation. |

For contracts issued to multiple partners, prioritize **stability of the published document** and compatibility testing. Renaming a bean—even without changing Java endpoint code—can break the path partners use to fetch the contract.

## 9. HTTP Verification: WSDL GET Then SOAP POST

While the sample app runs at `localhost:8080`, using PowerShell/Windows:

~~~powershell
curl.exe --include "http://localhost:8080/ws/orders.wsdl"
~~~

Inspect the output in order: HTTP status, `Content-Type`, root element `wsdl:definitions`, `wsdl:types`, messages/operations/binding, and `soap:address`. An HTTP 200 response returning HTML from a login page or gateway is not a valid WSDL. Check the published schema if the servlet recognizes the `ordersSchema` bean:

~~~powershell
curl.exe --include "http://localhost:8080/ws/ordersSchema.xsd"
~~~

To save the document locally for validation with a WSDL validator or client generator:

~~~powershell
curl.exe --fail --location --output orders.wsdl "http://localhost:8080/ws/orders.wsdl"
~~~

The filename in `--output` is local to the tester's machine and does not affect the Spring bean name or server URL. If `xs:include`, `xs:import`, or `wsdl:import` are present, continue fetching all dependencies from the **client's environment**, especially through the public proxy.

### 9.1. Sending a SOAP Request to the Endpoint

Create a UTF-8 file `request.xml` containing a SOAP 1.1 Envelope:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:ord="urn:example:orders:v1">
  <soap:Header/>
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>1250000.00</ord:amount>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

Send it to the test environment's `soap:address`, e.g., on one line:

~~~powershell
curl.exe --include --request POST --header 'Content-Type: text/xml; charset=utf-8' --header 'SOAPAction: "urn:example:orders:v1/CreateOrder"' --data-binary '@request.xml' "http://localhost:8080/ws"
~~~

`SOAPAction` is an **illustrative value**; the exact action must come from the WSDL and partner requirements. `curl.exe` automatically computes HTTP body length from the file bytes. A successful WSDL GET does not prove the endpoint exists or that JAXB marshallers and interceptors work. If no matching handler exists, the server may return an error or SOAP Fault depending on configuration.

Example handler typically using `@PayloadRoot` to match the payload QName:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "CreateOrderRequest"
)
@ResponsePayload
public CreateOrderResponse createOrder(
        @RequestPayload CreateOrderRequest request) {
    // Handle business logic and build response.
}
~~~

This is an illustrative signature assuming imports, JAXB classes, and handler/marshaller configs are present. Spring-WS uses QName `{urn:example:orders:v1}CreateOrderRequest` to route; it does not use the WSDL bean name `orders` in place of the QName. With `PayloadValidatingInterceptor`, syntactically valid XML can still be rejected for violating XSD constraints.

## 10. Isolating Common Errors

| Symptom | Possible Cause | Check to Perform |
| --- | --- | --- |
| `GET /ws/orders.wsdl` → 404 | Bean name is not `orders`, wrong servlet mapping/context path, or wrong proxy route. | Inspect `@Bean(name=...)`, runtime beans, and actual URL. |
| Only `GET /ws/ordersWsdl.wsdl` returns 200 | `@Bean` lacks `name`, so bean name follows method name. | Set `@Bean(name="orders")` for a stable URL. |
| Startup fails missing `xsd/orders.xsd` | Resource missing from JAR, wrong path, or wrong casing. | Inspect classpath and packaged files. |
| WSDL lacks operation `CreateOrder` | Global elements/suffixes mismatch generator convention. | Compare `CreateOrderRequest`, `CreateOrderResponse`, and WSDL config. |
| WSDL returns 200 yet client schema import fails | `schemaLocation` or `wsdl:import` points to unserved URL. | Fetch every referenced XSD/WSDL over HTTP. |
| `GET /ws/xsd/orders.xsd` → 404 | Confusing classpath path with HTTP URL. | Inspect `XsdSchema` bean or static resource mapping. |
| Public WSDL has localhost `soap:address` | Proxy rewrite, forwarded headers, `locationUri`, or transform misconfigured. | GET WSDL via public URL and inspect SOAP address. |
| WSDL GET returns HTML or redirect | Gateway, auth, or web handler blocks request. | Check status, Content-Type, final URL, body. |
| SOAP POST → 404/405 | Wrong POST address or servlet rejects path/method. | Use `soap:address`, check mapping. |
| SOAP misses endpoint | Wrong Body QName, missing `@PayloadRoot`, or handler mapping. | Compare namespace URI + local name with XSD and annotation. |
| SOAP Fault/unmarshal error | XSD, JAXB, SOAP version, or interceptor mismatch. | Read Fault/detail and logs at the corresponding layer. |
| WS-Security/`MustUnderstand` Fault | Required header, certificate, token, timestamp, or signature wrong. | Inspect SOAP Headers and security config. |

To avoid fixing the wrong layer, separate three scenarios. **Cannot download WSDL** is a routing/bean/publication error; **downloads WSDL yet misses XSD** is a schema reference/resource URL error; **downloads full contract yet POST fails** is where you inspect SOAP QNames, JAXB, endpoints, SOAP Faults, security, and business logic.

### 10.1. When Deploying Behind a Reverse Proxy

If the public URL is `https://partner.example.test/api/soap/orders.wsdl` while the app runs at `http://localhost:8080/ws/orders.wsdl`, record simultaneously the URL sent by the client, the URL forwarded by the proxy, the host/scheme/port seen by the servlet, and the returned `soap:address`. `setTransformWsdlLocations(true)` can only work from information the request/framework receives; proxies altering path prefixes may require more explicit configuration.

A common tricky case is **WSDL downloads fine, yet clients call an internal URL**. Inspect `soap:address` and fix the configuration where the contract is published; never treat hardcoding the SOAP address on every client machine as a long-term fix.

## 11. Versioning and Security When Publishing Contracts

A client may save the WSDL URL to generate Java/.NET code or configure the SOAP address at build time. Renaming bean `orders` to `ordersV2` changes the WSDL URL even if the operation is still named `CreateOrder`. Changing `targetNamespace` or XSD structures can break data compatibility even if the URL stays unchanged.

Before releasing a new version, check old and new public WSDLs, schema imports, request/response QNames, SOAP bindings, `soap:address`, and generated clients. For non-compatible changes, consider serving versions in parallel with new names/namespaces and an announced migration plan.

Because WSDL exposes operations and service addresses, GET access to the document must align with system security policies. GET WSDL may succeed while SOAP POST is still rejected due to TLS client certificates, WS-Security UsernameToken, XML Signature, timestamps, or interceptors. Separate testing of **document download permissions**, **transport protection**, **message security**, and **XSD validity**.

When logging SOAP for error analysis, mask personal info, tokens, passwords, and private keys. Parsers handling partner XML must restrict DTDs/external entities, entity expansion, and size limits per production config; never arbitrarily enable external network fetching just to work around a broken schema import.

## 12. Practice Exercise: Predicting URLs and Diagnosing Errors

**Scenario A — Renaming a bean:** servlet mapping `/ws/*`, port 8080, empty context path; WSDL definition has `@Bean(name="sales")` on method `ordersWsdl(...)`. The WSDL GET URL is `http://localhost:8080/ws/sales.wsdl`; operation name `CreateOrder` and XSD element names do not automatically change.

**Scenario B — Wrong classpath:** actual file is at `src/main/resources/schemas/orders.xsd`, yet code uses `ClassPathResource("xsd/orders.xsd")`. Fix to `ClassPathResource("schemas/orders.xsd")` or relocate the resource; do not use `new File("src/main/resources/...")` as a workaround when running a JAR.

**Scenario C — Public WSDL uses internal address:** GET from `https://partner.example.test/api/soap/orders.wsdl` returns `soap:address location="http://localhost:8080/ws"`. Inspect `locationUri`, transform, forwarded headers, and path rewrite; only mark complete when external SOAP clients can POST to the public address.

**Scenario D — XSD import returns 404:** both `orders.xsd` and `common-types.xsd` exist on the classpath, yet clients cannot fetch `common-types.xsd` from the related URL. Check public `schemaLocation`, per-schema publication setup, and relative URLs; resources inside a JAR do not automatically create HTTP endpoints.

| Checklist | Sign of Completion |
| --- | --- |
| WSDL Bean | Right name and agreed `.wsdl` URL. |
| Servlet mapping/context path | GET reaches the right `MessageDispatcherServlet`. |
| Runtime resource | `ClassPathResource` loads XSD from classpath/JAR. |
| WSDL contract | `types/message/portType/binding/service` match XSD and SOAP protocol. |
| Schema references | Clients resolve all required imports/includes. |
| SOAP address | Right public POST address, including after proxy rewrite. |
| Endpoint/JAXB | Payload QNames, object mapping, and validation are consistent. |
| Security | GET permissions, HTTPS, client certificates/WS-Security match policy. |
| Compatibility | Existing/new clients download and use the contract per versioning policy. |

### Key Takeaways

- A `Wsdl11Definition` bean named `orders` is typically published by `MessageDispatcherServlet` as `orders.wsdl` within the servlet mapping. `@Bean(name=...)` decides the bean name even when the Java method name differs.
- `setLocationUri("/ws")` sets the SOAP POST address inside the WSDL; the WSDL download URL is determined by bean name, servlet mapping, and context path.
- `ClassPathResource("xsd/orders.xsd")` reads resources from the runtime classpath; `src/main/resources` does not automatically correspond to a public HTTP URL.
- The XSD path inside the JAR, the `XsdSchema` bean name, and the `.xsd` URL downloaded by clients are separate concepts.
- Testing WSDL publication must cover **GET public WSDL → resolve XSD → verify SOAP address → POST SOAP → read response/Fault**, especially behind proxies and with interceptors/WS-Security enabled.
