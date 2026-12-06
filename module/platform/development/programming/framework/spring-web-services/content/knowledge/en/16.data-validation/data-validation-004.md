# Schema Collections and Resolving `import` and `include`

> **Chapter:** Data Validation  
> **Scope:** SPRING_WEB_SERVICES — building contract-first SOAP services with Spring Web Services (Spring-WS), designing XSD/WSDL, using JAXB/OXM and endpoints/clients, controlling SOAP Faults, interceptors, XML security, WS-Security, and enterprise integration compatibility.

## 1. Why Does a SOAP Service Need Multiple XSDs?

A real-world SOAP service rarely uses a single XSD file. An order contract might separate request/response elements by domain, define order types in a dedicated file, and reuse shared metadata such as `correlationId` from another namespace. Splitting schemas improves organization and reuse, but introduces two new challenges:

1. **Combining schemas:** XML compilers and validators must see type/element declarations referenced across files.
2. **Resolving dependency locations:** when `xs:include` or `xs:import` points to another XSD, the system must locate that resource across unit tests, Spring Boot JARs, and HTTP WSDL downloads by clients.

In Spring-WS, also distinguish **using a schema set for validation** from **exposing a schema set in the published WSDL**. A downloadable WSDL does not prove the server validates requests against all XSDs. Conversely, a server using valid internal schemas can still publish a WSDL with broken import paths that prevent clients from generating code.

After this lesson, you will be able to:

- Distinguish `xs:include`, `xs:import`, and WSDL-level XSD references.
- Design an XSD bundle with **two namespaces** and clear relative dependencies.
- Configure `XsdSchemaCollection` and `CommonsXsdSchemaCollection` for Spring-WS.
- Use `PayloadValidatingInterceptor` to validate multiple schemas per contract.
- Verify dependency resolution and common issues across classpath/JAR packaging, WSDL publication, and JAXB client generation.
- Design an XML Catalog strategy, restrict external resource access, and run validation and compatibility tests.

## 2. Three Layers of the Problem: Contract, Resource Loading, and Execution

~~~mermaid
flowchart TD
    A["WSDL 1.1: message, operation, binding, service"] --> B["wsdl:types / XSD entrypoint"]
    B --> C["orders.xsd — orders namespace"]
    C --> D["xs:include → order-types.xsd (same namespace)"]
    C --> E["xs:import → common.xsd (different namespace)"]
    E --> F["xs:include → common-types.xsd"]
    C --> V["Schema collection / validator"]
    D --> V
    E --> V
    F --> V
    V --> G["Spring-WS endpoint / JAXB / SOAP client"]
~~~

There are three distinct questions to answer:

| Question | Responsible Layer | Error Symptoms |
|---|---|---|
| Which XML types/elements are valid? | XSD namespaces, global elements, types, constraints | XML instance violates type, order, min/max, or pattern |
| Where are referenced files located? | `schemaLocation`, base URI, classpath, catalog/resource resolver | `Cannot resolve ...`, `src-resolve`, schema read errors |
| How do server/client consume the contract? | Spring-WS validator, WSDL publication, JAXB/XJC | Server accepts bad data or client fails to resolve WSDL/XSD |

In contract-first design, the **global element QName** of the request/response determines the SOAP Body payload. File names like `orders.xsd`, XJC-generated Java class names, and the HTTP WSDL URL are separate details and never replace QNames.

## 3. How Do `xs:include` and `xs:import` Differ?

### 3.1. `xs:include`: Combining Components in the Same Namespace

`xs:include` pulls declarations from another schema into the current schema component set. It is used when the included file shares the **same `targetNamespace`** or **declares no `targetNamespace`** in the case of a *chameleon include*.

~~~xml
<xs:include schemaLocation="order-types.xsd"/>
~~~

If `orders.xsd` declares `targetNamespace="urn:example:orders:v1"` and `order-types.xsd` declares the exact same URI, the include is valid. It lets `orders.xsd` reference `ord:OrderIdType` from the other file.

### 3.2. `xs:import`: Using Declarations from Another Namespace

`xs:import` lets a schema in one namespace reference types/elements from **another namespace**, including importing declarations without a namespace under XSD rules.

~~~xml
<xs:import
    namespace="urn:example:common:v1"
    schemaLocation="../common/common.xsd"/>
~~~

Here:

- `namespace` is the URI identifying the **imported namespace**.
- `schemaLocation` is a **resource location hint** for finding the XSD, not a namespace.
- Prefix `com` is declared separately on `xs:schema` to use QNames such as `com:RequestMetadataType`.
- `schemaLocation` may be omitted in some imports; in that case the compilation environment needs another mechanism to load the referenced schema. Do not assume every validator finds it automatically from the namespace URI alone.

An invalid design example:

~~~xml
<!-- Wrong when common.xsd's namespace is urn:example:common:v1 -->
<xs:include schemaLocation="../common/common.xsd"/>
~~~

Two schemas belonging to different namespaces cannot be merged into the same declaration space via `xs:include`.

### 3.3. Comparison Table

| Criterion | `xs:include` | `xs:import` |
|---|---|---|
| Namespace relationship | Same `targetNamespace` or no-namespace subfile | Different namespace or no-namespace |
| Key attributes | `schemaLocation` | `namespace` and `schemaLocation` (location may be optional) |
| Intended use | Splitting one namespace across multiple files | Using types/elements from another namespace |
| Type usage | `ord:OrderIdType` in the current namespace | `com:RequestMetadataType` from the imported namespace |
| Typical error types | Incompatible namespace in included schema; duplicate definitions | Unresolved import; undeclared imported QName |
| Compatibility impact | Alters components in the same namespace | Introduces dependency on another contract namespace |

**Rule of thumb:** use `include` to split files within one namespace; use `import` to connect different namespaces. Never use `include` merely because two files sit near each other on disk.

### 3.4. What Is a Chameleon Include?

A file `shared-fragments.xsd` **without a `targetNamespace`** can be included into a namespaced schema. Eligible declarations adopt the including schema's namespace via *chameleon* semantics. While sometimes convenient for reusable schema libraries, it can cause confusion:

- The same file can become declarations in multiple different namespaces when included in multiple places.
- QName references, built-in types, and default namespaces must be authored carefully.
- Duplicate global element/type names can arise in the target namespace.
- Code generation and catalogs become harder to diagnose when multiple schemas include the same file.

