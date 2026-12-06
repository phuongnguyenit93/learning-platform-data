# Extracting Data Models from Schemas Inside WSDL

## 1. Context: WSDL Describes the Service, XSD Describes the Data, JAXB Creates the Java Model

In a **contract-first** **Spring Web Services (Spring-WS)** project, the provider publishes a WSDL for partners. Consumers need to build SOAP requests, read responses, and convert business XML elements into Java objects. Writing all Java classes by hand makes it easy for development teams to mistype element names, namespaces, requiredness, or field ordering relative to the contract.

The standard solution is to **generate the JAXB model from the XML Schema (XSD)** embedded in or referenced by the WSDL. The JAXB schema compiler tool, commonly known as **XJC**, reads `xs:element`, `xs:complexType`, and `xs:simpleType` definitions and produces annotated Java code for *marshalling* (Java → XML) and *unmarshalling* (XML → Java).

**Distinguish three tasks:**

1. **Read the WSDL** to learn the operations, messages, SOAP bindings, and endpoint URL.
2. **Extract the schema from `wsdl:types`** and compile the **XSD** into a JAXB model.
3. **Use the model in Spring-WS** with `Jaxb2Marshaller` and `WebServiceTemplate` or with an `@Endpoint`.

XJC focuses on the **XML data model**. It does not turn WSDL operations into a SOAP client with HTTP sending logic, `SOAPAction`, authentication, timeouts, or SOAP Fault handling. Other WSDL-to-Java tools can generate client stubs too, but that is a different workflow.

Within the `SPRING_WEB_SERVICES` module, this knowledge directly connects XSD/WSDL design, JAXB mapping, and building SOAP endpoints/clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing all depend on accurate QNames and message structures.

### Expected Learning Outcomes

After this lesson, you will be able to:

- Identify XSDs that are **inline** or **imported** from `wsdl:types`.
- Distinguish global XML elements from named types and their corresponding Java artifacts.
- Extract/prepare schemas and resolve `xs:import`/`xs:include` dependencies to run XJC.
- Recognize `ObjectFactory`, `JAXBElement`, `package-info.java`, `@XmlElement`, and `@XmlType`.
- Plug generated JAXB models into `Jaxb2Marshaller`/`WebServiceTemplate`.
- Verify XML marshalling/unmarshalling against the XSD and WSDL, including namespaces and version mismatches.

## 2. Flow Model from WSDL to Java Objects

```mermaid
flowchart TD
    A["Partner's WSDL 1.1"] --> B["wsdl:types"]
    B --> C{"Where is the schema?"}
    C -->|"inline xs:schema"| D["Extract root schema, preserve QNames"]
    C -->|"xs:import / schemaLocation"| E["Fetch XSDs and dependencies"]
    D --> F["Valid and complete XSD set"]
    E --> F
    F --> G["JAXB XJC or Maven plugin"]
    G --> H["Java model + ObjectFactory + package-info"]
    H --> I["Jaxb2Marshaller"]
    I --> J["Spring-WS WebServiceTemplate / @Endpoint"]
    A --> K["Read wsdl:binding and soap:address"]
    K --> J
```

WSDL contains **multiple layers of information**:

| Location | Function | Does It Directly Determine the JAXB Model? |
| --- | --- | --- |
| `wsdl:types` / `xs:schema` | Defines elements, types, attributes, constraints | **Yes**, the primary source for XJC |
| `wsdl:message` / `wsdl:part` | References element or data type names used in messages | Used to know which **root** an operation uses |
| `wsdl:portType` / `wsdl:operation` | Operation names and logical input/output/fault | Does not directly create fields on Java data classes via XJC |
| `wsdl:binding` | SOAP version, transport, style/use, `SOAPAction` | Used to configure the SOAP client/endpoint, not XSD rules |
| `wsdl:service` / `soap:address` | Service URL | Does not determine the Java model |

For example, `GetOrderRequestType` having an `orderId` comes from the XSD. The operation name `GetOrder` and address `https://.../ws` do not make XJC add Java fields.

## 3. Example WSDL 1.1 Containing an XSD Directly Inside `wsdl:types`

Suppose the order service exposes a `GetOrder` operation. The integration team receives a self-contained WSDL like the following (`localhost` is used solely for illustration).

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:tns="urn:example:orders:v1"
    name="OrdersService"
    targetNamespace="urn:example:orders:v1">

    <wsdl:types>
        <xs:schema
            targetNamespace="urn:example:orders:v1"
            elementFormDefault="qualified"
            xmlns:tns="urn:example:orders:v1">

            <xs:simpleType name="OrderStatusType">
                <xs:restriction base="xs:string">
                    <xs:enumeration value="CREATED"/>
                    <xs:enumeration value="SHIPPED"/>
                    <xs:enumeration value="CANCELLED"/>
                </xs:restriction>
            </xs:simpleType>

            <xs:complexType name="GetOrderRequestType">
                <xs:sequence>
                    <xs:element name="orderId" type="xs:string"/>
                </xs:sequence>
            </xs:complexType>

            <xs:complexType name="GetOrderResponseType">
                <xs:sequence>
                    <xs:element name="orderId" type="xs:string"/>
                    <xs:element name="status" type="tns:OrderStatusType"/>
                </xs:sequence>
            </xs:complexType>

            <xs:element name="GetOrderRequest"
                        type="tns:GetOrderRequestType"/>
            <xs:element name="GetOrderResponse"
                        type="tns:GetOrderResponseType"/>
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

    <wsdl:portType name="OrdersPortType">
        <wsdl:operation name="GetOrder">
            <wsdl:input message="tns:GetOrderInput"/>
            <wsdl:output message="tns:GetOrderOutput"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="OrdersSoap11Binding"
                  type="tns:OrdersPortType">
        <soap:binding
            style="document"
            transport="http://schemas.xmlsoap.org/soap/http"/>
        <wsdl:operation name="GetOrder">
            <soap:operation
                soapAction="urn:example:orders:v1:GetOrder"/>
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
            <soap:address location="http://localhost:8080/ws"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

### 3.1. Which Parts Must Be Read to Build the Model?

In the WSDL above, the primary container of data type definitions is:

```xml
<wsdl:types>
    <xs:schema targetNamespace="urn:example:orders:v1"
               elementFormDefault="qualified">
        <!-- xs:simpleType, xs:complexType, xs:element -->
    </xs:schema>
</wsdl:types>
```

The `wsdl:types` section can contain **multiple** `xs:schema` elements across different namespaces. Seeing a single `wsdl:definitions` does not mean there is only one schema.

In this schema section:

- `OrderStatusType` is a **named simple type**; it can generate a Java enum under default bindings.
- `GetOrderRequestType` and `GetOrderResponseType` are **named complex types**; XJC can generate Java classes with the corresponding fields.
- `GetOrderRequest` and `GetOrderResponse` are **global elements**, binding the XML root name to the declared type.

