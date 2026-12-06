# XmlRootElement, XmlType, XmlElement, and Describing XML Structure

In **Spring Web Services (Spring-WS)**, SOAP clients and endpoints exchange XML governed by an XSD/WSDL contract. When applications are written in Java, **JAXB (Jakarta XML Binding)** maps that structure to objects so developers do not have to concatenate raw XML strings. The annotations `@XmlRootElement`, `@XmlType`, and `@XmlElement` look similar in name yet describe **three distinct concepts**: a **root element**, an **XML type**, and a **child element** mapped to a Java property.

For the **SPRING_WEB_SERVICES** module, understanding these three annotations is essential for **contract-first** development: starting with XSD/WSDL, generating JAXB code, configuring `Jaxb2Marshaller` in Spring OXM, receiving/sending SOAP payloads via `@PayloadRoot` and `WebServiceTemplate`, and testing compatibility. A single wrong namespace or element ordering on an annotation can keep a SOAP request from routing, trigger `unexpected element` in JAXB, or cause partners to reject messages even when business data looks right.

This lesson explains how XSD relates to these annotations, why a JAXB class sometimes has `@XmlRootElement` and other times requires `JAXBElement<T>`, how to distinguish XML structure from validation constraints, and how to inspect generated code in a Spring-WS application.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **global element**, **complex type**, **local element**, and full **QName** in XSD.
- Explain the responsibilities of `@XmlRootElement`, `@XmlType`, `@XmlElement`, and supporting annotations such as `@XmlSchema`, `@XmlAccessorType`, and `@XmlAttribute`.
- Read `propOrder` to predict XML element ordering when marshalling and spot mismatches with `xs:sequence`.
- Determine when JAXB uses a Java class directly as a root and when `ObjectFactory` and `JAXBElement` are needed.
- Explain how `minOccurs`, `nillable`, data types, and namespaces affect Java bindings.
- Configure JAXB in Spring OXM and align SOAP payloads with XSD/WSDL QNames.
- Write marshalling/unmarshalling and XSD validation tests to detect structural mismatches.

## 2. Three Conceptual Layers: Element, Type, Property

Let us start with a minimal example:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/order/v1">
    <ord:requestId>REQ-1001</ord:requestId>
    <ord:quantity>2</ord:quantity>
</ord:SubmitOrderRequest>
```

A reader sees the root element `SubmitOrderRequest` and two child elements `requestId` and `quantity`. XSD can also assign specific **data types** to those elements. JAXB must preserve both the element tree structure and the type of each value.

| Descriptive Layer | In XSD | Typical in Java/JAXB | Example |
|---|---|---|---|
| **Global element** | `xs:element` declared directly under `xs:schema` | `@XmlRootElement` on class or `@XmlElementDecl`/`JAXBElement` | `SubmitOrderRequest` |
| **Complex type** | `xs:complexType` | `@XmlType` on Java class | Type containing `requestId`, `quantity` |
| **Local element** | `xs:element` inside a type's content | `@XmlElement` on field/property | `requestId` |
| **Attribute** | `xs:attribute` | `@XmlAttribute` | `source="portal"` |
| **Namespace** | `targetNamespace`, `elementFormDefault`, `form` | `@XmlSchema`, `namespace` in annotations | `https://example.org/contracts/order/v1` |

**Key point:** the name of an **element** and the name of a **type** can differ. A single XSD type may serve as the content for multiple distinct root elements. `@XmlType` describes the type; on its own, it does not establish the identity of every root element that may use that type.

The expanded name of an XML element is the pair **namespace URI + local name**, commonly written as:

```text
{https://example.org/contracts/order/v1}SubmitOrderRequest
```

The prefix `ord` is merely an alias for the URI within the XML document; changing `ord` to `x` while keeping the same URI does not change the QName.

## 3. Running Sample XSD: Order Submission Request and Response

Consider `order-v1.xsd` for a contract-first SOAP service:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="https://example.org/contracts/order/v1"
    targetNamespace="https://example.org/contracts/order/v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

    <!-- Global element with an anonymous complex type -->
    <xs:element name="SubmitOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="xs:string"/>
                <xs:element name="quantity"
                            type="xs:positiveInteger"/>
                <xs:element name="memo" type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
            <xs:attribute name="source"
                          type="xs:string"
                          use="optional"/>
        </xs:complexType>
    </xs:element>

    <!-- A reusable named complex type -->
    <xs:complexType name="OrderResultType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
            <xs:element name="accepted" type="xs:boolean"/>
        </xs:sequence>
    </xs:complexType>

    <!-- Global element referencing the named type -->
    <xs:element name="SubmitOrderResponse"
                type="ord:OrderResultType"/>