For enterprise SOAP contracts, **prefer explicit namespaces and explicit paths** unless you have a specific reason to use chameleon schemas. Do not adopt chameleon includes as a workaround to avoid `xs:import`.

## 4. Hands-On XSD Bundle: `common` and `orders`

This example designs an order lookup service. The schema set has four files:

~~~text
src/main/resources/xsd/
├── common/
│   ├── common-types.xsd
│   └── common.xsd
└── orders/
    ├── order-types.xsd
    └── orders.xsd
~~~

Dependency graph:

~~~mermaid
flowchart LR
    A["orders/orders.xsd"] -->|"include (same namespace)"| B["orders/order-types.xsd"]
    A -->|"import common namespace"| C["common/common.xsd"]
    C -->|"include (same namespace)"| D["common/common-types.xsd"]
~~~

All files are resources **packaged with the application**. Relative `schemaLocation` paths resolve relative to the referencing document's location, not the shell's current working directory.

### 4.1. `common/common-types.xsd` — Shared Simple Types

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:com="urn:example:common:v1"
    targetNamespace="urn:example:common:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="CorrelationIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="64"/>
      <xs:pattern value="[A-Za-z0-9-]+"/>
    </xs:restriction>
  </xs:simpleType>

</xs:schema>
~~~

### 4.2. `common/common.xsd` — Including Same-Namespace Types

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:com="urn:example:common:v1"
    targetNamespace="urn:example:common:v1"
    elementFormDefault="qualified">

  <xs:include schemaLocation="common-types.xsd"/>

  <xs:complexType name="RequestMetadataType">
    <xs:sequence>
      <xs:element name="correlationId"
                  type="com:CorrelationIdType"/>
      <xs:element name="sourceSystem" type="xs:string"
                  minOccurs="0"/>
    </xs:sequence>
  </xs:complexType>

</xs:schema>
~~~

In `common.xsd`, `com:CorrelationIdType` is defined in an included file within the **same namespace**. Whether to use the `com` prefix or default namespace is a stylistic choice; this example declares it explicitly for readability.

### 4.3. `orders/order-types.xsd` — Order Types

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="5"/>
      <xs:maxLength value="32"/>
      <xs:pattern value="[A-Z0-9-]+"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="OrderStatusType">
    <xs:restriction base="xs:string">
      <xs:enumeration value="NEW"/>
      <xs:enumeration value="PROCESSING"/>
      <xs:enumeration value="DONE"/>
    </xs:restriction>
  </xs:simpleType>

</xs:schema>
~~~

### 4.4. `orders/orders.xsd` — Entrypoint Combining `import` and `include`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    xmlns:com="urn:example:common:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:include schemaLocation="order-types.xsd"/>

  <xs:import
      namespace="urn:example:common:v1"
      schemaLocation="../common/common.xsd"/>

  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="metadata"
                    type="com:RequestMetadataType"/>
        <xs:element name="orderId"
                    type="ord:OrderIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId"
                    type="ord:OrderIdType"/>
        <xs:element name="status"
                    type="ord:OrderStatusType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

</xs:schema>
~~~

This is the **entrypoint** schema: use it to describe SOAP payload roots and pull in dependent XSDs. Declarations are structured so `GetOrderRequest` and `GetOrderResponse` are global elements suitable for WSDL 1.1 document/literal.

### 4.5. What Does Valid XML Look Like?

~~~xml
<ord:GetOrderRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:com="urn:example:common:v1">
  <ord:metadata>
    <com:correlationId>REQ-12345</com:correlationId>
    <com:sourceSystem>BACKOFFICE</com:sourceSystem>
  </ord:metadata>
  <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
~~~

Namespace breakdown:

- `ord:GetOrderRequest` is a global element in the orders namespace.
- `ord:metadata` is a **local element declared inside `orders.xsd`**, so it belongs to the orders namespace due to `elementFormDefault="qualified"`.
- `com:correlationId` and `com:sourceSystem` are declared **inside `RequestMetadataType` in the common schema**, so they belong to the common namespace.
- `ord:orderId` is a local element of the orders schema, even though its type comes from `order-types.xsd`.

Common pitfall: **an element's namespace is determined by where the element is declared, not by the namespace of its referenced type.** Writing `com:metadata` instead of `ord:metadata` creates a different element QName and fails validation against the sample schema.

Sample response:

~~~xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1001</ord:orderId>
  <ord:status>PROCESSING</ord:status>
</ord:GetOrderResponse>
~~~

## 5. Base URI and `schemaLocation`: Why Does It Work in the IDE Yet Fail in a JAR?

These values:

~~~text
order-types.xsd
../common/common.xsd
~~~

are **relative paths**, resolved against the **base URI of the XSD document containing the reference**. If a validator is given only an `InputStream` without a `systemId`/base URI, the engine may have no idea which directory `orders.xsd` came from to locate companion files.

| Environment | What to Watch For |
|---|---|
| IDE / unit tests | Schemas sit on the filesystem; relative paths usually resolve easily |
| JAR / Boot executable JAR | Resources live inside the classpath/JAR; never assume physical filesystem paths |
| CI with a different working directory | Relative `schemaLocation` must never depend on CWD |
| WSDL served over HTTP | Clients must resolve schemas via relative URLs or inline content |
| XSD imported from an external URL | Risks network dependency, latency, unexpected version drift, and SSRF if uncontrolled |

An error-prone example:

~~~java
// Lacks root location metadata to reliably resolve imports/includes:
InputStream in = resource.getInputStream();
Schema schema = schemaFactory.newSchema(new StreamSource(in));
~~~

Safer practice is preserving the resource's **base URI** or providing a policy-governed resource resolver. For schemas bundled in a Spring-WS application, use `ClassPathResource`, `XsdSchemaCollection`, and an appropriate resolution mechanism, then verify against the packaged artifact. Never edit `schemaLocation` inside an XSD to an absolute path on a developer's machine.

## 6. Schema Collections in Spring-WS

Spring-WS provides two related abstractions:

- `XsdSchema`: a single XSD schema, e.g., `SimpleXsdSchema` backed by a `ClassPathResource`.
- `XsdSchemaCollection`: a collection of schemas used together, suited for multiple XSDs with import/include relationships.

A commonly used implementation is `org.springframework.xml.xsd.commons.CommonsXsdSchemaCollection` (based on Apache XmlSchema). For the graph `orders.xsd → common.xsd → common-types.xsd`, a schema collection organizes the metadata needed by both WSDL publication and the validator.

