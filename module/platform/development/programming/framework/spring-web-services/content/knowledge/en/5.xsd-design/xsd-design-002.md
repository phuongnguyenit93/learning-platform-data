# Global Elements, Named Types, and Reuse Scope

## 1. Why Must You Distinguish Global Elements from Data Types?

In **Spring Web Services (Spring-WS)**, the **contract-first** approach usually starts from an XSD: defining the XML request, XML response, and data constraints before implementing the endpoint and SOAP client. XSD lets you declare an **element** or a **data type**. They are related, but not interchangeable.

Consider an order management system: the client sends `CreateOrderRequest`, the system returns `CreateOrderResponse`; other operations may reuse customer details, order lines, or order statuses. We want to:

- Keep the **root element name** of each SOAP message clear and stable.
- Define **common structures** once and reuse them without duplicating fields.
- Control namespaces, ordering, occurrences, requiredness, and data formats.
- Ensure WSDL, generated JAXB classes, `@PayloadRoot`, and SOAP clients share the exact same contract.

Core principle:

> A **global element** defines an XML element name that can be referenced elsewhere in the schema. A **named type** defines a structure or value domain that can be applied to **multiple** elements. A named type by itself **does not** declare any root XML element.

In the `SPRING_WEB_SERVICES` module, this knowledge underpins designing XSDs/WSDLs, JAXB mapping, building endpoints and SOAP clients, diagnosing SOAP Faults from contract violations, and testing enterprise integration compatibility. Topics on interceptors, XML security, WS-Security, and certificates use SOAP messages shaped by these contracts, without changing XSD element/type declaration rules.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish global `xs:element`, local `xs:element`, named `xs:complexType`, named `xs:simpleType`, and anonymous inline types.
2. Use `type="tns:..."` to reuse a **type** and `ref="tns:..."` to reuse an **element declaration**.
3. Identify namespaces, effective scope, reuse boundaries, and `minOccurs`/`maxOccurs` rules.
4. Design XSDs for document/literal SOAP contracts and connect them to WSDL, JAXB, and `@PayloadRoot`.
5. Recognize schema changes that affect client compatibility.

## 2. Five Concepts That Should Not Be Confused

| Concept | XSD Declaration | Named for External Reference? | Primary Role |
| --- | --- | --- | --- |
| **Global element** (*global element declaration*) | `<xs:element name="CreateOrderRequest" type="tns:CreateOrderRequestType"/>` directly under `xs:schema` | Yes, via the element's QName and `ref` or WSDL `element` | Defines an XML element name exposed by the schema |
| **Local element** (*local element declaration*) | `<xs:element name="customer" type="tns:CustomerType"/>` inside a type's content model | Cannot be referenced directly as a global declaration | Defines a child element at a specific position |
| **Named complex type** (*named complex type*) | `<xs:complexType name="CustomerType">...` directly under `xs:schema` | Yes, via `type="tns:CustomerType"` or `base` | Describes child element structure, attributes, and complex content |
| **Named simple type** (*named simple type*) | `<xs:simpleType name="OrderIdType">...` directly under `xs:schema` | Yes, via `type="tns:OrderIdType"` | Restricts a value domain, such as an enumeration or pattern |
| **Anonymous inline type** (*anonymous inline type*) | `<xs:complexType>...` nested inside an `xs:element` without a `name` | Cannot be referenced elsewhere by a type QName | Describes structure dedicated to a single element declaration |

Relationship diagram:

```mermaid
flowchart TD
    E1["Global element: CreateOrderRequest"] -->|type| T1["Named complex type: CreateOrderRequestType"]
    E2["Global element: GetOrderResponse"] -->|type| T2["Named complex type: OrderType"]
    E3["Global element: OrderSnapshot"] -->|type| T2
    T1 -->|local child, type| T3["Named complex type: CustomerType"]
    T1 -->|local child, type| T4["Named complex type: OrderLineType"]
    T2 -->|local child, type| T3
    T2 -->|local child, type| T4
```

Two global elements `GetOrderResponse` and `OrderSnapshot` can use the **same** `OrderType`. Their inner contents share the same shape defined by the type, but they have **different root element QNames**, so they are not identical XML messages to WSDL or `@PayloadRoot`.

## 3. Complete XSD: A Reusable Order Contract

The example below is a **standalone XSD 1.0** demonstrating named types and global elements. Suppose it is saved as `orders-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

    <!-- 1. Named simple types: standardized order ID and status. -->
    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{6}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="CREATED"/>
            <xs:enumeration value="SHIPPED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <!-- 2. Named complex types reused across messages. -->
    <xs:complexType name="CustomerType">
        <xs:sequence>
            <xs:element name="customerId" type="xs:string"/>
            <xs:element name="displayName" type="xs:string"
                        minOccurs="0"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="OrderLineType">
        <xs:sequence>
            <xs:element name="sku" type="xs:string"/>
            <xs:element name="quantity" type="xs:positiveInteger"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="OrderType">
        <xs:sequence>
            <xs:element name="orderId" type="tns:OrderIdType"/>
            <xs:element name="customer" type="tns:CustomerType"/>
            <xs:element name="line" type="tns:OrderLineType"
                        minOccurs="1" maxOccurs="unbounded"/>
            <xs:element name="status" type="tns:OrderStatusType"/>
        </xs:sequence>
    </xs:complexType>

    <!-- 3. Named request/response types. -->
    <xs:complexType name="CreateOrderRequestType">
        <xs:sequence>
            <xs:element name="customer" type="tns:CustomerType"/>
            <xs:element name="line" type="tns:OrderLineType"
                        minOccurs="1" maxOccurs="unbounded"/>
        </xs:sequence>
        <xs:attribute name="requestId" type="xs:string"
                      use="required"/>
    </xs:complexType>

    <xs:complexType name="CreateOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId" type="tns:OrderIdType"/>
            <xs:element name="status" type="tns:OrderStatusType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="tns:OrderIdType"/>
        </xs:sequence>
    </xs:complexType>

    <!-- 4. Global elements: XML entry points for messages. -->
    <xs:element name="CreateOrderRequest"
                type="tns:CreateOrderRequestType"/>
    <xs:element name="CreateOrderResponse"
                type="tns:CreateOrderResponseType"/>
    <xs:element name="GetOrderRequest"
                type="tns:GetOrderRequestType"/>
    <xs:element name="GetOrderResponse"
                type="tns:OrderType"/>

    <!-- Another element also reusing OrderType. -->
    <xs:element name="OrderSnapshot" type="tns:OrderType"/>

</xs:schema>
```

