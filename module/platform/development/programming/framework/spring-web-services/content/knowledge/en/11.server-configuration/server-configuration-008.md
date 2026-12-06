# Publishing WSDL, XSD, and Configuring Location Transformation

A SOAP service may run fine at `http://localhost:8080/ws` while partner clients still fail to integrate: the WSDL URL returns `404`, an `import`ed XSD fails to download, or `soap:address` inside the WSDL points to an internal hostname instead of the API Gateway's public address. That is a **server-side contract configuration and publication** issue, distinct from whether the endpoint handles Java objects properly.

This lesson belongs to the **Server Configuration** chapter of the **SPRING_WEB_SERVICES** module. The goal is to implement **contract-first** SOAP contracts with Spring Web Services (Spring-WS): publishing stable XSD/WSDLs, mapping the right SOAP URLs, supporting JAXB and endpoints, and avoiding issues across reverse proxies, TLS, WS-Security, certificates, and enterprise environments. We focus on `MessageDispatcherServlet`, `DefaultWsdl11Definition`, `SimpleWsdl11Definition`, `XsdSchema`, and **WSDL/XSD location transformation** configuration.

Examples use Spring Boot 3, Spring Framework 6, and Jakarta-based Spring-WS with Java 17+; depending on the actual Spring Boot/WS versions, auto-configuration and dependency management may differ. `example.org` addresses are illustrative only, not real services.

## 1. Distinguishing contract download URLs from SOAP receiving URLs

A deployment typically has at least two kinds of URLs:

| URL | Common method | Function |
| --- | --- | --- |
| `/ws/orders.wsdl` | HTTP GET | Publishes WSDL metadata describing the service |
| `/ws/ordersSchema.xsd` | HTTP GET | Publishes the XML Schema for requests/responses |
| `/ws` or a configured SOAP path | HTTP POST | Receives SOAP Envelopes and processes operations |

These URLs **do not have to be identical**. Clients may fetch the WSDL from a separate repository, yet send SOAP requests to the address in `soap:address` or an explicitly configured endpoint. In WSDL 1.1, the parts relate as follows:

```mermaid
flowchart TD
    A["XSD: request/response elements"] --> B["WSDL types, message, portType"]
    B --> C["WSDL binding: SOAP style/use"]
    C --> D["WSDL service/port"]
    D --> E["soap:address: SOAP receiving URL"]
    F["HTTP GET WSDL metadata"] --> B
    G["HTTP POST SOAP Envelope"] --> E
```

**An XSD/WSDL `targetNamespace` is an XML contract identifier, not a URL that must be reachable.** For example, `https://example.org/contracts/orders/v1` can serve as a namespace without any web server hosted at that address. Conversely, `soap:address location="https://api.example.org/ws"` is a real network address clients must connect to.

When diagnosing issues, test **GET metadata**, **GET XSD imports**, and **POST SOAP** independently; one passing check does not prove the other two work.

## 2. Role of `MessageDispatcherServlet`

`MessageDispatcherServlet` is the Spring-WS servlet that receives requests within its mapped URL space, dispatches SOAP messages to `MessageDispatcher`, and serves registered WSDL/XSD beans. Overall path:

```mermaid
flowchart LR
    H["HTTP request"] --> S["MessageDispatcherServlet"]
    S -->|GET orders.wsdl| W["WsdlDefinition bean"]
    S -->|GET ordersSchema.xsd| X["XsdSchema bean"]
    S -->|SOAP POST| D["MessageDispatcher"]
    D --> I["Interceptors + endpoint mapping"]
    I --> E["@Endpoint"]
```

A servlet mapping like `/ws/*` defines the **URL space** the servlet handles. It does not generate WSDLs, XSDs, or endpoints on its own. Those capabilities come from `WsdlDefinition`/`XsdSchema` beans and corresponding Spring-WS configuration.

Points to distinguish:

