# Designing Request and Response Messages Before Writing Endpoints

In **Spring Web Services (Spring-WS)**, a Java endpoint is just one implementation of a service contract. Under the **contract-first** approach, the integration team must agree on the **request message**, **response message**, field semantics, error rules, and compatibility **before** writing methods annotated with `@Endpoint` or generating JAXB classes. If you start from Java method signatures and "push" data types out to XML, the contract easily leaks internal details and becomes unstable when integrating across multiple systems.

This lesson belongs to the **Contract Design** section of the `SPRING_WEB_SERVICES` module: it focuses on how to make design decisions and realize XSD/WSDL for a SOAP operation. Related topics such as JAXB, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing are connected right where message design affects them.

## Learning Objectives

After this lesson, you will be able to:

- Analyze business requirements into a request/response message pair with clear meaning for both client and server.
- Design root elements, QNames, namespaces, field ordering, XSD types, cardinalities, and `minOccurs`/`nillable` rules.
- Separate business data from communication and security metadata; define success responses and conditions that must produce a SOAP Fault.
- Author XSDs usable for publishing WSDL, generating JAXB classes, and routing Spring-WS endpoints by payload root.
- Produce sample XML payloads, field tables, compatibility rules, and test scenarios **before an endpoint exists**.

## 1. Start from Business Interaction, Not from Java

Consider a purchasing system (client) sending orders to an order-processing system (server). Both sides need a `SubmitOrder` operation. Hypothetical business requirements:

1. The client sends a **unique request ID** (`requestId`) so the server can detect retries after a connection drop.
2. The client provides `buyerId` and a list of items, each line containing `sku` and `quantity`.
3. The client may optionally send a desired delivery date (`requestedDeliveryDate`) and a note (`clientComment`).
4. The server generates `orderId`, determines the acceptance status and timestamp; the client must not choose `orderId`.
5. The server responds once **accepted**, which does not mean goods are delivered or payment succeeded.
6. If data is invalid, the buyer lacks permission, or the system fails, the client needs a meaningful error and clarity on whether to retry.
7. Published fields must remain stable for Java, .NET, or other SOAP platform clients.

Before writing code, decide **what constitutes an operation, who owns which data, and when the operation counts as complete**.

| Design Question | Decision for Example | Impact on Contract |
| --- | --- | --- |
| What is the operation name? | `SubmitOrder` | Two root elements: `SubmitOrderRequest`, `SubmitOrderResponse` |
| Which data is the client responsible for? | `requestId`, `buyerId`, item list | Required fields in the request |
| Which data is the server responsible for? | `orderId`, `status`, `acceptedAt` | Fields in the response |
| How many item lines? | At least one | XSD defines repeating `item` with `minOccurs=1` |
| Valid quantity? | 1 to 999 per line | Restricted type `xs:positiveInteger` with `maxInclusive` |
| Is delivery date required? | No | `minOccurs=0` |
| What does the server return on acceptance? | Order ID and status | Meaningful response, not a boolean `success` |
| When a request fails? | SOAP Fault with contract error code where appropriate | Fault policy separated from success responses |

One key decision: **product prices are not in the request** in this example because the server is responsible for determining prices at processing time. If the business requires pre-quoted prices, you must add design rules for quotes, currencies, decimal precision, and price confirmation; do not casually add `double price` to the payload.

## 2. Draft Request/Response at the XML Level First

We choose the contract namespace `urn:example:procurement:orders:v1`, denoted `ord` in the examples.

### 2.1. Expected Request

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:procurement:orders:v1">
  <ord:requestId>REQ-2026-0001</ord:requestId>
  <ord:buyerId>BUYER-15</ord:buyerId>
  <ord:items>
    <ord:item>
      <ord:sku>SKU-001</ord:sku>
      <ord:quantity>2</ord:quantity>
    </ord:item>
    <ord:item>
      <ord:sku>SKU-009</ord:sku>
      <ord:quantity>1</ord:quantity>
    </ord:item>
  </ord:items>
  <ord:requestedDeliveryDate>2026-12-05</ord:requestedDeliveryDate>
  <ord:clientComment>Deliver during business hours</ord:clientComment>
</ord:SubmitOrderRequest>
~~~

### 2.2. Expected Response