In `wsdl:part element="tns:GetOrderRequest"`, the WSDL states that the operation input uses the **element** `{urn:example:orders:v1}GetOrderRequest`. It does not point to `GetOrderRequestType`. That detail is crucial when marshalling the root with JAXB.

### 3.2. XSD Is the Schema, While `wsdl:types` Is Just a Container

You cannot pass the entire WSDL file above into XJC as an ordinary XSD and expect it to act as a standalone schema: the root element of a WSDL is `wsdl:definitions`, whereas a normal XSD requires `xs:schema` as its root.

There are two technical approaches:

1. **Recommended for contract-first with Spring-WS**: extract the `xs:schema` blocks, preserve all namespace declarations and dependencies, save them as XSD files, and run JAXB XJC.
2. **Tools with WSDL support**: use the WSDL-input mode of certain compilers/plugins, if your tool version supports it and has been tested. Even then, the tool still extracts actual data models from the schema inside the WSDL. WSDL-specific flags are not guaranteed to exist in every XJC distribution.

This lesson focuses on the **WSDL → XSD → JAXB** path because it keeps the contract transparent and avoids unnecessary dependencies on SOAP proxy generators.

## 4. Extracting an Inline Schema into a Compilable XSD File

Suppose you save the schema from `wsdl:types` to `src/main/resources/xsd/orders.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="CREATED"/>
            <xs:enumeration value="SHIPPED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
            <xs:element name="status" type="tns:OrderStatusType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetOrderRequest"
                type="tns:GetOrderRequestType"/>
    <xs:element name="GetOrderResponse"
                type="tns:GetOrderResponseType"/>
</xs:schema>
```

**This is a valid standalone XSD file** matching the earlier inline schema. When XJC runs successfully on this file, the generated Java classes represent the data exchanged for `GetOrder`.

### 4.1. What Must Be Preserved During Extraction

| Attribute / Declaration | Why Must It Not Be Changed Arbitrarily? |
| --- | --- |
| `targetNamespace` | Determines the namespace of global elements/types |
| `xmlns:...` used in `type`/`ref`/`base` | Ensures referenced QNames resolve accurately |
| `elementFormDefault`, `attributeFormDefault` | Determines namespaces of local elements/attributes |
| `minOccurs`, `maxOccurs`, `nillable` | Occurrence rules and nil representation |
| `xs:sequence`, `xs:choice`, `xs:all` | Structure/ordering and data choice rules |
| `xs:restriction` / `xs:extension` | Value constraints or type inheritance |
| `xs:import`, `xs:include`, `schemaLocation` | Inter-schema dependencies that must be resolved |

In particular, **namespace prefixes may be declared on `wsdl:definitions` without being repeated on `xs:schema`**. When extracting a schema into its own XML document, include all required `xmlns:...` declarations on the root schema element. For example, a schema referencing `type="tns:OrderStatusType"` without `xmlns:tns` will fail to resolve that QName.

**Never change `targetNamespace` just to match a Java package.** The XML namespace is part of the contract, whereas the Java package name can be customized via JAXB bindings or compiler flags.

### 4.2. Why Not Copy Only the `xs:complexType` Definitions?

If you copy only:

```xml
<xs:complexType name="GetOrderRequestType">
    <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
    </xs:sequence>
</xs:complexType>
```

while omitting:

```xml
<xs:element name="GetOrderRequest"
            type="tns:GetOrderRequestType"/>
```

then the schema still describes the **type**, but loses the **root element** declaration used by the WSDL. When marshalling the Java object, you may lack the `ObjectFactory` factory method or `JAXBElement` for the root QName. A Spring-WS SOAP client will then struggle to produce the right `GetOrderRequest` on the wire.

Do not assume a type named `GetOrderRequestType` automatically represents an XML element named `GetOrderRequest`: those are two different QNames.

## 5. WSDL Referencing External XSDs: Tracing Dependencies

Not every WSDL embeds a self-sufficient schema. A WSDL can wrap a small schema using `xs:import` to reference external XSDs:

```xml
<wsdl:types>
    <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
        <xs:import namespace="urn:example:orders:v1"
                   schemaLocation="xsd/orders.xsd"/>
    </xs:schema>
</wsdl:types>
```

If the WSDL is fetched from:

```text
https://api.example.org/ws/orders.wsdl
```

a client/tool may resolve the relative path `xsd/orders.xsd` against the WSDL document location, producing an address like:

```text
https://api.example.org/ws/xsd/orders.xsd
```

This URL is only an **example**; actual resolution depends on `schemaLocation` and the processor's resolver accessibility/configuration. If you move WSDL/XSD files to a local folder, verify that relative paths remain valid.

### 5.1. Multi-Namespace Example

Suppose an order schema references `AddressType` from a shared schema:

```xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    xmlns:common="urn:example:common:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:import namespace="urn:example:common:v1"
               schemaLocation="common.xsd"/>

    <xs:complexType name="ShippingType">
        <xs:sequence>
            <xs:element name="address" type="common:AddressType"/>
        </xs:sequence>
    </xs:complexType>
</xs:schema>
```

`xs:import` is used when referencing components from a **different** namespace. `xs:include` generally merges schema documents belonging to the **same** namespace (with the additional chameleon schema case for schemas without a `targetNamespace`).

If you run XJC on `orders.xsd` without `common.xsd`, you may get an error stating that type `common:AddressType` cannot be found. That is an **XSD dependency resolution** error, not a JAXB class or SOAP client bug.

### 5.2. Checklist for the Input Schema Set

1. Identify every `xs:schema` inside `wsdl:types`, including multi-namespace setups.
2. Trace `xs:import`, `xs:include`, and any schema references across the document set.
3. Save/package all required XSDs while preserving exact `targetNamespace` and `schemaLocation` values.
4. Ensure each global component has a valid QName with no unintended definition collisions.
5. Check which elements `wsdl:part` actually references; do not generate a model from an auxiliary XSD alone while omitting request/response elements.
6. When pulling from external systems, use only trusted schema sources; prefer versioned/internally stored documents or controlled XML catalogs/resolvers.

In enterprise integration, builds should not depend on live Internet access or a partner's production URL on every run. A version-controlled WSDL/XSD bundle ensures reproducible builds and lowers the risk of out-of-band schema changes.

## 6. Choosing the Right Tool to Generate the JAXB Model

### 6.1. How Do XJC, `wsimport`, and Other WSDL-to-Java Tools Differ?

| Tool / Tool Family | Typical Input | Primary Output | When Appropriate |
| --- | --- | --- | --- |
| **JAXB XJC** | XSD (`.xsd`) | Java classes, enums, `ObjectFactory`, JAXB annotations | When you want Java data models from XML Schema to use with Spring-WS |
| **JAXB Maven/Gradle plugin** | XSDs configured in build | Automatically regenerates JAXB model on every build per config | When you want consistent generated code and version control |
| **JAX-WS `wsimport`** / WSDL-to-Java | WSDL | Can generate service/port proxies, bindings, and JAXB types | When you want JAX-WS-style client stubs; differs from Spring-WS `WebServiceTemplate` |
| **Apache CXF `wsdl2java`** or equivalent | WSDL | Service interfaces/client classes and data types depending on flags | When choosing a CXF/JAX-WS stack or supporting integrations built on them |

