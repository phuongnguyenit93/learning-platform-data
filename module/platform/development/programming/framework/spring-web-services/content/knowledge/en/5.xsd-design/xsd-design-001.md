# `xs:schema`, `targetNamespace`, and `elementFormDefault`

## 1. Why Are These Three Concepts Important in Contract-First SOAP?

In **Spring Web Services (Spring-WS)**, a common way to develop SOAP services is **contract-first**: first design the XSD and WSDL, then generate or map JAXB classes and implement the endpoint along with the SOAP client. The XSD defines **which XML elements are allowed to appear**, their full names, data types, and request/response structures.

Three declarations commonly appear right at the top of an XSD:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:customer:v1"
           targetNamespace="urn:example:customer:v1"
           elementFormDefault="qualified">
    <!-- Data type and element declarations -->
</xs:schema>
~~~

They answer three different questions:

| Component | Question It Answers |
| --- | --- |
| `xs:schema` | This document is an XML Schema—what declarations and definitions does it contain? |
| `targetNamespace` | Which namespace do the **global** components declared in the schema belong to? |
| `elementFormDefault` | Do **local elements** declared in the schema belong to the target namespace by default? |

For example, the following two payloads look nearly identical but are **not equivalent in element names**:

~~~xml
<!-- customerId belongs to urn:example:customer:v1 -->
<c:GetCustomerRequest xmlns:c="urn:example:customer:v1">
    <c:customerId>C-101</c:customerId>
</c:GetCustomerRequest>
~~~

~~~xml
<!-- customerId belongs to no namespace -->
<c:GetCustomerRequest xmlns:c="urn:example:customer:v1">
    <customerId>C-101</customerId>
</c:GetCustomerRequest>
~~~

If the schema declares `elementFormDefault="qualified"`, the first example complies with the namespace rule, while the second does not match the local declaration of `customerId` in the same schema. This error often appears when integrating a Java client with .NET, an ESB, or a system generating XML manually.

**Lesson goal:** understand and design XSD namespaces yourself, distinguish global elements from local elements, correctly read XML names on the wire, avoid WSDL/JAXB mismatch errors, and test compatibility for SOAP services.

## 2. Background: Namespace and Expanded Name

In XML, an element's full name is not just the text after the colon. It is determined by the pair:

`{namespace URI}localName`

For example:

~~~xml
<c:GetCustomerRequest xmlns:c="urn:example:customer:v1"/>
~~~

The expanded name of the element is:

`{urn:example:customer:v1}GetCustomerRequest`

In another document, a different prefix can be used:

~~~xml
<customer:GetCustomerRequest
    xmlns:customer="urn:example:customer:v1"/>
~~~

The two elements above have the **same expanded name**, because both prefixes `c` and `customer` map to the same namespace URI. A prefix is a local alias within the XML document; **the URI and local name determine element identity**.

Conversely:

~~~xml
<GetCustomerRequest/>
~~~

When there is no default namespace, this element has the expanded name `{}GetCustomerRequest`, so it differs from `{urn:example:customer:v1}GetCustomerRequest`.

A namespace URI is an **identifier**, not necessarily a URL that can be opened in a browser. For example, `urn:example:customer:v1` and `https://schemas.example.test/customer/v1` can both be used as namespaces. Choosing an HTTP URL-style namespace does not mean the receiver must automatically download a schema from that URL.

### 2.1. Default Namespace and Prefixes

XML can declare a default namespace:

~~~xml
<GetCustomerRequest xmlns="urn:example:customer:v1">
    <customerId>C-101</customerId>
</GetCustomerRequest>
~~~

In this example, **both** `GetCustomerRequest` and `customerId` belong to `urn:example:customer:v1`, even without prefixes. The default namespace applies to unprefixed element names.

**Unprefixed attributes are a special case:** the default namespace **does not automatically apply** to unprefixed attribute names. For example:

~~~xml
<GetCustomerRequest xmlns="urn:example:customer:v1"
                    requestId="REQ-001">
    <customerId>C-101</customerId>
</GetCustomerRequest>
~~~

The root element name is `{urn:example:customer:v1}GetCustomerRequest`; the `requestId` attribute name is `{}requestId`. This rule matters when a schema has both `elementFormDefault` and `attributeFormDefault`.

## 3. Role of `xs:schema`

`xs:schema` is the **root element of an XML Schema Definition (XSD) document**. The prefix `xs` is just a common convention; what matters is that it is bound to the standard namespace:

`http://www.w3.org/2001/XMLSchema`

Inside an XSD document, you can find:

- `xs:element`: declares an XML element.
- `xs:complexType`: describes a structure containing child elements or attributes.
- `xs:simpleType`: describes a simple value and its constraints.
- `xs:sequence`, `xs:choice`, `xs:all`: describe child element structures under different rules.
- `xs:attribute`: declares an attribute.
- `xs:import`, `xs:include`: organize and reuse schemas.

Minimal example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:element name="ping" type="xs:string"/>
</xs:schema>
~~~

The schema above **does not declare `targetNamespace`**, so the global element `ping` has a name with no application namespace. A matching XML instance is:

~~~xml
<ping>Hello</ping>
~~~

For SOAP services integrating multiple systems, you should usually design a specific namespace to avoid name collisions between different message types.

### 3.1. Distinguishing the XSD Namespace from the Business Namespace

The following two namespaces serve completely different purposes:

| Namespace | Role |
| --- | --- |
| `http://www.w3.org/2001/XMLSchema` | Namespace containing the **schema definition language**, including `schema`, `element`, `string`, `int`, etc. |
| `urn:example:customer:v1` | Namespace chosen by the contract design team to identify business elements and data types |

In the declaration:

~~~xml
<xs:element name="customerId" type="xs:string"/>
~~~

`xs:element` is XSD language syntax and `xs:string` is a built-in XSD data type. The string `customerId` is the business element name; the actual namespace of the element is determined by where it is declared and the form rules in the schema.

## 4. `targetNamespace` Defines the Contract's Namespace

The `targetNamespace` attribute on `xs:schema` selects the namespace for the schema's **global declarations and definitions**, such as global elements, named global complex types, and named global simple types.

Example:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:customer:v1"
           targetNamespace="urn:example:customer:v1">

    <xs:complexType name="CustomerType">
        <xs:sequence>
            <xs:element name="customerId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="Customer" type="tns:CustomerType"/>
</xs:schema>
~~~

Here:

- Global type `CustomerType` has the name `{urn:example:customer:v1}CustomerType`.
- Global element `Customer` has the name `{urn:example:customer:v1}Customer`.
- `tns:CustomerType` in the `type` attribute is a **QName referencing** the defined global type.
- The child element `customerId` is a **local element**; its namespace also depends on `elementFormDefault` or the `form` attribute on the local declaration.

**`targetNamespace` does not automatically give all child elements that namespace.** That is precisely why `elementFormDefault` exists.

### 4.1. `targetNamespace` vs. `xmlns:tns`

Two declarations often share the same URI but do not do the same job:

~~~xml
targetNamespace="urn:example:customer:v1"
xmlns:tns="urn:example:customer:v1"
~~~

- `targetNamespace` declares **which namespace** global components belong to.
- `xmlns:tns` binds the prefix `tns` so QName values such as `type="tns:CustomerType"` or `ref="tns:Customer"` can **reference** that namespace.

`tns` is not a special keyword: it can be renamed to `customer` or `c` without changing QName identity, as long as the URI remains the same.

Conversely, changing the URI value of `targetNamespace` can alter global QNames and is a **contract change** affecting WSDL, JAXB, and partner systems. Never treat changing a namespace as merely editing a display label.

### 4.2. When a Schema Has No `targetNamespace`

Omitting `targetNamespace` means the schema does not establish an application namespace for its global declarations. For example, `<ping>Hello</ping>` needs no prefix or default namespace when the global element `ping` has no namespace.

Omitting `targetNamespace` is **valid according to XSD** in many cases, but it can make distinguishing SOAP contracts harder. With contract-first design, it is best to establish a consistent namespace convention per business domain and contract version.

## 5. `elementFormDefault` Controls Only Local Elements

`elementFormDefault` has two values:

| Value | Effect on **local element declarations** |
| --- | --- |
| `qualified` | Instance element name belongs to the schema's `targetNamespace` |
| `unqualified` | Instance element name belongs to **no application namespace** |

The default value when `elementFormDefault` is **omitted** is **`unqualified`**.

The key point: this attribute controls **locally** declared elements, such as `xs:element name="customerId"` inside the `xs:sequence` of a complex type. It **does not change the namespace of global elements** declared directly under `xs:schema`.

### 5.1. `qualified` Example

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:customer:v1"
           targetNamespace="urn:example:customer:v1"
           elementFormDefault="qualified">

    <xs:element name="GetCustomerRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="customerId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

