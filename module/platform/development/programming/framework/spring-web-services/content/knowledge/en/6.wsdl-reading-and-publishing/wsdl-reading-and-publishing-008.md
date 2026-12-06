# Publishing XSD via XsdSchema and Multi-Schema Collections

## 1. The Role of XSD When Publishing a SOAP Service

In Spring Web Services (Spring-WS)'s **contract-first** model, XML Schema (XSD) contracts define QNames, data types, element ordering, and constraints of SOAP requests/responses. WSDL describes operations, messages, SOAP bindings, and the address clients call. Integration partners typically fetch the WSDL and related XSDs to generate JAXB/JAX-WS or .NET code, or validate messages before calling the service.

This lesson belongs to the **Reading and Publishing WSDL** chapter of the **SPRING_WEB_SERVICES** module. The focus is on using **XsdSchema** and **XsdSchemaCollection** to publish single XSDs or multi-schema collections, then connecting them with **DefaultWsdl11Definition**, SOAP endpoints, and compatibility testing.

After this lesson, you should be able to:

- Understand what `XsdSchema` and `SimpleXsdSchema` represent in Spring.
- Publish an XSD at a URL from `MessageDispatcherServlet`.
- Distinguish publishing XSDs, generating WSDL, and validating SOAP payloads.
- Split a contract across multiple XSDs with `xs:include` and `xs:import` without breaking namespaces.
- Build a multi-schema collection using `CommonsXsdSchemaCollection` and supply it to `DefaultWsdl11Definition`.
- Verify all documents a client needs to download, including dependent schemas, when behind a reverse proxy.
- Assess compatibility and XML security risks when changing contract structures.

## 2. Four Distinct Responsibilities in Spring-WS

An XSD sitting on the application's classpath does not automatically become a public document on the Internet. Conversely, successfully publishing a WSDL does not mean every SOAP request is validated against the XSD.

| Responsibility | Typical Component | Result |
|---|---|---|
| Reading one XSD | `XsdSchema`, `SimpleXsdSchema` | Manages an XML Schema as a Spring resource |
| Organizing multiple XSDs | `XsdSchemaCollection`, `CommonsXsdSchemaCollection` | Combines entrypoint schemas and resolves dependencies |
| Publishing WSDL | `DefaultWsdl11Definition` or `SimpleWsdl11Definition` | Document describing operations, bindings, services, ports |
| Receiving and validating SOAP | `MessageDispatcherServlet`, `PayloadValidatingInterceptor`, `@Endpoint` | Handles HTTP/SOAP, payload validation, and business logic |

~~~mermaid
flowchart TD
    A["XSD in resources"] --> B["XsdSchema"]
    A --> C["XsdSchemaCollection"]
    B --> D["WSDL definition"]
    C --> D
    B --> E[".xsd URL if published"]
    D --> F[".wsdl URL"]
    E --> G["SOAP client / codegen tool"]
    F --> G
    G --> H["HTTP SOAP request"]
    H --> I["MessageDispatcherServlet"]
    I --> J["Schema validation and JAXB"]
    J --> K["Spring-WS Endpoint"]
~~~

**`XsdSchema`** is an abstraction representing an XML Schema, providing metadata such as target namespace and resource source. **`SimpleXsdSchema`** is the common single-file implementation. **`XsdSchemaCollection`** represents a set of schemas; **`CommonsXsdSchemaCollection`** supports combining multiple schemas and handling imports/includes per configuration.

**`DefaultWsdl11Definition`** uses XSDs to dynamically generate WSDL. `MessageDispatcherServlet`, when detecting appropriate metadata beans, serves WSDL and XSD documents by bean name. These tasks remain independent of whether an `@Endpoint` handles a given SOAP request.

## 3. Contract Example with Three XSD Documents

Let us design an order lookup service where:

1. `orders-v1.xsd` contains two global elements `GetOrderRequest` and `GetOrderResponse`.
2. `orders-model-v1.xsd` contains `OrderSummaryType` in the same orders business domain.
3. `common-types-v1.xsd` contains `RequestMetaType` in a shared namespace.

Dependency diagram:

