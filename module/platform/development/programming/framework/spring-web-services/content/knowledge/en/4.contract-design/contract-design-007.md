# Specifying Required Fields, Missing Values, and Default Semantics

In a SOAP service, the question "is this field required?" cannot be answered simply by looking at whether a Java property carries `@NotNull`. Both systems must agree directly in the **XML/XSD contract**: which elements must appear, which may be omitted, whether empty values are valid, when `xsi:nil` is allowed, and what the server understands when a field is omitted.

This is a core topic of the **Contract Design** chapter in Spring Web Services (Spring-WS). With **contract-first**, the integration team designs XSD and WSDL first, then maps JAXB to implement endpoints and SOAP clients. If the semantics of missing fields or default values are ambiguous, Java, .NET, and enterprise clients can send equally valid XML yet interpret business meaning differently. Such discrepancies also affect SOAP Faults, schema-validating interceptors, WS-Security policies, and compatibility tests.

## 1. A Field Has More States Than "Has Value" and "Null"

Consider an order creation request with a `deliveryNote` field. The four messages below can express four distinct meanings:

**1. Element completely absent:**

```xml
<ord:CreateOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:customerId>C102</ord:customerId>
</ord:CreateOrderRequest>
```

**2. Element present with empty content:**

```xml
<ord:deliveryNote/>
```

Content-equivalent to `<ord:deliveryNote></ord:deliveryNote>`; this **differs** from omitting the `deliveryNote` element.

**3. Element present and marked nil:**

```xml
<ord:deliveryNote xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                  xsi:nil="true"/>
```

This is how XML Schema expresses an intentional *nil*. It is valid only if the corresponding element is declared `nillable="true"`; an `xsi:nil="true"` element must have empty content.

**4. Element with a concrete value:**

```xml
<ord:deliveryNote>Deliver during business hours</ord:deliveryNote>
```

In SOAP, these elements sit inside the `soap:Body` payload. The SOAP Envelope itself does not decide which fields are required, optional, or nillable; those constraints are typically defined in **XSD**, while business interpretation must be stated explicitly in the integration contract.

| Wire State | XML Marker | Equivalent to Java `null`? |
| --- | --- | --- |
| **Absent** | Element omitted | Often maps to `null`, which loses whether the client deliberately omitted it |
| **Empty** | `<ord:deliveryNote/>` | Can be string `""` if type and binding allow |
| **Nil** | `xsi:nil="true"` | May map to `null` or a `JAXBElement` marked nil |
| **Value** | Valid content | Maps to the corresponding Java type value |

**Principle:** `absent`, `empty`, `nil`, and *normal values* are XML states that must be considered separately. Whether they are permitted and whether they carry distinct meanings is a contract design decision.

## 2. XSD Defines Required Fields with `minOccurs` and `maxOccurs`

For a local element inside `xs:sequence`, two key attributes are:

- `minOccurs`: minimum number of occurrences. Defaults to **1**.
- `maxOccurs`: maximum number of occurrences. Defaults to **1**; may be `unbounded` for lists.

| Element Declaration | Occurrence Meaning |
| --- | --- |
| `<xs:element name="id" type="xs:string"/>` | Required, appears exactly once |
| `<xs:element name="note" type="xs:string" minOccurs="0"/>` | May be absent; at most once |
| `<xs:element name="item" type="xs:string" minOccurs="1" maxOccurs="unbounded"/>` | List with at least one item |
| `<xs:element name="tag" type="xs:string" minOccurs="0" maxOccurs="unbounded"/>` | List that may be empty |

For **global** elements declared directly under `xs:schema`, `minOccurs/maxOccurs` are not placed there; occurrence constraints belong at the **usage site inside a parent element's content model**, such as `xs:element ref="tns:Code" minOccurs="0"`.

An element appearing once is not guaranteed to carry usable data. Standard `xs:string`, for instance, permits an empty string. If `customerId` must contain meaningful characters, the contract must add data-type constraints such as `minLength` and whitespace rules.

### Example XSD: Order Creation Request

Suppose the agreed business rules are:

| Field | Contract Intent |
| --- | --- |
| `customerId` | Required, must not be empty or whitespace-only |
| `couponCode` | May be omitted; if sent, must be a valid code, not empty or nil |
| `deliveryNote` | May be omitted, sent empty, or sent as `xsi:nil` |
| `priority` | May be omitted; business default is `NORMAL`; accepts only `NORMAL` or `EXPRESS` |
| `giftWrap` | May be omitted; application interprets absence as `false` |

Concrete XSD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="NonBlankText">
        <xs:restriction base="xs:token">
            <xs:minLength value="1"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="Priority">
        <xs:restriction base="xs:string">
            <xs:enumeration value="NORMAL"/>
            <xs:enumeration value="EXPRESS"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="CreateOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="customerId"
                            type="tns:NonBlankText"/>

                <xs:element name="couponCode"
                            type="tns:NonBlankText"
                            minOccurs="0"/>

                <xs:element name="deliveryNote"
                            type="xs:string"
                            minOccurs="0"
                            nillable="true"/>

                <xs:element name="priority"
                            type="tns:Priority"
                            minOccurs="0"
                            default="NORMAL"/>

                <xs:element name="giftWrap"
                            type="xs:boolean"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Notable details:

1. `customerId` has `minOccurs=1` and `maxOccurs=1` by default. `xs:token` normalizes whitespace by *collapsing*; combined with `minLength=1`, it rejects empty or whitespace-only strings after normalization.
2. `couponCode` has `minOccurs=0`, meaning **omission is allowed**. Sending `<ord:couponCode/>` is still invalid due to `NonBlankText`.
3. `deliveryNote` has both `minOccurs=0` and `nillable=true`. The two attributes serve **two independent purposes**: allowing *absence* and allowing *presence as nil*.
4. `priority` has both `minOccurs=0` and `default="NORMAL"`. This requires understanding exact **XSD default semantics**, covered next.
5. `giftWrap` is `xs:boolean`. An empty string is not a valid boolean; `false`, `0`, `true`, and `1` are valid lexical forms per XML Schema.
6. `elementFormDefault="qualified"` requires local elements in the payload to belong to namespace `https://example.com/orders/v1`; matching local names alone is not enough.

## 3. `minOccurs`, `nillable`, and Value Validation Are Three Independent Dimensions

**`minOccurs="0"` does not automatically permit `xsi:nil`.** Likewise, **`nillable="true"` does not make an element optional**. Consider an `amount` field of type `xs:decimal`:

| Declaration | Omit Element | `<amount/>` | `<amount xsi:nil="true"/>` | `<amount>10.50</amount>` |
| --- | --- | --- | --- | --- |
| `minOccurs="1" nillable="false"` | Invalid | Invalid | Invalid | Valid |
| `minOccurs="0" nillable="false"` | Valid | Invalid | Invalid | Valid |
| `minOccurs="1" nillable="true"` | Invalid | Invalid | Valid | Valid |
| `minOccurs="0" nillable="true"` | Valid | Invalid | Valid | Valid |

This table assumes `amount` has type `xs:decimal`, **no `default` attribute**, appears in a valid content model, and `xsi` namespace is declared. For `xs:string`, an empty element can be valid; for types restricted with `minLength`, `pattern`, or `enumeration`, validity depends on those facets.

Example of a required yet nillable element:

```xml
<xs:element name="taxNumber"
            type="xs:string"
            minOccurs="1"
            nillable="true"/>
```

The client **must send the `taxNumber` element**, yet may send `xsi:nil="true"` when no tax number is available yet. If the business needs to distinguish "information unknown" from "explicitly provided empty string", this can be an intentional design. Conversely, if `taxNumber` need not appear on every request, `minOccurs=0` is the right constraint.

When `xsi:nil="true"`, the element must contain no text content and no child elements. `<amount xsi:nil="true">10</amount>` is invalid, even if the schema permits nil.

### Do Not Conflate Kinds of "Empty"