- **Servlet mapping**: determines which servlet receives a request.
- **Bean names of `WsdlDefinition` and `XsdSchema`**: typically determine published document names ending in `.wsdl` or `.xsd`.
- **`soap:address` in the WSDL**: tells clients where to send SOAP requests.
- **`@PayloadRoot`**: routes the SOAP Body to an endpoint by payload QName, not by WSDL filename.
- **HTTP reverse proxy**: can alter external host, scheme, and path, so published addresses must reflect the client's view.

## 3. Contract-first example: writing XSD as the source of truth

Suppose the system provides a `CreateOrder` operation. The XSD below declares request and response elements:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/v1"
           xmlns:tns="https://example.org/orders/v1"
           elementFormDefault="qualified">

    <xs:element name="CreateOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="customerId" type="xs:string"/>
                <xs:element name="sku" type="xs:string"/>
                <xs:element name="quantity" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="CreateOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Save the file at the illustrative path `src/main/resources/xsd/orders.xsd`. The element pair with `Request` and `Response` suffixes matches the default convention Spring-WS uses when generating WSDLs from XSDs. The contract requires `quantity` to be positive, `customerId` before `sku`, and qualified child element namespaces; these constraints **cannot be replaced merely by configuring the WSDL address**.

A client sending a SOAP 1.1 payload matching the XSD might send:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="https://example.org/orders/v1">
    <soapenv:Header/>
    <soapenv:Body>
        <o:CreateOrderRequest>
            <o:customerId>C-100</o:customerId>
            <o:sku>BOOK-01</o:sku>
            <o:quantity>2</o:quantity>
        </o:CreateOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

In Spring-WS, JAXB/Spring OXM can map `CreateOrderRequest` to a Java object. Deployment addresses do not change the QName `{https://example.org/orders/v1}CreateOrderRequest`.

## 4. Publishing a dynamic WSDL with `DefaultWsdl11Definition`

`DefaultWsdl11Definition` can **generate WSDL 1.1** from an XSD and operation/request/response naming conventions. It is helpful for quickly standing up document/literal SOAP services while keeping XSD as the primary contract source.

Centralized Spring Boot configuration example:

```java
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
public class OrdersSoapServerConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(ApplicationContext applicationContext) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(true);
        servlet.setTransformSchemaLocations(true);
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
        definition.setPortTypeName("OrdersPortType");
        definition.setTargetNamespace("https://example.org/orders/v1");
        definition.setLocationUri("/ws");
        definition.setSchema(ordersSchema);
        return definition;
    }
}
```

This snippet illustrates an application **registering `MessageDispatcherServlet` manually**. If your project's Spring Boot already auto-configures the servlet/message factory and exposes properties to adjust it, choose **one configuration strategy** to avoid conflicting servlets or beans.

For an app running on `localhost:8080` with the beans above, typical URLs are:

```text
GET  http://localhost:8080/ws/orders.wsdl
GET  http://localhost:8080/ws/ordersSchema.xsd
POST http://localhost:8080/ws
```

Meaning:

| Configuration | Expected outcome |
| --- | --- |
| `@Bean(name = "orders")` with `DefaultWsdl11Definition` | Publishes the WSDL as `orders.wsdl` under the servlet mapping |
| `@Bean(name = "ordersSchema")` with `XsdSchema` | Publishes the schema as `ordersSchema.xsd` under the servlet mapping |
| `setPortTypeName("OrdersPortType")` | Name of the abstract interface in the generated WSDL |
| `setTargetNamespace(...)` | Namespace of the generated WSDL |
| `setLocationUri("/ws")` | Sets the service address in the WSDL per deployment config |
| `setSchema(ordersSchema)` | Supplies input XSD to build the WSDL |

The generated WSDL depends on **conventions, provider classes, and Spring-WS version**. When strict control over message names, operations, `SOAPAction`, fault bindings, or policies is needed, pre-written static WSDLs are easier to govern; do not assume dynamic WSDLs can substitute for every contract with specialized requirements.

