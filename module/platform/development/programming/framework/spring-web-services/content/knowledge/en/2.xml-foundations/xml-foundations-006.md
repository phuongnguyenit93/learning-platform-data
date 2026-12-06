# Element Order, Mixed Content, and Significant Differences in XML Contracts

In SOAP services developed using the **contract-first** approach with Spring Web Services (Spring-WS), XML is structured, rule-governed data—not merely a string containing tags. Two documents that look nearly identical can still differ in XSD validity, business meaning, or JAXB mapping results. In particular, **child element order**, **mixed text and element content**, **whitespace**, **namespaces**, and **element presence** can all determine whether a SOAP message complies with the contract.

This lesson belongs to the **XML Foundations** chapter, set in the context of developing SOAP services with **Spring Web Services**: designing XSD/WSDL, generating JAXB models, implementing endpoints and SOAP clients, handling SOAP Faults, interceptors, XML security/WS-Security, digital certificates, and compatibility testing in enterprise system integrations.

## 1. Distinguishing Well-Formed XML from Contract-Valid XML

Separate three questions:

1. **Well-formed XML?** Does the document have a single root element, properly matched closing tags, valid character escaping, and properly declared namespaces?
2. **Schema-valid XML?** Does the document conform to the published XSD: element names, order, occurrence counts, data types, facets/constraints, and allowed content?
3. **Business-valid XML?** Does the data satisfy business conditions that XSD has not expressed or cannot fully express—for instance, whether the customer exists and whether the order quantity does not exceed inventory?

For example, the following snippet is well-formed XML, yet it can be **invalid against the XSD** if the contract requires `customerId` to appear before `itemId`:

```xml
<o:PlaceOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:itemId>BOOK-01</o:itemId>
    <o:customerId>C-100</o:customerId>
</o:PlaceOrderRequest>
```

An endpoint or SOAP client should never infer contract validity merely by checking whether XML parses cleanly.

## 2. Child Element Order Is Governed by XSD

In XML, child elements have **document order**. However, whether that order is contractually mandatory depends on the **content model** in the XSD.

### 2.1. `xs:sequence`: Enforces the Declared Order

Consider an order placement contract:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.org/orders/v1"
           targetNamespace="https://example.org/orders/v1"
           elementFormDefault="qualified">

    <xs:element name="PlaceOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="customerId" type="xs:string"/>
                <xs:element name="itemId" type="xs:string"
                            minOccurs="1" maxOccurs="unbounded"/>
                <xs:element name="note" type="xs:string" minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="PlaceOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

With `xs:sequence`, the valid structure is **one `customerId`, followed by at least one `itemId`, and finally an optional `note`**:

```xml
<o:PlaceOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:customerId>C-100</o:customerId>
    <o:itemId>BOOK-01</o:itemId>
    <o:itemId>PEN-02</o:itemId>
    <o:note>Deliver at the front desk</o:note>
</o:PlaceOrderRequest>
```

Both variants below are *well-formed* yet **invalid against the XSD above**:

```xml
<!-- Invalid: itemId precedes customerId -->
<o:PlaceOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:itemId>BOOK-01</o:itemId>
    <o:customerId>C-100</o:customerId>
</o:PlaceOrderRequest>
```

```xml
<!-- Invalid: note is inserted between itemId elements -->
<o:PlaceOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:customerId>C-100</o:customerId>
    <o:itemId>BOOK-01</o:itemId>
    <o:note>Morning delivery</o:note>
    <o:itemId>PEN-02</o:itemId>
</o:PlaceOrderRequest>
```

`minOccurs` and `maxOccurs` specify the occurrence count of **each element at its designated position**, not permission to relocate that element freely to another position. When omitted, both default to `1`.

### 2.2. `xs:choice`: Choosing a Valid Branch

When a request must specify *one of two* contact channels, use `xs:choice`:

```xml
<xs:complexType xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:choice>
        <xs:element name="email" type="xs:string"/>
        <xs:element name="phone" type="xs:string"/>
    </xs:choice>
</xs:complexType>
```

Under this declaration, only `email` **or** `phone` may appear; both cannot be sent together. `xs:choice` defaults to a single selection. If `maxOccurs` greater than `1` is placed on the group, the contract may permit multiple selections; always read the occurrence constraints before drawing conclusions.

### 2.3. `xs:all`: Allowing Elements in Any Order

When fields are independent and order does not matter, XSD provides `xs:all`:

```xml
<xs:complexType xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:all>
        <xs:element name="firstName" type="xs:string"/>
        <xs:element name="lastName" type="xs:string"/>
        <xs:element name="middleName" type="xs:string" minOccurs="0"/>
    </xs:all>
</xs:complexType>
```

`firstName` can come before or after `lastName`. In **XSD 1.0**, each element inside an `xs:all` group can occur at most once and the group itself is subject to occurrence restrictions. Do not treat `xs:all` as an automatic drop-in replacement for every `xs:sequence` containing repeating lists; restrictions may differ in XSD 1.1.

| Construct | Meaning | Suitable Example |
| --- | --- | --- |
| `xs:sequence` | Elements/groups appear in a fixed declared order | SOAP requests with a stable field order |
| `xs:choice` | Select one branch among the declared options per selection | Email **or** phone number |
| `xs:all` | Elements appear regardless of order, within `xs:all` constraints | Group of single-occurrence profile fields |

An `xs:sequence` can also contain a nested `xs:choice`. When reading a complex contract, examine the **entire compositor tree and occurrence constraints**, rather than reading individual `xs:element` lines in isolation.

## 3. Element-Only Content, Text Content, and Mixed Content

Distinguish three content representations:

| Content Type | Example | Common XSD Modeling |
| --- | --- | --- |
| **Element-only** | `<order><id>42</id></order>` | `xs:complexType` with `xs:sequence`/`choice`/`all`, default `mixed="false"` |
| **Simple content** | `<amount currency="VND">250000</amount>` | `xs:simpleContent` to pair a simple value with attributes |
| **Mixed content** | `<p>Read terms <strong>carefully</strong>.</p>` | `xs:complexType mixed="true"` with text interspersed among child elements |

### 3.1. Why `mixed="true"` Matters

A sample contract for a description block with emphasized text:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:t="https://example.org/documents/v1"
           targetNamespace="https://example.org/documents/v1"
           elementFormDefault="qualified">
    <xs:element name="description">
        <xs:complexType mixed="true">
            <xs:sequence>
                <xs:element name="strong" type="xs:string"
                            minOccurs="0" maxOccurs="unbounded"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

A valid payload might be:

```xml
<d:description xmlns:d="https://example.org/documents/v1">Pay
    <d:strong>before 17:00</d:strong> today.</d:description>
```

The content tree preserves an ordered sequence of nodes:

```text
description
├── text: "Pay\n    "
├── strong
│   └── text: "before 17:00"
└── text: " today."
```

If `mixed="true"` is omitted, an element-only complex type forbids non-whitespace text segments between child elements. Conversely, enabling `mixed="true"` **does not disable rules on child elements**: the `strong` elements must still conform to the declared `xs:sequence`.

In this example, the order of text segments and emphasized elements directly affects the sentence the user reads. Calling `getTextContent()` alone concatenates all text into one string and loses the `strong` markup boundaries. Collecting `strong` elements into a separate list is also insufficient to reconstruct their original positions in the sentence.

### 3.2. How Does JAXB Map Mixed Content?

In a contract-first workflow, the XSD code generator (commonly XJC/JAXB code generation) can generate a field annotated with `@XmlMixed` and a content list holding multiple object types. That list preserves the **interleaved order of text and elements**; exact types and accompanying annotations (such as `@XmlElementRef` or `@XmlElementRefs`) depend on the schema and code generator.

Implementation guidelines:

- Traverse the content list **in exact order** when processing or rendering mixed content.
- Do not arbitrarily reorder or merge elements during marshalling/unmarshalling.
- Do not hand-edit generated JAXB classes; adjust the XSD/bindings and regenerate code when the contract changes.
- Distinguish `@XmlMixed` from `@XmlValue`: `@XmlValue` serves a simple text value (optionally with attributes), not a general solution for text interleaved with multiple elements.

Mixed content is typically appropriate for documents, rich-text notes, or legal clauses. For business SOAP messages with structured data fields, an element-only structure is usually easier to generate, validate, and maintain. Do not enable `mixed` merely to suppress XSD errors caused by misplaced text.

## 4. Subtle XML Differences That Can Change Contract Meaning

### 4.1. Namespaces and Full Element Names

A namespaced XML element's name is determined by **namespace URI + local name**. Two different prefixes pointing to the same URI represent the same expanded name:

```xml
<a:customerId xmlns:a="https://example.org/orders/v1">C-100</a:customerId>
<b:customerId xmlns:b="https://example.org/orders/v1">C-100</b:customerId>
```

