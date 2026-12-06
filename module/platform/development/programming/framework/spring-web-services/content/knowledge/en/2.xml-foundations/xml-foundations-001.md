# XML Documents, Elements, Attributes, Text Content, and Well-Formedness

## Learning Objectives

After this lesson, you will be able to:

- Identify the structure of an XML document and distinguish the root element, child elements, attributes, and text content.
- Write syntactically valid XML: closing tags, tag nesting, naming rules, attribute quoting, and escaping special characters.
- Understand how namespaces identify elements in a SOAP message, especially when two systems use the same element name.
- Distinguish **well-formed** XML (syntactically valid structure) from **valid** XML (compliant with a DTD or XSD).
- Read and verify an XML payload before bringing it into an XSD/WSDL contract, JAXB mapping, or Spring Web Services endpoint.

## 1. What Is XML and What Role Does It Play in Spring Web Services?

**XML (Extensible Markup Language)** is a hierarchical text format in which tags describe the meaning of data. XML does not predefine business tags such as `orderId` or `customer`; the application and data contract decide them.

In **Spring Web Services (Spring-WS)**, SOAP messages are XML. When developing SOAP services following the **contract-first** approach, teams typically design the data structure with **XSD**, include it in the **WSDL** contract, generate or write **JAXB** classes to map XML to Java objects, and process the payload in an endpoint or SOAP client. If the XML has syntax errors, parsing the message may fail before business logic ever runs. If the XML is syntactically valid but does not match the XSD, contract validation may also fail.

Example of an XML document representing an order:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order id="ORD-001" priority="high">
    <customer>John Doe</customer>
    <item sku="BK-100" quantity="2">XML Book</item>
    <note>Deliver before 17:00 &amp; call before arrival</note>
</order>
```

This document has an XML declaration at the top, a root element `order`, two attributes on `order`, child elements, and text content. The `&` character in the note is written as `&amp;` so it is not interpreted as the start of an XML entity reference.

## 2. Structure of an XML Document

An XML document typically consists of an **optional XML declaration**, optionally accompanied by comments or processing instructions, and **exactly one root element** wrapping the document content.

```text
XML Document
├── Declaration <?xml ... ?> (optional)
└── Root element: <order> ... </order>
    ├── Attribute: id="ORD-001"
    ├── Child element: <customer> ... </customer>
    └── Child element: <item ...> ... </item>
```

### 2.1. XML Declaration

```xml
<?xml version="1.0" encoding="UTF-8"?>
```

- `version="1.0"` indicates the XML version; XML 1.0 is the standard version used in SOAP integrations.
- `encoding="UTF-8"` describes the byte encoding of the document; the actual byte content must match this declaration and the transport encoding.
- This is a **declaration**, not a data element, and it has no closing tag.
- If used, the declaration must appear at the very beginning of the document (except for a BOM, if present); XML can still be syntactically valid without a declaration.

### 2.2. Root Element and Element Tree

In the example, `order` is the **root element**. `customer`, `item`, and `note` are child elements. A child element can also contain descendant elements:

```xml
<order>
    <shippingAddress>
        <city>Seattle</city>
        <country>US</country>
    </shippingAddress>
</order>
```

XML describes a hierarchical tree. There **cannot** be two sibling root elements at the top level of the same XML document:

```xml
<!-- Invalid: two root elements -->
<order>...</order>
<customer>...</customer>
```

In a SOAP system, the root element of the **entire message** is usually `Envelope`; the root element of the **business payload** sits inside `Body`. You should distinguish these two levels when reading XML or testing a contract.

## 3. XML Elements: Opening Tags, Closing Tags, and Nesting

A regular element has the form:

```xml
<customer>John Doe</customer>
```

Here `<customer>` is the **opening tag**, `</customer>` is the **closing tag**, and `John Doe` is the **text content**. An empty element can use self-closing syntax:

```xml
<remark/>
```

`<remark/>` is equivalent to `<remark></remark>` in terms of empty element structure. An empty element may be allowed or disallowed by an XSD depending on the data type and contract constraints.

Important rules:

1. **Every opening tag must be closed with the exact matching name**, unless the self-closing form `/>` is used.
2. **Tags must be nested in proper order**: the element opened last must be closed first.
3. **Tag names are case-sensitive**: `Order` and `order` are two different names.
4. **Element names must not contain spaces** and must not start with a digit. Letters, underscores, and many Unicode characters are permitted under XML naming rules; the colon is reserved for namespaces.
5. XML itself does not enforce the order of child elements, but an **XSD can enforce** order, for example through `xs:sequence`.

Example of improper tag nesting:

```xml
<!-- Invalid: item is not closed before order closes -->
<order>
    <item>Book</order>