XML instance **valid in namespace and structure**:

~~~xml
<c:GetCustomerRequest xmlns:c="urn:example:customer:v1">
    <c:customerId>C-101</c:customerId>
</c:GetCustomerRequest>
~~~

Here, both the global element `GetCustomerRequest` and the local element `customerId` carry the namespace `urn:example:customer:v1`.

Another valid way to write it:

~~~xml
<GetCustomerRequest xmlns="urn:example:customer:v1">
    <customerId>C-101</customerId>
</GetCustomerRequest>
~~~

Both have the same expanded names. The schema validator matches the namespace URI and local name; it does **not** require a fixed prefix.

The following XML is **invalid against the schema above**:

~~~xml
<c:GetCustomerRequest xmlns:c="urn:example:customer:v1">
    <customerId>C-101</customerId>
</c:GetCustomerRequest>
~~~

Here `customerId` has no prefix and no default namespace, so it belongs to the empty namespace, which differs from the element name required by the XSD.

### 5.2. `unqualified` Example

Keep the same design, changing only:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:customer:v1"
           targetNamespace="urn:example:customer:v1"
           elementFormDefault="unqualified">

    <xs:element name="GetCustomerRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="customerId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

A namespace-valid instance is:

~~~xml
<c:GetCustomerRequest xmlns:c="urn:example:customer:v1">
    <customerId>C-101</customerId>
</c:GetCustomerRequest>
~~~

**The root element still has a namespace**, because it is a global element. The child element `customerId` **has no namespace**, because it is declared locally and `elementFormDefault="unqualified"`.

In this case, replacing the child element with `<c:customerId>` causes the XML to no longer match the local declaration. Being syntactically well-formed XML **does not guarantee** it is valid against the XSD.

### 5.3. Comparing the Two Configurations

| Component | `qualified` | `unqualified` |
| --- | --- | --- |
| Global `GetCustomerRequest` | `{urn:example:customer:v1}GetCustomerRequest` | `{urn:example:customer:v1}GetCustomerRequest` |
| Local `customerId` | `{urn:example:customer:v1}customerId` | `{}customerId` |
| Root element example | `<c:GetCustomerRequest>` | `<c:GetCustomerRequest>` |
| Child element example | `<c:customerId>` | `<customerId>` |
| Must the prefix be `c`? | No | No |
| Does default namespace affect it? | Yes, for unprefixed element names | Yes, because it can accidentally turn an element that must be unqualified into qualified |

If you use `elementFormDefault="unqualified"` yet put `xmlns="urn:example:customer:v1"` on the root element, unprefixed child elements will **inherit that namespace by default**, unless you reset the default namespace with `xmlns=""`. Therefore, an XML style using a prefix on the root and unprefixed names on local elements is usually easier to read in the unqualified model.

## 6. Global Elements, Local Elements, and `ref` References

An `xs:element` declaration is **global** when placed directly under `xs:schema`:

~~~xml
<xs:element name="CustomerId" type="xs:string"/>
~~~

A declaration is **local** when placed inside a complex type's structure:

~~~xml
<xs:complexType name="RequestType">
    <xs:sequence>
        <xs:element name="customerId" type="xs:string"/>
    </xs:sequence>
</xs:complexType>
~~~

When a local element has its own `name`, `elementFormDefault` controls whether it is qualified or unqualified. However, if a local content model **references a global element via `ref`**, the actual element takes the name of the **referenced global element**.

Example:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:customer:v1"
           targetNamespace="urn:example:customer:v1"
           elementFormDefault="unqualified">

    <xs:element name="CustomerId" type="xs:string"/>

    <xs:complexType name="RequestType">
        <xs:sequence>
            <xs:element ref="tns:CustomerId"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetCustomerRequest" type="tns:RequestType"/>
</xs:schema>
~~~

Even though `elementFormDefault="unqualified"`, the `CustomerId` element in the instance must still belong to `urn:example:customer:v1` because `ref="tns:CustomerId"` references a **global element**.

~~~xml
<c:GetCustomerRequest xmlns:c="urn:example:customer:v1">
    <c:CustomerId>C-101</c:CustomerId>
</c:GetCustomerRequest>
~~~

Remember: a **local declaration using `name`** and a **local reference using `ref`** are not the same. Do not try to attach `form` to change the namespace of a referenced global element; its identity is already fixed by its global declaration.

