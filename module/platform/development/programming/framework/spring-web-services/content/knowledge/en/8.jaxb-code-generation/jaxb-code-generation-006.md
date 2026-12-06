# ObjectFactory, JAXBElement, and Global Elements

## 1. Why Do ObjectFactory and JAXBElement Appear When Generating Java from XSD?

When developing **contract-first** SOAP services with Spring Web Services (Spring-WS), teams typically design the XSD/WSDL first and then use JAXB/XJC to generate Java classes. Alongside familiar classes like `GetOrderRequestType` or `OrderSummaryType`, the generated output usually includes `ObjectFactory`, `package-info.java`, and methods returning `JAXBElement<T>`.

Newcomers often think `JAXBElement<T>` is just redundant boilerplate that can be stripped away to pass `T` directly. In many cases, doing so leaves the marshaller without a **root element name**, or destroys the ability to distinguish elements that **share the same Java type yet have different QNames**.

Separate two concepts right from the start:

- **XML Schema type** describes what structure and data types exist. JAXB usually maps a named complex type to a **Java class**.
- **XML element declaration** describes an element's name, namespace, type, and properties such as nillable, default, or scope. JAXB can represent an element declaration via `@XmlRootElement` or via `@XmlElementDecl` with `JAXBElement<T>`.

A Java object can contain every request field and still **lack the information needed to marshal into the exact XML element**. The root element inside a SOAP Body requires a QName, not just a Java class.

This lesson belongs to the **JAXB Code Generation** chapter of the **SPRING_WEB_SERVICES** module. You will learn how to read XJC output, understand the role of `ObjectFactory`, create and consume `JAXBElement`, use bindings inside `@Endpoint` and SOAP clients, and test the XSD/WSDL contract for reliable integration.

After this lesson, you will be able to:

1. Distinguish **global element**, **named complex type**, and **QName**.
2. Explain why some generated classes have `@XmlRootElement` while others require `ObjectFactory.create...(...)`.
3. Use `JAXBElement<T>` properly with `@XmlElementDecl`, understanding `name`, `declaredType`, `scope`, `value`, and `nil`.
4. Marshal/unmarshal a SOAP payload and verify its QName before running business logic.
5. Map generated bindings into domain models without directly modifying generated code.
6. Diagnose errors such as "missing `@XmlRootElement`", wrong namespaces, and misconfigured `JAXBContext`.
7. Test both JAXB bindings and Spring-WS endpoints/clients in a **contract-first** style.

## 2. Differences Between a Global Element and a Named Complex Type

### 2.1. Global Elements Have Their Own XML Identity

