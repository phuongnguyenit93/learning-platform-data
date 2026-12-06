# Null Values, Missing Elements, and Fields with Default Values

A SOAP request may carry a `note` field that is omitted, a `note` element that is present but empty, or a `note` element carrying `xsi:nil="true"`. If the Java application treats all three identically as `null`, the system can silently lose intent that a partner deliberately sent. Conversely, when converting a Java object to XML, a `null` property may be **omitted entirely** or emitted as a **nil element**, depending on the XSD contract and JAXB configuration. This is a common source of interoperability bugs in create and update operations.

This lesson belongs to the **Marshalling and OXM** chapter of the **SPRING_WEB_SERVICES** module. The module focuses on developing **contract-first** SOAP services with Spring Web Services (Spring-WS): designing XSD/WSDL, generating/mapping JAXB models, endpoints and SOAP clients, and handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. Within that chain, this lesson focuses on **missing, `null`, empty, `xsi:nil`, default, and fixed values** across all three layers: **XML Schema**, **Java objects**, and **actual SOAP messages**.

## 1. Distinguishing Four XML States

Suppose the schema defines a `note` element in namespace `urn:example:orders:v1`. Four representations must be distinguished:

~~~xml
<!-- 1. Absent: no note tag at all in the request -->

<!-- 2. Element present, but with empty content -->
<ord:note xmlns:ord="urn:example:orders:v1"/>

<!-- 3. Element explicitly marked nil -->
<ord:note xmlns:ord="urn:example:orders:v1"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:nil="true"/>

<!-- 4. Element with a value -->
<ord:note xmlns:ord="urn:example:orders:v1">Call before delivery</ord:note>
~~~

| State | XML Instance | Common Contract Semantics | Possible Java Representation |
| --- | --- | --- | --- |
| **Absent** (missing) | No `note` element | Sender did not supply this field | `null`, or missing property wrapper |
| **Empty** | `<note/>` or `<note></note>` | Field provided, empty string | `""` if typed as `String` |
| **Nilled** (nil) | `<note xsi:nil="true"/>` | Sender explicitly marks content as nil | `null` paired with "element present" state, e.g., via `JAXBElement` |
| **Value** (has content) | `<note>abc</note>` | Sender passes a value | `"abc"` or the corresponding Java type |

**You cannot arbitrarily treat all four states as identical.** For example, in an update API:

- `note` absent: **keep** the stored note unchanged.
- `note` empty: **set the note to an empty string**.
- `note xsi:nil="true"`: **clear the note** or store `null` in the database.
- `note` with text: **update with the new note**.

These are **illustrative business conventions only**. The XSD defines which states are syntactically valid, while meanings such as "keep unchanged," "clear," or "update" must be documented in the business contract; SOAP and JAXB do not decide them for the application.

## 2. XSD Controls Presence and Nilability Along Two Separate Axes

The two most important attributes are:

- **`minOccurs`**: minimum number of times the element must appear in its declared position. For a local element inside `xs:sequence`, `minOccurs="0"` permits **absence**; when omitted, the default is typically `1`.
- **`nillable`**: whether an element that **is present** may be marked `xsi:nil="true"`. The default is `false`.

They are **independent**: a field can be required to appear while allowing nil, or optional to appear while forbidding nil.

| XSD Declaration | Element Missing | With `xsi:nil="true"` | With Valid Typed Value |
| --- | --- | --- | --- |
| `minOccurs="1" nillable="false"` | Invalid | Invalid | Valid |
| `minOccurs="0" nillable="false"` | Valid | Invalid | Valid |
| `minOccurs="1" nillable="true"` | Invalid | Valid | Valid |
| `minOccurs="0" nillable="true"` | Valid | Valid | Valid |

Beyond this table, **whether an empty element is valid depends on its data type**. `<note/>` can be valid for `xs:string`, whereas `<quantity/>` is typically invalid for `xs:int` without a suitable default. A self-closing tag `<note/>` **is not equivalent** to `<note xsi:nil="true"/>`.

### `xsi:nil` Is an XML Instance Attribute

Schema declaration:

~~~xml
<xs:element name="discountCode"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
~~~

Valid instance example:

~~~xml
<ord:discountCode
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

When `xsi:nil="true"`, the element must have **no element/text content** per XML Schema rules. That does not mean every other attribute is forbidden in all cases: on a compatible complex type, allowed attributes may still appear. Even so, in typical business SOAP payloads, use an empty nil element and avoid adding uncontracted attributes.

