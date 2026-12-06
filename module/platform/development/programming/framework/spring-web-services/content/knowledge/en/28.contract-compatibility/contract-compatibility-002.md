# Adding Optional Elements and Verifying Old Client Behavior

In a **contract-first** SOAP service, a seemingly small change — adding a new element to an XSD — can affect multiple running client versions. Setting `minOccurs="0"` does not automatically guarantee compatibility for all old clients; the impact depends on **whether the element is added to the request or response, the schema each side uses, how JAXB is generated, whether the parser is strict, and when server/client deployments happen**.

This lesson belongs to the **Contract Compatibility** chapter of the `SPRING_WEB_SERVICES` module. The module focuses on SOAP development with Spring Web Services, XSD/WSDL design, JAXB mapping, endpoints and clients, as well as SOAP Faults, interceptors, XML security, WS-Security, TLS/certificates, and compatibility testing. Adding an optional field must be treated as a **contract change across multiple producer/consumer versions**, not merely a Java DTO edit.

**Key takeaway:** adding an optional element usually lets a **new server accept old requests** when the new schema allows the field to be absent; however, an **old client receiving a new response** may still fail because the old XSD does not recognize that element. You must prove behavior using old client artifacts and wire-level SOAP tests rather than inferring compatibility simply because the new schema compiles.

Examples target Java 17+, Spring-WS 4.x, Jakarta XML Binding 3.x/4.x, and XSD 1.0. WSDL/XML fragments illustrate contract-first design. Generated classes, application services, and mappers must be created in an actual project. There is no additional `SPECIAL_NOTE` for this lesson.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning of `minOccurs`, `maxOccurs`, `nillable`, `default`, and `fixed` in XSD.
2. Distinguish **absent element**, **present empty element**, **`xsi:nil="true"`**, and application-applied defaults.
3. Evaluate optional element changes separately for **requests** and **responses**, along producer/consumer directions.
4. Understand the impact of JAXB-generated classes, `null`, primitive/wrapper types, field access, schema validation, and `xs:sequence` order.
5. Update WSDL/XSD contract-first, managing namespaces/imports and published schema versions.
6. Design stable default semantics when old requests omit the new field.
7. Roll out server/client changes in a safe order with monitoring for old clients and rollback.
8. Test with old/new schemas, old generated clients, raw SOAP fixtures, and different SOAP stacks.
9. Recognize when an additive change is not safe enough and requires versioning or an extension point.

## 1. Scenario: Adding `preferredDelivery` to `SubmitOrder`

Suppose `OrderService` has a `SubmitOrder` operation. The old contract accepts:

~~~xml
<xs:element name="SubmitOrderRequest">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="requestId" type="xs:string"/>
      <xs:element name="buyerId" type="xs:string"/>
      <xs:element name="items" type="ord:OrderItemList"/>
    </xs:sequence>
  </xs:complexType>
</xs:element>
~~~

The application wants to add a `preferredDelivery` delivery option:

~~~xml
<xs:element name="SubmitOrderRequest">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="requestId" type="xs:string"/>
      <xs:element name="buyerId" type="xs:string"/>
      <xs:element name="items" type="ord:OrderItemList"/>
      <xs:element name="preferredDelivery"
                  type="ord:DeliveryMethod"
                  minOccurs="0"/>
    </xs:sequence>
  </xs:complexType>
</xs:element>
~~~

The example appends the element at the end of the sequence and allows it to be absent. Assumed enum values are `STANDARD`, `EXPRESS`, and `PICKUP`. Appending at the end is usually less disruptive than inserting in the middle of an existing `xs:sequence`, though it does not guarantee every old parser ignores the new element.

### 1.1. Old Requests Remain Valid Under the New Schema

Old clients continue sending:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:requestId>REQ-1001</ord:requestId>
  <ord:buyerId>BUYER-42</ord:buyerId>
  <ord:items>
    <ord:item>
      <ord:sku>SKU-01</ord:sku>
      <ord:quantity>2</ord:quantity>
    </ord:item>
  </ord:items>
</ord:SubmitOrderRequest>
~~~

Because the new schema has `minOccurs="0"`, `preferredDelivery` can be absent; the request stays valid under the new XSD (assuming other declarations match). The new server must define **the semantics when the field is missing**: default to `STANDARD`, read preference from the buyer's profile, or let fulfillment decide? That is an application contract decision, not something automatically resolved by XSD/JAXB.

### 1.2. New Requests Send the New Element

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:requestId>REQ-1002</ord:requestId>
  <ord:buyerId>BUYER-42</ord:buyerId>
  <ord:items>
    <ord:item>
      <ord:sku>SKU-02</ord:sku>
      <ord:quantity>1</ord:quantity>
    </ord:item>
  </ord:items>
  <ord:preferredDelivery>EXPRESS</ord:preferredDelivery>
</ord:SubmitOrderRequest>
~~~

New clients can send the new field once the server supports it and the published schema/runtime exposes it. If a new client sends `preferredDelivery` to an **old server** using a schema that does not recognize the field, strict validation on the server can return a SOAP Fault. Thus additive changes must be evaluated in both directions.

### 1.3. Preliminary Compatibility Matrix

| Producer | Consumer | Payload | Common risk |
| --- | --- | --- | --- |
| Old client | New server | Request missing new field | Usually compatible if server schema allows absence and default semantics are clear |
| New client | New server | Request with new field | Compatible when both deploy the contract |
| New client | Old server | Request with unknown field | May fail schema validation or strict unmarshalling |
| New server | Old client | Response with new field | **May fail** if client validates against old XSD |
| New server | Old client | Response omitting new field | Usually safer; still check parser/client |
| Old server | New client | Response missing new field | New client must genuinely accept an absent field |

Do not lump backward compatibility into one sentence. Explicitly ask **who produces the payload, who reads it, which schema is used, and whether the receiver enforces strict validation**.

## 2. XSD: Absent, Empty, and Nil Are Three Different States

### 2.1. `minOccurs="0"` Allows an Element to Be Absent

~~~xml
<xs:element name="preferredDelivery"
            type="xs:string"
            minOccurs="0"/>
~~~

`minOccurs="0"` means the element can appear **0 times** in the content model; with the default `maxOccurs="1"`, it appears at most once. When absent, no corresponding XML node exists in the instance. This is a distinct state for update/patch-like operations: "field not provided" may mean "let the system choose", "keep the current value", or "use the default". The contract must specify which applies.