### 3.1. Reading the Schema Header

```xml
targetNamespace="urn:example:orders:v1"
elementFormDefault="qualified"
attributeFormDefault="unqualified"
```

- `targetNamespace` identifies the namespace of **global declarations** and **named types** in this schema.
- `xmlns:tns` declares a prefix to reference that target namespace in attributes like `type="tns:OrderType"`; `tns` is just an alias.
- `elementFormDefault="qualified"` specifies that **local elements** belong to the target namespace by default. It is not what makes global elements qualified: global declarations already live in `targetNamespace`.
- `attributeFormDefault="unqualified"` specifies that **local attributes** have no namespace by default. Therefore `requestId` on the request is written **without a prefix**.

A namespace URI does not need to be reachable over HTTP. The value `urn:example:orders:v1` acts as an identifier: all systems must match the exact URI and local name.

### 3.2. Valid XML Instance for `CreateOrderRequest`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<CreateOrderRequest
    xmlns="urn:example:orders:v1"
    requestId="req-2026-001">
    <customer>
        <customerId>C-100</customerId>
        <displayName>Customer A</displayName>
    </customer>
    <line>
        <sku>SKU-001</sku>
        <quantity>2</quantity>
    </line>
    <line>
        <sku>SKU-002</sku>
        <quantity>1</quantity>
    </line>
</CreateOrderRequest>
```

Breakdown:

| XML Node | Why Is It Valid? |
| --- | --- |
| `CreateOrderRequest` | A **global** declaration `{urn:example:orders:v1}CreateOrderRequest` exists |
| `customer` | Local element in `CreateOrderRequestType`, taking content from `CustomerType` |
| `customerId` | Local element of `CustomerType`, belonging to the target namespace |
| Two `line` elements | `maxOccurs="unbounded"` on the local declaration allows multiple lines |
| `quantity` is 2 or 1 | `xs:positiveInteger` requires an integer greater than 0 |
| `requestId` attribute | Required (`use="required"`), unprefixed because local attributes are unqualified |

Unprefixed element names in this document inherit the default namespace `urn:example:orders:v1`; the `requestId` attribute name itself has no namespace.

If you rewrite all elements using a prefix `ord:` bound to the same URI, the elements still have equivalent QNames. For example:

```xml
<ord:CreateOrderRequest
    xmlns:ord="urn:example:orders:v1"
    requestId="req-2026-002">
    <ord:customer>
        <ord:customerId>C-101</ord:customerId>
    </ord:customer>
    <ord:line>
        <ord:sku>SKU-003</ord:sku>
        <ord:quantity>3</ord:quantity>
    </ord:line>
</ord:CreateOrderRequest>
```

This is also a valid request against the same XSD. `displayName` is absent because it has `minOccurs="0"`.

### 3.3. Valid XML Response and Root Name Significance

```xml
<CreateOrderResponse xmlns="urn:example:orders:v1">
    <orderId>ORD-000123</orderId>
    <status>CREATED</status>
</CreateOrderResponse>
```

This response has type `CreateOrderResponseType`. Another message, reusing `OrderType`:

```xml
<GetOrderResponse xmlns="urn:example:orders:v1">
    <orderId>ORD-000123</orderId>
    <customer>
        <customerId>C-100</customerId>
    </customer>
    <line>
        <sku>SKU-001</sku>
        <quantity>2</quantity>
    </line>
    <status>CREATED</status>
</GetOrderResponse>
```

You can change the root name to `OrderSnapshot` and the child content remains valid because these two **global element declarations** share `OrderType`. However, the root QName changed from `{urn:example:orders:v1}GetOrderResponse` to `{urn:example:orders:v1}OrderSnapshot`. In a SOAP contract, **the same data type does not mean the same message**.

## 4. Global Elements: XML Names Exposed at Schema Level

### 4.1. Declaration Rules and Identification

```xml
<xs:element name="CreateOrderRequest"
            type="tns:CreateOrderRequestType"/>
```

This declaration sits directly under `xs:schema`, making it a **global element**. It has:

- **QName** `{urn:example:orders:v1}CreateOrderRequest`.
- **Type** `{urn:example:orders:v1}CreateOrderRequestType`.
- A name usable as an **XML document root element** or referenced from a content model/WSDL.

In an XSD with `targetNamespace`, global elements belong to the target namespace. `elementFormDefault` governs how namespaces are determined for **local elements** and does not alter this rule.

Global element declarations typically act as the **public message boundaries of SOAP**: `CreateOrderRequest`, `CreateOrderResponse`, `GetOrderRequest`, `GetOrderResponse`. However, **not** every global element automatically becomes a SOAP operation. Operations and messages are actually defined by the WSDL/binding and corresponding implementation.

### 4.2. Do Not Put `minOccurs` or `maxOccurs` on Global Elements

**Invalid** example:

```xml
<!-- Wrong: global elements do not accept minOccurs/maxOccurs. -->
<xs:element name="CreateOrderRequest"
            type="tns:CreateOrderRequestType"
            minOccurs="0"/>
