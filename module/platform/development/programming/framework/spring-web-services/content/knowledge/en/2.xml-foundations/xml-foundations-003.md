# Default Namespaces and Differences Between Element Names and Attribute Names

## 1. Why Understanding This Rule Matters When Building SOAP Services

In **Spring Web Services (Spring-WS)**, a SOAP request is not recognized merely by the text `GetCustomerRequest` visible on screen. The endpoint router, XSD validator, JAXB, and SOAP processors identify an XML element by its **namespace-qualified name**. A wrong namespace can prevent a request from reaching the right `@Endpoint`, cause it to fail XSD validation, or prevent it from unmarshalling into a Java object.

Suppose a contract-first service specifies that the payload root element is `GetCustomerRequest` in namespace `https://example.org/contracts/customer/v1`, with child element `customerId` and attribute `requestId`:

```xml
<GetCustomerRequest
    xmlns="https://example.org/contracts/customer/v1"
    requestId="req-001">
    <customerId>C-100</customerId>
</GetCustomerRequest>
```

The three names here do **not** belong to the same namespace:

| Name Appearing in XML | Name Kind | Actual Namespace | Local Name |
| --- | --- | --- | --- |
| `GetCustomerRequest` | Element | `https://example.org/contracts/customer/v1` | `GetCustomerRequest` |
| `customerId` | Element | `https://example.org/contracts/customer/v1` | `customerId` |
| `requestId` | Attribute | No namespace | `requestId` |

**Core rule:** `xmlns="..."` sets the **default namespace for unprefixed element names** within its declaration scope; it **does not** place unprefixed attribute names into that namespace.

This is essential knowledge before designing XSD/WSDL, generating JAXB bindings, writing `@PayloadRoot`, building SOAP clients, testing XML, and handling SOAP Faults in enterprise integrations.

## 2. How Namespaced XML Names Are Identified

### 2.1. Namespace URI, Prefix, Local Name, and Expanded Name

A namespaced XML name is semantically represented by the pair:

```text
{namespace URI}localName
```

This notation is commonly called an **expanded name**. Example:

```text
{https://example.org/contracts/customer/v1}GetCustomerRequest
{https://example.org/contracts/customer/v1}customerId
{}requestId
```

In XML, you can place a **prefix** before a name to indicate its namespace:

```xml
<c:GetCustomerRequest
    xmlns:c="https://example.org/contracts/customer/v1"
    requestId="req-001">
    <c:customerId>C-100</c:customerId>
</c:GetCustomerRequest>
```

Here:

- `c` is a **prefix**, just an alias declared with `xmlns:c`.
- `https://example.org/contracts/customer/v1` is the **namespace URI**, identifying the namespace.
- `GetCustomerRequest` and `customerId` are **local names**.
- Only the namespace URI + local name pair is used to distinguish elements.

The prefix `c` can be changed to `cust` without changing the qualified name, provided `cust` maps to the **same URI**. By contrast, changing only the URI from `/v1` to `/v2` creates a different namespace, even though the local names stay identical.

> A namespace URI often looks like a web address, but XML does not require that address to be reachable. In a SOAP contract, the URI must be chosen consistently, kept stable, and matched exactly; differences in letter case, a trailing `/`, or `http` vs. `https` produce a different name.

### 2.2. Default Namespace for Elements

The declaration:

```xml
xmlns="https://example.org/contracts/customer/v1"
```

sets the default namespace on the element carrying the declaration and its child elements in scope, unless redeclared. Therefore, the following two payloads carry **the exact same element names by namespace**:

```xml
<!-- Option 1: using a default namespace -->
<GetCustomerRequest xmlns="https://example.org/contracts/customer/v1"
                    requestId="req-001">
    <customerId>C-100</customerId>
</GetCustomerRequest>
```

```xml
<!-- Option 2: using an explicit prefix -->
<cust:GetCustomerRequest
    xmlns:cust="https://example.org/contracts/customer/v1"
    requestId="req-001">
    <cust:customerId>C-100</cust:customerId>
</cust:GetCustomerRequest>
```

