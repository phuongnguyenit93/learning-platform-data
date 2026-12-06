# optional, nillable, default, fixed, and Differences When Receiving Data

## 1. Why Do These Four XSD Attributes Define SOAP API Semantics?

In a **contract-first** SOAP service built with Spring Web Services (Spring-WS), XSD describes more than whether data is a `String`, `Integer`, or `Boolean`. XSD also defines **whether an element may be absent**, **whether it may appear as `nil`**, **which value applies when an element is empty or an attribute is absent**, and **which values are locked down by the contract**.

Four concepts frequently cause confusion:

- **`minOccurs="0"` (optional)**: the element may be omitted at the position allowed by the schema.
- **`nillable="true"`**: the element may appear marked with `xsi:nil="true"`.
- **`default`**: supplies a default value constraint per XSD rules, *differently between elements and attributes*.
- **`fixed`**: constrains the effective value to equal a fixed constant, with rules for absent/empty forms depending on declaration kind.

Distinguishing these states accurately leads to stable endpoints and SOAP clients. Conversely, if JAXB collapses multiple XML states into the same `null`, business logic can misinterpret "keep unchanged" as "clear field," even though XML parsed without error.

This lesson belongs to the **XSD Design** chapter of the **SPRING_WEB_SERVICES** module. Afterward, you should be able to read schemas, predict incoming data states, design JAXB-to-domain mappers, configure XSD validation in Spring-WS, and write compatibility tests for independent SOAP clients.

## 2. First: "Absent," "Empty," and "Nil" Are Not Synonymous

Suppose an XSD declares a `displayName` element. The following three XML messages do not share the same structure:

**A. Element absent:**

~~~xml
<cus:UpdateCustomerRequest xmlns:cus="urn:example:customer:v1">
    <cus:customerId>C-1001</cus:customerId>
    <!-- No displayName element -->
</cus:UpdateCustomerRequest>
~~~

**B. Element present, with nil value:**

~~~xml
<cus:UpdateCustomerRequest
    xmlns:cus="urn:example:customer:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <cus:customerId>C-1001</cus:customerId>
    <cus:displayName xsi:nil="true"/>
</cus:UpdateCustomerRequest>
~~~

**C. Element present, containing an empty string:**

~~~xml
<cus:UpdateCustomerRequest xmlns:cus="urn:example:customer:v1">
    <cus:customerId>C-1001</cus:customerId>
    <cus:displayName/>
</cus:UpdateCustomerRequest>
~~~

For an `xs:string` without a `minLength` constraint, Case C represents an **empty string value**. Case B is an element carrying an explicit **nil** state. Case A omits the element altogether.

A profile-update API might specify:

| XML State | Proposed Business Meaning |
|---|---|
| `displayName` absent | Keep existing display name |
| `displayName xsi:nil="true"` | Clear current value |
| `displayName/>` | Set name to empty string |
| `displayName>An</displayName>` | Set name to `An` |

This is a **business convention defined by the contract**, not an automatic meaning imposed by SOAP or XSD. If business rules forbid empty names, add an appropriate XSD facet or validation rule. What matters is not accidentally collapsing all four states into one.

### Four Processing Layers to Distinguish

~~~mermaid
flowchart TD
    A["Incoming SOAP XML"] --> B["Validate against XSD"]
    B --> C["JAXB unmarshal"]
    C --> D["Binding object"]
    D --> E["Mapper: preserve present / nil / value"]
    E --> F["Business command"]
    F --> G["Result and SOAP response"]
~~~

In the diagram above, **preserving semantics during mapping** is a distinct responsibility. JAXB converts XML to Java; XML Schema validation checks contract compliance; the mapper decides what "absent," "nil," and "actual value" mean in business terms.

## 3. `minOccurs="0"`: Optional Means the Element May Be Absent

### 3.1. Syntax and Scope

Example of a **local** element inside `xs:sequence`:

~~~xml
<xs:complexType name="UpdateCustomerRequestType">
    <xs:sequence>
        <xs:element name="customerId" type="xs:string"/>
        <xs:element name="displayName"
                    type="xs:string"
                    minOccurs="0"/>
    </xs:sequence>
</xs:complexType>
~~~

Here:

- `customerId` defaults to `minOccurs="1"`, so it must appear exactly once unless `maxOccurs` differs.
- `displayName` may **be omitted**, though if present it must be a valid element of type `xs:string`.
- `minOccurs="0"` only addresses **occurrence count**; it does not automatically permit `xsi:nil="true"`.

`minOccurs` is an attribute of an **element particle at its usage site**, such as a local element in a sequence or a `ref` inside a content model. Never place `minOccurs` directly on a top-level global element under `xs:schema`. A global element can be referenced at an optional site:

~~~xml
<xs:element name="displayName" type="xs:string"/>