```

`minOccurs` and `maxOccurs` control the occurrence count of a **particle in a content model**, typically a local element or a `ref` reference inside `xs:sequence`/`xs:choice`. They are not used on global element declarations directly under `xs:schema`.

**Valid** example when allowing a child element to repeat:

```xml
<xs:complexType name="CreateOrderRequestType">
    <xs:sequence>
        <xs:element name="line" type="tns:OrderLineType"
                    minOccurs="1" maxOccurs="unbounded"/>
    </xs:sequence>
</xs:complexType>
```

This snippet extracts only part of the type to illustrate occurrence rules; it **does not replace** the full `CreateOrderRequestType` definition in Section 3.

## 5. Named Types: Reusing Structures and Data Constraints

### 5.1. Named `xs:complexType`

```xml
<xs:complexType name="CustomerType">
    <xs:sequence>
        <xs:element name="customerId" type="xs:string"/>
        <xs:element name="displayName" type="xs:string"
                    minOccurs="0"/>
    </xs:sequence>
</xs:complexType>
```

`CustomerType` has the full name `{urn:example:orders:v1}CustomerType`, yet this declaration by itself **does not generate** a `<CustomerType>`, `<Customer>`, or `<customer>` tag in an XML instance.

When you want to use it in two different places:

```xml
<xs:element name="customer" type="tns:CustomerType"/>
<xs:element name="recipient" type="tns:CustomerType"/>
```

These two **local** declarations (inside their respective content models) define two distinct element names that share the structure of `CustomerType`. When XML is serialized, the tag name is `customer` or `recipient`, **not** the type name `CustomerType`.

This lets you share one customer type across create-order requests, order-query responses, or shipping messages without forcing them to use the same element name.

### 5.2. Named `xs:simpleType`

```xml
<xs:simpleType name="OrderStatusType">
    <xs:restriction base="xs:string">
        <xs:enumeration value="CREATED"/>
        <xs:enumeration value="SHIPPED"/>
        <xs:enumeration value="CANCELLED"/>
    </xs:restriction>
</xs:simpleType>
```

This example restricts valid values for any element or attribute using `OrderStatusType`. It can be reused in `CreateOrderResponseType` and `OrderType`:

```xml
<xs:element name="status" type="tns:OrderStatusType"/>
```

Data examples:

| `status` Value | Schema Result |
| --- | --- |
| `CREATED` | Valid |
| `SHIPPED` | Valid |
| `CANCELLED` | Valid |
| `PENDING` | Invalid because it is not listed in the enumeration |
| `created` | Invalid because enumeration values are case-sensitive |

`OrderIdType` in the Section 3 schema is also a named simple type, using `xs:pattern` to constrain codes like `ORD-000123`.

**Note:** XSD describes structural and value-domain constraints; it does not replace all business validations. For instance, `xs:positiveInteger` prevents non-positive quantities, but does not verify whether a SKU actually exists in inventory.

### 5.3. A Named Simple Type Can Be Used in Elements or Attributes

A simple type can usually be used for both:

```xml
<xs:element name="orderId" type="tns:OrderIdType"/>
<xs:attribute name="externalOrderId"
              type="tns:OrderIdType"/>
```

By contrast, a complex type like `CustomerType` specifies child element content and attributes, so it cannot serve as the type of an ordinary XML attribute. An XML attribute holds a single simple-typed value.

## 6. Anonymous Types: A Good Choice for Single-Use Structures

Not every structure needs its own name. When a type serves only one element, it can be declared **inline**:

```xml
<xs:element name="PingRequest">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="clientVersion"
                        type="xs:string"
                        minOccurs="0"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
```

This is the **global element** `PingRequest` with an **anonymous** complex type. There is no type QName allowing another place to write `type="tns:PingRequestType"`, because `PingRequestType` was never declared.

If you want to reuse it later, you can extract a named type:

```xml
<xs:complexType name="PingRequestType">
    <xs:sequence>
        <xs:element name="clientVersion" type="xs:string"
                    minOccurs="0"/>
    </xs:sequence>
</xs:complexType>

<xs:element name="PingRequest" type="tns:PingRequestType"/>
```

When both blocks sit in the same schema with `targetNamespace="urn:example:orders:v1"`, XML instances can still use `PingRequest` identically; the difference lies in **reusability of the type reference**.

| Criterion | Anonymous Type | Named Type |
| --- | --- | --- |
| Compactness for very small contracts | Fewer declarations | More declarations |
| Reuse across multiple elements | Not directly possible via `type` | Reusable via type QName |
| Building a shared type library | Limited | Well suited |
| Readability for a specific element | Structure sits directly under the element | Requires looking up the type declaration |
| Changing data shape across multiple places | Must edit multiple declarations if duplicated | Editing one type affects everywhere it is used |

**Design guideline:** name a type when it is likely to be reused, represents a distinct business domain concept, or needs consistent rules. For a simple single-use wrapper, an anonymous type can be clear enough. Do not name every tiny detail just to inflate the type count.

## 7. `type` and `ref`: Two Different Ways to Reuse

This is the most important distinction when reading XSDs.

### 7.1. `type` Reuses a **Type** Definition While Keeping Freedom to Choose Element Names

```xml
<xs:element name="customer" type="tns:CustomerType"/>
<xs:element name="recipient" type="tns:CustomerType"/>
```

The two elements have **different local names**, even though their content shares the same type. With `elementFormDefault="qualified"`, their names are respectively:

```text
{urn:example:orders:v1}customer
{urn:example:orders:v1}recipient
```

`type` points to a type QName, not to a root element or operation. This is the standard way to reuse data structures inside different messages while giving each element a context-appropriate name.

### 7.2. `ref` Reuses a **Global Element**, Including Its Element Name

Suppose the same schema contains the declaration:

```xml
<xs:element name="Customer" type="tns:CustomerType"/>
```

To insert that exact **Customer element** into a content model:

```xml
<xs:complexType name="TransferType">
    <xs:sequence>
        <xs:element ref="tns:Customer"/>
    </xs:sequence>