### 4.1. Do not confuse `setLocationUri` with the WSDL publication address

In the example above:

- `/ws/orders.wsdl` is the **document GET path**.
- `/ws` is the **expected SOAP POST path**, supplied to `setLocationUri`.

If you change `setLocationUri("/soap/orders")` while the servlet still maps only `/ws/*` with no route/servlet handling `/soap/orders`, the WSDL will advertise a URL with **no SOAP handler**. The document only describes the address; it does not create an HTTP route on its own.

### 4.2. XSDs may be served separately or embedded in the WSDL

`DefaultWsdl11Definition` can use the schema to build definitions in the WSDL; depending on generation/transformation settings, the WSDL document may inline the schema or reference an external schema. **Do not assume GET WSDL will always contain an `xs:import` pointing to `ordersSchema.xsd`.** Download the real WSDL and inspect the `wsdl:types` structure of the deployed version.

Declaring an `XsdSchema` bean named `ordersSchema` is how you publish a **dedicated XSD path**. That provides a URL integration tools can use when needing direct schema access.

## 5. Publishing a static WSDL with `SimpleWsdl11Definition`

For partner-approved contracts or complex bindings, store a **pre-written WSDL** in the repository:

```text
src/main/resources/
  wsdl/
    orders.wsdl
  xsd/
    orders.xsd
```

Bean example replacing `DefaultWsdl11Definition`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@Bean(name = "orders")
public SimpleWsdl11Definition ordersWsdl() {
    return new SimpleWsdl11Definition(
            new ClassPathResource("wsdl/orders.wsdl"));
}
```

**This is an alternative choice**; do not declare it alongside the dynamic `orders` bean from section 4. You may keep a separate `ordersSchema` bean to serve the XSD.

In a static WSDL, the deployment address section might look like this (abbreviated, assuming namespace prefixes are declared on the full document):

```xml
<wsdl:service name="OrdersService"
              xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
              xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
              xmlns:tns="https://example.org/orders/v1">
    <wsdl:port name="OrdersPort"
               binding="tns:OrdersSoap11Binding">
        <soap:address location="http://localhost:8080/ws"/>
    </wsdl:port>
</wsdl:service>
```

The referenced `wsdl:binding` and `wsdl:portType` must have valid definitions elsewhere in the WSDL; this fragment alone is not a standalone runnable WSDL. `SimpleWsdl11Definition` serves the existing WSDL content, so operation/message/binding names and namespaces come from **this file**, not regenerated from XSD suffixes.

### 5.1. When to choose static vs. dynamic?

| Criterion | Dynamic WSDL | Static WSDL |
| --- | --- | --- |
| Structure source | XSD and Spring-WS conventions | Pre-written, version-controlled WSDL/XSD |
| Primary config | `DefaultWsdl11Definition` | `SimpleWsdl11Definition` |
| Control over message/operation/binding names | Depends on conventions and generator options | Directly defined by the WSDL |
| Locked partner contract | Must diff generator output against approved doc | Usually easier to preserve approved document verbatim |
| Environment URL changes | `setLocationUri` or transform on serve | Edit `soap:address` or transform on serve |
| Importing multiple WSDLs/XSDs/policies | Check generator limitations | Explicitly structured, but must publish all auxiliary files |

**Dynamic address transformation and "dynamically generated WSDL" are two different concepts.** A pre-written static WSDL can still have its `soap:address` updated by the servlet when served if `transformWsdlLocations` is enabled. Conversely, a WSDL generated from XSD can still contain the wrong address if proxy settings or `locationUri` are wrong.

## 6. Transforming `soap:address` with `transformWsdlLocations`

When promoting an app from local to staging to production, the same SOAP service often has multiple addresses:

| Environment | SOAP address seen by clients |
| --- | --- |
| Local | `http://localhost:8080/ws` |
| Staging | `https://staging-api.example.org/soap/ws` |
| Production | `https://api.example.org/soap/ws` |