Specifically, **Spring Web Services is not JAX-WS**. Spring-WS applications use `@Endpoint`, `@PayloadRoot`, and `WebServiceTemplate`; they do not need service-interface proxies from `wsimport` just to marshal requests.

Some XJC builds include a WSDL-reading mode, which may be an experimental feature. However, to clearly learn how to extract a **model from schemas**, the most controllable approach is to extract or bundle the XSDs properly and run XJC on that XSD set.

### 6.2. JAXB Versions: `javax` vs. `jakarta`

Older projects may use:

```java
import javax.xml.bind.JAXBElement;
import javax.xml.bind.annotation.XmlElement;
```

Modern projects built on Jakarta XML Binding typically use:

```java
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.annotation.XmlElement;
```

These two Java API namespaces **cannot be swapped simply by editing imports in a few files**. You must align compatible **XJC/plugins, JAXB API, JAXB runtime, Spring-WS/Spring Framework versions, and JVM**. On Java 11 or newer, never assume JAXB/XJC are still included in the JDK; normally you must declare the tools and dependencies explicitly in your build.

XML/XSD rules (QNames, global elements, `minOccurs`, `xs:sequence` ordering) do not change based on whether Java code uses `javax` or `jakarta`.

### 6.3. XJC CLI Example

Once a compatible XJC distribution is installed/configured and `orders.xsd` from Section 4 is ready:

```bash
# Create the target directory first using your environment's tool.
mkdir -p target/generated-sources/jaxb

# Run XJC from the installed JAXB toolkit.
xjc -d target/generated-sources/jaxb \
    -p org.example.orders.contract \
    src/main/resources/xsd/orders.xsd
```

The command example uses Unix shell syntax. On Windows, the executable name and directory creation command may vary by distribution, and `xjc` is not necessarily on `PATH`. The `-d` flag points to the target directory; many XJC versions require that directory to already exist. The `-p` flag forces a package for the compiled schema, suitable for single-namespace examples; if the schema set spans multiple namespaces, consider letting the compiler derive package mappings or using a dedicated **binding file** so types from different namespaces are not crammed into one package.

In real builds, **generate into `generated-sources`** and register that directory as a build Java source root (plugins usually handle this). Never edit generated classes directly: the next generation pass will overwrite them.

### 6.4. Automation in Maven/Gradle

In Maven, popular JAXB plugins provide configuration options such as:

```text
schemaDirectory / sources:  XSD directory or file list
bindingDirectory:            .xjb files if customizing names/packages
generateDirectory:           target/generated-sources/...
episode/output:              related metadata when splitting modules (tool-specific)
```

**Option names, `groupId`, `artifactId`, and plugin versions depend on the chosen plugin.** There is no single Maven XJC syntax supported universally by all JAXB plugins. Before adding configuration to `pom.xml`, check the documentation for your exact plugin/version and `jakarta`/`javax` API generation.

What CI should guarantee:

- Generate code from the same **versioned XSD set** on every build.
- Fail the build if imports/includes fail to resolve or schemas are invalid.
- Pin deterministic tool versions to avoid silent regeneration differences.
- Avoid generating duplicate/colliding JAXB class names or packages.
- Compile generated sources and run meaningful marshal/unmarshal tests against the WSDL/XSD.

## 7. Reading the JAXB Java Classes Generated by XJC

Exact output depends on the XJC version, binding customizations, and schema design. For `orders.xsd` in Section 4, an **expected** layout might be:

```text
target/generated-sources/jaxb/
└── org/example/orders/contract/
    ├── GetOrderRequestType.java
    ├── GetOrderResponseType.java
    ├── OrderStatusType.java
    ├── ObjectFactory.java
    └── package-info.java
```

This is a representative example for reading comprehension, **not a guarantee of identical filenames or counts across all XJC versions**. Certain schemas or custom bindings may yield different names and root element representations.

### 7.1. `package-info.java`: Mapping the Package's XML Namespace

A generated file may contain annotations like:

```java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "urn:example:orders:v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package org.example.orders.contract;
```

`@XmlSchema` declares default namespace rules for JAXB elements in that package. In an XML instance, the element:

```xml
<GetOrderRequest xmlns="urn:example:orders:v1">
    <orderId>ORD-100</orderId>
</GetOrderRequest>
```

has two QNames:

```text
{urn:example:orders:v1}GetOrderRequest
{urn:example:orders:v1}orderId
```

Prefixes may vary in marshalled XML, but **the namespace URI and local name must match**. Never test a contract by asserting that JAXB always writes the prefix `tns` or always uses the default namespace.

### 7.2. `GetOrderRequestType.java`: Java Class for a Complex Type

Example of JAXB annotations XJC can generate:

```java
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "GetOrderRequestType", propOrder = {
    "orderId"
})
public class GetOrderRequestType {

    @XmlElement(required = true)
    protected String orderId;

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String value) {
        this.orderId = value;
    }
}
```

From the schema:

```xml
<xs:complexType name="GetOrderRequestType">
    <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
    </xs:sequence>
</xs:complexType>
```

XJC creates a `String` field; `@XmlType(propOrder = ...)` reflects the order in `xs:sequence`. `required = true` represents binding metadata matching the element constraint, but **does not mean the Java setter automatically rejects `null` values**. To enforce all XSD constraints during marshalling/unmarshalling, configure schema validation or appropriate business checks.

### 7.3. `OrderStatusType.java`: Enum from `xs:restriction`

A simple type with an enumeration:

```xml
<xs:simpleType name="OrderStatusType">
    <xs:restriction base="xs:string">
        <xs:enumeration value="CREATED"/>
        <xs:enumeration value="SHIPPED"/>
        <xs:enumeration value="CANCELLED"/>
    </xs:restriction>
</xs:simpleType>
```

can be mapped to:

```java
@jakarta.xml.bind.annotation.XmlType(name = "OrderStatusType")
@jakarta.xml.bind.annotation.XmlEnum
public enum OrderStatusType {
    CREATED, SHIPPED, CANCELLED;
}
```

With appropriate default bindings, `CREATED` in XML maps to `OrderStatusType.CREATED`. If the contract adds a new enumeration value, older clients' Java enums may not recognize it. That is a **data compatibility** issue even though the SOAP message transmits cleanly.

### 7.4. `ObjectFactory` and `JAXBElement`: Preserving Global Element QNames

A common point of confusion: `GetOrderRequestType` is a **named type**, whereas `GetOrderRequest` is a **global element** using that type. JAXB needs to know the **root element name** when marshalling.

XJC can generate `ObjectFactory` with declarations like:

```java
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.annotation.XmlElementDecl;
import jakarta.xml.bind.annotation.XmlRegistry;
import javax.xml.namespace.QName;

@XmlRegistry
public class ObjectFactory {

    private static final QName _GetOrderRequest_QNAME =
        new QName("urn:example:orders:v1", "GetOrderRequest");

    private static final QName _GetOrderResponse_QNAME =
        new QName("urn:example:orders:v1", "GetOrderResponse");

    public GetOrderRequestType createGetOrderRequestType() {
        return new GetOrderRequestType();
    }

    public GetOrderResponseType createGetOrderResponseType() {
        return new GetOrderResponseType();
    }

    @XmlElementDecl(
        namespace = "urn:example:orders:v1",
        name = "GetOrderRequest"
    )
    public JAXBElement<GetOrderRequestType> createGetOrderRequest(
            GetOrderRequestType value) {
        return new JAXBElement<>(
            _GetOrderRequest_QNAME,
            GetOrderRequestType.class,
            null,
            value
        );
    }

    @XmlElementDecl(
        namespace = "urn:example:orders:v1",
        name = "GetOrderResponse"
    )
    public JAXBElement<GetOrderResponseType> createGetOrderResponse(
            GetOrderResponseType value) {
        return new JAXBElement<>(
            _GetOrderResponse_QNAME,
            GetOrderResponseType.class,
            null,
            value
        );
    }
}
```

This is **abbreviated code illustrating the mechanism**; a real `ObjectFactory` may contain additional factory methods or annotations depending on XJC. Sometimes global elements are represented by classes annotated with `@XmlRootElement`, removing the need to wrap them in `JAXBElement`. Inspect the **actual generated code** to decide.

Version note: in a Jakarta Binding project, `JAXBElement` is imported from `jakarta.xml.bind`, while `QName` still belongs to `javax.xml.namespace.QName` in the Java XML API. The two `javax` references here do not belong to the same JAXB API.

**Why is `JAXBElement` important?**

- It carries the **element QName**, such as `{urn:example:orders:v1}GetOrderRequest`.
- It pairs that QName with a Java value of type `GetOrderRequestType`.
- It allows the same Java type to be marshalled under multiple element names if the XSD declares multiple global elements of that type.

Do not change the root QName to `GetOrderRequestType` merely because that is the Java class name.

### 7.5. Type QNames Can Differ from Element QNames

| In XSD | Corresponding XML/Java Name | Meaning |
| --- | --- | --- |
| `xs:complexType name="GetOrderRequestType"` | `GetOrderRequestType` | Name of the **type** and Java class |
| `xs:element name="GetOrderRequest" type="tns:GetOrderRequestType"` | `GetOrderRequest` | Name of the **root element** referenced by the WSDL |
| `wsdl:part element="tns:GetOrderRequest"` | `{urn:example:orders:v1}GetOrderRequest` | Root of the input message |
| `@PayloadRoot(localPart="GetOrderRequest", namespace="urn:example:orders:v1")` | Same root QName | Used by Spring-WS to route to the endpoint |

If the generated code only has `GetOrderRequestType` without `@XmlRootElement`, check `ObjectFactory` before editing generated classes manually.

## 8. Marshalling and Unmarshalling Directly to Verify the Model

This is an essential verification step before using the model in a SOAP client. Check that the **XML produced by JAXB** has the right QNames and structure matching the XSD, rather than inspecting only Java objects.

### 8.1. Marshalling a Request to XML

Assuming the model was generated as in Section 7 and a compatible Jakarta XML Binding API/runtime is on the classpath:

```java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.Marshaller;
import org.example.orders.contract.GetOrderRequestType;
import org.example.orders.contract.ObjectFactory;

public class MarshalRequestExample {

    public static void main(String[] args) throws Exception {
        GetOrderRequestType request = new GetOrderRequestType();
        request.setOrderId("ORD-100");

        ObjectFactory factory = new ObjectFactory();
        JAXBElement<GetOrderRequestType> root =
            factory.createGetOrderRequest(request);

        JAXBContext context =
            JAXBContext.newInstance("org.example.orders.contract");
        Marshaller marshaller = context.createMarshaller();
        marshaller.setProperty(
            Marshaller.JAXB_FORMATTED_OUTPUT, Boolean.TRUE
        );

        marshaller.marshal(root, System.out);
    }
}
```

Valid output may look like:

```xml
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<ns2:GetOrderRequest xmlns:ns2="urn:example:orders:v1">
    <ns2:orderId>ORD-100</ns2:orderId>
</ns2:GetOrderRequest>
```

Do not treat the `ns2` prefix or namespace declaration order as a fixed requirement. The output below has the exact same expanded names:

```xml
<GetOrderRequest xmlns="urn:example:orders:v1">
    <orderId>ORD-100</orderId>
</GetOrderRequest>
```

Both represent:

```text
{urn:example:orders:v1}GetOrderRequest
{urn:example:orders:v1}orderId
```

### 8.2. Unmarshalling a Response

Sample response XML:

```xml
<GetOrderResponse xmlns="urn:example:orders:v1">
    <orderId>ORD-100</orderId>
    <status>CREATED</status>
</GetOrderResponse>
```

Example reading from a trusted XML string using the same `JAXBContext`:

```java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.Unmarshaller;
import java.io.StringReader;
import javax.xml.namespace.QName;
import org.example.orders.contract.GetOrderResponseType;

public class UnmarshalResponseExample {

    public static void main(String[] args) throws Exception {
        String xml = """
            <GetOrderResponse xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
                <status>CREATED</status>
            </GetOrderResponse>
            """;

        JAXBContext context =
            JAXBContext.newInstance("org.example.orders.contract");
        Unmarshaller unmarshaller = context.createUnmarshaller();

        JAXBElement<?> element = (JAXBElement<?>)
            unmarshaller.unmarshal(new StringReader(xml));

        QName expected = new QName(
            "urn:example:orders:v1", "GetOrderResponse"
        );
        if (!expected.equals(element.getName())) {
            throw new IllegalArgumentException(
                "Unexpected response root: " + element.getName()
            );
        }

        GetOrderResponseType response =
            (GetOrderResponseType) element.getValue();

        System.out.println(response.getOrderId());
        System.out.println(response.getStatus());
    }
}
```

This example requires Java *text blocks* and `JAXBElement` mapping as illustrated. When the compiler generates a class with `@XmlRootElement` and JAXB returns the root object directly, result handling differs. When processing **untrusted** XML, configure the XML parser, schema validation, and library-appropriate XXE/DTD/entity expansion defenses; the short snippet above only demonstrates QName mapping.

### 8.3. Schema Validation Is Not Automatically Full on Marshal/Unmarshal

JAXB annotations capture structural information, but `@XmlElement(required=true)` alone does not mean all XSD rules are checked at runtime.

You can explicitly attach a `Schema` to the marshaller/unmarshaller:

```java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Marshaller;
import jakarta.xml.bind.Unmarshaller;
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

JAXBContext context =
    JAXBContext.newInstance("org.example.orders.contract");

SchemaFactory schemaFactory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);
Schema schema = schemaFactory.newSchema(
    new File("src/main/resources/xsd/orders.xsd")
);

Marshaller marshaller = context.createMarshaller();
marshaller.setSchema(schema);

Unmarshaller unmarshaller = context.createUnmarshaller();
unmarshaller.setSchema(schema);
```

