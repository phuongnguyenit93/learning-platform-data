# simpleType, complexType, and Data Structure Attributes

## 1. Why Design XSD Data Types Before Writing the SOAP Endpoint?

In **Spring Web Services (Spring-WS)**, **contract-first** service design starts by precisely defining the XML messages allowed to be exchanged. **XML Schema Definition (XSD)** is the language that describes the structure and constraints of those messages. WSDL references those XSD elements to describe operations, bindings, and endpoints; JAXB maps XML elements/types to Java; Spring-WS receives requests, processes them, and returns responses based on the agreed contract.

The two foundational XSD data type categories are:

- **`xs:simpleType`**: describes a **single value** such as a string, order ID, status enum, date, or monetary amount; can be constrained via *facets* such as `pattern`, `enumeration`, and `minInclusive`.
- **`xs:complexType`**: describes a **structure** containing child elements, XML attributes, or both. As a special case, a `complexType` can carry text content plus attributes via `simpleContent`.

Choosing data types and attributes directly affects **valid XML**, generated JAXB classes, schema validation, compatibility across SOAP clients, and how the contract evolves over time.

The running example in this lesson is a **`GetOrder`** SOAP service returning order details. The contract defines an order ID `ORD-000123`, status `CONFIRMED`, total amount, line items, and source system metadata. The illustrative namespace `https://example.org/orders/v1` is merely an XML identifier, not necessarily a reachable HTTP URL.

### Lesson Goals

By the end of this lesson, you should be able to:

1. Distinguish `simpleType`, `complexType`, **element**, and **attribute**.
2. Design data constraints using built-in types, `restriction`, and appropriate facets.
3. Combine `xs:sequence`, `xs:choice`, `xs:all`, `simpleContent`, `complexContent`, and attributes.
4. Clearly specify required, optional, empty, `nil`, default values, and namespaces.
5. Predict impacts on JAXB, Spring-WS validation, and client compatibility.
6. Write a suite of valid and invalid XML instances to verify the contract before building the endpoint.

## 2. Reading the Structure of an XSD File

An XSD typically starts with namespace declarations and global definitions:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.org/orders/v1"
           targetNamespace="https://example.org/orders/v1"
           elementFormDefault="qualified"
           attributeFormDefault="unqualified">

  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:string">
      <xs:pattern value="ORD-[0-9]{6}"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="tns:OrderIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Components to understand:

| Component | Role | In This Example |
|---|---|---|
| `xmlns:xs` | Namespace of the **XSD language** | Tags `xs:schema`, `xs:element`, `xs:restriction` |
| `targetNamespace` | Namespace of **global declarations** defined by this schema | `https://example.org/orders/v1` |
| `xmlns:tns` | Prefix to reference types/elements in the target namespace | `type="tns:OrderIdType"` |
| `elementFormDefault="qualified"` | **Local** elements in XML instances must belong to the target namespace unless overridden | `ord:orderId` |
| `attributeFormDefault="unqualified"` | **Local** attributes belong to no target namespace by default unless overridden | `currency="VND"`, not `ord:currency` |
| `xs:simpleType` | Declares a single-value type | `OrderIdType` |
| `xs:complexType` | Declares a composite structure | Inline type of `GetOrderRequest` |
| `xs:element` | Declares an element with a QName and type | `GetOrderRequest`, `orderId` |

**Common pitfall:** An element's QName is determined by the **namespace URI + local name** pair, not the prefix spelling. `ord:orderId` and `o:orderId` are the same element if both prefixes point to the target namespace; an `<orderId>` with no default namespace can be an entirely different element.

### Named Types vs. Inline Types

- **Named types** (`<xs:simpleType name="OrderIdType">...` or `<xs:complexType name="OrderType">...`) can be referenced by multiple elements via `type="tns:..."`, aiding reuse.
- **Anonymous (inline) types** are declared inside an `xs:element` when only that element uses them. Inline types reduce global type clutter, but cannot be reused and may make generated JAXB code depend more tightly on the enclosing element.

In long-lived contracts, name types that carry **stable business semantics** and are shared across requests/responses. There is no need to make every tiny type global if doing so makes the XSD harder to read.

## 3. `simpleType`: Modeling Constrained Values

### 3.1. Built-In Simple Types

XSD provides many standard simple types. Common ones in SOAP design:

| Type | Sample Value | Notes |
|---|---|---|
| `xs:string` | `ORD-000123` | Allows empty strings; enforces no length/format constraints by itself |
| `xs:token` | `CONFIRMED` | Normalizes whitespace via `collapse`; may still need `enumeration` |
| `xs:boolean` | `true` or `1` | Valid lexical representations include `true/false/1/0` |
| `xs:int`, `xs:long` | `42` | Bounded numeric ranges matching bit width |
| `xs:integer` | `1000000000000000000` | Arbitrary precision, not limited to 32/64-bit like `int/long` |
| `xs:positiveInteger` | `3` | Strictly greater than 0, suitable for positive quantities |
| `xs:decimal` | `249000.00` | Exact decimal numbers, usually mapped to `BigDecimal` |
| `xs:date` | `2026-11-27` | Date value; timezone may be included or omitted per contract |
| `xs:dateTime` | `2026-11-27T09:00:00Z` | Agree on a timezone convention for integration |
| `xs:base64Binary` | `SGVsbG8=` | Used when binary data must live inside XML; consider MTOM for large payloads |

A **built-in type** alone rarely expresses business commitments. For instance, `xs:string` accepts an empty order ID or any arbitrary characters; `xs:decimal` does not forbid negative values; `xs:token` does not mean "only published statuses."

### 3.2. Using `restriction` and Facets to Narrow the Value Domain

A `simpleType` can derive from a base type via `restriction`:

```xml
<xs:simpleType name="OrderIdType">
  <xs:restriction base="xs:string">
    <xs:pattern value="ORD-[0-9]{6}"/>
  </xs:restriction>
</xs:simpleType>
```

