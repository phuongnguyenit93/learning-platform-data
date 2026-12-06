# `xs:sequence`, `xs:choice`, `xs:all`, and Element Ordering Constraints

In **contract-first** XSD design for SOAP services, element names and data types are not the only parts of the contract. **Child element ordering**, occurrence counts, and permitted structural branches are also rules that client and server must agree upon. XML that is completely well-formed can still be **invalid against the XSD** when fields arrive out of order, required fields are missing, or the wrong branch is chosen.

This lesson belongs to the **XSD Design** chapter of the **SPRING_WEB_SERVICES** module. In Spring Web Services (Spring-WS), these decisions propagate from the XSD to payload elements in WSDL, JAXB models, endpoints, SOAP clients, validating interceptors, and enterprise interoperability tests. This lesson focuses on designing the three content compositors—`xs:sequence`, `xs:choice`, and `xs:all`—while connecting them to SOAP Faults and XML/WS-Security in practice.

## 1. From Ordered XML to XSD Rules

XML preserves **child node order**. For example:

```xml
<order>
    <customerId>C-100</customerId>
    <quantity>2</quantity>
</order>
```

and:

```xml
<order>
    <quantity>2</quantity>
    <customerId>C-100</customerId>
</order>
```

are both well-formed XML. Yet whether both satisfy the contract depends on `order`'s **content model** in the XSD. If `xs:sequence` lists `customerId` then `quantity`, only the first form is valid. If `xs:all` is used for two elements occurring at most once, either order can be valid.

Do not confuse **child element order** with **attribute order**. In XML, `<item sku="A" unit="piece"/>` and `<item unit="piece" sku="A"/>` carry the same attribute set; attribute order is insignificant in the XML data model. By contrast, child element order affects schema validity, JAXB mapping, and XML signatures.

An XSD contract commonly combines:

| Component | Constraint |
| --- | --- |
| `xs:sequence` | Content particles appear in declared order |
| `xs:choice` | Selects one branch of the group per occurrence of the choice |
| `xs:all` | Member elements may appear in any order, within `all`'s limits |
| `minOccurs` | Minimum occurrences of an element or group |
| `maxOccurs` | Maximum occurrences; may be `unbounded` where allowed |
| `xs:element type=...` | Simple or complex type of the element |
| `elementFormDefault` / `form` | Namespace rules for locally declared elements |

**Default** when `minOccurs` and `maxOccurs` are allowed yet omitted: both equal `1`. Never assume that "a field without explicit occurrence attributes is automatically optional."

## 2. `xs:sequence`: Strictly Ordered Structure

### 2.1. Complete XSD Example

An order-creation service accepts a customer ID, one or more line items, one delivery option, and an optional note:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.org/orders/v1"
           targetNamespace="https://example.org/orders/v1"
           elementFormDefault="qualified">

    <xs:complexType name="OrderLineType">
        <xs:sequence>
            <xs:element name="sku" type="xs:string"/>
            <xs:element name="quantity" type="xs:positiveInteger"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="CreateOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="customerId" type="xs:string"/>
                <xs:element name="line" type="tns:OrderLineType"
                            minOccurs="1" maxOccurs="unbounded"/>
                <xs:choice>
                    <xs:element name="shipTo" type="xs:string"/>
                    <xs:element name="pickupAt" type="xs:string"/>
                </xs:choice>
                <xs:element name="note" type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="CreateOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

This XSD is written to be compatible with **XML Schema 1.0**. Locally declared child elements belong to the target namespace due to `elementFormDefault="qualified"`.

For the request, the structure reads as:

```text
CreateOrderRequest
  1. customerId                 exactly 1 time
  2. line                       1 or more times
       2.1 sku                  exactly 1 time
       2.2 quantity             exactly 1 time
  3. (shipTo OR pickupAt)       choose exactly 1 branch
  4. note                       0 or 1 time
```

**Valid** payload:

