# Namespace, Element Order, Datatype, and Occurrence Errors

A SOAP request can be **well-formed** XML yet still violate the contract. For instance, a client might send the right `SubmitOrderRequest` element name with the wrong **namespace**, swap `currency` and `lines`, pass `quantity=0` when the XSD requires a positive integer, or send six `line` elements when the contract caps them at five. These errors have different symptoms and get caught at different points. Without distinguishing them, integration teams easily "fix" the wrong layer—endpoint mapping, JAXB, or `SOAPAction`—when the true issue lies in the XSD.

In the **SPRING_WEB_SERVICES** module, services follow a **contract-first** approach: XSD/WSDL defines messages, JAXB/OXM maps XML to Java, `@Endpoint` handles business logic, interceptors can validate payloads, SOAP clients must send matching structures, and SOAP Faults must report errors safely. This lesson in the **Data Validation** chapter focuses on the four most common categories of structural violations:

1. Wrong **Namespace/QName** on root or child elements.
2. Wrong element **order** violating `xs:sequence` or the content model.
3. **Datatype and facet** violations rejecting the lexical representation or value sent.
4. **Element occurrence** counts outside `minOccurs` and `maxOccurs`.

The goal is to read an XSD, predict valid/invalid XML, pinpoint the first failing layer, and design contract-driven tests without relying solely on one specific XML parser's error wording.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the difference between **well-formed XML**, **valid SOAP protocol**, **XSD-valid**, and **business-valid**.
- Determine the **expanded QName** `{namespaceURI}localName` of roots, children, and attributes; spot mistakes in default namespaces, URI versions, and casing.
- Deduce required element order from `xs:sequence` and contrast it with `xs:choice` and `xs:all`.
- Check `xs:positiveInteger`, `xs:decimal`, `xs:boolean`, `xs:date`, simple-type enumerations, patterns, and value facets.
- Distinguish `minOccurs`, `maxOccurs`, optional elements, repeating elements, absent elements, empty elements, and `xsi:nil`.
- Integrate XSD validation into a Spring-WS server/client or standalone tests while understanding the limits of JAXB annotations.
- Design SOAP Faults, safe logging, and positive/negative test matrices for all four error categories.
- Evaluate compatibility impacts when changing XSD contracts in enterprise integrations.

## 2. Four Check Layers: Valid Syntax Does Not Guarantee Contract Compliance

```mermaid
flowchart TD
    A["SOAP request received"] --> B{"Well-formed and namespace-well-formed XML?"}
    B -- "No" --> X["XML parser error"]
    B -- "Yes" --> C{"Correct SOAP Envelope/version?"}
    C -- "No" --> Y["SOAP protocol/binding error"]
    C -- "Yes" --> D{"Body root QName routed?"}
    D -- "No" --> Z["No matching endpoint / policy"]
    D -- "Yes" --> E{"Payload valid per XSD?"}
    E -- "No" --> F["Schema validation error"]
    E -- "Yes" --> G{"Security and business rules pass?"}
    G -- "No" --> H["Security/business error or SOAP Fault"]
    G -- "Yes" --> I["Execute business logic and build response"]
```

This is a **responsibility classification diagram**, not a guaranteed callback order for every Spring-WS configuration. Depending on the message factory, endpoint mappings, and interceptors, security verification may occur elsewhere. A request blocked at TLS/HTTP may never become a SOAP message; if the root fails to match an endpoint, endpoint-scoped interceptors may never run.

| Layer | Check Question | Example |
|---|---|---|
| XML parser | Valid open/close tags, characters, prefix declarations? | Unclosed tag or undeclared `ord` prefix. |
| SOAP protocol | Valid Envelope, Header, Body, version? | Sending SOAP 1.2 to a SOAP 1.1-only binding. |
| Endpoint mapping | Does the first `soap:Body` element QName match? | `@PayloadRoot` expects `/v1` URI, request uses `/v2`. |
| XSD validation | Do element tree and values obey the schema? | `quantity=0`; `currency` placed before `lines`. |
| Security | Are caller, signature, timestamp, permissions valid? | Missing or invalid WS-Security Signature. |
| Business logic | Does data make sense in the domain? | XSD-valid order that exceeds credit limit. |

**XSD validation does not replace security or business validation.** Conversely, successfully invoking a Java method and persisting data does not prove the request complied with the published contract.

## 3. End-to-End XSD Contract: `SubmitOrder` v1

We use the business namespace:

```text
https://example.org/contracts/orders/v1
```

The request global element is `SubmitOrderRequest`. Schema `orders-v1.xsd` demonstrates all four constraint groups; it is a **complete XSD for the payload shown**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="https://example.org/contracts/orders/v1"
    targetNamespace="https://example.org/contracts/orders/v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

    <xs:simpleType name="RequestIdType">
        <xs:restriction base="xs:token">
            <xs:pattern value="REQ-[0-9]{4}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="CustomerIdType">
        <xs:restriction base="xs:token">
            <xs:pattern value="CUS-[0-9]{4}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="SkuType">
        <xs:restriction base="xs:token">
            <xs:minLength value="1"/>
            <xs:maxLength value="24"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="CurrencyType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="VND"/>
            <xs:enumeration value="USD"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="UnitPriceType">
        <xs:restriction base="xs:decimal">
            <xs:minExclusive value="0"/>
            <xs:totalDigits value="10"/>
            <xs:fractionDigits value="2"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="OrderLineType">
        <xs:sequence>
            <xs:element name="sku" type="ord:SkuType"/>
            <xs:element name="quantity"
                        type="xs:positiveInteger"/>
            <xs:element name="unitPrice"
                        type="ord:UnitPriceType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="SubmitOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId"
                            type="ord:RequestIdType"/>
                <xs:element name="customerId"
                            type="ord:CustomerIdType"/>
                <xs:element name="lines">
                    <xs:complexType>
                        <xs:sequence>
                            <xs:element name="line"
                                type="ord:OrderLineType"
                                minOccurs="1"
                                maxOccurs="5"/>
                        </xs:sequence>
                    </xs:complexType>
                </xs:element>
                <xs:element name="currency"
                            type="ord:CurrencyType"/>
                <xs:element name="note"
                            type="xs:string"
                            minOccurs="0"
                            nillable="true"/>
            </xs:sequence>
            <xs:attribute name="channel"
                          type="xs:string"
                          use="optional"/>
        </xs:complexType>
    </xs:element>

    <xs:element name="SubmitOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId"
                            type="ord:RequestIdType"/>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="ValidationFault">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="xs:string"/>
                <xs:element name="field"
                            type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