</item>
```

Corrected:

```xml
<order>
    <item>Book</item>
</order>
```

An element can also have **mixed content** (text interspersed with child elements):

```xml
<message>Order <strong>priority</strong> needs early processing.</message>
```

However, SOAP payloads governed by an XSD contract usually use explicit data structures rather than mixed content so that JAXB mapping remains stable and easy to validate.

## 4. XML Attributes: Metadata Attached to Elements

An **attribute** sits inside the opening tag and has the form `name="value"` or `name='value'`:

```xml
<item sku="BK-100" quantity="2" available='true'>XML Book</item>
```

Here `sku`, `quantity`, and `available` are attributes; `XML Book` is the text inside the `item` element.

| Attribute | Child Element |
| --- | --- |
| Written directly inside the opening tag, e.g., `sku="BK-100"`. | Has its own tags, e.g., `<sku>BK-100</sku>`. |
| The value is written as a string in the XML document; XSD can specify number, boolean, date, etc. | Can contain text, child elements, or mixed content. |
| Cannot contain child element structure inside the attribute value. | Suitable for structured or extensible business data. |
| Attributes on the same element have no meaningful order. | Child element order can be meaningful under XSD. |

Choosing between an attribute and an element must be based on the **XSD contract and business requirements**. For example, `orderId` may be an attribute or an element depending on the contract; client and server cannot swap them unilaterally. In contract-first SOAP, structured business data is usually modeled with child elements.

Common attribute errors:

```xml
<!-- Invalid: attribute value missing quotes -->
<item quantity=2/>

<!-- Invalid: duplicate attribute name on the same element -->
<item sku="BK-100" sku="BK-200"/>

<!-- Valid -->
<item quantity="2" sku="BK-100"/>
```

**Note:** Writing an attribute as `quantity="2"` does not automatically make it an integer in plain XML; XSD/JAXB or the application determines the type and processes the value.

## 5. Text Content, Special Characters, and CDATA

Text content consists of the characters between the opening tag and closing tag. XML treats certain characters as markup syntax, so when you want to store them as literal data, you must use the appropriate **entity references**.

| Character to Represent | How to Write in XML | Notes |
| --- | --- | --- |
| `&` | `&amp;` | Must be escaped in text content and attribute values. |
| `<` | `&lt;` | Must be escaped when used as data, so it is not parsed as an opening tag. |
| `>` | `&gt;` | Usually allowed directly; must be escaped to avoid the forbidden `]]>` sequence. |
| `"` | `&quot;` | Must be escaped when inside an attribute delimited by `"`. |
| `'` | `&apos;` | Must be escaped when inside an attribute delimited by `'`. |

Example:

```xml
<note>Value A &lt; B &amp; B &gt; 0</note>
<customer name="Lan &quot;QA&quot;"/>
```

When an XML parser reads this content, the application receives the text `Value A < B & B > 0` and the attribute value `Lan "QA"`. You must not write `A & B` directly in XML text because `&` begins an entity reference.

### 5.1. CDATA

A **CDATA section** lets you include text containing `<` or `&` without escaping each character individually:

```xml
<note><![CDATA[Condition: amount < 100 & status = NEW]]></note>
```

In terms of character data, the snippet above is equivalent to:

```xml
<note>Condition: amount &lt; 100 &amp; status = NEW</note>
```

CDATA **does not turn its contents into child XML elements**; the parser still delivers it as character data. CDATA cannot contain the closing sequence `]]>` inside it. Do not use CDATA to bypass structure required by an XSD.

### 5.2. Comments and Whitespace

```xml
<order>
    <!-- Display information for the handler -->
    <note>Morning delivery</note>