```xml
<o:CreateOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:customerId>C-100</o:customerId>
    <o:line>
        <o:sku>BOOK-01</o:sku>
        <o:quantity>2</o:quantity>
    </o:line>
    <o:line>
        <o:sku>PEN-03</o:sku>
        <o:quantity>5</o:quantity>
    </o:line>
    <o:shipTo>12 Nguyen Hue</o:shipTo>
    <o:note>Deliver during business hours</o:note>
</o:CreateOrderRequest>
```

The following three scenarios are **invalid** against this XSD:

```xml
<!-- Wrong: customerId is not at the start of the sequence. -->
<o:CreateOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:line>
        <o:sku>BOOK-01</o:sku>
        <o:quantity>2</o:quantity>
    </o:line>
    <o:customerId>C-100</o:customerId>
    <o:pickupAt>STORE-01</o:pickupAt>
</o:CreateOrderRequest>
```

```xml
<!-- Wrong: inside each line, sku must precede quantity. -->
<o:CreateOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:customerId>C-100</o:customerId>
    <o:line>
        <o:quantity>2</o:quantity>
        <o:sku>BOOK-01</o:sku>
    </o:line>
    <o:pickupAt>STORE-01</o:pickupAt>
</o:CreateOrderRequest>
```

```xml
<!-- Wrong: note appears before the required delivery branch. -->
<o:CreateOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:customerId>C-100</o:customerId>
    <o:line>
        <o:sku>BOOK-01</o:sku>
        <o:quantity>2</o:quantity>
    </o:line>
    <o:note>Counter pickup</o:note>
    <o:pickupAt>STORE-01</o:pickupAt>
</o:CreateOrderRequest>
```

In all three examples, an XML parser can still read the document. It is the **schema validator** that detects the contract violation in order or multiplicity. JAXB unmarshaling does not enforce all XSD constraints by default unless validation is configured.

### 2.2. `minOccurs` and `maxOccurs` Do Not Alter Position

Given:

```xml
<xs:sequence xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:element name="id" type="xs:string"/>
    <xs:element name="tag" type="xs:string"
                minOccurs="0" maxOccurs="unbounded"/>
    <xs:element name="description" type="xs:string"
                minOccurs="0"/>
</xs:sequence>
```

Any `tag` elements, if present, must form a contiguous block **after `id` and before `description`**. You cannot insert a `tag` after `description` assuming `maxOccurs="unbounded"` allows it anywhere.

This model accepts `id` alone, `id + description`, `id + multiple tags`, or `id + multiple tags + description`. It rejects `description + id` or `id + description + tag`.

### 2.3. Repeating a Sequence Group vs. Repeating Individual Fields

Suppose a message holds multiple key/value pairs where **each pair must follow key-then-value order**:

```xml
<xs:complexType xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:sequence>
        <xs:element name="batchId" type="xs:string"/>
        <xs:sequence minOccurs="1" maxOccurs="unbounded">
            <xs:element name="key" type="xs:string"/>
            <xs:element name="value" type="xs:string"/>
        </xs:sequence>
    </xs:sequence>
</xs:complexType>
```

This group accepts `batchId, key, value, key, value`. Replacing the inner group with `key maxOccurs="unbounded"` followed by `value maxOccurs="unbounded"` yields a **different** contract: it allows multiple `key`s first followed by multiple `value`s, losing the pairwise association.

In real designs, you can also define an `EntryType` containing `key` and `value` and repeat an `entry` element. That pattern usually maps more cleanly to JAXB objects and expresses the business unit better.

## 3. `xs:choice`: Branch Selection, Not Free Ordering

### 3.1. Single Choice

In the order-creation XSD above:

```xml
<xs:choice xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:element name="shipTo" type="xs:string"/>
    <xs:element name="pickupAt" type="xs:string"/>
</xs:choice>
```

Because both occurrence attributes on the **group** default to `1`, each request must contain **exactly one** of `shipTo` or `pickupAt`. Sending both is invalid. Sending neither is also invalid.

`xs:choice` selects **one branch of the group**, and each branch can itself be a group more complex than a single element:

```xml
<xs:choice xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:sequence>
        <xs:element name="bankCode" type="xs:string"/>
        <xs:element name="bankReference" type="xs:string"/>
    </xs:sequence>
    <xs:element name="cardToken" type="xs:string"/>
</xs:choice>
```

