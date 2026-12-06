# Generating Java Classes from XSD and Managing Auto-Generated Output

In **contract-first** SOAP integration, parties agree upfront on the XML message structure via **XSD** and the service interface via **WSDL**. Java developers then need to read and write those messages safely with strong typing. **JAXB (Jakarta XML Binding)** solves the XML ↔ Java object mapping; the **XJC** code generation tool creates Java classes from the XSD contract without having to write every XML annotation manually.

Code generation is only half the problem. The other half is **managing code generation sources, auto-generated output, plugin/runtime versions, namespaces, and the regeneration workflow** so every build yields predictable results. If you edit generated classes directly, miss schema imports, mix `javax` with `jakarta`, or leave stale code behind after the XSD changes, the application may still compile yet no longer conform to the partner SOAP contract.

This lesson belongs to the **JAXB Code Generation** chapter of the **SPRING_WEB_SERVICES** module. It situates JAXB within the full chain of XSD/WSDL → SOAP endpoint/client → SOAP Faults/interceptors → XML security/WS-Security/certificates → compatibility testing, while focusing deeply on **generating Java classes from XSD and managing generated sources**.

## 1. XSD Is the Source of Truth; Java Is a Generated Artifact

In the contract-first approach:

~~~mermaid
flowchart LR
    X["Approved XSD<br/>global elements/types"] --> G["XJC / JAXB code generation"]
    G --> J["Java classes<br/>ObjectFactory / package-info"]
    J --> M["JAXB marshal / unmarshal"]
    M --> S["Spring-WS endpoint<br/>and SOAP client"]
    W["WSDL<br/>operation / binding / port"] --> S
~~~

**XSD** defines valid XML. **XJC** reads the XSD and generates Java classes and binding metadata. The **JAXB runtime** reads those annotations/metadata to turn XML into an object graph and vice versa. **Spring-WS** uses these objects to work with SOAP payloads.

| Component | Responsibility | What It Does Not Do Automatically |
| --- | --- | --- |
| **XSD** | Defines QNames, data types, required elements, ordering, and value sets | Does not execute business logic or send SOAP |
| **XJC** | Generates Java sources from XSD and binding rules | Does not replace a SOAP endpoint or SOAP client transport |
| **JAXB API/runtime** | Marshals/unmarshals XML ↔ Java objects | Does not resolve WSDL operations or handle WS-Security |
| **WSDL** | Describes service, operations, messages, bindings, and endpoints | Is not a Java business implementation class |
| **Spring-WS** | Receives/sends SOAP, routes endpoints, runs interceptors and SOAP Faults | Does not automatically XSD-validate every payload |

Generating JAXB **from XSD** differs from generating a full SOAP client **from WSDL**. WSDL-to-Java tools can generate additional service/port/proxy artifacts alongside JAXB types, whereas standalone XJC handles only the XML Schema contract.

## 2. XSD Example: Order Query Contract

Suppose a partner sends `GetOrderRequest` to fetch order status. File `src/main/resources/xsd/orders.xsd`:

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

In this schema:

- `GetOrderRequest` and `GetOrderResponse` are **global elements** in the `urn:example:orders:v1` namespace.
- Local elements `orderId` and `status` also belong to that namespace because `elementFormDefault="qualified"`.
- `OrderStatusType` restricts `status` to three values; JAXB typically generates a corresponding enum.
- `xs:sequence` requires `orderId` to appear before `status` in the response.

Schema-valid request payload:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1024</ord:orderId>
</ord:GetOrderRequest>
~~~

Replacing the prefix `ord` with `o` does not change the QName as long as the namespace URI is the same; however, omitting the namespace on `orderId` or switching namespace v1 to v2 makes the XML invalid against the example schema.

## 3. What Does a Single JAXB Code Generation Pass Produce?

Depending on the XJC version, schema structure, and binding customizations, the output may look like:

~~~text
target/generated-sources/jaxb/
└── org/example/orders/v1/
    ├── GetOrderRequest.java
    ├── GetOrderResponse.java
    ├── OrderStatusType.java
    ├── ObjectFactory.java
    └── package-info.java
~~~

The path and package names above are **illustrative only**; XJC has rules for deriving packages from namespaces and can be configured with different package names. Do not infer the package solely from the XSD folder name or the `ord` prefix.