At the XML contract level, the XSD/WSDL `portType` and binding can stay unchanged. What must update is the **deployment address**. The setting:

```java
servlet.setTransformWsdlLocations(true);
```

lets `MessageDispatcherServlet` **transform address information in the served WSDL** to reflect the incoming HTTP metadata request according to Spring-WS mechanics. Depending on version/configuration, transformation targets SOAP address `location` attributes in the WSDL; it **does not guarantee rewriting every arbitrary URL in the document**.

### 6.1. Before and after transformation example

The packaged WSDL originally contains:

```xml
<soap:address xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
              location="http://localhost:8080/ws"/>
```

The client downloads metadata via the public URL:

```text
GET https://api.example.org/soap/ws/orders.wsdl
```

If the servlet receives and accurately resolves the public scheme/host/path, the published URL can become:

```xml
<soap:address xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
              location="https://api.example.org/soap/ws"/>
```

This is the **desired result**, which must be verified via HTTP GET from outside the system. `transformWsdlLocations` is not an omnipotent discovery mechanism: if the reverse proxy hides the `/soap` public prefix or fails to forward host/scheme headers properly, the WSDL may still contain an internal address or wrong path.

### 6.2. Does enabling transform alter the business contract?

Provided the service keeps the same bindings, operations, and schemas:

- Changing `soap:address` **does not change** `targetNamespace`, payload QNames, or XSD element order.
- JAXB classes and `@PayloadRoot` typically **do not need changes** just because the hostname changed.
- Clients may **need endpoint URL updates**, especially clients that cached/hard-coded the URL at code-generation time.
- TLS, DNS, proxies, firewalls, and certificates must still be verified at the new URL.

Do not equate "the returned WSDL now shows the new URL" with "every client will automatically use that URL": many SOAP clients read a fixed endpoint from configuration or code generated from an older WSDL.

## 7. Transforming and publishing XSD paths

### 7.1. Types of schema references to distinguish

A WSDL or XSD may reference auxiliary documents:

```xml
<!-- Inside the WSDL types section, e.g., using XSD import: -->
<xs:import xmlns:xs="http://www.w3.org/2001/XMLSchema"
           namespace="https://example.org/common/v1"
           schemaLocation="common.xsd"/>
```

Or inside an XSD:

```xml
<xs:include xmlns:xs="http://www.w3.org/2001/XMLSchema"
            schemaLocation="order-types.xsd"/>
```

`xs:include` brings in schemas sharing the same target namespace (or no-namespace per chameleon rules); `xs:import` is for a different namespace. `wsdl:import` imports **WSDL documents**, distinct from these two XSD directives.

Relative path `common.xsd` is resolved by clients against the **URL of the document containing the reference**. For example, if a schema is fetched from `https://api.example.org/soap/ws/ordersSchema.xsd`, the `common.xsd` reference typically resolves to `https://api.example.org/soap/ws/common.xsd`. Therefore the server must publish the document at that corresponding address.

### 7.2. What does `transformSchemaLocations` solve?

When Spring-WS provides the corresponding configuration API, you can enable:

```java
servlet.setTransformSchemaLocations(true);
```

This setting allows the servlet to transform `schemaLocation` addresses inside served schemas according to the current request/URL within the implementation's capabilities. It is a **helper for serving schema documents**, not a rule that automatically generates missing XSDs. Depending on version and how schemas are imported, not every reference in a WSDL/XSD is rewritten as desired.

You must still ensure:

1. Every referenced XSD has a **downloadable public URL**.
2. Relative/absolute URLs resolve accurately from the client's perspective.
3. Namespaces and `schemaLocation` point to the exact schema and version.
4. Client codegen tools can fetch the entire import/include chain without internal filesystem access.

### 7.3. Example avoiding unpublished import errors

Suppose `orders.xsd` contains:

```xml
<xs:import xmlns:xs="http://www.w3.org/2001/XMLSchema"
           namespace="https://example.org/common/v1"
           schemaLocation="common.xsd"/>
```

If the servlet publishes only the `ordersSchema` bean and nothing exists at `/ws/common.xsd`, clients fetching `ordersSchema.xsd` will hit `404` on the import step. Remedies include registering and publishing the shared schema at a URL matching the reference, configuring appropriate static resource routes, or adjusting the import address to fit the architecture. **Never set `schemaLocation` to `C:\\...` or `file:/srv/...`** because those paths are meaningful only on the server and unusable for remote clients.

When imports sit inside a static WSDL, also inspect `wsdl:import location` paths. Enabling SOAP address transformation does not guarantee every WSDL and schema import is published properly.

## 8. Reverse proxies, API Gateways, and forwarded headers

Deployment topology:

```mermaid
flowchart LR
    C["SOAP client / WSDL consumer"] -->|Public HTTPS| G["API Gateway"]
    G -->|Internal HTTP| P["Reverse proxy / service routing"]
    P --> S["Spring-WS :8080/ws"]
    S --> W["orders.wsdl + XSD"]
    S --> E["@Endpoint"]
```

The application may actually listen at `http://orders-app:8080/ws`, while clients access `https://api.example.org/soap/ws`. If the WSDL advertises hostname `orders-app` or `http`, external clients may fail to connect even when GET WSDL succeeds.

### 8.1. Checking host, scheme, and prefix

Three properties commonly altered by proxies:

| Property | Internal | Public | Impact |
| --- | --- | --- | --- |
| Scheme | `http` | `https` | Wrong scheme in WSDL causes clients to downgrade to HTTP or fail TLS/policy |
| Host | `orders-app` | `api.example.org` | External clients cannot resolve internal hostnames |
| Path/prefix | `/ws` | `/soap/ws` | Clients POST to the wrong path if the WSDL lacks the prefix |

The gateway can pass public metadata via standard `Forwarded` or `X-Forwarded-*` headers, but **trust forwarded headers only from a trusted proxy**. If the application trusts arbitrary host values from external requests, WSDL metadata can be rewritten with attacker-chosen addresses (*host header poisoning*).

In Spring Boot, some environments can use:

```yaml
server:
  forward-headers-strategy: framework
```

This is an example configuration for handling forwarded headers at the framework layer, **not guaranteed to fit every topology**. Check your Spring Boot version, servlet filters/server config, which proxies are trusted, filter order, and which headers the gateway actually sends; do not enable multiple overlapping forwarded-header mechanisms without testing.

### 8.2. How to verify externally

Test against the real published URL:

```bash
curl -i https://api.example.org/soap/ws/orders.wsdl
curl -i https://api.example.org/soap/ws/ordersSchema.xsd
```

Then read the response body: `soap:address` must point to the **public SOAP endpoint**. If the WSDL still contains `http://orders-app:8080/ws`, do not edit the XSD or `@PayloadRoot`; inspect servlet transform, `locationUri`, forwarded host/proto/prefix, and proxy rewrites.

When authentication/tokens are required to download metadata, pass the appropriate headers per policy; never put real credentials into training docs or logs. Never disable TLS verification as a permanent workaround for certificate errors.

## 9. Spring-WS endpoint configuration and security boundaries