~~~xml
<ord:SubmitOrderResponse xmlns:ord="urn:example:procurement:orders:v1">
  <ord:requestId>REQ-2026-0001</ord:requestId>
  <ord:orderId>ORD-8742</ord:orderId>
  <ord:status>ACCEPTED</ord:status>
  <ord:acceptedAt>2026-11-27T02:00:00Z</ord:acceptedAt>
  <ord:estimatedDeliveryDate>2026-12-05</ord:estimatedDeliveryDate>
</ord:SubmitOrderResponse>
~~~

In this example, `ACCEPTED` means the request created an intake record; `PENDING_REVIEW` (to be defined in the XSD) means the request was recorded but requires review. Neither promises that delivery has completed. `estimatedDeliveryDate` is the server's estimate and may be absent. `requestedDeliveryDate` is the client's **preference**, not a server commitment.

The two XML snippets above are **payloads inside the SOAP Body**. At the transport layer, Spring-WS wraps them in a SOAP Envelope. XSD defines payload structure; WSDL defines operations and bindings. A SOAP request does not attach the XSD/WSDL files on every call.

### 2.3. Finalize the Field List Using a Contract Table

| Message | Field | Logical Type | Required? | Decided By? |
| --- | --- | --- | --- | --- |
| Request | `requestId` | 8–64 char code matching pattern | Yes | Client |
| Request | `buyerId` | Code up to 64 chars | Yes | Client |
| Request | `items.item` | List of at least 1 element | Yes | Client |
| Request | `item.sku` | Item SKU code | Yes | Client |
| Request | `item.quantity` | Integer from 1 to 999 | Yes | Client |
| Request | `requestedDeliveryDate` | `xs:date` | No | Client |
| Request | `clientComment` | String up to 500 chars | No | Client |
| Response | `requestId` | Correlated request ID | Yes | Server echoes received ID |
| Response | `orderId` | Server-assigned order ID | Yes | Server |
| Response | `status` | `ACCEPTED` or `PENDING_REVIEW` | Yes | Server |
| Response | `acceptedAt` | `xs:dateTime` | Yes | Server |
| Response | `estimatedDeliveryDate` | `xs:date` | No | Server |

Beyond data types, document **semantics**: whether codes are case-sensitive, which identity domain `buyerId` belongs to, retention period for `requestId`, what counts as a duplicate submission, which state transitions are valid, and how the client should handle outcomes. XSD alone cannot express all of those business rules.

## 3. Realizing the Contract in XSD

Once both sides agree on the draft, create `orders.xsd` (UTF-8 example):

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:procurement:orders:v1"
    targetNamespace="urn:example:procurement:orders:v1"
    elementFormDefault="qualified">

  <!-- Codes passed across the system boundary. -->
  <xs:simpleType name="CodeType">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="64"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="RequestIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="8"/>
      <xs:maxLength value="64"/>
      <xs:pattern value="[A-Za-z0-9._-]+"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="QuantityType">
    <xs:restriction base="xs:positiveInteger">
      <xs:maxInclusive value="999"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="CommentType">
    <xs:restriction base="xs:string">
      <xs:maxLength value="500"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="OrderItemType">
    <xs:sequence>
      <xs:element name="sku" type="ord:CodeType"/>
      <xs:element name="quantity" type="ord:QuantityType"/>
    </xs:sequence>
  </xs:complexType>

  <xs:complexType name="OrderItemsType">
    <xs:sequence>
      <xs:element name="item" type="ord:OrderItemType"
                  minOccurs="1" maxOccurs="unbounded"/>
    </xs:sequence>
  </xs:complexType>

  <xs:simpleType name="AcceptanceStatusType">
    <xs:restriction base="xs:string">
      <xs:enumeration value="ACCEPTED"/>
      <xs:enumeration value="PENDING_REVIEW"/>
    </xs:restriction>
  </xs:simpleType>

  <!-- Root element of the request. -->
  <xs:element name="SubmitOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="ord:RequestIdType"/>
        <xs:element name="buyerId" type="ord:CodeType"/>
        <xs:element name="items" type="ord:OrderItemsType"/>
        <xs:element name="requestedDeliveryDate"
                    type="xs:date" minOccurs="0"/>
        <xs:element name="clientComment"
                    type="ord:CommentType" minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <!-- Root element of the response. -->
  <xs:element name="SubmitOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="ord:RequestIdType"/>
        <xs:element name="orderId" type="ord:CodeType"/>
        <xs:element name="status" type="ord:AcceptanceStatusType"/>
        <xs:element name="acceptedAt" type="xs:dateTime"/>
        <xs:element name="estimatedDeliveryDate"
                    type="xs:date" minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