</xs:schema>
```

Looking at the schema, there are two organizational styles:

1. `SubmitOrderRequest` is a **global element** directly declaring an **anonymous complex type**: a type with no standalone `name` in the schema. JAXB generators usually create a class for this root element and can annotate it with `@XmlRootElement`.
2. `OrderResultType` is a **named complex type**. `SubmitOrderResponse` is a global element with its **own name** referencing `OrderResultType`. JAXB generators typically generate an `OrderResultType` class for the type and an `ObjectFactory` method creating a `JAXBElement<OrderResultType>` carrying the root name `SubmitOrderResponse`.

Exact generated forms can vary by XJC version and binding customizations; inspect the generated code rather than assuming every global element becomes an `@XmlRootElement` class.

In the payload:

- `requestId` must precede `quantity` due to `xs:sequence`.
- `quantity` must be a positive integer per the XSD; JAXB generation typically maps this to `BigInteger`.
- `memo` is optional because `minOccurs="0"`.
- `source` is an **XML attribute**, not a child element; with `attributeFormDefault="unqualified"`, it carries no namespace when written unprefixed.
- Child elements like `requestId` belong to the schema namespace due to `elementFormDefault="qualified"`.

Valid XML example of the request:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/order/v1"
    source="portal">
    <ord:requestId>REQ-1001</ord:requestId>
    <ord:quantity>2</ord:quantity>
    <ord:memo>Deliver before noon</ord:memo>
</ord:SubmitOrderRequest>
```

## 4. `@XmlRootElement`: Root Element Name When Marshalling an Object

The `@XmlRootElement` annotation declares the XML element name used as the root for a JAXB object whose class carries the annotation.

Example **illustrative code** corresponding to the global element `SubmitOrderRequest`; exact field names, getters, and annotations generated by XJC may vary:

```java
package org.example.order.contract;

import java.math.BigInteger;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlAttribute;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlSchemaType;
import jakarta.xml.bind.annotation.XmlType;

@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "", propOrder = {
    "requestId",
    "quantity",
    "memo"
})
@XmlRootElement(name = "SubmitOrderRequest")
public class SubmitOrderRequest {

    @XmlElement(required = true)
    protected String requestId;

    @XmlElement(required = true)
    @XmlSchemaType(name = "positiveInteger")
    protected BigInteger quantity;

    protected String memo;

    @XmlAttribute(name = "source")
    protected String source;

    // Getters/setters omitted to focus on annotations.
}
```

Here:

- `@XmlRootElement(name = "SubmitOrderRequest")` specifies the **local name** of the XML root when marshalling this class directly.
- The root namespace comes from `namespace` on the annotation or from package-level namespace configuration such as `@XmlSchema`. In this example, the package is configured in the next section.
- `@XmlType(name = "")` denotes an **anonymous XML type**, matching the unnamed XSD type inside the global element.
- JAXB can marshal an instance of `SubmitOrderRequest` directly because it already knows the root element name.

You can specify the namespace explicitly in `@XmlRootElement`:

```java
@XmlRootElement(
    name = "SubmitOrderRequest",
    namespace = "https://example.org/contracts/order/v1"
)
```

However, in XSD-generated code, many namespace attributes are inherited from package-level `@XmlSchema` to avoid repeating the URI on every field. Do not edit annotations inside the generated-sources folder just to "fix" namespaces; fix the schema or binding configuration and regenerate.

### What If `@XmlRootElement` Is Absent?

A class annotated with `@XmlType` but lacking `@XmlRootElement` can still represent a **valid XML data type**. However, when marshalling that object as a root without supplying an element name through another mechanism, JAXB typically does not know which QName to use and throws an error like:

```text
unable to marshal type "...OrderResultType" as an element
because it is missing an @XmlRootElement annotation
```

The right solution when a global element references a named type is to use the `JAXBElement<T>`/`ObjectFactory` generated by XJC—never arbitrarily add `@XmlRootElement` in a way that alters the contract model.

## 5. `@XmlSchema`: Configuring the Default Namespace for a Package

XSD defines namespaces and element/attribute qualification rules. In JAXB, the corresponding configuration can be declared in `package-info.java`:

```java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "https://example.org/contracts/order/v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED,
    attributeFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.UNQUALIFIED
)
package org.example.order.contract;
```

With this package configuration:

- Root element `SubmitOrderRequest` can pick up the business namespace via `@XmlRootElement` using its default namespace behavior.
- `@XmlElement` fields that do not specify `namespace` map into the business namespace when the package specifies `QUALIFIED`.
- Attribute `source` using `@XmlAttribute` appears unprefixed and without a namespace.
- The specific XML prefix (`ord`, `ns2`, or default namespace) may be chosen by the marshaller; **prefixes do not participate in QName identity**.

Important detail: `@XmlSchema` applies per **Java package**, not across every package in a project. When generated code spans multiple packages or schemas import multiple namespaces, verify each `package-info.java` and `@XmlElement(namespace=...)`.

Do not confuse the business namespace with:

- SOAP 1.1 Envelope namespace: `http://schemas.xmlsoap.org/soap/envelope/`.
- SOAP 1.2 Envelope namespace: `http://www.w3.org/2003/05/soap-envelope`.
- HTTP endpoint URL, such as `https://api.example.org/ws`.