This type accepts `ORD-000123` and rejects `ORD-123` or `INV-000123`. **XML Schema regex** has its own semantics and is not identical to Java regex. XSD patterns are anchored to match the entire value; do not mechanically add `^...$` as in some other regex libraries.

Common facets:

| Facet | Typical Target | Example / Meaning |
|---|---|---|
| `enumeration` | Status codes, business categories | Allows only `NEW`, `CONFIRMED`, `CANCELLED` |
| `pattern` | Order IDs, branch codes, formatted strings | `ORD-[0-9]{6}` |
| `length` | Strings or list collections with exact unit count | Exact length of 8 |
| `minLength` / `maxLength` | Strings, lists | Between 1 and 100 characters/items depending on type |
| `minInclusive` / `maxInclusive` | Numbers, dates, ordered types | `amount >= 0` |
| `minExclusive` / `maxExclusive` | Exclusive bounds | Value must be strictly greater than 0 |
| `totalDigits` | `decimal` | Limits total digits in the numeric value |
| `fractionDigits` | `decimal` | Limits maximum fractional digits |
| `whiteSpace` | Appropriate string types | `preserve`, `replace`, `collapse` |

Not every facet applies to every simple type. For instance, `fractionDigits` applies to appropriate decimal types, not `xs:dateTime`. Also separate **schema constraints** from data-dependent business rules: XSD can guarantee an amount is non-negative, while whether a customer is eligible to purchase requires business logic.

### 3.3. Status Enumerations

```xml
<xs:simpleType name="OrderStatusType">
  <xs:restriction base="xs:token">
    <xs:enumeration value="NEW"/>
    <xs:enumeration value="CONFIRMED"/>
    <xs:enumeration value="CANCELLED"/>
  </xs:restriction>
</xs:simpleType>
```

Enumeration values are case-sensitive. JAXB generators can generate a Java `enum` for this type; adding a new enum value to the XSD may look backward-compatible, yet can prevent **older clients with statically generated enums** from unmarshaling the response. Therefore, test external clients before publishing new statuses.

### 3.4. Constraining Currency Amounts and Quantities

```xml
<xs:simpleType name="MoneyAmountType">
  <xs:restriction base="xs:decimal">
    <xs:totalDigits value="12"/>
    <xs:fractionDigits value="2"/>
    <xs:minInclusive value="0"/>
  </xs:restriction>
</xs:simpleType>

<xs:simpleType name="QuantityType">
  <xs:restriction base="xs:positiveInteger">
    <xs:maxInclusive value="1000000"/>
  </xs:restriction>
</xs:simpleType>
```

`totalDigits` and `fractionDigits` constrain the **decimal value**, not simply the raw XML character count. Different lexical forms can represent the same numeric value. If currencies have varying decimal scales, design per-currency rules or additional business validation; `fractionDigits="2"` alone cannot capture every currency rule.

### 3.5. `list` and `union`: Usable, With Care

Besides `restriction`, XSD offers:

```xml
<xs:simpleType name="TagListType">
  <xs:list itemType="xs:token"/>
</xs:simpleType>

<xs:simpleType name="ExternalCodeType">
  <xs:union memberTypes="xs:integer xs:token"/>
</xs:simpleType>
```

- `xs:list` describes **a single whitespace-separated list value** in XML, not multiple XML elements. Example: `<tags>vip priority urgent</tags>`.
- `xs:union` allows a value matching **one of the member types**; it can complicate interpretation and JAXB mapping.

In multi-platform SOAP contracts, when you need a list of structured items, it is usually clearer to use `xs:element maxOccurs="unbounded"` inside a `complexType`. Avoid using `union` merely to dodge designing a consistent business data type.

## 4. `complexType`: Defining Multi-Part Data Structures

### 4.1. Child Elements with `xs:sequence`

The most common complex type contains child elements in a defined order:

```xml
<xs:complexType name="OrderHeaderType">
  <xs:sequence>
    <xs:element name="orderId" type="tns:OrderIdType"/>
    <xs:element name="status" type="tns:OrderStatusType"/>
  </xs:sequence>
</xs:complexType>
```

In an XML instance, `orderId` must precede `status`. Reversing them makes the document **invalid against the XSD** even if both fields are present. JAXB and many SOAP toolkits serialize in declared sequence order; designers must not reorder elements arbitrarily just because Java fields have no runtime order requirement.

### 4.2. Comparing `sequence`, `choice`, and `all`

| Compositor | Semantics | Appropriate Scenario |
|---|---|---|
| `xs:sequence` | Child elements appear in **exact order** and allowed counts | Structured request/response payloads |
| `xs:choice` | Selects one of the branches, per the choice's occurrence count | Either `bankAccount` or `cardToken` |
| `xs:all` | Child elements appear in **any order**, with stricter occurrence limits | Simple unordered group of fields |

"One of two" example:

```xml
<xs:complexType name="PaymentReferenceType">
  <xs:choice>
    <xs:element name="bankTransferId" type="xs:token"/>
    <xs:element name="cardAuthorizationId" type="xs:token"/>
  </xs:choice>
</xs:complexType>
```

Both elements cannot appear together in a valid instance with the default choice shown here. In **XSD 1.0**, `xs:all` has significant restrictions: elements inside it may appear only 0 or 1 times and the group itself has restricted occurrences. You cannot treat `all` as an unordered version of `sequence` for repeating lists. Also do not assume XSD 1.1 relaxations are supported by your SOAP toolchain/JAXB.

### 4.3. `minOccurs` and `maxOccurs` Control Elements/Particles Only

```xml
<xs:element name="note" type="xs:string" minOccurs="0"/>
<xs:element name="item" type="tns:LineItemType"
            minOccurs="1" maxOccurs="unbounded"/>
```

In this example:

- `note` may **be omitted**; it does not mean that when present it is automatically `nil`.
- `item` must appear at least once **when its enclosing group is present and structured as shown**; it may repeat any number of times.
- When omitted, the standard default for an element particle is `minOccurs="1"` and `maxOccurs="1"`.

Do not attach `minOccurs` to `xs:attribute`: attributes have their own mechanism, `use="optional|required|prohibited"`.

### 4.4. `nillable` Is Not Synonymous with "Optional"

```xml
<xs:element name="note" type="xs:string"
            minOccurs="0" nillable="true"/>
```

With this declaration, three distinct XML forms are valid:

```xml
<!-- 1. Element note is absent -->
<!-- 2. note is present with empty value -->
<ord:note xmlns:ord="https://example.org/orders/v1"/>
<!-- 3. note is present as nil -->
<ord:note xmlns:ord="https://example.org/orders/v1"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:nil="true"/>
```

"Absent," "present but empty," and "present with `xsi:nil="true"`" are three distinct XML states, even if Java applications map some of them to `null`. Contract design must state the **business meaning** of each state: omitted because not applicable, empty string, or explicitly signaling a null value.

## 5. XML Attributes: `xs:attribute` and Choosing Between Attributes and Elements

### 5.1. How Do Attributes Differ from Elements?

Consider two ways of modeling the same information:

```xml
<!-- Approach 1: currency in an XML attribute -->
<ord:total currency="VND"
           xmlns:ord="https://example.org/orders/v1">249000.00</ord:total>

<!-- Approach 2: currency in an XML element -->
<ord:total xmlns:ord="https://example.org/orders/v1">
  <ord:amount>249000.00</ord:amount>
  <ord:currency>VND</ord:currency>
</ord:total>
```

Both can be reasonable, but they are **not the same XSD structure**.

| Criterion | Attribute | Element |
|---|---|---|
| XML syntax | `currency="VND"` | `<ord:currency>VND</ord:currency>` |
| Value type | **Simple type** values only | Can have `simpleType` or `complexType` |
| Multiple values of same name | Cannot repeat the same attribute name on one element | Can repeat via `maxOccurs` |
| Ordering | Attribute order is **insignificant** | Can be constrained via `sequence` |
| Required/Optional | `use="required"` / `use="optional"` | `minOccurs` / `maxOccurs` |
| XML Schema instance null | Cannot use `xsi:nil` on attributes | Can use `xsi:nil` if `nillable="true"` |
| Nesting | Cannot contain child elements | Can contain child elements |

**Pragmatic design guideline:** use elements for **primary business data** (`orderId`, `customer`, item lists) and attributes when describing **short, single-valued metadata of an element** (`currency`, `unit`, `version`, `source`) when both parties agree on the representation. This is a design guideline, not a strict XSD rule.

### 5.2. Local Attribute Declarations and `use` States

```xml
<xs:complexType name="LineItemType">
  <xs:sequence>
    <xs:element name="sku" type="xs:token"/>
    <xs:element name="quantity" type="xs:positiveInteger"/>
  </xs:sequence>
  <xs:attribute name="category" type="xs:token" use="optional"/>
  <xs:attribute name="warehouse" type="xs:token" use="required"/>
</xs:complexType>
```

- `use="optional"`: the attribute may be absent; this is the default if `use` is omitted.
- `use="required"`: the XML instance must include the attribute. If missing, the schema validator rejects it.
- `use="prohibited"`: the attribute **must not appear** in this declaration/type restriction context; mainly useful when deriving types by restriction.

With `use="required"`, do not rely on `default` to substitute for omitting it in XML. The attribute must be present; if callers may omit it, declare it optional and agree on the default rule.

### 5.3. `default` and `fixed`

```xml
<xs:attribute name="source" type="xs:token"
              use="optional" default="ERP"/>
<xs:attribute name="version" type="xs:token"
              use="optional" fixed="v1"/>
```

**`default="ERP"`**: if the optional attribute is absent in a document undergoing **schema-aware validation**, the schema can supply the default value in the **post-schema-validation infoset (PSVI)**. However, do not assume every DOM parser, JAXB marshaler, or XML client automatically emits this attribute on the wire. If the source system value needs to be visible explicitly, the server should write it out during serialization or verify how the library handles defaults.

**`fixed="v1"`**: if the attribute appears, its value must equal `v1`; if omitted and optional, the schema can supply the fixed value via PSVI. `fixed` constrains the value—it does not turn an optional attribute into a required one. Avoid combining `default` and `fixed` on the same attribute declaration.

**Note:** for elements, default value mechanics differ from attributes; an element omitted due to `minOccurs="0"` does not magically appear in an XML instance merely because `default` is set. Do not build business logic on unverified XML parser "auto-insertion" behavior.

### 5.4. Attribute Namespaces and Global Declarations

When `attributeFormDefault="unqualified"`, local attributes like `currency` are written **unprefixed** in instances:

```xml
<ord:total xmlns:ord="https://example.org/orders/v1"
           currency="VND">249000.00</ord:total>
```

The fact that the element uses prefix `ord` does not pull the local attribute into the `ord` namespace; **XML default namespaces do not apply to unprefixed attributes**. For a local attribute with `form="qualified"` or a schema with `attributeFormDefault="qualified"`, instances must qualify the attribute in the target namespace, e.g., `ord:currency="VND"`.

If an attribute is declared **globally**, it belongs to the schema's target namespace. When referenced via `ref` in a complex type, the XML instance must represent the corresponding QName. This is an important distinction when reusing attributes across schemas.

### 5.5. `attributeGroup` for Shared Metadata

```xml
<xs:attributeGroup name="AuditAttributes">
  <xs:attribute name="source" type="xs:token" use="optional"/>
  <xs:attribute name="traceId" type="xs:token" use="optional"/>
</xs:attributeGroup>

<xs:complexType name="AuditRecordType">
  <xs:sequence>
    <xs:element name="message" type="xs:string"/>
  </xs:sequence>
  <xs:attributeGroup ref="tns:AuditAttributes"/>
</xs:complexType>
```