</xs:complexType>
```

The corresponding XML must contain:

```xml
<Transfer xmlns="urn:example:orders:v1">
    <Customer>
        <customerId>C-500</customerId>
    </Customer>
</Transfer>
```

In this example, assume a global element `Transfer` with `type="tns:TransferType"` is also declared if you want to validate `<Transfer>` as root. The `Customer`/`TransferType` snippets are an **extended scenario**, not part of the complete schema in Section 3.

With `ref="tns:Customer"`, the reused element name is `{urn:example:orders:v1}Customer`; you cannot arbitrarily rename it to `<customer>` merely because its underlying type is `CustomerType`.

### 7.3. Choosing Between `type` and `ref`

| Goal | Syntax | Result |
| --- | --- | --- |
| Use `CustomerType`'s structure for an element named `customer` | `<xs:element name="customer" type="tns:CustomerType"/>` | XML tag is `customer` |
| Use that structure for an element named `recipient` | `<xs:element name="recipient" type="tns:CustomerType"/>` | XML tag is `recipient` |
| Insert the global `Customer` element declaration itself | `<xs:element ref="tns:Customer"/>` | XML tag is `Customer` |
| Define a SOAP root request | `<xs:element name="CreateOrderRequest" type="tns:CreateOrderRequestType"/>` | Exposes a clear root QName |

Never write an `xs:element` with `name`, `type`, and `ref` together intending to "give a new name to the referenced element." In XSD 1.0, when `ref` references a global element declaration, `name` and `type` cannot appear on that same declaration.

**Watch the placement:** `ref` references a global element at the **point of use** inside a content model (e.g., inside `xs:sequence`); it is not a way to create a new global alias via `<xs:element ref="..."/>` directly under `xs:schema`.

### 7.4. `ref` Can Still Constrain Occurrences at the Point of Use

```xml
<xs:complexType name="BatchType">
    <xs:sequence>
        <xs:element ref="tns:Customer"
                    minOccurs="1" maxOccurs="5"/>
    </xs:sequence>
</xs:complexType>
```

`minOccurs`/`maxOccurs` here belong to the **reference site in the content model**. They do not alter the global `Customer` definition or how it appears in other types.

### 7.5. Attributes Using `ref` Also Require Namespace Attention

XSD also lets you declare a **global attribute** and reference it elsewhere:

```xml
<xs:attribute name="traceId" type="xs:string"/>

<xs:complexType name="AuditedType">
    <xs:attribute ref="tns:traceId" use="required"/>
</xs:complexType>
```

If the schema has target namespace `urn:example:orders:v1`, the global attribute `traceId` **belongs to the target namespace**, so an XML instance using it must prefix it, e.g., `ord:traceId="abc"` with `xmlns:ord="urn:example:orders:v1"`. Unlike `requestId` in Section 3, which is an **unqualified local attribute**.

This is one reason to be careful before replacing a local attribute declaration with a global attribute referenced via `ref`: the QName on the wire can change.

## 8. Reuse Scope: Global, Local, and Cross-Document

### 8.1. Scope Within a Schema

| Component | Definition Scope | Directly Referenceable by Other Components? |
| --- | --- | --- |
| Global element | Directly under `xs:schema` | Yes, via `ref` locally and via QName when WSDL references an element |
| Global named type | Directly under `xs:schema` | Yes, via `type` or `base` where allowed |
| Local element | Inside a type's content model | Not a standalone global declaration referenceable by QName |
| Anonymous type | Inside the element/attribute using it | Has no type name to reference directly |
| Named element group `xs:group` | Directly under schema | Can be referenced via `xs:group ref` |
| Named attribute group `xs:attributeGroup` | Directly under schema | Can be referenced via `xs:attributeGroup ref` |

**Do not confuse schema scope with Java access modifiers.** "Global" in XSD means a component declared at schema level with a QName in a namespace; it has nothing to do with Java's `public` keyword.

### 8.2. Splitting Multiple Files in the Same Namespace with `xs:include`

Large modules often split type and message definitions across multiple files:

```text
schemas/
├── orders-v1.xsd
├── order-types-v1.xsd
└── order-messages-v1.xsd
```

Example in `orders-v1.xsd`:

```xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1">
    <xs:include schemaLocation="order-types-v1.xsd"/>
    <xs:include schemaLocation="order-messages-v1.xsd"/>
</xs:schema>
```

`xs:include` combines schemas that share the **same `targetNamespace`** (and XSD also defines rules for schemas without a `targetNamespace` in *chameleon* scenarios). When structured like this example, each same-namespace file can hold distinct type or element definitions. Do not duplicate the same global name across multiple files and cause collisions.

*This is a file-organization example,* not a pre-created trio of files. Included files must exist, contain valid XML/XSD, and have matching namespace configuration.

### 8.3. Reusing from Another Namespace with `xs:import`

Suppose an address type belongs to a partner schema in `urn:example:common:v1`. In the orders schema:

```xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    xmlns:common="urn:example:common:v1"
    targetNamespace="urn:example:orders:v1">
    <xs:import namespace="urn:example:common:v1"
               schemaLocation="common-v1.xsd"/>

    <xs:complexType name="DeliveryType">
        <xs:sequence>
            <xs:element name="address"
                        type="common:AddressType"/>
        </xs:sequence>
    </xs:complexType>