### Payload Class

A class generated from `GetOrderRequest` might resemble this abbreviated example:

~~~java
// ILLUSTRATION of XJC output; do not edit generated files directly.
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "", propOrder = {"orderId"})
@XmlRootElement(name = "GetOrderRequest")
public class GetOrderRequest {
    @XmlElement(required = true)
    protected String orderId;

    public String getOrderId() { return orderId; }
    public void setOrderId(String value) { this.orderId = value; }
}
~~~

The annotations show how JAXB knows the **element name**, **field order**, and **access strategy**. The namespace of root and local elements can also be declared through `package-info.java`:

~~~java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "urn:example:orders:v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED)
package org.example.orders.v1;
~~~

Do not copy the illustrative class as "standard code": whether XJC generates `@XmlRootElement`, `@XmlElementRef`, or `JAXBElement` depends on the XSD's elements and types. **The actual generated file is the binding result of the specific tool and schema.**

### Enum Generated from Enumeration

XJC can map `OrderStatusType` to an enum:

~~~java
@XmlType(name = "OrderStatusType")
@XmlEnum
public enum OrderStatusType {
    PENDING, CONFIRMED, CANCELLED
}
~~~

The example assumes Jakarta JAXB annotations are imported. Constant names and extra annotations depend on the generator; if an XML value is not a valid Java identifier, the tool can use `@XmlEnumValue` to preserve the original XML value.

### `ObjectFactory` and `package-info.java`

- **`ObjectFactory`** typically holds factory methods and may contain `@XmlElementDecl` annotations to describe **global XML elements** using `JAXBElement<T>`.
- **`package-info.java`** may contain `@XmlSchema` to define the default namespace and qualified/unqualified rules for classes in the package.
- **Separate type classes** are generated for named complex/simple types; a global element referencing a named type is sometimes represented via `JAXBElement<T>` instead of a class annotated with `@XmlRootElement`.

Therefore, if `@XmlRootElement` is absent on a type class, do not manually add annotations to generated files; check `ObjectFactory` and the marshalling approach required by the schema.

## 4. Choosing the Right JAXB Ecosystem for Your Spring Version

There are two Java namespace families that are easy to confuse:

| Common Stack | JAXB API in Java Code | Code Generation Tool Direction |
| --- | --- | --- |
| Legacy Java EE / Jakarta EE apps, many Spring Boot 2 projects | `javax.xml.bind.*` | Compatible `javax`-based XJC/JAXB API and runtime |
| Modern Jakarta apps, many Spring Boot 3 and Spring Framework 6 projects | `jakarta.xml.bind.*` | Compatible `jakarta`-based XJC/JAXB API and runtime |

**Do not mix these two ecosystems.** Generated code containing `javax.xml.bind.annotation.*` annotations does not become Jakarta JAXB merely by changing the runtime dependency to `jakarta.xml.bind-api`. Conversely, a Spring-WS endpoint on the Jakarta stack may fail to map classes generated by an older Javax XJC.

Since JDK 11, JAXB/XJC are **no longer bundled with the JDK** as some Java 8 projects relied upon. Explicitly declare the **plugin/code-generation tool** at build time and the matching **JAXB API + runtime** at application runtime. Do not rely on a preinstalled `xjc` in `JAVA_HOME/bin`.

### Maven Dependencies for a Jakarta Application