All of these may look like URIs, yet they serve completely different roles in the system.

## 6. `@XmlType`: XML Type Shape and Element Order

`@XmlType` describes a Java class corresponding to an XML Schema type. Two attributes deserve special attention:

- `name`: the XML type name. `name=""` indicates an anonymous type; `name="OrderResultType"` indicates a named type with its own QName.
- `propOrder`: the order of **element-valued Java properties** inside the XML content, particularly when the XSD uses `xs:sequence`. XML attributes such as `source` are not listed in `propOrder`.

Example of a named type from XSD:

```java
package org.example.order.contract;

import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "OrderResultType", propOrder = {
    "orderId",
    "accepted"
})
public class OrderResultType {

    @XmlElement(required = true)
    protected String orderId;

    protected boolean accepted;

    // Getters/setters generated by JAXB omitted.
}
```

Valid XML for an element using this type:

```xml
<ord:SubmitOrderResponse
    xmlns:ord="https://example.org/contracts/order/v1">
    <ord:orderId>ORD-9001</ord:orderId>
    <ord:accepted>true</ord:accepted>
</ord:SubmitOrderResponse>
```

Even though the class is named `OrderResultType`, the root element in the message is `SubmitOrderResponse` because the XSD's **global element declaration** names it so.

### How Does `propOrder` Work?

Suppose the XML Schema has:

```xml
<xs:sequence>
    <xs:element name="requestId" type="xs:string"/>
    <xs:element name="quantity" type="xs:positiveInteger"/>
    <xs:element name="memo" type="xs:string" minOccurs="0"/>
</xs:sequence>
```

`propOrder={"requestId", "quantity", "memo"}` reflects the exact structural order. Changing it to `{"quantity", "requestId", "memo"}` causes JAXB to emit XML in an order that differs from the schema. The XML remains well-formed, yet it will **fail XSD validation**.

The names inside `propOrder` are **Java property names**, not XML QNames and not necessarily the XML local names if `@XmlElement(name=...)` renames an element.

Watch for two pitfalls:

1. With `@XmlAccessorType(XmlAccessType.FIELD)`, `propOrder` must stay consistent with the fields JAXB treats as XML elements; misspelling or omitting a property can cause `JAXBContext` initialization errors.
2. `@XmlAttribute` serializes as an XML attribute; attribute order carries no `xs:sequence` meaning and must not appear in `propOrder`.

**Never use `@XmlType` to hand-patch XSD ordering.** In contract-first design, update the source schema first, regenerate JAXB, and verify sample XML.

## 7. `@XmlElement`: Child Element Name, Namespace, and Constraints

`@XmlElement` maps a Java field or property to an **XML child element**.

Example:

```java
@XmlElement(
    name = "requestId",
    namespace = "https://example.org/contracts/order/v1",
    required = true
)
protected String requestId;
```

Common attributes:

| Attribute | Purpose | Key Considerations |
|---|---|---|
| `name` | Local name of the XML element. | Can differ from the Java field name. |
| `namespace` | Namespace URI of the element. | Usually inherited from `@XmlSchema`; prefixes are not part of the value. |
| `required` | Hints that the element is required for schema/binding. | **Does not validate every null value** at marshal time. |
| `nillable` | Allows representing `xsi:nil="true"`. | Not synonymous with `minOccurs="0"`; distinguishing absent/nil depends on binding. |
| `defaultValue` | Default value associated with the XML schema element. | Not equivalent to default-initializing every Java field. |
| `type` | Specifies the Java type used by JAXB in certain cases. | Does not replace XML type rules in the contract XSD. |

### Does `required=true` Force the Java Runtime to Reject Null?

Do not rely on this annotation as a complete schema validator. In many cases, the JAXB marshaller still emits XML missing a required element when a Java field is `null` and XSD validation is disabled. To catch errors before sending SOAP, **enable schema validation** or validate business data explicitly.

Example:

```java
@XmlElement(required = true)
protected String requestId;
```

If `requestId == null`, an implementation may omit the element completely. The resulting XML lacks `requestId` and violates the XSD's `minOccurs="1"`. Never assume `required=true` guarantees an object is always valid.

### `minOccurs=0`, Empty Elements, and `xsi:nil` Differ

Compare these three states:

```xml
<!-- 1. Element absent: valid when minOccurs=0 -->
<ord:SubmitOrderRequest ...>
    <ord:requestId>REQ-1</ord:requestId>
    <ord:quantity>1</ord:quantity>
</ord:SubmitOrderRequest>
```

```xml
<!-- 2. Element present with empty content -->
<ord:memo xmlns:ord="https://example.org/contracts/order/v1"/>
```

```xml
<!-- 3. Element marked nil (valid only when nillable=true) -->
<ord:memo xmlns:ord="https://example.org/contracts/order/v1"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:nil="true"/>
```

In the sample XSD, `memo` has `minOccurs=0` without `nillable=true`, so callers may **omit `memo` completely** or pass an empty string; they must not use `xsi:nil="true"` while `nillable` remains its default `false`.