`xs:attributeGroup` lets you share a **set of attribute declarations**; it differs from `xs:group`, which reuses a **group of elements/particles**. Use `attributeGroup` when metadata genuinely shares unified semantics; do not force every data type to carry the same attribute bundle merely for convenience.

## 6. `simpleContent`: Text Plus Attributes

A `simpleType` cannot hold attributes on its own. To represent an amount such as:

```xml
<ord:total currency="VND"
           xmlns:ord="https://example.org/orders/v1">249000.00</ord:total>
```

use a **`complexType` with `simpleContent`**:

```xml
<xs:complexType name="MoneyType">
  <xs:simpleContent>
    <xs:extension base="tns:MoneyAmountType">
      <xs:attribute name="currency"
                    type="tns:CurrencyType"
                    use="required"/>
    </xs:extension>
  </xs:simpleContent>
</xs:complexType>
```

Here:

- The text value of `total` is a number conforming to `MoneyAmountType`.
- The `currency` attribute has type `CurrencyType` and is required.
- `MoneyType` is a **complexType**, despite having no child elements, because it holds text **and an attribute**.
- In JAXB, this type typically maps to a class with a Java field annotated with `@XmlValue` (the text value) and a field annotated with `@XmlAttribute` (`currency`). Exact class/field names depend on XJC and bindings.

Do not declare `<xs:element name="total" type="xs:decimal">` and try to attach attributes inside it; an element with a simple type cannot contain attribute declarations. `simpleContent` is the right tool for this pattern.

## 7. Complete XSD: GetOrderRequest and GetOrderResponse

Below is a **self-contained** schema built from the components covered so far. You can save it as `orders.xsd` in `src/main/resources/xsd`. All types, QNames, and rules are declared in a single clean contract.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="https://example.org/orders/v1"
    targetNamespace="https://example.org/orders/v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

  <!-- Constrained simple types -->
  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:string">
      <xs:pattern value="ORD-[0-9]{6}"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="OrderStatusType">
    <xs:restriction base="xs:token">
      <xs:enumeration value="NEW"/>
      <xs:enumeration value="CONFIRMED"/>
      <xs:enumeration value="CANCELLED"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="CurrencyType">
    <xs:restriction base="xs:token">
      <xs:enumeration value="VND"/>
      <xs:enumeration value="USD"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="MoneyAmountType">
    <xs:restriction base="xs:decimal">
      <xs:totalDigits value="12"/>
      <xs:fractionDigits value="2"/>
      <xs:minInclusive value="0"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="QuantityType">
    <xs:restriction base="xs:positiveInteger">
      <xs:maxInclusive value="1000000"/>
    </xs:restriction>
  </xs:simpleType>

  <!-- Text of total element + currency attribute -->
  <xs:complexType name="MoneyType">
    <xs:simpleContent>
      <xs:extension base="tns:MoneyAmountType">
        <xs:attribute name="currency"
                      type="tns:CurrencyType"
                      use="required"/>
      </xs:extension>
    </xs:simpleContent>
  </xs:complexType>

  <!-- Single line item; warehouse is required metadata -->
  <xs:complexType name="LineItemType">
    <xs:sequence>
      <xs:element name="sku" type="xs:token"/>
      <xs:element name="quantity" type="tns:QuantityType"/>
    </xs:sequence>
    <xs:attribute name="warehouse" type="xs:token"
                  use="required"/>
    <xs:attribute name="category" type="xs:token"
                  use="optional"/>
  </xs:complexType>

  <!-- Service response: element order is strictly defined -->
  <xs:complexType name="OrderDetailType">
    <xs:sequence>
      <xs:element name="orderId" type="tns:OrderIdType"/>
      <xs:element name="status" type="tns:OrderStatusType"/>
      <xs:element name="total" type="tns:MoneyType"/>
      <xs:element name="note" type="xs:string"
                  minOccurs="0" nillable="true"/>
      <xs:element name="lineItems" minOccurs="0">
        <xs:complexType>
          <xs:sequence>
            <xs:element name="item" type="tns:LineItemType"
                        minOccurs="1" maxOccurs="unbounded"/>
          </xs:sequence>
        </xs:complexType>
      </xs:element>
    </xs:sequence>
    <xs:attribute name="source" type="xs:token"
                  use="optional" default="ERP"/>
  </xs:complexType>

  <!-- Global elements for WSDL references -->
  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="tns:OrderIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetOrderResponse"
              type="tns:OrderDetailType"/>

</xs:schema>
```

Dependency diagram:

```mermaid
flowchart TD
    A["GetOrderRequest (element)"] --> B["orderId: OrderIdType (simpleType)"]
    C["GetOrderResponse (element)"] --> D["OrderDetailType (complexType)"]
    D --> B
    D --> E["status: OrderStatusType (enum)"]
    D --> F["total: MoneyType (simpleContent)"]
    F --> G["MoneyAmountType (decimal restriction)"]
    F --> H["currency: CurrencyType (required attribute)"]
    D --> I["note: optional, nillable element"]
    D --> J["lineItems/item: LineItemType (repeated)"]
    J --> K["sku + quantity (elements)"]
    J --> L["warehouse (required attribute)"]
    D --> M["source (optional attribute, default ERP)"]
```

### 7.1. Valid XML Response Against the Schema Above

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:GetOrderResponse
    xmlns:ord="https://example.org/orders/v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    source="ERP">
  <ord:orderId>ORD-000123</ord:orderId>
  <ord:status>CONFIRMED</ord:status>
  <ord:total currency="VND">249000.00</ord:total>
  <ord:note xsi:nil="true"/>
  <ord:lineItems>
    <ord:item warehouse="HCM-01" category="BOOK">
      <ord:sku>ISBN-0001</ord:sku>
      <ord:quantity>2</ord:quantity>
    </ord:item>
  </ord:lineItems>
</ord:GetOrderResponse>
```