Either send **`bankCode` then `bankReference`**, or send **`cardToken`**. Sending `bankReference` before `bankCode` is still invalid because *inside the selected branch* there is an `xs:sequence`.

### 3.2. Repeating an `xs:choice` Group

```xml
<xs:choice xmlns:xs="http://www.w3.org/2001/XMLSchema"
           minOccurs="1" maxOccurs="unbounded">
    <xs:element name="email" type="xs:string"/>
    <xs:element name="phone" type="xs:string"/>
</xs:choice>
```

Allows a sequence such as:

```xml
<email>a@example.org</email>
<phone>0900000000</phone>
<email>b@example.org</email>
```

Each **iteration of the group** selects one branch. Thus `maxOccurs="unbounded"` on `choice` **does not mean "pick one type for the entire request"**. Branches can alternate; duplicate entries also count against occurrences. If the business rule requires "only one contact channel," keep `choice` at `maxOccurs=1`; if it requires separate lists of emails and phones, model them with dedicated container/list elements.

### 3.3. An Optional `choice`

```xml
<xs:choice xmlns:xs="http://www.w3.org/2001/XMLSchema"
           minOccurs="0">
    <xs:element name="voucherCode" type="xs:string"/>
    <xs:element name="loyaltyId" type="xs:string"/>
</xs:choice>
```

This structure allows **omitting both** or picking one element, while still forbidding `voucherCode` and `loyaltyId` from appearing together. Distinguish `minOccurs="0"` on the **choice group** from putting `minOccurs="0"` on an individual element inside the choice; the two differ in allowed states and schema clarity.

## 4. `xs:all`: Order-Independent, With Limits

When standalone fields do not need a fixed order, `xs:all` fits well:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/customers/v1"
           elementFormDefault="qualified">

    <xs:element name="UpdateContactRequest">
        <xs:complexType>
            <xs:all>
                <xs:element name="customerId" type="xs:string"/>
                <xs:element name="email" type="xs:string" minOccurs="0"/>
                <xs:element name="phone" type="xs:string" minOccurs="0"/>
            </xs:all>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Both payloads below are valid against this XSD:

```xml
<c:UpdateContactRequest xmlns:c="https://example.org/customers/v1">
    <c:customerId>C-100</c:customerId>
    <c:email>a@example.org</c:email>
    <c:phone>0900000000</c:phone>
</c:UpdateContactRequest>
```

```xml
<c:UpdateContactRequest xmlns:c="https://example.org/customers/v1">
    <c:phone>0900000000</c:phone>
    <c:customerId>C-100</c:customerId>
</c:UpdateContactRequest>
```

`customerId` is required; `email` and `phone` may be omitted. However, `email` or `phone` **cannot repeat** in this `xs:all` usage.

### 4.1. Limits of `all` in XML Schema 1.0

- An **`xs:all` group** in XSD 1.0 cannot repeat freely: the group's `maxOccurs` is `1`, `minOccurs` can only be `0` or `1`, and there are strict restrictions on placement and nesting.
- Direct child elements inside XSD 1.0 `xs:all` may only have `minOccurs=0|1` and `maxOccurs=1`. Therefore you **cannot** write a repeating list `phone maxOccurs="unbounded"` directly inside an `all` group in XSD 1.0.
- XML Schema 1.1 relaxes some constraints on `all`; before relying on that, verify whether the XSD validator and JAXB/Spring-WS toolchain on both sides support **XSD 1.1**. Common XSD 1.0 processors do not support XSD 1.1 features by default.

The snippet below is **invalid as XSD 1.0**:

```xml
<xs:all xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:element name="customerId" type="xs:string"/>
    <xs:element name="phone" type="xs:string"
                maxOccurs="unbounded"/>
</xs:all>
```

A clean alternative is an `xs:sequence` containing `customerId` followed by a `phones` complex element holding multiple `phone` elements. If you genuinely need unordered mixing of multiple repeatable field types, model it with a **repeating choice group** or appropriate list wrappers, and evaluate business rules regarding duplicates.

### 4.2. `xs:all` Does Not Automatically Enforce All Business Rules