## 7. Overriding `elementFormDefault` per Element with `form`

Within a schema, you can specify an exception on a **local element** using the `form` attribute:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:customer:v1"
           targetNamespace="urn:example:customer:v1"
           elementFormDefault="qualified">

    <xs:element name="ExampleRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="customerId" type="xs:string"/>
                <xs:element name="legacyCode" type="xs:string"
                            form="unqualified"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Matching payload:

~~~xml
<c:ExampleRequest xmlns:c="urn:example:customer:v1">
    <c:customerId>C-101</c:customerId>
    <legacyCode>OLD-10</legacyCode>
</c:ExampleRequest>
~~~

`customerId` follows the qualified default, whereas `legacyCode` is overridden to unqualified. The `form` mechanism can also work in reverse: in an unqualified-by-default schema, a local element with `form="qualified"` belongs to the target namespace.

Although valid, mixing form styles can make it harder for clients and WSDL readers to tell what is expected. Pick one consistent convention and only use exceptions when there is a real integration or compatibility requirement.

## 8. Distinguishing `elementFormDefault` and `attributeFormDefault`

`elementFormDefault` applies only to local **elements**. For local **attributes**, the schema has a separate mechanism: `attributeFormDefault`, which defaults to `unqualified`.

Example:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:customer:v1"
           targetNamespace="urn:example:customer:v1"
           elementFormDefault="qualified"
           attributeFormDefault="unqualified">

    <xs:element name="GetCustomerRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="customerId" type="xs:string"/>
            </xs:sequence>
            <xs:attribute name="requestId" type="xs:string"
                          use="optional"/>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Matching instance:

~~~xml
<c:GetCustomerRequest xmlns:c="urn:example:customer:v1"
                      requestId="REQ-001">
    <c:customerId>C-101</c:customerId>
</c:GetCustomerRequest>
~~~

In the example above:

- `GetCustomerRequest` and `customerId` are **qualified** elements.
- `requestId` is an **unqualified** attribute, because `attributeFormDefault="unqualified"`.
- `c:requestId` will **not match** that local attribute declaration.

Like elements, local attributes can set `form="qualified"` or `form="unqualified"` to override the default; a global attribute has the namespace of its global declaration and is not controlled by `attributeFormDefault`.

## 9. Complete XSD Example for a SOAP Request

Let us build a contract-first customer lookup contract. The schema defines a customer ID type, a request type, and a root request element:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:customer:v1"
    targetNamespace="urn:example:customer:v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

    <xs:simpleType name="CustomerIdType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="GetCustomerRequestType">
        <xs:sequence>
            <xs:element name="customerId" type="tns:CustomerIdType"/>
            <xs:element name="includeHistory" type="xs:boolean"
                        minOccurs="0"/>
        </xs:sequence>
        <xs:attribute name="requestId" type="xs:string"
                      use="optional"/>
    </xs:complexType>

    <xs:element name="GetCustomerRequest"
                type="tns:GetCustomerRequestType"/>
</xs:schema>
~~~

**Why is this schema well-structured?**

1. `xmlns:xs` enables XSD syntax such as `xs:schema`, `xs:element`, and built-in types `xs:string`/`xs:boolean`.
2. `targetNamespace` identifies the global types `CustomerIdType`, `GetCustomerRequestType` and global element `GetCustomerRequest`.
3. `xmlns:tns` allows referencing the two business types via `tns:CustomerIdType` and `tns:GetCustomerRequestType`.
4. `elementFormDefault="qualified"` requires the local elements `customerId` and `includeHistory` to belong to the business namespace as well.
5. `attributeFormDefault="unqualified"` keeps `requestId` as an unnamespaced attribute.

### 9.1. Valid XML Request

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<c:GetCustomerRequest
    xmlns:c="urn:example:customer:v1"
    requestId="REQ-001">
    <c:customerId>C-101</c:customerId>
    <c:includeHistory>true</c:includeHistory>
</c:GetCustomerRequest>
~~~

`includeHistory` may be omitted because of `minOccurs="0"`; `customerId` is required and cannot be empty due to `xs:minLength value="1"`.

### 9.2. SOAP 1.1 Envelope Carrying the Request

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:c="urn:example:customer:v1">
    <soap:Header/>
    <soap:Body>
        <c:GetCustomerRequest requestId="REQ-001">
            <c:customerId>C-101</c:customerId>
            <c:includeHistory>true</c:includeHistory>
        </c:GetCustomerRequest>
    </soap:Body>