### 2.2. Element Present but Empty

~~~xml
<ord:preferredDelivery/>
~~~

The element is **present**. For `xs:string`, it has the empty lexical value `""`, which is neither an absent element nor `nil`. For enums or simple types that disallow empty strings, it may violate the XSD. If the application treats an empty string the same as absent, normalize intentionally; do not rely on accidental JAXB/parser behavior.

### 2.3. `xsi:nil` Requires `nillable="true"`

~~~xml
<xs:element name="preferredDelivery"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
~~~

An instance can send:

~~~xml
<ord:preferredDelivery
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

Only `nillable="true"` permits `xsi:nil="true"` in XSD. `minOccurs="0"` **does not automatically allow nil**. A field that is both optional and nillable can have three states:

| XML | State |
| --- | --- |
| No node present | Absent |
| `<preferredDelivery/>` | Present, empty |
| `<preferredDelivery xsi:nil="true"/>` | Present, nil |

When `xsi:nil="true"` is present, the element must not contain disallowed element/text content. For an enum such as `DeliveryMethod`, enable `nillable` only if the contract genuinely needs to distinguish absent from explicit null.

### 2.4. `default` and `fixed` Are Not Application Fallbacks

~~~xml
<xs:element name="preferredDelivery"
            type="xs:string"
            minOccurs="0"
            default="STANDARD"/>
~~~

Distinguish XSD default values from defaults applied by Java services. For an **element declaration**, the schema default applies when the element is **present with empty content**, according to schema validation rules; do not assume "an absent node automatically materializes an XML element". For attribute defaults, different augmentation rules apply. Behavior observed through JAXB also depends on the schema validation/unmarshal flow and binding provider. Therefore, if business logic requires "old clients omitting `preferredDelivery` get `STANDARD`", implement and test the fallback explicitly at the application boundary.

`fixed="STANDARD"` constrains the element value when present; it is not a mechanism for adding choices and does not fit when clients may select `EXPRESS` or `PICKUP`.

## 3. Element Position and `xs:sequence` Order

### 3.1. Appending at the End of a Sequence Is Usually Less Risky

Old contract:

~~~xml
<xs:sequence>
  <xs:element name="requestId" type="xs:string"/>
  <xs:element name="buyerId" type="xs:string"/>
  <xs:element name="items" type="ord:OrderItemList"/>
</xs:sequence>
~~~

Additive new contract:

~~~xml
<xs:sequence>
  <xs:element name="requestId" type="xs:string"/>
  <xs:element name="buyerId" type="xs:string"/>
  <xs:element name="items" type="ord:OrderItemList"/>
  <xs:element name="preferredDelivery"
              type="ord:DeliveryMethod"
              minOccurs="0"/>
</xs:sequence>
~~~

With `xs:sequence`, child element order in XML instances must follow the schema. Inserting an optional field **between** existing elements can trouble old clients, especially parsers/serializers with rigid positional expectations or un-updated generated code. Appending at the end preserves the original positions of existing elements, though it still does not guarantee every consumer ignores the new element.

### 3.2. Do Not Arbitrarily Replace `xs:sequence` with `xs:all`

`xs:all` has its own compositor rules and constraints; switching compositors can alter the contract far more broadly than adding an optional element. JAXB bindings, XSD processors, and partners may differ in support. Do not "fix ordering" by changing `sequence` to `all` in a small patch without reviewing WSDL and client artifacts.

### 3.3. Namespace Is Part of the QName

Elements with the same local name but different namespaces are two distinct QNames:

~~~xml
<ord:preferredDelivery
    xmlns:ord="urn:example:orders:v1">EXPRESS</ord:preferredDelivery>
~~~

Differs from:

~~~xml
<preferredDelivery xmlns="">EXPRESS</preferredDelivery>
~~~

`elementFormDefault="qualified"` or `unqualified`, prefix mappings, and local element namespaces determine the actual QName. JAXB-generated clients rely on QName/namespace. Do not verify `preferredDelivery` with just a text search; verify the expanded QName `{urn:example:orders:v1}preferredDelivery`.

## 4. JAXB Mapping: How Optional Elements Become Java Fields

### 4.1. Strings/Enums Commonly Represent Absent as `null`

With XJC/JAXB, an optional `xs:string` element typically becomes a nullable Java reference:

~~~java
@XmlElement(name = "preferredDelivery")
protected String preferredDelivery;

public String getPreferredDelivery() {
    return preferredDelivery;
}

public void setPreferredDelivery(String value) {
    this.preferredDelivery = value;
}
~~~

This is a representative fragment of a generated JAXB class; field and accessor names depend on binding customizations and the code generator. If the element is absent during unmarshalling, the reference field usually remains `null`. Collections/lists and wrapper-specific mappings may represent absence differently; inspect the actual generated source.

### 4.2. Primitives and Wrappers Differ

For an optional numeric XSD element:

~~~xml
<xs:element name="priority"
            type="xs:int"
            minOccurs="0"/>
~~~

JAXB normally needs the `Integer` wrapper to distinguish absent from zero. A customization or generator may emit a primitive alongside `isSetPriority()` or a presence flag. If Java only has `int priority`, the default value `0` **cannot tell on its own** whether XML sent the element or omitted it.

| Java representation | When absent | Distinguishes `0` from absent? |
| --- | --- | --- |
| `Integer` | `null` | Yes |
| Plain `int` | `0` (Java default) | No, unless accompanied by a presence flag |
| `int` + `isSetPriority()` | `0` and presence indicator | Yes |
| `JAXBElement<Integer>` | Null wrapper or null value per binding | Can express presence/nil more explicitly |

Never hand-edit generated classes; changes will be lost on the next XJC run. Use external binding files/customizations or application-layer mappers.

### 4.3. Optional Is Not Equivalent to Nillable in JAXB

`minOccurs="0"` allows absent. `nillable="true"` allows `xsi:nil`. JAXB can map an element to `JAXBElement<T>` (depending on schema/bindings) to represent:

- `null` wrapper: element does not appear.
- `JAXBElement` exists with `null` value: element can be emitted with `xsi:nil` if the declaration is nillable.
- `JAXBElement` with a non-null value: element is present with content.

Some generated models use simple properties that cannot preserve every absent-vs.-nil distinction across round trips. **Test marshalling/unmarshalling of generated classes** if this distinction matters semantically.