### 6.1. Configuring a Collection from a Classpath Resource

~~~java
package com.example.orders.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.XsdSchemaCollection;
import org.springframework.xml.xsd.commons.CommonsXsdSchemaCollection;

@Configuration
public class OrderSchemaConfig {

    @Bean
    public XsdSchemaCollection orderSchemas() {
        CommonsXsdSchemaCollection schemas =
                new CommonsXsdSchemaCollection(
                    new ClassPathResource("xsd/orders/orders.xsd"));

        // Enables schema inlining when emitting WSDL per implementation.
        schemas.setInline(true);
        return schemas;
    }
}
~~~

**Important conditions:**

1. `orders.xsd` is the **entrypoint**; it already references the other files via `include`/`import`.
2. The folder hierarchy under `src/main/resources/xsd` must be preserved intact on the classpath/JAR.
3. `setInline(true)` affects how schemas appear in the generated WSDL; it **does not enable XSD validation** and does not alter global element QNames.
4. Depending on the Spring-WS version, a compatible Apache XmlSchema version must be on the classpath. Align dependencies with your Spring Boot BOM/stack instead of mixing API generations manually.
5. Do not add the same file to the collection multiple times if it is already imported/included without verifying whether the schema loader deduplicates it.

If runtime/JAR execution still fails to resolve relative paths, inspect the base URI and the implementation's resource resolver. **A collection does not magically fix broken paths.**

### 6.2. When Is `SimpleXsdSchema` Enough?

~~~java
@Bean
public XsdSchema ordersSchema() {
    return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders/orders.xsd"));
}
~~~

For a standalone schema or an environment whose resolver handles dependencies cleanly, `SimpleXsdSchema` can suffice. For multiple namespaces and **inlining XSDs into WSDL**, `CommonsXsdSchemaCollection` is usually a better fit. Base the decision on the dependency graph and runtime behavior, not class names alone.

### 6.3. Multiple Roots Sharing a Namespace

If both `orders.xsd` and `returns.xsd` include `order-types.xsd`, those two entrypoints may be compiled in different contexts. Putting both into one collection, or arbitrarily merging all declarations, can cause **duplicate global definitions**.

Clarify which root serves as the publication source for each WSDL, which schema set drives validation, and which global names must be defined only once. When multiple services share a namespace yet evolve at different versions, design collection scoping and lifecycles so one update does not break the entire system.

## 7. Publishing WSDL from `XsdSchemaCollection`

`DefaultWsdl11Definition` can build a WSDL 1.1 document from an XSD collection. Example bean using `orderSchemas` from section 6:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.xml.xsd.XsdSchemaCollection;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;

@Configuration
public class OrderWsdlConfig {

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(
            XsdSchemaCollection orderSchemas) {
        DefaultWsdl11Definition wsdl =
                new DefaultWsdl11Definition();

        wsdl.setPortTypeName("OrdersPort");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace("urn:example:orders:v1");
        wsdl.setSchemaCollection(orderSchemas);
        return wsdl;
    }
}
~~~

If `MessageDispatcherServlet` is mapped at `/ws/*`, the WSDL URL is typically:

~~~text
GET http://localhost:8080/ws/orders.wsdl
~~~

From global elements `GetOrderRequest` and `GetOrderResponse`, the generator typically derives operation `GetOrder` by suffix convention. **Do not rely solely on naming guesses:** fetch the actual WSDL and inspect `portType`, `binding`, `service`, `soap:address`, `message`, and `wsdl:part/@element`.

### 7.1. `wsdl:import` Does Not Replace `xs:import`

| Syntax | Role |
|---|---|
| `xs:include` | Combines XSD declarations within the same namespace |
| `xs:import` | References XSD declarations from a different namespace |
| `wsdl:import` | References **another WSDL 1.1 document** |
| `wsdl:types` | Contains or references data type/schema definitions |
| `wsdl:message/wsdl:part/@element` | Points to the global element used as SOAP document/literal payload |

Do not use `wsdl:import` to "patch" a broken `xs:import` inside an XSD. They operate at different layers and require their respective resolvers.

### 7.2. Inlining vs. External References

- **Inline:** the generator embeds multiple schemas inside `wsdl:types`, reducing the number of URLs clients must fetch, though it can enlarge the WSDL and expose duplicate/inconsistent namespace errors.
- **External:** the WSDL or XSD keeps `schemaLocation` references, requiring clients to resolve all referenced URLs/resources, which is advantageous when an organization shares canonical schemas independently.

`CommonsXsdSchemaCollection#setInline(true)` facilitates inlining; however, **it does not guarantee every output in every version collapses to a single file**. Fetch the WSDL over HTTP, follow all real imports/includes, inspect namespaces, and test generating a JAXB client from that exact WSDL.

### 7.3. Partner-Approved Static WSDLs

Some systems require a **static** WSDL because message definitions, bindings, policies, and namespaces are signed contracts. In that case, a schema collection can still power internal validation, while the public WSDL must remain unchanged rather than altered for Spring-WS convenience.

Ensure `soap:address` reflects the external host/scheme/path behind reverse proxies or TLS termination; any published `schemaLocation` must be fetchable from client networks, not just from server localhost.

## 8. XSD Validation with Multiple Schemas

`PayloadValidatingInterceptor` can be configured with an `XsdSchemaCollection` to validate SOAP payloads against the loaded schemas:

~~~java
package com.example.orders.config;

import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchemaCollection;

@Configuration
@EnableWs
public class OrdersValidationConfig implements WsConfigurer {

    private final XsdSchemaCollection orderSchemas;

    public OrdersValidationConfig(XsdSchemaCollection orderSchemas) {
        this.orderSchemas = orderSchemas;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validator =
                new PayloadValidatingInterceptor();

        validator.setXsdSchemaCollection(orderSchemas);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);

        interceptors.add(validator);
    }
}
~~~

Note: verify the API and collection loading behavior against your project's **actual Spring-WS version**. If the application already has an `@EnableWs` class, integrate `WsConfigurer` into the governing configuration instead of accidentally creating duplicate annotation-driven infrastructure. This snippet omits endpoints, servlet setup, and business logic.

The example validator must understand:

- `ord:GetOrderRequest` / `ord:GetOrderResponse` in the orders namespace.
- `ord:metadata` as an element in the orders namespace whose **type** is `com:RequestMetadataType`.
- `com:correlationId` with pattern and `maxLength` from `common-types.xsd`.
- `ord:orderId` with pattern and length bounds from `order-types.xsd`.
- `ord:status` with enum `NEW`, `PROCESSING`, `DONE`.

### 8.1. XSD Validation vs. Other Responsibilities

| Check Needed | Can XSD Validation Handle It? | Remaining Component |
|---|---|---|
| Global element QName and child element order | Yes | Endpoint routing still needs the right QName |
| Pattern/length of `correlationId` and `orderId` | Yes | — |
| Order status enumeration | Yes | — |
| Order exists in database | No | Business service |
| Caller authorized to view order | No | Authentication and business authorization |
| SOAP signature, timestamp, certificate | Not by Body XSD | WS-Security/TLS stack |
| MIME attachment size / malicious file content | Not fully | Transport limits, file security |

Having XSD files and JAXB-generated classes **does not mean runtime validation is enabled**. Actively wire the validator and send a schema-invalid request to prove it rejects it.

### 8.2. Validating SOAP Body vs. Validating the Envelope

The XSD bundle in section 4 declares the **payload root** `GetOrderRequest`, not `soapenv:Envelope`. When running a standalone validator, validate XML starting at that global element. When requests arrive over HTTP, Spring-WS's parser/message factory processes the SOAP Envelope and the validator can operate on the **payload**.

Never use a business XSD to replace checks for SOAP version, security headers, MTOM attachments, or transport metadata.

### 8.3. Multiple Services on One Servlet

If both `orders` and `invoices` contracts live in the same context, an interceptor configured with **only** the orders schema can reject invoice payloads. Define scope explicitly:

- Ensure the collection covers all global elements and types of the validated services without duplicate declarations.
- Apply interceptors selectively per endpoint mapping, or intentionally separate servlets/contexts.
- Write positive and negative tests for **every namespace** and version.

Never assume a validator chooses schemas by Java method name; runtime selection relies on XML QNames and the configured schema set.

## 9. Standalone XSD Checks and Boundary Testing

Before building Spring endpoints or publishing WSDLs, **compile and validate the XSD set standalone**. This separates schema authoring bugs from servlet, `SOAPAction`, endpoint mapping, and JAXB issues.

### 9.1. Using `xmllint` Where Available

Assume a `GetOrderRequest` XML payload is saved as `payload.xml` in the project root. In an environment with `xmllint`:

~~~bash
xmllint --nonet --noout \
  --schema src/main/resources/xsd/orders/orders.xsd \
  payload.xml
~~~

`--nonet` disables network access while loading dependencies; local `schemaLocation` targets `order-types.xsd` and `../common/common.xsd` must still exist relative to the entrypoint file. The command above is **an example command for the sample project**, not a test run executed within this document.

Pass **only the XML payload root**, not the full SOAP Envelope, because `orders.xsd` does not declare a global `soap:Envelope` element.

### 9.2. Java JAXP `SchemaFactory` in Unit Tests

On modern JDKs, `javax.xml.validation.SchemaFactory` can compile an entrypoint XSD with imports/includes. Example for testing **local test fixtures**:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.File;
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.xml.sax.SAXException;

class OrdersSchemaTest {
    private Schema schema;

    @BeforeEach
    void compileSchemas() throws Exception {
        SchemaFactory factory =
                SchemaFactory.newInstance(
                    XMLConstants.W3C_XML_SCHEMA_NS_URI);

        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(
                XMLConstants.ACCESS_EXTERNAL_DTD, "");

        // Intended only for tests with trusted local XSD files.
        // Production should use a more tightly scoped catalog/resolver.
        factory.setProperty(
                XMLConstants.ACCESS_EXTERNAL_SCHEMA, "file");

        schema = factory.newSchema(new File(
                "src/main/resources/xsd/orders/orders.xsd"));
    }

    private void validate(String xml) throws Exception {
        Validator validator = schema.newValidator();
        validator.validate(
                new StreamSource(new StringReader(xml)));
    }

    @Test
    void acceptsRequestReferencingCommonTypes() throws Exception {
        String xml = """
            <o:GetOrderRequest
                xmlns:o="urn:example:orders:v1"
                xmlns:c="urn:example:common:v1">
              <o:metadata>
                <c:correlationId>REQ-12345</c:correlationId>
              </o:metadata>
              <o:orderId>ORD-1001</o:orderId>
            </o:GetOrderRequest>
            """;

        validate(xml);
    }

    @Test
    void rejectsCorrelationIdViolatingImportedPattern() {
        String xml = """
            <o:GetOrderRequest
                xmlns:o="urn:example:orders:v1"
                xmlns:c="urn:example:common:v1">
              <o:metadata>
                <c:correlationId>has spaces</c:correlationId>
              </o:metadata>
              <o:orderId>ORD-1001</o:orderId>
            </o:GetOrderRequest>
            """;

        assertThrows(SAXException.class,
                () -> validate(xml));
    }
}
~~~

**Intentional limitations:**

- `new File("src/main/resources/...")` assumes tests run from the **project root directory**. It is not a reliable way to access resources inside an executable Spring Boot JAR in production.
- `ACCESS_EXTERNAL_SCHEMA="file"` lets the compiler load local XSD files; this is a **bounded permission for tests** over reviewed schemas, not a safe baseline configuration when accepting untrusted client schemas.
- In production, prefer a catalog or resolver permitting only packaged/verified resources, and check how your provider honors `ACCESS_EXTERNAL_SCHEMA` alongside a custom resolver.
- A compiled `Schema` can safely spawn validators; **never share a single `Validator` instance across threads** without synchronization. Create a fresh validator per validation pass.
- This test proves XSD composition and facets only; it does not verify Spring-WS interceptors, SOAP Faults, or published WSDLs.

### 9.3. Recommended Negative Tests

| Input XML Change | Expected Result |
|---|---|
| Omit `ord:metadata` | Invalid; required field |
| Change `ord:metadata` to `com:metadata` | Invalid; wrong element QName |
| Omit `com:correlationId` | Invalid per common metadata type |
| Put spaces in `com:correlationId` | Invalid per pattern |
| Rename `ord:orderId` to `ord:orderCode` | Invalid per `orders.xsd` |
| Place `ord:orderId` before `ord:metadata` | Invalid per `xs:sequence` |
| Make `ord:orderId` too short or lowercase | Invalid per `OrderIdType` |
| Set `ord:status` to `ARCHIVED` | Invalid per `OrderStatusType` enum |
| Rename `com` prefix to `c`, keep URI | Still valid |
| Change common URI from `v1` to `v2` only in instance | Invalid because child QNames differ |