When an XSD sets **both `minOccurs=0` and `nillable=true`**, distinguishing "element omitted" from "element present and nil" becomes necessary. JAXB bindings can use `JAXBElement<T>` in some situations to represent these states distinctly. Exact generated code depends on the schema and toolchain version.

### Java Types Do Not Automatically Enforce All XSD Restrictions

`xs:positiveInteger` may map to `BigInteger`; however, `new BigInteger("-3")` is still a valid Java value. An XSD validator is what confirms that negative numbers are forbidden by the XML contract.

Likewise, `@XmlElement(required=true)` does not enforce `xs:pattern`, `xs:maxLength`, `xs:enumeration`, or domain rules like "the order ID must exist." Those belong to separate validation layers.

## 8. Supporting Annotations to Avoid Misreading the XML Tree

The three main annotations often appear alongside these supporting annotations:

| Annotation | Role | Example |
|---|---|---|
| `@XmlAccessorType` | Selects field vs. getter/setter access when JAXB inspects a Java class. | `XmlAccessType.FIELD`. |
| `@XmlAttribute` | Maps a Java property to an XML attribute rather than a child element. | `source="portal"`. |
| `@XmlSchemaType` | Records the matching XML Schema built-in type in certain mappings. | `positiveInteger` for `BigInteger`. |
| `@XmlTransient` | Excludes a property from XML mapping. | Internal computed fields. |
| `@XmlElementWrapper` | Creates a wrapper element around a collection in code-first/manual models. | `<lines><line>...</line></lines>`. |
| `@XmlElementRef` | Maps references to declared global elements by QName. | Collections holding global element refs. |
| `@XmlElements` | Describes multiple element-name choices for one property. | Content corresponding to `xs:choice`. |
| `@XmlEnum` / `@XmlEnumValue` | Maps XSD enumerations. | `NEW`, `SHIPPED`. |

### `@XmlAccessorType` and Double-Marshalling Errors

Suppose a class has both a `requestId` field and a `getRequestId()` getter. With an inconsistent access strategy and annotations, JAXB may see two properties or fail with a duplicate property error.

```java
@XmlAccessorType(XmlAccessType.FIELD)
public class Example {
    @XmlElement
    private String requestId;

    public String getRequestId() {
        return requestId;
    }
}
```

With `FIELD`, JAXB binds the field while the getter serves the Java API. In hand-written code, you can use `PROPERTY` to bind getters/setters instead of fields, but avoid annotating both sides in a way that creates duplicate mappings.

### `@XmlAttribute` Does Not Inherit the Element's Default Namespace

Example `source`:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/order/v1"
    source="portal">
    ...
</ord:SubmitOrderRequest>
```

`source` is an **unqualified (namespaceless) attribute** per the sample XSD. Having an `ord` prefix on the root element does not put `source` into the `ord` namespace. If an attribute must carry a namespace, it needs an active namespace mapping and is normally prefixed in XML.

### Collection Wrappers: Distinguish Code-First Structures from Existing XSDs

If a contract has:

```xml
<ord:lines>
    <ord:line>
        <ord:sku>BOOK-1</ord:sku>
    </ord:line>
    <ord:line>
        <ord:sku>PEN-2</ord:sku>
    </ord:line>
</ord:lines>
```

a hand-written mapping **might** use:

```java
@XmlElementWrapper(name = "lines")
@XmlElement(name = "line")
private java.util.List<OrderLine> lines;
```

However, XJC generating from XSD may instead generate a **wrapper class `Lines`** containing a `line` list rather than `@XmlElementWrapper`. Treat generated code as the product of the contract and binding compiler; do not swap it for different annotations without verifying marshalled XML against the schema.

## 9. Named Types and Global Elements: When `JAXBElement`/`ObjectFactory` Is Needed

Revisit the two declarations in `order-v1.xsd`:

```xml
<xs:complexType name="OrderResultType">
    <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="accepted" type="xs:boolean"/>
    </xs:sequence>
</xs:complexType>

<xs:element name="SubmitOrderResponse"
            type="ord:OrderResultType"/>
```

`OrderResultType` describes the **XML type content**. `SubmitOrderResponse` defines the **global element name** carrying that content.

Separating these two concepts matters because a single named type can be reused by multiple global elements. If every type were automatically treated as a fixed root, JAXB would not know whether to emit `SubmitOrderResponse` or another element sharing that type.

In this case, a generated class usually looks like:

```java
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "OrderResultType", propOrder = {
    "orderId",
    "accepted"
})
public class OrderResultType {
    @XmlElement(required = true)
    protected String orderId;
    protected boolean accepted;

    // Getters/setters omitted.
}
```

And `ObjectFactory` creates a wrapper carrying the global element's QName:

```java
package org.example.order.contract;

import javax.xml.namespace.QName;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.annotation.XmlElementDecl;
import jakarta.xml.bind.annotation.XmlRegistry;