<xs:complexType name="ExampleType">
    <xs:sequence>
        <xs:element ref="tns:displayName" minOccurs="0"/>
    </xs:sequence>
</xs:complexType>
~~~

The example assumes `tns` is declared pointing to the schema's `targetNamespace`.

### 3.2. Optional Does Not Equal `null` in Java

A Java class field:

~~~java
private String displayName;
~~~

can hold `null` for multiple reasons: the message omitted the element, the object was constructed manually, the mapper forgot to assign it, or the XML contained nil if schema/bindings allowed it. Checking `String == null` alone cannot prove which XML state arrived.

Java's `Optional<String>` can represent presence/absence in application code, yet JAXB does not automatically turn every `minOccurs="0"` into `Optional<String>`. When you need full XML state fidelity, design mappings around your actual bindings or use a wrapper capturing the received state.

### 3.3. Is Adding an Optional Field Always Compatible?

Suppose v1 has:

~~~xml
<xs:sequence>
    <xs:element name="customerId" type="xs:string"/>
</xs:sequence>
~~~

An update adds:

~~~xml
<xs:sequence>
    <xs:element name="customerId" type="xs:string"/>
    <xs:element name="includeHistory"
                type="xs:boolean"
                minOccurs="0"/>
</xs:sequence>
~~~

Old requests omitting `includeHistory` will still be accepted by the **new server**. Yet when a new client sends `includeHistory`, an **old server** using the old XSD with strict validation may reject the unknown element. Similarly, adding an element to a response can break older clients validating strictly against the old schema.

Hence, "optional" only relaxes presence **within one specific schema**; forward/backward compatibility must be tested in both directions.

## 4. `nillable="true"`: Element Allowed to Appear as Nil

### 4.1. `xsi:nil` Is an Attribute in a Standard Namespace

Example:

~~~xml
<cus:displayName
    xmlns:cus="urn:example:customer:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

To be valid against the XSD, the element must declare `nillable="true"`. Otherwise it defaults to `nillable="false"`:

~~~xml
<xs:element name="displayName"
            type="xs:string"
            nillable="true"/>
~~~

An element marked nil carries no text or child element content. For a complex type with attributes, a nilled element may still carry **attributes allowed by the schema** in certain cases; the rule is that the element's own content must be empty when nilled per XSD rules.

Do not confuse:

- `xsi:nil="true"` (or `"1"`): the nil state defined by XML Schema instance.
- `<displayName/>` without `xsi:nil`: an **empty** element, which can be the empty string `""` for `xs:string`.
- `<displayName> </displayName>`: contains whitespace text and is not necessarily equivalent to an empty element; handling depends on XSD type/facets.

### 4.2. Four Combinations of Optional and Nillable

| `minOccurs` | `nillable` | Can Be Absent? | Can Appear with `xsi:nil="true"`? |
|---|---|---|---|
| `1` | `false` | No | No |
| `0` | `false` | Yes | No |
| `1` | `true` | No | Yes |
| `0` | `true` | Yes | Yes |

Important example:

~~~xml
<xs:element name="displayName"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
~~~

This declaration permits both **absence** and **presence as nil**. It also permits `<displayName/>` because `xs:string` accepts empty strings unless restricted further by e.g. `minLength="1"`.

Conversely:

~~~xml
<xs:element name="legalName"
            type="xs:string"
            minOccurs="1"
            nillable="true"/>
~~~

`legalName` **must have the element present**, though its value may be nil. SOAP client authors cannot omit the element simply because no value exists.

### 4.3. `nillable` Applies Only to Elements

XSD attributes have no `nillable` concept. To represent "not sent" for an attribute, use `use="optional"`. To express an explicit clear state, model it as an element or dedicated update protocol rather than trying to put `xsi:nil` on attributes.

## 5. `default`: Default Values Apply Differently to Elements and Attributes

This is where SOAP applications most commonly suffer semantic bugs. Both use the attribute name `default`, yet **the conditions under which defaults apply differ for elements and attributes**.

### 5.1. Element `default`: Absence Does Not Fabricate an Element

Declaration:

~~~xml
<xs:element name="preferredLocale"
            type="xs:string"
            minOccurs="0"
            default="vi-VN"/>
~~~

Consider three inputs:

**A. Element omitted:**

~~~xml
<!-- preferredLocale is completely absent -->
~~~

**B. Empty element sent:**

~~~xml
<cus:preferredLocale xmlns:cus="urn:example:customer:v1"/>
~~~

**C. Explicit value sent:**

~~~xml
<cus:preferredLocale xmlns:cus="urn:example:customer:v1">en-US</cus:preferredLocale>
~~~

When **schema validation/PSVI** runs per XML Schema:

- A is valid because `minOccurs="0"`; XSD **does not synthesize a missing element**. You cannot infer locale `vi-VN` solely from the element's absence.
- B has an empty element; the default `vi-VN` becomes the effective value per value-constraint rules.
- C has explicit data `en-US`; `default` does not override it.