This is an **illustrative configuration snippet**, not a complete Java class. In real applications, load schemas from the classpath or versioned resource bundles rather than working-directory file paths, resolve imports/includes safely, and enable secure XML processing. Validation catches missing fields, bad ordering, invalid enumerations, and wrong namespaces.

## 9. Plugging the JAXB Model into a Spring-WS SOAP Client

### 9.1. `Jaxb2Marshaller` Uses the Generated Classes

Spring Framework provides `Jaxb2Marshaller` to convert between Java objects and XML via JAXB. Using the example package:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersSoapClientConfig {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.orders.contract");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        return template;
    }
}
```

`setContextPath` expects a package containing valid JAXB metadata (such as `ObjectFactory`). Some projects use `setClassesToBeBound` or `setPackagesToScan` per Spring rules; the right choice depends on the generated model and library version.

This covers only **XML binding**. In production, you also need to configure the HTTP message sender, connection/read timeouts, HTTPS/mTLS, authentication, SOAP version, and environment-specific SOAP Fault handling policies.

### 9.2. Client Calling `GetOrder` with a Root from `ObjectFactory`

With `WebServiceTemplate` configured with JAXB as above:

```java
import jakarta.xml.bind.JAXBElement;
import javax.xml.namespace.QName;
import org.example.orders.contract.GetOrderRequestType;
import org.example.orders.contract.GetOrderResponseType;
import org.example.orders.contract.ObjectFactory;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public class OrdersSoapClient {

    private static final String NS = "urn:example:orders:v1";

    private final WebServiceTemplate webServiceTemplate;
    private final ObjectFactory objectFactory = new ObjectFactory();

    public OrdersSoapClient(WebServiceTemplate webServiceTemplate) {
        this.webServiceTemplate = webServiceTemplate;
    }

    public GetOrderResponseType getOrder(String orderId) {
        GetOrderRequestType request = new GetOrderRequestType();
        request.setOrderId(orderId);

        JAXBElement<GetOrderRequestType> root =
            objectFactory.createGetOrderRequest(request);

        Object raw = webServiceTemplate.marshalSendAndReceive(
            "https://api.example.org/ws",
            root,
            new SoapActionCallback("urn:example:orders:v1:GetOrder")
        );

        if (!(raw instanceof JAXBElement<?> element)) {
            throw new IllegalStateException(
                "Unexpected JAXB response representation"
            );
        }

        QName expected = new QName(NS, "GetOrderResponse");
        if (!expected.equals(element.getName())
                || !(element.getValue() instanceof GetOrderResponseType)) {
            throw new IllegalStateException(
                "Unexpected SOAP response payload: " + element.getName()
            );
        }

        return (GetOrderResponseType) element.getValue();
    }
}
```

The code above demonstrates **one style of JAXB output** (global elements wrapped in `JAXBElement`) and requires Java pattern matching for `instanceof`. If your generated model has `@XmlRootElement` or the marshaller returns objects differently, adjust accordingly. Always inspect the actual generated output and confirm the root QName first.

**The `SOAPAction` in this example comes from the sample WSDL in Section 3**, which declares a SOAP 1.1 binding. For a partner's WSDL, inspect `soap:operation/@soapAction` and check the SOAP version; never guess the action from a Java method name. The HTTP endpoint URL here is also illustrative, not a live callable endpoint.

### 9.3. The JAXB Model Does Not Include the SOAP Envelope

When using `WebServiceTemplate` with `Jaxb2Marshaller`:

```text
GetOrderRequestType (Java)
        |
ObjectFactory.createGetOrderRequest(...)
        |
JAXB marshal -> <GetOrderRequest ...>...</GetOrderRequest>
        |
Spring-WS WebServiceMessageFactory adds SOAP Envelope/Body
        |
HTTP sender transmits SOAP message to endpoint
```

The JAXB model here represents the **payload**—it is not responsible for generating `soap:Envelope`, `soap:Header`, HTTP `SOAPAction`, or `Content-Type`.

Do not treat the `GetOrderRequestType` Java class as representing the entire SOAP request. It models only the XML data inside **one part** of the message per the contract.

## 10. Server-Side Connection: `@PayloadRoot` and the JAXB-Generated Model

The exact same model can be used on a Spring-WS server:

```java
import jakarta.xml.bind.JAXBElement;
import org.example.orders.contract.GetOrderRequestType;
import org.example.orders.contract.GetOrderResponseType;
import org.example.orders.contract.ObjectFactory;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrderService orderService;
    private final ObjectFactory factory = new ObjectFactory();

    public OrdersEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public JAXBElement<GetOrderResponseType> getOrder(
            @RequestPayload JAXBElement<GetOrderRequestType> root) {

        GetOrderRequestType request = root.getValue();
        GetOrderResponseType response =
            orderService.findOrder(request.getOrderId());

        return factory.createGetOrderResponse(response);
    }
}
```

This is a **mapping pattern sketch**, requiring a business `OrderService`, generated classes, and matching endpoint adapter/marshaller wiring to run. With other bindings, the method may accept and return `@XmlRootElement`-annotated classes directly.

The dispatch key:

```java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest"
)
```

must match the root element inside the SOAP Body:

```text
{urn:example:orders:v1}GetOrderRequest
```

Neither the method name `getOrder` nor the class name `GetOrderRequestType` determines the payload QName. That is also why **global element** declarations must be carried over from the XSD when generating JAXB classes.

## 11. Tricky Cases Where Schema and Model Do Not Map One-to-One

### 11.1. `minOccurs="0"` and `nillable="true"` Differ

In XSD:

```xml
<xs:element name="comment" type="xs:string" minOccurs="0"/>
```

the `comment` element may be **absent**. Whereas with:

```xml
<xs:element name="comment" type="xs:string"
            minOccurs="0" nillable="true"/>
```

an instance can also represent a nil value:

```xml
<comment
    xmlns="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
```

In JAXB, depending on the binding, distinguishing *absent* from *present-but-nil* may require `JAXBElement` or extra metadata. Do not assume Java `null` cleanly represents both cases. Always inspect the generated code and marshalled output.

### 11.2. `maxOccurs="unbounded"` Usually Maps to `List<T>`

```xml
<xs:element name="line" type="tns:OrderLineType"
            minOccurs="0" maxOccurs="unbounded"/>