</xs:schema>
~~~

This is an illustrative XSD 1.0: it defines two **global elements** corresponding to the two root messages. Those `complexType` definitions can be reused across other operations in the same namespace if needed. Giving the request/response root elements anonymous `complexType` definitions in the example typically allows generated JAXB code to map directly to the root element; exact output depends on the JAXB generation tool.

### 3.1. Interpreting Every XSD Decision Accurately

**A QName consists of namespace URI and local name.** `{urn:example:procurement:orders:v1}SubmitOrderRequest` differs from `{urn:example:procurement:orders:v2}SubmitOrderRequest`, even though both share the same local name. The prefix `ord` is merely a notation in the document.

**`elementFormDefault="qualified"`** requires locally declared child elements in the example to carry the contract namespace. If the sender omits the namespace on `quantity`, the document no longer conforms to the XSD, even though the tag visibly reads `quantity`.

**`xs:sequence` enforces order.** `requestId` must precede `buyerId`; `items` must precede `requestedDeliveryDate`. SOAP clients building XML via strings easily get this order wrong. Clients generated from XSD/JAXB reduce this risk, yet still require testing the emitted XML.

**`minOccurs` defines cardinality.** By default `minOccurs=1`, `maxOccurs=1`; `minOccurs=0` means the element may be omitted; `maxOccurs="unbounded"` permits unlimited repetition per XSD. Here `items` is required and each `items` must contain at least one `item`. In production systems, agree on maximum line counts and message size limits outside XSD to prevent oversized requests.

**XSD types define XML value domains.** `QuantityType` requires a positive integer up to 999; `AcceptanceStatusType` permits only two fixed values. `CodeType` constrains length but **does not guarantee the code exists in the database**; an all-whitespace string can still pass `minLength`. If disallowed, add appropriate XSD facets and business validation.

### 3.2. Absent, Empty, and `xsi:nil` Are Different

For an optional field:

~~~xml
<!-- Valid: clientComment is omitted. -->
<ord:items xmlns:ord="urn:example:procurement:orders:v1">...</ord:items>

<!-- Valid under CommentType: element is present, empty string. -->
<ord:clientComment xmlns:ord="urn:example:procurement:orders:v1"></ord:clientComment>
~~~

These two snippets only illustrate **omitted** vs. **empty**; they do not form a complete request. In the current XSD, `clientComment` has `minOccurs="0"` while `nillable` defaults to `false`, so:

~~~xml
<!-- INVALID under this XSD: missing nillable="true". -->
<ord:clientComment
    xmlns:ord="urn:example:procurement:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

is invalid. If the system genuinely needs to distinguish "not sent", "sent empty", and "explicitly set to null", define those semantics alongside `minOccurs`/`nillable` from the start. For multi-partner messages, simply **omitting the element** is usually cleaner when three distinct states are unnecessary.

### 3.3. Date and Time Rules

`xs:date` looks like `2026-12-05`, while `xs:dateTime` looks like `2026-11-27T02:00:00Z`. For `acceptedAt`, the contract should clarify that the server always returns UTC, or require an explicit time offset by implementation convention. **Simply using `xs:dateTime` in XSD 1.0 does not force every value to carry a timezone.** Systems across time zones will struggle to agree on the exact instant without an added convention.

## 4. Designing Message Semantics to Prevent Integration Bugs

### 4.1. A Request Is a Business Command; a Response Is a Meaningful Outcome

`SubmitOrderRequest` must state what the client is requesting. `SubmitOrderResponse` must give the client **enough information to proceed**: which request, which order was created, in what status it was accepted, and when.

Do not return only:

~~~xml
<success>true</success>
~~~

because the client does not know the newly created order ID and cannot reconcile after timeouts or investigate failures. Nor should you stuff all outcomes into a free-form string like `resultText` and force clients to parse English/Vietnamese text. Machine-readable codes should use agreed XSD types/enumerations; descriptive text is only for human operators.