| XML | XSD Type | Notes |
| --- | --- | --- |
| `<name/>` | `xs:string` | Can be valid as an empty string value |
| `<name>   </name>` | `xs:string` | Typically preserves whitespace |
| `<name>   </name>` | `xs:token` + `minLength=1` | Collapses whitespace to empty, so invalid |
| `<count/>` | `xs:int` | Invalid unless a matching default value applies |
| `<count>0</count>` | `xs:int` | Valid, equals **0**, not "missing" |
| `<enabled>false</enabled>` | `xs:boolean` | Explicit **false** value, not "missing" |

For monetary amounts, avoid using `0` as a sentinel for "no data" when `0` is a valid business amount. XML/SOAP has no universal convention treating empty strings, zero, and `xsi:nil` identically as "not provided."

## 4. `default` in XSD: Exact Effects and Common Misconceptions

In XSD, an element can carry a `default` constraint:

```xml
<xs:element name="priority"
            type="tns:Priority"
            minOccurs="0"
            default="NORMAL"/>
```

Key behavior of **element defaults**:

- **Element present but empty**: when its content type allows it and a schema validator processes it, the default value `NORMAL` is supplied in the *post-schema-validation infoset* (PSVI).
- **Element completely absent**: XSD **does not synthesize a missing `priority` element** merely because `default` is declared. If the contract wants omitting `priority` to mean `NORMAL`, that is a **business rule** to document and implement on the server.
- **Element with an explicit value**: the valid supplied value is used as-is; `default` does not overwrite it.
- **Element with `xsi:nil="true"`**: valid only if `nillable=true`, and nil is not equivalent to applying the default value.

| Request Fragment | Schema Constraint on `priority` | Interpretation |
| --- | --- | --- |
| No `priority` | `minOccurs=0` | XSD permits absence; **business logic** decides fallback `NORMAL` |
| `<ord:priority/>` | `default="NORMAL"` | Validator supplies default value at schema level when validating appropriately |
| `<ord:priority>EXPRESS</ord:priority>` | Valid enum value | Uses `EXPRESS` |
| `<ord:priority>UNKNOWN</ord:priority>` | Not in enum | Invalid per XSD |
| `<ord:priority xsi:nil="true"/>` | `nillable` defaults to `false` | Invalid |

> **Common pitfall:** Never expect that writing `default="NORMAL"` in XSD causes JAXB or a Java application to auto-fill `NORMAL` for every `null` field. Behavior depends on whether the parser runs schema validation, JAXB bindings, and application logic.

### Element Defaults Differ from Attribute Defaults

For an **XML attribute**, a default declaration typically applies when the attribute is *absent* during schema validation:

```xml
<xs:complexType name="OrderOptions">
    <xs:attribute name="channel"
                  type="xs:string"
                  default="WEB"/>
</xs:complexType>
```

Assuming `OrderOptions` types an element, when an instance omits the `channel` attribute, post-validation infoset processing can supply `WEB`. Unlike *element* defaults, *attribute* defaults apply when the attribute is omitted. Attributes use `use="required"` or `use="optional"`, **not `minOccurs`**.

Because WSDL/XSD is consumed across diverse toolchains, do not hinge business correctness on whether a particular client reads defaults from the PSVI.

### `fixed` Differs from `default`

```xml
<xs:element name="schemaVersion"
            type="xs:string"
            fixed="1"/>
```

`fixed="1"` expresses a value constraint: if the element appears with an explicit value, that value must be `1`; any other value is invalid. It is not merely a hint. For elements, when an empty element appears, the fixed value can also apply during schema validation; if the element is optional, `fixed` does not mean the validator inserts a missing element. Never combine `default` and `fixed` on the same declaration.

## 5. Defining Business Semantics with a Clear State Table

XSD defines *valid syntax*; it cannot dictate full business intent. Consider `deliveryNote`:

- On order creation, **absent** may mean "no note provided"; **empty** may mean "note explicitly set to empty string"; **nil** may mean "unknown/no note."
- On order update, **absent** is often chosen to mean "keep existing value"; **nil** may mean "clear stored value"; **empty** may mean "set to empty string."

No universal SOAP standard dictates *keep*, *clear*, and *set empty* for update operations. Parties must document it in the operation spec. When distinguishing them is unnecessary, simplify the contract and disallow unused states.