Example dependency declaration (versions may be managed by the project's dependency management):

~~~xml
<dependencies>
    <dependency>
        <groupId>jakarta.xml.bind</groupId>
        <artifactId>jakarta.xml.bind-api</artifactId>
    </dependency>
    <dependency>
        <groupId>org.glassfish.jaxb</groupId>
        <artifactId>jaxb-runtime</artifactId>
    </dependency>
</dependencies>
~~~

This snippet assumes a BOM/parent provides the versions. Without dependency management, Maven requires explicitly pinning compatible versions. **Runtime dependencies do not generate classes from XSD**; a dedicated code generation plugin is required.

## 5. Automating Code Generation in Maven: Implementation Principles

A reliable build configuration must define:

1. **Inputs:** The root XSD and all of its imports/includes; avoid picking up unrelated schemas outside the contract.
2. **Tool versions:** Plugin and XJC versions compatible with the application's Jakarta/Javax runtime.
3. **Output:** A generated sources directory under `target/` or an equivalent build output folder.
4. **Execution phase:** Run before `compile`, such as the `generate-sources` phase.
5. **Reproducibility:** After `clean` and when running on CI, the same contract and configuration must produce the expected code.

Example for a **Jakarta JAXB** project using Maven and the JAXB Tools XJC plugin family:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.jvnet.jaxb</groupId>
      <artifactId>jaxb-maven-plugin</artifactId>
      <version>4.0.8</version>
      <executions>
        <execution>
          <id>generate-jaxb-contract</id>
          <phase>generate-sources</phase>
          <goals>
            <goal>generate</goal>
          </goals>
          <configuration>
            <schemaDirectory>src/main/resources/xsd</schemaDirectory>
            <schemaIncludes>
              <include>orders.xsd</include>
            </schemaIncludes>
            <generateDirectory>
              ${project.build.directory}/generated-sources/jaxb
            </generateDirectory>
          </configuration>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

This is an **illustrative configuration for a specific plugin family and pinned version**; the plugin, parameters, and XJC version should be checked against the documentation for the version your project uses before adopting it in a production pipeline. This example selects only the **root XSD `orders.xsd`**; schemas included or imported by the root must be resolved by the tool via `schemaLocation` or a resolver. Do not generate the same definitions multiple times just because they appear across multiple dependent XSDs.

When the plugin registers `target/generated-sources/jaxb` in compile source roots, Maven compiles the generated classes during the compile phase. Verify this via build output or your IDE; never copy generated files manually into `src/main/java` just to make the IDE "see" the classes.

In some projects, setting a **single default package for all schemas** lumps different namespaces into one package and can cause class name collisions. When a schema spans multiple namespaces, prefer letting the tool derive package mappings per namespace or using a controlled binding file (`.xjb`).

### Running the Build and Knowing What Must Appear

In the Maven project directory (illustrative commands, not executed in this lesson):

~~~bash
mvn clean generate-sources
mvn test
~~~

After `generate-sources`, verify that Java files were generated in the configured directory, contain annotations from the correct JAXB family, and are included on the compilation classpath. When XJC reports missing XSD dependencies, fix the **schemaLocation, base URI, or resolver/catalog**; do not change the contract's `targetNamespace` just to bypass file-loading errors.

> **Boundary of responsibility:** Human-authored source code lives in `src/main/java`; XJC-generated code lives in the generated sources directory. This separation lets you safely delete and recreate generated output via `clean`.

## 6. Mapping XML Schema to Java: Rules to Watch

| XSD | Common Java Type | Points to Verify |
| --- | --- | --- |
| `xs:string` | `String` | Patterns, lengths, and enumerations do not automatically enforce all business checks |
| `xs:int`, `xs:long` | Java primitive or wrapper | Optional/nillable and bindings can influence the choice |
| `xs:decimal` | `BigDecimal` | Use exact decimal types for money; never cast arbitrarily to `double` |
| `xs:dateTime` | `XMLGregorianCalendar` by common default | Timezones, XML lexical form, and custom bindings to `java.time` |
| `xs:boolean` | `boolean` or `Boolean` | Distinguish "absent" from `false` when the schema permits omission |
| `xs:base64Binary` | `byte[]` or type determined by binding/attachment | Watch large payloads and MTOM if applicable |
| `xs:enumeration` | `enum` or other mapping depending on structure | Legacy clients may not recognize newly added enum values |
| `maxOccurs="unbounded"` | `List<T>` | Often a live list; a setter for the entire list may not exist |
| `xs:choice` | Multiple binding variants like `JAXBElement`/`@XmlElements` | Verify all valid branches |
| `minOccurs="0"` and `nillable` | Nullable field or `JAXBElement<T>` | **Absent**, **nil**, and **empty** are not synonymous |

Generated classes only reflect part of the constraints. For instance, `orderId` uses `String` even if the XSD defines `xs:pattern`; calling `setOrderId("invalid")` **does not throw an error immediately by default**. To guarantee outgoing XML conforms to XSD, configure schema validation and tests.

### JAXB Lists Are Usually Live Lists

With `maxOccurs="unbounded"`, XJC typically generates a getter like:

~~~java
// Illustration of generated style:
public List<OrderItem> getItem() {
    if (item == null) {
        item = new ArrayList<>();
    }
    return this.item;
}
~~~

Callers add elements via `request.getItem().add(item)`, rather than expecting a `setItem(List<...>)` setter which is not always generated. Because it returns a directly mutable list, avoid sharing a mutable JAXB object across multiple requests or threads.

### Absent, Nil, and Empty

These three cases can differ:

~~~xml
<!-- 1. Element omitted -->

<ord:note xmlns:ord="urn:example:orders:v1"/>

<ord:note xmlns:ord="urn:example:orders:v1"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:nil="true"/>
~~~

- **Absent:** valid when the declaration allows omission (such as `minOccurs="0"`).
- **Empty:** the element is present with empty content; may be valid or invalid depending on the data type.
- **Nil:** the element is present and marked nil; only valid when `nillable="true"` is declared.

If the application must distinguish all three states, inspect the exact XJC/JAXB mapping generated (which may require `JAXBElement<T>` with its nil flag). Do not treat every Java `null` as representing the same XML form across every schema.

## 7. Generated Packages, Namespaces, and `ObjectFactory`

A project may require multiple XSD namespaces:

~~~text
urn:example:orders:v1       → ...orders.v1
urn:example:common:v1       → ...common.v1
urn:example:billing:v1      → ...billing.v1
~~~

When the root XSD uses `xs:include` (same namespace) or `xs:import` (different namespace), XJC must see the **entire dependency graph**. The tool may generate multiple Java packages; **the Java package is not the XML QName**. You can change Java package names while preserving XML namespaces if bindings are properly configured and generated classes retain the right metadata.

### When `@XmlRootElement` Is Missing

For a named complex type bound to a global element, the tool may generate a class describing the type and a factory method for the global element. In that case, you must marshal **`JAXBElement<T>`**:

~~~java
// Illustration for schemas/toolchains generating the corresponding factory.
ObjectFactory factory = new ObjectFactory();
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-1024");

JAXBElement<GetOrderRequest> root =
        factory.createGetOrderRequest(request);
marshaller.marshal(root, outputStream);
~~~

Do not assume every XSD generates a factory method with that exact name. Inspect the **actual `ObjectFactory`**. If the class already has an appropriate `@XmlRootElement`, you can marshal the class directly. The goal is to ensure the root element is emitted with the correct **QName**, not to force the generator into one preferred Java shape.

### Using `.xjb` Files for Customizations Instead of Editing Generated Java

When you need to change Java package names, resolve property names colliding with Java keywords, or map date/time types, consider an **external binding file**. Binding rules should be stored, reviewed, and versioned alongside the XSD, with the plugin configured to read that file before code generation.

Points for caution:

- Binding file syntax and namespaces differ between legacy `javax` JAXB/XJC and modern Jakarta versions.
- Package or property name customizations **must not silently alter the QName** of the published contract.
- With two schemas in different namespaces, forcing them into the same package can cause collisions for `ObjectFactory`, `package-info`, or class names.
- When changing code generation tools, test the generated code, runtime XML, and compatibility—not just whether Java compiles.

## 8. Integrating JAXB Classes with a Spring-WS Endpoint

Suppose the JAXB classes have been generated from the XSD in Section 2 and the Spring-WS endpoint is configured to support JAXB payloads:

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
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(orderService.findStatus(request.getOrderId()));
        return response;
    }
}
~~~