### 9.4. Separating Schema Compilation from Document Validation

Two failure states must be reported distinctly:

1. **Schema compilation failed:** missing included/imported XSD, wrong namespace, unresolved type, duplicate global definition. The validator is not ready to run.
2. **Instance validation failed:** the schema bundle compiled cleanly, yet the XML payload violates a constraint.

An application should never keep accepting requests as though contracts were enforced if critical schemas failed to compile at startup. **Fail fast** on required validation configuration and log resource names/causes internally (without putting sensitive file paths into SOAP Faults).

## 10. XML Catalogs and Resource Resolvers: Working Offline and Safely

### 10.1. Why Should Schemas Never Be Fetched from the Internet?

An XSD is sometimes published with `schemaLocation="https://schemas.partner.example/..."`. If the runtime fetches schemas over the network at startup or validation time, the system depends on:

- DNS, proxies, firewalls, and network availability in the deployment environment.
- XSD contents that could change remotely without version review.
- Timeouts, SSRF, or internal host probing if URIs are influenced by untrusted input.
- External environment reachability during CI builds or production SOAP traffic.

**Do not equate `namespace="https://..."` with a requirement to download that URL.** A namespace is a logical identifier; `schemaLocation` and catalogs/resolvers control where XSDs are loaded from.

### 10.2. Recommended Strategy

Maintain a **controlled mapping** from finalized schema identifiers/URIs to trusted local resources:

~~~text
Logical namespace:
  urn:example:common:v1

Known schema systemId:
  https://schemas.partner.example/common/v1/common.xsd

Local approved copy:
  classpath:/xsd/common/common.xsd
~~~

Depending on parser/framework, use an XML Catalog (OASIS XML Catalog or JAXP Catalog API) or an `LSResourceResolver` to resolve dependencies. With `org.w3c.dom.ls.LSResourceResolver`, the callback inspects `namespaceURI`, `systemId`, and `baseURI`, returning an `LSInput` pointing only to **allowlisted** resources.

Sound policies:

1. Load only XSDs from **approved contract versions**.
2. Never allow SOAP callers to supply a URL that causes the parser to fetch it.
3. Use relative paths within packaged XSD bundles for reproducible resolution.
4. Ensure every dependency has a clear, unambiguous base URI/`systemId`.
5. Restrict `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` per provider policy. If setting them to empty strings to block all external access, **verify your catalog/resolver can still load internal dependencies**.
6. Never disable XML parser hardening just to "fix include errors".
7. Test with **no Internet access** and when remote schema hosts fail; the service must still start if all dependencies are packaged.

### 10.3. Example Bug from a Missing Base URI

Consider:

~~~java
InputStream in = rootResource.getInputStream();
StreamSource root = new StreamSource(in);
// root lacks a systemId; relative ../common/common.xsd
// may fail to resolve.
Schema schema = factory.newSchema(root);
~~~

Conceptual fix:

~~~java
StreamSource root = new StreamSource(
        rootResource.getInputStream());
root.setSystemId(rootResource.getURL().toExternalForm());

Schema schema = factory.newSchema(root);
~~~

This illustrates the role of `systemId`. Streams must still be closed properly, and behavior depends on whether the provider can read the resource URL (especially inside nested JARs). In production, rely on a framework/catalog mechanism tested on the **actual executable artifact** rather than assuming every `jar:` URL behaves like a `file:` URL in JAXP.

### 10.4. Which Paths Should Be Written Inside XSDs?

In the sample bundle:

~~~xml
<xs:include schemaLocation="order-types.xsd"/>
<xs:import
    namespace="urn:example:common:v1"
    schemaLocation="../common/common.xsd"/>
~~~

are standard relative URIs. Avoid:

~~~xml
<!-- Not portable -->
<xs:include schemaLocation="C:\Users\me\schemas\order-types.xsd"/>
~~~

and avoid assuming universal support for:

~~~xml
<!-- Only works if the implementation has a resolver that understands classpath: -->
<xs:include schemaLocation="classpath:/xsd/orders/order-types.xsd"/>
~~~

`classpath:` is handy in Spring Java configuration, but **it is not a standard `schemaLocation` URI understood by every XML Schema compiler or client**. Keep XSDs portable or publish explicit resolvers/catalogs for partners.

## 11. Packaging and Publishing Contracts Over HTTP

### 11.1. Two Different Journeys for the Same Schema

**Server runtime path:**

~~~text
src/main/resources/xsd/orders/orders.xsd
   → ClassPathResource
   → CommonsXsdSchemaCollection
   → PayloadValidatingInterceptor
   → validate SOAP payload
~~~

**Client runtime path:**

~~~text
GET /ws/orders.wsdl
   → wsdl:types / schema imports
   → GET or inline XSD dependencies
   → generate JAXB / JAX-WS / CXF / .NET model
   → send SOAP request
~~~

The server path may work entirely off the classpath while the client path fetches schemas over HTTP. Test both separately.

### 11.2. Reverse Proxies Altering Published URLs

An internal service may listen on `http://127.0.0.1:8080/ws`, while partners connect to `https://api.example.test/soap/orders`. Published WSDLs must not contain internal-only URLs if clients need to fetch external resources.

Inspect from the **client perspective**:

- `soap:address location` has the right scheme, host, and path.
- Every imported XSD reference resolves via the published URLs.
- Relative `schemaLocation` paths remain valid after proxy path rewriting.
- No accidental leaks of `localhost`, internal hostnames, filesystem paths, or credentials.
- TLS certificates/truststores match partner expectations for both WSDL downloads and SOAP POSTs.

`MessageDispatcherServlet#setTransformWsdlLocations(true)` can help rewrite advertised locations per request, yet **does not replace** trusted reverse proxy/forwarded-header configuration and testing schema retrieval URLs.

### 11.3. Contract-First and JAXB

When running JAXB/XJC code generation from `orders.xsd`:

- The tool must resolve `order-types.xsd`, `../common/common.xsd`, and common includes.
- Java types may land in **different packages** corresponding to the orders and common namespaces.
- `@XmlElement`/`JAXBElement` namespaces derive from the schema, not file names.
- Changing `targetNamespace` or import structure changes generated Java packages/classes and wire XML.
- The Spring-WS server still routes by **global element QName**, not XSD file paths or generated class names.