### 4.4. Apply Defaults at the Application Boundary, Not Scattered Through Code

Do not scatter default logic across multiple mappers, controllers, and services:

~~~java
// Inconsistent: each layer interprets absence in its own way.
if (request.getPreferredDelivery() == null) {
    // One place picks STANDARD...
}
~~~

Instead, create a single step converting the contract DTO into a business command:

~~~java
public record SubmitOrderCommand(
    String requestId,
    String buyerId,
    List<OrderItemCommand> items,
    DeliveryMethod preferredDelivery) {}

public SubmitOrderCommand toCommand(SubmitOrderRequest request) {
    DeliveryMethod method = request.getPreferredDelivery() == null
        ? DeliveryMethod.STANDARD
        : DeliveryMethod.valueOf(request.getPreferredDelivery());

    return new SubmitOrderCommand(
        request.getRequestId(),
        request.getBuyerId(),
        mapItems(request.getItems()),
        method);
}
~~~

`DeliveryMethod`, `OrderItemCommand`, and `mapItems` are illustrative application types/methods. The example shows **a single place deciding the default**. In production, handle unknown/empty values with controlled errors; do not pass wire input to `valueOf` and leak a stack trace to the caller.

For optional boolean or numeric fields, preserve presence if business logic distinguishes "not sent" from "explicitly `false`/`0`". Otherwise, the application can accidentally turn an old client call into an explicit `false`/zero request.

### 4.5. A Java Field Initializer Is Not a Schema Contract

~~~java
private String preferredDelivery = "STANDARD";
~~~

A field initializer can cause manually instantiated objects to start with `STANDARD` when callers do not set the field. However, a JAXB provider may instantiate or unmarshal according to its own lifecycle and either overwrite or retain the initializer depending on implementation. **Do not rely solely on Java field initializers** to define wire default semantics. Inspect the object after unmarshalling with the exact provider used in the build.

## 5. WSDL and Schema Publishing When Adding an Element

### 5.1. WSDL Usually References XSD via `wsdl:types`

A contract-first service may embed schemas or import them:

~~~xml
<wsdl:types>
  <xs:schema targetNamespace="urn:example:orders:v1"
      xmlns:xs="http://www.w3.org/2001/XMLSchema"
      xmlns:ord="urn:example:orders:v1"
      elementFormDefault="qualified">
    <xs:include schemaLocation="orders-types.xsd"/>
  </xs:schema>
</wsdl:types>
~~~

This is an abbreviated fragment; a real WSDL must define `messages`, `portType`, `binding`, `service`, and endpoint. When adding a field to an XSD, ensure **the published WSDL points to the updated schema** and clients can fetch/import all schema dependencies. Deployments serve WSDL/XSD from the classpath or an endpoint WSDL definition; editing source XSD without rebuilding/redeploying the artifact can leave runtime serving the old contract.

### 5.2. Stable Namespace or New Version?

Adding an optional field does not automatically require changing the namespace, though the choice depends on the scope of change:

| Change type | Common approach |
| --- | --- |
| Add optional field at end of sequence, additive semantics | Can keep namespace/version |
| Add new enum value while old clients use strict enums | Can be breaking even if old fields remain |
| Change meaning of an existing field | Breaking semantic change; version the contract |
| Change required type/namespace/order | Usually breaking; versioning needed |
| Remove field/operation | Planned deprecation then version/removal |
| Change authentication/policy | Separate contract/security compatibility |

Do not change `targetNamespace` for every trivial optional field; doing so forces clients to regenerate bindings and treats every existing QName as a different contract. Conversely, keeping the namespace **does not prove compatibility**; evaluate consumer schemas and semantics.

### 5.3. WSDL URLs Should Be Stable While Artifacts Must Be Deterministic

In Spring-WS, WSDLs can be published from `DefaultWsdl11Definition`/`SimpleWsdl11Definition` and XSD resources; endpoint/service/port names and schema locations become part of the contract used by codegen consumers. With a versionless URL like `/ws/orders.wsdl`, verify it serves the exact running artifact and has controlled rollout. When maintaining multiple versions, publish versioned endpoints/WSDLs such as `/ws/v1/orders.wsdl` and `/ws/v2/orders.wsdl`, or manage metadata/versions via a gateway/registry.

### 5.4. WSDL Does Not Override Response Compatibility Policies

A new server publishing a new WSDL with an optional field means **new clients** can generate code that understands the field and knows it may be absent. Old clients already generated from the old WSDL/XSD **do not dynamically download the new schema at runtime** to ignore new fields. Some parsers ignore unknown elements; some strict validators reject them. Compatibility tests must use **old binary/generated client artifacts** or an old-schema harness, not merely regenerate clients from the new WSDL.

## 6. Two Compatibility Directions to Evaluate Separately

### 6.1. Request: Old Client → New Server

This is usually the easiest direction to keep compatible:

- The old client does not know the new field and never serializes it.
- The new server uses a schema with `minOccurs="0"`, so the old request remains valid.
- The new JAXB property has appropriate null/presence representation when absent.
- The application applies a default or preserves legacy behavior when the field is missing.
- SOAP headers, actions, and security remain compatible.

All these conditions must hold together. If the application turns absence into `EXPRESS`, for example, old clients still parse XML cleanly yet **business behavior changes**, which can be a semantic breaking change.

### 6.2. Response: New Server → Old Client

This direction is easy to underestimate:

- The new server may start emitting the new field even though it is optional in the new schema.
- Old clients may validate against the old XSD and reject unknown elements.
- Old generated JAXB code may ignore or reject unknown elements depending on annotations, event handlers, or providers.
- A client-side SOAP framework or validation interceptor may fail before the generated object ever receives the response.
- A new enum value inside an existing field can also break old client parsing.

**Optional in the producer schema does not mean optional in the old consumer schema.** To protect old clients, the server can **withhold the new field until the client upgrades**, or use response versioning, capability negotiation, or endpoint versioning. Having the new XSD allow the element to be absent is precisely what enables the server to omit sending it yet.

### 6.3. Forward Compatibility and Unknown Elements

Some JAXB unmarshallers can ignore unknown child elements when schema validation is disabled and no strict handler is installed. Still, do not rely on default behavior as a contract guarantee:

- `Unmarshaller` may have a `ValidationEventHandler` that treats unrecognized elements as failures.
- Enabled schema validation rejects elements missing from the old schema.
- Different parsers and code generators behave differently.
- Custom XML-to-object mappers may reject unknown QNames.
- When an old client **marshals** requests, it does not emit new fields, which works in favor of a new server allowing absence.

Write dedicated tests for both **schema validation on and off** and across the JAXB providers/versions your project uses.

### 6.4. Consumer-Driven Compatibility Matrix

| Consumer schema/runtime | Emitted payload | Expectation to verify |
| --- | --- | --- |
| New server | Request from old client | Accepts absent optional field with default semantics |
| New server | Request from new client | Accepts valid field and handles unknown values per policy |
| Old client | New server response without field | Accepts identically to legacy behavior |
| Old client (strict XSD) | Response with new field | May reject; must prove via test |
| Old client (lenient JAXB) | Response with new field | May ignore; never assume without testing |
| New client | Old server response missing field | Unmarshals as absent/null and applies default |
| New client | New server response with field | Maps new field accurately |
| Partner .NET/Java different provider | Both shapes | Verify actual QName/order/nil/unknown-element handling |

## 7. Designing Fallbacks and Rollouts Without Changing Old Client Semantics

### 7.1. Define Behavior When the Field Is Absent

Before coding, answer these questions in contract/API documentation:

| Question | Example choice | Compatibility note |
| --- | --- | --- |
| Client omits field | Use `STANDARD` | Preserves legacy behavior |
| Client explicitly sends `STANDARD` | Fulfill `STANDARD` | Can match absent if contract specifies |
| Client sends empty string | Reject validation | Do not silently treat as `STANDARD` unless specified |
| Client sends `nil` | Disallow | `nillable=false` |
| Client sends unknown enum | Reject with Sender/Client Fault | Do not arbitrarily fall back to `STANDARD` |
| Client unaware of feature | Omits new field | Server does not require the field |
| Client aware of feature but not enabled | Reject with error code or ignore per contract | Avoid silently claiming it was applied |

If omitting the new field alters the **business outcome**, that is a semantic change even when the XML validates. For instance, if the server previously always used `STANDARD`, pulling an `EXPRESS` preference from the buyer profile when the field is absent can give old clients unexpected results they never asked for. If the new behavior must be opt-in, keep absence mapped to legacy behavior and apply the new behavior only when the field is present, validated, and enabled.

### 7.2. Explicit Contract DTO → Command Mapping

A clean approach converts the SOAP request into a normalized command:

~~~java
public SubmitOrderCommand map(SubmitOrderRequest request) {
    String raw = request.getPreferredDelivery();

    DeliveryMethod delivery;
    if (raw == null) {
        delivery = DeliveryMethod.STANDARD; // Legacy behavior
    } else {
        delivery = switch (raw) {
            case "STANDARD" -> DeliveryMethod.STANDARD;
            case "EXPRESS" -> DeliveryMethod.EXPRESS;
            case "PICKUP" -> DeliveryMethod.PICKUP;
            default -> throw new UnsupportedDeliveryMethodException(raw);
        };
    }

    return new SubmitOrderCommand(
        request.getRequestId(),
        request.getBuyerId(),
        mapItems(request.getItems()),
        delivery);
}
~~~

`SubmitOrderRequest`, `SubmitOrderCommand`, `DeliveryMethod`, `mapItems`, and the exception are illustrative generated/application types. The example shows **a single place deciding the default**. In practice, handle unknown/empty values with controlled faults; do not pass wire input directly to `valueOf` and return stack traces to callers.

For optional boolean or numeric fields, preserve presence if business logic distinguishes "omitted" from "`false`/`0`". Otherwise, the application could inadvertently turn old client requests into explicit `false`/zero directives.

### 7.3. Do Not Return New Fields to All Clients Immediately

If a new response field could break old clients:

- Emit the new field only when the caller is verified to support it (verified client registration/capability).
- Keep the v1 response contract intact and publish a separate v2 operation/endpoint.
- Use an existing response extension point in the contract if both sides were designed to support wildcards.
- Consider lenient consumer parsing only after reviewing actual parser behavior; never use it as a blind assumption.

Do not infer client version from `User-Agent` or an unauthenticated SOAP Body field if it gates release capabilities. Use a verified partner registry/API identity or an explicit versioned endpoint.

### 7.4. Deploy Producer Before Consumer for New Request Fields

A request-field rollout is usually safer in this order:

~~~mermaid
sequenceDiagram
    autonumber
    participant S as SOAP Server
    participant C0 as Old Client
    participant C1 as New Client
    S->>S: Deploy optional schema + default preserving legacy behavior
    C0->>S: Request without preferredDelivery
    S-->>C0: V1-compatible response
    C1->>S: Request with preferredDelivery after capability enabled
    S-->>C1: Contract-compliant response
~~~

The server must be deployed and verified before new clients start sending the field. If an old server enforces strict XSD validation, new clients sending the field early will be rejected. A feature flag can stop new clients from sending the field until the server/capability is ready.

### 7.5. Rolling Out a New Response Field Is a Different Decision

If the server wants to send a new response field:

1. Inventory clients/partners calling the operation along with their versions/schema artifacts.
2. Test against **old client binaries** to observe unknown-element behavior.
3. If old clients reject it, publish v2 or gate the response field by verified capability.
4. Deploy new clients and have them opt in to receiving the field.
5. Only once old clients are drained or proven lenient should you consider emitting the field broadly.
6. Maintain a rollback path that disables the new response field without corrupting committed data.

An optional response element can be safe if old consumers have wildcards or lenient parsers, but that is **measured, committed behavior**, not an automatic property of the new schema.

## 8. Extension Points and Versioning Options

### 8.1. `xs:any` Helps Only If the Contract Already Designed Extensions

An XSD can declare an extensibility slot:

~~~xml
<xs:complexType name="SubmitOrderRequestType">
  <xs:sequence>
    <xs:element name="requestId" type="xs:string"/>
    <xs:element name="buyerId" type="xs:string"/>
    <xs:element name="items" type="ord:OrderItemList"/>
    <xs:any namespace="##other"
             minOccurs="0"
             maxOccurs="unbounded"
             processContents="lax"/>
  </xs:sequence>
</xs:complexType>
~~~