However, changing the namespace URI from `/v1` to `/v2` changes the element name in the sense of XML Namespaces, even though the local name remains `customerId`. In the XSD from Section 2, `elementFormDefault="qualified"` requires locally declared child elements to appear in the target namespace. An unnamespaced `<customerId>` element is not automatically equivalent to `<o:customerId>`.

A default namespace applies to unprefixed element names, **not automatically to unprefixed attributes**. This is a frequent cause of XML that looks right to the eye yet fails to match JAXB or the schema validator.

### 4.2. Attribute Order Differs from Element Order

The two forms below carry the exact same attribute names and values in the XML model, because attribute order is not significant:

```xml
<item code="P01" unit="piece"/>
<item unit="piece" code="P01"/>
```

Conversely, **child element** order is part of the document structure; it must not be reordered arbitrarily if the XSD specifies `xs:sequence`. Do not compare SOAP messages as raw byte strings when the goal is checking XML structural equivalence.

### 4.3. Absent, Empty, and `xsi:nil` Are Not Synonymous

Consider the declaration:

```xml
<xs:element name="note" type="xs:string"
            minOccurs="0" nillable="true"
            xmlns:xs="http://www.w3.org/2001/XMLSchema"/>
```

The following forms carry different meanings:

```xml
<!-- 1. No note: optional element omitted -->

<!-- 2. note present with empty string -->
<o:note xmlns:o="https://example.org/orders/v1"/>

<!-- 3. note present, value marked nil -->
<o:note xmlns:o="https://example.org/orders/v1"
        xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:nil="true"/>

<!-- 4. note present containing a single space character -->
<o:note xmlns:o="https://example.org/orders/v1"> </o:note>
```

`minOccurs="0"` permits **omitting the element**; `nillable="true"` permits **sending the element with `xsi:nil="true"`**. An empty `note` element is still a present element and for `xs:string` normally represents an empty string. `xsi:nil="true"` is valid only if the declaration allows nillable and the element contains no content incompatible with nil state.

In JAXB, Java `null` is **not always enough** to distinguish an omitted element from an `xsi:nil` element; mappings may use `JAXBElement` or appropriate annotations and code-generation bindings. If business logic must differentiate "do not update this field", "clear value", and "set empty string", the contract must document those three states explicitly.

### 4.4. Whitespace in Text Content

The following snippets do not necessarily represent the same data:

```xml
<message>Urgent delivery</message>
<message>Urgent  delivery</message>
```

XSD defines `whiteSpace` rules by data type:

| Type / Derived Type | Whitespace Rule | Effect |
| --- | --- | --- |
| `xs:string` | `preserve` | Preserves differences between single and multiple spaces |
| `xs:normalizedString` | `replace` | Replaces tab, CR, and LF with spaces |
| `xs:token` | `collapse` | Normalizes and collapses consecutive whitespace runs, and trims leading/trailing whitespace |

Adding newlines, indentation, or running an XML formatter can modify text nodes, especially with **mixed content**. In element-only content, indentation whitespace may be treated differently by applications than meaningful data whitespace; never assume every parser automatically strips whitespace.

### 4.5. Comments, CDATA, Entities, and Escaping

Representations such as `&amp;` and the decoded `&` character express the same data character in valid positions. CDATA is a way of writing text without escaping certain characters; it **does not turn markup inside CDATA into real XML elements**:

```xml
<message><![CDATA[<strong>Priority</strong>]]></message>
```

Here `<strong>` is **text**, not an element node. Comments are generally not used for business data. Nevertheless, keeping or stripping comments, CDATA, whitespace, or prefixes during XML transformation/normalization can affect byte comparisons and **XML Signatures**, depending on the canonicalization and transforms applied.

## 5. Impact on Spring Web Services and JAXB

### 5.1. Contract-First Connects XSD with WSDL, Endpoints, and Clients

Common workflow:

```mermaid
flowchart LR
    A["XSD: structure and constraints"] --> B["WSDL: SOAP messages/operations"]
    A --> C["Generate JAXB classes"]
    C --> D["Spring-WS @Endpoint"]
    C --> E["SOAP client / WebServiceTemplate"]
    D --> F["Exchanged SOAP XML"]
    E --> F
    F --> G["XSD and business validation"]
```

From the XSD in Section 2, the JAXB code generator can produce a Java class representing `PlaceOrderRequest` with an equivalent element-order declaration:

```java
// Illustrative excerpt: actual package, annotations, fields, and accessors
// depend on the JAXB version and code-generation tool.
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "", propOrder = {
    "customerId",
    "itemId",
    "note"
})
@XmlRootElement(name = "PlaceOrderRequest")
public class PlaceOrderRequest {
    @XmlElement(required = true)
    protected String customerId;

    @XmlElement(required = true)
    protected List<String> itemId;

    protected String note;
    // getters/setters ...
}
```

`propOrder` reflects the contract's element order. Marshalling the object with JAXB produces XML according to that mapping; the repeating `itemId` field is preserved as a list. Do not "fix XML ordering bugs" by manually reordering elements after marshalling: inspect the XSD, JAXB configuration, and generated class version in use.

A Spring-WS endpoint can route by the namespace and local name of the payload root element:

```java
@Endpoint
public class OrderEndpoint {
    private static final String NS = "https://example.org/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "PlaceOrderRequest")
    @ResponsePayload
    public PlaceOrderResponse placeOrder(
            @RequestPayload PlaceOrderRequest request) {
        PlaceOrderResponse response = new PlaceOrderResponse();
        response.setOrderId("ORD-1001");
        return response;
    }
}
```

This is an endpoint body example; appropriate Spring-WS, JAXB, and WSDL/XSD configuration is required to run in practice. In newer Spring-WS systems using Jakarta EE, JAXB annotations belong to `jakarta.xml.bind.annotation`; older projects may use `javax.xml.bind.annotation`. Do not mix the two API sets in an incompatible configuration.

### 5.2. How Errors Are Detected in a SOAP Request

A valid SOAP Body may contain the payload from Section 2:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="https://example.org/orders/v1">
    <soapenv:Header/>
    <soapenv:Body>
        <o:PlaceOrderRequest>
            <o:customerId>C-100</o:customerId>
            <o:itemId>BOOK-01</o:itemId>
        </o:PlaceOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

The example uses SOAP 1.1; SOAP 1.2 has its own envelope namespace. The business XSD in Section 2 describes the **payload**, not the SOAP protocol's `Envelope`/`Header`/`Body` directly.

In Spring-WS:

1. The SOAP parser reads the envelope and extracts the payload.
2. A schema-validating interceptor, such as `PayloadValidatingInterceptor` if enabled, can intercept structural errors before endpoint logic executes.
3. JAXB unmarshals XML into Java objects; mismatched mappings can cause conversion failures even when XML parses cleanly.
4. The endpoint validates business rules and builds the result; JAXB marshals it back into response XML.
5. The client side can validate the received payload against the corresponding contract.

**Do not assume JAXB unmarshalling always checks every XSD constraint.** Configure explicit schema validation wherever contract enforcement is needed. When a request has wrong element order, how it translates into a SOAP Fault depends on interceptors, exception resolver configuration, and endpoint design. `SoapFaultMappingExceptionResolver` can be configured to map appropriate exceptions to clear Faults; do not turn every validation error into an unexplained server error.

### 5.3. XML Signature and WS-Security Change XML Handling Requirements

In enterprise integrations, messages may be signed via WS-Security, using certificates to authenticate the sender and protect integrity. XML Canonicalization (C14N) normalizes certain representational differences, yet **it does not permit arbitrarily reordering child elements or altering signed text content**. A payload transformation or pretty-printing pass can break signature verification depending on the signed nodes and applied transforms.

Therefore, distinguish two checks:

- **XSD validation:** Does the message have the right structure and conform to the contract?
- **Signature verification:** Is the signed content intact and verifiable with a trusted key/certificate?

XML that is valid against the XSD can still have an invalid signature; XML with a valid signature can still violate the XSD or business rules. Never mutate a signed payload before running the appropriate security verification.

## 6. Contract Evolution and Compatibility Testing

Suppose the provider adds a `promotionCode` field after `note` in `xs:sequence`:

```xml
<xs:element name="promotionCode" type="xs:string" minOccurs="0"
            xmlns:xs="http://www.w3.org/2001/XMLSchema"/>
```

Setting `minOccurs="0"` keeps **old requests** valid against the new schema if nothing else changed. However, **new requests containing `promotionCode`** are not automatically valid against the old schema; a client or service still validating against the old XSD may reject them. Actual compatibility also depends on how JAXB handles unknown elements, business rules, and other constraints. Inserting the new field between `customerId` and `itemId` also risks breaking the element order of existing payloads or hand-written XML.

Changes to review carefully:

| Change | Integration Risk |
| --- | --- |
| Reordering elements in `xs:sequence` | Existing requests/responses may become invalid |
| Changing `minOccurs="0"` to `1` | Older clients omitting the field are rejected |
| Appending an optional field at the end of a sequence | Old requests may remain valid against new XSD; old schemas/clients may reject new payloads |
| Changing the namespace URI | QNames and `@PayloadRoot` routing change |
| Switching from element-only to mixed content | JAXB model and text handling may change |
| Changing `xs:string` to `xs:token` | Whitespace values may be normalized differently |
| Changing `nillable`/absence rules | Meaning of null, empty, and field updates may change |

For breaking changes, consider a new contract version—such as a `/v2` namespace with accompanying WSDL/XSD—and define a deprecation window for older clients. Never infer "backward-compatible" solely because the XML remains well-formed.

### Recommended Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Payload in valid `xs:sequence` order | XSD accepts; endpoint receives complete data |
| Swapped `customerId` and `itemId` | XSD rejects; appropriate error reporting |
| Multiple `itemId` elements in correct position | List marshals/unmarshals all items in order |
| `note` absent, empty, single space, or `xsi:nil` | States distinguished per constraints and business rules |
| Sending both branches of `xs:choice` | Rejected when schema allows only one selection |
| Mixed content with text before/after elements | Order and content preserved across marshal/unmarshal round-trip |
| Different prefix with the same namespace URI | Still resolves to the same QName unless constrained otherwise |
| Different namespace URI | Contract/routing mismatch detected |
| SOAP payload with new field, client on old schema | Incompatibility risk detected |
| SOAP message with WS-Security signature | Signature verifies on original content and detects tampering of signed content |

You can test at multiple levels: direct XML validation against XSD; JAXB round-trip tests; endpoint tests with `MockWebServiceClient`; SOAP client tests with `MockWebServiceServer` or integration environments; and contract tests across WSDL/XSD versions. For schema errors, verify the actual Fault response rather than checking only an internal exception.

## 7. Diagnostic Workflow When Two Systems Disagree on XML

1. **Identify the exact XSD/WSDL versions** used by each system, including target namespaces and imported schemas.
2. **Inspect the QName of the payload root element** first; verify local name and namespace URI, not just prefixes.
3. **Read the content model in order**: `xs:sequence`, `xs:choice`, `xs:all`, `minOccurs`, and `maxOccurs`.
4. **Compare text nodes and element states**: absent, empty string, nil, whitespace, and mixed content.
5. **Validate the payload against the matching XSD version** to get exact errors on expected elements and failure positions.
6. **Check JAXB classes and marshaller configuration** to see which contract version generated them; verify `propOrder`, namespaces, and annotations.
7. **Inspect SOAP Fault and interceptor logs**, and only then analyze business logic errors or WS-Security signature verification if applicable.

Avoid "quick fixes" like disabling schema validation or manipulating XML with string operations. The sustainable fix is bringing both sides onto the same versioned contract with shared sample test suites.

## 8. Self-Check

**Question 1.** An XSD uses `xs:sequence` with order `accountId`, `amount`, `currency`. Is XML placing `currency` before `amount` well-formed? Is it schema-valid?

**Answer:** It can still be well-formed; it is not schema-valid unless the XSD provides another valid branch for that ordering.

**Question 2.** A description reads `Pay <strong>now</strong> today`. Why is storing only an array of `strong` elements insufficient to restore the original text?

**Answer:** The text before and after `strong` are also nodes in the content order; the interleaved sequence of text nodes and element nodes must be preserved.

**Question 3.** Do `<note/>` and omitting `note` represent the same contract state?

**Answer:** No. In one case the element is present with empty content; in the other the element is absent. Validity and meaning depend on the XSD and business logic.

**Question 4.** Does adding an optional element at the end of `xs:sequence` guarantee all existing clients can handle the new response?

**Answer:** No. The new XSD may accept old payloads, but old clients validating against the old XSD or using strict JAXB mappings may reject the unknown element.

**Question 5.** If XML passes schema validation, can WS-Security signature verification be skipped?

**Answer:** No. Schema validation and signature verification check completely different properties of the message.

## Key Takeaways

- **Child element order can be part of the contract.** `xs:sequence` enforces order; `xs:choice` defines alternatives; `xs:all` allows reordering within specific limits.
- **Mixed content is an interleaved stream of text and elements.** The order of all content nodes must be preserved.
- **Namespace URIs, absent/empty/nil states, and whitespace can change meaning.** Never treat XML documents as equivalent just because they look similar.
- **Contract-first requires testing XSD, JAXB, endpoints, clients, and version compatibility.** When WS-Security is involved, also verify signatures and ensure signed content is never modified outside allowed transforms.