For an `xs:string` element with `default`, `<preferredLocale/>` and `<preferredLocale></preferredLocale>` differ only syntactically and both represent an empty element, so both receive the default during schema-aware processing. An element containing whitespace text does not necessarily qualify as "empty"; it depends on the actual content and type normalization rules.

**Rule to remember:** For an optional element, `default` **does not mean** "if the sender omits the field, auto-fill this value." If the service should apply a default when the field is absent, document and enforce that explicitly in business logic, or adjust the contract design.

### 5.2. Attribute `default`: Absence Can Supply a Default in PSVI

Declaration:

~~~xml
<xs:attribute name="priority"
              type="xs:string"
              use="optional"
              default="NORMAL"/>
~~~

If the XML contains:

~~~xml
<cus:UpdateCustomerRequest
    xmlns:cus="urn:example:customer:v1">
    ...
</cus:UpdateCustomerRequest>
~~~

the `priority` attribute is **absent from the source XML**. Nevertheless, when an XML Schema-aware processor validates and augments the infoset (PSVI), it can supply `NORMAL` as the effective attribute value per the default declaration.

If the sender writes:

~~~xml
<cus:UpdateCustomerRequest
    xmlns:cus="urn:example:customer:v1"
    priority="HIGH">
    ...
</cus:UpdateCustomerRequest>
~~~

then the explicit value `HIGH` is used. For `xs:string`, `priority=""` is a valid empty string unless restricted by a facet; it is **not replaced** with `NORMAL` just for being empty.

Key differences to remember:

| Declaration | When Data Is Absent | When Value Is Empty |
|---|---|---|
| Element `minOccurs="0" default="X"` | No element exists to receive a default value | Element is present and empty; effective value is `X` when schema-aware |
| Attribute `use="optional" default="X"` | Default `X` is supplied in PSVI | Attribute `attr=""` holds empty string if type allows |

PSVI (Post-Schema-Validation Infoset) is the augmented infoset produced after schema processing. **Raw XML on the wire is not rewritten into new text** merely because the validator can infer a default value.

### 5.3. Does JAXB Automatically Populate Defaults into Java Fields?

Do not rely on that assumption. When XJC generates classes from XSD, `@XmlElement(defaultValue = "...")`, field initializers, or other binding metadata may appear depending on the schema and tool. Runtime behavior also depends on whether unmarshaling enables schema validation and how the implementation exposes defaults.

Java example:

~~~java
@XmlElement(name = "preferredLocale", defaultValue = "vi-VN")
protected String preferredLocale;
~~~

The annotation captures part of the mapping metadata, yet by itself **does not alter the XSD rule that an absent optional element is not synthesized**. Test absent, empty, and populated cases against your exact JAXB/runtime version.

If business logic requires a default locale even when the field is omitted, an explicit approach in the mapper/service is:

~~~java
String effectiveLocale =
    (incomingLocale == null) ? "vi-VN" : incomingLocale;
~~~

This snippet is **valid only if the contract intentionally treats every `null` from binding as needing a default**. If `null` can also mean "unchanged" or "nil to clear," collapsing them destroys information. Distinguish states before applying defaults.

## 6. `fixed`: Constraining a Value to a Fixed Constant

### 6.1. Element with `fixed`

Declaration:

~~~xml
<xs:element name="commandType"
            type="xs:string"
            fixed="UPDATE"/>
~~~

Examples:

~~~xml
<cus:commandType xmlns:cus="urn:example:customer:v1">UPDATE</cus:commandType>
~~~

`UPDATE` is valid.

~~~xml
<cus:commandType xmlns:cus="urn:example:customer:v1"/>
~~~

A present but empty element takes effective value `UPDATE` per the fixed constraint when schema-aware, similar to value-constraint defaults. However:

~~~xml
<cus:commandType xmlns:cus="urn:example:customer:v1">DELETE</cus:commandType>
~~~

is **invalid** against `fixed="UPDATE"`.

If the element also declares `minOccurs="0"`, then **absence remains allowed**. `fixed` does not turn an optional element into a required one. When `minOccurs` defaults to 1, the element must still appear.

For non-string datatypes, comparison against `fixed` follows the datatype's value-space and normalization rules, not necessarily raw character-by-character matching. For example, numeric or boolean lexical forms may differ syntactically yet share the same value in value space. Do not hand-roll `fixed` checks using raw XML string equality if you want true XML Schema compliance.

### 6.2. Attribute with `fixed`

Declaration:

~~~xml
<xs:attribute name="origin"
              type="xs:string"
              use="optional"
              fixed="CRM"/>
~~~

If the attribute is absent, an XML Schema-aware processor can supply the fixed value `CRM` in PSVI. If sent, its value must match `CRM`; e.g., `origin="ERP"` is invalid.