@XmlRegistry
public class ObjectFactory {

    private static final String NS =
        "https://example.org/contracts/order/v1";

    private static final QName RESPONSE_QNAME =
        new QName(NS, "SubmitOrderResponse");

    @XmlElementDecl(
        namespace = "https://example.org/contracts/order/v1",
        name = "SubmitOrderResponse"
    )
    public JAXBElement<OrderResultType> createSubmitOrderResponse(
            OrderResultType value) {
        return new JAXBElement<>(
            RESPONSE_QNAME, OrderResultType.class, null, value);
    }
}
```

This is an **abbreviated example** keeping only one factory method to explain the mapping. A real `ObjectFactory` generated by XJC may include additional creation methods and annotations. Use the factory provided by the code generator and avoid duplicating boilerplate unnecessarily.

Usage:

```java
OrderResultType result = new OrderResultType();
result.setOrderId("ORD-9001");
result.setAccepted(true);

ObjectFactory factory = new ObjectFactory();
JAXBElement<OrderResultType> response =
    factory.createSubmitOrderResponse(result);
```

`response.getName()` returns the QName `{https://example.org/contracts/order/v1}SubmitOrderResponse`. `response.getValue()` returns the `OrderResultType` object.

**Important:** `JAXBElement` supplies the root element name via QName; `@XmlType` continues to describe the inner type. Never add `@XmlRootElement(name="SubmitOrderResponse")` to `OrderResultType` just to avoid `JAXBElement` if the type can be shared by multiple elements or if doing so diverges from the contract.

The `javax.xml.namespace.QName` class belongs to the JDK and retains the `javax.xml.namespace` package even in a Jakarta JAXB stack.

## 10. Practical Marshalling and Unmarshalling with Jakarta JAXB

To illustrate object ↔ XML conversion directly, assume the classes and factory from the previous section were fully generated with getters and setters. Example with Java 17 and Jakarta JAXB:

```java
import java.math.BigInteger;
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.Marshaller;
import jakarta.xml.bind.Unmarshaller;

import org.example.order.contract.ObjectFactory;
import org.example.order.contract.OrderResultType;
import org.example.order.contract.SubmitOrderRequest;

// JAXBContext registers the contract classes and factory.
JAXBContext context = JAXBContext.newInstance(
    SubmitOrderRequest.class,
    OrderResultType.class,
    ObjectFactory.class
);

SubmitOrderRequest request = new SubmitOrderRequest();
request.setRequestId("REQ-1001");
request.setQuantity(BigInteger.valueOf(2));
request.setSource("portal");

Marshaller marshaller = context.createMarshaller();
marshaller.setProperty(Marshaller.JAXB_FORMATTED_OUTPUT, true);

// Has @XmlRootElement: can marshal request directly.
marshaller.marshal(request, System.out);

// For response named type: wrap in JAXBElement with global element QName.
OrderResultType result = new OrderResultType();
result.setOrderId("ORD-9001");
result.setAccepted(true);

JAXBElement<OrderResultType> response =
    new ObjectFactory().createSubmitOrderResponse(result);

marshaller.marshal(response, System.out);
```

This snippet assumes a program context handling `JAXBException`, with XSD-generated classes and a JAXB runtime on the classpath. Its purpose is to clarify the boundary between **object type** and **element name**, not to serve as a standalone `main` program.

Unmarshalling reads XML into an object from its declared root; example:

```java
import java.io.StringReader;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.Unmarshaller;
import javax.xml.transform.stream.StreamSource;

// Assume "xml" contains a valid SubmitOrderResponse per XSD.
Unmarshaller unmarshaller = context.createUnmarshaller();

JAXBElement<OrderResultType> parsed =
    unmarshaller.unmarshal(
        new StreamSource(new StringReader(xml)),
        OrderResultType.class
    );

System.out.println(parsed.getName());
System.out.println(parsed.getValue().getOrderId());
```

The `unmarshal(Source, Class<T>)` overload returns `JAXBElement<T>`, allowing you to inspect the QName directly. Using the untyped `unmarshal(Source)` overload returns either an `@XmlRootElement` class or a `JAXBElement` from `@XmlElementDecl`, depending on the root mapping.

Do not merely cast the unmarshalled result to a Java class and assume the QName was right. In SOAP integrations, a wrong QName can cause endpoint mappings or schema validators to reject the message before it ever reaches business logic.

### Enabling XSD Validation to Enforce the Contract

JAXB can marshal/unmarshal **without automatically checking all XSD constraints**. To catch missing `requestId`, `quantity=-1`, or bad `xs:sequence` ordering, supply a `Schema` to the `Marshaller`/`Unmarshaller`:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

SchemaFactory schemaFactory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);

Schema schema = schemaFactory.newSchema(
    new java.io.File("src/main/resources/xsd/order-v1.xsd")
);