</xs:schema>
```

`xs:import` brings in components from **another namespace**; `common:AddressType` must exist in the imported schema and be resolvable by the processor. In deployment, bundle XSD resources or configure a reliable resolver rather than relying on a live network URL.

| Mechanism | Typical Scope | Purpose |
| --- | --- | --- |
| `type`, `ref` | Within the current schema set | Reuse a type or element declaration |
| `xs:include` | Same namespace (or XSD chameleon cases) | Split components of the same contract across files |
| `xs:import` | Different namespace | Use components from another contract namespace |
| `xs:redefine` (XSD 1.0) | Redefinition under restricted conditions | Advanced, creates tight coupling; unnecessary for basic design |

## 9. Reusing a Type Preserves Usage-Site Rules

A type can describe child element order, values, and attributes. But when placing a local element of that type inside a parent, **occurrence constraints** still belong to the parent's declaration.

### 9.1. `minOccurs`/`maxOccurs` Belong to the Local Element

```xml
<xs:element name="line" type="tns:OrderLineType"
            minOccurs="1" maxOccurs="unbounded"/>
```

Inside `CreateOrderRequestType`, this declaration requires at least one `line`; each `line` carries the content of `OrderLineType`. `OrderLineType` itself does not say "this type can repeat infinitely"; multiplicity is bound to **the element at this site**.

Elsewhere in a schema, the same type can be used for a single-occurrence element:

```xml
<xs:element name="mainLine" type="tns:OrderLineType"/>
```

Here `mainLine` occurs exactly once by default inside a required `xs:sequence`.

### 9.2. `minOccurs="0"` vs. `nillable="true"`

```xml
<xs:element name="displayName" type="xs:string"
            minOccurs="0"/>
```

This field may be **omitted**. Absence differs from an element that is present but marked nil. If `nillable="true"` is also declared, an XML instance can use `xsi:nil="true"` per XSD rules, for example:

```xml
<displayName
    xmlns="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
```

Simply adding `xsi:nil` is not enough if the schema does not allow `nillable="true"`; the request may fail validation. In JAXB mapping, omitted vs. nil can differ depending on Java types, bindings, and serialization; test your actual requirements.

### 9.3. `xs:sequence` Enforces Element Order

In `OrderLineType`:

```xml
<xs:sequence>
    <xs:element name="sku" type="xs:string"/>
    <xs:element name="quantity" type="xs:positiveInteger"/>
</xs:sequence>
```

Because `xs:sequence` is used, the valid order is `sku` before `quantity`. A `line` element with `quantity` before `sku` is invalid against this schema even if both names and values are right. Reusing `OrderLineType` also reuses that **ordering rule**.

### 9.4. Shared Types Create Change Coupling

If `CustomerType` is used in five places, adding a **required** field to `CustomerType` impacts all five places at once. This is both the benefit of consistency and a compatibility risk.

In particular:

- Adding a new element with `minOccurs="1"` to an `xs:sequence` usually makes old instances missing that field invalid.
- Adding an element with `minOccurs="0"` often lets old instances pass the new schema, but old clients may still fail to handle the new element in responses; check compatibility in both directions.
- Renaming elements, changing namespaces, or altering element order are usually incompatible changes for existing messages.
- Tightening `xs:pattern`, enumerations, or numeric bounds can reject previously valid data.

A shared type should represent a **genuinely shared business concept**, not just two messages that happen to share two or three fields at the moment.

## 10. When to Reuse a Type vs. When to Separate It?

Ask: *If this structure changes, should every place using it really change together?*

### 10.1. Reasonable Cases for Reuse

| Scenario | Typically Appropriate Design | Reason |
| --- | --- | --- |
| Order ID follows the same format across operations | Named simple type `OrderIdType` | Single place to manage pattern/constraints |
| Uniform order line structure | Named complex type `OrderLineType` | Avoid duplicating `sku` and `quantity` |
| Responses describing the same order entity | `OrderType` used by multiple global elements | Guarantees identical snapshot structure |
| SOAP roots with distinct business names but identical body | Two global `xs:element`s with different names, same `type` | Keeps message QNames distinct |
| Child elements with contextual names and shared structure | `<xs:element name="customer" type="tns:CustomerType"/>` | Reuses structure while picking contextual names |

### 10.2. Cases Where You Should Consider Separating Types

| Scenario | Risk of Sharing a Single Type |
| --- | --- |
| Public API `CustomerType` differs from internal data | Field leakage, hard to restrict data exposure |
| Create request and Detail response have different lifecycles | Adding a response-only field forces request-sending clients to update |
| Two partners enforce different validation rules | A change to the shared type breaks the other partner |
| Independent versioning is needed | Modifying one type creates unintended blast radius |

Do not make "maximum reuse" your sole goal. The goal of contract design is **reuse along stable boundaries**.

### 10.3. Extending Named Types Is Possible, with Caution

XSD allows deriving complex types using `xs:extension`, for example an order type adding a shipping tracking code:

```xml
<xs:complexType name="ShippedOrderType">
    <xs:complexContent>
        <xs:extension base="tns:OrderType">
            <xs:sequence>
                <xs:element name="trackingCode" type="xs:string"/>
            </xs:sequence>
        </xs:extension>
    </xs:complexContent>
</xs:complexType>
```

This snippet illustrates an additional declaration placed in the same schema. It does not modify `OrderType`; `ShippedOrderType` contains `OrderType`'s base content followed by `trackingCode` in XSD sequence order.

Do not assume every JAXB client or SOAP stack handles derived type substitution via `xsi:type` compatibly. If a contract relies on polymorphism, explicitly document allowed types, configure bindings, verify security implications, and test with partners.

## 11. From XSD to Document/Literal WSDL

In contract-first SOAP, WSDL uses the **QName of a global element** as the request/response payload in the common document/literal model.

Example WSDL 1.1 snippet:

```xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1">

    <!-- XSD declarations must be embedded in wsdl:types
         or imported/referenced from the corresponding contract. -->

    <wsdl:message name="CreateOrderInput">
        <wsdl:part name="parameters"
                   element="tns:CreateOrderRequest"/>
    </wsdl:message>

    <wsdl:message name="CreateOrderOutput">
        <wsdl:part name="parameters"
                   element="tns:CreateOrderResponse"/>
    </wsdl:message>