Difference from elements: an optional attribute with a value constraint (`default` or `fixed`) **can receive its effective value when absent**, whereas an absent optional element is not synthesized merely because `fixed` is declared.

### 6.3. Do Not Use `default` and `fixed` Together on One Declaration

An element/attribute declaration may carry **at most one value constraint**: `default` or `fixed`. Never write:

~~~xml
<!-- WRONG example: do not combine default and fixed -->
<xs:element name="commandType"
            type="xs:string"
            default="UPDATE"
            fixed="UPDATE"/>
~~~

Also, an attribute declaring `default` must follow XSD `use` rules—typically `use="optional"`. Do not treat `default` as a valid way to bypass a required attribute.

### 6.4. When Should You Use `fixed`?

`fixed` is useful when a contract genuinely requires an invariant value to identify a message variant. However, adding a fixed `commandType` element set to `UPDATE` inside `UpdateCustomerRequest` can also be redundant design: the QName `UpdateCustomerRequest` already identifies the operation.

Ask: is the fixed value a **meaningful exchange constraint**, or is it merely repeating information already known? Too many fixed elements make payloads harder for clients to construct without improving interoperability.

## 7. Example XSD Combining All Four Mechanisms

Consider a SOAP operation updating a customer profile. Business requirements:

1. `customerId` is required.
2. `displayName` may be omitted, cleared via nil, or given a new value.
3. `preferredLocale` is optional; if sent empty, XSD defines default `vi-VN`.
4. `commandType` must be `UPDATE`.
5. `priority` attribute is optional, defaulting to `NORMAL`.
6. `origin` attribute is optional, and if present must be `CRM`.

Illustrative XSD:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:cus="urn:example:customer:v1"
    targetNamespace="urn:example:customer:v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

    <xs:element name="UpdateCustomerRequest"
                type="cus:UpdateCustomerRequestType"/>

    <xs:complexType name="UpdateCustomerRequestType">
        <xs:sequence>
            <xs:element name="customerId"
                        type="xs:string"/>

            <xs:element name="displayName"
                        type="xs:string"
                        minOccurs="0"
                        nillable="true"/>

            <xs:element name="preferredLocale"
                        type="xs:string"
                        minOccurs="0"
                        default="vi-VN"/>

            <xs:element name="commandType"
                        type="xs:string"
                        fixed="UPDATE"/>
        </xs:sequence>

        <xs:attribute name="priority"
                      type="xs:string"
                      use="optional"
                      default="NORMAL"/>

        <xs:attribute name="origin"
                      type="xs:string"
                      use="optional"
                      fixed="CRM"/>
    </xs:complexType>
</xs:schema>
~~~

**Namespace note:** With `elementFormDefault="qualified"`, child elements like `customerId` belong to `urn:example:customer:v1`. With `attributeFormDefault="unqualified"`, the two attributes `priority` and `origin` in this example have no namespace.

### 7.1. Request with Nil and an Element Carrying a Default

~~~xml
<cus:UpdateCustomerRequest
    xmlns:cus="urn:example:customer:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    priority="HIGH">
    <cus:customerId>C-1001</cus:customerId>
    <cus:displayName xsi:nil="true"/>
    <cus:preferredLocale/>
    <cus:commandType>UPDATE</cus:commandType>
</cus:UpdateCustomerRequest>
~~~

Analysis against the XSD:

| Field | State in Source XML | Meaning per XSD with Schema Processing |
|---|---|---|
| `customerId` | `C-1001` present | Value `C-1001` |
| `displayName` | `xsi:nil="true"` present | Element present, nil state |
| `preferredLocale` | Empty element present | Default value `vi-VN` |
| `commandType` | `UPDATE` present | Valid against fixed constraint |
| `priority` | `HIGH` present | Uses explicit value `HIGH` |
| `origin` | Attribute absent | Fixed value `CRM` may be supplied in PSVI |

If the receiver only runs JAXB unmarshaling without XSD validation, you cannot assume all constraints are enforced or all default/fixed values appear automatically in Java objects. Inspect generated bindings and verify actual behavior in your target pipeline.

### 7.2. Request Omitting Optional Fields

~~~xml
<cus:UpdateCustomerRequest xmlns:cus="urn:example:customer:v1">
    <cus:customerId>C-1001</cus:customerId>
    <cus:commandType>UPDATE</cus:commandType>
</cus:UpdateCustomerRequest>
~~~

According to the contract:

- `displayName` is **absent**; no request to set nil or empty string.
- `preferredLocale` is **absent**; the element's `default` **does not synthesize** `preferredLocale`.
- `priority` and `origin` are **absent as source attributes**, yet have their respective default/fixed values at the PSVI layer.
- `customerId` and `commandType` satisfy presence requirements.

This is the core example: **for the exact same "omitted" input, an element and an attribute can yield different effective values**.

### 7.3. Requests Rejected by the XSD

**Missing required element:**