~~~mermaid
flowchart TD
    A["orders-v1.xsd\nurn:example:orders:v1"] -->|"xs:include"| B["orders-model-v1.xsd\nurn:example:orders:v1"]
    A -->|"xs:import"| C["common-types-v1.xsd\nurn:example:common:v1"]
~~~

### 3.1. Same-Namespace Order Model Schema

File `src/main/resources/xsd/orders-model-v1.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:complexType name="OrderSummaryType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
            <xs:element name="status" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>
</xs:schema>
~~~

`OrderSummaryType` has QName:

~~~text
{urn:example:orders:v1}OrderSummaryType
~~~

### 3.2. Shared-Types Schema in a Different Namespace

File `src/main/resources/xsd/common-types-v1.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:com="urn:example:common:v1"
    targetNamespace="urn:example:common:v1"
    elementFormDefault="qualified">

    <xs:complexType name="RequestMetaType">
        <xs:sequence>
            <xs:element name="requestId" type="xs:string"/>
            <xs:element name="tenantId"
                        type="xs:string"
                        minOccurs="0"/>
        </xs:sequence>
    </xs:complexType>
</xs:schema>
~~~

`RequestMetaType` belongs to QName:

~~~text
{urn:example:common:v1}RequestMetaType
~~~

### 3.3. Root Schema Using Both Include and Import