### 4.2. Define Duplicate-Submission Behavior Before Implementation

Because `SubmitOrder` has side effects, network failures easily lead to the case where **the server accepted the order, but the client never received the response**. If the client retries unconditionally, the system could create two orders for a single intent.

Recommended integration rules for `requestId`:

- Identify a single order-creation intent within a buyer's scope, e.g., unique key `(buyerId, requestId)`.
- If the same key and **same business data** are resent within the retention window, the server returns the same acceptance outcome (`orderId`, status, and `acceptedAt` per agreement) without creating a new order.
- If the same key arrives with a **different payload**, reject it as a duplicate conflict; never silently update the prior order.
- Both sides must agree on key retention duration, identity scope, payload comparison method, and retry policy.

This is a **business/implementation rule**; XSD does not create idempotency by itself. For a different operation such as read-only `GetOrderStatus`, the contract will have different idempotency characteristics.

### 4.3. Separate Metadata from Payload

In SOAP, the same piece of data can end up in the wrong place if responsibilities aren't separated:

| Data | Recommended Placement | Reason |
| --- | --- | --- |
| `buyerId`, `items`, `requestId` | SOAP Body per business XSD | Represents content, identity, and semantics of the `SubmitOrder` command |
| Technical correlation ID | SOAP Header or tracing mechanism per policy | Correlates logs across services |
| Auth tokens, signatures, WS-Security timestamps | SOAP Header per WS-Security | Message-protection mechanism |
| Target address, endpoint URL | Client configuration / WSDL / infrastructure | Not a business field |
| Failure error codes | SOAP Fault, optionally with structured detail | Follows SOAP fault semantics |

Do not let the client self-declare `acceptedAt`, access rights, or signature verification results in the Body and treat them as trusted data. WS-Security, certificates, and TLS require policies verified independently of the business XSD.

## 5. Decide Errors Before Writing the Endpoint

A contract containing only the happy path is incomplete. In SOAP, **SOAP Fault** is the protocol-level error reporting mechanism; successful business responses should not be abused as an arbitrary error bag.

Illustrative rule table:

| Scenario | Where Error Is Detected | Recommended Representation |
| --- | --- | --- |
| Request missing `buyerId`, quantity 0, wrong element order | XSD validation | SOAP Fault for invalid request |
| `buyerId` is well-typed but does not exist | Business processing | SOAP Fault with structured business code |
| Buyer is not authorized to place orders | Authentication/authorization | Reject per security policy without leaking sensitive details |
| Same `requestId`, different payload | Idempotency check | SOAP Fault with conflict code |
| Server temporarily unable to process due to dependency outage | Infrastructure/business | Server-side SOAP Fault; retry per policy |
| Order received but requires review | Valid business outcome | Success response with `PENDING_REVIEW` |

In SOAP 1.1, `Client` is typically used for request errors and `Server` for processing errors; SOAP 1.2 uses `Sender`/`Receiver` concepts and a different Fault XML structure. Business errors may require a typed `detail` schema, such as codes `UNKNOWN_BUYER`, `INVALID_ITEM`, `DUPLICATE_REQUEST_ID`. However, **to publish explicit WSDL faults, you must design the corresponding message/fault declarations and bindings**; do not assume `DefaultWsdl11Definition` automatically turns every Java exception into a WSDL fault.

Sample SOAP 1.1 Fault illustrating the payload:

~~~xml
<soap:Fault xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <faultcode>soap:Client</faultcode>
  <faultstring>Order request conflicts with an existing requestId</faultstring>
  <detail>
    <ord:OrderFault xmlns:ord="urn:example:procurement:orders:v1">
      <ord:code>DUPLICATE_REQUEST_ID</ord:code>
      <ord:requestId>REQ-2026-0001</ord:requestId>
    </ord:OrderFault>
  </detail>
</soap:Fault>
~~~

`OrderFault` above is a **proposed additional error contract**, not yet declared in the sample `orders.xsd` in Section 3. In a production system, declare the fault detail schema, add the WSDL fault if partners require it, and configure exception/fault resolvers so runtime responses match the contract. `faultstring` is only a human-readable description: clients should branch on stable error codes, not string-match prose.