In the `UpdateContactRequest` example, both `email` and `phone` are optional. Thus a request with only `customerId` is schema-valid, even if business rules require "updating at least one contact channel."

To express "require one of two," `xs:choice` is natural when the two fields are mutually exclusive. If you want **both allowed, but at least one required**, you must design a different content model, evaluate XSD 1.0 expressibility, or use business validation / XSD 1.1 assertions where supported. Do not expect `xs:all` to enforce combinational rules not stated in the schema.

## 5. Comparing the Three Compositors by Design Goal

| Criterion | `xs:sequence` | `xs:choice` | `xs:all` |
| --- | --- | --- | --- |
| Primary meaning | Lists particles in order | Picks one branch per group occurrence | Unordered set of fields |
| Element order | Strictly enforced by declaration | Determined by selected branch; branches can be sequences | Order of member elements is irrelevant |
| Repeating elements | Supports `maxOccurs` per particle | Choice group itself can repeat | Strictly limited in XSD 1.0 |
| Optional fields | `minOccurs=0` on element/group | `minOccurs=0` on group or appropriate branches | Member elements can have `minOccurs=0` |
| Example | `customerId, line+, note?` | `shipTo` **or** `pickupAt` | `customerId, email?, phone?` in any order |
| Use when | SOAP payloads with clear structure/workflow | Mutually exclusive data forms/actions | Independent, non-repeating standalone fields |
| Design risk | Clients swapping element order fail schema | Repeating choice may permit unintended combinations | Unsuitable for repeating lists; easy to miss combination rules |

No compositor is "always better" than the others. A good contract expresses the **exact business structure** and remains well supported by the relevant toolchains.

## 6. Combining and Nesting Groups for Real-World Scenarios

### 6.1. Sequence Containing Choice: Common Head, Branching Middle, Common Tail

The `CreateOrderRequest` example in Section 2 uses:

```text
sequence(
  customerId,
  line+,
  choice(shipTo, pickupAt),
  note?
)
```

`shipTo` or `pickupAt` always sits **after all `line` elements and before `note`**. Overall ordering comes from `sequence`; delivery mode selection comes from `choice`.

### 6.2. Choice Containing Sequence: Each Branch Has Its Own Fields

A payment request choosing between card and bank transfer:

```xml
<xs:choice xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:sequence>
        <xs:element name="bankId" type="xs:string"/>
        <xs:element name="transferRef" type="xs:string"/>
    </xs:sequence>
    <xs:sequence>
        <xs:element name="cardToken" type="xs:string"/>
        <xs:element name="cardHolder" type="xs:string"/>
    </xs:sequence>
</xs:choice>
```

The bank branch requires `bankId` then `transferRef`. The card branch requires `cardToken` then `cardHolder`. You cannot mix `bankId` with `cardHolder`, nor reorder fields within a branch.

### 6.3. Choosing Between Two Near-Equivalent Schemas

Approach 1:

```text
sequence(header, choice(cardToken, bankReference), total)
```

Approach 2:

```text
choice(
  sequence(header, cardToken, total),
  sequence(header, bankReference, total)
)
```

In terms of simple element names, both accept the same element sequences. However, Approach 2 **duplicates definitions** of `header` and `total`, complicates constraints, branch-determination rules, and maintenance as types evolve. Prefer factoring out common structure when business structure is genuinely shared; deeper nesting does not automatically make a contract "stricter."

## 7. Ambiguous Schema Errors: Unique Particle Attribution (UPA)

XML Schema requires a validator to determine deterministically which particle an input element belongs to without looking ahead at future elements. This constraint is known as **Unique Particle Attribution (UPA)**.

The XSD 1.0 snippet below creates ambiguity when a `code` tag arrives:

```xml
<xs:complexType xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:sequence>
        <xs:element name="code" type="xs:string" minOccurs="0"/>
        <xs:element name="code" type="xs:string"/>
    </xs:sequence>
</xs:complexType>
```

Seeing `<code>A</code>`, the validator cannot tell without lookahead whether it matches the first optional particle or the second required particle. This is a **UPA violation** in XSD 1.0; the bug is in the **schema design**, not in a particular request.