### 3.1. Breaking Down Each Constraint

| XSD Constraint | Meaning |
|---|---|
| `targetNamespace` | Namespace of declared global elements/types. |
| `elementFormDefault="qualified"` | Local elements in the XSD must belong to the business namespace unless overridden. |
| `attributeFormDefault="unqualified"` | Local attribute `channel` has no namespace. |
| `xs:sequence` | Children must appear in exact order. |
| `RequestIdType` and `CustomerIdType` | Explicit regex patterns for identifier strings. |
| `xs:positiveInteger` | Integer strictly greater than 0. |
| `UnitPriceType` | Positive decimal with total digit and fractional digit bounds. |
| `CurrencyType` | Accepts only `VND` or `USD`. |
| `line minOccurs="1" maxOccurs="5"` | Inside `lines`, between 1 and 5 `line` elements are allowed. |
| `note minOccurs="0" nillable="true"` | May be absent, carry content, or appear with `xsi:nil="true"`. |
| `channel use="optional"` | Attribute may be present or omitted. |

In XML Schema regexes, `xs:pattern` is evaluated per XSD pattern rules (implicitly anchored across the whole value); do not blindly copy Java regex habits like inserting `^`/`$` without understanding XSD regex semantics.

**Note:** the global element `ValidationFault` only defines the detail structure if the application actively returns a Fault in that shape. It does not make Spring-WS automatically emit a SOAP Fault with this detail when the validator fails.

## 4. A Valid Baseline Request for Comparison

The XML payload below complies with `orders-v1.xsd`:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/orders/v1"
    channel="portal">
    <ord:requestId>REQ-0001</ord:requestId>
    <ord:customerId>CUS-0007</ord:customerId>
    <ord:lines>
        <ord:line>
            <ord:sku>BOOK-001</ord:sku>
            <ord:quantity>2</ord:quantity>
            <ord:unitPrice>120.50</ord:unitPrice>
        </ord:line>
        <ord:line>
            <ord:sku>PEN-002</ord:sku>
            <ord:quantity>1</ord:quantity>
            <ord:unitPrice>5.00</ord:unitPrice>
        </ord:line>
    </ord:lines>
    <ord:currency>USD</ord:currency>
    <ord:note>Deliver on weekday</ord:note>