</order>
```

Comments have the form `<!-- ... -->` and cannot contain the `--` sequence inside them. Whitespace in text content can be significant data; do not assume all whitespace or newlines are stripped by the XML parser/JAXB. Handling rules also depend on the schema and application.

## 6. Namespaces: Unambiguously Identifying Elements in SOAP

Two systems might both name an element `Request` while representing two different kinds of data. An **XML namespace** provides a unique qualifier for element names. The semantically complete name is defined by the pair **namespace URI + local name**.

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>42</ord:orderId>
</ord:GetOrderRequest>
```

- `xmlns:ord="urn:example:orders:v1"` declares a namespace for the prefix `ord`.
- `ord:GetOrderRequest` has the **local name** `GetOrderRequest` and the namespace URI `urn:example:orders:v1`.
- `ord` is just a prefix chosen by the author; changing `ord` to `o` while pointing to the same URI still yields the same expanded element name.
- A namespace URI serves as an **identifier**; it does not need to be a reachable web address.

You can use a **default namespace** for elements:

```xml
<GetOrderRequest xmlns="urn:example:orders:v1">
    <orderId>42</orderId>
</GetOrderRequest>
```

In the snippet above, both `GetOrderRequest` and `orderId` belong to the default namespace. However, a default namespace **does not automatically apply to unprefixed attributes**:

```xml
<GetOrderRequest xmlns="urn:example:orders:v1" requestId="REQ-1"/>
```

Here the `requestId` attribute does not belong to the default namespace. This is a common point of confusion when reading XSD contracts or writing SOAP messages manually.

### 6.1. Example of a SOAP 1.1 Message

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Reading the message in order: `soap:Envelope` is the XML root of the message; `soap:Header` is an empty header section; `soap:Body` contains the **payload** `ord:GetOrderRequest` with the data `ord:orderId`.

This example uses the **SOAP 1.1** namespace. SOAP 1.2 uses a different Envelope namespace (`http://www.w3.org/2003/05/soap-envelope`); they cannot be swapped arbitrarily. On the Spring-WS side, an endpoint using `@PayloadRoot(namespace = "urn:example:orders:v1", localPart = "GetOrderRequest")` matches the payload based on namespace and local name, not on the prefix `ord`.

## 7. What Is the Difference Between Well-Formed and Valid?

In XML contexts, you must distinguish two questions:

1. **Well-formed (syntactically correct structure):** Does the document obey XML rules for tags, nesting, quotes, entity references, valid characters, single root element, etc.?
2. **Valid (compliant with a contract):** Does a well-formed document conform to the declarations and constraints in the corresponding **DTD or XSD**?

A document can be well-formed yet **not valid**. XSD lets you specify names, namespaces, element order and occurrence counts, data types, value constraints, required attributes, and more.

Example XSD contract for the `GetOrderRequest` payload:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">
    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

A payload conforming to the XSD above:

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>42</ord:orderId>
</ord:GetOrderRequest>
```

The payload below is **still well-formed** but **not valid against the XSD above**, because `abc` is not a positive integer:

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>abc</ord:orderId>
</ord:GetOrderRequest>
```

Beyond data types, renaming `ord:orderId` to `ord:id`, changing the namespace URI, adding an unpermitted element, or reversing element order inside `xs:sequence` (when there are multiple elements) will all make the payload violate the contract. **Well-formedness does not guarantee contract-first SOAP compatibility.**

Note: The sample XSD above describes the **business payload**, not the entire `soap:Envelope`. When validating a SOAP message, you must use an appropriate validation mechanism for the payload and/or SOAP structure.

## 8. Common Syntax Errors and How to Fix Them