If the goal is simply allowing one or two codes of the same kind, design it more simply:

```xml
<xs:element xmlns:xs="http://www.w3.org/2001/XMLSchema"
            name="code" type="xs:string"
            minOccurs="1" maxOccurs="2"/>
```

If the two codes play different roles, give them distinct element names, such as `primaryCode` and `secondaryCode`. When an XSD uses `choice`, `xs:any` wildcards, or overlapping groups, verify determinism when compiling the schema rather than just testing a couple of happy-path payloads.

## 8. QNames, Namespaces, and Text Between Elements

### 8.1. A True QName Consists of Namespace URI and Local Name

With `elementFormDefault="qualified"`, these two forms differ:

```xml
<!-- Correct target namespace -->
<o:customerId xmlns:o="https://example.org/orders/v1">C-100</o:customerId>

<!-- No namespace: not equivalent to the element above -->
<customerId>C-100</customerId>
```

Prefix `o` is just an alias for the namespace URI. Changing the prefix to `ord` while keeping the same URI still denotes the same expanded name. In contract design, avoid validating names via raw prefix strings.

### 8.2. Element-Only Content vs. Mixed Content

In the example XSD, `CreateOrderRequest` is an *element-only* complex type. Text such as `Hello` between two elements does not belong to the content model; adding `mixed="true"` merely to silence an error changes the contract.

Indentation whitespace in element-only content can often be recognized by a schema-aware processor as ignorable/insignificant formatting whitespace. Still, do not assume every parser strips or preserves it identically. With `mixed="true"`, text between elements **is content**, and the relative order of text nodes and element nodes must be preserved.

### 8.3. Structural Constraints Are Not Business Constraints

`xs:sequence` lets you define `quantity` as `xs:positiveInteger`, but cannot verify current warehouse inventory. `xs:choice` guarantees one structural branch is chosen, but cannot verify that a store ID exists. Distinguish:

1. Well-formed XML.
2. Schema-valid XML.
3. Business-valid data.
4. Messages authenticated and integrity-protected via XML Signature/WS-Security when security is required.

These validation layers complement one another; they do not replace one another.

## 9. From XSD to JAXB and Spring Web Services

### 9.1. Ordering in JAXB

In a contract-first workflow, JAXB/XJC tools generate Java classes from XSD. An abridged `CreateOrderRequest` might carry annotations such as:

```java
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "", propOrder = {
    "customerId",
    "line",
    "shipTo",
    "pickupAt",
    "note"
})
@XmlRootElement(name = "CreateOrderRequest",
                namespace = "https://example.org/orders/v1")
public class CreateOrderRequest {
    @XmlElement(required = true)
    protected String customerId;

    @XmlElement(required = true)
    protected List<OrderLineType> line;

    protected String shipTo;
    protected String pickupAt;
    protected String note;
    // Actual getters/setters and annotations depend on the code generator.
}
```

This example **illustrates structure**, not mandatory XJC output. Depending on JAXB bindings and tool version, a `choice` branch may be represented as separate fields or another construct; do not infer from this snippet that `shipTo` and `pickupAt` are mutually excluded at the Java level.

Key rules:

- `@XmlType(propOrder=...)` usually reflects declared XSD order; manually reordering fields/collections in generated code can cause marshaled XML to violate the contract.
- `maxOccurs="unbounded"` typically maps to `List<T>`, preserving element order.
- `minOccurs="0"` does not equal `nillable="true"`. An absent element, an empty string, and an element with `xsi:nil="true"` are distinct cases if the schema/application distinguishes them.
- Regenerate code from the authoritative XSD when the contract changes; never hand-edit generated files and leave the schema stale.

For Jakarta XML Binding, annotations live in `jakarta.xml.bind.annotation`; older Spring/Java projects may use `javax.xml.bind.annotation`. Keep framework and JAXB versions consistent.

### 9.2. SOAP Body Carrying an XSD-Defined Element