</ord:SubmitOrderRequest>
```

When analyzing XML, look beyond local names:

- Root QName: `{https://example.org/contracts/orders/v1}SubmitOrderRequest`.
- `requestId`, `customerId`, `lines`, `line`, `sku`, `quantity`, `unitPrice`, `currency`, and `note` belong to the `/v1` namespace.
- Attribute `channel` is **unqualified (no namespace)**.
- `requestId` matches `REQ-[0-9]{4}`; `customerId` matches `CUS-[0-9]{4}`.
- Two `line` elements fall within 1–5; quantities are positive; unit prices satisfy decimal bounds.
- Order is `requestId` → `customerId` → `lines` → `currency` → `note`.

**A single valid baseline** anchors negative testing: each failure case should alter only one aspect of the valid payload so the root cause stays unambiguous.

## 5. Error Category 1 — Root and Child Namespace/QName Errors

The expanded QName of an XML element is defined by **namespace URI + local name**, not by its display prefix.

```xml
<a:SubmitOrderRequest
    xmlns:a="https://example.org/contracts/orders/v1"/>

<b:SubmitOrderRequest
    xmlns:b="https://example.org/contracts/orders/v1"/>
```

Both roots above share the **exact same QName**; they are minimal open/close element examples lacking required children and therefore **not full XSD-valid requests**.

### 5.1. Changing the Prefix While Keeping the URI: Not an Error

These three forms have identical root QNames:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/orders/v1"/>

<x:SubmitOrderRequest
    xmlns:x="https://example.org/contracts/orders/v1"/>

<SubmitOrderRequest
    xmlns="https://example.org/contracts/orders/v1"/>
```

With full payloads where children retain matching QNames, all three must be handled identically. A JAXB SOAP client might emit `ns2` instead of `ord`; never reject a message or claim a contract violation because of the prefix alone.

### 5.2. A Nearly Identical URI Is Still a Different URI

```text
https://example.org/contracts/orders/v1
https://example.org/contracts/orders/v1/
https://example.org/contracts/orders/V1
http://example.org/contracts/orders/v1
https://example.org/contracts/orders/v2
```

All five values above are **distinct** namespace URIs. XML namespaces do not normalize trailing `/`, treat `http` as `https`, or treat `V1` as `v1`. If the root sends `/v2` when Spring-WS expects `/v1`, `@PayloadRoot` for the old contract will not match.

### 5.3. Right Root, Unqualified Child

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/orders/v1">
    <requestId>REQ-0001</requestId>
    ...
</ord:SubmitOrderRequest>
```

This is an **incomplete snippet**, deliberately using ellipsis as a prose placeholder to highlight the child. `requestId` has no prefix and no default namespace in scope, so its expanded QName is `{}requestId`. Because the XSD specifies `elementFormDefault="qualified"`, the required element must be `{.../v1}requestId`.

Consequences:

1. `@PayloadRoot` can still pick the right endpoint because the **root QName is right**.
2. The XSD validator rejects it because the child QName is wrong.
3. Without validation enabled, JAXB may leave the Java field `null` or throw an unmarshalling error depending on bindings.
4. A failure occurring after mapping does not mean `@PayloadRoot` is wrong.

In real tests, edit that child inside the **complete valid payload** from section 4 rather than sending `...` or bare fragments as SOAP messages.

### 5.4. Using a Default Namespace Properly

```xml
<SubmitOrderRequest
    xmlns="https://example.org/contracts/orders/v1"
    channel="portal">
    <requestId>REQ-0001</requestId>
    <customerId>CUS-0007</customerId>
    <!-- Remaining children inherit the same default namespace -->
</SubmitOrderRequest>
```

A default namespace applies to **unprefixed elements**, so `requestId` and `customerId` belong to the business URI. It **does not apply** to unprefixed attribute `channel`, keeping `channel` compliant with `attributeFormDefault="unqualified"`.

Changing it to `ord:channel="portal"` with `xmlns:ord` pointing to the business URI turns it into a **namespaced attribute**, distinct from unqualified `channel`. Since the schema declares no attribute with that QName, validation must reject it.

### 5.5. Undeclared or Redeclared Prefix

```xml
<ord:SubmitOrderRequest>
    ...
</ord:SubmitOrderRequest>
```

Without `xmlns:ord` in scope, the XML violates Namespaces in XML and the parser rejects it before XSD validation runs.

Conversely, the same prefix can be rebound in a nested scope:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/orders/v1">
    <ord:requestId>REQ-0001</ord:requestId>
    <wrapper xmlns:ord="urn:unexpected">
        <ord:customerId>CUS-0007</ord:customerId>
    </wrapper>
</ord:SubmitOrderRequest>
```

Inside `wrapper`, `ord:customerId` no longer belongs to the business namespace. This snippet also breaks `xs:sequence` because the schema defines no `wrapper`. When diagnosing, always resolve the **active URI at the element's exact position**, not just the prefix string.

### 5.6. SOAP Envelope Namespace Differs from Body Namespace

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/orders/v1">
    <soap:Body>
        <ord:SubmitOrderRequest>
            ...
        </ord:SubmitOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Here, SOAP Envelope/Body use the SOAP 1.1 URI while the payload uses the contract URI. Placing an unprefixed payload under a SOAP default namespace without resetting the namespace causes it to belong to the **SOAP protocol namespace**; `@PayloadRoot` will fail to match.

The `...` in the Envelope snippet is a placeholder, not a validatable XML payload. The lesson here is **SOAP namespace ≠ business namespace**.

## 6. Error Category 2 — Wrong Order in `xs:sequence`

An `xs:sequence` specifies particles in strict order. In section 3's schema, the request sequence is:

```text
1. requestId   (required)
2. customerId  (required)
3. lines       (required)
4. currency    (required)
5. note        (optional; if present, must follow currency)
```

Moving `currency` before `lines` is invalid:

```xml
<!-- Abbreviated fragment: wrong order compared to XSD -->
<ord:requestId>REQ-0001</ord:requestId>
<ord:customerId>CUS-0007</ord:customerId>
<ord:currency>USD</ord:currency>
<ord:lines>
    <!-- Valid lines omitted -->
</ord:lines>
```

In a real test, take the full request from section 4 and swap the `lines` and `currency` blocks. All namespaces and values may be valid, yet the XML **violates the content model**.

### 6.1. Child Order Inside a `line`

`OrderLineType` declares:

```xml
<xs:sequence>
    <xs:element name="sku" type="ord:SkuType"/>
    <xs:element name="quantity" type="xs:positiveInteger"/>
    <xs:element name="unitPrice" type="ord:UnitPriceType"/>
</xs:sequence>
```

Hence `sku` → `quantity` → `unitPrice` is mandatory. If `unitPrice` appears before `quantity`, the validator rejects it. A Java DTO having getter `getUnitPrice()` before `getQuantity()` **cannot be used as proof** that XML elements may be reordered.

### 6.2. `xs:sequence`, `xs:choice`, and `xs:all` Differ

| Compositor | General Meaning | Validation Impact |
|---|---|---|
| `xs:sequence` | Elements must appear in declared sequence | Reordering elements violates XSD |
| `xs:choice` | Pick one valid branch per group occurrence | Appearing multiple branches together can be invalid |
| `xs:all` | Elements in the group may appear in any order | Must obey `xs:all` restrictions per XSD version; do not assume every schema uses `all` |

Another example, outside the orders schema:

```xml
<xs:choice>
    <xs:element name="email" type="xs:string"/>
    <xs:element name="phone" type="xs:string"/>
</xs:choice>
```

With default occurrence of once, XML containing both `email` and `phone` at that choice slot violates the model. Never assume that because XML is well-formed, the server may silently pick the first field and ignore the second.

### 6.3. JAXB `@XmlType(propOrder)` Reflects Order, Not Replaces XSD

XJC-generated JAXB code may contain:

```java
@XmlType(name = "OrderLineType", propOrder = {
    "sku",
    "quantity",
    "unitPrice"
})
public class OrderLineType {
    // ...
}
```

If a developer edits `propOrder` manually to `{"unitPrice","sku","quantity"}` without updating the XSD, marshalled XML can be rejected by the XSD. In **contract-first**, update the source XSD/binding customization and regenerate JAXB rather than hand-editing generated sources.

Also distinguish **element order** from **XML attribute order**: attributes are not governed by `xs:sequence`. A serializer reordering attributes inside a start tag does not alter schema validity.

## 7. Error Category 3 — Datatypes: Lexical Space vs. Value Space

A value can look "reasonable" to humans yet fail the XSD's **lexical representation**. Conversely, different representations may map to the same point in the type's value space.

Examples:

| XSD Type | Valid Examples | Invalid or Unsuitable Examples |
|---|---|---|
| `xs:positiveInteger` | `1`, `7` | `0`, `-2`, `1.5` |
| `xs:decimal` | `10`, `10.25`, `-3.5` | `1,000.00`, `NaN` |
| `xs:boolean` | `true`, `false`, `1`, `0` | `yes`, `no` |
| `xs:date` | `2026-11-27` | `27/11/2026`, nonexistent calendar date |
| `xs:dateTime` | `2026-11-27T09:30:00+07:00` | `2026/11/27 09:30` |
| `ord:CurrencyType` | `VND`, `USD` | `EUR`, `usd` |
| `ord:RequestIdType` | `REQ-0001` | `REQ-1`, `REQ-A001` |
| `ord:UnitPriceType` | `120.50`, `1` | `0`, `-10`, `1.234` |

**Distinguish three checks**:

1. **Lexical validity:** can the character string be parsed as the base type? `1,000` is outside the standard lexical format of `xs:decimal`.
2. **Facet validity:** after parsing, does the value satisfy pattern, enum, min/max, and digit facets? `0` is a valid integer lexical form yet violates `xs:positiveInteger`.
3. **Business validity:** is an XSD-valid value acceptable under domain rules? `quantity=100` is a valid positiveInteger even if inventory holds only 3 items.

Some datatypes apply whitespace normalization per XML Schema rules; `xs:token` normalizes whitespace differently from `xs:string`. When debugging patterns, pay attention to how whitespace is normalized before facet evaluation. Do not rely on arbitrary `String.trim()` calls to "patch" contract-violating input.

## 8. Datatype Facets: Restrictions Go Beyond the Base `type`

`xs:restriction`/facets refine a type further. For example:

```xml
<xs:simpleType name="UnitPriceType">
    <xs:restriction base="xs:decimal">
        <xs:minExclusive value="0"/>
        <xs:totalDigits value="10"/>
        <xs:fractionDigits value="2"/>
    </xs:restriction>
</xs:simpleType>
```

Different checks can fail independently:

| `unitPrice` Value | Conclusion |
|---|---|
| `0` | Fails `minExclusive=0` |
| `-1` | Fails positive bound |
| `12.50` | Valid against all sample facets |
| `1.234` | Fails `fractionDigits=2` |
| `12345678901` | Fails `totalDigits=10` |
| `12,50` | Invalid decimal lexical form |
| `ABC` | Cannot parse as decimal |

When an XSD uses `fractionDigits`, distinguish **numeric value** from decimal string formatting; do not write a manual regex banning "more than two characters after a dot" and claim it equals XML Schema. A compliant validator evaluates XML Schema datatype/facet semantics per the specification.

### 8.1. Enumerations and Case Sensitivity

```xml
<xs:simpleType name="CurrencyType">
    <xs:restriction base="xs:string">
        <xs:enumeration value="VND"/>
        <xs:enumeration value="USD"/>
    </xs:restriction>
</xs:simpleType>
```

`USD` is valid; `usd` is invalid. JAXB may map enumerations to Java enums, yet Java code accepting a String or enum does not replace XSD validation for partner XML. In contract-first design, altering an enum is a compatibility decision, not just editing a Java constant.

### 8.2. Patterns Do Not Replace Business Checks

`REQ-[0-9]{4}` requires the identifier string to match the declared format. It **does not** prove the request has never been submitted before, the caller is authorized to order, or `requestId` is globally unique.

Even when the schema passes, duplicate prevention requires idempotency keys and atomic writes/unique constraints in the data store if the operation has side effects.

### 8.3. Java Types Do Not Enforce Every Facet

`BigInteger.ZERO` is a valid Java value yet violates `xs:positiveInteger`. Likewise, `BigDecimal("0")` is valid in Java yet violates `UnitPriceType`. `@XmlElement(required=true)` and `@XmlSchemaType` mainly describe binding metadata; they do not guarantee every facet is enforced during marshalling/unmarshalling when XSD validation is disabled.

## 9. Error Category 4 — `minOccurs` and `maxOccurs`

An `xs:element` declaration inside a content model can bound how many times a **particle** appears:

```xml
<xs:element name="line"
            type="ord:OrderLineType"
            minOccurs="1"
            maxOccurs="5"/>
```

Inside each `lines` element in the sample, valid counts for `line` are **1, 2, 3, 4, or 5**. `0` or `6` is invalid.

| XSD | Meaning at Declaration Site |
|---|---|
| `minOccurs` omitted | Defaults to `1` |
| `maxOccurs` omitted | Defaults to `1` |
| `minOccurs="0" maxOccurs="1"` | Optional element, appearing at most once |
| `minOccurs="1" maxOccurs="5"` | At least one, at most five |
| `minOccurs="0" maxOccurs="unbounded"` | May be absent or repeated without schema cap |
| `minOccurs="2" maxOccurs="2"` | Must appear exactly twice |

`maxOccurs="unbounded"` does not mean the server should consume unbounded resources: gateways and parsers still need limits on request size, node count, and processing time.

### 9.1. Missing the Entire `lines` Element

Because `lines` in the request omits `minOccurs`, it defaults to 1. Omitting `lines` completely violates the XSD, even if the server would prefer not to process empty orders.

### 9.2. `lines` Present with Zero `line` Elements

```xml
<ord:lines xmlns:ord="https://example.org/contracts/orders/v1"/>
```

The `lines` wrapper is present yet **contains no `line` elements**; because `line` has `minOccurs=1`, it is invalid. This is a different failure from omitting `lines` altogether.

### 9.3. Six `line` Elements

Even with six individually valid `line` items inside `lines`, the XML violates `maxOccurs=5`. Valid `sku`, `quantity`, and `unitPrice` values cannot rescue an occurrence violation.

### 9.4. Repeating a Non-Repeatable Element

In the request, `currency` defaults to occurring once. Sending a second `currency` element breaks the content model even if both values are `USD`. XSD has no default "last value wins" rule.

**Location note:** occurrence bounds apply to a particle **inside a specific content model**, not globally to an "element name" in the abstract. The same element name can participate in different groups/models with different bounds in complex schemas.

## 10. Distinguishing Absent, Empty, and `xsi:nil`

This error category is easily missed when Java fields are `null`.

Sample schema:

```xml
<xs:element name="note"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
```

Because `minOccurs=0`, `note` may be **absent**. Because `nillable=true`, it may also **appear and be marked nil**. Because its type is `xs:string`, it may appear as an empty string.

Three distinct cases:

```xml
<!-- A: no note (showing only the section after currency) -->
<ord:currency>USD</ord:currency>
```

```xml
<!-- B: note present with empty string -->
<ord:note xmlns:ord="https://example.org/contracts/orders/v1"/>
```

```xml
<!-- C: note present but nil -->
<ord:note
    xmlns:ord="https://example.org/contracts/orders/v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
```

These are **fragments**, not three standalone XML documents to feed directly to a validator expecting global `SubmitOrderRequest`. Substitute them in place of `note` after `currency` in the valid payload when testing.

If `nillable="false"` or `nillable` is omitted (defaults to false), case C is invalid. If `minOccurs="1"`, case A is invalid. The two attributes govern **two independent dimensions**.

### 10.1. `xsi:nil` Is an Attribute in Another Namespace

The QName of `xsi:nil` is:

```text
{http://www.w3.org/2001/XMLSchema-instance}nil
```

It is neither a business attribute in namespace `ord` nor a `<nil>` child element. Declaring `xmlns:xsi` merely binds the prefix; **it does not automatically make an element nillable**.

### 10.2. JAXB Sometimes Needs `JAXBElement<T>`

When an XSD distinguishes "element omitted" from "element present with `xsi:nil`", XJC/JAXB may generate `JAXBElement<T>` or another wrapper depending on bindings to preserve presence semantics. Using only a `String note` field with `null` loses the distinction between those two states.

Never manually add `@XmlElement(nillable=true)` to generated JAXB classes to "fix" XML when the XSD forbids nil. The XSD is the source of the contract.

## 11. Occurrence Rules Beyond Child Elements

Besides `minOccurs`/`maxOccurs`, XSD governs attributes and content models:

- `xs:attribute use="required"` requires the attribute; `use="optional"` allows omitting it.
- An attribute with the same QName cannot appear twice on one element in well-formed XML.
- `xs:choice` can bound how many branches are selected per group occurrence.
- `xs:all` carries version-specific XSD constraints; do not swap `xs:sequence` for `xs:all` simply to let clients send arbitrary order without evaluating compatibility impact.
- `xs:any`/`xs:anyAttribute` can allow extensible content by namespace and `processContents`, but requires clear policy so unexpected payloads are not silently ignored.

If a system needs non-breaking extensibility, study **controlled extension points**. However, scattering `xs:any processContents="skip"` everywhere just to "accept any XML" undermines the contract and creates risks of processing unintended content.

## 12. How XSD Connects to WSDL, SOAP Body, and Spring-WS Endpoints

In document/literal WSDL 1.1, an operation points to an input message; the message part typically references a global element:

```xml
<wsdl:message name="SubmitOrderInput"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:ord="https://example.org/contracts/orders/v1">
    <wsdl:part name="parameters"
               element="ord:SubmitOrderRequest"/>
</wsdl:message>
```

When a client invokes the operation, the SOAP Body must contain an element with QName:

```text
{https://example.org/contracts/orders/v1}SubmitOrderRequest
```

Illustrative SOAP 1.1 request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/orders/v1">
    <soap:Header/>
    <soap:Body>
        <ord:SubmitOrderRequest channel="portal">
            <ord:requestId>REQ-0001</ord:requestId>
            <ord:customerId>CUS-0007</ord:customerId>
            <ord:lines>
                <ord:line>
                    <ord:sku>BOOK-001</ord:sku>
                    <ord:quantity>2</ord:quantity>
                    <ord:unitPrice>120.50</ord:unitPrice>
                </ord:line>
            </ord:lines>
            <ord:currency>USD</ord:currency>
        </ord:SubmitOrderRequest>
    </soap:Body>
</soap:Envelope>
```

In Spring-WS:

```java
@Endpoint
public class OrderEndpoint {
    private static final String NS =
        "https://example.org/contracts/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {
        // Execute business logic after payload passes validation layers.
        return orderService.submit(request);
    }
}
```

This Java snippet uses hypothetical application classes/imports/services. If JAXB generates `JAXBElement<T>` or the endpoint adapter expects different types, adjust the signature to match your actual bindings.

**Crucial distinction:** `@PayloadRoot` inspects the **payload root QName**—it does not enforce `xs:sequence`, datatype facets, or `minOccurs`/`maxOccurs`. A payload with the right root and `quantity=0` can still **route to the endpoint** and then be blocked by validation. Therefore, enable and verify XSD validation explicitly.

## 13. Spring-WS: Validating Request/Response with `PayloadValidatingInterceptor`

Spring-WS provides `PayloadValidatingInterceptor` to validate SOAP payloads against an XSD. Example configuration via `WsConfigurer`:

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrderValidationConfiguration implements WsConfigurer {

    private final XsdSchema schema;

    public OrderValidationConfiguration(XsdSchema schema) {
        this.schema = schema;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();

        validator.setXsdSchema(schema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);

        interceptors.add(validator);
    }
}
```

Schema bean created from the approved XSD file:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrderSchemaConfiguration {

    @Bean
    public XsdSchema orderSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders-v1.xsd")
        );
    }
}
```

These snippets show only the validation-related configuration; the server also needs `@EnableWs`, `MessageDispatcherServlet`/Boot servlet auto-configuration, endpoints, JAXB adapters, and compatible dependencies. Avoid defining a second `XsdSchema` bean of the same type without qualifiers, which would make constructor injection ambiguous.

### 13.1. Validating Responses Too to Catch Server Bugs

`setValidateResponse(true)` helps detect structurally invalid responses generated by the server. For example:

- The server returns `accepted=YES` instead of a valid `xs:boolean`.
- The response omits `requestId` or `orderId`.
- The generated JAXB model drifts from the published XSD.
- Returned elements belong to an outdated namespace version.

Response validation is valuable for contract-first testing, though it adds runtime overhead. In production, evaluate how the interceptor reports failures, logs diagnostics, and protects sensitive details; do not dump full validator diagnostics straight to clients.

### 13.2. Limitations to Understand

- This interceptor targets the **SOAP Body payload** and does not automatically validate arbitrary custom SOAP Headers, `SOAPAction`, WS-Addressing, or WS-Security.
- If a request fails endpoint mapping, endpoint-scoped interceptors may **not execute**; hence wrong root QNames can be handled differently from wrong child QNames.
- XSD validation does not check whether the buyer has permissions, account limits, or whether `requestId` was already processed.
- Having a WSDL/XSD on the classpath does not mean runtime validation is active; run negative tests to confirm.
- Spring-WS's default Fault detail will not automatically match a custom enterprise `ValidationFault`; configure and test error mapping explicitly for consistent behavior.

## 14. JAXB/OXM Can Miss Errors If Schema Validation Is Off

Spring OXM `Jaxb2Marshaller` maps XML ↔ Java, yet **not every XSD facet is enforced by default** during marshalling/unmarshalling.

Sample mapping:

```java
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "OrderLineType", propOrder = {
    "sku", "quantity", "unitPrice"
})
public class OrderLineType {
    @XmlElement(required = true)
    protected String sku;

    @XmlElement(required = true)
    @XmlSchemaType(name = "positiveInteger")
    protected java.math.BigInteger quantity;

    @XmlElement(required = true)
    protected java.math.BigDecimal unitPrice;
}
```

This class is **illustrative JAXB code**, omitting imports, package-level namespace metadata, and full `UnitPriceType` constraints. It demonstrates:

- `quantity` has Java type `BigInteger`, yet Java can still instantiate `BigInteger.ZERO`.
- `unitPrice` has Java type `BigDecimal`, yet Java can still hold negative values or exceed digit facets.
- `@XmlElement(required=true)` describes binding/schema metadata; **it does not prevent** `null` from ever being marshalled without that field.
- `@XmlType(propOrder)` controls serialization order, yet must stay synchronized with the XSD—it does not make invalid business objects valid.

Example OXM schema validation setup:

```java
@Bean
public Jaxb2Marshaller ordersMarshaller() {
    Jaxb2Marshaller m = new Jaxb2Marshaller();
    m.setContextPath("org.example.orders.contract");
    m.setSchema(
        new ClassPathResource("xsd/orders-v1.xsd")
    );
    return m;
}
```

This snippet assumes the package includes JAXB context metadata (`ObjectFactory` or `jaxb.index`) and proper Spring imports. If the schema contains `xs:import`, configure trusted paths/resolvers. Decide clearly whether to validate at OXM, the interceptor, or both; duplicate validation can add overhead or produce divergent error paths.

Never rely on JAXB unmarshalling completing without an exception to conclude XML conforms to the contract. Add a **dedicated XSD validation assertion** for mandatory checks.

## 15. SOAP Faults When Data Violates the Contract

When XSD validation fails, the server must define clear **error behavior**. A SOAP 1.1 service can return a sender-side SOAP Fault, while exact fault codes, HTTP statuses, details, and diagnostics depend on the binding, version, interceptor, exception resolver, and publication policy.

Example **contract-defined custom Fault**:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/orders/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Request violates order contract</faultstring>
            <detail>
                <ord:ValidationFault>
                    <ord:code>INVALID_ORDER_XML</ord:code>
                    <ord:field>lines/line/quantity</ord:field>
                </ord:ValidationFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

Section 3's XSD already declares global element `ValidationFault`; to advertise it as an operation error in WSDL, add matching `wsdl:message`/`wsdl:fault` and SOAP fault binding elements. **Declaring the XSD element does not make Spring-WS emit that Fault detail automatically**; implement the error mapping via an exception resolver or custom interceptor/fault handler.

### 15.1. Do Not Force Every Error into One SOAP Fault

| Error | First Layer Likely to Detect | Notes |
|---|---|---|
| Undeclared prefix, malformed XML | XML parser | Can occur before endpoints/validators |
| Wrong SOAP Envelope namespace version | SOAP message factory/protocol | Version mismatch, not an XSD field error |
| Body root namespace `v2` on `v1`-only endpoint | Endpoint mapping | Endpoint validation interceptor may not fire |
| Valid root, `quantity=0` | XSD validation | Returns validation SOAP Fault |
| Invalid WS-Security token | Security interceptor | Business logic must not execute |
| Purchase exceeds allowed limit | Business service | Business Fault/error response per contract |
| TLS handshake failure | Transport | May produce no SOAP response at all |
| Server response violates schema | Outbound validation | Server-side defect; do not blame the client |

A well-designed system classifies errors cleanly, never disguising server failures as `soap:Client`, and never exposing raw XML parser details containing internal paths, stack traces, or sensitive data.

### 15.2. Diagnostic Wording Is Not a Stable Interface

Validator messages may contain codes like `cvc-complex-type.2.4.a`, `cvc-datatype-valid.1.2.1`, or wording that varies across implementations and JDKs. These are helpful when debugging, yet business clients should never be forced to parse exact exception message strings.

Prefer **stable application error codes**, Fault detail QNames, and normalized field paths, returning only policy-approved safe information. Mapping must prevent leaking raw payloads, tokens, or filesystem paths.

## 16. Standalone XSD Testing with JAXP

To decouple schema issues from servlets, transport, and endpoints, use JAXP `SchemaFactory`/`Validator` directly.

Java 17 example using a project-managed trusted XSD:

```java
import java.io.StringReader;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public final class OrderContractValidation {

    private final Schema schema;

    public OrderContractValidation(Path xsdPath)
            throws Exception {

        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        schema = factory.newSchema(xsdPath.toFile());
    }

    public void validate(String payloadXml) throws Exception {
        Validator validator = schema.newValidator();

        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        validator.validate(
            new StreamSource(new StringReader(payloadXml))
        );
    }
}
```

When validating multiple requests concurrently, you can share the compiled `Schema`, but create a fresh `Validator` per call; `Validator` holds mutable state and is not thread-safe. If the XSD requires `xs:include`/`xs:import`, provide local resources or a trusted resolver; blocking external access without supplying companion schemas will cause schema compilation to fail.

**Security note:** this JAXP snippet is a baseline hardening step, not full coverage for every parser/transformer inside Spring-WS or JAXB. For untrusted XML, verify DTD/external-entity blocking, depth limits, size limits, entity expansion limits, attachment bounds, and network restrictions across all code paths.

### Ensuring Tests Catch the Right Failure, Not Just "Some Exception"

A strong test suite:

- Uses the **valid baseline payload** and asserts it passes.
- Creates variants with **a single isolated defect** each so the cause is clear.
- On negative cases, asserts validation fails and, where feasible, checks the failure category/path without coupling to parser prose.
- Never "fixes" a payload by stripping unknown fields and continuing the business operation.
- Never treats a sender-supplied `xsi:schemaLocation` as a trusted schema overriding the server's managed schema.

## 17. Testing Spring-WS: Positive and Negative Cases Across All Four Categories

In Spring-WS, `MockWebServiceClient` simulates a SOAP client calling the application's endpoints. It verifies the validation interceptor and Fault behavior inside a Spring application context.

Example valid request test:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;

import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

// Assumes applicationContext is initialized by Spring test.
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

StringSource payload = new StringSource("""
    <ord:SubmitOrderRequest
        xmlns:ord="https://example.org/contracts/orders/v1">
        <ord:requestId>REQ-0001</ord:requestId>
        <ord:customerId>CUS-0007</ord:customerId>
        <ord:lines>
            <ord:line>
                <ord:sku>BOOK-001</ord:sku>
                <ord:quantity>2</ord:quantity>
                <ord:unitPrice>120.50</ord:unitPrice>
            </ord:line>
        </ord:lines>
        <ord:currency>USD</ord:currency>
    </ord:SubmitOrderRequest>
    """);

client.sendRequest(withPayload(payload))
      .andExpect(noFault());
```

This is a **core test snippet**, not a complete JUnit class: you need a Spring test context, endpoint, marshaller/JAXB, business service, and imports. `noFault()` alone does not verify the response matches the contract; add matchers checking QName, response fields, and `validPayload` against the XSD.

### Recommended Test Matrix

| ID | Category | Mutation on Baseline Payload | Expected Result |
|---|---|---|---|
| P01 | All | Section 4 payload | XSD-valid; endpoint processes business logic |
| P02 | Namespace | Rename prefix `ord` to `x`, keep URI | Same QName and valid |
| P03 | Namespace | Use proper default namespace on root and children | Same QName and valid |
| P04 | Occurrence | Exactly 1 `line` | Valid |
| P05 | Occurrence | Exactly 5 `line`s | Valid |
| P06 | Optional | Omit `note` | Valid |
| P07 | Nil | `note xsi:nil="true"` | Valid because `nillable=true` |
| N01 | Namespace | Root uses `/v2` URI | Misses `v1`, or rejected by v1 schema |
| N02 | Namespace | Valid root, unqualified child `requestId` | Rejected by XSD |
| N03 | Namespace | Make `channel` attribute belong to `ord` namespace | Rejected by XSD |
| N04 | Order | Place `currency` before `lines` | Rejected by XSD |
| N05 | Order | Place `unitPrice` before `quantity` inside `line` | Rejected by XSD |
| N06 | Datatype | `quantity=0` | Rejected by XSD `positiveInteger` |
| N07 | Datatype | `unitPrice=-1` | Rejected by XSD `minExclusive` |
| N08 | Datatype | `unitPrice=1.234` | Rejected by XSD `fractionDigits` |
| N09 | Datatype | `currency=EUR` | Rejected by XSD enumeration |
| N10 | Datatype | `requestId=REQ-A001` | Rejected by XSD pattern |
| N11 | Occurrence | Omit entire `lines` | Rejected by XSD missing element |
| N12 | Occurrence | Empty `lines` with 0 `line` | Rejected by XSD `minOccurs` |
| N13 | Occurrence | 6 `line` elements | Rejected by XSD `maxOccurs` |
| N14 | Occurrence | Repeat `currency` twice | Rejected by XSD content model |
| N15 | Protocol | SOAP 1.2 Envelope to SOAP 1.1-only endpoint | Handled as SOAP version/binding error |
| N16 | Security | Valid payload with invalid signature | Rejected by security layer; business service not called |

In every test, distinguish three assertions:

1. **XSD oracle:** is the XML valid against the approved XSD?
2. **Spring-WS behavior:** what do the endpoint, interceptor, and Fault resolver actually return?
3. **Business side effects:** was the bad request blocked **before** DB writes or event emissions?

If you only check HTTP 500, you may miss an unrelated server bug. If you only check Java exceptions without inspecting the SOAP Fault on the wire, partner clients may still fail to understand the response.

## 18. XML Security, WS-Security, and Untrusted Input

An integration system must never trust a payload solely because it parses and passes XSD validation. Additional controls remain necessary:

- **Parser hardening:** block/restrict DTDs, external entities, and external resource access across the actual DOM, SAX, StAX, SAAJ, and JAXB/transformer implementations.
- **Resource limits:** cap SOAP Body/Envelope size, element count, XML depth, MTOM attachment size, and `line` counts even when XSD specifies `unbounded`.
- **Schema trust:** use application-managed XSDs; never load arbitrary schemas from `xsi:schemaLocation` or client-supplied URLs.
- **TLS/mTLS:** verify server/client certificates per policy without disabling hostname verification to "make tests pass".
- **WS-Security:** verify Timestamps, UsernameTokens, Signatures, signed parts, replay protection, and algorithm policies before trusting critical metadata.
- **Authorization:** check whether the authenticated caller is permitted to place orders for `customerId`.
- **Error minimization:** SOAP Faults must not expose raw XML, secrets, stack traces, or internal paths.
- **DoS control:** oversized or overly complex messages can exhaust resources even while partially schema-valid.

Enabling `PayloadValidatingInterceptor` **does not enable WS-Security** and does not configure TLS. An XSD-valid request must still pass security checks; a validly signed request must still obey XSD and business constraints.

## 19. XSD Changes and Compatibility

In contract-first services, modifying an XSD can impact generated JAXB clients and systems storing golden SOAP XML fixtures.

| Change | Risk |
|---|---|
| Changing `targetNamespace` from `/v1` to `/v2` | Alters root/child/type QNames; old endpoints/clients fail to match |
| Changing `xs:sequence` | Old requests/responses rejected for wrong order |
| Changing `minOccurs="0"` to `"1"` | Old clients omitting the field become invalid |
| Lowering `maxOccurs="5"` to `"3"` | Old requests with 4–5 items fail |
| Changing `xs:integer` to `xs:positiveInteger` | Previously valid 0/negative values rejected |
| Adding an enum value | Old JAXB clients with fixed enums may fail to read new values |
| Removing an enum value | Old requests/responses using that value fail |
| Changing `nillable` | Messages using `xsi:nil` change validity |
| Adding an optional element | Usually safer than adding required ones, yet still test old clients/strict validators |
| Changing QName in WSDL `wsdl:part/@element` | Changes payload contract even if operation name stays the same |

Never declare a change "backward compatible" solely because the Java build passes. Test **old client → new server**, **new server → old client**, Fault details, namespaces, and live bindings. When modifying schemas, regenerate JAXB with the stack's matching Jakarta/Javax tooling and deliberately update golden XML tests.

## 20. Diagnostic Workflow for a Rejected Request

When a partner reports "SOAP is broken", inspect layer by layer:

```mermaid
flowchart TD
    A["Partner error report"] --> B{"Reaches HTTP/TLS server?"}
    B -- "No" --> T["Check endpoint URI, TLS, auth, proxy"]
    B -- "Yes" --> C{"Valid SOAP Envelope / right version?"}
    C -- "No" --> P["Check parser, SOAP 1.1/1.2"]
    C -- "Yes" --> D{"Body root QName matches?"}
    D -- "No" --> N["Compare targetNamespace/URI/localName"]
    D -- "Yes" --> E{"XSD validation passes?"}
    E -- "No" --> F["Check child namespace, sequence, datatype, occurs"]
    E -- "Yes" --> G["Security/business logic passes?"]
    G -- "No" --> H["Check token, permissions, transaction, domain"]
    G -- "Yes" --> I["Check response XSD, Fault, and client JAXB"]
```

Follow these steps:

1. **Confirm contract version:** are client and server using the same published WSDL/XSD?
2. **Check SOAP protocol:** do Envelope namespace and Content-Type match the binding?
3. **Read the expanded QName** of the first Body element, not just the prefix string.
4. **If root matches, inspect child QNames** and default namespaces, especially on unprefixed children.
5. **Inspect the XSD content model:** do `xs:sequence` and `minOccurs`/`maxOccurs` permit the actual structure?
6. **Inspect lexical values and facets:** `quantity`, `unitPrice`, `currency`, patterns, and date/boolean formats.
7. **Inspect JAXB mapping:** package `@XmlSchema`, `@XmlRootElement`, `@XmlType(propOrder)`, `JAXBElement`/`ObjectFactory`.
8. **Inspect interceptors:** is schema validation enabled, wired in the active chain, and blocking bad requests before side effects?
9. **Inspect Faults and logs:** separate schema/business/security/transport errors without leaking sensitive data.
10. **Reproduce with one-fault-at-a-time tests** and confirm root cause rather than just repeating an exception string.

Record sanitized diagnostics in application logs:

```text
correlationId=corr-0007
soapVersion=1.1
payloadQName={https://example.org/contracts/orders/v1}SubmitOrderRequest
contractVersion=orders-v1
validationStage=xsd
errorCategory=OCCURRENCE_MAX
fieldPath=lines/line
```

This is a suggested application log format, **not default Spring-WS output**. Field paths and error codes should be normalized by the application rather than logging unbounded client-supplied text.

## 21. Practice: Identify the Primary Error Category

Assume the contract remains `orders-v1.xsd` from section 3. For each scenario below, identify whether the error is **namespace, order, datatype, or occurrence**. Fragments are evaluated in place inside section 4's complete payload; never treat a single fragment as proving a full SOAP message valid.

### Question 1. Different Prefix, Same URI

```xml
<x:SubmitOrderRequest
    xmlns:x="https://example.org/contracts/orders/v1">
    <!-- All children valid, matching URI and order -->
</x:SubmitOrderRequest>
```

### Question 2. Same Local Name, `/v2` Root Namespace

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/orders/v2">
    <!-- All children also in v2 namespace -->
</ord:SubmitOrderRequest>
```

### Question 3. Valid Root QName, Unqualified `requestId` Child

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/orders/v1">
    <requestId>REQ-0001</requestId>
    <!-- Remaining children valid per XSD v1 -->
</ord:SubmitOrderRequest>
```

### Question 4. Swapped `currency` and `lines`

```text
requestId -> customerId -> currency -> lines -> note
```

### Question 5. `quantity` Set to Zero

```xml
<ord:quantity
    xmlns:ord="https://example.org/contracts/orders/v1">0</ord:quantity>
```

### Question 6. Price Sent with Thousands Comma Separator

```xml
<ord:unitPrice
    xmlns:ord="https://example.org/contracts/orders/v1">1,200.00</ord:unitPrice>
```

### Question 7. Zero `line` Elements

```xml
<ord:lines xmlns:ord="https://example.org/contracts/orders/v1"/>
```

### Question 8. Six Line Items

```text
lines contains 6 individually valid line elements
```

### Question 9. `note` Omitted

```text
... -> currency, followed by closing SubmitOrderRequest
```

### Question 10. `note xsi:nil="true"` Sent

```xml
<ord:note
    xmlns:ord="https://example.org/contracts/orders/v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
```

### Answers and Explanations

| Question | Conclusion | Explanation |
|---|---|---|
| 1 | **Not a namespace error** | Prefix `x` differs from `ord`, yet namespace URI and local name are unchanged. Passes only if all children are genuinely valid. |
| 2 | **Namespace** | Root QName `/v2` differs from global element `/v1`. |
| 3 | **Child namespace** | `requestId` is `{}requestId`, not `{.../v1}requestId`. |
| 4 | **Order** | Violates `xs:sequence`. |
| 5 | **Datatype/facet** | `xs:positiveInteger` rejects `0`. |
| 6 | **Lexical datatype** | `xs:decimal` does not allow thousands commas. |
| 7 | **Min occurrence** | `line` has `minOccurs=1`. |
| 8 | **Max occurrence** | `line` has `maxOccurs=5`. |
| 9 | **Valid** | `note` has `minOccurs=0`, allowing omission. |
| 10 | **Valid** | `note` has `nillable=true`, allowing `xsi:nil`. |

For extra practice, write tests for `currency=EUR`, `requestId=REQ-X`, missing `customerId`, repeated `currency`, and `unitPrice=-1`. In each test, assert the exact failing layer instead of assuming every bad request enters the endpoint before returning a Fault.

## 22. Summary

The four common data error categories in contract-first SOAP can be summarized as:

- **Namespace:** compare **namespace URI + local name**, not prefixes. A valid root does not guarantee valid children or attributes.
- **Order:** `xs:sequence` enforces strict structural ordering; Java getter order cannot substitute for the contract.
- **Datatype:** check lexical form, value space, and facets such as `pattern`, `enumeration`, `minExclusive`, and `fractionDigits`; a valid Java object is not automatically XSD-valid.
- **Occurrence:** `minOccurs`/`maxOccurs` bound particle counts; absent, empty, and `xsi:nil` are three distinct states.

In **Spring Web Services**, connect XSD/WSDL with JAXB/OXM, `@PayloadRoot`, `PayloadValidatingInterceptor`, SOAP Faults, and multi-layer tests. Diagnose starting from the root QName, then inspect child namespaces, content models, datatypes, and occurrences before evaluating business rules. Combining validation with XML parser hardening, WS-Security, TLS/certificates, and interoperability testing ensures SOAP services exchange messages reliably, reject invalid data cleanly, and protect enterprise systems.