Here:

1. `@PayloadRoot` matches the method by the **namespace + local name of the root XML element inside the SOAP Body**, not by the Java package.
2. JAXB binding turns the request payload into a Java object for the endpoint to handle.
3. The business service determines the order status, decoupled from the generated JAXB classes.
4. The response is marshalled into XML according to the schema and JAXB configuration; the application must ensure valid data, not merely that setters succeed.

This snippet is abbreviated: it omits dependencies, imports for generated classes, schema validation config, servlet setup, WSDL, SOAP Faults, and security interceptors.

### JAXB Does Not Replace WSDL

Even when XML is produced by `GetOrderRequest`, clients still need to know the **operation and SOAP binding**, `SOAPAction` if required by the contract, endpoint URL, SOAP version, and security headers. Those details belong to **WSDL and integration policies**, which cannot be fully generated by XJC from a standalone XSD.

## 9. Using `Jaxb2Marshaller` in a SOAP Client

Spring-WS provides `Jaxb2Marshaller` to integrate JAXB into Spring. Example in a Jakarta application with the generated package `org.example.orders.v1`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class SoapClientConfig {
    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.orders.v1");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersTemplate(Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setDefaultUri("https://partner.example.org/soap/orders");
        return template;
    }
}
~~~

`setContextPath` works well when the generated package includes JAXB metadata such as `ObjectFactory`. If scanning packages or multiple namespaces, configure the exact packages/classes the runtime recognizes; never set the context path to an XSD namespace URI, as the two concepts are completely different.