marshaller.setSchema(schema);
unmarshaller.setSchema(schema);
```

When handling untrusted XML, also apply **secure parser settings**: disable or restrict DTDs/external entities, restrict external schema access, bound message size, and load schemas from trusted sources. The snippet above illustrates attaching a schema; it does not replace XXE, entity expansion, and WS-Security protections.

## 11. Usage in Spring OXM and Spring Web Services

Spring OXM provides `Jaxb2Marshaller`, an adapter implementing both `Marshaller` and `Unmarshaller`. It can be shared across SOAP servers and clients.

Example bean configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class XmlBindingConfiguration {

    @Bean
    public Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.order.contract");
        return marshaller;
    }
}
```

`setContextPath` works when the package contains JAXB context artifacts generated by XJC (such as `ObjectFactory` or `jaxb.index`). If a package lacks those metadata files, use `setClassesToBeBound(...)` and verify root element declarations. On modern stacks, generated JAXB classes and runtime must belong to the compatible Jakarta generation.

### SOAP Endpoint Receiving Requests and Returning Responses

Suppose WSDL 1.1 uses `SubmitOrderRequest` as input and `SubmitOrderResponse` as output; each `wsdl:part` references the exact **global element** in the XSD:

```xml
<wsdl:message name="SubmitOrderInput"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <wsdl:part name="parameters" element="ord:SubmitOrderRequest"/>
</wsdl:message>

<wsdl:message name="SubmitOrderOutput"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <wsdl:part name="parameters" element="ord:SubmitOrderResponse"/>
</wsdl:message>
```

In Spring-WS, `@PayloadRoot` routes based on the QName of the **root element inside the SOAP Body**, not the Java class name or complex type name:

```java
import jakarta.xml.bind.JAXBElement;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {

    private static final String NS =
        "https://example.org/contracts/order/v1";

    private final ObjectFactory factory = new ObjectFactory();

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public JAXBElement<OrderResultType> submit(
            @RequestPayload SubmitOrderRequest request) {

        OrderResultType result = new OrderResultType();
        result.setOrderId("ORD-9001");
        result.setAccepted(true);

        return factory.createSubmitOrderResponse(result);
    }
}
```

This abbreviated example omits contract class imports, authorization, and business services. It assumes the JAXB endpoint adapter/`Jaxb2Marshaller` configuration supports those types. In production implementations, handle transactions/idempotency and SOAP Faults according to the contract. The key point is: the **request** has a root via `@XmlRootElement`; the **response** is a `JAXBElement<OrderResultType>` carrying the `SubmitOrderResponse` QName.

### SOAP Client Sending and Receiving JAXB Objects

On a Spring-WS client, `WebServiceTemplate` can use the same marshaller/unmarshaller:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

WebServiceTemplate template = new WebServiceTemplate();
template.setDefaultUri("https://partner.example.org/ws/orders");
template.setMarshaller(orderMarshaller);
template.setUnmarshaller(orderMarshaller);

SubmitOrderRequest request = new SubmitOrderRequest();
request.setRequestId("REQ-1001");
request.setQuantity(java.math.BigInteger.valueOf(2));

Object rawResponse = template.marshalSendAndReceive(request);
```

Here `orderMarshaller` is the `Jaxb2Marshaller` bean defined above. The runtime type of `rawResponse` depends on how JAXB maps the output element and how unmarshalling is configured; in our example with a global element pointing to a named type, the result is typically `JAXBElement<OrderResultType>`. Verify the QName and type before casting.

Endpoint URI, SOAP version, `SOAPAction`, TLS certificates, WS-Security, and timeouts are configured at separate layers. JAXB annotations describe only the **XML payload**; they do not configure HTTP, the SOAP Envelope, or digital signatures.

## 12. When XML Differs from Expectations: Diagnosing Errors from Annotations

| Symptom | Common Cause | What to Check |
|---|---|---|
| `unable to marshal ... missing @XmlRootElement` | Class is a named type without a root element wrapper. | Use `ObjectFactory`/`JAXBElement` matching the global element in XSD. |
| `unexpected element (uri:..., local:...)` | Actual root QName differs from mapping, or package namespace is wrong. | Compare `@XmlRootElement`/`@XmlElementDecl` and `@XmlSchema` against XSD and SOAP Body. |
| Payload has a different prefix than sample XML | JAXB may pick a different prefix while keeping the same namespace. | Check QNames; avoid comparing raw XML by prefix. |
| Child elements lack a namespace | Package lacks/mismatches `@XmlSchema`, or `@XmlElement(namespace)` is wrong. | Check `elementFormDefault` and child expanded names. |
| XSD rejects element ordering | `propOrder` differs from `xs:sequence`, or mappings were hand-edited. | Compare XSD sequence and generated code; regenerate. |
| XML omits a required element | Java field is `null` and JAXB validation is not enabled. | Check `required`, input data, and enable XSD validation. |
| Java primitive cannot represent "absent" | `minOccurs=0` mapped to primitive or mismatched binding. | Check nullable wrapper types or binding customizations. |
| Invalid `xsi:nil` | Nil used on a non-nillable element. | Compare `nillable`, `minOccurs`, and `JAXBElement` mapping. |
| Attribute emitted as child element | `@XmlElement` used instead of `@XmlAttribute`. | Check the `xs:attribute` declaration. |
| JAXB context reports duplicate property | Both field and getter are bound improperly. | Check `@XmlAccessorType` and annotation placement. |
| Client/endpoint runs, yet partner schema rejects it | Generated JAXB came from an older schema or runtime lacks validation. | Compare published XSD/WSDL versions, regenerate code, and run contract tests. |
| JAXB-related `ClassNotFoundException`/`NoClassDefFoundError` | Missing runtime/API or mixed `javax.xml.bind` and `jakarta.xml.bind`. | Inspect dependency tree for your Java/Spring versions. |

### Do Not Confuse XML Structure with SOAP Faults

`@XmlRootElement` and `@XmlElement` can describe a **business payload** or an **element inside a Fault detail**, yet a SOAP Fault has its own protocol structure. SOAP 1.1 example:

```xml
<soap:Body xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Fault>
        <faultcode>soap:Client</faultcode>
        <faultstring>Order request is invalid</faultstring>
        <detail>
            <ord:ValidationFault
                xmlns:ord="https://example.org/contracts/order/v1">
                <ord:code>INVALID_ORDER</ord:code>
            </ord:ValidationFault>
        </detail>
    </soap:Fault>