File `src/main/resources/xsd/orders-v1.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    xmlns:com="urn:example:common:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:include schemaLocation="orders-model-v1.xsd"/>

    <xs:import
        namespace="urn:example:common:v1"
        schemaLocation="common-types-v1.xsd"/>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="meta"
                            type="com:RequestMetaType"
                            minOccurs="0"/>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="order"
                            type="ord:OrderSummaryType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

The root XSD exposes two public elements:

~~~text
{urn:example:orders:v1}GetOrderRequest
{urn:example:orders:v1}GetOrderResponse
~~~

A valid SOAP Body payload might look like:

~~~xml
<ord:GetOrderRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:com="urn:example:common:v1">
    <ord:meta>
        <com:requestId>REQ-1001</com:requestId>
    </ord:meta>
    <ord:orderId>ORD-7002</ord:orderId>
</ord:GetOrderRequest>
~~~

The reason two prefixes appear in this XML snippet is that `meta` belongs to the orders namespace, while its child elements are defined in the common type with `elementFormDefault="qualified"`. Client and server compare QNames, not prefix strings.

## 4. Distinguishing `xs:include` and `xs:import`

Both are XML Schema declarations, yet their conditions of use differ.

| Criterion | `xs:include` | `xs:import` |
|---|---|---|
| Namespace relationship | Document with same `targetNamespace`; can include a schema with no `targetNamespace` via chameleon mechanism | Used to reference a different namespace |
| Key attributes | `schemaLocation` | `namespace` and `schemaLocation` (optional depending on spec/resolver capabilities) |
| Example | `orders-v1.xsd` includes `orders-model-v1.xsd` | `orders-v1.xsd` imports `common-types-v1.xsd` |
| Common pitfall | Including a document with a different `targetNamespace` | Import namespace mismatches type QName or broken path |

**Wrong usage:**

~~~xml
<!-- Wrong if common-types-v1.xsd has namespace urn:example:common:v1 -->
<xs:include schemaLocation="common-types-v1.xsd"/>
~~~

**Correct usage:**

~~~xml
<xs:import
    namespace="urn:example:common:v1"
    schemaLocation="common-types-v1.xsd"/>
~~~

`schemaLocation` is a hint for locating the schema, not a substitute for namespace checking. Two files with the same local type name in different namespaces remain two distinct definitions. Conversely, loading two global type definitions with the same QName into one schema set can cause a duplicate definition error.

In particular, never assume every file in the same directory shares the same namespace. Always inspect `targetNamespace` and the import/include chain.

## 5. Publishing a Single XSD via `SimpleXsdSchema`

With Spring-WS, you can define `XsdSchema` beans pointing to classpath files:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrderSchemaConfig {

    @Bean(name = "orders-v1")
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders-v1.xsd")
        );
    }

    @Bean(name = "orders-model-v1")
    public XsdSchema ordersModelSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders-model-v1.xsd")
        );
    }

    @Bean(name = "common-types-v1")
    public XsdSchema commonSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/common-types-v1.xsd")
        );
    }
}
~~~

Resource files must be packaged in the runnable artifact, not merely present in an IDE source folder. Spring manages bean lifecycle and loads schema resources per configuration.

### 5.1. Why Register Dependent Schemas Too?

If `MessageDispatcherServlet` maps to `/ws/*` and finds `XsdSchema` beans in the context, the URLs serving those schemas typically look like:

~~~text
GET https://api.example.test/ws/orders-v1.xsd
GET https://api.example.test/ws/orders-model-v1.xsd
GET https://api.example.test/ws/common-types-v1.xsd
~~~

Inside `orders-v1.xsd`, the relative `schemaLocation` attributes:

~~~xml
<xs:include schemaLocation="orders-model-v1.xsd"/>

<xs:import
    namespace="urn:example:common:v1"
    schemaLocation="common-types-v1.xsd"/>
~~~

are resolved by a client fetching `/ws/orders-v1.xsd` relatively to `/ws/orders-model-v1.xsd` and `/ws/common-types-v1.xsd`. Naming beans after their base filenames in the example keeps relative URL links consistent.

Exact URLs depend on bean names, servlet mapping, context path, proxies, and schema location rewriting rules. Registering a bean **does not exempt you from HTTP testing**; to be certain, fetch them from a client machine outside the application.

### 5.2. Namespace Differs from Schema URL

The address:

~~~text
https://api.example.test/ws/orders-v1.xsd
~~~

indicates where the file can be downloaded. Meanwhile the namespace:

~~~text
urn:example:orders:v1
~~~

is the QName identifier. Moving endpoints or migrating the server hosting WSDL/XSD does not require changing namespaces. Arbitrarily changing `targetNamespace` can prevent clients that already generated JAXB bindings from recognizing elements.

### 5.3. Schema Exists on Classpath Yet Returns HTTP 404

When `GET /ws/orders-v1.xsd` returns 404, check in order:

1. Is `MessageDispatcherServlet` registered, and does its mapping include `/ws/*`?
2. Does the bean have the exact name `orders-v1` and type `XsdSchema`?
3. Does the bean live in the context searched by the servlet?
4. Do context path/proxy settings add another path prefix?
5. Was the `ClassPathResource` actually packaged into the application?
6. Is security configuration blocking GET requests to metadata URLs?

Do not conclude Spring-WS cannot publish XSDs merely because a manually tested path was wrong.

## 6. Dynamically Generating WSDL from an `XsdSchema`

Once you have the root schema, you can generate WSDL 1.1 with `DefaultWsdl11Definition`:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrderWsdlConfig {

    @Bean(name = "orders")
    public DefaultWsdl11Definition orderWsdl(
            @Qualifier("orders-v1") XsdSchema schema) {

        DefaultWsdl11Definition definition =
            new DefaultWsdl11Definition();

        definition.setPortTypeName("OrderPort");
        definition.setServiceName("OrderService");
        definition.setLocationUri("/ws");
        definition.setTargetNamespace("urn:example:orders:v1");
        definition.setSchema(schema);

        return definition;
    }
}
~~~

A compatible Spring Boot servlet configuration:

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
    messageDispatcherServlet(ApplicationContext context) {

        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();

        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
~~~

With the servlet above and the WSDL bean named `orders`, the typical metadata URL is:

~~~text
GET https://api.example.test/ws/orders.wsdl
~~~

The bean name determines the document URL name, while `setPortTypeName`, `setServiceName`, and `setTargetNamespace` determine key names inside the WSDL.

### 6.1. Where Does `DefaultWsdl11Definition` Infer Operations From?

With two global elements:

~~~text
GetOrderRequest
GetOrderResponse
~~~

the generator can infer operation `GetOrder` by stripping `Request` and `Response` suffixes. Suffixes can be configured to match project conventions.

Consequences:

- Renaming `GetOrderRequest` to `FindOrderRequest` can change the operation appearing in WSDL.
- Adding a global element with a `Request`/`Response` suffix can create an unintended operation.
- Java methods on `@Endpoint` do not dictate WSDL operations in this model.
- An XSD containing only named complex types without global request/response elements is insufficient to infer the desired operations.

Therefore, after generating the WSDL, inspect the live `wsdl:types`, `wsdl:message`, `wsdl:portType`, `wsdl:binding`, and `wsdl:service` sections. Do not merely check that GET on the WSDL URL returns HTTP 200.

### 6.2. Dynamic WSDL vs. Static WSDL

If the contract is already published to multiple partners and individual operations, bindings, or faults must stay stable, you can choose a pre-prepared WSDL and publish it via `SimpleWsdl11Definition` in supported Spring-WS versions.

Dynamic WSDL is convenient when XSD contracts serve as the source for convention-based operation generation. Static WSDL offers finer control, though you must manage XSD references and ensure the runtime still satisfies the contract.

Both approaches require versioning governance. Never modify schemas casually just because WSDL generation is automatic.

## 7. Grouping Multiple Schemas with `XsdSchemaCollection`

One `XsdSchema` points to a single concrete XSD document. When a service has multiple schema entrypoints, `XsdSchemaCollection` can be used. Spring-WS/Spring XML provides `CommonsXsdSchemaCollection` to aggregate multiple documents and handle inlining per configuration.

Suppose besides `GetOrderRequest`/`GetOrderResponse`, the service also has `CancelOrderRequest`/`CancelOrderResponse` in a fourth file: `orders-commands-v1.xsd`.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:element name="CancelOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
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

This file belongs to the same `orders` namespace, yet is an independent entrypoint schema for a different group of operations. To generate WSDL from both groups, place them in a collection:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.XsdSchemaCollection;
import org.springframework.xml.xsd.commons.CommonsXsdSchemaCollection;

@Configuration
public class MultiSchemaWsdlConfig {

    @Bean
    public XsdSchemaCollection orderSchemas() {
        CommonsXsdSchemaCollection collection =
            new CommonsXsdSchemaCollection(
                new ClassPathResource("xsd/orders-v1.xsd"),
                new ClassPathResource("xsd/orders-commands-v1.xsd")
            );

        collection.setInline(true);
        return collection;
    }

    @Bean(name = "ordersCombined")
    public DefaultWsdl11Definition combinedWsdl(
            XsdSchemaCollection orderSchemas) {

        DefaultWsdl11Definition definition =
            new DefaultWsdl11Definition();

        definition.setPortTypeName("OrderPort");
        definition.setServiceName("OrderService");
        definition.setLocationUri("/ws");
        definition.setTargetNamespace("urn:example:orders:v1");
        definition.setSchemaCollection(orderSchemas);

        return definition;
    }
}
~~~

The single-schema and collection configs above illustrate **two deployment options**. If only one public WSDL is needed, pick the appropriate option and standardize the bean name; there is no need to publish multiple WSDLs for the same interface unless partners require it.

### 7.1. Role of `setInline(true)`

When a collection is configured to inline, the implementation attempts to process referenced documents and embed required schema content into the output consuming the collection, such as inside `wsdl:types`. This can reduce reliance on clients making extra HTTP GET requests to related XSDs.

However:

- Inlining **does not merge two different target namespaces into one namespace**.
- The resulting WSDL may contain multiple `xs:schema` blocks with different `targetNamespace` values.
- Do not assume every `xs:import`, `xs:include`, or external reference behaves identically across all library versions.
- Downloadability, compilation, and client generation must still be verified against the live WSDL.

In other words, `setInline(true)` is a tool for **schema distribution**, not a way to fix a contract with wrong QNames or namespaces.

### 7.2. Choosing Reasonable Schema Entrypoints

Two patterns are commonly used:

**Pattern A: Single root schema with dependencies**

~~~text
orders-v1.xsd
  +-- include orders-model-v1.xsd
  +-- import common-types-v1.xsd
~~~

If all root messages of the service are described starting from `orders-v1.xsd`, a single `XsdSchema` may suffice for WSDL definition, provided dependencies are handled properly by the resolver.

**Pattern B: Multiple root schemas for multiple message groups**

~~~text
orders-v1.xsd             -> GetOrderRequest / GetOrderResponse
orders-commands-v1.xsd    -> CancelOrderRequest / CancelOrderResponse
common-types-v1.xsd       -> Common types imported
~~~

Without a single umbrella root schema, a collection lets the generator inspect multiple entrypoints. Avoid listing both a root schema and every file already included by it if doing so loads global definitions twice. Clearly distinguish which files are entrypoints and which exist solely to hold shared types.

### 7.3. Should Every Business Domain Be Merged into One WSDL?

Not necessarily. An organization may have namespaces:

~~~text
urn:example:orders:v1
urn:example:billing:v1
urn:example:customers:v1
~~~

They may share a common schema yet still need separate lifecycles, access permissions, and versioning. A collection solves schema aggregation, not service boundaries. Packing too many operations into one WSDL can widen the blast radius when one team updates a schema.

## 8. Publishing Metadata Is Not Schema Validation

Registering `XsdSchema` and publishing WSDL/XSD is only part of contract-first. To verify incoming SOAP requests comply with the schema, configure a validation boundary.

Example of a `PayloadValidatingInterceptor`:

~~~java
import java.util.List;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class SoapValidationConfig implements WsConfigurer {

    private final XsdSchema ordersSchema;

    public SoapValidationConfig(
            @Qualifier("orders-v1") XsdSchema ordersSchema) {
        this.ordersSchema = ordersSchema;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();

        interceptor.setXsdSchema(ordersSchema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);

        interceptors.add(interceptor);
    }
}
~~~

The example assumes the root schema covers all request/response messages, imports/includes resolve, and the app uses a compatible Spring-WS version. With multiple entrypoints, configure the validator with a schema collection or validation mechanism supported by your Spring-WS version. Do not assume the validator receives every schema just because the WSDL generator does.

XSD validation catches missing required fields, wrong element ordering, wrong datatypes, namespaces, and facets. Yet it cannot decide whether `orderId` exists in the database, whether the caller is authorized to view the order, or whether the WS-Security signature is trustworthy. Those checks require dedicated business logic, security interceptors, and SOAP Fault handling.

## 9. URLs and Reverse Proxy Issues

A Spring-WS application might run internally at:

~~~text
http://orders-service:8080/ws/orders.wsdl
~~~

and be published to partners via:

~~~text
https://soap.example.com/integration/ws/orders.wsdl
~~~

If the WSDL returns an internal `soap:address`, or `schemaLocation` points to a hostname unreachable by external clients, integration will fail.

Setting `transformWsdlLocations(true)` lets Spring-WS rewrite SOAP service addresses in the WSDL based on the request. However, behind a reverse proxy, you still need trusted forwarded headers and verification that scheme, host, port, and context path are recognized accurately.

Items to verify independently:

| Component | Question |
|---|---|
| WSDL URL | Can external clients download `orders.wsdl`? |
| `soap:address` | Does the address in WSDL match the public SOAP URL? |
| `xs:import` / `xs:include` | Do `schemaLocation` paths resolve from the public URL? |
| HTTPS/proxy | Does it revert to HTTP or an internal hostname? |
| Security | Are GET `.wsdl` and `.xsd` blocked or redirected to an HTML page? |

Some Spring-WS versions have dedicated options for rewriting schema locations. Actual behavior depends on version and configuration. **`transformWsdlLocations` is not a guarantee that every import/include inside XML Schemas is also rewritten properly**.

## 10. Testing Publication of the Entire Document Chain

### 10.1. Fetching Metadata Over HTTP

Example verification commands from an external client machine (illustrative examples, not executed commands):

~~~bash
curl -i "https://api.example.test/ws/orders.wsdl"
curl -i "https://api.example.test/ws/orders-v1.xsd"
curl -i "https://api.example.test/ws/orders-model-v1.xsd"
curl -i "https://api.example.test/ws/common-types-v1.xsd"
~~~

HTTP 200 alone is not enough. Bodies must actually be WSDL/XSD, not a login HTML page, proxy error, or default landing page. Check `targetNamespace` and the actual schema names received.

### 10.2. Compiling the Entire XML Schema

An XSD can be well-formed XML yet still be an invalid schema. Use a schema-aware compiler to load the entrypoint and follow all imports/includes. Verify:

- Import namespaces match the `targetNamespace` of fetched documents.
- All referenced global elements/types exist.
- No duplicate global QName declarations exist.
- Types, sequences, occurrences, and facets are valid XSD.
- Import/include paths do not depend on accessing a developer's personal machine.

If schemas use external URLs, use a resolver with an allowlist of trusted sources or local XSD copies; do not let parsers make arbitrary network requests when processing untrusted inputs.

### 10.3. Inspect the Generated WSDL Instead of Guessing

Verify the live WSDL contains:

~~~xml
<wsdl:types>...</wsdl:types>
<wsdl:message>...</wsdl:message>
<wsdl:portType>...</wsdl:portType>
<wsdl:binding>...</wsdl:binding>
<wsdl:service>...</wsdl:service>
~~~

In the single-schema case, expect operation `GetOrder` to be generated from `GetOrderRequest`/`GetOrderResponse`. With a collection, if `CancelOrder` is also needed, confirm it actually appears in the live WSDL. Also verify SOAP 1.1 vs. SOAP 1.2 binding, SOAPAction/action, and endpoint location match runtime configuration.

### 10.4. Generating an Independent SOAP Client

This is the highest-value test for contract publication:

1. Fetch the WSDL from the exact URL partners will use, without pulling XSDs directly from the server classpath.
2. Let the client generator discover, download, and compile dependent XSDs.
3. Generate JAXB/JAX-WS bindings or a representative .NET/ESB client.
4. Send a request containing `ord:meta` and `com:requestId`, and receive a response containing `ord:OrderSummaryType`.
5. Send a schema-invalid request and verify the appropriate SOAP Fault.
6. Repeat through the real HTTPS domain, proxy, and access permissions as deployed.

If a client can only generate code using local XSD paths on a developer's machine, contract publication is incomplete.

## 11. Common Errors and Remedies

| Symptom | Possible Cause | Check |
|---|---|---|
| `GET /ws/orders.wsdl` returns 404 | Wrong WSDL bean or servlet mapping | Bean name `orders`, context, mapping |
| WSDL loads but XSD returns 404 | Dependent schema not published or wrong `schemaLocation` | Resolve every `xs:include`/`xs:import` from WSDL URL |
| Cannot find `com:RequestMetaType` | Import namespace, prefix, or location mismatch | Common `targetNamespace`, import namespace |
| XML Schema reports duplicate type | Same global QName loaded/defined multiple times | Entrypoint list and include graph |
| WSDL missing `CancelOrder` operation | Command schema not added to collection | `setSchemaCollection`, global element names |
| WSDL generates unintended operation | Global element carries `Request`/`Response` suffix | Naming conventions and generator config |
| `soap:address` points to internal host | Wrong location URI or proxy headers | `transformWsdlLocations`, forwarded headers |
| SOAP request rejected despite valid WSDL download | SOAP version or payload QName mismatch | `Content-Type`, Envelope namespace, `@PayloadRoot` |
| XSD-invalid payload still reaches service | Schema validation disabled or missing | `PayloadValidatingInterceptor`, resolver |
| Existing clients break after deployment | WSDL/XSD changed breaking compatibility | Diff contract, fixtures, and older clients |

### 11.1. Watch Out for Duplicate Declarations

When two XSDs in the same namespace both define global element `GetOrderRequest`, do not assume a collection automatically picks one. This is usually a contract conflict that must be resolved at the source. Separate ownership for each type/element and remove redundant declarations.

### 11.2. Watch Out for Local Paths

For example, a `schemaLocation` pointing to a Windows drive letter, localhost, or an internal CI host may work in one environment and then fail for partners. Keep relative references servable over HTTP or use verified inlining.

### 11.3. Never Change Namespaces Just Because Hosts Changed

Namespace URIs and schema URLs have different jobs. Changing the metadata host does not require changing XML QNames. Changing a namespace is a contract change that JAXB clients and Spring-WS endpoints notice, even when payload fields look identical.

## 12. Versioning and Security Governance

For enterprise SOAP contracts, retain snapshots of published WSDLs/XSDs and run comparison tests before making changes. Be especially careful when:

- Changing `targetNamespace` or global request/response element names.
- Changing XSD type structures, occurrences, or validation facets.
- Adding optional fields to responses that strict existing clients validate.
- Changing operation names due to automatic WSDL generation conventions.
- Changing SOAPAction, SOAP version, or bindings.
- Changing `schemaLocation` in ways that prevent generated clients from resolving dependencies.

Breaking changes should be governed by a contract versioning strategy, potentially serving `v1` and `v2` in parallel when needed. For changes confined to Java code or databases, keep QNames and SOAP behavior compatible with existing clients.

Additionally, WSDLs/XSDs can expose operation names and transaction data structures. Depending on organizational policy, metadata may be distributed to authorized partners rather than left unrestricted publicly. When compiling schemas, restrict external entities and untrusted external schemas. Checking WS-Security, certificates, signatures, and authorization are distinct responsibilities from schema validation.

## 13. Practice Exercise

Design `OrderService` with two operations `GetOrder` and `CancelOrder`, where both use shared data `RequestMetaType` in the `common` namespace.

Practice steps:

1. Create `orders-model-v1.xsd` in the `orders` namespace with `OrderSummaryType`.
2. Create `common-types-v1.xsd` in the `common` namespace with `RequestMetaType`.
3. Create `orders-v1.xsd` containing `GetOrderRequest`/`GetOrderResponse`, including model and importing common.
4. Create `orders-commands-v1.xsd` containing `CancelOrderRequest`/`CancelOrderResponse`.
5. Register `XsdSchema` beans so partners can fetch dependent schemas via relative paths.
6. Use `CommonsXsdSchemaCollection` for the entrypoint schemas if generating a single WSDL containing both operation groups.
7. Publish the WSDL via `DefaultWsdl11Definition`; verify operations, bindings, QNames, and SOAP address.
8. From a client machine, download the WSDL, resolve all XSDs, compile, and generate an independent client.
9. Send one valid SOAP request and one request missing `orderId`; inspect endpoint behavior and Faults.
10. Re-run behind a reverse proxy to confirm URLs and `schemaLocation` remain right.

**Completion criteria:** Clients can download all documents without accessing the server classpath; the WSDL contains all required operations; schemas compile cleanly; runtime accepts valid payloads and handles contract errors properly.

## 14. Pre-Release Checklist

- [ ] Schema entrypoints, dependencies, and owning namespaces for each type are defined.
- [ ] `xs:include` is used for the same namespace; `xs:import` is used for different namespaces.
- [ ] `XsdSchema` beans exist in `MessageDispatcherServlet`'s context.
- [ ] The WSDL bean is published under the right URL name and servlet mapping.
- [ ] All `xs:include`/`xs:import` references resolve from external clients or are properly inlined.
- [ ] No duplicate global QNames or references to non-existent types exist.
- [ ] `DefaultWsdl11Definition` receives the right `XsdSchema` or `XsdSchemaCollection`.
- [ ] Operations, SOAP version, binding, actions, and endpoint address in WSDL match runtime.
- [ ] Reverse proxy does not break `schemaLocation` or leak internal hostnames.
- [ ] Request/response XML Schema validation is tested separately from metadata publication.
- [ ] Real client generation was tested and compared against the published contract.
- [ ] Metadata access policy and parser/XML security match the integration environment.

## 15. Key Takeaways

- **`XsdSchema` represents one XML Schema; `XsdSchemaCollection` organizes multiple schemas** for other Spring-WS components to consume.
- **`MessageDispatcherServlet` helps serve metadata documents**, while **`DefaultWsdl11Definition` uses XSD to generate WSDL** via naming conventions.
- **`xs:include` is not the same as `xs:import`**: the core difference is the `targetNamespace` relationship.
- **Schemas on the classpath are not enough**: external clients must actually be able to download the WSDL and all dependent documents.
- **Inlining does not alter namespaces and does not auto-fix broken schemas**; testing the live published WSDL is mandatory.
- **Metadata publication, payload validation, and SOAP security are separate responsibilities**; coordinating them properly keeps contract-first services stable across multi-system integrations.

**Self-check question:** A partner downloads `orders.wsdl`, yet client generation fails with `com:RequestMetaType` not found. `orders-v1.xsd` has an `xs:import` pointing to `common-types-v1.xsd`. Which namespaces, `schemaLocation` attributes, `XsdSchema` beans, and URLs do you need to check? When should you publish `common-types-v1.xsd` separately, and when should you use `XsdSchemaCollection` with inlining?