## 6. From Request/Response XSD to WSDL and Spring-WS Endpoint

### 6.1. XSD and WSDL Answer Different Questions

- **XSD**: what elements, types, namespaces, optionality, and repetition make up `SubmitOrderRequest`/`SubmitOrderResponse`?
- **WSDL 1.1**: what input/output messages does `SubmitOrder` use, what is the SOAP binding, and what address does the client send to?
- **JAXB**: maps XSD elements to corresponding Java classes/objects.
- **Spring-WS endpoint**: receives the payload root by QName, unmarshals it, and invokes business logic.
- **SOAP client**: builds contract-compliant XML, wraps it in a SOAP message, and reads responses/faults.

WSDL 1.1 typically contains `types` referencing the XSD, `message`, `portType`, `binding`, and `service`. An equivalent logical summary:

~~~text
Service: OrdersService
Port/Binding: OrdersPort (SOAP 1.1, document/literal)
Operation: SubmitOrder
  Input:  {urn:example:procurement:orders:v1}SubmitOrderRequest
  Output: {urn:example:procurement:orders:v1}SubmitOrderResponse
Endpoint URI (local environment): http://localhost:8080/ws
~~~

This is a conceptual summary, **not a complete WSDL XML file**. A deployed service must publish the actual WSDL and verify the exact QNames, binding, operations, address, and security policies. With SOAP 1.1 document/literal, each Body typically carries a single root element matching the designed message.

### 6.2. Configuring WSDL from XSD

Spring-WS provides `DefaultWsdl11Definition`; illustrative configuration (assuming `MessageDispatcherServlet` is mapped to `/ws/*`, and `orders.xsd` is on the classpath):

~~~java
@Configuration
@EnableWs
public class OrdersWsdlConfiguration {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace(
                "urn:example:procurement:orders:v1");
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
~~~

With suffix-based WSDL generation (`Request`/`Response`), the two global elements `SubmitOrderRequest` and `SubmitOrderResponse` can be paired into the `SubmitOrder` operation. Inspect the published WSDL, typically at `/ws/orders.wsdl` under the matching servlet mapping, instead of assuming operations and addresses match design intent. For WSDL contracts signed off with partners, publishing a static WSDL may be more suitable than regenerating it at runtime.

Note: `MessageDispatcherServlet`/Spring Boot autoconfiguration, starter dependencies, JAXB version, and servlet settings must be completed in a real application; the snippet above intentionally focuses on the **link between XSD and WSDL**.

### 6.3. Write the Endpoint Only After the Contract Stabilizes

Assuming Java types were generated from the XSD via JAXB in package `com.example.orders.schema`, Spring-WS can route by payload root:

~~~java
@Endpoint
public class SubmitOrderEndpoint {

    private static final String NS =
            "urn:example:procurement:orders:v1";

    private final SubmitOrderApplicationService service;
    private final SubmitOrderResponseMapper responseMapper;