</soap:Envelope>
~~~

The two namespaces here are independent:

| Element / Attribute Group | Namespace |
| --- | --- |
| `soap:Envelope`, `soap:Header`, `soap:Body` | `http://schemas.xmlsoap.org/soap/envelope/` |
| `c:GetCustomerRequest`, `c:customerId`, `c:includeHistory` | `urn:example:customer:v1` |
| `requestId` attribute | No namespace |

**Do not assign the SOAP Envelope namespace to business elements.** The SOAP namespace describes the protocol envelope; the XSD's target namespace describes the message content belonging to the service contract.

## 10. Relationship with WSDL and Spring Web Services

In WSDL 1.1, a schema is usually embedded in or referenced from `wsdl:types`. A request root element can be used in `wsdl:message` via a `wsdl:part`:

~~~xml
<wsdl:message name="GetCustomerInput">
    <wsdl:part name="parameters" element="c:GetCustomerRequest"/>
</wsdl:message>
~~~

This is a **WSDL snippet**, assuming the prefix `wsdl` is declared for the WSDL 1.1 namespace and `c` is mapped to `urn:example:customer:v1` on `wsdl:definitions`.

The attribute `element="c:GetCustomerRequest"` references the **global XSD element** by QName. The prefix `c` is not a fixed requirement for SOAP clients; what must match is the expanded name `{urn:example:customer:v1}GetCustomerRequest`.

### 10.1. Distinguishing WSDL and XSD Namespaces

`targetNamespace` can appear on both `wsdl:definitions` and `xs:schema`, but they belong to **two different declaration documents/concepts**:

- In **XSD**, it identifies the schema's global elements and named types.
- In **WSDL**, it identifies WSDL components such as messages, portTypes, bindings, and services.

The two URIs **may be the same**, but they do not have to be. Do not use the `wsdl:definitions` namespace in place of the XSD namespace of `GetCustomerRequest` if they differ. When troubleshooting integration errors, inspect the exact `wsdl:part element="..."`, `wsdl:types`, and referenced XSDs.

### 10.2. `@PayloadRoot` Matches the Root Element's QName

Spring-WS can route to an endpoint based on the namespace and local name of the SOAP Body's root element:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;

@Endpoint
public class CustomerEndpoint {
    private static final String NAMESPACE_URI =
            "urn:example:customer:v1";

    @PayloadRoot(
        namespace = NAMESPACE_URI,
        localPart = "GetCustomerRequest"
    )
    public void handleGetCustomer() {
        // Demonstrates mapping a QName to an endpoint.
        // A real endpoint needs parameter/return declarations
        // and SOAP logic matching the contract.
    }
}
~~~

This example only demonstrates **how the root QName is matched**. In real implementations, the endpoint typically accepts `@RequestPayload` with a schema-generated JAXB DTO and returns `@ResponsePayload` per the contract.

If the sender uses `<GetCustomerRequest>` **without a namespace**, the annotation above will not match, even though the local name is right. A "no endpoint mapping found" error can therefore be caused by a **wrong QName**, rather than a missing Java method.

## 11. Impact on JAXB and SOAP Clients

In a contract-first workflow, Java classes are typically generated from XSD using JAXB/XJC tools. Namespaces can appear on class, element, field, or package-level annotations, for example:

~~~java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "urn:example:customer:v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package example.customer.ws;
~~~

This is illustrative content for `package-info.java`, applying to the `example.customer.ws` package. Projects using older JAXB APIs may use `javax.xml.bind.annotation`; Jakarta projects use `jakarta.xml.bind.annotation`. **Actual generated code depends on the tool version and binding configuration**, so never edit generated annotations just to mask an XSD mistake without checking the contract.

Common symptoms:

- JAXB marshaller produces `<customerId>` instead of `<c:customerId>`: check the namespace and form of the local element in the XSD as well as the generated JAXB mapping.
- A SOAP client generated from WSDL fails to deserialize the response: check the QName of the response element and the names of local elements in the Body.
- Client A uses prefix `c`, Client B uses prefix `ns2`: this is usually **not a compatibility error** if the expanded names are identical.
- Different root QName: can prevent Spring-WS from selecting the right endpoint, even if the payload contains similar data fields.

**What you need to test is the XML marshaled on the wire**, because Java objects do not visually expose prefixes and namespace boundaries. Prefix changes chosen by JAXB are not necessarily an error; XML schema validation by namespace URI and local name is the primary source of truth.