Example of **business conventions agreed upon by the integration team** for `CreateOrder`:

| Field | Absent | Empty | `xsi:nil` | Has Value |
| --- | --- | --- | --- | --- |
| `customerId` | Schema error | Schema error | Schema error | Non-blank customer ID |
| `couponCode` | Do not apply coupon | Schema error | Schema error | Look up and apply coupon |
| `deliveryNote` | No note provided | Explicit empty string | Explicit nil value | Save note string |
| `priority` | Apply business default `NORMAL` | XSD default `NORMAL` if validation supplies it | Schema error | `NORMAL` or `EXPRESS` |
| `giftWrap` | Apply business default `false` | Schema error | Schema error | `true` or `false` |

These rules are **a design example**, not automatic Spring-WS behavior. Keeping absent and nil distinct for `deliveryNote` illustrates preserving client choice; a system that does not care can merge them after schema validation.

For update APIs, build a separate state table per field to precisely define "unchanged", "set null", "set empty", and "set value." If distinguishing at least three states is mandatory, a single nullable Java `String` field is usually insufficient because it loses whether the element was present.

### Valid SOAP Request Example

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <soap:Body>
        <ord:CreateOrderRequest>
            <ord:customerId>C102</ord:customerId>
            <ord:deliveryNote xsi:nil="true"/>
            <ord:priority>EXPRESS</ord:priority>
            <ord:giftWrap>false</ord:giftWrap>
        </ord:CreateOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Here `couponCode` is validly absent, `deliveryNote` is validly present as nil, `priority` is a permitted enum, and `giftWrap=false` is an explicit value. Element order follows `xs:sequence` in the XSD. The SOAP Envelope namespace serves the protocol, while `ord` identifies the business data contract.

## 6. Role of WSDL in Specifying Required Fields

In **document/literal** design, WSDL 1.1 usually references **global elements** declared in XSD:

```xml
<wsdl:message name="CreateOrderInput">
    <wsdl:part name="parameters" element="ord:CreateOrderRequest"/>
</wsdl:message>
```

This snippet assumes `wsdl` is `http://schemas.xmlsoap.org/wsdl/` and `ord` is `https://example.com/orders/v1`. WSDL describes operations and messages, while XSD specifies child fields like `customerId`, `priority`, and `deliveryNote`.

Relationship diagram:

```mermaid
flowchart TD
    A["Business rules: required, optional, nil, default"] --> B["XSD: minOccurs, nillable, type, default, fixed"]
    B --> C["WSDL: messages use request/response elements from XSD"]
    C --> D["SOAP client generates/reads contract"]
    D --> E["SOAP Body: present, absent, empty, nil, value"]
    E --> F["Spring-WS: validate + JAXB unmarshal"]
    F --> G["Application service: enforce defaults and business semantics"]
    G --> H["Response or SOAP Fault per contract"]
```

Do not look for a `required=true` attribute on business fields inside `wsdl:operation`: presence rules live in the XSD content model. A WSDL pointing to a missing or mismatched schema version can still cause clients to generate broken models even if the HTTP endpoint works.

If Spring-WS generates WSDL dynamically from XSD via `DefaultWsdl11Definition`, inspect the **actual published WSDL** and test client generation, as operation names, schema imports, and endpoint locations depend on configuration. When changing `minOccurs`, `nillable`, or `default`, operation names usually stay the same, yet **the data contract has changed**; code-generated clients must be regenerated and retested.

## 7. JAXB: Why Java `null` Does Not Tell the Whole XML Story

When mapping XSD to Java, JAXB/XJC can generate:

- Reference types such as `String`, `Integer`, `BigDecimal`, enums, or `JAXBElement<T>` representing elements.
- Primitive types such as `int` or `boolean` for some non-optional declarations, depending on configuration and bindings.
- Annotations such as `@XmlElement`, `@XmlElementRef`, `@XmlRootElement`, `@XmlType`.

**Generated Java types depend on the schema, generator tool, and binding customizations.** Never write integration docs assuming every optional element becomes `String` or every `nillable=true` element generates `JAXBElement`.