Explanation:

1. The root element `GetOrderResponse` belongs to the business namespace.
2. The sequence `orderId → status → total → note → lineItems` matches `xs:sequence`.
3. `orderId` matches pattern `ORD-[0-9]{6}`; `status` is in the enum.
4. `total` has a non-negative decimal value and the required `currency` attribute.
5. `note` has `xsi:nil="true"` as allowed by the schema; it could also be a string or omitted entirely.
6. `item` carries the `warehouse` attribute and contains `sku` and `quantity` elements.
7. `source`, `currency`, `warehouse`, and `category` are **unprefixed** because they are locally declared with `attributeFormDefault="unqualified"`.

### 7.2. Invalid XML Examples and Their Causes

**Invalid `simpleType` value:**

```xml
<ord:orderId xmlns:ord="https://example.org/orders/v1">ORD-12</ord:orderId>
```

When placed inside `GetOrderResponse` as in the example, this violates `OrderIdType`. Note: **a detached fragment is not automatically validated as a full response**; the schema validator requires a global element or appropriate validation context.

**Missing required attribute:**

```xml
<ord:total xmlns:ord="https://example.org/orders/v1">249000.00</ord:total>
```

Inside `OrderDetailType`, omitting `currency` fails schema validation.

**Wrong element order:**

```xml
<ord:GetOrderResponse xmlns:ord="https://example.org/orders/v1">
  <ord:status>CONFIRMED</ord:status>
  <ord:orderId>ORD-000123</ord:orderId>
  <ord:total currency="VND">249000.00</ord:total>
</ord:GetOrderResponse>
```

Invalid because `status` precedes `orderId`.

**Wrong attribute namespace:**

```xml
<ord:total xmlns:ord="https://example.org/orders/v1"
           ord:currency="VND">249000.00</ord:total>
```

Here the schema requires an **unnamespaced** attribute named `currency`. `ord:currency` is a different QName and does not satisfy the required attribute.

**Confusing missing element with `nil`:**

```xml
<ord:orderId xmlns:ord="https://example.org/orders/v1"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:nil="true"/>
```

Invalid inside the response because `orderId` is not declared `nillable="true"` and is required. `minOccurs="1"` is separate from `nillable="true"`; sending `nil` requires an explicit schema allowance.

## 8. `complexType` Varieties and Type Derivation

### 8.1. Four Content Types to Distinguish

| Variety | Allowed Instance Content | Example |
|---|---|---|
| **Element-only complex content** | Child elements per content model | `OrderDetailType` containing `orderId`, `status`, `total` |
| **Simple content** | Simple-typed text + attributes | `<total currency="VND">249000.00</total>` |
| **Empty complex content** | No text or child elements; may have attributes | `<Acknowledged at="..."/>` if designed that way |
| **Mixed content** | Text interleaved with child elements, requires `mixed="true"` | Formatted prose containing inline tags |

In business SOAP services, **element-only** and **simple content** are much easier to map and test than mixed content. Use `mixed="true"` only when messages genuinely represent prose with embedded elements.

### 8.2. `complexContent` and `extension`

When a complex type needs to **extend** another complex type with additional elements or attributes:

```xml
<xs:complexType name="BaseAuditType">
  <xs:sequence>
    <xs:element name="createdAt" type="xs:dateTime"/>
  </xs:sequence>
  <xs:attribute name="source" type="xs:token" use="required"/>
</xs:complexType>

<xs:complexType name="DetailedAuditType">
  <xs:complexContent>
    <xs:extension base="tns:BaseAuditType">
      <xs:sequence>
        <xs:element name="updatedAt" type="xs:dateTime"
                    minOccurs="0"/>
      </xs:sequence>
      <xs:attribute name="reviewed" type="xs:boolean"
                    use="optional"/>
    </xs:extension>
  </xs:complexContent>
</xs:complexType>
```

Notes:

- `extension` appends content to the base structure under XSD derivation rules, which is not identical to arbitrary Java inheritance.
- Since `BaseAuditType` uses `xs:sequence`, child element ordering in the derived type follows model rules—e.g., `createdAt` before `updatedAt`.
- `restriction` on `complexContent` **narrows** a structure under strict XSD rules; it is not an arbitrary way to delete fields or redefine contract semantics.
- Complex derivation makes JAXB models and `xsi:type` behavior harder to predict. If your only goal is avoiding a few repeated lines of XSD, prefer composition with named types or `xs:group` over a deep inheritance hierarchy.

### 8.3. `simpleContent/restriction` and Its Limits

`simpleContent` can also use `restriction` to narrow simple content or attributes relative to a base type. This is an advanced technique requiring solid understanding of valid XSD derivation rules. For SOAP designers getting started, the recommended learning path is:

1. Start with `simpleType/restriction` for value constraints.
2. Use `complexType/sequence` for business objects.
3. Use `simpleContent/extension` when text needs attributes.
4. Only use `complexContent/extension` or `restriction` when inheritance truly belongs in the contract model.

Do not mirror every Java domain inheritance hierarchy into XSD inheritance: the domain model is an internal detail, whereas XSD serves exchange contract stability.

## 9. XSD and JAXB: How Are Java Data Types Generated?

In a contract-first Spring-WS project, the XSD should be the **source of truth**. JAXB/XJC generates Java classes or binding metadata from the XSD. Exact Java output depends on the XJC version, binding files, and generator options; the mappings below are **typical**.