`xs:any namespace="##other"` allows elements from other namespaces per the wildcard namespace constraint; `processContents="lax"` validates if a schema declaration is found and skips strict validation otherwise. **This extension point must exist from the first version**—you cannot add a wildcard after the fact and expect old clients to accept it. JAXB generators can map wildcards to `List<Object>`/`@XmlAnyElement`; verify by testing.

Do not use `xs:any processContents="skip"` to bypass validation for untrusted input. Wildcards expand the surface area; enforce namespace allowlists, size limits, parser safety, and explicit authorization.

### 8.2. Versioning by Namespace or Endpoint

Example v1 and v2:

~~~text
v1 namespace: urn:example:orders:v1
v2 namespace: urn:example:orders:v2

WSDL:
  /ws/v1/orders.wsdl
  /ws/v2/orders.wsdl

SOAP operation QName:
  {urn:example:orders:v1}SubmitOrderRequest
  {urn:example:orders:v2}SubmitOrderRequest
~~~

Both versions can share the underlying business service through separate mappers. Contract v1 preserves legacy behavior; v2 introduces new semantics. Versioning increases maintenance/testing cost, but it is clearer when changes affect types, ordering, security policies, or business meaning.

### 8.3. Namespace and `schemaLocation` Are Two Distinct Concepts

- `targetNamespace` forms QNames for schema components.
- `schemaLocation` tells resolvers where to locate included/imported schema resources.
- Changing the schema file URL does not change QNames.
- Changing the namespace alters QNames, requiring new client bindings.
- You can serve schemas from a new URL with the same namespace when QNames stay constant, provided artifacts remain deterministic and versionless URLs do not unexpectedly mutate contents.

Never trust `xsi:schemaLocation` supplied by a SOAP caller to fetch XSDs or network resources. The server must use local/trusted schemas and strict parser policies.

## 9. Testing the Contract with Schemas and Old Clients

### 9.1. Four Minimum Fixtures

Maintain version-controlled XML files:

| Fixture | Purpose |
| --- | --- |
| `submit-order-v1-request.xml` | Old client request without `preferredDelivery` |
| `submit-order-v2-request.xml` | New request with `preferredDelivery` |
| `submit-order-v1-response.xml` | Old response without new field |
| `submit-order-v2-response.xml` | New response with new field |

Golden fixtures should include the **complete SOAP Envelope/Header/Body**, not just the payload root, whenever compatibility depends on SOAPAction, WS-Addressing, security, namespaces, or SOAP 1.1/1.2. Redact credentials, X.509 test material, and PII; fixtures must never contain real tokens.

### 9.2. Validate Against Both Old and New Schemas

In CI, keep both `orders-v1.xsd` and `orders-v2.xsd` (or published immutable schema artifacts). Run the matrix:

- Old request → new schema: **must pass** if backward compatibility is the goal.
- New request → new schema: pass.
- New request → old schema: document that it **may fail** on unknown elements; the test proves the need for gating/versioning.
- Old response → new client/new schema: pass if the new client treats the field as optional.
- New response → old client/old schema: **must actually be tested**, never assumed to pass.
- New server response omitting field → old client: usually must pass if old XML structure is preserved.

Java XSD validator example:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;
import javax.xml.transform.stream.StreamSource;

SchemaFactory factory =
    SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI);

// Block external access; supply XSD from trusted local resources.
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

var schema = factory.newSchema(localSchemaFile);
var validator = schema.newValidator();

try (InputStream xml = getClass().getResourceAsStream(
        "/fixtures/submit-order-v1-request.xml")) {
    validator.validate(new StreamSource(xml));
}
~~~

`localSchemaFile` must be a provisioned `File`/`Source`; check `getResourceAsStream` for `null` and I/O errors. This snippet illustrates a validator using a **trusted local XSD** without downloading schemas from URLs inside XML input. Production test code needs real resource paths and error assertions.

### 9.3. Use the Old Generated Client—Do Not Regenerate It in Tests

A common CI mistake is regenerating JAXB classes from the **new WSDL** on every build and testing the new response against those new classes. That does not test the old client. Preserve the old contract/client artifacts, for example:

~~~text
compatibility-tests/
  old-client/
    generated-sources/        # JAXB classes from the released v1 WSDL
    schema/orders-v1.xsd
  new-server/
    schema/orders-v2.xsd
    endpoint-under-test/
  fixtures/
    old-request.xml
    new-request.xml
    old-response.xml
    response-with-new-element.xml
~~~

In the pipeline, compile the `old-client` module from the released generated sources or an immutable versioned dependency artifact. Never run XJC on the new WSDL inside that module. Then feed the **actual old client** the response generated by the new server over the serializer/HTTP SOAP stack, with schema validation configured just like production.

### 9.4. An Old XSD Rejecting an Unknown Element Is a Governance Signal

A minimal validation test:

~~~java
@Test
void oldSchemaRejectsResponseWithNewElement() throws Exception {
    var validator = oldSchema.newValidator();

    try (var xml = resource("/fixtures/response-with-new-element.xml")) {
        assertThrows(SAXException.class,
            () -> validator.validate(new StreamSource(xml)));
    }
}
~~~

Expecting rejection only applies when the old XSD does not declare the new element and the fixture places it in a strict schema position. Use this test to **prove the need for response gating or versioning**, not to dismiss rejection as a bug in the old client. If the production old client disables XSD validation and its JAXB parser ignores unknown fields, verify using that exact runtime/artifact.

### 9.5. Test That New Clients Handle Old Responses Missing the Field

If the new XSD declares the field optional, the new client should read old responses:

~~~java
SubmitOrderResponseV2 response =
    unmarshaller.unmarshal(oldResponseSource,
                           SubmitOrderResponseV2.class)
        .getValue();

assertNull(response.getEstimatedDeliveryDate());
assertEquals(
    DeliveryMethod.STANDARD,
    responseMapper.toResult(response).preferredDelivery());
~~~

`SubmitOrderResponseV2`, mappers, and factories are illustrative generated/application types; if the JAXB result is a different `JAXBElement`, adjust to match the generated API. Default assertions belong in the application mapper, while the JAXB DTO reflects the absent state unless schema/bindings apply schema defaults.

### 9.6. Test the Spring-WS Server Accepting Old Requests

You can use `MockWebServiceClient` to send Body payloads to the dispatcher in the application context:

~~~java
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

Source request = new StringSource("""
    <ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
      <ord:requestId>REQ-1001</ord:requestId>
      <ord:buyerId>BUYER-42</ord:buyerId>
      <ord:items/>
    </ord:SubmitOrderRequest>
    """);