In both examples, the root element is `{https://example.org/contracts/customer/v1}GetCustomerRequest` and the child element is `{https://example.org/contracts/customer/v1}customerId`. Despite different prefixes, they are equivalent in **element names and data content**.

### 2.3. Unprefixed Attributes Always Have No Namespace

Consider the example:

```xml
<GetCustomerRequest
    xmlns="https://example.org/contracts/customer/v1"
    xmlns:meta="https://example.org/metadata/v1"
    requestId="req-001"
    meta:source="crm">
    <customerId>C-100</customerId>
</GetCustomerRequest>
```

| XML Name | Expanded Name |
| --- | --- |
| Element `GetCustomerRequest` | `{https://example.org/contracts/customer/v1}GetCustomerRequest` |
| Element `customerId` | `{https://example.org/contracts/customer/v1}customerId` |
| Attribute `requestId` | `{}requestId` |
| Attribute `meta:source` | `{https://example.org/metadata/v1}source` |

When you want an attribute to belong to a namespace, you **must attach a declared prefix** to the attribute name. A default namespace never adds a namespace to an attribute.

The declarations `xmlns` and `xmlns:meta` are **namespace declarations**, not regular business data fields. In the namespace/XML DOM model, they are handled specially and should not be confused with the contract attribute `requestId`.

### 2.4. Two Attributes with the Same Local Name Can Still Differ

```xml
<Record xmlns="urn:example:records"
        xmlns:ext="urn:example:extensions"
        id="local-10"
        ext:id="external-88" />
```

`id` has the expanded name `{}id`, whereas `ext:id` is `{urn:example:extensions}id`; thus these are **two different attributes**. Conversely, if `a` and `b` both point to `urn:example:extensions`, writing both `a:id` and `b:id` on the same element is invalid under namespace rules because the two attributes share the same expanded name.

## 3. Scope and Resetting the Default Namespace

A default namespace applies from the declaration point down to child elements. It can be redeclared with another URI or set to `xmlns=""` so that unprefixed element names inside revert to having **no namespace**.

```xml
<catalog xmlns="urn:example:catalog:v1">
    <item id="I-1">
        <title>SOAP Essentials</title>
        <notes xmlns="">
            <text>Internal only</text>
        </notes>
    </item>
</catalog>
```

Analyzing each name:

| Name | Namespace URI | Reason |
| --- | --- | --- |
| `catalog` | `urn:example:catalog:v1` | The element itself declares the default namespace |
| `item` | `urn:example:catalog:v1` | Inherits the declaration from `catalog` |
| `title` | `urn:example:catalog:v1` | Still within the default declaration's scope |
| `notes` | None | `xmlns=""` takes effect immediately on the `notes` element |
| `text` | None | Inherits the empty default from `notes` |
| Attribute `id` | None | Unprefixed attributes do not receive the default namespace |

An easy-to-miss detail: `xmlns=""` **does not affect only child elements**. The element carrying the declaration (`notes`) also has no namespace. Outside the `notes` subtree, elements in other branches of `catalog` still follow the original namespace.

If an element already has a prefix, its namespace is determined by that prefix's declaration; changing `xmlns="..."` does not change the namespace of prefixed names.

## 4. XSD: Elements and Attributes Have Different `form` Rules

In **contract-first** SOAP development, XSD determines which XML names are valid. A schema typically declares a target namespace (`targetNamespace`) and rules for local element and attribute declarations:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="https://example.org/contracts/customer/v1"
    targetNamespace="https://example.org/contracts/customer/v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

    <xs:element name="GetCustomerRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="customerId" type="xs:string" />
            </xs:sequence>
            <xs:attribute name="requestId"
                          type="xs:string"
                          use="required" />
        </xs:complexType>
    </xs:element>

    <xs:element name="GetCustomerResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="customerName" type="xs:string" />
            </xs:sequence>
        </xs:complexType>
    </xs:element>