Example illustrating a JAXB property generated as `JAXBElement<String>` (this is **one possible binding outcome**, not guaranteed output from every XJC setup):

```java
JAXBElement<String> note = request.getDeliveryNote();

if (note == null) {
    // Element did not appear in XML (absent),
    // assuming the binding preserves presence state.
} else if (note.isNil()) {
    // Element appeared with xsi:nil="true".
} else if (note.getValue().isEmpty()) {
    // Element appeared with an empty string.
} else {
    String content = note.getValue();
    // Element appeared with content.
}
```

This snippet assumes the request was unmarshaled with the right binding and passed XSD validation. If JAXB generates `String getDeliveryNote()`, `null` may represent multiple states, making it impossible to tell absent from nil via that getter alone. When business logic depends on that distinction, configure bindings to preserve presence or inspect the XML payload at the appropriate layer.

### Defaults Should Be Handled Deliberately in the Service

With the convention **absent priority = NORMAL**, the service needs an explicit normalization step regardless of whether JAXB applies XSD defaults for empty elements:

```java
// Example in the application layer, after unmarshalling and validation.
Priority rawPriority = request.getPriority();
Priority effectivePriority =
        rawPriority != null ? rawPriority : Priority.NORMAL;

Boolean rawGiftWrap = request.isGiftWrap();
boolean effectiveGiftWrap =
        rawGiftWrap != null && rawGiftWrap;
```

This is **conceptual code**: `Priority` is a Java enum and the `giftWrap` getter is assumed to return `Boolean`; actual XJC-generated signatures can vary. If the generator emits a primitive `boolean` while the schema allows omission, verify how it represents missing values so an explicit `false` is not confused with a default `false`.

If the application wants to rely entirely on schema validation to populate XSD defaults on *empty elements*, test the exact parser/validator and marshaller in use. **JAXB unmarshalling does not run schema validation by default in all configurations**; validation must be explicitly configured and tested, not assumed from the existence of `schema.xsd`.

With a SOAP endpoint declaring `@PayloadRoot` and `@RequestPayload`, Spring-WS uses the payload QName to pick the handler and can perform JAXB marshalling/unmarshalling with the right endpoint adapter. The business layer should receive a semantically normalized model (*effective priority*, *effective giftWrap*, note state) instead of scattering `null` checks across multiple endpoints.

## 8. Schema Validation via Interceptors and Meaningful SOAP Faults

In Spring-WS, `PayloadValidatingInterceptor` can be configured to validate request and/or response SOAP payloads against XSD. This helps catch:

1. Missing required `customerId`.
2. Empty `couponCode` violating `minLength=1`.
3. Using `xsi:nil=true` on `priority` when `nillable=false`.
4. Sending `priority=HIGH` outside the enum.
5. Sending an empty `giftWrap`, which is not a valid boolean.
6. Sending child elements out of `xs:sequence` order or in the wrong namespace.

Conceptual configuration example:

```java
@Bean
public PayloadValidatingInterceptor payloadValidator(XsdSchema ordersSchema) {
    PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();
    interceptor.setXsdSchema(ordersSchema);
    interceptor.setValidateRequest(true);
    interceptor.setValidateResponse(true);
    return interceptor;
}
```

This is only a bean declaration; to take effect on the message pipeline, the interceptor must also be **registered in Spring-WS interceptor configuration**. Actual imports, bean construction, and lifecycle must match your Spring-WS version. Enabling response validation helps catch server responses drifting from the contract, though production overhead and error handling must be evaluated.

XSD errors can translate into a **SOAP Fault** for invalid requests (SOAP 1.1 typically uses `Client`, SOAP 1.2 uses `Sender`, depending on error and configuration). Spring-WS supports exception mapping via `EndpointExceptionResolver` implementations such as `SoapFaultMappingExceptionResolver`.

Distinguish two error classes:

- **Contract/schema errors**: XML violates XSD, such as missing `customerId` or invalid enum value. Should be caught early before business logic runs.
- **Business errors**: `couponCode` is well-formed XML yet expired or ineligible for the customer. XSD cannot determine this; the application service must check and return errors per contract rules.