client.sendRequest(withPayload(request))
      .andExpect(noFault());
~~~

This is a skeleton needing imports and a context configured with endpoints, marshallers, and resolvers. If production uses `PayloadValidatingInterceptor`, make sure the test config registers the new XSD as well; `MockWebServiceClient` does not automatically verify HTTP Servlet security, SOAP transport headers, or partner WS-Security merely because a payload reached the dispatcher.

### 9.7. Test Wire Responses with the Old Client over Real HTTP

For response backward compatibility, prefer an integration test:

~~~mermaid
sequenceDiagram
    participant T as Compatibility test
    participant S as New Spring-WS server
    participant C as Old v1 generated client
    T->>S: Valid SubmitOrder request
    S-->>T: SOAP response from new server
    T->>C: Forward exact v1/v2 response bytes
    C->>C: XSD v1 validation + JAXB v1 unmarshal
    alt Response omits new field
        C-->>T: Pass
    else Response includes new field
        C-->>T: Pass or fail per actual parser
    end
~~~

Use responses produced by **the real production serializer/message factory** at least once. A test that simply unmarshals with JAXB v1 without schema validation only tells you what that parser does, not whether the production SOAP client behaves the same way.

## 10. Contract Compatibility in Spring-WS Configuration

### 10.1. Publish the New XSD from the Right Artifact

Abbreviated contract-first configuration example:

~~~java
@EnableWs
@Configuration
public class SoapContractConfig extends WsConfigurerAdapter {

    @Bean
    XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders-v2.xsd"));
    }

    @Bean(name = "orders")
    DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        var wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace("urn:example:orders:v1");
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
~~~

This is an abbreviated legacy-style Spring-WS configuration. `WsConfigurerAdapter` may be deprecated or have a newer recommended style depending on version; in new code, use the configuration API matching your dependency (e.g., implementing `WsConfigurer` if available). Verify that the running endpoint actually serves `orders.wsdl` with `orders-v2.xsd`; do not just assert that the bean exists.

The example keeps the v1 `targetNamespace` when the additive field has been proven backward-compatible for consumers. If a v2 contract is needed, update namespaces consistently across request/response types, QNames, WSDL messages, marshaller contexts, and endpoint mappings—do not rename only the XSD filename.

### 10.2. Endpoint DTOs Should Not Decide Response Versions on Their Own

An endpoint may return a JAXB response DTO:

~~~java
@Endpoint
public class OrdersEndpoint {

    private final OrderService service;