| XSD | Typical Java/JAXB | What to Check |
|---|---|---|
| `xs:string`, `xs:token` | `String` | At which layer does whitespace normalization occur? |
| `xs:int`, `xs:long` | `int/Integer`, `long/Long` depending on optionality/nillability and config | Must absent values be distinguished from `0`? |
| `xs:decimal` | `BigDecimal` | Avoid converting to `double` when exact arithmetic is needed |
| `xs:boolean` | `boolean/Boolean` | What does null/omitted boolean mean? |
| `xs:dateTime` | `XMLGregorianCalendar` or custom adapter | Timezone conventions and conversion |
| `simpleType` enum | Java `enum` if generator supports mapping it | Will adding a new enum value break legacy clients? |
| `complexType` with sequence | JAXB class with fields/collections | `@XmlElement`, `@XmlType(propOrder=...)` |
| `xs:attribute` | Property/field annotated with `@XmlAttribute` | `required`, namespace, and default |
| `simpleContent` | Class with `@XmlValue` and `@XmlAttribute` | Both text and currency marshal properly |
| `maxOccurs="unbounded"` | `List<T>` or equivalent | Distinguish empty list from missing wrapper |
| Global element | `@XmlRootElement` or `JAXBElement<T>` via `ObjectFactory` | Correct root QName; never assume `@XmlRootElement` is always generated |

The example below shows **illustrative code**, not a file guaranteed to match XJC output field-for-field:

```java
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "MoneyType")
public class MoneyType {

    @XmlValue
    protected BigDecimal value;

    @XmlAttribute(name = "currency", required = true)
    protected CurrencyType currency;
}
```

In practice, **generate from XSD**, inspect the generated annotations, and write round-trip tests; do not hand-edit generated files just to make outgoing XML "look right." If you need to customize property names or Java types, use versioned JAXB binding customizations.

### 9.1. Spotting Schema-Related Mapping Bugs

Common issues include:

- **Wrong root QName:** package namespace or `ObjectFactory` fails to emit `GetOrderRequest`.
- **Wrong element order:** JAXB does not serialize in the expected `xs:sequence` order or a domain object was mapped incorrectly by hand.
- **Attribute turned into element:** client sends `<currency>VND</currency>` while schema defines `currency="VND"`.
- **Wrong attribute namespace:** adding a prefix to an attribute that must be unqualified.
- **Unrecognized enum value:** new contract adds an enum constant while older clients still use a generated enum from the previous version.
- **Inaccurate numeric value:** casting `BigDecimal` to `double` alters value/precision.
- **Absent vs. nil:** Java `null` is not guaranteed to serialize as `xsi:nil="true"`; it depends on JAXB annotations and schema design.

Even when JAXB successfully unmarshals an XML document, that **does not guarantee** every XSD facet was checked. In many JAXB configurations, schema validation must be enabled separately. Therefore, schema validation at the SOAP boundary remains essential.

### 9.2. `javax` vs. `jakarta` Ecosystems

Older Java/Spring versions may use `javax.xml.bind.*`; Spring Boot 3 and Spring-WS 4 use `jakarta.xml.bind.*`. When generating JAXB classes, choose a generator version matching your runtime and dependencies. Mixing the two package namespaces causes compile or runtime errors even though the XSD itself is unchanged.

## 10. Connecting XSD to WSDL and Spring-WS

### 10.1. XSD Provides Data Structures; WSDL Publishes Messages

The XSD in Section 7 has two **global elements**:

```xml
<xs:element name="GetOrderRequest">...</xs:element>
<xs:element name="GetOrderResponse" type="tns:OrderDetailType"/>
```

A document/literal WSDL 1.1 can reference them via `wsdl:message/wsdl:part@element`:

```xml
<wsdl:message name="GetOrderInput"
              xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
              xmlns:tns="https://example.org/orders/v1">
  <wsdl:part name="parameters" element="tns:GetOrderRequest"/>
</wsdl:message>

<wsdl:message name="GetOrderOutput"
              xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
              xmlns:tns="https://example.org/orders/v1">
  <wsdl:part name="parameters" element="tns:GetOrderResponse"/>
</wsdl:message>
```

This is only a WSDL fragment. A complete WSDL also requires `definitions`, `types` importing/including the XSD, `portType`, SOAP `binding`, `service`, and `port`. Choosing document/literal enables cross-platform clients to rely on **element QNames** and explicit XSD structures rather than Java classes.

### 10.2. Schema Validation in Spring-WS

Spring-WS provides `PayloadValidatingInterceptor` to validate SOAP payloads against an XSD:

```java
@Configuration
@EnableWs
public class OrdersWsConfig extends WsConfigurerAdapter {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd"));
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();
        validator.setXsdSchema(ordersSchema());
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        interceptors.add(validator);
    }
}
```

This illustrative snippet assumes the application already has `MessageDispatcherServlet`, an endpoint, Spring Web Services dependencies, and the relevant Spring imports. `@EnableWs` enables SOAP processing configuration; the schema bean is used to validate XML payloads. Loading XSDs from the classpath must properly resolve any imported/included schemas if the contract spans multiple files.

**A common misconception:** the SOAP Envelope and HTTP metadata are not defined by this business XSD. The payload validator typically checks the root element inside the **SOAP Body**. It does not automatically check action routing, TLS certificates, WS-Security, or domain authorization. Those checks still require appropriate Spring-WS/gateway mechanisms.

For JAXB-bound code, the endpoint typically accepts `@RequestPayload GetOrderRequest` and returns `@ResponsePayload GetOrderResponse` or a `JAXBElement` wrapper, depending on the types generated by XJC. Ensure that:

1. Input XML matches global element `GetOrderRequest`.
2. JAXB maps XSD types and attributes accurately.
3. The response serializes as `GetOrderResponse` with the proper QName and element order.
4. Invalid responses are caught by tests/interceptors **before bad data reaches partners**.

### 10.3. SOAP Faults on Schema Violations

Invalid requests must be rejected with an appropriate error, usually represented as a SOAP Fault per Spring-WS configuration. Distinguish between:

- **XML/XSD format errors:** missing required element, pattern mismatch, missing required attribute, wrong namespace.
- **Business errors:** syntactically valid order ID that does not exist, unauthorized access, or invalid state transition.
- **System errors:** infrastructure failure, database connectivity, internal timeout.