An endpoint can be routed by the QName of the SOAP payload:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS = "https://example.org/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderResponse create(
            @RequestPayload CreateOrderRequest request) {
        CreateOrderResponse response = new CreateOrderResponse();
        response.setOrderId("ORD-1001");
        response.setAccepted(true);
        return response;
    }
}
```

`CreateOrderRequest` and `CreateOrderResponse` here are JAXB classes generated/mapped from the XSD, requiring compatible marshaller/endpoint adapter configuration. This is not yet a complete application since persistence, business validation, error handling, and Servlet setup may vary.

Key boundaries:

- `@PayloadRoot` controls **SOAP payload routing**, not WSDL publication.
- `DefaultWsdl11Definition` produces **metadata**, not a working endpoint on its own.
- `PayloadValidatingInterceptor` validates **SOAP payloads** against XSD when registered; it does not expose an XSD file at a public URL.
- `SoapFaultMappingExceptionResolver` can map business exceptions to SOAP Faults; that differs from HTTP `404` errors when fetching WSDL/XSD.
- WS-Security interceptors verify/insert tokens, signatures, and encryption per config; they do not replace TLS or enforce access policies on metadata GET requests.

### 9.1. Should WSDL/XSD metadata be public?

Whether WSDL/XSD GET access is public or authenticated depends on integration requirements. If access control is applied:

1. Clients and code-generation tools must be able to fetch **both the main WSDL and all imports**.
2. Gateways and security filters must permit or authenticate metadata paths appropriately.
3. Do not assume SOAP interceptors handle metadata GET requests; WSDL/XSD GET is normally a document-serving flow bypassing business SOAP endpoints.
4. Ensure responses never leak internal hosts, admin ports, or sensitive URLs.

Distinguish **TLS / server certificates** protecting HTTPS from **WS-Security** protecting SOAP messages. A valid WSDL does not guarantee a valid certificate chain, token, XML Signature, or authorization to invoke the service.

## 10. Metadata publication options by environment

There are three common strategies:

| Strategy | Approach | Advantages | What to verify |
| --- | --- | --- | --- |
| Per-environment static WSDL | Each environment has a copy with its own `soap:address` | Address is explicitly controlled and reviewed | Avoid accidentally drifting schemas/bindings between copies |
| Single WSDL + servlet transform | Shared document, `transformWsdlLocations=true` | Automatically reflects request URL when configured right | Forwarded host/scheme/prefix, caching, proxy trust |
| Static WSDL in registry, client endpoint configured separately | Stable contract outside the server | Decouples publication from runtime | Clients don't use stale `soap:address`; clear version/URL governance |

When contract-first is strictly governed, always store **source WSDL/XSD** under source control or a contract repository. Runtime `soap:address` transformation must never alter business XSDs or `portType` without a versioning process.

### 10.1. Metadata caching and environment rollout effects

Proxies, CDNs, client generators, or IDEs may cache WSDLs/XSDs. If SOAP URLs change or a new schema is deployed while consumers hold stale copies, failures arise:

- Requests sent to a retired endpoint.
- XML requests valid under the new schema but invalid under the old schema.
- Same namespace/QName yet altered message structure.
- `soap:address` in the WSDL fetched over public URL differs from the cached WSDL.

Depending on requirements, configure appropriate cache headers, versioned paths, and invalidation procedures. Do not rely solely on `?wsdl` or random query strings to treat two contracts as different versions.

## 11. Testing WSDL/XSD publication from the consumer's perspective

### 11.1. Practical verification sequence

1. **Start the server and confirm servlet mapping.** Open `/ws/orders.wsdl` on the right port/context path and check HTTP status.
2. **Inspect WSDL contents.** Verify `wsdl:service`, `wsdl:port`, `soap:address`, binding version, `portType`, and operations.
3. **Fetch XSDs directly.** Verify `/ws/ordersSchema.xsd` and imported/included XSDs at their public URLs.
4. **Test from outside the proxy.** Run GET WSDL/XSD through the public HTTPS domain, not only `localhost` inside a container.
5. **Verify published SOAP address.** `soap:address` must use a real scheme/host/path clients can reach.
6. **Generate a SOAP client from the public WSDL.** Verify the tool resolves all imports and builds models with the right namespaces.
7. **Send a real SOAP POST.** Check response, `SOAPAction` (if used by binding), SOAP version, JAXB, and validation.
8. **Test structural/security failures.** XSD-invalid requests must be handled per config; messages with bad signatures or certificates must be rejected when WS-Security/TLS requires them.

### 11.2. Test matrix

| Scenario | Expectation |
| --- | --- |
| `GET /ws/orders.wsdl` | Returns WSDL 1.1 with right service, binding, and operation |
| `GET /ws/ordersSchema.xsd` | Returns schema with right `targetNamespace` |
| GET an `xs:import`ed XSD | No `404` and no internal file path references |
| WSDL fetched from public HTTPS URL | `soap:address` reflects public HTTPS endpoint |
| Proxy rewrites `/ws` to `/soap/ws` | WSDL still publishes the right public prefix |
| Client codegen from public WSDL | Resolves all imports and builds valid models/requests |
| SOAP POST to `soap:address` | Endpoint receives matching payload QName |
| SOAP Body with wrong `xs:sequence` | XSD validation blocks it if enabled |
| SOAP 1.2 Envelope sent to SOAP 1.1-only binding | Appropriate protocol/version error detected |
| Static WSDL with specific `SOAPAction` | Client sends action matching contract |
| Wrong TLS hostname / certificate | Connection rejected or error reported per policy |
| Invalid WS-Security signature/token | Rejected per security policy |
| Promoting staging to production | XSD/`portType` unchanged unintentionally; public endpoint correct |
| Cached WSDL/XSD post-deploy | Clients receive the right published metadata version |

`MockWebServiceClient` and `MockWebServiceServer` are useful for SOAP payloads and Spring-WS endpoint/client logic. However, mock tests **do not replace** testing WSDL/XSD publication over public HTTP, TLS, proxy path rewriting, caching, or `import`ed documents.

### 11.3. Command-line verification example

```bash
# Confirm metadata actually exists:
curl -fS https://api.example.org/soap/ws/orders.wsdl
curl -fS https://api.example.org/soap/ws/ordersSchema.xsd