| Broken XML | Problem | Fix |
| --- | --- | --- |
| `<Order></order>` | Tag names are case-sensitive. | `<Order></Order>` |
| `<a><b></a></b>` | Tags are nested in the wrong order. | `<a><b></b></a>` |
| `<a/><b/>` | There are two root elements. | Use a single wrapper element, e.g., `<root><a/><b/></root>`. |
| `<item qty=2/>` | Missing quotes around attribute value. | `<item qty="2"/>` |
| `<item id="1" id="2"/>` | Duplicate attribute name. | Keep only one `id`. |
| `<note>A & B</note>` | Unescaped `&` character. | `<note>A &amp; B</note>` |
| `<note>1 < 2</note>` | `<` is interpreted as opening a tag. | `<note>1 &lt; 2</note>` |
| `<p:Request/>` | Prefix `p` has no declared namespace. | Declare `xmlns:p="urn:example:orders:v1"` within scope. |

Another less visible error is an **encoding declaration that does not match the actual bytes**. Save and transmit XML with a consistent encoding (usually UTF-8); when using HTTP/SOAP, also check the transport-layer encoding information.

When receiving XML data from untrusted sources, configure the parser securely, especially around DTDs and external entities to prevent **XML External Entity (XXE)** attacks. This is a parser security configuration issue, distinct from whether a document is well-formed.

## 9. How to Verify XML Before SOAP Integration

A practical verification workflow:

1. **Check syntax:** Does the document have exactly one root, matching closing tags, quoted attributes, and properly escaped special characters?
2. **Check namespaces:** Do the namespace URI, local name, and SOAP version match the contract? Do not compare only the visible prefixes.
3. **Check XSD:** Validate the payload against the agreed schema; pay attention to element order, data types, and required constraints.
4. **Check mapping:** With JAXB, test marshalling and unmarshalling between XML and Java objects using the project's configuration.
5. **Check integration:** Send the message through the SOAP client/endpoint and inspect any parse errors, validation errors, or SOAP Faults.

If your environment has `xmllint` (part of libxml2) installed, you can test a **standalone XML payload** saved in `request.xml` against the corresponding XSD saved in `order.xsd`:

```bash
# Check XML well-formedness only
xmllint --noout request.xml

# Also validate against the XSD contract
xmllint --noout --schema order.xsd request.xml
```

These two commands answer **two different questions**: whether the XML can be parsed, and whether the data conforms to the schema. For a complete SOAP Envelope, do not validate the entire document directly against an XSD that only describes `GetOrderRequest`; extract the payload or use a SOAP-aware tool.

## 10. Self-Check Exercises

**Exercise 1 — Fix a syntactically broken document.** Find all errors in the following snippet:

```xml
<GetOrderRequest>
    <orderId>42</orderId>
    <note>A & B</note>
</GetOrderResponse>
```

**Answer:** Change the final closing tag to `</GetOrderRequest>` and change `A & B` to `A &amp; B`.

**Exercise 2 — Classify the error.** Suppose the XSD contract requires `orderId` to have type `xs:positiveInteger`. Is `<orderId>0</orderId>` syntactically valid XML, and is it XSD-valid?

**Answer:** This XML is well-formed if used as a standalone document; however, the value `0` is not valid for `xs:positiveInteger`, so it is not valid against the stated XSD constraint.

**Exercise 3 — Understand namespaces.** Two payloads use prefixes `ord:GetOrderRequest` and `o:GetOrderRequest`, both binding their prefixes to `urn:example:orders:v1`. Do they refer to the same element name?

**Answer:** Yes. Both share the same namespace URI and local name `GetOrderRequest`. Conversely, the same prefix `ord` pointing to different namespace URIs represents different elements.

**Exercise 4 — Connect to Spring-WS.** Why can well-formed XML still be rejected by an endpoint or validation layer?

**Answer:** The payload might have the wrong namespace, local name, structure, or data types compared to the XSD; the endpoint might not match `@PayloadRoot`, or the schema validator might raise an error. Being syntactically parseable is only the first requirement for a compatible SOAP message.

## Key Takeaways

XML is read as a **tree of elements with exactly one root**, where attributes live in opening tags and text content lives inside elements. Proper tag closing, correct nesting, escaping special characters, and accurate namespace declarations make a document **well-formed**. For a Spring-WS SOAP service to work properly under a **contract-first** design, the payload must also be **valid against the XSD** and match the element name and namespace expected by both the contract and the endpoint.