## 12. Multiple XSDs, Multiple Namespaces: `xs:include` and `xs:import`

In enterprise projects, a customer model may reuse common types for addresses, currencies, or country codes. You need to combine XSDs with the right namespace mechanism.

### 12.1. `xs:include` for Schemas with the Same Target Namespace

Example:

~~~xml
<xs:include schemaLocation="customer-types.xsd"/>
~~~

`include` combines schemas sharing the **same target namespace** as the current schema; in some cases, the included schema has no `targetNamespace` and its declarations are adopted into the enclosing schema's namespace (often called a *chameleon schema*). Do not use `include` directly to merge two schemas with different target namespaces.

### 12.2. `xs:import` for Different Namespaces

Suppose the customer contract wants to use `AddressType` in the namespace `urn:example:common:v1`:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:customer:v1"
           xmlns:common="urn:example:common:v1"
           targetNamespace="urn:example:customer:v1"
           elementFormDefault="qualified">

    <xs:import namespace="urn:example:common:v1"
               schemaLocation="common-types.xsd"/>

    <xs:element name="CustomerAddress" type="common:AddressType"/>
</xs:schema>
~~~

This example **depends** on an external schema that actually defines the global type `{urn:example:common:v1}AddressType`. `xmlns:common` only binds the prefix; `xs:import` declares a reference to another namespace, and `schemaLocation` is a document location hint for the schema processor. Configure an appropriate resolver or catalog in production; do not assume every system will fetch a URL directly from namespace information.

When allowing XSD loading from external locations, restrict to trusted schema sources and configure external resource access limits to avoid unintended remote document fetching. With Spring-WS, bundle required schemas with the application or manage them through a controlled deployment mechanism.

## 13. Common Errors and Root-Cause Diagnosis

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| XSD validator reports missing `customerId` even though the field is visible in XML | Local element has the wrong namespace | Compare the expanded name in the instance against `elementFormDefault` |
| SOAP Body contains `GetCustomerRequest` but does not reach the endpoint | Root is missing namespace or has a different local name | Check `@PayloadRoot` and the payload's root QName |
| Works only after changing prefix `ns2` to `c` | System is parsing prefixes as raw strings, or there is an accompanying namespace URI mismatch | Compare actual namespace URIs; never depend on prefixes in design |
| Adding `xmlns="urn:..."` breaks an unqualified message | Default namespace turns local elements into qualified ones | Check `elementFormDefault`; use a prefix on the root and unprefixed local elements when appropriate |
| JAXB outputs attribute `c:requestId` while XSD expects `requestId` | Mistaken `attributeFormDefault` or JAXB mapping | Check prefixed attributes and the local attribute's form |
| `type="tns:CustomerType"` cannot find the type | `tns` URI does not match target namespace, type does not exist, or schema is not imported | Check the QName, global type, and import/include declarations |
| Older clients break right after changing the XSD namespace | Identity of global elements/types in the contract changed | Review WSDL, generated JAXB code, and versioning strategy |
| XML parses fine but schema validation fails | Well-formed does not mean XSD-valid | Run validation against the exact published XSD/WSDL set |

A classic mistake is confusing **"has a colon"** with **"has a namespace"**: an unprefixed element can still belong to a namespace via `xmlns="..."`, while a prefixed element mapped to the wrong URI is incompatible even if the element text looks identical.

## 14. Contract-First Testing for Namespaces

For the schema in Section 9, you should test both valid and invalid XML. These test cases apply directly to Spring-WS endpoints and SOAP clients:

| Test Case | Expected Result |
| --- | --- |
| Root `c:GetCustomerRequest`, child `c:customerId` | Valid when values and order are correct |
| Change prefix `c` to `ns1`, keeping the same URI | Still valid |
| Use default namespace with the right URI for both root and child | Still valid |
| Qualified root, unnamespaced child `customerId` | Rejected by XSD |
| Unnamespaced root `GetCustomerRequest` | Rejected by XSD |
| Root with a different namespace despite identical local name | Rejected by XSD |
| Unprefixed attribute `requestId` | Valid under `attributeFormDefault="unqualified"` |
| Prefixed attribute `c:requestId` | Does not match the local attribute declaration |
| Omit `includeHistory` completely | Valid because `minOccurs="0"` |
| Empty `customerId` | Rejected because `minLength="1"` |
| JAXB marshal then unmarshal request | Preserves root and local element QNames |
| Cross-technology client reads WSDL and calls endpoint | Sends correct namespace URI, data types, and order per XSD |