</wsdl:definitions>
```

This is a **message-only snippet**, not a complete WSDL: `types`, `portType`, `binding`, and `service` are required to deploy a service.

Meaning:

- `element="tns:CreateOrderRequest"` points to the **global element declaration** in the XSD, not to the type name `CreateOrderRequestType`.
- The global element determines the **root payload name** the SOAP client must send.
- `CreateOrderRequestType` determines the **internal structure** of that payload.

WSDL 1.1 also supports `wsdl:part type="..."`, encountered with other interface/binding styles. However, when designing document/literal around global elements, the safe convention is `element="tns:..."` with clearly published request/response global elements.

### 11.1. Different Root Elements Even When Sharing a Type

Suppose:

```xml
<xs:element name="GetOrderResponse" type="tns:OrderType"/>
<xs:element name="OrderSnapshot" type="tns:OrderType"/>
```

A `wsdl:message` referencing `tns:GetOrderResponse` does not automatically accept `tns:OrderSnapshot` just because both use `OrderType`. SOAP messages and routers typically dispatch on the **root element's QName**.

## 12. Impact on JAXB and Spring-WS Endpoints

### 12.1. JAXB Maps Elements and Types to Different Constructs

For the Section 3 contract, JAXB/XJC tools can generate classes for named types such as:

```text
CustomerType
OrderLineType
OrderType
CreateOrderRequestType
CreateOrderResponseType
GetOrderRequestType
```

Meanwhile, the tool may represent **global elements** either via `@XmlRootElement` on a class or via factory methods in `ObjectFactory` producing `JAXBElement<T>`. Exact output depends on the tool version, schema, and binding configuration; **never assume every global element always gets its own Java class**.

Example showing the **intent** of a factory method (illustrating generated code structure):

```java
@XmlElementDecl(
    namespace = "urn:example:orders:v1",
    name = "CreateOrderRequest"
)
public JAXBElement<CreateOrderRequestType> createCreateOrderRequest(
        CreateOrderRequestType value) {
    return new JAXBElement<>(
        _CreateOrderRequest_QNAME,
        CreateOrderRequestType.class,
        null,
        value
    );
}
```

The `JAXBElement`'s QName is `CreateOrderRequest` in the contract namespace. `CreateOrderRequestType.class` only describes the Java data type. The same type class can be wrapped in multiple different root element QNames if the XSD declares multiple global elements using that type.

This snippet illustrates the mechanism and requires `ObjectFactory`, `QName`, and appropriate JAXB imports/annotations in a project. Modern Spring/JAXB uses `jakarta.xml.bind.*`, whereas older platforms use `javax.xml.bind.*`; this is a Java API difference, not an XSD difference.

### 12.2. `@PayloadRoot` Matches the Element QName, Not the Type Name

```java
@Endpoint
public class OrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public JAXBElement<CreateOrderResponseType> createOrder(
            @RequestPayload JAXBElement<CreateOrderRequestType> payload) {

        CreateOrderRequestType request = payload.getValue();

        // Call business service, create CreateOrderResponseType.
        CreateOrderResponseType response = orderService.create(request);

        // ObjectFactory wraps the response type in the CreateOrderResponse QName.
        return objectFactory.createCreateOrderResponse(response);
    }
}
```

This **illustrates how an endpoint is written**, assuming `orderService`, `objectFactory`, JAXB classes, and matching adapter/marshaller configuration exist. Real projects require constructor injection, imports, and potentially adjusted method signatures depending on how the JAXB generator represents root elements.

The routing part:

```java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "CreateOrderRequest"
)
```

matches the XML element:

```text
{urn:example:orders:v1}CreateOrderRequest
```

It **does not** match the type name `{urn:example:orders:v1}CreateOrderRequestType`. If a client sends `<CreateOrderRequestType>...` even with identical child elements, the request will not have the QName published in the contract.

### 12.3. When Clients Use `WebServiceTemplate`

For a SOAP client using JAXB marshaling:

1. Create Java data corresponding to `CreateOrderRequestType`.
2. Ensure the root object marshals as the **global element `CreateOrderRequest`** (directly via `@XmlRootElement` or wrapped in a `JAXBElement` from `ObjectFactory`).
3. Send the SOAP message to the endpoint using `WebServiceTemplate` with the proper message sender and SOAP version configured.
4. Unmarshal the response based on the `CreateOrderResponse` QName and corresponding XSD constraints.

If you send a `CreateOrderRequestType` instance without root element metadata on the marshaler, JAXB may fail because it does not know which root element to marshal. That is an **element-vs-type mapping** issue, not necessarily an HTTP or connectivity error.

### 12.4. XSD Errors Can Become SOAP Faults Depending on the Pipeline

When a client sends a wrong root QName, wrong child order, or violates `OrderIdType`, the failure may be caught at schema validation, JAXB unmarshaling, or endpoint dispatch depending on Spring-WS configuration. Some setups map it to a SOAP Fault; others reject it before entering the endpoint method. Therefore, log and inspect each processing layer rather than assuming a fixed HTTP code or SOAP Fault.

In environments using **interceptors**, you can use `PayloadValidatingInterceptor` or an appropriate validation mechanism to enforce XSD on messages. Check where it sits in the processing chain and how errors are handled. With WS-Security, XML signatures also depend on QNames and signed content; changing schemas, element names, or namespaces without coordination can break message compatibility or signature verification.

## 13. Versioning and Managing a Shared Type Library

### 13.1. Do Not Modify Shared Types Before Assessing Impact

Suppose `OrderType` is used by two elements:

```xml
<xs:element name="GetOrderResponse" type="tns:OrderType"/>
<xs:element name="OrderSnapshot" type="tns:OrderType"/>
```

Adding a required `warehouseCode` element to `OrderType` forces **both XML instances** to include the new field. One integration team might only want to extend `GetOrderResponse`; editing the shared type unintentionally impacts the other partner's `OrderSnapshot`.

Options to consider:

- If the two messages truly must evolve together, keep sharing `OrderType` and manage compatibility carefully.
- If their lifecycles differ, split into `OrderSummaryType`, `OrderDetailType`, or create separate types for each response.
- When making a breaking contract change, consider versioning the namespace/endpoint/binding per your API publishing policy. Changing the namespace URI also changes QNames and affects endpoints/clients.

### 13.2. Change Impact Assessment Table

| XSD Change | Potential Impact | How to Verify |
| --- | --- | --- |
| Add optional element `minOccurs="0"` to shared type | Old instances usually still pass the new schema; old consumers may not handle the new field in responses | Test old clients with new XML and vice versa |
| Add required element `minOccurs="1"` | Old instances usually fail for missing the field | Validate against fixtures from old clients |
| Rename global element | Changes message root QName | Check WSDL, `@PayloadRoot`, JAXB, SOAP clients |
| Change `targetNamespace` | Changes QNames of global components and qualified names | Check all contracts, bindings, and SOAP payloads |
| Change `type="tns:OrderType"` on a root | Can alter payload structure even when root QName stays the same | Diff schemas and test marshal/unmarshal |
| Modify enumeration/pattern | Can reject previously valid values | Run valid/invalid test datasets |
| Replace local `name/type` with global `ref` | Can change child element or attribute QNames | Diff XML instances and validate before/after |
| Reorder elements in `xs:sequence` | Can break clients with fixed serialization order | Test request/response in exact sequence |

### 13.3. Avoid Overly Broad Shared Types

A `CommonObjectType` with dozens of optional fields makes a contract hard to understand: clients cannot tell which fields actually apply to each operation. Prefer types reflecting clear domain concepts, such as `OrderLineType`, `CustomerReferenceType`, or `MoneyType` with appropriate currency units and constraints.

Do not sprinkle `xs:any` or `xs:anyType` everywhere just for "easy extensibility"; contract validation and Java type generation degrade. If extension points are needed, define explicit namespace, validation, and compatibility rules.

## 14. Common Design Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| WSDL cannot find `tns:CreateOrderRequestType` as a request element | Used a **type** QName instead of a **global element** QName in `wsdl:part element` | Declare `<xs:element name="CreateOrderRequest" type="tns:CreateOrderRequestType"/>` and reference that element |
| XML sends `<CreateOrderRequestType>` and the endpoint rejects it | Used type name as root | Marshal `CreateOrderRequest` properly |
| XSD reports `tns:CustomerType` not found | Wrong namespace, missing declaration/import/include, or unnamed type | Check component QName and schema resources |
| Wrote `ref="tns:CustomerType"` on `xs:element` | `ref` points to an **element declaration**, not a type | Use `type="tns:CustomerType"` or declare global element `Customer` and use `ref="tns:Customer"` |
| Added `minOccurs="0"` to global `xs:element` | Occurrence attribute placed at wrong level | Move constraint to the particle at the point of use |
| `requestId` sent with a prefix while schema expects unqualified | Confused local attribute namespace with global attribute | Use unprefixed attribute per `attributeFormDefault="unqualified"` |
| JAXB cannot marshal object as root | Class represents a type without root element binding | Use `JAXBElement` from `ObjectFactory` or a valid root annotation |
| Legacy clients break after adding a new field | Changed a shared type where legacy clients do not support it | Assess impact across all sites using the type; version if needed |
| Two included schemas define global components with duplicate QNames | Overlapping definitions not cleanly resolved | Separate global component ownership cleanly and validate the schema set |

## 15. Contract-First XSD Design Workflow for a SOAP Service

Suppose we need to add a `CancelOrder` operation to the order system:

1. **Define XML messages first:** decide on roots `CancelOrderRequest` and `CancelOrderResponse`, in the published contract namespace or an intentionally versioned new namespace.
2. **Identify shared types:** reuse `OrderIdType` and `OrderStatusType` if they share the exact same semantics and rules.
3. **Define request/response types:** e.g., `CancelOrderRequestType` with `orderId` and `reason`; `CancelOrderResponseType` with `orderId` and `status`.
4. **Publish global elements:** `<xs:element name="CancelOrderRequest" type="tns:CancelOrderRequestType"/>` and the corresponding response.
5. **Choose `type`/`ref` appropriately:** use a named type when reusing structure under different element names; use `ref` when inserting an existing global element with its fixed QName.
6. **Update WSDL:** `wsdl:part element` must point to the global elements; add operation, binding, and service address per design.
7. **Generate JAXB and implement Spring-WS:** verify root QNames, `JAXBElement`/`ObjectFactory` wrappers, and `@PayloadRoot`.
8. **Test in both directions:** validate XML against XSD, marshal/unmarshal, send SOAP requests, inspect responses/Faults, and test prior client versions to catch breaking changes.

### 15.1. Example Type Extension for `CancelOrder`

The following snippet can be added **inside** `xs:schema` from Section 3, before the closing tag:

```xml
<xs:complexType name="CancelOrderRequestType">
    <xs:sequence>
        <xs:element name="orderId" type="tns:OrderIdType"/>
        <xs:element name="reason" type="xs:string" minOccurs="0"/>
    </xs:sequence>