A successful client build only proves the tool processed the schemas at build time; run **integration tests against the WSDL published by a live server** to catch HTTP pathing, security, and response validation issues.

## 12. Versioning: Changing a Shared XSD Affects Multiple Services

Suppose `common/common-types.xsd` defines `CorrelationIdType` imported by both `orders` and `invoices`. Raising `minLength` from 1 to 12 can cause previously valid 8-character correlation IDs to be rejected. With zero Java method changes, this is still a **contract change**.

| Change | Risk |
|---|---|
| Adding a required field to `RequestMetadataType` | Existing requests using metadata become invalid |
| Adding an optional field | Old requests stay valid against new schema; new XML with unknown fields may break old clients |
| Tightening a pattern or enum | Previously valid values get blocked |
| Changing common namespace v1 → v2 | All related `xs:import`, QNames, JAXB models, and clients must be reviewed |
| Moving folders/files while keeping namespace and content | Packaging-only change in principle; must fix `schemaLocation` and resolution |
| Replacing `xs:include` with `xs:import` | Changes type namespaces; not a pure refactor |
| Copying a type into two schemas sharing a namespace | Risk of duplicate definitions and collection conflicts |
| Switching from inline WSDL to external XSDs | Preserves XML semantics yet can break client tooling/network access |
| Changing `xs:sequence` order | Old XML instances fail validation |

Version the **entire XSD/WSDL dependency graph** together, not just the entrypoint file. Store reproducible release snapshots, diff QNames/types/constraints, and run compatibility tests using previously released clients.

With `v1`-suffixed namespaces, breaking changes should typically be planned as `v2` per partner migration policy. Not every file edit requires a namespace bump, but any change altering the accepted XML set or breaking old clients must be explicitly evaluated.

## 13. Diagnosing `import`/`include` Errors by Symptom

When a tool reports `Cannot resolve name`, do not immediately dump all XSDs into one collection or turn on Internet access. Inspect **namespace**, **path**, and **base URI** in order.

| Symptom | Common Cause | Priority Check |
|---|---|---|
| `src-resolve: Cannot resolve ... com:RequestMetadataType` | `xs:import` failed to load common schema, wrong namespace, or type missing | Import `namespace`, common `targetNamespace`, exact type spelling, import dependencies |
| `schema_reference... Failed to read schema document` | Wrong `schemaLocation`, lost base URI, unpackaged resource | Relative path from referencing file, classpath/JAR contents, read permissions |
| `xs:include` reports namespace mismatch | Included XSD has a different `targetNamespace` | Use `include` for same namespace or `import` for different namespace |
| Duplicate global type/element | Same QName declared twice in the schema set | Find duplicate definitions across entrypoints/includes and flattening behavior |
| `cvc-elt.1.a: Cannot find declaration of element` | XML payload root QName is absent from the active validation schema | Namespace URI, global element, and collection supplied to validator |
| `cvc-complex-type... Invalid content` | Wrong child QName/order or missing field | `elementFormDefault`, `xs:sequence`, each child's namespace |
| `cvc-pattern-valid`, `cvc-enumeration-valid` | Value fails type facet | Verify imported schema and XML lexical value |
| Passes in IDE, fails in executable JAR | Parser cannot resolve nested-JAR URL or lacks `systemId` | Artifact resources, resolver/catalog, classpath loading |
| Server validation passes, client codegen fails | Published WSDL lacks XSD dependencies or uses internal-only import URLs | GET WSDL from client perspective, follow every `schemaLocation` |
| Valid SOAP request, response rejected by validation | Server emits wrong XML type or `validateResponse` schema lacks response element | `GetOrderResponse` QName, response XSD, interceptor scope |
| Import has right namespace without `schemaLocation` | No resolver/catalog supplies schema for that identifier | Configure namespace → approved resource mapping |
| Client uses v2 namespace against v1 server | Version mismatch in QNames/types | XSD/WSDL versioning and intentional v2 mapping |

Error snippets in the table are **illustrative messages** commonly emitted by XML Schema validators; exact wording and codes depend on Xerces, Apache XmlSchema, JAXP, and runtime versions.

### 13.1. Six-Step Troubleshooting Workflow

1. **Pinpoint the failure stage:** XSD compilation, WSDL generation, client codegen, request validation, or response validation?
2. **Record the root schema:** which resource is the entrypoint, and which URI/base URI is the parser using?
3. **Trace the dependency graph:** for each `xs:include`, verify identical namespace; for each `xs:import`, verify distinct namespace and resolution target.
4. **Verify target paths:** does the resource actually exist in the classpath/JAR, and do relative paths use URI forward slashes `/`?
5. **Test a minimal XML payload:** validate the right root QName and fields from imported schemas to prove the collection is complete.
6. **Test from the client side:** fetch the WSDL from the public URL, follow remaining imports, and run client code generation.

Never "fix" issues by disabling schema validation or deleting `xs:import` and patching Java models manually; doing so hides contract drift.

### 13.2. Missing `namespace` on `xs:import`

A common configuration mistake:

~~~xml
<xs:import schemaLocation="../common/common.xsd"/>
~~~

In some contexts, an import without `namespace` signifies importing a **no-namespace schema**, rather than inferring `urn:example:common:v1` from the target file. For this lesson's schema bundle, declare it explicitly:

~~~xml
<xs:import
    namespace="urn:example:common:v1"
    schemaLocation="../common/common.xsd"/>
~~~

If the common schema has `targetNamespace="urn:example:common:v1"` while the import specifies another URI, resolving `com:RequestMetadataType` will fail or trigger schema inconsistency errors. **Never change a namespace URI arbitrarily just to silence compiler errors**, as it is part of the public contract.

### 13.3. Child Element Namespace Error

This payload has the right root and `metadata`, yet wrong children:

~~~xml
<ord:GetOrderRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:com="urn:example:common:v1">
  <ord:metadata>
    <ord:correlationId>REQ-12345</ord:correlationId>
  </ord:metadata>
  <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
~~~

Why is it wrong? `correlationId` is declared **inside the common schema**, and `elementFormDefault="qualified"` in common expects QName `{urn:example:common:v1}correlationId`. Element `ord:correlationId` has the wrong QName. This is an instance error, not necessarily an import error; even with `common.xsd` loaded properly, the XML remains invalid.