    public SubmitOrderEndpoint(
            SubmitOrderApplicationService service,
            SubmitOrderResponseMapper responseMapper) {
        this.service = service;
        this.responseMapper = responseMapper;
    }

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {
        // Business service validates buyer, SKU, and idempotency.
        SubmissionResult result = service.submit(request);
        return responseMapper.from(result);
    }
}
~~~

`SubmitOrderApplicationService`, `SubmissionResult`, and `SubmitOrderResponseMapper` are illustrative abstractions implemented by the application. Exact JAXB signatures depend on generated code: sometimes `JAXBElement`/factories are needed instead of the root object directly. Marshaller/unmarshaller and endpoint adapter configuration must match the Spring-WS/JAXB version in use; Spring Boot 3+/Spring Framework 6+ use Jakarta JAXB (`jakarta.xml.bind`) rather than legacy `javax.xml.bind`.

**Key point:** the QName in `@PayloadRoot` comes from the designed XSD contract, not the Java class name. Changing the namespace or root element name in the XSD affects endpoint mapping and clients, even if business code is untouched.

### 6.4. Clients Must Produce Contract-Matching XML

A SOAP client can use `WebServiceTemplate` and `Jaxb2Marshaller`:

~~~java
// Assumes template is configured with URI, JAXB marshaller,
// unmarshaller, and timeout / security policies.
SubmitOrderRequest request = new SubmitOrderRequest();
request.setRequestId("REQ-2026-0001");
request.setBuyerId("BUYER-15");

// JAXB-generated item collections may expose live lists.
// Populate item, quantity, dates, and comments per schema.

SubmitOrderResponse response =
    (SubmitOrderResponse) template.marshalSendAndReceive(request);
~~~

This snippet illustrates usage, **not a complete runnable program**. XJC-generated classes can vary in getters, `JAXBElement` wrappers, and `xs:date`/`xs:dateTime` mappings; generate clients from the actual XSD/WSDL and inspect the marshaled SOAP XML. When a client receives a SOAP Fault, `WebServiceTemplate` follows its fault-handling path; never cast a fault into `SubmitOrderResponse`.

## 7. Designing for Compatibility Across Versions and Platforms

Contract design for enterprise integration must consider compatibility **right when choosing names, namespaces, and optionality**.

| Contract Change | Risk | Mitigation |
| --- | --- | --- |
| Renaming `SubmitOrderRequest` local name | Older endpoints fail to match payload | Introduce a new operation/version or controlled migration |
| Changing namespace `...:v1` to `...:v2` | All QNames change | Version explicitly; update clients and mappings in sync |
| Adding a required request field | Older clients omit the field | Avoid within the same contract version |
| Adding an optional request field (`minOccurs=0`) | New server must accept absence; old server may reject unknown field | Bidirectional testing and handling rules |
| Adding an optional response field | Older clients with strict schema validation may reject new XML | Test with clients generated from older WSDLs |
| Changing status enum | Older clients may not understand the new value | Evaluate versioning/enum extensibility strategy |
| Reordering elements in `xs:sequence` | Older XML fails new XSD validation | Avoid unless following a planned transition |
| Switching SOAP 1.1 ↔ SOAP 1.2 | Envelope namespace, content type, and faults differ | Publish new binding and retest everything |
| Changing `xs:integer` to `xs:string` | Generated JAXB types and validation change | Plan migration; usually requires a new version |

There is no universal rule that "adding an optional field is always backward-compatible": **clients validating against a fixed schema may immediately reject new fields**. Test both `old client → new server` and `new client → old server` across officially supported versions.

Conventions to lock down upfront:

- Namespace naming and versioning rules; XML prefixes can vary, while the URI is part of the QName.
- Error code and status value conventions, plus enum extensibility.
- Timezone/time precision, currency, and decimal precision if used by the domain.
- Maximum lengths for strings, lists, attachments, and overall SOAP message size.
- Rules for unknown fields, duplicate requests, timeouts, retries, logging, and sensitive data.

## 8. How Does Message Design Relate to Security?

In Spring-WS, XSD/WSDL and endpoints are only part of the integration. When finalizing the contract, write a dedicated **security specification**:

1. How client/server use HTTPS/TLS; whether mTLS is required; CA and certificate rotation procedures.
2. Whether WS-Security is used for XML signatures, timestamps, tokens, or SOAP encryption; where algorithms and protected elements are defined.
3. `buyerId` is a business parameter, **not proof of the caller's identity**. Identity and order-creation permissions must come from trusted authentication/authorization and then be checked against `buyerId`.
4. Safe server XML parsing: block XXE via parser/provider settings, limit size/depth, validate against XSD, prevent XPath injection, and verify signatures cover the exact elements used in business logic.
5. Log `requestId`, correlation IDs, and error codes for traceability; avoid logging tokens, private keys, sensitive fields, or entire SOAP payloads unnecessarily.

**WS-Security cannot be achieved simply by adding a `signature` field to the request XSD.** Signature/timestamp verification belongs to dedicated libraries and interceptors such as WSS4J integration; policy documents, WSDL/WS-Policy (if used), and partner tests must align.

## 9. Testing the Contract Before Writing Endpoint Logic

Create valid and invalid **XML fixtures** and run XSD validation, review XML with integration partners, inspect the expected WSDL, and test client code generation using tools from target platforms. Many steps can be completed before implementing business logic.

### 9.1. Data Test Matrix

| Input/Condition | Expected | Test Type |
| --- | --- | --- |
| Sample request with 2 `item`s, quantities 2 and 1 | Valid | XSD and sample payload |
| Missing `buyerId` | Invalid | XSD validation |
| `quantity=0` or `1000` | Invalid | XSD validation |
| `items` with no `item` | Invalid | XSD validation |
| `requestedDeliveryDate` omitted | Valid | `minOccurs=0` |
| `clientComment` longer than 500 characters | Invalid | XSD validation |
| `requestId` containing whitespace | Invalid | XSD pattern |
| Changing `ord` prefix while keeping namespace URI | Still valid if structure unchanged | QName |
| Changing request namespace URI | Invalid under v1 schema | Namespace/QName |
| Swapping order of `buyerId` and `requestId` | Invalid | `xs:sequence` |
| Same `requestId`, same content resent | Returns same result, no new order | Idempotency integration test |
| Same `requestId`, different content | Conflict fault per contract | Integration test |
| Non-existent buyer | Business fault with exact code | Application/SOAP fault test |
| Invalid signature/timestamp when WS-Security enabled | Rejected, business logic not executed | Security test |

**XSD validation cannot verify** whether a buyer exists, whether an SKU is active for sale, authorization, idempotency, or digital signatures. Those require tests at their respective layers.

### 9.2. Testing Spring-WS After Implementation

Once the endpoint is written, use `MockWebServiceClient` to feed XML requests into Spring-WS and assert responses/faults; for SOAP clients use `MockWebServiceServer`. Key assertions:

- Does the Body root element have the right namespace and local name; does the endpoint match `@PayloadRoot`?
- Does the response carry the matching `requestId`, valid `orderId`, and contract-compliant enum and timestamp?
- Is the response XML actually valid against the XSD, including element order?
- On errors, are the SOAP Fault code/detail accurate without leaking stack traces?
- Can a client generated from the WSDL marshal/unmarshal the server's XML?
- Behind a reverse proxy, is `soap:address` in the WSDL reachable externally?
- Do retries after timeouts avoid creating duplicate orders?

For cross-platform partners, test the **wire XML**, not just Java objects. JAXB can produce valid Java objects whose serialized XML on the wire has wrong namespaces, ordering, optionality, or SOAP version.

## 10. Practical Contract-First Design Workflow You Can Apply Right Away

~~~mermaid
flowchart TD
    A["Gather business requirements"] --> B["Finalize operations and semantics"]
    B --> C["List request/response and data ownership"]
    C --> D["Choose QNames, namespaces, types, optionality"]
    D --> E["Write XSD and sample XML"]
    E --> F["Define SOAP Faults, retries, security"]
    F --> G["Publish/verify expected WSDL"]
    G --> H["Validate XML and test JAXB/.NET client generation"]
    H --> I{"Both sides approve contract?"}
    I -- "No" --> D
    I -- "Yes" --> J["Implement endpoint and SOAP client"]
    J --> K["Test XSD, WSDL, faults, and compatibility"]
~~~

Before starting `@Endpoint`, the minimum handoff package should include: versioned XSD, sample or finalized WSDL, valid request/response XMLs, field and semantics table, error table, idempotency/timeout rules, security policy, and compatibility matrix. This documentation lets Java developers, QA, and cross-platform SOAP partners share **one** contract instead of reverse-engineering source code.

### Self-Check Questions

1. Why should `SubmitOrderRequest` not contain a client-supplied `orderId` in this problem?
2. With `xs:sequence`, what happens if the client sends `buyerId` before `requestId`?
3. How does `minOccurs="0"` differ from `nillable="true"`? Can the two attributes substitute for each other?
4. Why does `SubmitOrderResponse` with `status=ACCEPTED` not mean the order has been delivered?
5. When a client resends the same `requestId` after a timeout, what rules must the server satisfy to avoid duplicates?
6. At which layers must a SOAP Fault for `UNKNOWN_BUYER` be defined and tested?
7. Why can changing a namespace URI or adding an enum value break clients even when Java methods do not change?
8. Why can XML that passes XSD validation still be rejected by WS-Security or business rules?

**Key takeaway:** Contract-first begins with **stable wire messages and semantics**. Only when request/response structures, schemas, faults, security, and compatibility rules are agreed upon do the Spring-WS endpoint and SOAP client have a verifiable implementation target.