Never expose stack traces, internal XSD file paths, secrets, or personal data in external fault details. Contract-first design should specify **error codes, fault structures, and negative tests** so clients handle failures reliably.

## 11. Designing Sustainable Schemas: Reuse, Versioning, and Compatibility

### 11.1. When to Extract Shared Types?

Consider a **named simpleType** when an identifier, status, unit of measure, or code list appears in multiple places. Use a **named complexType** when a structure carries clear business meaning and is reused. Use **attributeGroup** for shared metadata.

Avoid:

- Creating an `AnyStringType` and applying it everywhere, losing meaningful constraints.
- Naming types after internal DTOs, table names, or entity names that partners do not understand.
- Packing every field into XML attributes to make XML "shorter"; attributes cannot represent nested structures or repeated items.
- Overusing deep inheritance just because Java domain classes inherit from one another.
- Sprinkling `xs:anyType` or `xs:any` everywhere, preventing the validator from protecting the contract.

### 11.2. Data Type Evolution and Consumer Impact

| XSD Change | Compatibility Risk |
|---|---|
| Narrow `xs:string` with a new pattern | Previously valid XML requests may be rejected |
| Increase `minLength` or decrease `maxLength` | Clients sending legacy data may fail validation |
| Add an `enumeration` value | Clients with static generated enums may fail to read new responses |
| Change `minOccurs="0"` to `1` | Older clients may omit the now-required field |
| Add an optional `xs:element` to `sequence` | May break strict parsers or older clients validating schema/order |
| Add a required attribute | Older clients omitting the attribute will fail validation |
| Add an optional attribute | Compatible in many scenarios, but must test consumer schema/JAXB |
| Convert an attribute into an element or vice versa | Changes wire format, usually breaking the contract |
| Change `elementFormDefault`/`attributeFormDefault` | Changes QNames of local declarations, potentially breaking all clients |
| Change global element / target namespace | Changes message QNames, typically a breaking change |

You cannot assume a change is **guaranteed compatible** merely because it is optional. Many clients rely on static classes generated from the old XSD or enforce strict validation. Archive XSD/WSDL artifacts per release, run tests against older clients, and for breaking changes consider a new namespace/endpoint version or running two contracts in parallel.

### 11.3. When to Extend with `xs:any` and `xs:anyAttribute`?

XSD provides wildcards for elements/attributes outside the current schema. They can be useful at **controlled extension points**, but carry risks:

- Validators may not enforce full data constraints inside open regions.
- JAXB clients may receive raw DOM nodes or dynamic wrappers.
- Unbounded namespaces and `processContents="skip"` can let unvalidated data slip through.

If you use wildcards, specify allowed namespaces, processing rules, size limits, security controls, and how legacy clients ignore extensions. For stable SOAP integrations, allow extensions only at pre-designed extension points.

## 12. Testing Schemas Before Publishing the Contract

A good test suite proves the schema **accepts valid XML** and **rejects invalid XML**. You can use CLI tools, an IDE, XMLUnit, Java's `Validator`, or your project's test framework.

### 12.1. Standalone XSD and XML Validation in Java

The example below illustrates Java-level XML validation without needing a running SOAP server. Import the corresponding JAXP classes: `javax.xml.XMLConstants`, `javax.xml.validation.SchemaFactory`, `javax.xml.validation.Schema`, `javax.xml.validation.Validator`, along with `javax.xml.transform.stream.StreamSource` and `java.io.File`:

```java
SchemaFactory factory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI);

// Restrict external resource access from schema/parser.
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = factory.newSchema(new File("orders.xsd"));
Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
validator.validate(new StreamSource(new File("response-valid.xml")));
```

If the XML violates the schema, `validate(...)` throws an exception (typically `SAXParseException`); in tests, assert the **exception type and scenario** rather than coupling to the exact wording of one parser's error message.

This example targets JAXP environments supporting the security properties above. In projects using `xs:include`/`xs:import`, to block external access while still resolving internal schemas, configure a controlled resource resolver or XML catalog. Never enable arbitrary URL schema fetching just to make an example run quickly.

### 12.2. Test Matrix Derived Directly from XSD Rules

| Test Case | Change Relative to Valid Response | Expectation |
|---|---|---|
| Happy path | `ORD-000123`, `CONFIRMED`, valid total, `warehouse` present | PASS |
| Bad pattern | `orderId=ORD-12` | FAIL `OrderIdType` |
| Bad enum | `status=RETURNED` | FAIL `OrderStatusType` |
| Negative number | `total=-1.00` | FAIL `minInclusive` |
| Too many decimal places | `total=10.123` | FAIL `fractionDigits` |
| Missing required attribute | Remove `currency` from `total` | FAIL |
| Missing warehouse | Remove `warehouse` from `item` | FAIL |
| Missing optional attribute | Remove `source` or `category` | PASS if remaining XML is valid |
| Optional element absent | Remove `note` or entire `lineItems` | PASS |
| `note` with `xsi:nil="true"` | Keep `note` and mark nil | PASS |
| `orderId` marked nil | Put `xsi:nil="true"` on `orderId` | FAIL |
| Wrong order | Place `status` before `orderId` | FAIL `sequence` |
| Wrong attribute QName | Change `currency` to `ord:currency` | FAIL |
| Wrong element QName | Drop namespace from `orderId` | FAIL |
| Empty item wrapper | Include `<lineItems/>` | FAIL because at least one `item` is required inside |
| Entire `lineItems` absent | Remove wrapper | PASS because `minOccurs="0"` |

In particular, compare **omitting the wrapper** vs. **an empty wrapper**: they are not equivalent when `lineItems` is optional yet requires at least one child `item` inside.

### 12.3. Contract Verification Criteria

The exercise should be considered complete only when:

1. The XSD compiles cleanly and all imports/includes resolve in a controlled manner.
2. Sample request and response XMLs validate against their respective global elements.
3. Negative tests exist for pattern, enum, monetary amount, required attributes, nil, and namespaces.
4. JAXB round-trip produces valid XML with the **right order and QNames**, without dropping key attributes.
5. The Spring-WS validation interceptor catches schema-invalid requests and responses.
6. The WSDL references the exact global elements and clients from other stacks can consume the messages.
7. Test execution runs in CI to catch accidental contract changes.

## 13. Common Mistakes and How to Fix Them

| Symptom | Possible Cause | Fix |
|---|---|---|
| `cvc-pattern-valid` | Value does not match `xs:pattern` | Check ID prefix/domain, length, casing, and XSD regex |
| `cvc-enumeration-valid` | Enum received an unpublished value | Align code lists; do not send arbitrary Java values |
| `cvc-complex-type...` missing child | Default `minOccurs=1`, or sequence mismatch | Verify element order and cardinality |
| `cvc-complex-type...` missing attribute | `use="required"` not satisfied | Send attribute with correct QName and type |
| Client sends `ord:currency` while server expects `currency` | Misunderstood `attributeFormDefault` | Check local/global attribute declaration and namespace |
| `<lineItems/>` fails even though `lineItems` can be omitted | Optional wrapper, required child item | Omit the whole wrapper or supply at least one item |
| JAXB creates an element instead of an attribute | Java model does not match schema binding | Regenerate JAXB from XSD, verify `@XmlAttribute` |
| Java `null` does not become `xsi:nil` | `minOccurs`/`nillable` and JAXB behavior mismatch | Clarify absent vs. nil semantics and test actual XML |
| Java parses it fine yet schema validator rejects it | JAXB unmarshaling does not enforce all facets by default | Enable standalone XSD validation or Spring-WS boundary validation |
| Switching simple to complex breaks old clients | Changed element wire format | Manage versions and run consumer contract tests |

Always inspect the **actual XML request/response** and validator error output before editing the Java model. Tweaking Java annotations to bypass a validation error can mask an underlying XSD/WSDL contract conflict.

## 14. Capstone Exercise: Designing Data Types for Contract-First SOAP

Starting from the `GetOrder` example, extend the schema with these requirements:

1. `OrderIdType` keeps the `ORD-` format followed by exactly six digits.
2. `CustomerCodeType` allows only 2–12 uppercase letters or digits; use `simpleType/restriction` and document valid characters clearly.
3. `OrderStatusType` accepts only `NEW`, `CONFIRMED`, or `CANCELLED`.
4. Each order has one `orderId`, one `status`, one `total`; `note` may be absent or nil.
5. `total` uses `simpleContent` to carry the amount and a required `currency` attribute.
6. The item list may be absent; if the wrapper is present, it must contain at least one item, each with a required `warehouse` attribute.
7. Add an optional `trackingId` as an attribute on `OrderDetailType` and explain why you chose an attribute instead of an element.
8. Generate JAXB classes from the schema, marshal/unmarshal a response, and validate the resulting XML with a validator.
9. Change `trackingId` to required, prove with a test that an older client omitting the attribute is rejected, and evaluate compatibility impact.

**Self-check questions:** Why does `<ord:total currency="VND">249000.00</ord:total>` require `complexType/simpleContent` even though its text content is just a number? Why doesn't `@XmlAttribute(required=true)` replace schema validation? Why can XML omitting `note` be valid while XML omitting `status` is not?

## 15. Design Checklist and References

Before publishing an XSD for an enterprise SOAP service:

- [ ] Every type has a clear business name and purpose; coded fields use facets rather than unconstrained `xs:string`.
- [ ] `simpleType`, `complexType`, `simpleContent`, `element`, and `attribute` are clearly distinguished.
- [ ] Ordering, cardinality, `minOccurs`, `maxOccurs`, and `nillable` are explicitly defined and tested.
- [ ] Attribute optional/required/default/fixed settings are deliberate; attributes are not confused with elements.
- [ ] Element and attribute namespaces follow consistent conventions suited for document/literal SOAP.
- [ ] XSD and WSDL versions are managed; input/output global elements match the contract.
- [ ] JAXB is generated and round-trip tested; `javax`/`jakarta` compatibility is verified.
- [ ] Spring-WS validates requests and responses against the schema; SOAP Faults do not leak sensitive details.
- [ ] Negative tests, cross-platform client tests, and breaking-change reviews are completed before release.

### Core References

- [W3C — XML Schema Part 1: Structures, Second Edition (XSD 1.0)](https://www.w3.org/TR/xmlschema-1/): element, attribute, complex type, content model, derivation, namespace, and schema validation declarations.
- [W3C — XML Schema Part 2: Datatypes, Second Edition (XSD 1.0)](https://www.w3.org/TR/xmlschema-2/): built-in simple types, `restriction`, `enumeration`, `pattern`, numeric facets, list, and union.
- [W3C — XML Schema 1.1 Part 1: Structures](https://www.w3.org/TR/xmlschema11-1/) and [Part 2: Datatypes](https://www.w3.org/TR/xmlschema11-2/): newer XSD 1.1 capabilities; use only when your toolchain and partners support them.
- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/wsdl.html): `types`, `message`, `portType`, and SOAP document/literal bindings.
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): contract-first, XSD/WSDL, JAXB mapping, and payload validation.
- [Jakarta XML Binding Specification](https://jakarta.ee/specifications/xml-binding/): rules binding XML Schema to Java models and marshaling/unmarshaling.

**Conclusion:** `simpleType` answers **"which values are valid?"**; `complexType` answers **"how are components ordered and nested?"**; `xs:attribute` answers **"which single-valued metadata is attached to an element?"**. When these three parts are designed accurately, the XSD becomes a verifiable contract that enables Spring-WS endpoints, JAXB models, and SOAP clients to integrate reliably instead of relying on guesswork from Java code.