## 14. SOAP Faults, XML Security, WS-Security, and Schema Errors

### 14.1. Contract Errors vs. System Errors

A SOAP request violating `CorrelationIdType` is a **client data error** when the contract enforces that pattern. In contrast, a server failing to load `common.xsd` due to a missing packaged file is a **server configuration error**; never return the same misleading fault detail for both.

| Scenario | Classification and Handling |
|---|---|
| Client sends `orderId` violating pattern | Input validation error; agreed SOAP Fault |
| Client sends wrong root QName | Endpoint routing/contract mismatch |
| Client sends SOAP 1.2 to SOAP 1.1-only endpoint | SOAP protocol/message factory error |
| Server misses imported XSD at startup | Configuration/deployment failure; fail fast |
| Client cannot fetch external XSD during codegen | Contract publication/network resolver issue |
| Caller lacks permission to view order | Authentication/authorization failure, even if XML is valid |
| Invalid SOAP signature | WS-Security failure, not XSD validation |
| Expired gateway certificate or bad trust chain | TLS/certificate configuration |

Spring-WS provides `EndpointExceptionResolver` and SOAP fault resolvers, yet parser, transport, or schema collection initialization failures can happen **before** reaching endpoints. Never assume a single resolver covers every failure layer.

### 14.2. Never Trust Client-Sent `xsi:schemaLocation`

An XML instance may include:

~~~xml
<ord:GetOrderRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      urn:example:orders:v1
      https://untrusted.example/schema.xsd">
  ...
</ord:GetOrderRequest>
~~~

`xsi:schemaLocation` is an **instance hint**. A contract-first server must validate against its **configured, trusted schemas**, never fetching client-supplied locations as the source of truth. If a parser/validator follows input-provided hints, attackers can manipulate schema loading or force the server to contact external hosts.

### 14.3. XML Security Must Guard Both Parsing and Dependency Resolution

- Disable or restrict DTDs and external entities per XXE prevention policy.
- Restrict external schema/document access on parsers, `SchemaFactory`, and transformers as appropriate.
- Maintain a **catalog/resolver allowlist** for required XSDs; disallow arbitrary URLs.
- Bound XML size, nesting depth, element/attribute counts, Base64/MTOM attachment bytes, and processing time.
- Avoid logging raw SOAP Bodies, tokens, certificates, or sensitive data during error handling.
- Verify certificates/truststores if fetching external WSDLs/XSDs over HTTPS is genuinely required.
- Ensure the schema compiler cannot silently alter production runtime behavior simply because a remote resource changed.

### 14.4. WS-Security Is Not Solved by `xs:include`/`xs:import`

WS-Security protects SOAP message authenticity and integrity per security policy; XSD import/include only defines how **XML types** relate.

A service can pass XSD validation cleanly yet still omit:

- Digital signatures over SOAP Body/Headers.
- Timestamps, replay protection, or valid tokens.
- Certificate chain/keystore/truststore verification.
- Operation authorization and record-level order permissions.
- WS-Security rules when messages use MTOM/XOP.

Changing a common schema can alter the signed SOAP Body XML; test canonicalization and signature verification across real client/server profiles. **TLS protects the transport channel; WS-Security protects the message** when policy requires it; never assume HTTPS automatically replaces WS-Security.

## 15. SOAP Integration Testing and Interoperability

### 15.1. Complete SOAP Request

A SOAP 1.1 request for the payload in section 4:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:com="urn:example:common:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:metadata>
        <com:correlationId>REQ-12345</com:correlationId>
        <com:sourceSystem>BACKOFFICE</com:sourceSystem>
      </ord:metadata>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

If saved as `soap-order.xml`, the HTTP endpoint can be called with:

~~~bash
curl -i -sS \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: ""' \
  --data-binary @soap-order.xml \
  http://localhost:8080/ws
~~~

This is an integration guide for a sample application exposing `GetOrderRequest`; **actual `SOAPAction` must match the WSDL binding** if the contract defines a specific action. The command has not been executed inside this article and does not imply any server is running on localhost.

Checks to record during testing:

1. HTTP status, SOAP version, and Envelope/Body QNames.
2. Server dispatches to the right `@PayloadRoot`.
3. Payload passes the **entire schema collection**, including the common namespace.
4. Response `GetOrderResponse` conforms to the XSD.
5. Missing or invalid `com:correlationId` is rejected per policy.
6. Security headers, certificate validation, and authorization are enforced in enterprise deployments.

### 15.2. Testing with `MockWebServiceClient`

Once the Spring-WS application has working endpoints and schema collections, `MockWebServiceClient` (`spring-ws-test`) verifies dispatch and response payloads without opening an HTTP port.

~~~java
@SpringBootTest
class OrdersEndpointTest {
    @Autowired
    ApplicationContext context;

    @Test
    void acceptsImportedCommonType() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(context);

        Source request = new StringSource("""
            <ord:GetOrderRequest
                xmlns:ord="urn:example:orders:v1"
                xmlns:com="urn:example:common:v1">
              <ord:metadata>
                <com:correlationId>REQ-12345</com:correlationId>
              </ord:metadata>
              <ord:orderId>ORD-1001</ord:orderId>
            </ord:GetOrderRequest>
            """);