In the common **document/literal** WSDL style, a SOAP 1.1 request can carry a payload like:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:o="https://example.org/orders/v1">
    <soap:Header/>
    <soap:Body>
        <o:CreateOrderRequest>
            <o:customerId>C-100</o:customerId>
            <o:line>
                <o:sku>BOOK-01</o:sku>
                <o:quantity>2</o:quantity>
            </o:line>
            <o:pickupAt>STORE-01</o:pickupAt>
        </o:CreateOrderRequest>
    </soap:Body>
</soap:Envelope>
```

A Spring-WS endpoint can route on the payload root element:

```java
@Endpoint
public class OrderEndpoint {
    private static final String NS = "https://example.org/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderResponse create(
            @RequestPayload CreateOrderRequest request) {
        CreateOrderResponse response = new CreateOrderResponse();
        response.setOrderId("ORD-1001");
        response.setStatus("ACCEPTED");
        return response;
    }
}
```

The request/response classes here are illustrative and must be generated from XSD with an appropriate JAXB marshaler/unmarshaler configured. `@PayloadRoot` matches the payload root QName; it is **not responsible for validating full child element ordering**.

### 9.3. XSD Validation at the Service Boundary

A Spring-WS configuration can create a schema-validating interceptor:

```java
@Bean
public PayloadValidatingInterceptor validatingInterceptor(XsdSchema schema) {
    PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();
    interceptor.setXsdSchema(schema);
    interceptor.setValidateRequest(true);
    interceptor.setValidateResponse(true);
    return interceptor;
}
```

Beyond this bean, register the interceptor into Spring-WS's chain (e.g., via `WsConfigurer#addInterceptors`) and provide an `XsdSchema` loaded from the corresponding XSD file. The snippet omits imports and full application configuration.

If a request sends `note` before the `shipTo/pickupAt` branch, the validator reports an error along the lines of "unexpected element found, expecting element ...". The exact SOAP Fault returned depends on interceptor and exception resolver configuration. Do not couple tests to one hardcoded error string across Spring-WS versions or validators.

**Note:** JAXB unmarshaling can accept well-formed XML even when structure violates XSD, depending on configuration. To enforce contract compliance, validate against the **exact XSD**. XSD validation also does not validate SOAP Headers, certificates, or WS-Security signatures.

## 10. How Do Sequence/Choice/All Changes Affect Compatibility?

In contract-first SOAP, the XSD is normally published by the provider to clients. Structural changes alter the wire data contract.

| XSD Change | Risks to Check |
| --- | --- |
| Reordering `customerId` and `line` in `sequence` | Existing requests in production become invalid |
| Adding a required field to `sequence` | Older clients omit the field and get rejected by the new schema |
| Adding an optional field at the end of `sequence` | Old XML usually passes the new schema; new XML with the extra field may be rejected by old clients/schemas |
| Changing `maxOccurs=1` to `unbounded` | New schema accepts multiple elements; old client code may handle only one |
| Changing `choice` to `sequence` | Shifts from "one branch" to "ordered elements," changing requiredness and structure |
| Changing `sequence` to `all` | XSD 1.0 restricts repetition; differently ordered XML becomes valid, but old generated clients may not handle it properly |
| Adding a new branch to `choice` | Older clients may not recognize the type/content of the new branch |
| Changing `targetNamespace` | Alters QNames, affecting JAXB mappings and `@PayloadRoot` routing |

**Compatibility is not merely "new schema accepts old XML."** Test both directions: old clients sending requests to the new server, and old clients receiving responses produced by the new server. For contracts with WS-Security, any transformation on signed XML must preserve signed scope and verification rules.

When a change risks breaking integrations, publish a versioned XSD/WSDL, run cross-version contract tests, and consider running the old endpoint alongside the new one during migration.

## 11. Testing Ordering and Choice Groups

Do not test only the "happy path" payload. A test matrix suited to `CreateOrderRequest` from Section 2:

| Test Case | Expected by XSD |
| --- | --- |
| `customerId → line → shipTo` | Valid |
| `customerId → line → pickupAt → note` | Valid |
| Multiple consecutive `line` elements, each `sku → quantity` | Valid |
| `line` appears before `customerId` | Invalid |
| Missing `line` | Invalid |
| `quantity` appears before `sku` inside `line` | Invalid |
| Both `shipTo` and `pickupAt` present | Invalid |
| Neither `shipTo` nor `pickupAt` present | Invalid |
| `note` before `shipTo` | Invalid |
| `note` absent | Valid |
| `quantity=0` | Invalid due to `xs:positiveInteger` |
| `customerId` missing target namespace | Invalid under `elementFormDefault="qualified"` |