~~~xml
<cus:UpdateCustomerRequest xmlns:cus="urn:example:customer:v1">
    <cus:displayName>An</cus:displayName>
    <cus:commandType>UPDATE</cus:commandType>
</cus:UpdateCustomerRequest>
~~~

Missing `customerId`.

**Value violating `fixed`:**

~~~xml
<cus:UpdateCustomerRequest xmlns:cus="urn:example:customer:v1">
    <cus:customerId>C-1001</cus:customerId>
    <cus:commandType>DELETE</cus:commandType>
</cus:UpdateCustomerRequest>
~~~

`commandType` does not equal `UPDATE`.

**Sending nil on a non-nillable element:**

~~~xml
<cus:UpdateCustomerRequest
    xmlns:cus="urn:example:customer:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <cus:customerId>C-1001</cus:customerId>
    <cus:preferredLocale xsi:nil="true"/>
    <cus:commandType>UPDATE</cus:commandType>
</cus:UpdateCustomerRequest>
~~~

`preferredLocale` does not declare `nillable="true"`, so marking it nil violates the XSD. This is completely different from the empty element `<cus:preferredLocale/>`, which takes the default when schema-aware.

**Attribute violating `fixed`:**

~~~xml
<cus:UpdateCustomerRequest
    xmlns:cus="urn:example:customer:v1"
    origin="ERP">
    <cus:customerId>C-1001</cus:customerId>
    <cus:commandType>UPDATE</cus:commandType>
</cus:UpdateCustomerRequest>
~~~

Attribute `origin="ERP"` does not equal the fixed value `CRM`.

## 8. Comprehensive Decision Tables for Data Receivers

### 8.1. When the Target Is an Element

| XSD | Absent | Present Empty `<x/>` | Present `xsi:nil="true"` | Other Value Present |
|---|---|---|---|---|
| `minOccurs="0"`, `nillable="false"`, no constraint | Valid | Depends on XSD type | Invalid | Valid if type matches |
| `minOccurs="1"`, `nillable="true"`, no constraint | Invalid | Depends on XSD type | Valid | Valid if type matches |
| `minOccurs="0"`, `nillable="true"` | Valid | Depends on XSD type | Valid | Valid if type matches |
| `minOccurs="0" default="X"` | Valid, element not synthesized | Effective `X` when schema-aware | Invalid if not nillable | Uses sent value |
| `minOccurs="0" fixed="X"` | Valid, element not synthesized | Effective `X` when schema-aware | Invalid if not nillable | Valid only if equal to `X` |

This table assumes the element has a compatible simple type and `default`/`fixed` declarations are not combined with `nillable="true"`; also inspect other facets like `minLength`, `pattern`, datatype, and model group. For `xs:int` without a value constraint, `<x/>` is usually invalid because an empty string is not an integer. For `xs:string`, it is usually valid unless excluded by a facet.

### 8.2. When the Target Is an Attribute

| XSD Attribute | Absent | `name=""` | `name="VALUE"` |
|---|---|---|---|
| `use="optional"` | Valid, no constraint-supplied value | Depends on datatype | Valid if datatype matches |
| `use="required"` | Invalid | Depends on datatype | Valid if datatype matches |
| `use="optional" default="X"` | Default `X` in PSVI | Empty if datatype allows | Uses `VALUE` |
| `use="optional" fixed="X"` | Fixed `X` in PSVI | Valid only if matching fixed | Valid only if matching fixed |

Attributes **do not have `minOccurs`, `maxOccurs`, or `nillable`**. In XSD, attribute presence is governed by `use` (i.e. `optional`, `required`, `prohibited`).

## 9. JAXB: When XML Distinguishes Multiple States but Java Only Has `null`

### 9.1. Binding Classes May Not Represent Full Presence

When XJC generates classes from XSD, a simple field may appear as:

~~~java
protected String displayName;
~~~

Yet with `minOccurs="0" nillable="true"`, XJC can also generate a mapping using `JAXBElement<String>`, depending on the schema and codegen settings:

~~~java
@XmlElementRef(
    name = "displayName",
    namespace = "urn:example:customer:v1",
    type = JAXBElement.class,
    required = false
)
protected JAXBElement<String> displayName;
~~~

This snippet **illustrates one possible binding form**, not a guarantee that every XJC configuration emits this exact property.

When a model uses `JAXBElement<String>`, the application can distinguish:

- Property is `null`: element did not appear, per the active JAXB binding.
- Property has `isNil() == true`: element appeared as nil.
- Property has `isNil() == false` and `getValue().equals("")`: element appeared with an empty string.
- Property has a regular value: element appeared with transmitted data.

Inspect exact annotations, `ObjectFactory`, XJC config, and actual unmarshaling output. Never infer runtime state solely from class names or an online snippet.

### 9.2. Designing Tri-State/Quad-State at the Business Layer

For update operations, a nullable `String` alone is insufficient. You can build a model expressing intent explicitly:

~~~java
public enum UpdateKind {
    UNCHANGED,
    CLEAR,
    SET
}

public record FieldUpdate<T>(UpdateKind kind, T value) {

    public static <T> FieldUpdate<T> unchanged() {
        return new FieldUpdate<>(UpdateKind.UNCHANGED, null);
    }

    public static <T> FieldUpdate<T> clear() {
        return new FieldUpdate<>(UpdateKind.CLEAR, null);
    }

    public static <T> FieldUpdate<T> set(T value) {
        return new FieldUpdate<>(UpdateKind.SET, value);
    }
}
~~~

Assuming the contract defines absent = no update, nil = clear, non-nil element = set new value, mapping from `JAXBElement<String>` can look like:

~~~java
public FieldUpdate<String> mapDisplayName(
        JAXBElement<String> incoming) {

    if (incoming == null) {
        return FieldUpdate.unchanged();
    }

    if (incoming.isNil()) {
        return FieldUpdate.clear();
    }

    return FieldUpdate.set(incoming.getValue());
}
~~~

With this mapper, `FieldUpdate.set("")` stays distinct from `FieldUpdate.clear()`. The domain service can decide whether an empty name is permitted. If the contract assigns different rules to nil and empty string, adjust the mapper to match that contract.

**Important limitation:** this mapping only works when the actual JAXB binding **preserves presence and nil** as assumed. If the unmarshaler already collapsed both states into the same `null`, you cannot reconstruct the lost distinction from `null` afterward. When three or four states truly matter, choose a binding that preserves them or inspect the DOM/XML before losing information.

### 9.3. Avoid Java Primitives for Fields That May Be Absent

A Java `int quantity` defaults to `0`, making it hard to distinguish "XML omitted quantity" from "XML sent quantity = 0". If the XSD makes it optional, you typically need wrapper `Integer`, a presence-aware binding, or a different structure. Even `Integer` only distinguishes `null` from a number; it does not separate absent from nil by itself.

Similarly, a primitive `boolean` defaulting to `false` does not mean the client actually sent `false`.

### 9.4. `@XmlElement(required = true)` Does Not Replace Schema Validation

The JAXB annotation:

~~~java
@XmlElement(required = true)
protected String customerId;
~~~

may reflect an XSD constraint, yet it does not guarantee every runtime unmarshal/marshal call checks `minOccurs`, `nillable`, `fixed`, datatype facets, and element ordering. Never treat successful Java object instantiation as proof that a SOAP request satisfies the contract.

## 10. Spring-WS: Validating XSD at the SOAP Boundary

A contract-first endpoint typically receives XML, validates it against the XSD, unmarshals via JAXB, and delegates to a business command.

Example routing by request QName:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class CustomerEndpoint {

    private static final String NAMESPACE =
        "urn:example:customer:v1";

    private final CustomerApplicationService service;

    public CustomerEndpoint(CustomerApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(
        namespace = NAMESPACE,
        localPart = "UpdateCustomerRequest"
    )
    @ResponsePayload
    public UpdateCustomerResponse update(
            @RequestPayload UpdateCustomerRequest request) {

        return service.update(request);
    }
}
~~~

This is illustrative code: it assumes request/response binding classes and JAXB marshaling are already configured. Depending on how XJC generates global elements, the actual parameter may be `JAXBElement<UpdateCustomerRequestType>` instead of a root class `UpdateCustomerRequest`.

### 10.1. Using `PayloadValidatingInterceptor`

Spring-WS configuration example:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;

import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class CustomerContractConfig implements WsConfigurer {

    @Bean
    public XsdSchema customerSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/customer-v1.xsd")
        );
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();

        validator.setXsdSchema(customerSchema());
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        interceptors.add(validator);
    }
}
~~~

This example assumes a compatible Spring-WS setup and an actual schema at `src/main/resources/xsd/customer-v1.xsd`. For schemas using import/include, ensure the validator can resolve all dependencies. Enabling `setValidateResponse(true)` also requires the XSD to define the response schema; if only the request is defined so far, add the response before using this configuration in a live service.

**Schema validation** catches XML errors like `commandType=DELETE`, missing required elements, or `xsi:nil` on non-nillable elements. Depending on resolver and framework configuration, errors map to appropriate SOAP Faults. Verify actual Fault codes/responses against your service's SOAP version.

### 10.2. Validation and Default Materialization Are Two Different Things

A pipeline can validate XML without populating full PSVI information into Java DTOs. For example:

1. The validation interceptor verifies `<preferredLocale/>` is valid.
2. JAXB unmarshaling creates the corresponding object.
3. How defaults are surfaced on the object depends on annotations/bindings and runtime behavior.

Therefore, never write business logic assuming "because `PayloadValidatingInterceptor` is enabled, every `default` has already materialized as a string in the DTO." To guarantee correct results, test your exact ingestion pipeline. When needed, the mapper can apply defaults explicitly while preserving the contract's absent/nil/empty distinction.