    public OrdersEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(
        namespace = "urn:example:orders:v1",
        localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {
        var command = requestMapper.toCommand(request);
        var result = service.submit(command);
        return responseMapper.toV1Response(result);
    }
}
~~~

Generated DTOs, mappers, and services are illustrative types. A safe pattern is ensuring `toV1Response` **does not emit new fields** for the v1 contract even if the domain result includes estimated delivery. A v2 endpoint uses its own mapper or verified capability policy to emit the field. Never let a shared Java response DTO marshal every field automatically just because JAXB annotations exist.

### 10.3. Server-Side Schema Validation

`PayloadValidatingInterceptor` can validate requests and/or responses against a schema. When adding an optional field:

- The server-side request validator uses the new schema so old clients omitting the field are accepted.
- The response validator uses the schema matching **the response contract actually emitted**.
- If the server serves both v1 and v2, do not validate every response against a single XSD regardless of operation/endpoint version.
- The validator should fail in CI if a response mapper emits a field with the wrong order, namespace, or type.
- Security parser settings must continue blocking external schemas/DTDs and never load schemas dynamically from payloads.

### 10.4. WSDL Imports/Includes Must Be Packaged Consistently

`xs:include` and `xs:import` have different `targetNamespace` rules; when a module uses multiple schemas, check that every referenced resource is published and resolvable. A WSDL returning HTTP 200 while an import points to a 404 path is a broken contract deployment. A golden test can fetch the WSDL, resolve all `schemaLocation`/`wsdl:import` links from the trusted server, and assert they match expected versions/hashes.

## 11. Automatically Detecting Contract Drift

### 11.1. Diff XSD/WSDL as an API Surface

Plain text diffs often flag noisy formatting changes and miss semantics; use schema-aware diffs or review rulesets. Example CI checklist:

| Change | Typical risk level | Suggested gate |
| --- | --- | --- |
| Add optional element at end of sequence | Potentially backward-compatible for receiving requests | Pass after two-way tests |
| Add required element | Breaking for old producers | Fail |
| Change `minOccurs=0` to `1` | Breaking | Fail |
| Change type `xs:string` to numeric/date | Breaking | Fail |
| Reduce `maxLength`/numeric range | May reject previously valid payloads | Fail / manual review |
| Add enum value | May break strict generated consumers | Manual / compat test |
| Remove element/operation | Breaking | Fail / version |
| Change namespace/QName | Breaking | Fail / version |
| Add optional response element | Risky for old strict consumers | Require old-client proof / gating |
| Change SOAPAction/WS-Addressing Action | May misroute calls | Fail unless versioned / tested |
| Change fault detail/type | Client exception mapping may break | Require fault contract tests |
| Change WS-SecurityPolicy | May break interop/security | Security review + partner test |

### 11.2. Contract Build Manifest

You can record a manifest in your release pipeline (outside this lesson in real projects):

~~~yaml
contract:
  service: Orders
  namespace: urn:example:orders:v1
  wsdlSha256: "<hash-of-published-wsdl>"
  schemas:
    - path: orders-types.xsd
      sha256: "<hash-of-published-xsd>"
  clientsTested:
    - partner-java-v1
    - partner-dotnet-v1
    - internal-java-v2
  compatibility:
    oldRequestToNewServer: verified
    newResponseToOldClient: gated
~~~

Hashes confirm the exact artifact version tested. They **do not by themselves prove** schemas are semantically compatible; client tests and consumer inventories remain necessary. Never place secrets or private certificate material in manifests.

## 12. Four Compatibility Levels to Evaluate

A contract change can be **schema-compatible** without being **behavior-compatible**. Reviews should separate at least four layers:

| Level | Question | Example failure |
| --- | --- | --- |
| XML/schema compatibility | Does the instance validate against the consumer's XSD? | Client v1 rejects unknown element |
| Binding/runtime compatibility | Do JAXB/SAAJ/Axiom/serializers parse and marshal properly? | Primitive field cannot distinguish absent from 0 |
| Semantic compatibility | Does the same old request yield the same meaning/result? | Absent shifts from `STANDARD` to `EXPRESS` |
| Operational/security compatibility | Do WSDL, endpoints, TLS, WS-Security, and timeouts still work? | WSDL import 404, Action changed, signature coverage mismatch |

### 12.1. Schema-Compatible Does Not Mean Semantic-Compatible

Adding an optional `preferredDelivery` keeps all old XML requests valid, but if the application changes the default, old requests keep identical bytes while producing different outcomes. That is a **semantic breaking change**.

### 12.2. Semantic-Compatible Does Not Mean Runtime-Compatible

Business logic may preserve `STANDARD` behavior, yet the server response adds an element that a schema-validating old client rejects; runtime integration still breaks. Likewise, WSDL types may look right while the JAXB generator alters numeric or presence properties.

### 12.3. Runtime-Compatible Does Not Mean Operational-Compatible

A JAXB client might parse the new response in a local test, yet fail in production when an API gateway enforces the old schema, WS-Security signs the Body, or SOAPAction routing differs.

## 13. Release Workflow for an Additive Change

~~~mermaid
flowchart TD
    A["Propose field + semantics"] --> B["Review XSD/WSDL diff"]
    B --> C{"Request, response, or both?"}
    C --> D["Analyze old/new producer-consumer"]
    D --> E["Update schema + JAXB + mapper"]
    E --> F["Test old fixtures, schemas, and generated client"]
    F --> G{"Old client compatible?"}
    G -- "No" --> H["Gate field / version contract"]
    G -- "Yes" --> I["Deploy server supporting optional field"]
    H --> I
    I --> J["Monitor old clients and SOAP errors"]
    J --> K["Opt-in new clients"]
    K --> L["Expand emitting/accepting field by capability"]
    L --> M["Deprecate, roll back, or introduce v2 if needed"]
~~~

### 13.1. Pre-Merge Review Gate

- Define field name, QName, type, cardinality, nillable, enum values, and max length.
- Document absent/empty/nil/unknown-value semantics clearly.
- State whether the change affects requests, responses, or both.
- Identify supported client/server versions, including third-party consumers.
- Run schema diffs and test matrices against old schemas/clients.
- Inspect actually published WSDL/schema artifacts, not just source files.
- Review default mappings, database migrations, and side effects.
- Review WS-Security signatures, SOAPAction/WS-Addressing, and fault contracts if headers or operations change.

### 13.2. Deployment Gate

1. Deploy the server supporting the optional request field while accepting absence.
2. Preserve legacy default behavior for old clients.
3. Monitor metrics: validation faults, unknown values, and operation failures by partner/client version.
4. Enable the feature/capability for new client cohorts once the server is ready.
5. If a new response field carries risk, **withhold emitting it** for unverified clients by default.
6. Expand partner by partner with clear halt/rollback thresholds.
7. Communicate v1 support timelines; retire v1 only once the consumer inventory confirms migration.

### 13.3. Rollback

For an additive optional request field, the server can usually disable processing of the field or ignore the capability to return to legacy behavior; however, new requests already sending the field would be rejected by a server rolled back to the old schema. Never roll back the server to the old schema while new clients still send the new payload unless the client feature is disabled first.

If the server already emitted the new response field and then rolls back to the old response, new clients must tolerate its absence. That is why new clients should always treat optional fields as genuinely optional rather than assuming the server always sends them.

## 14. Operational Metrics During Version Transitions

Do not watch only HTTP 200. Track metrics without exposing sensitive data:

| Metric | Meaning |
| --- | --- |
| `soap_requests_total` by operation/partner/version | Distribution of client versions |
| `xsd_validation_failures_total` by schema version | Detects incompatible payloads |
| `unknown_element_events_total` | Client/parser encountering unrecognized fields |
| `missing_optional_field_total` | Tracks clients not yet sending the new field |
| `unsupported_enum_value_total` | Clients sending new/out-of-contract values |
| `soap_fault_total` by fault code | Distinguishes contract, business, and security errors |
| `wsdl_schema_resolution_failures_total` | Broken imports/includes |
| `client_version_capability_total` | Clients opted into the new field |
| `old_client_response_parse_failures_total` | Signal of broken backward compatibility |

Metric labels must have bounded cardinality. Use registered partner/version identifiers—never raw user IDs, payload fields, or request contents as labels. Never log full SOAP Envelopes to hunt for unknown elements if Headers carry tokens or PII.

## 15. Practices to Avoid When Simply Adding an Optional Field

| Anti-pattern | Impact | Safer approach |
| --- | --- | --- |
| Adding a required element | Old clients omit it and new schema rejects | Make optional with defined fallback, or version |
| Adding a response field and emitting to all clients immediately | Strict old clients reject it | Test old clients and gate the field |
| Testing only against the new schema | Ignores old consumer XSDs | Keep old schemas/generated artifacts |
| Regenerating the old client in CI from the new WSDL | Stops testing the actual old client | Pin released artifacts |
| Inserting a field mid-`xs:sequence` | May break positional/parser assumptions | Prefer appending at the end and test ordering |
| Changing `minOccurs=0` to required | Breaking | Fail / version |
| Treating `nillable=true` as optional | Confuses absent with nil | Define each state explicitly |
| Treating schema `default` as business fallback | Behavior depends on parser/validator | Explicit tested application mapper |
| Using Java field initializers as defaults | Provider/binding behavior varies | Apply defaults at boundary after unmarshalling |
| Adding enum constants assuming old clients understand | Strict enum mappings can fail | Unknown enum policy / versioning |
| Editing source XSD but forgetting WSDL/artifacts | Runtime serves stale schema | Inspect deployed WSDL/imports |
| Using only `MockWebServiceClient` | Misses HTTP and old SOAP client behavior | Real HTTP integration tests |
| Treating lenient JAXB as a compatibility guarantee | Breaks if config/provider changes | Consumer artifact tests |
| Letting a v1 mapper emit all domain fields | Unexpectedly leaks new response fields | Separate mapper per contract |
| Defaulting absent fields from profiles without review | Changes old client semantic behavior | Keep legacy default or opt-in |
| Gating on unauthenticated body `clientVersion` | Callers can spoof capabilities | Trusted partner registry/identity |
| Skipping WSDL import checks | Partner codegen fails to load schemas | Resolve imports in CI |

## 16. Review Checklist for Optional Elements

### XSD and XML shape

- Are element name, QName, and namespace exact?
- Is `minOccurs="0"` paired with the intended default `maxOccurs`?
- Is `nillable="true"` genuinely needed?
- How are empty strings, whitespace, absent, nil, and unknown enums handled?
- Is the field placed properly in the sequence without altering existing elements?
- Are type, range, and length limits appropriate?

### JAXB and application

- Does generated source represent absence as `null`, a wrapper, or `isSet`?
- Can numeric zero/`false` be distinguished from absent if business logic requires it?
- Is `JAXBElement<T>` needed to preserve nil/presence?
- Are defaults applied at a single application boundary?
- Do new clients tolerate responses from old servers?
- Is the old generated client kept as a separate pinned artifact in CI?

### WSDL and Spring-WS

- Does the published WSDL serve the new schema with all imports/includes resolving?
- Does `PayloadValidatingInterceptor` validate requests/responses against the right schema version?
- Did `@PayloadRoot`, SOAPAction, and WS-Addressing Action remain unchanged as intended?
- Are SOAP Fault details/namespaces affected?
- Do `WebServiceTemplate` clients parse with the exact released JAXB/schema artifacts?
- Does the server v1 response mapper avoid emitting new fields to old clients?

### Rollout and production

- Was the new server deployed before new clients started sending the field?
- Is the new response field gated by verified capability?
- Do legacy defaults preserve old behavior?
- Are metrics broken down by contract/client version and fault code?
- Is there a rollback plan covering both new client requests and new server responses?
- Were tests run against real Java/.NET or partner SOAP stacks?

## 17. Practical Exercises

**Exercise 1.** Add `preferredDelivery` of type `xs:string` at the end of `xs:sequence` with `minOccurs="0"`. Why can old client requests remain valid on the new server?

**Exercise 2.** The new server emits a response containing `preferredDelivery`, while an old client validates against the old XSD. Why doesn't `minOccurs="0"` on the server's schema help the old client understand the new element?

**Exercise 3.** Distinguish three instances: element absent, element empty, and `xsi:nil="true"`. What XSD declarations permit each form?

**Exercise 4.** An optional `xs:int` is mapped by JAXB to `int`. Why is it hard for the application to tell an old client omitting the field from a new client sending `0`? Name two mapping approaches that preserve presence.

**Exercise 5.** An XSD element has `default="STANDARD"`, and an old client omits the element. Why should you not rely on the XSD default as your business fallback?

**Exercise 6.** Why can adding the enum value `SAME_DAY` break an old generated client even without adding a new element?

**Exercise 7.** The WSDL source references `orders-v2.xsd`, yet the production endpoint still returns the old schema. List the steps to check artifacts, resource packaging, and deployment.

**Exercise 8.** Design how a server preserves v1 responses while adding a field for v2 clients. Which reliable capability mechanisms can gate it?

**Exercise 9.** Why must CI preserve the old v1 generated client instead of running XJC again against the current WSDL?

**Exercise 10.** An old JAXB client ignores unknown elements when schema validation is off. Is that enough to publish the new response to all partners?

**Exercise 11.** Propose a test matrix covering v1/v2 requests, v1/v2 responses, old/new XSDs, and SOAP 1.1/1.2.

**Exercise 12.** When should you use an `xs:any` extension point, and when should you create a v2 namespace/endpoint?

**Exercise 13.** If an absent `preferredDelivery` is mapped to `EXPRESS` instead of `STANDARD`, at which layer is this a breaking change even though XSD validation still passes?

**Exercise 14.** Describe the server-before-client rollout for a new request field and the deployment sequence when adding a new response field.

**Exercise 15.** Write a test proving the old generated client accepts a new server response **without** the new element, then test a response **with** the new element to record actual behavior.

### Core Answer Hints

- **1–2:** The new server's schema permits absence; the old consumer still uses the old schema, so unknown elements can be rejected.
- **3:** Absent requires `minOccurs=0`; nil requires `nillable=true`; empty is a present element with empty lexical content valid for its type.
- **4:** Use wrapper `Integer` or a primitive paired with a presence indicator/`isSet`.
- **5:** Schema defaults apply during schema processing when an element is present and empty; business fallbacks for absence should be defined and tested in application code.
- **6:** Strict enum consumers may reject unrecognized literals.
- **7:** Check packaged classpath resources, WSDL beans, servlet URLs, build artifacts, and caches/proxies.
- **8–10:** Tie capability to trusted identity/registry; lenient JAXB behavior must be proven on the production artifact/runtime.
- **11–12:** Test both producer-consumer directions; wildcards must be designed upfront, while major type or semantic changes usually require versioning.
- **13–15:** Semantic breaking; deploy a server accepting absence before clients emit the field; pin the old generated client and test wire responses.

## References

- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/) — `minOccurs`, `maxOccurs`, `nillable`, element declarations, and schema validation.
- [W3C — XML Schema Part 2: Datatypes](https://www.w3.org/TR/xmlschema-2/) — simple types, lexical/value spaces, and facets.
- [Jakarta XML Binding Specification](https://jakarta.ee/specifications/xml-binding/) — JAXB binding, marshalling/unmarshalling, and generated models.
- [Spring Web Services Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — contract-first, XSD/WSDL publishing, endpoint mapping, `PayloadValidatingInterceptor`, and client/server tests.
- [Spring-WS API — DefaultWsdl11Definition](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/wsdl/wsdl11/DefaultWsdl11Definition.html) — publishing WSDL from schemas and WSDL 1.1 definitions.
- [JAXB Unmarshaller API](https://jakarta.ee/specifications/xml-binding/4.0/apidocs/jakarta.xml.bind/jakarta/xml/bind/unmarshaller) — unmarshalling, schema association, and validation event handlers.
- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/wsdl.html) — messages, portType, binding, service, and types.

**Remember:** adding an optional element is only a one-directional schema change. Separately verify **old client → new server** and **new server → old client**; understand absent/empty/nil/default; preserve namespaces, sequences, and generated artifacts; place business defaults at a single boundary; publish the right WSDL/XSD; and use **real old clients** to prove new responses do not break consumers. If response compatibility cannot be proven, preserve the old response, gate the field, or release a new contract version.