</xs:schema>
```

Meaning of the configuration attributes:

| XSD Configuration Attribute | Meaning in the Example |
| --- | --- |
| `targetNamespace=".../v1"` | Namespace of global declarations such as `GetCustomerRequest` and `GetCustomerResponse` |
| `elementFormDefault="qualified"` | **Local elements** such as `customerId` and `customerName` must belong to the target namespace, unless overridden by `form` |
| `attributeFormDefault="unqualified"` | **Local attributes** such as `requestId` must have no namespace, unless overridden by `form` |
| `use="required"` | The `requestId` attribute is mandatory on the request |

**Distinguishing global and local declarations:** Elements/attributes declared directly under `xs:schema` belong to `targetNamespace` when the schema has a target namespace; `elementFormDefault` and `attributeFormDefault` govern **local** declarations. Each local declaration can also override this with `form="qualified"` or `form="unqualified"` under XSD rules.

### 4.1. Valid XML Against the Schema Above

```xml
<GetCustomerRequest
    xmlns="https://example.org/contracts/customer/v1"
    requestId="req-001">
    <customerId>C-100</customerId>
</GetCustomerRequest>
```

- `GetCustomerRequest`: belongs to the target namespace because it is a global element.
- `customerId`: also belongs to the target namespace because `elementFormDefault="qualified"`.
- `requestId`: has no namespace because `attributeFormDefault="unqualified"`.

### 4.2. XML That Looks Similar but Has the Wrong Namespace

```xml
<c:GetCustomerRequest
    xmlns:c="https://example.org/contracts/customer/v1"
    c:requestId="req-001">
    <c:customerId>C-100</c:customerId>