For `UpdateContactRequest` using `xs:all` in Section 4, also test fields appearing in different orders and a repeated `email`; reordered fields are valid, while a repeated `email` is invalid under the illustrative XSD.

Test across layers in Spring-WS:

1. **Compile and validate the XSD:** verify the schema itself is valid, free of UPA errors, and accepts/rejects sample XMLs as expected.
2. **JAXB round-trip:** marshal then unmarshal repeating fields and choice branches, asserting structure and values.
3. **Endpoint tests:** use `MockWebServiceClient` to send valid and invalid payloads; verify responses or SOAP Faults.
4. **Client tests:** use `MockWebServiceServer` to inspect the actual XML emitted by `WebServiceTemplate`, not just Java objects.
5. **Cross-version contract tests:** test both old and new XSD/WSDL in both communication directions.
6. **Security tests if WS-Security is used:** verify signatures/certificates and ensure serialization/transforms do not alter signed content unexpectedly.

To validate XML in plain Java, `javax.xml.validation.SchemaFactory` and `Validator` can run XSD validation; when loading schemas or XML from untrusted sources, restrict entity resolution and external resource access according to your XML security policy.

## 12. Self-Check Exercises

**Question 1.** An XSD declares:

```xml
<xs:sequence xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:element name="id" type="xs:string"/>
    <xs:element name="item" type="xs:string"
                minOccurs="1" maxOccurs="unbounded"/>
    <xs:element name="note" type="xs:string" minOccurs="0"/>
</xs:sequence>
```

Is the sequence `id, item, note, item` valid?

**Answer:** No. All `item` elements must appear contiguously after `id` and before `note`. `maxOccurs="unbounded"` allows repetition at the declared position, not reappearing after `note`.

**Question 2.** `<xs:choice maxOccurs="unbounded">` contains two elements `email` and `phone`. Can an XML instance send `email, phone, email`?

**Answer:** Yes, unless additional constraints forbid it. Each iteration of the choice group selects one branch, and the group allows multiple iterations.

**Question 3.** Under XSD 1.0, can `xs:all` contain `phone maxOccurs="unbounded"`?

**Answer:** No. In XSD 1.0, each direct element inside `all` is limited to `maxOccurs=1`; design a list wrapper or another group instead.

**Question 4.** Both `<A/><B/>` and `<B/><A/>` are accepted by an XSD. Must the schema be using `xs:all`?

**Answer:** No. A repeating `xs:choice`, alternative `xs:sequence` branches, or other models can also accept both orders; inspect the schema itself.

**Question 5.** A service parses incoming XML without syntax errors, yet the interceptor returns a SOAP Fault when `pickupAt` precedes `line`. Why?

**Answer:** The XML is well-formed, but violates `xs:sequence` in the XSD. The interceptor validates payload structure, whereas the XML parser checks XML syntax only.

**Question 6.** A new contract adds `couponCode minOccurs="0"` at the end of a request. Are old clients guaranteed to accept all responses from the new server?

**Answer:** No. Adding an optional request field may keep old requests valid against the new schema, but it does not guarantee old client schemas/JAXB classes accept new response fields, and other changes must also be evaluated.

## Key Takeaways

- **`xs:sequence` governs order.** Repetition on an element does not allow it to appear outside its declared slot.
- **`xs:choice` selects a branch.** Repeating the choice group itself allows multiple branches across iterations.
- **`xs:all` removes ordering constraints for member fields**, but in XSD 1.0 does not support repeating those fields as a list.
- **Nest groups to match business rules:** shared ordered structure uses `sequence`; mutually exclusive options use `choice`; independent unrepeatable fields can use `all`.
- **Designing XSD is designing the contract.** Schema validation, JAXB, endpoints/clients, SOAP Faults, version compatibility, and WS-Security should each be verified independently against the real system.