```

In JAXB, the corresponding field is typically `List<OrderLineType>`. Many XJC-generated classes use a **live list getter**:

```java
public List<OrderLineType> getLine() {
    if (line == null) {
        line = new ArrayList<>();
    }
    return this.line;
}
```

There is no `setLine(...)` in this pattern. To add an order line:

```java
request.getLine().add(newLine);
```

Depending on the schema/compiler, field and method signatures vary; always use the actually generated types instead of hand-coding assumed setters.

### 11.3. `xs:choice`, Type Derivation, and Substitution Groups

XSDs using `xs:choice`, `xs:extension`/`xs:restriction`, substitution groups, or `xsi:type` can produce less intuitive models: polymorphic properties, `JAXBElement<?>`, or lists of mixed element types. For complex contracts:

- Read generated `@XmlElements`/`@XmlElementRefs`/`@XmlSeeAlso` annotations if present.
- Verify the runtime supports the derived types properly.
- Test each `choice` branch and message variant partners actually send.
- Never cast a property to a single concrete class when the XSD permits multiple variants.

### 11.4. XSD Datatypes Are Not Always `String`

| XSD Datatype | Common JAXB Mapping | Notes |
| --- | --- | --- |
| `xs:string` | `String` | May still be constrained by pattern/length |
| `xs:int` | `int` or `Integer` | Depends on requiredness/nil and binding |
| `xs:integer` / `xs:positiveInteger` | `BigInteger` | Preserves arbitrary-precision integer range |
| `xs:decimal` | `BigDecimal` | Suitable for exact decimal values |
| `xs:date` / `xs:dateTime` | `XMLGregorianCalendar` or Java type per binding | Watch timezones and lexical forms |
| `xs:base64Binary` | `byte[]` or attachment-related type per binding | Does not imply MTOM is enabled automatically |
| Enumeration `xs:restriction` | Enum or alternative mapping | Depends on value names and XJC settings |

These differences come from the **schema data model**, not arbitrary choices of the SOAP transport.

### 11.5. SOAP Faults and WS-Security Sit Outside Most Business Models

- If the schema publishes `FaultDetail` elements, XJC can generate classes describing the **detail data**. However, it does not generate full SOAP Fault rules, exception resolvers, or HTTP status mappings.
- The `wsse:Security` SOAP Header for WS-Security is handled by security libraries/interceptors, **not** by generating `GetOrderRequestType` from a business XSD.
- XML Signatures depend on QNames, ID attributes, canonicalization, and exact content; altering namespaces, element names, or serializing contrary to the contract can make messages incompatible or invalidate signatures.
- TLS/mTLS certificates, keystores/truststores, and HTTP authentication are separate transport/security configurations—never derived from Java data classes.

Therefore, XJC succeeding only proves you have a **structurally usable JAXB model**. It does not prove the entire SOAP integration operates properly.

## 12. Common Errors When Extracting Models from WSDL Schemas

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| XJC reports the file is not a valid schema | Passed entire `wsdl:definitions` as an XSD file | Extract `xs:schema` into valid XSDs or use a tool with tested WSDL input mode |
| Cannot find `tns:OrderStatusType` | `tns` prefix was omitted in the extracted XSD or namespace is wrong | Keep `xmlns:tns` and `targetNamespace`; check `type`/`ref` |
| Cannot find `common:AddressType` | Missing `xs:import`, missing `common.xsd`, or wrong `schemaLocation` | Resolve the complete schema dependency graph |
| XJC reports duplicate component/type | Two XSDs declare global components with the same QName, or classes collide on generation | Eliminate contract conflicts and configure generation properly |
| XJC generates only type classes, no root factory | Omitted global `xs:element`, or type/element mapped differently than expected | Check XSD, `ObjectFactory`, and `@XmlRootElement` |
| JAXB reports class cannot be marshalled as root | Object lacks a root element binding | Use `JAXBElement` from `ObjectFactory` or a class with `@XmlRootElement` |
| JAXB reports unexpected element | Root XML URI/local name differs from contract | Compare full `QName`, not just the name `GetOrderRequest` |
| `Jaxb2Marshaller` does not recognize package | Wrong context path or missing compatible JAXB metadata/runtime | Check generated package, `ObjectFactory`, and dependencies |
| `ClassNotFoundException` / API mismatch | Using Jakarta-generated JAXB with `javax` runtime or vice versa | Align compatible JAXB API/runtime/XJC and Spring-WS versions |
| XJC generates `BigInteger`, code expects `int` | Schema uses `xs:integer`/`xs:positiveInteger` | Use the binding-generated Java type rather than guessing |
| Child elements marshal with wrong namespace | Omitted `elementFormDefault` or mismatched `@XmlSchema` config | Compare expanded names of every element against the XSD |
| Response parses, but enum value fails | Partner contract uses a different enumeration version | Diff XSDs, run compatibility tests, and update the model by version |
| SOAP request reaches server but misses method | `@PayloadRoot` has wrong QName despite valid generated type | Compare WSDL part, XML payload root, and annotation |
| SOAP request fails with HTTP/WS-Security error | Binding/transport/security error outside JAXB | Check SOAP version, HTTP headers, TLS, and WS-Security/interceptors |

### 12.1. A Very Common Mistake: Using the Type Name as the Root Name

Schema declares:

```xml
<xs:complexType name="GetOrderRequestType">...</xs:complexType>
<xs:element name="GetOrderRequest"
            type="tns:GetOrderRequestType"/>
```

If code manually builds XML like:

```xml
<GetOrderRequestType xmlns="urn:example:orders:v1">
    <orderId>ORD-100</orderId>
</GetOrderRequestType>
```

the root name is `{urn:example:orders:v1}GetOrderRequestType`, which **does not match** `{urn:example:orders:v1}GetOrderRequest` required by the WSDL. The inner data may be completely accurate, yet the request still violates the contract.

The fix is to marshal the proper element declaration via `ObjectFactory.createGetOrderRequest(...)` or its matching root binding.

### 12.2. SOAP 1.1 vs. SOAP 1.2 Differences Are Not Determined by JAXB

A `GetOrderRequestType` model can be used across different SOAP configurations if the contract allows. However, SOAP 1.1 uses Envelope namespace `http://schemas.xmlsoap.org/soap/envelope/` and typically HTTP media type `text/xml`; SOAP 1.2 uses namespace `http://www.w3.org/2003/05/soap-envelope` and media type `application/soap+xml`.

JAXB only marshals the **payload**. Therefore, if the service returns a *version mismatch* error or HTTP `415 Unsupported Media Type`, do not immediately modify generated Java classes. Check the message factory, transport binding, `Content-Type`, and WSDL.

## 13. Testing Correctness of JAXB Data

### 13.1. Four Essential Checks

| Check | Action | Expectation |
| --- | --- | --- |
| Marshal request | Create `GetOrderRequestType`, wrap with right root, and marshal | XML root QName `{urn:example:orders:v1}GetOrderRequest` |
| XSD validation | Validate marshalled XML against source schema set | Correct namespaces, order, data, and constraints |
| Unmarshal response | Read a valid `GetOrderResponse` | Produces expected Java types and `OrderStatusType` values |
| Round-trip | Marshal → unmarshal same data | Preserves XML values/semantics within JAXB mapping scope |

A passing round-trip is **insufficient** to conclude compatibility if both marshalling and unmarshalling rely on the same flawed schema. Always verify against the **original XSD/WSDL published by the partner**, not just two passes with the same generated code.

### 13.2. Compare XML by Namespace, Not by Prefix