Sending a request (assuming the generated root uses `@XmlRootElement`):

~~~java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-1024");

GetOrderResponse result = (GetOrderResponse)
    ordersTemplate.marshalSendAndReceive(request);
~~~

If the root must be represented with `JAXBElement`, construct the request via `ObjectFactory` and handle the response type according to the actual binding; the returned Java type may be `JAXBElement<GetOrderResponse>`. When SOAP 1.1 requires `SOAPAction`, pass the appropriate callback (such as `SoapActionCallback`) per the WSDL.

**`WebServiceTemplate` handles sending SOAP, while JAXB handles the XML payload**; both require dedicated security and transport configuration for services using TLS/mTLS, WS-Security, timeouts, or certificates.

## 10. Rules for Managing Generated Sources

This is the core principle of the lesson:

> **Never directly edit Java files generated by XJC.** Every contract change must start in the XSD or binding configuration, followed by regenerating the code.

Typical directory layout:

~~~text
project/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── resources/xsd/orders.xsd
│   │   └── java/org/example/service/OrderService.java
│   └── test/
│       └── ...
└── target/
    └── generated-sources/jaxb/...  # Build-generated; do not edit manually
~~~

**Files to version control:** Source XSD/WSDL, bindings (`.xjb`) if any, build plugins/configs, hand-written Java code, tests, and verified SOAP XML samples. **The `target/` output folder:** typically a build artifact, not committed.

### Whether to Commit Generated Code?

| Strategy | Benefit | Risks / Controls |
| --- | --- | --- |
| **Do not commit generated Java** (preferred when builds regenerate reliably) | Avoids noisy diffs and XSD-to-Java mismatches | CI must have plugins/dependencies; every developer must be able to generate |
| **Commit generated Java** when distribution/toolchain constraints exist | Consumers do not need to run XJC to use the sources | Must have a regeneration workflow and diff checks; prevent manual edits |
| **Publish a dedicated model JAR** containing JAXB classes | Multiple applications share the same versioned artifact | Manage API versions, JAXB runtime, and XML namespaces; never share v1/v2 carelessly |

There is no single policy for every organization. However, if you commit generated code, you must establish an **authoritative workflow**: who modifies XSDs, how regeneration runs, tool versions, and a CI check verifying generated code is not out of sync.

### Separating the JAXB Model from the Domain Model

JAXB classes typically have mutable getters/setters, XML annotations, and structures tied directly to a partner's schema. Do not let these classes spread across the system as domain models or REST DTOs.

Example:

~~~text
SOAP XML
    ↓ JAXB unmarshal
GetOrderRequest (generated contract model)
    ↓ adapter / validation
GetOrderQuery (application DTO)
    ↓ service
Order (domain model)
    ↓ response mapper
GetOrderResponse (generated contract model)
    ↓ JAXB marshal
SOAP XML
~~~

When a partner adds an optional field to the SOAP response, the adapter can be updated while business algorithms and internal APIs do not necessarily have to change. This is especially valuable when an enterprise maintains multiple SOAP contract versions in parallel.

## 11. Code Regeneration Workflow When XSD Changes

When the contract is updated, do not open generated classes to tweak annotations or setters:

1. **Identify changes in XSD/WSDL**: QName changes, added elements, type changes, enum updates, or nillable/optional changes.
2. **Assess compatibility** with existing clients; catch breaking contract changes before codegen.
3. **Update the XSD and binding files** through the approval workflow; ensure all `xs:include`/`xs:import` references resolve.
4. **Run a clean generation** with the pinned toolchain (JDK, plugin, XJC) instead of mixing old and new code.
5. **Inspect the generated diff**: class names, namespaces, `ObjectFactory`, `@XmlType(propOrder)`, enums, Java types, and nullability.
6. **Update hand-written adapter/service code** to accommodate contract changes; do not edit files under `target/generated-sources`.
7. **Test actual XML and client compatibility**, then version/publish alongside the XSD/WSDL.

### Avoiding "Orphaned" Files After Renaming Types

Suppose XSD v1 generates `OldOrderType.java`, and v2 renames it to `OrderType.java`. If XJC writes into the existing directory without clearing old output, `OldOrderType` may remain on disk and still compile even though the new contract no longer has that type.

Therefore, pipelines should generate into a **clean output** or intentionally use the plugin's clear-output option. Never accidentally wipe directories containing hand-written code. Running `mvn clean generate-sources` in Maven helps catch leftover stale code.

### Even the Same XJC Version Can Depend on the Environment

For reproducible builds, pin:

- JDK/toolchain and Maven wrapper or equivalent build environment.
- Plugin, XJC, and required dependency versions.
- XSD/WSDL files, external binding files, resolvers/catalogs, and import/include paths.
- Package naming settings, character encoding, codegen options, and XJC extension plugins.

When reviewing diffs, watch out for tool-generated headers or timestamps. If the tool supports suppressing timestamps/headers, use that option to keep output stable; verify the exact capability and parameter name for your plugin.

## 12. Multiple Namespaces, Package Collisions, and Version Management

Common scenarios include:

| XSD Change / Characteristic | JAXB Risk | Mitigation |
| --- | --- | --- |
| Two namespaces both define `StatusType` | Name collision if forced into the same package | Separate packages by namespace or use explicit external bindings |
| `xs:include` within the same namespace | Duplicate generation if root and included files are both configured as independent inputs | Generate from root and verify the import/include graph |
| `xs:import` to a shared namespace | Missing classes when schemaLocation/resolver fails to locate dependencies | Package all dependencies and test codegen in a clean environment |
| Changing `urn:example:orders:v1` to v2 | `package-info`/QName and endpoint mappings may change | Manage versions properly; do not alter namespaces arbitrarily |
| Adding an enum value | Clients with old generated enums do not recognize the new value | Test backward compatibility; a v2 contract may be necessary |
| Changing a field from required to optional or nillable | Java type/`JAXBElement` and marshalling behavior may shift | Test absent/nil/empty cases; update mappers |
| Changing XML type `xs:decimal` to `xs:double` | Loss of precision for monetary values | Review the contract and business rules |

Avoid "manually adding annotations to generated classes so the client works" as a workaround. QName errors must be fixed in the XSD, binding, toolchain, or appropriate adapter, followed by **regeneration and verification**.

## 13. Schema Validation, JAXB Testing, and SOAP Interoperability

**Successful JAXB unmarshalling does not mean the XML is valid against the XSD.** By default, many unmarshalling setups do not enforce all schema constraints. A class with `@XmlElement(required = true)` does not guarantee setters will reject `null`.

With JAXB directly, you can configure the `Unmarshaller` with a `Schema`:

~~~java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Unmarshaller;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import java.nio.file.Path;

public class JAXBValidationExample {
    public static Object read(Path schemaPath, Path xmlPath) throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        // Illustrates a standalone schema without xs:include/xs:import
        // requiring access to external resources.
        Schema schema = factory.newSchema(schemaPath.toFile());
        JAXBContext context = JAXBContext.newInstance(
                "org.example.orders.v1");
        Unmarshaller unmarshaller = context.createUnmarshaller();
        unmarshaller.setSchema(schema);

        // For untrusted input, parse using SAX/StAX/DOM configured
        // against XXE, and enforce payload size limits.
        return unmarshaller.unmarshal(xmlPath.toFile());
    }
}
~~~