        Source expected = new StringSource("""
            <ord:GetOrderResponse
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-1001</ord:orderId>
              <ord:status>PROCESSING</ord:status>
            </ord:GetOrderResponse>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(payload(expected));
    }
}
~~~

This is a **test template**: add JUnit/Spring imports, static imports `withPayload` from `RequestCreators` and `payload` from `ResponseMatchers`, plus an `@Endpoint`/service returning the matching response. This test alone does not verify WSDL downloads, servlet wiring, proxies/TLS, or certificates.

### 15.3. Client Contract Test from the Published WSDL

A high-value interoperability test:

- Fetch `/ws/orders.wsdl` from the actual partner-facing URL.
- Follow all remaining `xs:import`, `xs:include`, or inline XSDs.
- Generate a client using an appropriate tool (CXF/JAX-WS, .NET, or partner stack).
- Send requests containing `com:RequestMetadataType` and read responses.
- Test requests violating enums/patterns, SOAP Faults, and WS-Security.
- Block network access to unauthorized schema hosts and confirm builds/startup remain reproducible.

If the server passes `PayloadValidatingInterceptor` tests yet clients cannot generate code because `../common/common.xsd` cannot be fetched, **the problem is not solved**.

### 15.4. Version Upgrade Test Matrix

| Task | v1 client → v1 server | v1 client → v2 server | v2 client → v1 server |
|---|---|---|---|
| Legacy request without new fields | Must pass | Check schema/semantics | Depends on client's WSDL |
| Request with new type/common namespace | Do not assume | Test against v2 contract | Likely rejected |
| Response with new optional element | Depends on old schema | Test legacy client unmarshaller | N/A if v1 server does not emit field |
| Changed SOAP Fault detail | Test exact contract | Test backward compatibility | May not understand |
| Changed WS-Security policy | Test signature/cert | Test migration | Likely incompatible |

Do not test only happy-path XML payloads; **existing released clients** often expose subtle schema changes that break compatibility.

## 16. When Do You Need a Collection, and When Do You Not?

### Case A — Single XSD, No `import`/`include`

`SimpleXsdSchema` and a straightforward WSDL definition suffice; do not add a collection just to multiply beans.

### Case B — Multiple Files Sharing the Same `targetNamespace`

Use `xs:include` with stable paths; ensure no duplicate global declarations. If publishing a multi-file WSDL, consider `CommonsXsdSchemaCollection` and test inlining vs. external references.

### Case C — Multiple Namespaces and Shared Types

Use `xs:import` to connect namespaces. Ensure prefix QNames are correct, imported schemas resolve from the root, and the collection/schema compiler knows all dependencies.

### Case D — Multiple Services with Different Validation Policies

Scope **collections/interceptors** per endpoint or split contexts. Avoid attaching a validator that does not cover all namespaces across all SOAP operations.

### Case E — Partners Require a Fixed Static WSDL

Prefer a version-controlled static WSDL; a schema collection can still drive internal validation while keeping the public WSDL aligned with the approved contract.

### Case F — Partner-Imported Schemas Have Remote URLs

Package an approved local copy and use a controlled catalog/resource resolver. Never let SOAP clients specify schema URLs for the server to fetch at runtime.

## 17. Self-Study Exercises and Answers

**Exercise 1 — Choosing `include` vs. `import`.** `orders.xsd` and `order-types.xsd` share namespace `urn:example:orders:v1`. Which mechanism applies?

*Answer:* `xs:include`; both belong to the same namespace, with `schemaLocation` pointing to the split file.

**Exercise 2 — Importing another namespace.** `orders.xsd` wants to use `RequestMetadataType` from `urn:example:common:v1`. Can it directly `xs:include` `common.xsd`?

*Answer:* No, because `common` has a different `targetNamespace`. Use `xs:import namespace="urn:example:common:v1"` and declare a prefix for referencing its types.

**Exercise 3 — Wrong child QName.** Why is `ord:metadata/com:correlationId` valid while `com:metadata/ord:correlationId` is not?

*Answer:* `metadata` is declared locally in the orders schema, placing it in the orders namespace; `correlationId` is declared inside the common type, placing it in the common namespace. An **element's** namespace depends on where it is declared, not on guessing from an enclosing or referenced type's namespace.

**Exercise 4 — Imports work in the IDE but fail to resolve in a JAR.** What should you check?

*Answer:* Verify all XSDs are packaged, `schemaLocation` is relative to base URI, the parser has an appropriate `systemId`/resolver for nested JARs, and all dependencies are allowlisted. Never hardcode `C:\...` paths in schemas.

**Exercise 5 — Valid XSD, broken client WSDL codegen.** The server compiled the schema collection, yet clients fail fetching `../common/common.xsd`. Conclusion?

*Answer:* Server resolution and client resolution are separate paths. Inspect the published WSDL, inlining/external URLs, reverse proxies, and client-side schema fetchability.

**Exercise 6 — `import` without `schemaLocation`.** Is `xs:import namespace="urn:example:common:v1"` always invalid?

*Answer:* Not necessarily; an import can omit the location hint. However, validators/codegen tools need an external schema source or catalog/resolver to supply it; they do not automatically derive it from the namespace URI.

**Exercise 7 — Blocking Internet access breaks validation.** The security team sets `ACCESS_EXTERNAL_SCHEMA=""` and the server stops loading the common XSD. Should you re-enable global `http`?

*Answer:* No. Package the schemas locally and configure an allowlisted catalog/resolver for dependencies, then verify your JAXP provider resolves local resources under the external-access restriction.

**Exercise 8 — Does schema validation verify signatures?** A request satisfies the entire XSD, yet has an invalid WS-Security signature. May the server execute business logic?

*Answer:* No. XSD validation only checks XML structure and values; message security and business authorization must be enforced separately.

## 18. Checklist and Summary

- [ ] Every `targetNamespace` and global request/response element is clearly defined.
- [ ] `xs:include` is used only for matching namespaces; `xs:import` is used for distinct namespaces.
- [ ] Every `schemaLocation` resolves cleanly from its base URI and packaged resources.
- [ ] Nested imports/includes have been tested, not only the entrypoint XSD file.
- [ ] No duplicate global type/element QNames exist in the schema collection.
- [ ] Spring-WS uses `XsdSchema` or `XsdSchemaCollection` matching the contract structure.
- [ ] `PayloadValidatingInterceptor` is actively enabled for the requests/responses requiring validation.
- [ ] The validator's schema set covers all namespaces and versions within its service scope.
- [ ] WSDL `wsdl:types` and `wsdl:part/@element` point to the right global elements.
- [ ] Fetching the WSDL from client URLs, following all imports/includes, and `soap:address` behind proxies/TLS have been tested.
- [ ] Unit tests compile schemas and verify valid XML as well as facet/QName/order failures.
- [ ] SOAP integration tests run over HTTP and with a client generated from the official WSDL.
- [ ] XML parsers and schema resolvers load only trusted resources; DTDs, XXE, and external access are restricted.
- [ ] SOAP Faults, WS-Security, certificates, and authorization are verified at their proper layers.
- [ ] All shared XSD edits undergo client impact and versioning review.

**Remember:** `xs:include` merges declarations within the **same namespace**; `xs:import` references declarations from **another namespace**. In Spring Web Services, `XsdSchemaCollection` and `CommonsXsdSchemaCollection` manage schema sets, while `PayloadValidatingInterceptor` enforces XML validation at the SOAP boundary. Sound contract-first design ensures **server-side schema compilation**, **client-side WSDL/XSD resolution**, and **resource security**, not merely generating Java DTOs.