These two snippets:

```xml
<GetOrderRequest xmlns="urn:example:orders:v1">
    <orderId>ORD-100</orderId>
</GetOrderRequest>
```

and:

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-100</ord:orderId>
</ord:GetOrderRequest>
```

share identical root and child QNames. A test comparing raw XML strings will break easily whenever prefixes or whitespace change. When testing contracts, use a namespace-aware XML parser, QNames, XPath with a `NamespaceContext`, or schema validation.

Conversely, this XML:

```xml
<GetOrderRequest>
    <orderId>ORD-100</orderId>
</GetOrderRequest>
```

is **not equivalent**: both elements have no namespace, whereas the contract requires `urn:example:orders:v1`.

### 13.3. Example Data Cases to Test

For the schema in Section 4:

| Data | Expected Result |
| --- | --- |
| Request with non-empty `orderId` | Valid per `xs:string` (current schema sets no length or non-blank limit) |
| Request missing `orderId` | Invalid upon XSD validation |
| Response with `status=CREATED` | Valid |
| Response with `status=PENDING` | Invalid because outside enumeration |
| Response with `status=created` | Invalid because enumeration is case-sensitive |
| Response swapping `status` before `orderId` | Invalid per `xs:sequence` |
| Root `GetOrderResponse` with wrong namespace | Invalid relative to contract global element |

**Note:** `xs:string` **does not forbid empty strings by default**. If business rules require an order ID format, add `xs:pattern`, `xs:minLength`, or explicit business validation; never assume the sample XSD forbids `<orderId></orderId>`.

### 13.4. Testing Contracts from a Public WSDL

When a partner provides a WSDL URL like:

```text
https://partner.example.org/services/orders?wsdl
```

retrieve the contract at that URL along with its dependent schemas, then:

1. Save a snapshot of the WSDL/XSD at the agreed version.
2. Generate the JAXB model from that exact XSD set.
3. Marshal a test request and verify **`wsdl:part/@element`** is used as the root.
4. Validate XML against the source XSDs.
5. Use `WebServiceTemplate` to call a partner test environment (if available); inspect `SOAPAction`, response QName, and SOAP Faults.
6. Re-run whenever the partner's WSDL/XSD changes or when upgrading the JAXB compiler/runtime.

If WS-Security or certificates are present, test results also depend on **SOAP Headers, tokens/signatures, TLS, and authentication policies**, not just JAXB. Avoid logging full SOAP payloads containing sensitive data, tokens, or private keys during diagnostics.

## 14. Schema and Generated Code Management Strategies in Enterprise Projects

### 14.1. Never Edit Generated Sources

Suppose the compiler generates:

```text
target/generated-sources/jaxb/org/example/orders/contract/GetOrderRequestType.java
```

If you want to rename a Java package or adjust datatype mappings, change the **XJC/JAXB binding configuration**, or update the contract through a reviewed process if authorized. Direct edits to `GetOrderRequestType.java` will be lost upon regeneration.

If you need business methods, create an adapter/wrapper class or application service outside the generated package.

### 14.2. Do Not Conflate XML Namespaces with Java Packages

The XML QName:

```text
{urn:example:orders:v1}GetOrderRequest
```

is part of the public contract. The Java package:

```text
org.example.orders.contract
```

is a client-side code organization decision. You can use bindings or compiler options to customize the package while preserving the XML namespace. What must be verified afterward is that the marshalled XML **still matches** the WSDL/XSD.

### 14.3. Versioning When Partners Change XSDs

| Partner Change | Possible Impact on JAXB Model / Client |
| --- | --- |
| Add optional element `minOccurs="0"` | Generated class gains a property; old clients may ignore or fail on unknown fields depending on runtime |
| Add required element | Old requests lack required fields to pass validation |
| Add enumeration value | Old client enum cannot represent the new value |
| Rename global element | `ObjectFactory`/root QName and `@PayloadRoot` must be updated |
| Change `targetNamespace` | Contract QName changes; a new client/endpoint version may be needed |
| Change `xs:sequence` to `xs:choice` | Java API and property types may shift substantially |
| Change `xs:string` to `xs:dateTime` | Java property type and parsing/formatting logic change |
| Move XSD import/`schemaLocation` | Build may fail unless paths/resolvers are updated |

For enterprise clients, a contract comprises **XSD + WSDL operations/bindings + security rules + versioning**. Merely regenerating Java classes does not mean all compatibility impacts have been resolved.

### 14.4. Security Boundaries When Processing Input XML

Partner WSDLs/XSDs/XML are external inputs. In build pipelines and at runtime:

- Accept WSDL/XSD files only from trusted sources; store versions or checksums per team policy.
- Restrict or control parser access to external DTDs/schemas/URLs; apply secure XML processing, allowlists, or catalogs.
- Avoid enabling DTD/external entity processing just to "make parsing work" without evaluating the risk.
- Enforce message size limits and parser resource limits to guard against oversized or deeply nested XML.
- When handling signed SOAP messages, use tested standard WS-Security mechanisms and proper trust management.

These are operational requirements complementing JAXB; they cannot be inferred from generated class annotations alone.

## 15. Standard Workflow: From Partner WSDL to Spring-WS Client

```mermaid
flowchart TD
    A["Receive partner WSDL"] --> B["Read wsdl:message/part element"]
    B --> C["Collect inline and imported schemas"]
    C --> D["Check QNames, dependencies, XSD validation"]
    D --> E["Run XJC on XSDs"]
    E --> F["Inspect generated classes/ObjectFactory"]
    F --> G["Marshal correct global element root"]
    G --> H["Spring-WS Jaxb2Marshaller + WebServiceTemplate"]
    H --> I["Send SOAP request per WSDL binding/endpoint"]
    I --> J["Test response, Faults, security, and compatibility"]
```

Follow step by step:

1. **Confirm the right WSDL version**: inspect `targetNamespace`, `wsdl:portType`, operations, `wsdl:binding`, `soap:address`, and input/output parts.
2. **Identify global elements**: e.g., input `tns:GetOrderRequest`, output `tns:GetOrderResponse`. Do not confuse them with type names or Java methods.
3. **Gather schemas**: extract every `xs:schema` in `wsdl:types` and all `include/import` XSDs; preserve namespaces and dependency paths.
4. **Verify standalone XSDs**: confirm the schema resolves all components; when extracting inline schemas, keep required `xmlns:...` declarations intact.
5. **Generate the JAXB model** using an XJC/plugin setup matching your `jakarta`/`javax` and Java stack.
6. **Inspect the generated output**: confirm `ObjectFactory`, `JAXBElement`/`@XmlRootElement`, package namespaces, and property types.
7. **Marshal/unmarshal directly**: build a request from the generated model, verify the root QName, validate against XSD, and test sample responses.
8. **Configure Spring-WS**: wire `Jaxb2Marshaller`, `WebServiceTemplate`, HTTP transport, SOAP version, `SOAPAction`, and security per WSDL/agreement.
9. **Run integration tests**: verify SOAP request/response, schema validation, SOAP Faults, TLS/WS-Security, retries/timeouts, and client compatibility.
10. **Manage the lifecycle**: snapshot contracts, pin tool versions, regenerate when XSDs change, and inspect semantic diffs before release.

The key takeaway is that **Java data classes come from XSD**, while **invoking SOAP operations** also relies on the WSDL binding, deployment address, and Spring-WS configuration.

## 16. Practice Exercises with Answers

### Exercise 1. Identifying the Data Generation Source

Given the WSDL snippet:

```xml
<wsdl:message name="GetStockInput">
    <wsdl:part name="parameters" element="tns:GetStockRequest"/>