If partners need structured error handling, define fault detail types/elements in XSD and declare matching WSDL faults when required. Never dump stack traces or internal details into `faultstring`.

**WS-Security and WS-* standards do not replace XSD validation.** A validly signed message can still miss `customerId`; conversely, an XSD-valid message can still be rejected for an invalid signature, certificate, or timestamp. With XML Signatures, ensure the exact payload verified by signature is what business logic consumes; avoid mutating payloads post-verification without controlling security impact. Mandatory and default rules for *SOAP Headers* governed by WS-* policies can also differ from business fields in the SOAP Body.

## 9. Contract-First Testing: Matrix of Missing, Empty, and Nil Cases

Do not test only the "happy path" with every field populated. A solid compatibility suite must exercise boundary states through the actual SOAP endpoint and published schema.

| Case ID | Payload inside `CreateOrderRequest` | Expected Result |
| --- | --- | --- |
| T01 | `customerId=C102`, all optional fields omitted | Valid; service uses priority `NORMAL`, giftWrap `false` |
| T02 | Missing `customerId` | Invalid per XSD |
| T03 | `customerId` is whitespace-only | Invalid per `NonBlankText` |
| T04 | `couponCode` omitted | Valid; no coupon applied |
| T05 | `<ord:couponCode/>` | Invalid per XSD |
| T06 | `<ord:couponCode xsi:nil="true"/>` | Invalid because `nillable=false` |
| T07 | `deliveryNote` omitted | Valid; absent recognized if business needs it |
| T08 | `<ord:deliveryNote/>` | Valid; explicit empty string |
| T09 | `<ord:deliveryNote xsi:nil="true"/>` | Valid; explicit nil value |
| T10 | `<ord:priority/>` | Valid per XSD with `default=NORMAL` when appropriate schema validation runs; verify value after unmarshalling |
| T11 | `<ord:priority>HIGH</ord:priority>` | Invalid per enum |
| T12 | `giftWrap` omitted | Valid; service defaults to `false` |
| T13 | `<ord:giftWrap>false</ord:giftWrap>` | Valid; **explicit false** |
| T14 | `<ord:giftWrap/>` | Invalid because no boolean value is present |
| T15 | Swapping `priority` and `couponCode` when both present | Invalid if violating `xs:sequence` |
| T16 | Right local name but wrong namespace | Schema-invalid or not matched by endpoint |

Note that fragments in the table must be placed inside a **complete request**, retaining required elements and namespaces. Case T10 is especially important: a schema-validating parser can supply the XSD default, while schema-less unmarshalling may yield something else; tests must check both the response and the value the service actually processed.

In Spring-WS, you can use:

- **`MockWebServiceClient`** to test endpoints receiving SOAP payloads, validating, and returning expected responses/Faults.
- **`MockWebServiceServer`** to test clients generating XSD-compliant requests, sending/receiving SOAP, and handling faults.
- **Golden request/response fixtures** versioned alongside XSD/WSDL contracts to check regressions when upgrading libraries, JAXB configs, interceptors, or WS-Security certificates.

Combine at least three verification layers: (1) standalone schema validation; (2) marshal/unmarshal through exact JAXB bindings; (3) calls through the Spring-WS endpoint/client with real configuration. When cross-stack interoperability with .NET or other platforms is required, generate clients from the **published WSDL and XSD**, then rerun missing/empty/nil cases to catch mismatches in `null`, `Optional`, nullable value types, and defaults.

## 10. Changing Requiredness or Defaults Can Break the Contract

A field may be syntactically valid XML both before and after a schema update, yet cause systems to behave differently in business terms. When evaluating compatibility, check **syntactic validity**, **schema-generated code**, and **processing semantics**.