### 10.3. Business Error Rules Are Not Replaced by `default`/`fixed`

XSD does not know whether a customer exists, whether the caller is authorized to edit a name, or whether a transaction is locked. Those rules belong in the application/domain service and can produce business SOAP Faults.

For example:

- Wrong `commandType` is an XML structure/constraint error per XSD.
- Validly typed `customerId` that does not exist is a business error.
- WS-Security headers missing a signature or having an untrusted certificate are authentication/security errors outside these four XSD attributes.

Clear layering keeps Faults consistent and prevents skipping security checks simply because "the XML passed XSD."

## 11. Testing Against an Input-State Matrix

To know exactly how incoming data behaves, store SOAP fixtures and test along **the exact path used in production**: HTTP SOAP → Spring-WS → XSD validation → JAXB → mapper → domain service.

### 11.1. Matrix for Optional/Nillable Elements

Suppose `displayName minOccurs="0" nillable="true" type="xs:string"`.

| Case ID | Input | XSD | Expected Meaning per Update Convention |
|---|---|---|---|
| D1 | No `displayName` | Valid | `UNCHANGED` |
| D2 | `<displayName xsi:nil="true"/>` | Valid | `CLEAR` |
| D3 | `<displayName/>` | Valid for unconstrained `xs:string` | `SET("")` |
| D4 | `<displayName>An</displayName>` | Valid | `SET("An")` |
| D5 | `<displayName xsi:nil="true">An</displayName>` | Invalid | SOAP Fault/validation error |
| D6 | `<displayName xsi:nil="true"/>` when XSD is not `nillable` | Invalid | SOAP Fault/validation error |

These fragments are child elements of the request, assuming valid parent structure and namespaces. In particular, verify D1/D2/D3 remain distinguishable **after passing through JAXB**.

### 11.2. Matrix for Element Default/Fixed

| Case ID | Input | Expectation with Schema |
|---|---|---|
| E1 | Omit `preferredLocale` | Valid; element is not synthesized |
| E2 | `<preferredLocale/>` | Effective value `vi-VN` via default |
| E3 | `<preferredLocale>en-US</preferredLocale>` | `en-US` is preserved |
| E4 | Omit `commandType` when minOccurs=1 | Invalid |
| E5 | `<commandType/>` | Effective value `UPDATE` via fixed |
| E6 | `<commandType>DELETE</commandType>` | Invalid |
| E7 | `<commandType>UPDATE</commandType>` | Valid |

### 11.3. Matrix for Attribute Default/Fixed

| Case ID | Input | Expectation per XSD/PSVI |
|---|---|---|
| A1 | Omit `priority` | Valid; default `NORMAL` in PSVI |
| A2 | `priority="HIGH"` | Valid; preserves `HIGH` |
| A3 | `priority=""` | Valid when `xs:string` allows empty; default not used |
| A4 | Omit `origin` | Valid; fixed `CRM` in PSVI |
| A5 | `origin="CRM"` | Valid |
| A6 | `origin="ERP"` | Invalid |

### 11.4. Verifying Semantics and Compatibility

Beyond asserting schema valid/invalid, each test case should also verify:

- Actual values and presence states **in the JAXB object**.
- Resulting values and **business intent** after mapping.
- SOAP response or SOAP Fault built to the right SOAP 1.1/1.2 version and contract.
- Behavior across clients generated from different WSDL toolkits, e.g., Java/JAXB and .NET clients.
- How older clients react if a v2 schema adds optional elements or alters nillability/default/fixed.

A unit test calling `new UpdateCustomerRequest()` directly on the mapper cannot prove the SOAP runtime preserves XML state. Conversely, a test that only runs XSD validation cannot prove the domain service won't accidentally turn absent into clear.

## 12. Common Design and Operational Mistakes

### Mistake 1: Using `default` to Fill In Any Omitted Field

Setting `minOccurs="0" default="vi-VN"` and expecting the server to always see `vi-VN` when absent misunderstands element default rules. If absent should mean "use system locale," document that explicitly in the application contract and enforce it in the service.

### Mistake 2: Treating `nillable="true"` as Optional

`minOccurs="1" nillable="true"` still requires the element to appear; it only permits a nil value. If a client omits the element completely, the request is invalid.

### Mistake 3: Treating `<x/>` and `xsi:nil="true"` as Identical

For `xs:string`, `<x/>` can be an empty string. `xsi:nil="true"` is a distinct state. If the API uses nil to clear and empty to set an empty string, collapsing both to `null` breaks update behavior.

### Mistake 4: Expecting `fixed` to Protect Data Without Validation Enabled

A Java object can be populated with `commandType="DELETE"` and constructed normally. Without schema validation enabled, you cannot claim invalid messages are blocked merely because `fixed="UPDATE"` is in the XSD.