Setting `xsi:nil="true"` on an element not declared `nillable="true"` is an XSD error. If the schema specifies `minOccurs="1"`, omitting the element altogether is also an error even if Java allows the property to be `null`.

## 3. Running Example: `OrderUpdateRequest`

A SOAP service receives order update requests. Four fields are chosen to illustrate different constraints:

1. `orderId` required, non-nillable.
2. `note` optional, non-nillable.
3. `discountCode` optional, nillable.
4. `priority` optional with a **default**; attribute `source` has a **default** and `schemaRevision` has **fixed**.

Sample XSD `orders.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="PriorityType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="LOW"/>
            <xs:enumeration value="NORMAL"/>
            <xs:enumeration value="HIGH"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="OrderUpdateRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="note" type="xs:string"
                            minOccurs="0"/>
                <xs:element name="discountCode" type="xs:string"
                            minOccurs="0" nillable="true"/>
                <xs:element name="priority" type="ord:PriorityType"
                            minOccurs="0" default="NORMAL"/>
            </xs:sequence>
            <xs:attribute name="source" type="xs:string"
                          default="WEB"/>
            <xs:attribute name="schemaRevision" type="xs:string"
                          fixed="1"/>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

This schema defines a **global element** `OrderUpdateRequest` in namespace `urn:example:orders:v1`; local elements are qualified due to `elementFormDefault="qualified"`. The two attributes `source` and `schemaRevision` **are not automatically qualified** by `elementFormDefault`; in this example they **have no namespace**, since `attributeFormDefault` defaults to unqualified.

A valid payload:

~~~xml
<ord:OrderUpdateRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    source="MOBILE">
    <ord:orderId>ORD-1024</ord:orderId>
    <ord:note/>
    <ord:discountCode xsi:nil="true"/>
    <ord:priority/>
</ord:OrderUpdateRequest>
~~~

Explanation:

- `note` is **present** and carries an empty string.
- `discountCode` is **present** and nil, distinct from being absent.
- `priority` is **present but empty**; per XML Schema, the default `NORMAL` can be supplied in the normalized post-validation value.
- `source="MOBILE"` has an explicit value, so the default `WEB` does not replace it.
- `schemaRevision` is omitted; per XML Schema attribute default/fixed rules, the fixed value `1` can be supplied in post-validation infoset information.

Being XSD-valid **does not mean** the business data is valid: the application must still verify whether the caller is authorized to update order `ORD-1024`, whether the discount code may be cleared, and whether priority may be edited.

## 4. Element Defaults Differ from Attribute Defaults

This is the boundary most frequently misunderstood.

### 4.1. Element Default: Applies When the Element Is Present but Empty

With the declaration:

~~~xml
<xs:element name="priority" type="ord:PriorityType"
            minOccurs="0" default="NORMAL"/>
~~~

Compare:

| XML in `OrderUpdateRequest` | Permitted by XSD? | Is the Default Applied? |
| --- | --- | --- |
| **`priority` omitted** | Yes, because `minOccurs="0"` | **No.** XSD does not fabricate a missing element |
| `<ord:priority/>` | Yes | **Yes.** The element is present but empty, so default `NORMAL` is used in schema processing |
| `<ord:priority>NORMAL</ord:priority>` | Yes | Not needed because a value is already present |
| `<ord:priority>HIGH</ord:priority>` | Yes | Does not replace `HIGH` with `NORMAL` |
| `<ord:priority>URGENT</ord:priority>` | No | Value is outside the enumeration |
| `<ord:priority xsi:nil="true"/>` | No | `priority` is not declared nillable |

Key point: **`default="NORMAL"` does not mean "if the caller omits the field, the server assumes `NORMAL`" at the XML Schema level.** XSD treats an empty element and a missing element differently. If the application wants a default for an **absent** field, define that policy explicitly in the service or mapper and test with genuinely missing input.

XML Schema defines schema-normalized values (post-validation) rather than necessarily rewriting the literal text in the raw XML document. What value the final JAXB object holds also depends on bindings, unmarshalling behavior, and schema validation setup.

### 4.2. Attribute Default: Applies When the Attribute Is Absent

With the declaration:

~~~xml
<xs:attribute name="source" type="xs:string" default="WEB"/>
~~~

- `source="MOBILE"` → value `MOBILE`.
- Attribute `source` omitted → default value `WEB` in XSD/PSVI processing output.
- `source=""` → empty string **was explicitly provided**, not replaced with `WEB` for this `xs:string` type.

**Difference:** an **element** default applies when the element is **present and empty**; an **attribute** default applies when the attribute is **absent**. Do not apply attribute rules to elements.

### 4.3. `fixed`: A Constrained Value, Not Just a Default Hint

Declaration:

~~~xml
<xs:attribute name="schemaRevision" type="xs:string" fixed="1"/>
~~~

If the attribute is provided, its value must be `"1"`. If omitted, the schema processor can supply the fixed value in post-validation infoset data similarly to an optional attribute default. `schemaRevision="2"` violates the schema.

For an **element** with `fixed`, a present element must carry the fixed value; an empty element may take that value per XML Schema rules. `fixed` also differs from `default` by **forbidding any other value**. Never declare both `default` and `fixed` on the same element or attribute.

### 4.4. `xsi:nil` Does Not Trigger Defaults

A nilled element means its content is explicitly marked nil; **it is not treated as an empty element to apply a default**. Furthermore, an element with a fixed value cannot be nilled per XSD rules. If you need an "unknown" state alongside a default priority, model it explicitly in the schema instead of abusing `xsi:nil` expecting the default to kick in.

## 5. How JAXB/OXM Maps XML States to Java

**Marshalling** converts object → XML; **unmarshalling** converts XML → object. **OXM** (Object/XML Mapping) in Spring provides abstractions such as `Marshaller` and `Unmarshaller`; `Jaxb2Marshaller` is an implementation backed by JAXB.

~~~mermaid
flowchart LR
    XML["SOAP Body payload<br/>XML instance"] -->|"unmarshal"| J["JAXB model<br/>String / enum / JAXBElement"]
    J -->|"application mapping"| D["DTO / domain state"]
    D -->|"response mapping"| R["JAXB response model"]
    R -->|"marshal"| OUT["SOAP Body response"]
    XSD["XSD<br/>minOccurs, nillable,<br/>default, fixed"] -.-> XML
    XSD -.-> OUT
~~~

Java `null` alone only means "no object reference." It **does not inherently indicate** whether an XML element was omitted or appeared with `xsi:nil="true"`. For `String`, a property can hold both `null` and `""`, yet still cannot distinguish all three absent/nil/empty states without extra metadata.

### 5.1. Common Ways JAXB Represents Properties

| Java Model | Information Preserved | Limitation |
| --- | --- | --- |
| `String note` | `null` vs. `""` vs. text value | `null` alone cannot separate absent from nil |
| `Integer quantity` | `null` vs. an integer | Cannot distinguish nil from absent by itself |
| `int quantity` | Always holds a Java int | Cannot represent null; primitive default `0` can mask absence |
| `JAXBElement<String> discountCode` | Wrapper **present or null**, `isNil()`, and `getValue()` | Must manage QName and element declaration properly |
| Optional flags/custom adapter model | Explicitly tracks `present`, `nil`, `value` | Requires explicit mapping code and business conventions |

**XJC does not generate the exact same Java shape for every XSD.** For example, optional + nillable is often represented as `JAXBElement<T>`, though the schema, global vs. local declarations, external bindings, and tool version determine the generated class. Always inspect the generated `ObjectFactory` and annotations rather than guessing.

### 5.2. `JAXBElement<T>` Preserves Element Identity and State

`JAXBElement<T>` carries:

- `QName name`: which namespace/local name the element belongs to.
- `declaredType` and `scope`: element type and declaration scope.
- `value`: content value; may be `null`.
- `isNil()`: nil content state.

With a generated property of type `JAXBElement<String>`, you can inspect:

~~~java
JAXBElement<String> code = request.getDiscountCode();

if (code == null) {
    // No wrapper: element is absent under this binding.
} else if (code.isNil()) {
    // Element was present with xsi:nil="true".
} else if (code.getValue().isEmpty()) {
    // Element is present with an empty String.
} else {
    // Element is present with non-empty text.
    String actualCode = code.getValue();
}
~~~

This works only when **the generated getter actually returns `JAXBElement<String>`** and the data conforms to the contract. According to the `JAXBElement` API, if `getValue()==null` then `isNil()` is true; on certain complex types, a nilled element can still retain attributes per JAXB rules. Therefore, check `isNil()` rather than conflating a null wrapper with a null value.

To construct outbound messages, typically use the factory methods in XJC-generated `ObjectFactory`, rather than manually constructing a `QName` with a mismatched scope. Conceptual code:

~~~java
// Illustrative only. Exact factory names depend on XSD and XJC.
ObjectFactory factory = new ObjectFactory();

request.setDiscountCode(null); // Omit the element (absent).

request.setDiscountCode(
    factory.createOrderUpdateRequestDiscountCode(null)
); // Element present, nil.

request.setDiscountCode(
    factory.createOrderUpdateRequestDiscountCode("")
); // Element present, empty string.
~~~

The hypothetical factory method exists only if XJC generates that property shape; never hand-edit generated classes to force a specific method name. Verify marshalled XML—especially `xmlns`, `xsi:nil`, and `xs:sequence` order.

### 5.3. `@XmlElement` and Annotation Limitations

Inside XJC-generated Java classes, you may see:

~~~java
// Illustrative annotation snippets, not fixed generated output.
@XmlElement(name = "orderId", required = true)
protected String orderId;

@XmlElement(name = "note")
protected String note;

@XmlElement(name = "priority", defaultValue = "NORMAL")
protected PriorityType priority;
~~~

`@XmlElement.required` and `nillable` describe binding/schema metadata. They **do not replace an XSD validator** during marshalling/unmarshalling. Having `required=true`, for example, does not cause a Java setter to throw if you pass `null`.

`@XmlElement(defaultValue="NORMAL")` captures the element's default metadata for JAXB. It **is not equivalent** to initializing a Java field with `= PriorityType.NORMAL`, nor does it guarantee every absent-input handling path synthesizes an element or Java value. Test **absent** XML and **empty-tag** XML separately.

## 6. Marshalling: What XML Does Java `null` Produce?

You cannot answer accurately from `null` alone. You need the **element declaration + annotation + wrapper + marshaller configuration**.

| Java Property Before Marshalling | Typical Binding | XML Usually Emitted | What to Verify |
| --- | --- | --- | --- |
| `note = null` | Optional, `nillable=false` | No `note` element | Matches keep-unchanged rule? |
| `note = ""` | Optional `String` | `<note/>` or empty open/close tag | Distinguished from absent? |
| `discountCode = null` | `JAXBElement` property | No element emitted | Null wrapper means absent? |
| `discountCode` wrapper, `isNil=true` | Optional and nillable | `<discountCode xsi:nil="true"/>` | XSD allows nillable and client handles nil? |
| `discountCode` wrapper holding `""` | String, non-nil | `<discountCode/>` | Not turned into nil? |
| `priority = null` | Optional, non-nillable | Element usually omitted | Not confused with `NORMAL` default |
| `priority = NORMAL` | Populated enum | `<priority>NORMAL</priority>` | Valid namespace, sequence, and enum lexical value? |

"Usually" in this table reflects common behavior, **not a substitute for testing with your actual JAXB provider**. In particular, if a class places `@XmlElement(nillable=true)` directly on a nullable property, the marshaller may emit a **nil element** instead of omitting it. The difference between a plain `String` property and a `JAXBElement<String>` property is significant.

### How Can Valid Java Code Marshal XSD-Invalid XML?

Consider the schema:

~~~xml
<xs:element name="orderId" type="xs:string"
            minOccurs="1" nillable="false"/>
~~~

With a generated Java class exposing `setOrderId(null)`, many JAXB runtimes **do not block `null` at setter time**. If the marshaller omits `orderId`, the emitted XML violates the XSD. Therefore, validate outbound XML and test negative cases—especially when sending requests to partners running strict validators.

Additionally, **Java primitive defaults** can hide missing values:

~~~java
private int quantity; // Java default value is 0.
~~~

If incoming XML omits `quantity` and the binding uses a primitive, the Java object holds `0` with no way to tell whether the sender passed `0` or omitted the element. XJC typically uses boxed wrapper types for optional primitives, though you should always inspect the generated class. For field-level update APIs, use a model that explicitly preserves presence when needed.

## 7. Unmarshalling: Empty, Missing, Nil, and Default XML in Java

Never assume unmarshalling and schema validation are the same step. **An unmarshaller can turn XML into objects without checking all XSD constraints.** Conversely, a schema validator proves XML conforms to the schema, yet has no business awareness of what each field means.

Four distinct request examples:

~~~xml
<!-- A: discountCode absent -->
<ord:OrderUpdateRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1024</ord:orderId>
</ord:OrderUpdateRequest>
~~~

~~~xml
<!-- B: discountCode present but empty -->
<ord:OrderUpdateRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1024</ord:orderId>
    <ord:discountCode/>
</ord:OrderUpdateRequest>
~~~

~~~xml
<!-- C: discountCode nil -->
<ord:OrderUpdateRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <ord:orderId>ORD-1024</ord:orderId>
    <ord:discountCode xsi:nil="true"/>
</ord:OrderUpdateRequest>
~~~

~~~xml
<!-- D: discountCode with value -->
<ord:OrderUpdateRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1024</ord:orderId>
    <ord:discountCode>WELCOME</ord:discountCode>
</ord:OrderUpdateRequest>
~~~

If the generated property is `JAXBElement<String>`, a suitable binding preserves all four states A/B/C/D. If JAXB uses a plain `String` property, states A and C may both collapse into `null`. Business correctness depends on **choosing a binding that preserves all necessary information**.

### At Which Stage Are Default Values Applied?

Distinguish three layers:

1. **XSD schema processing:** defines element/attribute defaults for post-validation values (PSVI), with distinct rules for absent vs. empty.
2. **JAXB binding/runtime:** may use metadata like `@XmlElement(defaultValue)` and provider mapping rules to assign Java values in supported cases; actual effects depend on configuration and source type.
3. **Business defaulting:** application-defined rules such as "if priority is omitted on create, set `NORMAL`" or "if omitted on update, keep existing priority."

Never replace (3) with a vague hope that (1) or (2) populated every default. This is especially hazardous in **partial updates**, where absence means "leave this field untouched."

## 8. JAXB Validation and Spring OXM

In Spring, `Jaxb2Marshaller` is used on both SOAP endpoints and SOAP clients. A minimal setup:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class XmlMappingConfig {
    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.orders.v1");
        marshaller.setSchema(new ClassPathResource("xsd/orders.xsd"));
        return marshaller;
    }
}
~~~

Assume `org.example.orders.v1` is the actual XSD-generated JAXB package and `orders.xsd` can be loaded along with all dependent schemas. `setSchema(...)` wires the schema into Spring's JAXB marshaller/unmarshaller configuration; test with your exact version and call flow to confirm validation behaves as expected. If the schema uses `xs:include`/`xs:import`, ensure resolvers and import paths are valid without allowing arbitrary untrusted resource access.

At the SOAP message layer, Spring-WS also provides **`PayloadValidatingInterceptor`** to validate request/response payloads against an XSD when configured. These two checks sit at **different points**; avoid enabling both redundantly without accounting for performance and error-format consistency.

### XML Schema Validates, JAXB Converts, Service Decides Business Logic

~~~mermaid
flowchart TD
    A["SOAP Body<br/>XML request"] --> B["SOAP/WS-Security checks<br/>per configuration"]
    B --> C["XSD validation<br/>minOccurs, nillable, default/fixed"]
    C --> D["JAXB unmarshal<br/>Java property / JAXBElement"]
    D --> E["Adapter maps state<br/>absent / nil / empty / value"]
    E --> F["Domain logic<br/>keep / clear / update"]
    F --> G["JAXB marshal response"]
    G --> H["Outbound XSD check<br/>if configured"]
    H --> I["SOAP response / Fault"]
~~~

This is a **responsibility diagram**, not a promise of an immutable interceptor order for every Spring-WS deployment. In systems using WS-Security, signature verification, decryption, timestamp checks, and validation timing must be designed per the actual security policy.

### Example Mapping an Update While Preserving State

Instead of passing a nullable `String discountCode` into the domain service and hoping it guesses right:

~~~java
public sealed interface FieldUpdate<T>
        permits FieldUpdate.Unspecified, FieldUpdate.Clear, FieldUpdate.Set {

    record Unspecified<T>() implements FieldUpdate<T> {}
    record Clear<T>() implements FieldUpdate<T> {}
    record Set<T>(T value) implements FieldUpdate<T> {}
}
~~~

This example uses **Java 17+**; on older Java versions, use an enum plus a standard DTO. An adapter reads `JAXBElement<String>` and maps it to one of three intents:

~~~java
static FieldUpdate<String> mapDiscount(JAXBElement<String> element) {
    if (element == null) {
        return new FieldUpdate.Unspecified<>();
    }
    if (element.isNil()) {
        return new FieldUpdate.Clear<>();
    }
    return new FieldUpdate.Set<>(element.getValue());
}
~~~

Here `Set<>("")` means **set to an empty string**; determine in business rules whether an empty discount code is allowed. If not, the service/validator should reject it with a contract/business error instead of silently turning `""` into nil.

**When is this worthwhile?** For operations with partial-update or patch semantics, separating "not sent," "clear," and "set value" is especially valuable. For a simple read request where all required fields are mandatory, the Java model can be simpler.

## 9. Java-Side Default Values Do Not Change the XML Contract

Sometimes developers write:

~~~java
private PriorityType priority = PriorityType.NORMAL;
~~~

If this is a generated class, the edit will be lost on the next XJC run. Moreover, a Java field initializer can cause XML missing `priority` to appear as `NORMAL` on the unmarshalled object even though the XSD **never inserts missing elements**. That might be desired for a create operation, yet break a partial update.

Likewise, constructors, builders, Jackson defaults, or database defaults **do not automatically become XML Schema defaults**. Document each defaulting layer separately:

| Layer | Example | Modifies Incoming Raw XML? |
| --- | --- | --- |
| **XSD element default** | `priority default="NORMAL"` | Applies to present-but-empty elements in schema processing; never adds missing elements |
| **XSD attribute default** | `source default="WEB"` | Post-validation value when attribute is absent; does not rewrite literal input |
| **JAXB annotation/binding** | `@XmlElement(defaultValue="NORMAL")` | Guides runtime mapping; verify actual output |
| **Java initializer** | `priority = NORMAL` | Java object state; does not change XSD |
| **Business default** | "Omitted priority → `NORMAL` on order creation" | Business rule requiring its own tests |
| **Database default** | Column default | Applies only on persistence operations, does not define SOAP requests |

To prevent implicit mismatches between systems, answer three questions for every field with a default: **does the default apply on absent, empty, or both?**; **does it happen on the client, server, or database?**; **is that value echoed back in the response?**

## 10. SOAP Endpoints and SOAP Faults on Missing Data

Spring-WS typically routes endpoints by the root QName of the SOAP Body:

~~~java
@Endpoint
public class OrderUpdateEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderService service;

    public OrderUpdateEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "OrderUpdateRequest")
    @ResponsePayload
    public OrderUpdateResponse update(
            @RequestPayload OrderUpdateRequest request) {
        // Adapter separates absent, nil, and empty before calling domain.
        return service.applyUpdate(request);
    }
}
~~~

This illustrates an endpoint assuming JAXB classes `OrderUpdateRequest` and `OrderUpdateResponse`, service, imports, and Spring-WS config exist. Never equate an **empty SOAP Body / missing root** with a **missing optional child field**: a missing root can prevent endpoint dispatch altogether, whereas a missing child field is evaluated against the XSD and business logic.

Classify invalid inputs cleanly:

| Request | Typical Error Classification |
| --- | --- |
| Missing required `orderId` | XSD validation error |
| `discountCode xsi:nil="true"` when permitted by schema | Not an XSD error; business logic may clear the field |
| `note xsi:nil="true"` when `nillable=false` | XSD validation error |
| `priority=URGENT` outside enum | XSD validation error |
| `priority` omitted in partial update | Schema-valid; application defines keep vs. default |
| SOAP Body has unsupported root QName | Dispatch/contract error at the SOAP endpoint layer |

In SOAP services, appropriate exceptions should be translated into a **SOAP Fault** via a Spring-WS exception resolver or interceptor according to the SOAP version and contract policy. Never return a raw Java stack trace or a non-SOAP JSON error body to a SOAP client.

**SOAP Faults and schema errors are not synonymous:** an XSD-valid request can still be rejected for authorization, business rules, or WS-Security. When reporting faults, withhold internal details while returning structured error codes defined in the agreed contract.

## 11. Testing Every State Instead of Only One Happy Path

A "marshal then unmarshal equals original" round-trip test is helpful yet **insufficient**: if both directions drop the distinction between absent and nil, the test still passes. Write tests against **fixed XML inputs** asserting Java state, and separately test Java → XML output.

### Recommended Test Matrix

| Scenario | XML or Java Input | Expected Outcome |
| --- | --- | --- |
| Required field with value | `<orderId>ORD-1024</orderId>` | PASS XSD; Java receives ID |
| Required field missing | No `orderId` | FAIL XSD when validation enabled |
| Optional non-nillable missing | No `note` | PASS; mapper detects absent |
| Optional non-nillable empty | `<note/>` | PASS if `xs:string`; Java receives `""` |
| Optional non-nillable marked nil | `<note xsi:nil="true"/>` | FAIL XSD |
| Optional + nillable missing | No `discountCode` | PASS; wrapper absent per binding |
| Optional + nillable empty | `<discountCode/>` | PASS; must be distinct from nil |
| Optional + nillable nil | `<discountCode xsi:nil="true"/>` | PASS; wrapper nil per binding |
| Optional + nillable with value | `<discountCode>WELCOME</discountCode>` | PASS; Java preserves text |
| Element with default absent | No `priority` | PASS; XSD **does not add element** |
| Element with default empty | `<priority/>` | Default `NORMAL` per XSD; verify actual JAXB mapping |
| Element with default valid value | `<priority>HIGH</priority>` | Preserves `HIGH` |
| Attribute with default absent | No `source` | Default `WEB` in schema processing; verify JAXB |
| Attribute with fixed wrong value | `schemaRevision="2"` | FAIL XSD |
| Wrong namespace | `<priority>` outside `urn:example:orders:v1` | FAIL XSD or fails to map |

### Spring-WS Testing Tips

- **`MockWebServiceClient`** verifies the SOAP endpoint receives fixed XML and returns the right payload/Fault, especially when required fields are omitted.
- **`MockWebServiceServer`** verifies the SOAP client using `WebServiceTemplate` marshals XML distinguishing absent/nil/empty and handles responses cleanly.
- For **`Jaxb2Marshaller`** setups, write dedicated tests with schema validation both enabled and disabled to verify exact behavior; never confuse a validating runtime with a bare unmarshalling runtime.
- For XSDs using `xs:include`/`xs:import`, run tests against packaged artifacts to ensure schema dependencies resolve cleanly.
- When integrating with .NET, ESB, or standalone SOAP tools, test with the published WSDL/XSD and these exact XML samples to confirm both sides interpret them identically.

### Inspecting XML Structurally

Never just string-compare `"<note/>"` against `"<note></note>"`: both represent the same empty element. Nor does changing prefix `ord` to `o` change the QName if the namespace URI stays constant. Assert using namespace-aware XML parsers, XSD validation, and checks on nil/element presence state.

SOAP signature tests specifically must follow chosen canonicalization standards and security policies; never replace WS-Security testing with plain XML string comparisons.

## 12. Pitfalls When Evolving Contracts

Changing a single Java annotation is not enough to keep older clients compatible. In contract-first development, consider **XSD, generated JAXB, WSDL, and wire XML**.

| XSD Change | Risk | Action Required |
| --- | --- | --- |
| `minOccurs="1"` → `0` | Client/server disagree on absence semantics | Test missing inputs and business defaults |
| `nillable="false"` → `true` | Older receivers may fail to handle nil | Test legacy SOAP clients and define clear semantics |
| `nillable="true"` → `false` | Previously valid nil payloads become errors | Evaluate as a breaking change |
| Adding `default="NORMAL"` | Empty element inputs acquire new semantics | Compare absent/empty with and without validation |
| Changing attribute default | Post-validation value shifts when attribute is omitted | Test client behavior and configurations |
| Changing type `String` → `Integer` | Empty string is no longer valid | Test serialization and error handling |
| Changing namespace v1 → v2 | Payload QName changes | Update WSDL, JAXB bindings, endpoint mappings, versioning |
| Changing `fixed` or enum values | Previously accepted values may now be rejected | Test against deployed clients |

In particular, **adding an optional field** is not automatically safe if receivers run strict schema validation or generated bindings that reject unknown elements. Test with real clients before declaring a change backward-compatible.

## 13. XML Security and WS-Security When Handling Null/Nil

Nil flags and XML attributes are **external untrusted input**, not evidence that a request is authenticated.

- XML parsers/unmarshallers must process untrusted input with size bounds, element count limits, and **XXE/DTD or external entity** protections. XSD validation does not replace resource limits.
- With **WS-Security**, the SOAP Body may lie inside the signed scope. Changing `<note/>` to `<note xsi:nil="true"/>` or injecting default elements **after signing** can invalidate the signature.
- When a service verifies signatures before unmarshalling, preserve the exact processing order required by the WS-Security policy: headers, timestamps, tokens, signatures, decryption, and payload validation per config.
- **TLS/mTLS** protects/authenticates the transport connection, while WS-Security protects messages per policy. Certificates do not define the semantics of `null` or `xsi:nil`.
- Avoid logging full SOAP payloads containing sensitive data solely to debug "missing vs. nil." Log element names, QNames, presence/nil flags, and sanitized error codes per operational policy.

Whenever XML middleware auto-fills defaults or normalizes payloads, know whether it is operating on a **signed** or unsigned message. Never apply arbitrary XML transformations to "fix" a broken signature.

## 14. Common Misconceptions

1. **"Java `null` always means the element is absent."** False: the marshaller may emit `xsi:nil="true"` depending on bindings.
2. **"`<tag/>` and `<tag xsi:nil="true"/>` are identical."** False: one has empty content, the other asserts nil.
3. **"`minOccurs=0` means nil is allowed."** False: `minOccurs` only governs presence; `nillable` governs nil.
4. **"`nillable=true` means the element can be omitted."** False: if `minOccurs=1`, the element must still appear.
5. **"An element default automatically inserts missing elements."** False at the XSD level: element defaults apply when the element is **present and empty**.
6. **"Attribute defaults only apply when the attribute is empty."** False: attribute defaults apply when the **attribute is absent**.
7. **"Having `@XmlElement(required=true)` is enough to validate XML."** False: explicit schema validation and tests are still required.
8. **"`JAXBElement<String>` just wraps a String with no benefit."** False: the wrapper preserves element QName/scope and nil state.
9. **"All generated classes share identical annotations."** False: XJC, global/local XSD declarations, and custom bindings shape the Java model.
10. **"JAXB automatically generates a SOAP Fault when a Java field is null."** False: Faults belong to the SOAP stack, exception handling, and service policy; JAXB primarily maps XML.

## 15. Self-Check Practice

Using the `OrderUpdateRequest` XSD from section 3:

1. Write four XML requests showing `discountCode` as absent, empty, nil, and `"WELCOME"`. Verify all four validate against the schema.
2. Try `note xsi:nil="true"` and explain why the schema rejects it even though Java `String note` accepts `null`.
3. Remove `orderId`, then marshal/unmarshal with and without schema validation. Explain why successfully instantiating a Java object does not prove the XML satisfies the contract.
4. Compare `<priority/>`, `<priority>HIGH</priority>`, and omitted `priority`. Predict when the XSD default applies and inspect the actual Java object produced by your JAXB provider.
5. Test `source=""` versus omitting `source` in the XML. Observe the difference with the `WEB` attribute default.
6. Set `schemaRevision="2"` and explain the `fixed="1"` rule.
7. Generate JAXB classes from the XSD, inspect `ObjectFactory`/`package-info.java`, and check how `discountCode` is bound. Write an adapter distinguishing absent/nil/empty.
8. Send these payloads through `MockWebServiceClient`, configure schema validation in Spring-WS, and check responses/Faults and how the domain updates the order.
9. Replace a nil element with an empty element **after the SOAP Body is signed** in a WS-Security test; explain the impact on the signature and why you must not do that.

## 16. Principles for Real-World Projects

For a stable SOAP contract, clarify **three independent decisions** for every field:

| Question | Which Layer Decides? |
| --- | --- |
| Can the element be absent, empty, or nil? | **XSD**: `minOccurs`, `nillable`, `type`, `default`/`fixed` |
| How is that state mapped to Java? | **JAXB/XJC and Spring OXM**: properties, `JAXBElement`, annotations, validation |
| What do absent, empty, and nil mean for business data? | **Application/domain contract**: keep unchanged, clear, set empty string, apply default |

**Conclusion:** In marshalling and OXM, Java `null` is not enough to express every XML state. **Missing elements**, **empty elements**, **nil elements**, and **populated elements** must be designed, mapped, and tested separately. `minOccurs` and `nillable` govern two different axes; element defaults differ from attribute defaults; JAXB converts data without replacing schema validation or business rules. Separating these layers cleanly keeps **SPRING_WEB_SERVICES** services safe from data loss, ensures proper SOAP Faults, preserves WS-Security integrity, and maintains solid compatibility with enterprise clients.

### Authoritative References

- [W3C XML Schema 1.1 – Structures](https://www.w3.org/TR/xmlschema11-1/): definitions of nilled elements, value constraints, default/fixed, and validation.
- [Jakarta XML Binding Specification – Binding XML Schema](https://github.com/jakartaee/jaxb-api/blob/main/spec/src/main/asciidoc/ch06-binding_xml_schema.adoc): rules linking XSD element declarations to generated properties/annotations.
- [Jakarta XML Binding API – JAXBElement](https://javadoc.io/static/jakarta.xml.bind/jakarta.xml.bind-api/3.0.1/jakarta/xml/bind/JAXBElement.html): `getValue()`, `isNil()`, QName, and scope.
- [Jakarta XML Binding API – XmlElement](https://javadoc.io/static/jakarta.xml.bind/jakarta.xml.bind-api/4.0.5/jakarta/xml/bind/annotation/XmlElement.html): `required`, `nillable`, and `defaultValue`.