You can validate payloads with a **W3C XML Schema** validator in Java or integrate XSD validation into the Spring-WS processing chain through an appropriate mechanism such as `PayloadValidatingInterceptor`. Do not assume every Spring-WS endpoint automatically performs XSD validation unless configured.

When testing, **do not rely solely on raw XML string comparisons** sensitive to prefixes or whitespace. Parse XML with namespace awareness and assert structure, element names, attributes, and values. With XML digital signatures/WS-Security, altering serialization can affect signing/verification depending on canonicalization settings and signed parts; never arbitrarily rewrite a signed payload just to change prefixes.

## 15. Design and Versioning Guidelines

When designing an XSD for a SOAP service with multiple clients:

1. **Choose a stable target namespace** for the contract domain. You can embed a version convention in the URI, aligned with your organization's versioning policy.
2. **Explicitly declare `elementFormDefault`** rather than relying on the `unqualified` default. In many document/literal SOAP projects, `qualified` gives business elements consistent namespaces.
3. **Declare global elements for request/response roots**, then reference them in `wsdl:part` and implement endpoints matching those QNames.
4. **Use clear prefixes in the XSD** such as `xs` for the schema language, `tns` for the target namespace, and dedicated prefixes for imported namespaces. Do not force clients to use the same prefixes.
5. **Distinguish attributes and elements:** evaluate `attributeFormDefault` independently of `elementFormDefault`.
6. **Reuse types via include/import within proper namespace boundaries**, managing schema paths and trusted sources.
7. **Validate actual XML produced by JAXB/SOAP clients** against the published XSD, including missing or wrong-namespace test cases.
8. **Evaluate compatibility before changing URIs or form**: changing a target namespace or switching local elements between qualified and unqualified changes XML names, usually breaking deployed clients.

You do not need to bump a namespace version merely for changing prefixes or reformatting an XSD without altering contract semantics. Conversely, changing an actual namespace URI changes element/type identities and requires a migration plan, publishing a new WSDL, or supporting multiple versions if legacy clients remain active.

## 16. Self-Check

Given the schema:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:order:v1"
           elementFormDefault="qualified">
    <xs:element name="CreateOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Try answering:

1. What is the expanded name of `CreateOrderRequest`?
2. Is `<o:CreateOrderRequest xmlns:o="urn:example:order:v1"><orderId>O-1</orderId></o:CreateOrderRequest>` valid against the XSD above?
3. If `elementFormDefault` is changed to `unqualified`, must the root's namespace be removed?
4. If prefix `o` is changed to `x` while keeping the same URI, must Spring-WS's `@PayloadRoot` be updated?
5. If `targetNamespace` is changed to `urn:example:order:v2` while keeping the old local names, does the contract still have the same QName?

**Answers:**

1. `{urn:example:order:v1}CreateOrderRequest`.
2. **No**: `orderId` in the instance belongs to no namespace, whereas the XSD requires it to be qualified.
3. **No**: the root is a global element so it still carries the target namespace; only the form rule for local element `orderId` changes.
4. **No**: Spring-WS matches the namespace URI and local name, not a fixed prefix.
5. **No**: a different URI produces a different expanded name, typically requiring WSDL/JAXB updates and client changes.

## 17. Key Takeaways

- `xs:schema` declares an **XML Schema**; `http://www.w3.org/2001/XMLSchema` is the namespace of the XSD language itself.
- `targetNamespace` identifies the schema's **global elements** and **named types**; it does not automatically apply a namespace to every local element.
- `elementFormDefault="qualified"` places **local elements** in the target namespace; `"unqualified"` leaves them without a namespace unless explicitly overridden. The default value is **`unqualified`**.
- **Global elements always carry the schema's target namespace** if the schema defines one, regardless of `elementFormDefault`. A local `xs:element ref="..."` uses the QName of the referenced global element.
- **Prefixes do not identify elements**; the expanded name `{namespace URI}localName` determines XML compatibility.
- **The default namespace applies to unprefixed elements**, but does not automatically apply to unprefixed attribute names; `attributeFormDefault` is a separate rule for local attributes.
- For **contract-first Spring-WS**, align namespaces across XSD, WSDL, JAXB, and `@PayloadRoot`; validate actual XML payloads before enterprise integration.