This is a **conceptual** example reading an XML file in a controlled environment—not a production parser for untrusted payloads. For schemas with includes/imports, use a resolver/catalog or appropriately scoped access to load trusted dependencies rather than opening arbitrary external URLs. For untrusted input, harden the actual parser reading the XML (blocking DOCTYPE, external entities, DTDs) and limit payload size and processing cost. Also configure the `Marshaller` or a schema-validating interceptor if you want to validate **outgoing** XML.

### Recommended Test Matrix

| Category | Example | Objective |
| --- | --- | --- |
| **Codegen** | XJC runs from root XSD in a clean build | Generates all classes, `ObjectFactory`, and package metadata |
| **Marshal** | Java request `ORD-1024` → XML | Root QName, namespace, and element order match XSD |
| **Unmarshal** | Sample XML → `GetOrderRequest` | Values are read accurately |
| **Round trip** | Object → XML → Object | No data loss; do not substitute round-trip tests for schema validation |
| **Invalid schema** | Missing `orderId`, `status=UNKNOWN`, v2 namespace | Validator rejects the payload |
| **Optional/nil** | Absent `note`, `note/`, `xsi:nil="true"` | Java binding distinguishes them correctly if required by the contract |
| **Multi-namespace** | Payload references types from imported XSDs | QNames and generated packages are correct |
| **SOAP endpoint** | `MockWebServiceClient` sends SOAP Body | Dispatches to the right `@PayloadRoot`, produces valid response/Fault |
| **SOAP client** | `MockWebServiceServer` inspects request | Marshals properly, includes `SOAPAction` when needed, handles response/Fault |
| **Interop** | Java and .NET/ESB clients generated from published WSDL | All parties interpret XML and SOAP bindings identically |
| **Security** | Signed SOAP Body, invalid certificate, tampered header | WS-Security interceptors enforce policy; JAXB does not break signatures |

Do not rely strictly on byte-by-byte XML comparison, because prefixes and attribute ordering do not always determine XML equivalence. Compare **QNames, values, schema validation results, and runtime behavior**. Specifically, SOAP signatures require canonicalization standards and matching WS-Security policies—never reduce verification to plain string comparison.

## 14. Performance and Safety When Using JAXB-Generated Classes

- **`JAXBContext`** is typically expensive to create and can be reused safely with proper control. `Marshaller` and `Unmarshaller` instances are normally **not thread-safe**; create separate instances per thread/transaction or use an appropriate pooling/factory mechanism.
- **Generated classes are usually mutable**. Never hold a request object as a singleton and reuse it across concurrent SOAP requests.
- **Large XML payloads** can incur high memory overhead when constructing object graphs; enforce size limits, consider attachments/MTOM, and harden parsers.
- **Data from external XML is untrusted**. XSD validation, safe schema/DTD resolvers, and business validation are separate defense layers.
- **WS-Security** is handled by the SOAP security stack/interceptors (such as WSS4J where applicable), not by JAXB annotations. When signing or encrypting, finalize the SOAP message content before applying security steps.
- **TLS/mTLS certificates** and SOAP message signing certificates are separate operational/security configurations; generated Java models neither store private keys nor replace truststores.

When upgrading the JAXB runtime, plugins, or XJC toolchains, test end-to-end from schemas to live SOAP messages. Compatibility at the Java method-signature level is **not enough** to guarantee XML contract and WS-Security compatibility.

## 15. Common Errors and Diagnostic Approach

| Symptom | Possible Cause | First Check |
| --- | --- | --- |
| `package jakarta.xml.bind.annotation does not exist` | Missing Jakarta JAXB API at compile time | Dependency management / API runtime |
| `package javax.xml.bind.annotation does not exist` | Generated classes belong to Javax while the app uses Jakarta | XJC version and Spring/JAXB stack in use |
| `JAXBException: class ... is not known to this context` | Context path/packages/classes exclude generated types | `ObjectFactory`, `@XmlRegistry`, `JAXBContext`, and marshaller config |
| `unable to marshal ... missing @XmlRootElement` | Class does not directly define a global root element | Use `ObjectFactory`/`JAXBElement` with the proper QName |
| `Cannot find the declaration of element ...` | XML root has the wrong namespace or schema failed to load dependencies | Runtime QName, root XSD, and imports/includes |
| `Two declarations cause a collision in the ObjectFactory class` | XSD structure causes duplicate factory/package names | Binding customizations and schema namespaces |
| Generated code still retains classes deleted from XSD | Generation output directory was not cleaned | Clean the generated directory and rerun codegen |
| Code compiles, but `@PayloadRoot` fails to dispatch | Payload namespace/localPart differs from endpoint mapping | SOAP Body QName vs. XSD and `@PayloadRoot` |
| JAXB marshals unexpected `xsi:nil` | Optional/nillable or `JAXBElement` handled incorrectly | XSD declaration, binding code, and XML tests |
| Partner client rejects response with new enum | XSD changed enum; legacy client is incompatible | Contract versioning and interop testing |
| Generation succeeds locally, but CI reports missing XSD | Relies on absolute paths, catalogs, or uncommitted files | Schema graph and input artifact sources |