### Mistake 5: Forgetting the Difference Between Elements and Attributes

Element `default` never fabricates a missing element; attribute `default` can supply a PSVI value when the source attribute is absent. The two require separate test cases.

### Mistake 6: Tightening Constraints in the Same Namespace Without Checking Old Clients

For example, changing:

~~~xml
<xs:element name="displayName"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
~~~

to:

~~~xml
<xs:element name="displayName"
            type="xs:string"
            minOccurs="1"
            nillable="false"/>
~~~

invalidates previously valid requests (absent or nil). For any published contract, treat this as a **breaking change** and evaluate versioning and migration with partners.

### Mistake 7: Using Nil for Every "Unknown" Field

A schema can support nil, yet business rules must distinguish "no value," "not allowed to know," and "clear value." Never turn on `nillable=true` just to make every Java field nullable; decide data semantics and policy intentionally.

## 13. Decision Guide When Designing a New XSD

When designing a SOAP contract, answer these questions in order:

1. **Is the field required?** If the element must appear, use `minOccurs="1"` (default); if it may be omitted, consider `minOccurs="0"`.
2. **If the element is present without a value, must it express nil?** If there is a clear business distinction, consider `nillable="true"`. Otherwise, normally keep `false`.
3. **Is an empty value valid?** For strings, check `minLength` or `pattern`; for numeric/date types, empty strings are typically invalid without a value constraint.
4. **Is a default value needed?** Understand exact element vs. attribute rules and state explicitly whether business logic applies a default when absent.
5. **Must any value remain invariant?** Use `fixed` only when it is a genuine contract constraint, not a hint.
6. **Do Java and non-Java clients share the same semantics?** Test using real XML fixtures rather than relying on DTO field names.
7. **If these rules change later, will partners break?** Assess compatibility before reusing the same namespace or publishing a new version.

Practical guide for update requests:

| Business Requirement | Suggested Representation |
|---|---|
| Field required with a non-empty value | `minOccurs=1`, `nillable=false` with appropriate type facets |
| Field may be omitted | `minOccurs=0` |
| Field may explicitly send nil | `nillable=true` |
| Distinguish "unchanged," "clear," and "set value" | `minOccurs=0`, `nillable=true`, and a mapper preserving presence/nil/value |
| Omitted attribute takes a PSVI default | `xs:attribute use=optional default=...` |
| Empty element takes an XSD default | `xs:element default=...` with suitable type and constraints |
| Value must equal a fixed constant | `fixed=...` with schema validation |

Document this handling explicitly in the contract specification so partners never have to guess from `null` or JAXB annotation names.

## 14. Practice Exercise

A SOAP service exposes `UpdateEmployee`, accepting:

- `employeeId`: required, non-nillable.
- `middleName`: omitted means unchanged; nil means clear; empty string is a value subject to business validation.
- `language`: optional; when sent as an empty element, defaults to `vi`; when omitted, apply the policy "keep current language."
- `source`: optional attribute with fixed value `HR_SYSTEM`.

Write the matching XSD, then craft four XML payloads:

1. Containing only `employeeId`: changes no other fields.
2. With `middleName xsi:nil="true"`: requests clearing the middle name.
3. With `language/>`: takes default `vi` under schema processing.
4. With `source="OTHER"`: must be rejected for violating `fixed`.

Finally, generate JAXB bindings from the XSD and test through a Spring-WS endpoint to verify whether unmarshaling preserves the absent/nil/empty distinction. If not, adjust bindings or mapping before connecting to the domain service.

## 15. Checklist and Key Takeaways

- [ ] Distinguished **absent element**, **empty element**, **nil element**, and **populated element**.
- [ ] Avoided treating `minOccurs=0` as synonymous with `nillable=true`.
- [ ] Avoided applying **attribute** default rules to **elements**.
- [ ] Understood `fixed` as a value constraint, not an optional default hint.
- [ ] Checked XSD types/facets to know whether empty elements are valid.
- [ ] Inspected generated JAXB bindings to see whether presence/nil is preserved or collapsed to `null`.
- [ ] Enabled schema validation at the proper boundary and verified SOAP Fault responses.
- [ ] Tested with XML fixtures representing every state and with independent clients.
- [ ] Assessed impact before changing `minOccurs`, `nillable`, `default`, or `fixed` on published contracts.

**Core takeaway:** XSD distinguishes **structure**, **nil state**, **default values**, and **fixed values**; JAXB does not automatically preserve all of those meanings in domain objects. When building contract-first Spring-WS services, combine schema validation, intentional data mapping, and interoperability testing to keep client and server aligned.

**Self-check question:** Why can `<language/>` resolve to `vi` if the XSD declares `default="vi"`, whereas omitting `language` when `minOccurs="0"` does not synthesize that value? When passing through JAXB, how will you verify and preserve that difference?