</soap:Body>
```

The `ord:ValidationFault` element can be mapped by JAXB from XSD, but **declaring a JAXB class does not make Spring-WS automatically emit contract-compliant Fault details**. You must configure exception handling, interceptors, or Fault resolvers and test real SOAP Fault output.

Likewise, valid XSD structure does not prove a valid WS-Security signature, Timestamp, or trusted certificate. Security controls form an additional verification layer.

## 13. Contract-First: Regenerating Code When the XSD Changes

A proper workflow for integration services:

```mermaid
flowchart TD
    A["Approved XSD/WSDL"] --> B["Generate JAXB via XJC/plugin"]
    B --> C["Inspect @XmlRootElement, @XmlType, @XmlElement, ObjectFactory"]
    C --> D["Configure Spring OXM / SOAP endpoint & client"]
    D --> E["Marshal/unmarshal golden XML messages"]
    E --> F["Validate XML against XSD, verify SOAP QNames"]
    F --> G["Test SOAP request/response/Fault with partner"]
```

For Spring Boot 3.x / Spring-WS 4.x and modern Jakarta stacks, JAXB-generated code typically uses `jakarta.xml.bind.annotation.*`. Legacy stacks may use `javax.xml.bind.annotation.*`. Do not mix the two API and runtime families arbitrarily. Meanwhile, standard JDK XML packages such as `javax.xml.namespace.QName` and `javax.xml.validation.SchemaFactory` retain `javax.xml` names.

XSD changes requiring special attention:

- **Changing `targetNamespace`:** root and child QNames may change; annotations and package mappings must be regenerated.
- **Renaming a global element:** `@XmlRootElement` or `@XmlElementDecl`/`ObjectFactory` must reflect the new name.
- **Renaming a named type:** `@XmlType(name=...)` and the corresponding Java type may change; do not assume the Java API stays intact.
- **Reordering `xs:sequence`:** impacts `propOrder` and wire messages.
- **Adding a `minOccurs=1` field:** older clients omitting the field can break compatibility.
- **Adding a `minOccurs=0` field:** usually preserves older requests, yet older consumers/clients reading new responses must still be tested.
- **Changing `nillable`/enum/pattern:** changes accepted content and may alter Java bindings and validation.

Never treat the generated-sources folder as a permanent place to edit the contract. When you need to change packages, naming rules, or a mapping form, use a **JAXB binding customization** (if supported by the generator) or update the XSD, then regenerate deterministically in the build.

## 14. Testing JAXB: Right QName, Right Order, Right Schema

A strong test suite does more than call `marshal` and assert no exception was thrown. Verify the exact guarantees published by the contract.

| Case | Input | What to Verify |
|---|---|---|
| P01 | Complete `SubmitOrderRequest` | Root has QName `{https://example.org/contracts/order/v1}SubmitOrderRequest`. |
| P02 | Valid `requestId` and `quantity` | Child element order matches `xs:sequence` and values serialize accurately. |
| P03 | `memo=null` | Optional element is omitted per mapping/XSD. |
| P04 | `source="portal"` | Emits XML attribute `source`, not child element `<source>`. |
| P05 | Response using `ObjectFactory` | Root QName is `SubmitOrderResponse`; inner type is `OrderResultType`. |
| P06 | Prefix `ord` changed to `x` with same URI | Unmarshalling/validation still accepts it as the same QName. |
| N01 | `quantity=-1` | XSD validation rejects `xs:positiveInteger` violation. |
| N02 | XML missing `requestId` | XSD validation rejects missing required element. |
| N03 | XML places `quantity` before `requestId` | XSD validation rejects `xs:sequence` violation. |
| N04 | Payload uses namespace `.../order/v2` | Does not match `v1` global element QName. |
| N05 | `memo xsi:nil="true"` with current XSD | XSD validation rejects because `nillable` defaults to `false`. |
| N06 | Directly marshalling `OrderResultType` without root wrapper | JAXB reports missing `@XmlRootElement`; use `JAXBElement`. |

### Standalone Schema Verification

Java snippet illustrating one way to enable XSD validation with Jakarta JAXB:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Marshaller;

SchemaFactory schemaFactory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);