Consider `orders-v1.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
            <xs:element name="status" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetOrderRequest"
                type="ord:GetOrderRequestType"/>

    <xs:element name="CheckOrderRequest"
                type="ord:GetOrderRequestType"/>

    <xs:element name="GetOrderResponse"
                type="ord:GetOrderResponseType"/>
</xs:schema>
~~~

This schema declares **two global elements using the same named complex type**:

~~~text
Global element QName: {urn:example:orders:v1}GetOrderRequest
Global element QName: {urn:example:orders:v1}CheckOrderRequest

Named type QName:      {urn:example:orders:v1}GetOrderRequestType
~~~

The two global elements share identical structure, yet they **do not share the same XML name**.

First example:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
~~~

Second example:

~~~xml
<ord:CheckOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1001</ord:orderId>
</ord:CheckOrderRequest>
~~~

Both can hold the same Java object with an `orderId` field. Yet a SOAP operation expecting `GetOrderRequest` will not automatically treat `CheckOrderRequest` as the same root element. **Identical data types do not make QNames identical.**

### 2.2. What Is a Global Element?

In XSD, a global element declaration is an `xs:element` declared **directly beneath `xs:schema`**:

~~~xml
<xs:schema ...>
    <xs:element name="GetOrderRequest"
                type="ord:GetOrderRequestType"/>
</xs:schema>
~~~

A global element has a QName in the schema's `targetNamespace`. WSDL can reference it directly to describe the root element inside the SOAP Body.

By contrast, `orderId` inside `xs:sequence` is a **local element declaration**:

~~~xml
<xs:complexType name="GetOrderRequestType">
    <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
    </xs:sequence>
</xs:complexType>
~~~

With `elementFormDefault="qualified"`, the local element `orderId` also carries a namespace in XML instances, yet it does not become a global element that WSDL messages can reference independently.

### 2.3. Type QNames and Element QNames Serve Different Roles

| Item | Example QName | Role |
|---|---|---|
| Named XSD type | `{urn:example:orders:v1}GetOrderRequestType` | Data structure containing `orderId` |
| Global request element | `{urn:example:orders:v1}GetOrderRequest` | Request root element |
| Another global element using the same type | `{urn:example:orders:v1}CheckOrderRequest` | Root element with a different meaning |
| Global response element | `{urn:example:orders:v1}GetOrderResponse` | Response root element |

The **namespace URI + local name** determines the QName. Prefixes like `ord`, `o`, or a default namespace are merely XML syntax; different prefixes bound to the same URI yield the exact same QName.

## 3. From XSD to Java: Inspecting XJC Output

XJC is the tool that generates JAXB bindings from XML Schema. Exact tools and invocations depend on Jakarta/Javax versions, Maven/Gradle, and the build environment, while the mapping principles stay the same.

An illustrative XJC command:

~~~bash
# Assume a compatible XJC is installed and the output directory exists
xjc -d generated-sources \
    -p com.example.integration.orders.v1 \
    src/main/resources/xsd/orders-v1.xsd
~~~

From the sample XSD, a generated binding set might contain:

~~~text
com/example/integration/orders/v1/
├── GetOrderRequestType.java
├── GetOrderResponseType.java
├── ObjectFactory.java
└── package-info.java
~~~

**This layout is illustrative**, not a guarantee of exact files or methods across every XJC version. Output can differ when using custom bindings, external binding files, or XSDs with anonymous complex types.

In modern Spring-WS projects using Jakarta JAXB, imports are typically `jakarta.xml.bind.*`. Older Java EE/JAXB projects may use `javax.xml.bind.*`. Choose compatible API/runtime and XJC versions; never mix the two package families.

### 3.1. Java Class Representing a Named Complex Type

Typical generated output:

~~~java
package com.example.integration.orders.v1;

import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(
    name = "GetOrderRequestType",
    propOrder = {"orderId"}
)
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
~~~

This class models the **type's** data. In this scenario, XJC may **omit `@XmlRootElement`** on `GetOrderRequestType`, because both `GetOrderRequest` and `CheckOrderRequest` use that same type. There is no single root name to hardcode onto the class.

If you write:

~~~java
GetOrderRequestType request = new GetOrderRequestType();
request.setOrderId("ORD-1001");
~~~

the object holds data, yet it has not specified whether the caller wants XML root `GetOrderRequest` or `CheckOrderRequest`. This is where **ObjectFactory and JAXBElement** become essential.

### 3.2. package-info.java Holds Package-Level XML Metadata

XJC typically generates `package-info.java` with namespace metadata:

~~~java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "urn:example:orders:v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package com.example.integration.orders.v1;
~~~

The XML namespace does not need to match the Java package name. Packages organize Java code; QNames form the public integration interface. Package bindings can be changed through XJC configuration as long as namespaces and annotations remain intact.

## 4. What Is ObjectFactory?

`ObjectFactory` generated by XJC is a **registry/factory in the JAXB binding package**, usually annotated with `@XmlRegistry`. It provides two groups of methods:

1. Creating instances of Java classes matching XSD complex types.
2. Creating `JAXBElement<T>` wrappers carrying the QName and metadata of an XML element declaration.

Abbreviated example:

~~~java
package com.example.integration.orders.v1;

import javax.xml.namespace.QName;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.annotation.XmlElementDecl;
import jakarta.xml.bind.annotation.XmlRegistry;

@XmlRegistry
public class ObjectFactory {

    private static final QName GET_ORDER_REQUEST_QNAME =
        new QName(
            "urn:example:orders:v1",
            "GetOrderRequest"
        );

    private static final QName CHECK_ORDER_REQUEST_QNAME =
        new QName(
            "urn:example:orders:v1",
            "CheckOrderRequest"
        );

    private static final QName GET_ORDER_RESPONSE_QNAME =
        new QName(
            "urn:example:orders:v1",
            "GetOrderResponse"
        );

    public ObjectFactory() {
    }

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
            GET_ORDER_REQUEST_QNAME,
            GetOrderRequestType.class,
            null,
            value
        );
    }

    @XmlElementDecl(
        namespace = "urn:example:orders:v1",
        name = "CheckOrderRequest"
    )
    public JAXBElement<GetOrderRequestType> createCheckOrderRequest(
            GetOrderRequestType value) {

        return new JAXBElement<>(
            CHECK_ORDER_REQUEST_QNAME,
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
            GET_ORDER_RESPONSE_QNAME,
            GetOrderResponseType.class,
            null,
            value
        );
    }
}
~~~

Constant names and constructor details may vary in actual XJC-generated files. The key takeaway is the **pair of methods**:

~~~java
createGetOrderRequestType()          // creates the data-holding object
createGetOrderRequest(requestType)    // creates the XML element carrying the right QName
~~~

Do not confuse JAXB's `ObjectFactory` with `org.springframework.beans.factory.ObjectFactory`, which is a Spring bean provider interface. Both share a name yet belong to entirely different APIs and purposes.

### 4.1. Which Declarations Does @XmlRegistry Help JAXB Discover?

`@XmlRegistry` marks a class holding factory methods for JAXB. `@XmlElementDecl` attaches metadata linking an **element declaration QName** to a `JAXBElement` factory method.

When creating a `JAXBContext` for a package containing `ObjectFactory`, the runtime uses these declarations to discover that:

- Global element `{urn:example:orders:v1}GetOrderRequest` exists.
- Its inner value has declared type `GetOrderRequestType`.
- `CheckOrderRequest` shares the same declared type yet is a distinct declaration.
- Any scoped element declarations apply only within their respective enclosing types.

That is why, when configuring `JAXBContext` or Spring's `Jaxb2Marshaller`, passing the binding package's context path is usually more important than registering a single data class in isolation.

### 4.2. Why Must You Never Directly Edit Generated ObjectFactory Files?

Generated files are recreated whenever the XSD or XJC configuration changes. If you edit `@XmlElementDecl` or QNames by hand, the next build will overwrite your changes or desynchronize Java code from the XSD.

Instead:

- Edit the **XSD** when a contract change is intentional.
- Edit **binding customizations** and XJC config to alter how Java is generated.
- Write **dedicated adapters/mappers** to convert between JAXB bindings and domain models.
- Keep generated code at the integration boundary rather than exposing it as domain API across every layer.

## 5. What Information Does JAXBElement<T> Represent?

`JAXBElement<T>` is the Java type representing an XML element declaration and its value. Do not view it as just "a wrapper around `T`".

A `JAXBElement<GetOrderRequestType>` holds these core details:

| Member | Example | Meaning |
|---|---|---|
| `getName()` | `{urn:example:orders:v1}GetOrderRequest` | Element QName |
| `getDeclaredType()` | `GetOrderRequestType.class` | Declared type of the element |
| `getScope()` | Global scope | Element declaration scope |
| `getValue()` | `GetOrderRequestType` object | Element payload data |
| `isNil()` | true/false | Nil state represented by JAXB |

Example:

~~~java
ObjectFactory factory = new ObjectFactory();

GetOrderRequestType data = factory.createGetOrderRequestType();
data.setOrderId("ORD-1001");

JAXBElement<GetOrderRequestType> root =
    factory.createGetOrderRequest(data);

System.out.println(root.getName());
// {urn:example:orders:v1}GetOrderRequest

System.out.println(root.getDeclaredType());
// class com.example.integration.orders.v1.GetOrderRequestType

System.out.println(root.getValue().getOrderId());
// ORD-1001
~~~

If you reuse `data` with a different factory method:

~~~java
JAXBElement<GetOrderRequestType> other =
    factory.createCheckOrderRequest(data);
~~~

then:

~~~java
root.getValue() == other.getValue()  // true
root.getName().equals(other.getName()) // false
~~~

**The exact same Java object can appear under two different root elements**, thanks to wrappers carrying distinct QNames.

### 5.1. QName Is the Element's Identity

A QName has two parts used for matching:

~~~java
QName requestName =
    new QName("urn:example:orders:v1", "GetOrderRequest");
~~~

Prefixes are formatting choices picked by the XML writer. These two XML snippets share the same element QName:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1"/>
~~~

~~~xml
<x:GetOrderRequest xmlns:x="urn:example:orders:v1"/>
~~~

JAXB may emit different prefixes during marshalling while still producing valid contract XML. In tests, compare QNames and validate schemas instead of matching raw prefix strings.

### 5.2. Declared Type Differs from Runtime Type

`getDeclaredType()` gives the element's declared schema type. Where polymorphism is supported, the runtime value may be a valid subtype, and XML may require `xsi:type` or matching XSD constructs to express the concrete type.

Thus:

- QName answers "which element is this?".
- Declared type answers "which type was declared for the element?".
- Runtime value answers "which data object is currently held?".

Never use `value.getClass()` alone to infer the QName or WSDL operation.

### 5.3. Scope: Global vs. Local Element Declarations

An element may be declared globally in the schema or locally inside a complex type. `@XmlElementDecl` can specify `scope` for local elements.

Illustrative metadata:

~~~java
@XmlElementDecl(
    namespace = "urn:example:orders:v1",
    name = "deliveryNote",
    scope = UpdateOrderRequestType.class
)
public JAXBElement<String> createUpdateOrderRequestTypeDeliveryNote(
        String value) {
    // Exact method generated by XJC may differ.
    return new JAXBElement<>(
        DELIVERY_NOTE_QNAME,
        String.class,
        UpdateOrderRequestType.class,
        value
    );
}
~~~

A scoped `deliveryNote` element is not equivalent to a global element with the exact same local name. Scope lets JAXB bind the declaration to the right context during parsing and serialization.

## 6. @XmlRootElement vs. @XmlElementDecl: Two Ways to Represent an XML Root

### 6.1. When a Class Has @XmlRootElement

For a global element with an **anonymous complex type**:

~~~xml
<xs:element name="PingRequest">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="message" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
~~~

XJC can usually generate a class carrying root metadata directly:

~~~java
@XmlRootElement(
    name = "PingRequest",
    namespace = "urn:example:orders:v1"
)
public class PingRequest {
    // Fields, getters/setters, and JAXB metadata.
}
~~~

When the class has an appropriate `@XmlRootElement`, you can marshal an instance directly:

~~~java
PingRequest ping = new PingRequest();
ping.setMessage("hello");

marshaller.marshal(ping, System.out);
~~~

### 6.2. When Multiple Global Elements Share a Named Complex Type

In the initial XSD:

~~~xml
<xs:complexType name="GetOrderRequestType">...</xs:complexType>

<xs:element name="GetOrderRequest"
            type="ord:GetOrderRequestType"/>

<xs:element name="CheckOrderRequest"
            type="ord:GetOrderRequestType"/>
~~~

there is no single unique root name for `GetOrderRequestType`. XJC typically generates `@XmlElementDecl` and `JAXBElement<GetOrderRequestType>` instead of pinning one `@XmlRootElement` onto the type class.

This is logically sound XML design, not a codegen bug.

| Scenario | Common Binding Style |
|---|---|
| Global element with anonymous complex type | Class annotated with `@XmlRootElement` |
| Global element using a named complex type | Named type class + `ObjectFactory`/`JAXBElement` |
| Multiple global elements sharing one named type | QNames must be distinguished; `JAXBElement` is the natural choice |
| Local element with complex scope/nil/element ref | Often uses `@XmlElementRef` and `JAXBElement` |
| Custom JAXB bindings | Output may change per customization and generator |

**Caution:** These are typical XJC tendencies, not an absolute rule that "every global element always produces `JAXBElement`" or "every anonymous type always gets `@XmlRootElement`". Always inspect the generated code rather than guessing.

### 6.3. Should You Manually Add @XmlRootElement for Easier Marshalling?

Never edit generated classes manually just to avoid using `ObjectFactory`. When two global elements share a type, hardcoding a root name onto the class forces code to always marshal the same element name, breaking the other element declaration.

The proper solution is to create the wrapper via the factory and pass `JAXBElement` to the marshaller.

## 7. Practical Marshalling into XML with the Right Root Element

Assume the binding package is `com.example.integration.orders.v1` with `ObjectFactory` as shown earlier.

~~~java
import java.io.StringWriter;

import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.Marshaller;

import com.example.integration.orders.v1.GetOrderRequestType;
import com.example.integration.orders.v1.ObjectFactory;

public class MarshalExample {

    public static void main(String[] args) throws Exception {
        ObjectFactory factory = new ObjectFactory();

        GetOrderRequestType request =
            factory.createGetOrderRequestType();
        request.setOrderId("ORD-1001");

        JAXBElement<GetOrderRequestType> root =
            factory.createGetOrderRequest(request);

        JAXBContext context = JAXBContext.newInstance(
            "com.example.integration.orders.v1"
        );

        Marshaller marshaller = context.createMarshaller();
        marshaller.setProperty(
            Marshaller.JAXB_FORMATTED_OUTPUT,
            Boolean.TRUE
        );

        StringWriter xml = new StringWriter();
        marshaller.marshal(root, xml);

        System.out.println(xml);
    }
}
~~~

Sample output (prefix/formatting may vary by JAXB implementation):

~~~xml
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<ns2:GetOrderRequest xmlns:ns2="urn:example:orders:v1">
    <ns2:orderId>ORD-1001</ns2:orderId>
</ns2:GetOrderRequest>
~~~

What to verify:

~~~text
Root QName  = {urn:example:orders:v1}GetOrderRequest
Child QName = {urn:example:orders:v1}orderId
Value       = ORD-1001
~~~

Do not treat the `ns2` prefix as a bug: prefixes are not part of QNames. Likewise, avoid exact byte-for-byte string assertions requiring specific namespace declarations or attribute ordering unless specified by the contract.

### 7.1. What Happens If You Marshal GetOrderRequestType Directly?

Example:

~~~java
GetOrderRequestType request = new GetOrderRequestType();
request.setOrderId("ORD-1001");

// Throws MarshalException if the class has no root mapping:
marshaller.marshal(request, System.out);
~~~

A common error looks like:

~~~text
unable to marshal type "...GetOrderRequestType"
as an element because it is missing an @XmlRootElement annotation
~~~

**Cause:** `GetOrderRequestType` is a JAXB type class, so the runtime does not know which root QName to use when marshalling it directly.

**Fix:** Wrap it in a `JAXBElement` via the right factory method:

~~~java
JAXBElement<GetOrderRequestType> root =
    new ObjectFactory().createGetOrderRequest(request);

marshaller.marshal(root, System.out);
~~~

Never work around this by arbitrarily changing the XSD or dropping namespaces. Only modify contracts through approved business/contract updates.

## 8. Unmarshalling: Checking Both Root QName and Value

Suppose we receive this XML:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
~~~

We can decode it using the package `JAXBContext`:

~~~java
import java.io.StringReader;

import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.Unmarshaller;

import javax.xml.namespace.QName;
import javax.xml.transform.stream.StreamSource;

import com.example.integration.orders.v1.GetOrderRequestType;

public class UnmarshalExample {

    public static void main(String[] args) throws Exception {
        String xml =
            "<ord:GetOrderRequest " +
            "xmlns:ord=\"urn:example:orders:v1\">" +
            "<ord:orderId>ORD-1001</ord:orderId>" +
            "</ord:GetOrderRequest>";

        JAXBContext context = JAXBContext.newInstance(
            "com.example.integration.orders.v1"
        );

        Unmarshaller unmarshaller = context.createUnmarshaller();
        Object decoded = unmarshaller.unmarshal(
            new StreamSource(new StringReader(xml))
        );

        if (!(decoded instanceof JAXBElement<?> element)) {
            throw new IllegalArgumentException(
                "Result is not a JAXBElement"
            );
        }

        QName expected = new QName(
            "urn:example:orders:v1",
            "GetOrderRequest"
        );

        if (!expected.equals(element.getName())) {
            throw new IllegalArgumentException(
                "Wrong root QName: " + element.getName()
            );
        }

        Object value = element.getValue();
        if (!(value instanceof GetOrderRequestType request)) {
            throw new IllegalArgumentException(
                "Wrong type for GetOrderRequest"
            );
        }

        System.out.println(request.getOrderId());
    }
}
~~~

This snippet uses modern Java pattern matching for `instanceof`; replace with traditional casts if targeting older Java versions.

In the sample XSD scenario, with a package context recognizing `@XmlElementDecl`, the result is normally `JAXBElement<GetOrderRequestType>`. If a real schema and binding use an `@XmlRootElement` class, `Unmarshaller.unmarshal(...)` may return the class instance directly. Check the result against your actual generated bindings.

### 8.1. Why Check the QName?

If the SOAP Body sends:

~~~xml
<ord:CheckOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1001</ord:orderId>
</ord:CheckOrderRequest>
~~~

JAXB can still decode the value into the **same `GetOrderRequestType` class**, wrapped under `CheckOrderRequest`. If application code only casts `getValue()` and ignores `getName()`, one operation could mistakenly accept another operation's message.

In Spring-WS, `@PayloadRoot` normally handles routing by QName. However, when writing custom SOAP clients, XML adapters, or endpoints using raw JAXB/unmarshallers, verify the QName against the contract.

### 8.2. Unmarshalling with a Declared Type Does Not Automatically Validate the Root

JAXB also supports:

~~~java
JAXBElement<GetOrderRequestType> parsed =
    unmarshaller.unmarshal(
        new StreamSource(new StringReader(xml)),
        GetOrderRequestType.class
    );
~~~

This overload is useful when the caller knows the declared type even if the XML root lacks a registered element declaration. The returned wrapper still carries the XML's root QName. However, **supplying a declared type does not validate that the root QName is declared in the XSD**. Check `parsed.getName()` and enable schema validation if you need to reject off-contract XML.

## 9. JAXBElement and the Distinction Between Absent, Nil, and Empty

Another reason JAXB uses `JAXBElement` is to represent XML states that a single plain Java field cannot capture.

Consider the element:

~~~xml
<xs:element name="deliveryNote"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
~~~

Inside a complex type, the following cases can carry distinct semantics:

**Absent:**

~~~xml
<!-- No deliveryNote in the request -->
~~~

**Present with nil:**

~~~xml
<ord:deliveryNote
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

**Present with empty string:**

~~~xml
<ord:deliveryNote xmlns:ord="urn:example:orders:v1"/>
~~~

**Present with data:**

~~~xml
<ord:deliveryNote xmlns:ord="urn:example:orders:v1">
    Deliver during business hours
</ord:deliveryNote>
~~~

Depending on the XSD and binding style, a property may be generated as `JAXBElement<String>` with `@XmlElementRef`, enabling you to distinguish:

- **Property has no wrapper**: the element was omitted, under that binding.
- **Wrapper present and `isNil()`**: the element is nil.
- **Wrapper present, not nil, value = `""`**: the element is present with an empty string.
- **Wrapper present with normal value**: the element has content.

However, `JAXBElement.isNil()` must not be inferred solely from a Java `null` without checking how the unmarshaller handled the XML. A `JAXBElement` can hold a `null` value or be flagged nil, whereas a plain `String` field collapses absent and nil into `null`. **Verify states using sample XML files with your exact binding and runtime.**

This becomes critical when implementing update operations:

| XML State | Possible Business Meaning |
|---|---|
| Absent | Leave existing value unchanged |
| `xsi:nil="true"` | Clear the field |
| Empty element | Set to empty string |
| Text content | Set new value |

XSD/JAXB does not impose this business convention automatically. Endpoints and mappers must interpret states consistently with the contract-first specification.

## 10. ObjectFactory in a Spring-WS Endpoint

Spring-WS typically routes messages by the QName of the root payload. With the earlier XSD, an endpoint can use the generated binding classes and `JAXBElement` like this:

~~~java
import jakarta.xml.bind.JAXBElement;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

import com.example.integration.orders.v1.GetOrderRequestType;
import com.example.integration.orders.v1.GetOrderResponseType;
import com.example.integration.orders.v1.ObjectFactory;

@Endpoint
public class GetOrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrderApplicationService orderService;
    private final ObjectFactory factory = new ObjectFactory();

    public GetOrderEndpoint(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public JAXBElement<GetOrderResponseType> getOrder(
            @RequestPayload
            JAXBElement<GetOrderRequestType> requestElement) {

        GetOrderRequestType request =
            requestElement.getValue();

        String status =
            orderService.findStatus(request.getOrderId());

        GetOrderResponseType response =
            factory.createGetOrderResponseType();

        response.setOrderId(request.getOrderId());
        response.setStatus(status);

        return factory.createGetOrderResponse(response);
    }
}
~~~

This example assumes the application has configured compatible JAXB payload processors/marshallers and that `OrderApplicationService` exposes `findStatus(String)`. Spring-WS supports `JAXBElement` through appropriate method argument/return value processors; actual configuration depends on the framework version and JAXB setup. If an endpoint uses `@XmlRootElement` classes or `@RequestPayload Source`, the signature will differ.

Key points:

1. `@PayloadRoot` routes by QName `{urn:example:orders:v1}GetOrderRequest`.
2. JAXB unmarshals the request XML into an object or `JAXBElement` per binding.
3. Business logic processes data from `GetOrderRequestType`.
4. `ObjectFactory.createGetOrderResponse(...)` attaches the proper root QName to the response.
5. Spring-WS marshals it into the SOAP Body and wraps it in a SOAP Envelope matching the SOAP version.

Returning `GetOrderResponseType` directly when the class lacks `@XmlRootElement` can fail marshalling. The factory prevents that error.

### 10.1. Why Not Pass Raw JAXBElement Deep into the Domain?

`JAXBElement` carries XML contract metadata: QName, scope, and nil flags. Domain services normally care only about business concepts such as `OrderId`, `OrderStatus`, or order lookup commands.

A clean separation:

~~~text
SOAP XML (GetOrderRequest element)
                |
Spring-WS @PayloadRoot + JAXB
                |
JAXBElement<GetOrderRequestType>
                |
Endpoint/mapper
                |
Application service / domain
                |
GetOrderResponseType
                |
ObjectFactory.createGetOrderResponse(...)
                |
SOAP XML (GetOrderResponse element)
~~~

Keeping JAXB-generated code inside the integration layer lets internal domain models evolve without affecting published QNames or WSDLs.

## 11. Using JAXBElement with Spring WebServiceTemplate

Spring-WS SOAP clients typically use `WebServiceTemplate` together with `Jaxb2Marshaller`.

A JAXB marshaller bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class SoapClientBindingConfig {

    @Bean
    public Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();

        marshaller.setContextPath(
            "com.example.integration.orders.v1"
        );

        return marshaller;
    }
}
~~~

The context path points to the package containing the JAXB-generated classes and `ObjectFactory`. If multiple binding packages are used, configure context paths/packages/classes to cover all required namespaces and types.

An illustrative SOAP client:

~~~java
import jakarta.xml.bind.JAXBElement;

import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

import com.example.integration.orders.v1.GetOrderRequestType;
import com.example.integration.orders.v1.GetOrderResponseType;
import com.example.integration.orders.v1.ObjectFactory;

public class OrderSoapClient {

    private final WebServiceTemplate template;
    private final ObjectFactory factory = new ObjectFactory();

    public OrderSoapClient(Jaxb2Marshaller marshaller) {
        template = new WebServiceTemplate();
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
    }

    public String getStatus(String orderId) {
        GetOrderRequestType data =
            factory.createGetOrderRequestType();
        data.setOrderId(orderId);

        JAXBElement<GetOrderRequestType> request =
            factory.createGetOrderRequest(data);

        Object raw = template.marshalSendAndReceive(
            "https://api.example.test/ws",
            request,
            new SoapActionCallback(
                "urn:example:orders:actions:GetOrder"
            )
        );

        if (!(raw instanceof JAXBElement<?> root)) {
            throw new IllegalStateException(
                "Response is not a JAXBElement"
            );
        }

        if (!(root.getValue() instanceof GetOrderResponseType value)) {
            throw new IllegalStateException(
                "Response type does not match contract"
            );
        }

        return value.getStatus();
    }
}
~~~

This example uses `SoapActionCallback` in a **SOAP 1.1** context and assumes the action URI, URL, message factory, TLS, and JAXB marshaller are configured consistently with the WSDL. In SOAP 1.2, media types and action mechanisms differ; never blindly copy SOAP 1.1 `SOAPAction` headers. Production clients should also check the response's **root QName** before processing and define SOAP Fault, timeout, and security policies.

### 11.1. Never Derive Response Names from Java Class Names

If the response class is `GetOrderResponseType` while the global element is `GetOrderResponse`, the right approach is to use the factory:

~~~java
GetOrderResponseType response =
    factory.createGetOrderResponseType();

JAXBElement<GetOrderResponseType> root =
    factory.createGetOrderResponse(response);
~~~

Never compute root names by stripping a `Type` suffix via string manipulation at runtime. In another contract, the element name might be completely unrelated to the class name or reside in another namespace.

## 12. ObjectFactory and WSDL: Which Is the Source of Truth?

Suppose a document/literal WSDL references:

~~~xml
<wsdl:message name="GetOrderInput"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:ord="urn:example:orders:v1">

    <wsdl:part
        name="parameters"
        element="ord:GetOrderRequest"/>
</wsdl:message>
~~~

In contract-first design:

~~~mermaid
flowchart TD
    A["XSD global element: GetOrderRequest"] --> B["WSDL message part: ord:GetOrderRequest"]
    A --> C["XJC: ObjectFactory @XmlElementDecl"]
    D["XSD named type: GetOrderRequestType"] --> E["XJC: GetOrderRequestType.java"]
    C --> F["JAXBElement<GetOrderRequestType>"]
    E --> F
    B --> G["Spring-WS SOAP Body QName"]
    F --> G
~~~

WSDL and XSD decide **which elements belong to the contract**. XJC generates Java to implement that contract. `ObjectFactory` is not a place to invent new SOAP operations or change namespaces for convenience.

Renaming the global element `GetOrderRequest` to `FindOrderRequest` causes XJC to generate a new factory method and WSDL to change its message/operation. That is a **contract change** capable of breaking older generated clients. Changing only the Java package or class name on the server while keeping QNames, schemas, and SOAP behavior intact preserves compatibility via bindings/mappings.

## 13. Common Errors and How to Diagnose Them

| Symptom | Common Cause | Resolution |
|---|---|---|
| `MarshalException`: missing `@XmlRootElement` | Marshalling a named type instance instead of an XML root | Call `ObjectFactory.create...(...)` to create the right `JAXBElement` |
| Unmarshal reports "unexpected element" | Root QName does not match `JAXBContext`/XSD declarations | Compare namespace URI and local name; inspect `ObjectFactory`/`XmlElementDecl` |
| Same type hits wrong operation | Ignoring `JAXBElement.getName()` | Verify QName or use Spring-WS `@PayloadRoot` properly |
| `JAXBContext` does not recognize global element | Registered only a single type class, omitting package/`ObjectFactory` declarations | Use context path or binding config registering full declarations |
| Test fails because XML prefix differs from sample | Comparing raw strings instead of QNames | Compare QNames and run schema validation |
| `JAXBElement` carries nil, yet mapper treats it as empty string | Not distinguishing nil/empty/absent | Check `isNil()`, presence, and value per binding |
| Response created, yet SOAP Body is empty/wrong root | Response not marshalled with proper element QName | Return an `@XmlRootElement` object or a `JAXBElement` from factory |
| XSD updated, yet generated classes are stale | XJC did not rerun or build cache used | Synchronize schema and binding generation; verify artifact version |
| Jakarta JAXB runtime ignores `javax` annotations | Mixed two generations of API/runtime | Align dependencies/XJC with your Spring stack |
| Legacy client cannot read new XML | Global element QName or type/namespace changed | Version the contract and test against published WSDLs |

### 13.1. "Unexpected Element" Does Not Always Mean Bad Field Data

Suppose a client reports:

~~~text
Expected: {urn:example:orders:v1}GetOrderResponse
Actual:   {urn:example:orders:v2}GetOrderResponse
~~~

Both local names match, yet the namespaces differ. JAXB rightly rejects it; code generated from XSD v1 is not automatically compatible with v2 QNames. Do not fix this by disabling namespace checks; check WSDL/XSD versions and the migration plan.

### 13.2. Never Catch All JAXB Exceptions and Return HTTP 200

In a SOAP service, payloads that fail schema validation or unmarshalling must be handled through proper SOAP Fault mechanisms in line with the service contract. Returning a fake success XML can hide failures from the client.

The fact that `ObjectFactory` can instantiate a Java object does not prove the object satisfies the XSD: `orderId` could still be `null`. Enable schema validation on incoming/outgoing messages alongside dedicated business validation.

## 14. Contract-First Testing for ObjectFactory/JAXBElement

The highest-value tests verify **QNames** and **XML semantics**, not merely Java field values.

### 14.1. Testing Two Global Elements Sharing One Type

For `GetOrderRequestType`, create two wrappers:

~~~java
ObjectFactory f = new ObjectFactory();

GetOrderRequestType value = f.createGetOrderRequestType();
value.setOrderId("ORD-1001");

JAXBElement<GetOrderRequestType> a = f.createGetOrderRequest(value);
JAXBElement<GetOrderRequestType> b = f.createCheckOrderRequest(value);
~~~

Assert:

~~~java
assert !a.getName().equals(b.getName());
assert a.getValue() == b.getValue();
assert a.getDeclaredType().equals(b.getDeclaredType());
~~~

This test proves that type/value and element QName are distinct concepts.

### 14.2. Testing Round-Trip Marshalling/Unmarshalling

A simple integration test:

1. Create `GetOrderRequestType` and wrap it via `createGetOrderRequest`.
2. Marshal to XML.
3. Parse XML using a namespace-aware XML parser/schema validator.
4. Assert the root QName is `{urn:example:orders:v1}GetOrderRequest`.
5. Unmarshal and assert `JAXBElement.getName()`, `getDeclaredType()`, and `getValue().getOrderId()`.
6. Repeat using `createCheckOrderRequest` and verify the root QName changed.

Round-tripped XML does not need to match byte-for-byte: namespace prefixes, whitespace, and formatting may legitimately vary.

### 14.3. Testing Absent/Nil/Empty Cases

If a schema property has `minOccurs="0" nillable="true"`, build three payloads:

~~~xml
<!-- A: Absent deliveryNote -->
~~~

~~~xml
<ord:deliveryNote
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

~~~xml
<ord:deliveryNote xmlns:ord="urn:example:orders:v1"/>
~~~

Verify whether XJC/JAXB output preserves the distinctions required by business logic. If the binding collapses to a single nullable `String`, adjust the binding/mapper or inspect the raw XML so semantics are not lost.

### 14.4. Attaching an XML Schema to Validate Structure

JAXB can marshal/unmarshal objects without enforcing every XSD facet or occurrence constraint. When validation is needed with direct JAXB usage, attach a `Schema` to the marshaller/unmarshaller using the corresponding API:

~~~java
import java.io.File;

import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

import jakarta.xml.bind.Unmarshaller;

SchemaFactory factory =
    SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI
    );

Schema schema =
    factory.newSchema(new File("orders-v1.xsd"));

Unmarshaller unmarshaller = context.createUnmarshaller();
unmarshaller.setSchema(schema);
~~~

This snippet illustrates registering a schema. In production services, load schemas from packaged resources, configure an import/include resolver, and restrict external entity/schema access to avoid fetching untrusted resources. In Spring-WS, `PayloadValidatingInterceptor` is an option for validating SOAP payloads at the endpoint layer.

### 14.5. Testing with Independent SOAP Clients

Partners may use .NET/WCF, an ESB, or a JAX-WS client different from the server's JAXB binding. Verify:

- WSDL message parts reference the right global element QNames.
- A client generated from the WSDL produces `GetOrderRequest` with the right namespace.
- Responses are sent under the `GetOrderResponse` root, not a Java type name.
- SOAP Fault/HTTP bindings match the version and contract.
- Schema validation catches missing required fields, wrong types, and wrong QNames.
- WS-Security headers, signatures, and certificates (if any) are unaffected by payload generation or changes.

**Testing only with two sides sharing generated classes can miss compatibility bugs** if both accidentally updated a QName together. Retain XML/WSDL fixtures from published versions for regression runs.

## 15. Design Choices Worth Remembering

### 15.1. Treat Global Elements as Messages and Named Types as Structures

When naming in XSD:

~~~text
Element: GetOrderRequest
Type:    GetOrderRequestType

Element: GetOrderResponse
Type:    GetOrderResponseType
~~~

This separation keeps message QNames explicit in WSDL while allowing types to be reused where needed. Still, not every schema must define two names for every request; anonymous types remain completely valid when reuse is unnecessary.

### 15.2. Prefer XJC-Generated ObjectFactory Methods

You can manually construct `new JAXBElement<>(qName, type, value)`, yet when XJC already generated a factory method matching the declaration, using the factory prevents typos in namespaces, local names, and scopes.

Example:

~~~java
JAXBElement<GetOrderRequestType> request =
    new ObjectFactory().createGetOrderRequest(data);
~~~

is preferable to repeating raw QNames across multiple client/server classes. If you want to encapsulate factory calls, write a thin adapter in the integration layer.

### 15.3. Never Let Java Method Names Dictate the SOAP Contract

An endpoint can rename `getOrder()` to `loadOrder()` while preserving `@PayloadRoot`, XSD/WSDL, and the response QName. Conversely, renaming a global element or namespace alters the external XML interface immediately.

### 15.4. JAXB Bindings Do Not Replace XSD/WSDL Validation

`@XmlElement(required=true)`, `@XmlElementDecl`, `@XmlRootElement`, and `ObjectFactory` support XML-to-Java mapping. They do not guarantee every constructed Java state satisfies `minOccurs`, `pattern`, `fractionDigits`, `xs:choice`, or business rules.

### 15.5. Know Your Project's JAXB Version

Spring-WS on Jakarta stacks uses `jakarta.xml.bind`, while historical Java EE examples use `javax.xml.bind`. `QName` stays in `javax.xml.namespace.QName` because it belongs to the Java SE XML namespace API, not a JAXB class needing migration to Jakarta.

When encountering classpath or runtime errors, verify API, implementation, XJC, and Spring-WS versions before blaming the schema.

## 16. Self-Guided Practical Exercise

Given an XSD with:

~~~xml
<xs:complexType name="IdentifierType">
    <xs:sequence>
        <xs:element name="id" type="xs:string"/>
    </xs:sequence>
</xs:complexType>

<xs:element name="FindCustomerRequest"
            type="tns:IdentifierType"/>

<xs:element name="FindSupplierRequest"
            type="tns:IdentifierType"/>
~~~

Assume `tns` is bound to the schema's `targetNamespace`.

Complete the following steps:

1. Explain why an `IdentifierType` class alone cannot uniquely identify the SOAP request name.
2. Predict which methods `ObjectFactory` will generate for the two global elements.
3. Instantiate `IdentifierType` with `id="C-102"`, then wrap it successively as `FindCustomerRequest` and `FindSupplierRequest`.
4. Marshal both wrappers; confirm the root QNames differ even though the inner field is identical.
5. Unmarshal both XML payloads and check `getName()` before processing.
6. Create two Spring-WS endpoint handlers with distinct `@PayloadRoot` `localPart`s (or split versions/namespaces appropriately); confirm each message routes to the right handler.
7. Enable XSD validation, send a request missing `id`, and inspect the SOAP Fault.
8. If you later migrate the namespace from v1 to v2, outline your plan to regenerate bindings and preserve compatibility for v1 clients.

**Success criteria:** You can identify from an XSD what is a type vs. an element, where JAXB obtains QNames, and why `JAXBElement` is necessary when multiple elements share one type.

## 17. Checklist When Working with Generated JAXB Code

- [ ] XSD defines global elements for all messages referenced by WSDL.
- [ ] Team understands the difference between element QNames and named type QNames.
- [ ] Inspected `ObjectFactory`, `@XmlElementDecl`, and `package-info.java` generated by XJC.
- [ ] Identified which classes carry `@XmlRootElement` and which require `JAXBElement`.
- [ ] When marshalling, selected the `ObjectFactory.create...(...)` method matching the right element.
- [ ] When unmarshalling, verified the root QName and actual data type as needed.
- [ ] Tested nil/absent/empty states for optional/nillable elements.
- [ ] `Jaxb2Marshaller`/`JAXBContext` loads all required binding packages and declarations.
- [ ] Spring-WS endpoints/clients use the published QNames, SOAP bindings, actions, and XSDs.
- [ ] Never edited generated files directly; all customizations regenerate cleanly.
- [ ] Validation and interoperability tests exist against independent clients.

## 18. Key Takeaways

- A **named complex type** describes data structure, whereas a **global element** carries the QName defining the XML root inside the SOAP Body.
- XJC-generated **ObjectFactory** provides both Java type constructors and element wrapper methods backed by `@XmlElementDecl`.
- **JAXBElement<T>** pairs `value` with QName, declared type, scope, and nil; it is required whenever one Java type can appear under multiple element names.
- **@XmlRootElement** and **@XmlElementDecl** are two ways JAXB represents root/element declarations; which one is generated depends on XSD structure and binding customizations.
- **Spring-WS `@PayloadRoot`** routes on the payload QName, while `ObjectFactory` ensures responses and clients emit the exact XML element.
- **Contract-first** means XSD/WSDL is the source of truth for the public contract; generated Java bindings are merely the bridge allowing the application to handle data.

**Self-check question:** An XSD declares two global elements `GetOrderRequest` and `CheckOrderRequest`, both using `GetOrderRequestType`. Why can marshalling a raw `GetOrderRequestType` instance fail, whereas `ObjectFactory.createGetOrderRequest(instance)` succeeds? Explain specifically the roles of QName, `@XmlElementDecl`, `JAXBElement`, and how Spring-WS selects an endpoint.