</xs:complexType>

<xs:complexType name="CancelOrderResponseType">
    <xs:sequence>
        <xs:element name="orderId" type="tns:OrderIdType"/>
        <xs:element name="status" type="tns:OrderStatusType"/>
    </xs:sequence>
</xs:complexType>

<xs:element name="CancelOrderRequest"
            type="tns:CancelOrderRequestType"/>
<xs:element name="CancelOrderResponse"
            type="tns:CancelOrderResponseType"/>
```

With this illustrative schema, a request:

```xml
<CancelOrderRequest xmlns="urn:example:orders:v1">
    <orderId>ORD-000123</orderId>
    <reason>Customer requested cancellation</reason>
</CancelOrderRequest>
```

conforms to the new request type. However, whether an order in `SHIPPED` status is allowed to be cancelled is a **business rule** that must be checked in the service and may return a SOAP Fault per the published error contract; XSD alone does not enforce stateful transitions.

## 16. Practice Exercises with Answers

### Exercise 1. Classify the Declarations

Consider:

```xml
<xs:complexType name="AddressType">
    <xs:sequence>
        <xs:element name="city" type="xs:string"/>
    </xs:sequence>
</xs:complexType>

<xs:element name="DeliveryRequest">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="shippingAddress"
                        type="tns:AddressType"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