Schema schema = schemaFactory.newSchema(
    new java.io.File("src/main/resources/xsd/order-v1.xsd")
);

JAXBContext context =
    JAXBContext.newInstance(SubmitOrderRequest.class);

Marshaller marshaller = context.createMarshaller();
marshaller.setSchema(schema);
marshaller.marshal(request, System.out);
```

This is the core test logic; in a real application, import the contract classes, initialize `request`, and handle exceptions. Here the XSD is a **project-controlled file**, never a schema specified arbitrarily by an XML sender. For untrusted XML, harden the parser and restrict external DTD/schema access even when validation is enabled.

### Testing at the Spring-WS Level

Combine these testing layers:

1. **JAXB unit tests:** verify QNames and marshalled/unmarshalled XML structure.
2. **XSD validation tests:** verify valid/invalid payloads against the schema independently of whether the marshaller validates automatically.
3. **Endpoint tests:** use `MockWebServiceClient` to send real SOAP payloads and verify `@PayloadRoot` and responses/Faults.
4. **Client tests:** use `MockWebServiceServer` to inspect outgoing XML requests from `WebServiceTemplate` and unmarshalling of SOAP responses/Faults.
5. **Transport/security tests:** test HTTP, TLS, WS-Security, and certificates, since JAXB annotations do not cover those layers.
6. **Compatibility tests:** test against published WSDLs/XSDs and golden messages; avoid asserting specific XML prefixes since prefixes can vary without changing QNames.

A sound way to assert XML is with a namespace-aware XML parser/XPath or namespace-aware XML comparison tool; never fail a raw string assertion simply because JAXB used `ns2` instead of `ord`.

## 15. Hands-On Exercise: Reading Annotations and Predicting XML

Given the class:

```java
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "PaymentType", propOrder = {
    "transactionId",
    "amount"
})
public class PaymentType {

    @XmlElement(name = "transactionId", required = true)
    protected String transactionId;

    @XmlElement(name = "amount", required = true)
    protected java.math.BigDecimal amount;
}
```

And factory:

```java
@XmlElementDecl(namespace = "urn:example:payment",
                name = "SubmitPayment")
public JAXBElement<PaymentType> createSubmitPayment(
        PaymentType value) {
    return new JAXBElement<>(
        new javax.xml.namespace.QName(
            "urn:example:payment", "SubmitPayment"),
        PaymentType.class, null, value);
}
```

Assume child elements `transactionId` and `amount` are also mapped into the `urn:example:payment` namespace via the corresponding package-level configuration.

**Determine:**

1. Is `PaymentType` an XML type or an XML root element?
2. When marshalling a `PaymentType` object directly, why might the root QName be missing?
3. When marshalling `createSubmitPayment(payment)`, what is the root element name?
4. If `amount` is moved before `transactionId` in `propOrder` while the XSD mandates the original order, what risk arises?
5. Is `@XmlElement(required=true)` enough to guarantee the Java field `amount` can never be null?
6. If the prefix changes from `p` to `pay` while keeping the same URI, do the two XML documents differ in QName?

**Reference answers:**

1. `PaymentType` maps a **named XML type**; the class does not declare `@XmlRootElement`.
2. A separate global element name is required to marshal as a root; `JAXBElement` supplies that information.
3. The root QName is `{urn:example:payment}SubmitPayment`.
4. The XML may emit children out of order and be rejected by the XSD validator.
5. No. Explicit validation/data checks are needed; the annotation does not enforce all runtime constraints.
6. No QName difference as long as the namespace URI and local name remain the same.

## 16. Summary

`@XmlRootElement` describes the **root element name**, `@XmlType` describes the **XML schema type and element property order**, and `@XmlElement` maps a **field/property to a child element**. They work alongside `@XmlSchema` for namespaces, `@XmlAccessorType` for field/property binding strategies, `@XmlAttribute` for attributes, and `JAXBElement`/`ObjectFactory` whenever a named type is used by a global element with its own QName.

In **contract-first** Spring Web Services, read the XSD first, generate JAXB with a compatible toolchain, inspect QNames and `propOrder` in generated code, and only then wire `Jaxb2Marshaller`, `@PayloadRoot`, and SOAP clients. Annotations map XML structure, but they do not replace XSD validation, SOAP Fault handling, XML security, WS-Security, or compatibility testing. A reliable integration system requires accurate mappings, a clearly published contract, and tests against real SOAP messages.