### Easily Avoidable Mistakes

1. **Editing generated Java and committing it:** the next generation run overwrites it; change the contract or external binding and regenerate instead.
2. **Generating Java from a new XSD while publishing an old WSDL:** clients generated from the WSDL will mismatch actual server payloads.
3. **Forcing all namespaces into a single package:** invites name collisions and confusing mappings.
4. **Mixing `javax` and `jakarta`:** annotations and serializers belong to different stacks.
5. **Assuming `@XmlElement(required=true)` provides full validation:** always enforce XSD and business rules explicitly.
6. **Treating XJC as a SOAP client:** XJC only generates XML models; SOAP transport and bindings require a proper client stack.
7. **Assuming getter/setter unit tests guarantee compatibility:** verify over-the-wire XML, SOAP bindings, Faults, and security.

## 16. Self-Check Practical Exercise

Using `orders.xsd` from Section 2, perform the following steps in a small Maven project configured with the right JAXB generation:

1. Configure XJC to read `orders.xsd` and generate Java into `target/generated-sources/jaxb`; inspect which files were created and distinguish `ObjectFactory` from `package-info.java`.
2. Inspect the generated class for `GetOrderRequest`: where does the root QName come from? When is `JAXBElement<GetOrderRequest>` needed?
3. Write a snippet to marshal a request and unmarshal a response; verify `orderId` and `status` preserve their values.
4. Modify the `OrderStatusType` enum by adding `REFUNDED` in the XSD, run a clean codegen, and inspect the generated diff. Explain why legacy clients can be affected even though the Java server compiles.
5. Add an optional `note` element and test the three forms: absent, empty, and nil (if allowed by XSD configuration). Verify Java binding and marshalled XML.
6. Change namespace `urn:example:orders:v1` to `urn:example:orders:v2` in an isolated test branch; inspect what changes in `package-info`, root QName, endpoint `@PayloadRoot`, and WSDL.
7. Intentionally generate Javax code and use it in a Jakarta application; document the error and how to fix it by selecting the right toolchain rather than manually editing annotations.
8. Add an `xs:import` to a finance namespace; ensure XJC resolves the dependency in a clean CI build without generating duplicate class names.
9. Test requests through a Spring-WS endpoint and SOAP client, including SOAP Faults, WS-Security if required by the contract, and XML schema validation.

## 17. Rules for Applying This in a Spring Web Services Project

A contract-first SOAP project remains maintainable long-term if it preserves this chain of responsibility:

~~~mermaid
flowchart TD
    A["Versioned XSD/WSDL<br/>+ optional binding files"] --> B["Version-pinned XJC<br/>generated Java in build output"]
    B --> C["JAXB model<br/>correct QNames and types"]
    C --> D["Application adapter / service"]
    D --> E["Spring-WS endpoint / client"]
    E --> F["Contract-tested SOAP XML<br/>Fault + security + interop"]
    F -->|"Mismatch detected"| A
~~~

**XSD/WSDL is the published contract, while XJC-generated Java is an artifact of the build process.** Version-control the generation inputs and configuration, regenerate code whenever the contract changes, test real XML payloads, and keep business code outside generated classes. That is how to apply JAXB effectively to build **SPRING_WEB_SERVICES** services with stable SOAP endpoints and clients, accurate SOAP Fault handling, interceptors, and WS-Security/certificate policies, while minimizing contract drift across enterprise systems.