# Send a SOAP 1.1 request from a file prepared per contract:
curl -i +  -H 'Content-Type: text/xml; charset=utf-8' +  -H 'SOAPAction: "https://example.org/orders/v1/CreateOrder"' +  --data-binary @create-order-request.xml +  https://api.example.org/soap/ws
```

In this example, `SOAPAction` is only an **illustrative value**; read `soap:operation soapAction` from the actual WSDL. `create-order-request.xml` must contain a valid SOAP Envelope and Body. `curl -fS` returns an error exit code on HTTP 4xx/5xx; even an HTTP 200 response must still be checked for XML content and WSDL imports.

## 12. Diagnosing failures by symptom

| Symptom | Possible cause | Check first |
| --- | --- | --- |
| `/ws/orders.wsdl` returns `404` | Wrong servlet mapping, missing `WsdlDefinition` bean, or wrong bean name | Check actual URL, mapping, and `orders` bean |
| `/ws/ordersSchema.xsd` returns `404` | `XsdSchema` bean not published or wrong bean name | Check `ordersSchema` bean and servlet path |
| WSDL `soap:address` is `localhost` | Misconfigured `locationUri`/transform or missing proxy headers | GET WSDL via public URL; check servlet and forwarded config |
| WSDL has right hostname but lacks `/soap` prefix | Gateway path rewrite not reflected | Check forwarded prefix and transform/public routing |
| WSDL loads, yet XSD import `404` | Auxiliary file unpublished or wrong `schemaLocation` | Follow every import/include from parent document URL |
| Client hits right URL yet endpoint doesn't run | Wrong SOAP Body QName, mapping/adapter mismatch | Read QName, `@PayloadRoot`, SOAP version, and dispatcher logs |
| Client reports TLS error | Hostname mismatches cert or wrong trust chain | Check HTTPS hostname, certificate, and truststore |
| Schema-invalid SOAP request still processed | Schema validation not enabled or using another XSD | Check `PayloadValidatingInterceptor` and schema source |
| Valid WSDL/imports yet codegen fails | Tool cannot reach imported docs or unsupported binding/policy | Use public URL, inspect imports, check tool compatibility |
| Production serves stale WSDL after deploy | Cache/gateway/old metadata serving address | Check response headers, cache policy, actual pod/backend |

To isolate rapidly, check **whether GET WSDL/XSD works** first, then test **SOAP POST**. If GET XSD returns 404, fix metadata publication; if the SOAP Envelope arrives yet `@PayloadRoot` fails to match, fix QName/mapping; if signatures fail, check WS-Security. This prevents fixing the wrong layer.

## 13. Self-check exercises

**Q1.** Servlet is mapped to `/ws/*`, `DefaultWsdl11Definition` bean is named `orders`, and `XsdSchema` bean is named `ordersSchema`. What are the two typical metadata GET URLs?

**Answer:** `/ws/orders.wsdl` and `/ws/ordersSchema.xsd`, plus the application's host, port, and context path. The SOAP POST URL may be `/ws` per `setLocationUri`/actual route.

**Q2.** Does enabling `setTransformWsdlLocations(true)` automatically create an endpoint at `/soap/ws`?

**Answer:** No. It transforms the address published in the WSDL. The endpoint must have a route through a servlet/proxy that actually handles SOAP POSTs.

**Q3.** Why might a client download the WSDL successfully yet fail codegen with `404 common.xsd`?

**Answer:** The WSDL/XSD references an auxiliary schema that is not published or whose `schemaLocation` resolves incorrectly from the parent document URL. Ensure every document in the import/include chain is downloadable.

**Q4.** Can Spring-WS use `SimpleWsdl11Definition` and still enable `soap:address` transformation?

**Answer:** Yes. Static WSDL and URL transformation on serve are two independent mechanisms. Always inspect the actual WSDL received by clients.

**Q5.** Does `targetNamespace="https://example.org/orders/v1"` require an HTTP GET endpoint to exist at that exact URL?

**Answer:** No. A namespace is an XML identifier. XSD/WSDL download URLs and endpoint URLs are determined separately by publication/transport configuration.

**Q6.** The internal app serves HTTP while the public gateway uses HTTPS. The WSDL still advertises `http://orders-app:8080/ws`. What should be fixed?

**Answer:** Check public routing, forwarded host/proto/prefix, and `MessageDispatcherServlet` transform or explicit `soap:address`/`locationUri` configuration; do not change the XSD QName merely for network addressing.

**Q7.** A SOAP endpoint passes WS-Security verification. Does that prove GET WSDL and XSD imports are published properly?

**Answer:** No. Those are two independent flows: SOAP message security/processing versus metadata publication. Test downloading the contract separately.

**Q8.** If using a dynamic WSDL, are all partner-required `SOAPAction`/binding details guaranteed to be generated accurately from the XSD?

**Answer:** No. XSD describes data; operations, `SOAPAction`, Faults, policies, and binding specifics may require extra configuration or a static WSDL governed by the partner contract.

## Key takeaways

- **`MessageDispatcherServlet` publishes metadata and dispatches SOAP**, yet each capability depends on the corresponding beans and servlet mapping.
- **`DefaultWsdl11Definition` generates WSDL from XSD**, while **`SimpleWsdl11Definition` serves a pre-written WSDL**; choose based on the level of contract control required.
- **WSDL/XSD bean names usually dictate GET filenames**, while **`soap:address` tells SOAP clients where to POST**. Do not confuse the WSDL download URL with the endpoint.
- **`transformWsdlLocations` and `transformSchemaLocations` help transform addresses when served**, yet do not deploy missing URLs or rewrite arbitrary references on their own.
- **Behind a proxy, verify public scheme, host, and path** by fetching WSDL/XSD from the client environment; trust forwarded headers only from trusted proxies.
- **Contract-first requires testing both metadata and runtime**: WSDL/XSD/imports, JAXB, endpoints, SOAP Faults, TLS, WS-Security, certificates, and version compatibility.