```

Assume these declarations sit directly under `xs:schema` with `targetNamespace="urn:example:orders:v1"` and `elementFormDefault="qualified"`.

**Question:** What kind of components are `AddressType`, `DeliveryRequest`, and `shippingAddress`?

**Answer:** `AddressType` is a **named complex type**. `DeliveryRequest` is a **global element** with an **anonymous complex type** nested inside it. `shippingAddress` is a **local element** using type `tns:AddressType`.

### Exercise 2. Choose `type` or `ref`

You need to create two child elements named `billingCustomer` and `shippingCustomer`, sharing `CustomerType` structure but allowed to have different `minOccurs` values.

**Question:** What should you use?

**Answer:** Use two local declarations with distinct `name` attributes and `type="tns:CustomerType"`. For example:

```xml
<xs:element name="billingCustomer"
            type="tns:CustomerType"/>
<xs:element name="shippingCustomer"
            type="tns:CustomerType"
            minOccurs="0"/>
```

These declarations belong inside an appropriate content model. Do not use `ref="tns:CustomerType"` because that is a **type** QName, not a **global element** QName.

### Exercise 3. Why Are Two Roots Not Interchangeable?

```xml
<xs:element name="GetOrderResponse" type="tns:OrderType"/>
<xs:element name="OrderSnapshot" type="tns:OrderType"/>
```

The WSDL expects `tns:GetOrderResponse`, yet the client sends `tns:OrderSnapshot` with identical child elements.

**Answer:** The two global elements have different QNames, even though their `type` is the same. Document/literal WSDL and endpoint mapping inspect the **element QName**. The client must send `GetOrderResponse` in the contract context requiring it; it cannot substitute `OrderSnapshot` merely because the structure matches.

### Exercise 4. Spot the Error in XSD

```xml
<xs:element name="CreateOrderRequest"
            ref="tns:GetOrderRequest"
            type="tns:CreateOrderRequestType"
            minOccurs="1"/>
```

Assume this sits directly under `xs:schema`.

**Answer:** The declaration wrongly mixes `name`/`type` with `ref`; `ref` is not used to create global element aliases. `minOccurs` is also invalid on a global element declaration. The correct way to declare a new root is:

```xml
<xs:element name="CreateOrderRequest"
            type="tns:CreateOrderRequestType"/>
```

### Exercise 5. Predict Change Impact

`OrderLineType` currently requires `sku` and `quantity`. The team plans to add a required `warehouseCode` directly to this type. It is used in both `CreateOrderRequestType` and `OrderType`.

**Question:** Which flows are at risk of being affected?

**Answer:** Both create-order requests and order-lookup responses (plus any other component using `OrderLineType`) may need to send/receive `warehouseCode`. Existing clients, stored sample payloads, and schema tests must be reviewed. If the field is only needed in one flow, consider a separate type or an explicit extension/version rather than forcing a new shared shape everywhere.

### Exercise 6. Choose a Sharing Mechanism Across Two Schemas

`orders-v1.xsd` belongs to `urn:example:orders:v1`. `customer-common.xsd` belongs to `urn:example:common:v1` and exposes `CustomerReferenceType`.

**Question:** Should you use `xs:include` or `xs:import`?

**Answer:** Use `xs:import namespace="urn:example:common:v1"` with an appropriate `schemaLocation`. In the orders schema, declare `xmlns:common="urn:example:common:v1"` and reference `type="common:CustomerReferenceType"`. `xs:include` is not the standard way to connect two different target namespaces.

## 17. Key Takeaways

- A **global element** has a QName used to identify XML elements; it can serve as a SOAP payload root and be referenced by `wsdl:part element` in document/literal contracts.
- A **named type** describes structure or value domains; it can be reused by multiple elements with **different element names**.
- A **local element** describes a child element at a specific site; `minOccurs`, `maxOccurs`, and `xs:sequence` order belong to the structure at the usage site.
- An **anonymous type** serves only its enclosing declaration and has no QName for reuse via `type`.
- **`type`** points to a type; **`ref`** points to a global element declaration and preserves that element's QName.
- **`targetNamespace`**, `elementFormDefault`, and `attributeFormDefault` must be read accurately so XML instances carry valid namespaces.
- **`xs:include`** primarily combines same-namespace schemas; **`xs:import`** allows referencing components from another namespace.
- In Spring-WS, `@PayloadRoot` matches the **payload root element QName**, while JAXB may represent **named types** and **global element declarations** using different Java constructs.
- Reused types introduce **change coupling**: editing one type can affect multiple requests/responses. Good design balances consistency with independent contract evolution.

### References

- [W3C — XML Schema Part 1: Structures (XSD 1.0)](https://www.w3.org/TR/xmlschema-1/).
- [W3C — XML Schema Part 2: Datatypes (XSD 1.0)](https://www.w3.org/TR/xmlschema-2/).
- [W3C — Namespaces in XML 1.0](https://www.w3.org/TR/xml-names/).
- [W3C — WSDL 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