</c:GetCustomerRequest>
```

The `c:requestId` attribute here has the name `{https://example.org/contracts/customer/v1}requestId`, which **does not match** `{}requestId` required by the XSD. Validated against the given schema, this request lacks the unnamespaced `requestId` attribute and contains a different undeclared attribute; it is invalid.

Another example:

```xml
<GetCustomerRequest
    xmlns="https://example.org/contracts/customer/v1"
    requestId="req-001">
    <customerId xmlns="">C-100</customerId>
</GetCustomerRequest>
```

The `customerId` element in this example is `{}customerId`, so it does not match `{https://example.org/contracts/customer/v1}customerId` declared by the schema.

### 4.3. What If You Want an Attribute to Have a Namespace?

In a **different** design, a local attribute declaration can use `form="qualified"`:

```xml
<xs:attribute name="requestId"
              type="xs:string"
              use="required"
              form="qualified" />
```

Then the XML instance must express the attribute name with a prefix pointing to the target namespace:

```xml
<GetCustomerRequest
    xmlns="https://example.org/contracts/customer/v1"
    xmlns:c="https://example.org/contracts/customer/v1"
    c:requestId="req-001">
    <customerId>C-100</customerId>
</GetCustomerRequest>
```

You **cannot** omit `c:` from the attribute name and expect `xmlns="..."` to apply automatically. Keep in mind that this example is only valid **after the XSD is changed** to a qualified attribute; it is not a valid payload for the XSD in Section 4.

## 5. Namespaces in SOAP Envelope, Body, and Payload

SOAP has its own namespace for message framing; business data inside `Body` belongs to the contract namespace. Here is a valid SOAP 1.1 message matching the illustrative XSD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Header />
    <soap:Body>
        <GetCustomerRequest
            xmlns="https://example.org/contracts/customer/v1"
            requestId="req-001">
            <customerId>C-100</customerId>
        </GetCustomerRequest>
    </soap:Body>
</soap:Envelope>
```

The names have distinct roles:

| Name | Namespace | Role |
| --- | --- | --- |
| `soap:Envelope` | `http://schemas.xmlsoap.org/soap/envelope/` | SOAP 1.1 message envelope |
| `soap:Header` | `http://schemas.xmlsoap.org/soap/envelope/` | SOAP header region |
| `soap:Body` | `http://schemas.xmlsoap.org/soap/envelope/` | Payload region |
| `GetCustomerRequest` | `https://example.org/contracts/customer/v1` | Payload root element, used for endpoint routing |
| `customerId` | `https://example.org/contracts/customer/v1` | Data defined by the business XSD |
| `requestId` | None | Unqualified business attribute |

The following two forms are equivalent in terms of **payload** XML names:

```xml
<!-- Form using default namespace -->
<GetCustomerRequest xmlns="https://example.org/contracts/customer/v1"
                    requestId="req-001">
    <customerId>C-100</customerId>
</GetCustomerRequest>
```

```xml
<!-- Form using prefix -->
<c:GetCustomerRequest
    xmlns:c="https://example.org/contracts/customer/v1"
    requestId="req-001">
    <c:customerId>C-100</c:customerId>
</c:GetCustomerRequest>
```

Do not assume these are two different request types just because one uses a prefix and the other uses a default namespace. XML processors and Spring-WS rely on **namespace URI + local name**.

> Version note: SOAP 1.2 uses the namespace `http://www.w3.org/2003/05/soap-envelope`, which differs from SOAP 1.1 in the example. The `Envelope` namespace must match the SOAP version supported by the system; this is separate from the business namespace of the payload.

## 6. Connecting WSDL, JAXB, and `@PayloadRoot` in Spring-WS

### 6.1. In WSDL, Request Elements Are Commonly Referenced by QName

Example of a contract-first WSDL 1.1 fragment:

```xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:tns="https://example.org/contracts/customer/v1"
    targetNamespace="https://example.org/contracts/customer/v1">

    <!-- The GetCustomerRequest element is declared in the contract's XSD. -->
    <wsdl:message name="GetCustomerInput">
        <wsdl:part name="parameters" element="tns:GetCustomerRequest" />
    </wsdl:message>

</wsdl:definitions>
```

The value `tns:GetCustomerRequest` in `element="..."` is a **QName reference** to the XSD element declaration. The prefix `tns` points to the contract URI; the prefix itself can change as long as the mapping stays right. This WSDL fragment only illustrates naming rules—it is **not a complete WSDL** ready for service deployment (it lacks types, portType, binding, and service).

Do not confuse two things:

- `element="tns:GetCustomerRequest"`: the **WSDL attribute** name is `element`, and its **value** is a QName with prefix `tns`.
- `requestId="req-001"`: `requestId` is an XML attribute name in the payload; the value `req-001` is just a data string.

An attribute value containing a `:` is interpreted as a QName only when the **specification or data type of that attribute** defines it as such. Do not mechanically apply element-name resolution rules to arbitrary strings inside attributes.

### 6.2. JAXB Maps Element Names and Attribute Names Separately

When generating Java classes from XSD with JAXB/XJC, inspect the generated namespace in `package-info.java` and field-level annotations. Illustrative mapping example:

```java
// package-info.java of the package containing JAXB classes
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "https://example.org/contracts/customer/v1",
    elementFormDefault = jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package org.example.customer.contract;
```

```java
@XmlAccessorType(XmlAccessType.FIELD)
@XmlRootElement(
    name = "GetCustomerRequest",
    namespace = "https://example.org/contracts/customer/v1"
)
public class GetCustomerRequest {

    @XmlElement(
        name = "customerId",
        namespace = "https://example.org/contracts/customer/v1",
        required = true
    )
    private String customerId;

    @XmlAttribute(name = "requestId", required = true)
    private String requestId;

    // Getters/setters omitted to focus on namespaces.
}
```

`@XmlElement` points to an element in the business namespace, whereas `@XmlAttribute` here maps an unnamespaced attribute. Adding `namespace="..."` to `@XmlAttribute` without updating the corresponding XSD can cause marshalled XML to diverge from the contract.

This is an **illustrative annotation example for reading comprehension**, not a requirement to hand-write JAXB classes in a contract-first project. Real tool-generated classes may use `@XmlRootElement` or `ObjectFactory`/`JAXBElement` depending on schema structure and generator settings; check your generated code and `Jaxb2Marshaller` configuration accordingly. In modern Spring-WS, you may encounter `jakarta.xml.bind` APIs; older Spring/JAXB stacks may use `javax.xml.bind`, but XML namespace rules do not change.

### 6.3. Spring-WS Routes `@PayloadRoot` by Namespace and LocalPart

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class CustomerEndpoint {

    private static final String NAMESPACE_URI =
        "https://example.org/contracts/customer/v1";

    private final CustomerService customerService;

    public CustomerEndpoint(CustomerService customerService) {
        this.customerService = customerService;
    }

    @PayloadRoot(namespace = NAMESPACE_URI, localPart = "GetCustomerRequest")
    @ResponsePayload
    public GetCustomerResponse getCustomer(
            @RequestPayload GetCustomerRequest request) {
        return customerService.lookup(request.getCustomerId());
    }
}
```

In this example, `CustomerService`, `GetCustomerRequest`, and `GetCustomerResponse` are hypothetical application/contract components. The snippet focuses on illustrating the mapping; a real project needs valid model classes, Spring-WS dependencies, and proper JAXB configuration.

`@PayloadRoot` matches the expanded name of the **payload element inside the SOAP Body**:

```text
{https://example.org/contracts/customer/v1}GetCustomerRequest
```

Therefore, both `<c:GetCustomerRequest ...>` and `<GetCustomerRequest xmlns="...">` match the same endpoint, provided the URI and local name are identical. If a client sends `<GetCustomerRequest>` **without a matching namespace declaration**, its actual name is `{}GetCustomerRequest` and it will not match the mapping above.

### 6.4. `QName` in Java Helps Verify Directly

```java
import javax.xml.namespace.QName;

String namespace = "https://example.org/contracts/customer/v1";

QName byPrefix = new QName(namespace, "GetCustomerRequest", "c");
QName byDefaultNamespace = new QName(namespace, "GetCustomerRequest");

System.out.println(byPrefix.equals(byDefaultNamespace)); // true
System.out.println(byPrefix.getNamespaceURI());            // contract URI
System.out.println(byPrefix.getLocalPart());               // GetCustomerRequest
```

`QName.equals()` compares the namespace URI and local part, ignoring prefix differences. When debugging payloads, log or inspect these two values rather than looking only at the raw tag string printed in XML.

## 7. XPath and Testing: Don't Just Match Display Names

An XPath expression with explicit prefixes can query the SOAP 1.1 message and payload from Section 5 as follows:

```xpath
/soap:Envelope/soap:Body/c:GetCustomerRequest/c:customerId
```

For this XPath to work properly, the XPath processor must register the mappings:

```text
soap -> http://schemas.xmlsoap.org/soap/envelope/
c    -> https://example.org/contracts/customer/v1
```

In **XPath 1.0**, an unprefixed name in an XPath expression does not automatically inherit the default namespace from the XML document. Hence `//GetCustomerRequest` usually **fails to select** `{https://example.org/contracts/customer/v1}GetCustomerRequest`. The reliable approach is to register prefixes in a `NamespaceContext` or the XPath library's equivalent mechanism.

To select the unnamespaced `requestId` attribute on the request element, use:

```xpath
/soap:Envelope/soap:Body/c:GetCustomerRequest/@requestId
```

Do not use `@c:requestId` with a schema that has `attributeFormDefault="unqualified"`, because they are two different names.

When you need to test a node independently of prefixes, match **both local name and namespace URI**:

```xpath
/*[local-name()='Envelope'
  and namespace-uri()='http://schemas.xmlsoap.org/soap/envelope/']
```

Using `local-name()='GetCustomerRequest'` alone for routing or contract testing is insufficiently strict: it can accidentally accept an element with the same local name from a different namespace.

A minimal integration test suite should include these cases:

| Case | Expectation |
| --- | --- |
| Payload using default namespace with correct URI | Accepted by XSD and routed to the right endpoint |
| Payload using a different prefix with the same URI | Still accepted by XSD and routed to the right endpoint |
| Payload with no namespace | Does not match the global element in the contract |
| Payload using a different URI, even with the same local name | Does not match contract/`@PayloadRoot` |
| Unprefixed attribute `requestId` | Valid under the illustrative XSD |
| Attribute `c:requestId` | Invalid under the illustrative XSD |
| Child element `customerId` with `xmlns=""` | Invalid under the illustrative XSD |

The exact outcome on the request pipeline depends on the order of schema validation, endpoint mapping, and fault resolvers: an invalid payload may be rejected by schema validation, fail endpoint lookup, or trigger a SOAP Fault. Do not predict a fixed Fault code without knowing the service configuration.

## 8. Common Errors in Enterprise System Integrations

| Symptom | Possible Namespace-Related Cause | How to Verify/Fix |
| --- | --- | --- |
| Request looks right by name but never reaches `@Endpoint` | Payload root is `{}GetCustomerRequest` or has a URI different from `@PayloadRoot` | Extract the actual namespace URI and local name of the first element in `Body`; compare with the annotation and XSD |
| Reports missing `requestId` even though the attribute is in the XML | Client sends `c:requestId` while XSD requires `{}requestId` | Check `attributeFormDefault`, the attribute's `form`, and drop the prefix if the schema is unqualified |
| JAXB reads payload but fields are `null`, or marshals XML differing from sample | Annotation/schema binding disagrees on element/attribute names | Compare `@XmlElement`, `@XmlAttribute`, `@XmlSchema` against XSD; test marshal/unmarshal output |
| XPath returns empty even though XML contains the element | XPath uses unprefixed names or registered the wrong URI | Register query prefixes and use full QNames; do not check only `local-name()` |
| Requests break after changing `/v1` to `/v2` | A new URI means a new namespace, not just a renamed alias | Consistently update XSD/WSDL, endpoints, clients, sample payloads, and compatibility tests |
| XML has `xmlns=""` on a branch and validation fails | Elements in that branch become unnamespaced | Remove the empty declaration if unneeded or restore the namespace per the schema |

In systems using WS-Security/XML Signature, be even more careful with namespaced attributes such as `wsu:Id`: this name is **not** equivalent to a plain `Id` attribute. Security processors and signature references must recognize the exact name/ID expected by the corresponding profile and configuration. Do not arbitrarily rename tags or prefixes after a message has been signed.

## 9. Workflow for Reading and Fixing a Namespace Bug in a SOAP Service

When encountering a rejected request, follow this sequence:

1. **Read the XSD first**: determine `targetNamespace`, global element declarations, `elementFormDefault`, `attributeFormDefault`, and any `form` overrides on local elements/attributes.
2. **Determine the payload's expanded names**: resolve every prefix and `xmlns="..."`; record the exact `{URI}localName` of the request root, child elements, and suspected attributes.
3. **Check the WSDL**: verify which element `wsdl:part` references and the namespaces declared for the contract.
4. **Check Spring-WS**: compare the payload root's namespace/localPart against `@PayloadRoot`, not just the raw text after `:`.
5. **Check JAXB**: inspect namespaces in `@XmlRootElement`/`@XmlElement`/`@XmlAttribute` or declarations in `ObjectFactory`, then marshal/unmarshal a small request.
6. **Run two independent test forms**: send the same payload with an explicit prefix and with a default namespace; both must yield the same outcome when expanded names are unchanged.

When communicating with partners, the clearest specification is to provide the **namespace URI, local name, schema version, and sample XML**, rather than demanding they use a specific prefix. A prefix is only XML presentation; the namespace is part of the contract.

## 10. Practice Exercises with Answers

### Exercise 1: Identify the Namespace of Each Name

Given the XML:

```xml
<a:Order xmlns:a="urn:orders:v1"
         xmlns="urn:orders:v1"
         xmlns:m="urn:meta:v1"
         id="O-10"
         m:id="M-20">
    <line>1</line>
    <note xmlns="">urgent</note>
</a:Order>
```

Determine the expanded name of `a:Order`, `line`, `note`, `id`, and `m:id`.

**Answer:**

| Name | Expanded Name |
| --- | --- |
| `a:Order` | `{urn:orders:v1}Order` |
| `line` | `{urn:orders:v1}line` |
| `note` | `{}note` |
| `id` | `{}id` |
| `m:id` | `{urn:meta:v1}id` |

`a:Order` has its own prefix, `line` inherits the default namespace, and `note` resets the default to empty; the two `id` attributes differ because their namespaces differ.

### Exercise 2: Are These Two Payloads Considered to Have the Same Names?

```xml
<q:GetCustomerRequest
    xmlns:q="https://example.org/contracts/customer/v1"
    requestId="r-1">
    <q:customerId>C-1</q:customerId>
</q:GetCustomerRequest>
```

```xml
<GetCustomerRequest
    xmlns="https://example.org/contracts/customer/v1"
    requestId="r-1">
    <customerId>C-1</customerId>
</GetCustomerRequest>
```

**Answer:** Yes. Every business element and attribute name has the exact same corresponding expanded name. Only the way the namespace is expressed—via prefix vs. default namespace—differs.

### Exercise 3: Fix an Invalid Request Against the XSD in Section 4

Current request:

```xml
<c:GetCustomerRequest
    xmlns:c="https://example.org/contracts/customer/v1"
    c:requestId="r-2">
    <customerId>C-2</customerId>
</c:GetCustomerRequest>
```

**Answer:** There are two errors: `c:requestId` is qualified even though the schema requires unqualified; `customerId` has no prefix and no default namespace, so it currently belongs to no namespace. One valid fix:

```xml
<c:GetCustomerRequest
    xmlns:c="https://example.org/contracts/customer/v1"
    requestId="r-2">
    <c:customerId>C-2</c:customerId>
</c:GetCustomerRequest>
```

### Exercise 4: Why Doesn't `@PayloadRoot` Match?

The endpoint declares:

```java
@PayloadRoot(
    namespace = "https://example.org/contracts/customer/v1",
    localPart = "GetCustomerRequest"
)
```

The client sends `<GetCustomerRequest requestId="r-3">...</GetCustomerRequest>` in the SOAP Body, without a matching `xmlns` and without a prefix.

**Answer:** The element sent by the client is `{}GetCustomerRequest`; the endpoint expects `{https://example.org/contracts/customer/v1}GetCustomerRequest`. Matching only the local name is not enough. You must set the right namespace on the payload or use a declared prefix pointing to the contract URI.

## 11. Key Takeaways

- Namespaced element/attribute names are distinguished by **namespace URI + local name**; the prefix is not the name's identity.
- `xmlns="URI"` applies to **unprefixed elements**, including the element bearing the declaration and its child elements in scope; it **does not apply** to unprefixed attribute names.
- **Unprefixed attribute names always have no namespace**. For an attribute to have a namespace, it must carry a declared prefix.
- `xmlns=""` resets the default namespace to empty right at the element carrying the declaration and its unprefixed child elements.
- In contract-first XSD, read `targetNamespace`, `elementFormDefault`, `attributeFormDefault`, and any `form` declarations together; avoid confusing global with local declarations.
- SOAP `Envelope`/`Body` and the payload usually belong to **two different namespaces**. Spring-WS `@PayloadRoot`, JAXB, XPath, and schema validators must agree on the payload's full qualified name.

**Standard References:** [W3C — Namespaces in XML 1.0](https://www.w3.org/TR/xml-names/), [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/), [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