| Change | Risk |
| --- | --- |
| `minOccurs=0` → `1` on request | Older clients omitting the field fail validation: usually a breaking change |
| `minOccurs=1` → `0` on request | Relaxes schema, yet server code or clients assuming presence may fail |
| `nillable=false` → `true` | Permits new nil messages that older clients/servers may not handle |
| `nillable=true` → `false` | Rejects legacy messages sending `xsi:nil=true` |
| Changing `default=NORMAL` to `EXPRESS` | Alters behavior for empty messages and absent messages if fallback changes; high business risk |
| Changing `xs:string` to enum/restricted type | Previously accepted values may become invalid |
| Adding a **required** request field | Older clients omit it and get rejected |
| Adding an optional response field | Usually easier to keep compatible, yet code-generated clients, strict validators, or parsers rejecting unknown elements can still fail |

Contract change workflow:

1. **Define exact semantics** of every state, especially on *update* operations; assess impact on legacy clients.
2. **Update XSD** and business documentation together; consider whether WSDL, SOAP Faults, and policies need updates.
3. **Regenerate JAXB models and test clients** from contract artifacts; watch for fields switching between primitives, wrappers, or `JAXBElement`.
4. **Rerun the test matrix** with old and new requests/responses on both client and server sides.
5. **Version the contract**: if compatibility cannot be preserved, consider a new operation/namespace/schema version and a partner migration plan.

Changing `default` is especially sensitive because a client can send **the exact same SOAP message** before and after an upgrade yet receive a different business outcome. Default values are therefore part of the API commitment and must be governed like public business rules.

## 11. Applied Exercise: Updating Customer Information

A system has an `UpdateCustomer` operation with three optional fields: `phone`, `middleName`, `receivePromotion`. Business rules:

- If `phone` is omitted, keep the existing number; if `xsi:nil` is sent, clear the number; if an empty string is sent, return an error.
- If `middleName` is omitted, keep it unchanged; if `xsi:nil` is sent, clear it; if `<middleName/>` is sent, set it to empty string.
- If `receivePromotion` is omitted, keep it unchanged; if `true` or `false` is sent, update to that exact value; nil is forbidden.

**Suggested schema:**

```xml
<xs:sequence>
    <xs:element name="phone"
                type="tns:NonBlankText"
                minOccurs="0"
                nillable="true"/>
    <xs:element name="middleName"
                type="xs:string"
                minOccurs="0"
                nillable="true"/>
    <xs:element name="receivePromotion"
                type="xs:boolean"
                minOccurs="0"/>
</xs:sequence>
```

This schema sits inside a request type with a required customer identifier, reusing `tns:NonBlankText` from earlier. **Explanation:** all three fields can be omitted thanks to `minOccurs=0`; the first two allow nil to clear values; `phone` rejects empty strings via type restriction; `receivePromotion` disallows nil while accepting explicit `false`.

In Java, if bindings collapse absent and nil into the same `null`, adjust the binding/input model before implementing "keep" vs. "clear" rules. Also, never represent an optional `receivePromotion` with a primitive `boolean` defaulting to `false`, because that would accidentally opt users out of promotions whenever the client omits the field.

## 12. Checklist Before Finalizing a SOAP Contract

For every field in requests **and** responses, the design team should verify:

1. Is presence required? If a list, what are `minOccurs` and `maxOccurs`?
2. Is `empty` valid? Are XSD types and `minLength`, `pattern`, `enumeration`, and numeric bounds strict enough?
3. Is `xsi:nil` permitted? How does nil differ semantically from absent and empty?
4. When a field is absent, what does the service do: keep existing, apply default, reject, or ignore? Is this rule documented?
5. When a field is present and empty, does the XSD define `default`? Does the app rely on PSVI/JAXB or handle it explicitly in code?
6. Does the JAXB model preserve every state business logic needs to distinguish?
7. Have `PayloadValidatingInterceptor` and SOAP Fault handling been tested with schema-invalid XML?
8. Have schema/default changes been tested against clients generated from old WSDLs, interoperable stacks, and active WS-Security configs?

**Conclusion:** A reliable SOAP contract is more than a list of field names. `minOccurs`, `nillable`, XSD types, `default`, and `fixed` determine which XML is valid; business documentation determines the meaning of absent/empty/nil; JAXB and Spring-WS must preserve and enforce those exact decisions. When these layers align, a contract-first service can evolve while reducing the risk of subtle integration bugs.