</wsdl:message>
```

And the schema contains:

```xml
<xs:complexType name="GetStockRequestType">
    <xs:sequence>
        <xs:element name="sku" type="xs:string"/>
    </xs:sequence>
</xs:complexType>
<xs:element name="GetStockRequest"
            type="tns:GetStockRequestType"/>
```

**Question:** Which declaration does XJC use to create the `GetStockRequestType` data class? Where is the root QName for the SOAP request defined?

**Answer:** The data class is derived from `xs:complexType name="GetStockRequestType"`. The root element QName is defined by `xs:element name="GetStockRequest"` within the schema's namespace. `wsdl:part element="tns:GetStockRequest"` declares which root element the operation uses.

### Exercise 2. Why Does the Extracted Schema Fail to Compile?

In the WSDL, `xmlns:tns="urn:example:orders:v1"` was declared only on `wsdl:definitions`. The developer copied:

```xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:orders:v1">
    <xs:element name="GetOrderRequest"
                type="tns:GetOrderRequestType"/>
</xs:schema>
```

into `orders.xsd`, and XJC reported that prefix `tns` is undeclared.

**Answer:** The `xmlns:tns` declaration from the parent WSDL document was not carried over when splitting the file. Add `xmlns:tns="urn:example:orders:v1"` to the standalone `xs:schema`, and ensure `GetOrderRequestType` is declared in the schema or related schema set.

### Exercise 3. When Is `ObjectFactory` Needed?

XJC generates `GetOrderRequestType` without `@XmlRootElement`, while `ObjectFactory` contains:

```java
@XmlElementDecl(
    namespace = "urn:example:orders:v1",
    name = "GetOrderRequest"
)
public JAXBElement<GetOrderRequestType> createGetOrderRequest(
        GetOrderRequestType value) { /* ... */ }
```

**Question:** Is it safe to send `new GetOrderRequestType()` directly as the root?

**Answer:** Do not assume so. Call the factory method `createGetOrderRequest(value)` to produce a `JAXBElement` carrying the proper root QName. Without a root element binding visible to the JAXB runtime, marshalling the type class directly can fail or emit an element name different from what the WSDL expects.

### Exercise 4. Missing XSD Import

`orders.xsd` contains:

```xml
<xs:import namespace="urn:example:common:v1"
           schemaLocation="common.xsd"/>
<xs:element name="address" type="common:AddressType"/>
```

However, only `orders.xsd` exists in the new folder.

**Answer:** Collect/package `common.xsd` with its matching namespace and configure `schemaLocation` or a resolver accordingly. Also ensure `xmlns:common="urn:example:common:v1"` is declared. You cannot accurately generate the model from `orders.xsd` alone if XJC cannot resolve referenced types.

### Exercise 5. Unmarshalling Works, Yet the SOAP Endpoint Does Not Match

Spring endpoint:

```java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest"
)
```

Client sends:

```xml
<GetOrderRequest>
    <orderId>ORD-100</orderId>
</GetOrderRequest>
```

**Answer:** In this XML, the root has an **empty namespace**, whereas Spring-WS expects `{urn:example:orders:v1}GetOrderRequest`. Marshal with the proper root QName and namespace per the contract—for example, using `ObjectFactory` and the generated JAXB package binding. Matching the local name alone is insufficient.

### Exercise 6. Can a Java Enum Handle a New Value?

An older client generated `OrderStatusType` with only `CREATED`, `SHIPPED`, and `CANCELLED`. The partner updates the XSD and sends `status=RETURNED`.

**Answer:** The older client may fail unmarshalling or be unable to represent the new value, depending on the JAXB runtime/binding. Inspect the XSD change, evaluate breaking impacts, regenerate the model against the updated contract when appropriate, and run compatibility tests. HTTP-level success does not guarantee payload-to-Java deserialization succeeds.

### Exercise 7. Choosing the Code Generation Tool

A Spring-WS project only wants to invoke SOAP using `WebServiceTemplate` and needs Java classes for `GetOrderRequest`/`GetOrderResponse`.

**Answer:** JAXB XJC (or an equivalent plugin) reading the XSD is the direct choice for the **data model**. `wsimport`/WSDL-to-Java can generate JAX-WS proxies/interfaces, which Spring-WS does not need just to marshal payloads. You must still read the WSDL to configure the SOAP version, action, endpoint, and fault handling.

### Exercise 8. Is Testing the Generated Model Enough?

A team runs marshal followed by unmarshal with the same model and gets back an object with identical values. They declare the SOAP integration guaranteed compatible with the partner.

**Answer:** Not enough. Validate the XML against the **partner's XSD**, match the root QName against `wsdl:part/@element`, test real SOAP requests/responses with the proper binding and `SOAPAction`, verify Faults and security, and test against matching client/server versions. An internal round-trip can simply mask a shared contract-mismatched mapping.

## 17. Key Takeaways

- `wsdl:types` embeds or references XSDs; **XSD is the direct source for generating JAXB data models**.
- In document/literal WSDL, `wsdl:part/@element` typically points to a **global element QName**; do not confuse element names with named types.
- When extracting an inline XSD to its own file, preserve namespaces, prefix declarations, `elementFormDefault`/`attributeFormDefault`, data constraints, and all `xs:import`/`xs:include` dependencies.
- XJC generates **Java models** such as classes, enums, `ObjectFactory`, and JAXB annotations; it **does not automatically generate a complete Spring-WS SOAP client**.
- `JAXBElement` or `@XmlRootElement` provides the **root element name**. Having only a Java class for a named complex type may not suffice to marshal the contract root.
- `Jaxb2Marshaller` integrates the model into Spring-WS; `WebServiceTemplate` and the transport/message factory handle the SOAP Envelope, HTTP binding, and service invocation.
- Select compatible JAXB tooling/API/runtime between **`javax.xml.bind` and `jakarta.xml.bind`**; Java package differences do not alter XML QNames.
- Strong testing verifies **QName + schema + WSDL binding + runtime**. Successful code generation and round-trip tests alone do not prove a stable enterprise integration.

### References

- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
- [W3C — XML Schema Part 2: Datatypes](https://www.w3.org/TR/xmlschema-2/).
- [Eclipse JAXB Reference Implementation](https://eclipse-ee4j.github.io/jaxb-ri/).
- [Jakarta XML Binding Specification](https://jakarta.ee/specifications/xml-binding/).
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
