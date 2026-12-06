# Contract Errors, Business Errors, Technical Errors, and Security Errors

## 1. Why Error Classification Is Part of the SOAP Contract

In a **contract-first** SOAP service built with **Spring Web Services (Spring-WS)**, clients need to distinguish at least four categories of failures:

1. **Contract errors:** the message does not conform to the SOAP protocol, XSD, WSDL binding, or published XML rules.
2. **Business errors:** the XML may be valid, yet the operation is rejected due to business rules, state, or resource permissions.
3. **Technical errors:** the system failed to complete processing due to infrastructure issues or deployment bugs.
4. **Security errors:** identity, tokens, signatures, timestamps, certificates, or authorization fail policy checks.

If every failure turns into a `soap:Server` Fault with `faultstring="Internal Error"`, the client cannot tell whether to fix the request, ask the user to change input data, wait and retry, or contact the integration team. Conversely, if the server puts stack traces, SQL, and certificate details into a SOAP Fault, partners may inadvertently receive sensitive data.

A **SOAP Fault** is the SOAP protocol's standard structure for representing message-processing errors. It does not automatically replace a **business error catalog**, nor does it guarantee that every failure has a SOAP reply: when a TLS handshake fails or a connection drops after server processing, the client may receive no Envelope at all.

This lesson belongs to the **SOAP Fault** chapter of the **SPRING_WEB_SERVICES** module, situated in the context of XSD/WSDL design, JAXB/OXM, endpoints and SOAP clients, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

### Objectives

After this lesson, you will be able to:

- Classify errors by **origin, meaning, remediation responsibility, and client next steps**.
- Identify SOAP 1.1 Fault and SOAP 1.2 Fault components without mixing the two formats.
- Design XSD/WSDL for **typed Fault details** in request-response operations.
- Translate application exceptions into SOAP Faults via Spring-WS exception resolvers without leaking internals.
- Distinguish **business rejections in responses** from **business Faults**.
- Handle XML validation and WS-Security errors from interceptors, even before an endpoint is invoked.
- Handle SOAP Faults on the client, isolate HTTP/TLS/timeout errors, and build safe retry/idempotency strategies.
- Write contract tests, security tests, and interoperability tests covering the full error matrix.

## 2. Overview of Error Boundaries

A SOAP request has multiple potential points of failure:

```mermaid
flowchart TD
    A[SOAP client] --> B[DNS/TCP/TLS/HTTP transport]
    B --> C[SOAP Envelope and Header processing]
    C --> D[XML/XSD validation, JAXB/OXM]
    D --> E[Spring-WS endpoint]
    E --> F[Application service and authorization]
    F --> G[Domain policy and transaction]
    G --> H[Database, broker, downstream]
    C -. SOAP protocol/security Fault .-> X[Error/Fault handling]
    D -. Contract error .-> X
    E -. Application exception .-> X
    F -. Business/security exception .-> X
    H -. Technical error .-> X
    X --> Y{Can send SOAP response?}
    Y -->|Yes| Z[SOAP Fault or response per WSDL]
    Y -->|No| W[HTTP/transport failure, unknown outcome]
```

This diagram shows boundaries, not a fixed ordering of every interceptor. In Spring-WS, `MessageDispatcherServlet`, `MessageDispatcher`, endpoint mappings, endpoint adapters, endpoint interceptors, and exception resolvers participate according to actual configuration. TLS/proxies can reject connections **before Spring-WS runs**; a WS-Security interceptor can reject messages **before the handler method runs**.

### 2.1. Four-Category Error Matrix

| Category | Symptom | Example | Detection layer | What should the client do? |
| --- | --- | --- | --- | --- |
| **Contract** | QName, XSD, SOAP version, required header, or WSDL binding mismatch | `GetStatusRequest` wrong namespace; missing `shipmentId` | XML/SOAP stack or contract adapter | Fix data, codegen, WSDL, or binding; do not retry verbatim |
| **Business** | Syntax valid, yet rules forbid the action | Shipment locked, invalid state transition | Application/domain policy | Fix business conditions or handle structured rejection code |
| **Technical** | Service or infrastructure unresponsive | Database timeout, downstream unavailable | Infra/application boundary | Monitor, evaluate retryability; watch idempotency/unknown outcome |
| **Security** | Fails authentication, integrity, timestamp, or authorization policy | Invalid XML signature, untrusted certificate, wrong tenant | TLS/WS-Security/security + application | Fix credentials/policy/permissions; do not hammer retries |

**A single incident can cross multiple boundaries.** For instance, XML tampered with after signing may cause both an invalid signature and a schema-invalid payload. The system must emit a consistent, information-safe public error rather than dumping every internal diagnostic to the client.

## 3. SOAP Faults Differ from HTTP Statuses and Business Rejections

A SOAP Fault is a **SOAP message**. HTTP status sits at the **transport layer**. A `state="REJECTED"` field inside response XML is a **contract-defined business outcome**, not automatically a SOAP Fault.

| Observation | SOAP Envelope present? | Reasonable interpretation |
| --- | --- | --- |
| HTTP 200 with `GetShipmentStatusResponse` | Yes, Body holds response | Normal SOAP response received; still inspect business status |
| HTTP 500 with SOAP 1.1 Fault | Yes, Body holds `Fault` | SOAP error; read code/reason/detail |
| HTTP 401 from reverse proxy | Possibly not | Transport/gateway authentication error; may not have reached Spring-WS |
| TLS handshake failed | No | Connection/security error before SOAP |
| Connection timeout after sending request | Uncertain | Unknown whether server processed/committed |
| HTTP 200 with response `status=REJECTED` | Yes | Rejected per business contract; do not assume business success |

In the SOAP 1.1 over HTTP binding, **SOAP Faults usually accompany HTTP 500** per binding rules; however, proxies, servlet containers, transport adapters, and pre-SOAP failures can still yield other status codes. SOAP 1.2's HTTP binding has its own rules; do not mechanically apply every SOAP 1.1 assumption.

### 3.1. Why HTTP 200 Is Not Enough

Given this contract:

```xml
<sh:CreateShipmentResponse xmlns:sh="urn:example:shipment:v1">
  <sh:requestId>REQ-1042</sh:requestId>
  <sh:state>REJECTED</sh:state>
  <sh:reasonCode>LIMIT_EXCEEDED</sh:reasonCode>
</sh:CreateShipmentResponse>
```

HTTP 200 may simply mean the request-response exchange succeeded and **business logic decided to reject**. The client must read `state` and `reasonCode`. If a client checks only the HTTP status, it may falsely display "Shipment created successfully".

### 3.2. Fault Does Not Automatically Mean "Retry"

A `Sender/Client` Fault usually indicates the request needs fixing. A `Receiver/Server` Fault indicates a failure on the processing side, yet **does not guarantee retrying is safe**. For a data-creating command, the server may have committed before failing to deliver the response. Retry safety must rest on **idempotency and operation semantics**, not the fault code alone.

## 4. SOAP 1.1 Fault Structure

Example of a contract error due to an invalid `shipmentId`:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:sh="urn:example:shipment:v1">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Invalid shipment request</faultstring>
      <detail>
        <sh:ShipmentFaultDetail>
          <sh:code>INVALID_SHIPMENT_ID</sh:code>
          <sh:correlationId>CORR-1042</sh:correlationId>
        </sh:ShipmentFaultDetail>
      </detail>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

Key elements:

| Element | Meaning | Notes |
| --- | --- | --- |
| `faultcode` | QName expressing SOAP fault category | SOAP 1.1 defines `VersionMismatch`, `MustUnderstand`, `Client`, `Server` |
| `faultstring` | Human-readable explanation | Not a stable processing code; never include stack traces |
| `faultactor` | Actor generating the error, optional | Not required in every Fault |
| `detail` | Application content for SOAP Body errors, optional | Should have a clear schema if clients parse it programmatically |
| `ShipmentFaultDetail` | Application global element with public QName | Must align with XSD/WSDL when typed Faults are published |

`detail` does not replace `faultcode`. Errors can emit a protocol-level Fault without typed application detail. Conversely, when clients need to understand a stable business code, use a code inside a typed detail or a structured response per WSDL.

### 4.1. Four Common Standard `faultcode` Values in SOAP 1.1

- **`VersionMismatch`**: Envelope namespace/version is unsupported.
- **`MustUnderstand`**: SOAP node could not process a mandatory header targeted at it.
- **`Client`**: message could not be processed normally due to an issue with the sender-supplied message.
- **`Server`**: processing-side issue, not solely due to a malformed message.

Do not use `Client`/`Server` as detailed business error codes. `LIMIT_EXCEEDED`, `SHIPMENT_STATE_INVALID`, or `REPLAY_DETECTED` should be modeled in a public error taxonomy if your application needs them.

## 5. SOAP 1.2 Fault Structure Differs from SOAP 1.1

In SOAP 1.2, a Fault uses `Code`, `Reason`, optional `Node`, `Role`, and `Detail`, and **`Subcode`** allows expressing more specific fault types.

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:sh="urn:example:shipment:v1">
  <env:Body>
    <env:Fault>
      <env:Code>
        <env:Value>env:Sender</env:Value>
      </env:Code>
      <env:Reason>
        <env:Text xml:lang="en">
          Invalid shipment request
        </env:Text>
      </env:Reason>
      <env:Detail>
        <sh:ShipmentFaultDetail>
          <sh:code>INVALID_SHIPMENT_ID</sh:code>
          <sh:correlationId>CORR-1042</sh:correlationId>
        </sh:ShipmentFaultDetail>
      </env:Detail>
    </env:Fault>
  </env:Body>
</env:Envelope>
```

| Characteristic | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Client fault category | `Client` | `Sender` |
| Server fault category | `Server` | `Receiver` |
| Protocol-level detailed code | Typically application QName when extended | Recursive `Subcode` structure |
| Explanation | `faultstring` | `Reason/Text` with `xml:lang` |
| Details | `detail` | `Detail` |
| Common HTTP media type | `text/xml` | `application/soap+xml` |

**Never copy SOAP 1.1 Fault XML and merely rename the namespace to SOAP 1.2.** Message factory, WSDL binding, SOAPAction/Action, code, and reason format must move together. Under either version, clients must read Faults per the agreed SOAP version.

## 6. Classifying Contract Errors: What the Sender Must Fix

Contract errors cover requests failing to match how the SOAP operation is published.

### 6.1. Examples

| Error | Example | Detection point |
| --- | --- | --- |
| XML syntax | Non-well-formed XML or bad encoding | XML parser/message factory |
| SOAP Envelope | Wrong SOAP version/namespace, malformed Body | SOAP stack |
| Header contract | `mustUnderstand` header unrecognized or mistargeted | SOAP runtime/interceptor |
| Payload QName | `CreateShipmentRequest` in v2 namespace sent to v1-only endpoint | Endpoint mapping |
| XSD shape | Missing required element, wrong `xs:sequence` order | Schema validation |
| XSD type | `codAmount="abc"` when XSD requires `xs:decimal` | Schema validation/JAXB |
| WSDL binding | SOAPAction/action/content type violates policy | Transport/binding/mapping |
| Client codegen | Classes generated from mismatched XSD version | JAXB/client proxy + server validation |

**Not all of these emit the same Fault automatically.** Cases like SOAP version mismatch have dedicated protocol Faults; schema validation may yield a Client/Sender Fault; rejected HTTP Content-Types may stop at transport; unmapped requests may hit routing errors without business-typed details.

### 6.2. XML Schema Is Not Checked Completely by Default

Successful JAXB unmarshalling does not implicitly enforce every XSD facet. In Spring-WS you can use `PayloadValidatingInterceptor` or configure schema validation via OXM in the appropriate context.

Example XSD:

```xml
<xs:element name="shipmentId" type="tns:ShipmentIdType"/>

<xs:simpleType name="ShipmentIdType">
  <xs:restriction base="xs:token">
    <xs:minLength value="1"/>
    <xs:maxLength value="40"/>
  </xs:restriction>
</xs:simpleType>
```

An 80-character `shipmentId` may still bind into a Java `String` if validation is not enabled. If the endpoint keeps executing, the system has lost a contract-enforcement layer. Verify by **sending real SOAP XML** and asserting that the use case is not invoked.

### 6.3. Do Not Silently "Repair" Broken Contracts

Avoid:

- Rewriting QName v2 to v1 via string replacement.
- Ignoring unknown fields disallowed by XSD v1.
- Coercing `codAmount="abc"` to 0.
- Accepting SOAP 1.2 simply because the Body resembles SOAP 1.1.

When a client breaks the contract, errors should be deterministic and point toward fixing the WSDL/XSD or version—never silently transforming the request into a different meaning unknown to the sender.

## 7. Classifying Business Errors: Valid XML, Unacceptable Decision

Business errors occur **after SOAP/XSD/JAXB have all succeeded**:

- `SHIPMENT_ALREADY_DELIVERED`: cannot cancel a delivered shipment.
- `INVALID_STATE_TRANSITION`: moving directly from `CREATED` to `DELIVERED` is forbidden.
- `LIMIT_EXCEEDED`: account exceeded its COD limit.
- `PICKUP_SLOT_FULL`: pickup time window is at capacity.
- `REQUEST_ID_CONFLICT`: same idempotency key with a different payload.
- `ACCOUNT_INACTIVE`: account suspended per policy.
- `INVALID_DATE_WINDOW`: `end` is not after `start` even though both are valid `xs:dateTime` values.

**The same business rule can be represented differently depending on the WSDL.** For instance, attempting to book a full slot is an expected outcome and can be conveyed in a `REJECTED` response. An invalid state can be published as a typed SOAP Fault. What matters is that clients handle it under **one consistent contract**, rather than forcing every business rejection into a Fault.

### 7.1. When to Use a SOAP Fault for Business Errors

Use a typed Fault when:

- The operation explicitly publishes `wsdl:fault` and clients branch on an exceptional path.
- The caller sends a command violating cross-field rules or disallowed states.
- The error has a stable code, message, and semantics.
- Both client and server agree on the fault code and retryability semantics.

For example, `INVALID_STATE_TRANSITION` can be a Sender/Client Fault if the request attempts a state transition the service disallows, with `detail` carrying the public code.

### 7.2. When to Use a Business Rejection in the Response

Some APIs prefer:

```xml
<sh:CreateShipmentResponse
    xmlns:sh="urn:example:shipment:v1">
  <sh:requestId>REQ-1042</sh:requestId>
  <sh:state>REJECTED</sh:state>
  <sh:reasonCode>LIMIT_EXCEEDED</sh:reasonCode>
</sh:CreateShipmentResponse>
```

This is a **business response**, not a SOAP Fault. It makes sense when rejection is an expected displayable outcome that does not require an exception channel.

Avoid designs where the exact same `LIMIT_EXCEEDED` is sometimes a SOAP Fault and sometimes a `REJECTED` response without a clear distinction rule. Client codegen and monitoring become inconsistent.

### 7.3. Authorization Failures Intersecting with Business Logic

A caller lacking permission to view a specific `shipmentId` may represent a security **authorization failure**, even though it depends on domain state. Never collapse every "not permitted" case into an ordinary business error; doing so can leak resource or tenant existence. The public error contract may intentionally unify `NOT_FOUND` and `ACCESS_DENIED` when required by the threat model.

## 8. Classifying Technical Errors: Availability and Unknown Outcome

Technical errors typically stem from:

- Unavailable connection pool or database.
- Downstream SOAP/REST service timeout.
- Broker rejecting messages, overloaded queue.
- XML marshalling bug or misconfiguration.
- Internal conversion bugs, null pointers, memory/resource exhaustion.
- Transaction/constraint failures not mapped to a domain code.

Never put `DataIntegrityViolationException`, SQL table names, hostnames, stack traces, or internal messages into `faultstring`. Instead, return a generic code such as `SERVICE_TEMPORARILY_UNAVAILABLE` or `PROCESSING_ERROR`, paired with a non-sensitive correlation ID.

### 8.1. "Technical" Does Not Mean "Safe to Retry"

If a `CreateShipment` command committed before the server failed to send the SOAP response, the client may see a timeout. From the client's perspective, that is an **unknown outcome**, not proof the shipment was never created.

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as Spring-WS service
    participant DB as Database
    C->>S: CreateShipment(requestId=REQ-1042)
    S->>DB: INSERT shipment + idempotency record
    DB-->>S: COMMIT OK
    Note over S,C: Connection lost before sending SOAP response
    C--xS: Timeout / connection reset
    Note over C: Cannot conclude command did not execute
    C->>S: GetShipmentByRequestId(REQ-1042)
    S-->>C: Created SHP-51042
```

A client retrying with a **new** `requestId` can create duplicate shipments. Design **idempotency keys**, uniqueness constraints, payload fingerprints, status lookup endpoints, and bounded retry policies.

### 8.2. When to Use `Receiver/Server` Faults

Typically used for server failures that prevent normal completion and cannot be blamed on the sender's payload, such as `SERVICE_UNAVAILABLE` or masked internal errors. Still, the client must evaluate:

- Is this error recoverable?
- Does the operation have side effects?
- Could a commit have already happened?
- Is there a request ID for lookup/deduplication?
- Does the contract/policy define retry-after/backoff?

A `Receiver` Fault by itself **does not prove** a write operation did not run.

## 9. Classifying Security Errors: Before and After the Endpoint

Security errors can arise at multiple boundaries:

| Detection point | Example | Behavior |
| --- | --- | --- |
| Transport/TLS | Server certificate untrusted, mTLS missing client cert | Connection may fail before SOAP; no SOAP Fault |
| Gateway/HTTP security | Missing/invalid credentials, IP policy denied | May return HTTP 401/403 or gateway-specific response |
| SOAP WS-Security | Invalid signature, expired timestamp, invalid token | SOAP security stack/interceptor may emit policy Fault or reject as configured |
| Application authorization | Authenticated caller lacks permission on tenant/shipment | Denied in application service, mapped safely externally |
| XML parser security | DTD/entity expansion, external resource access, XML wrapping | Blocked at parsing/security stage before business logic |

There is no universal rule that "every security error must be a SOAP `Client` Fault". Behavior depends on security profile, SOAP version, transport, rejection point, and signed WSDL/policy. Certain WS-Security faults have standard-defined namespaces/codes; never invent `wsse:...` codes without verifying interoperability.

### 9.1. Authentication vs. Authorization

- **Authentication:** who is calling? Proven via TLS/mTLS, tokens, certificates, signatures, or trusted mechanisms.
- **Authorization:** is the authenticated caller permitted to act on the specific `accountId`/`shipmentId`?

A SOAP Body with `accountId="A"` or a custom `TenantCode=A` Header is not proof of access rights. Even with a valid signature, the application service must verify permissions on the requested resource.

### 9.2. Do Not Leak Security Information in Faults

Avoid messages such as:

- "Account 829384 exists, but you do not have permission."
- "Private key does not match certificate named ..."
- "Token HMAC signature expected ..."
- "SQL SELECT shipment WHERE owner_id=... failed."

Return only necessary public codes and correlation IDs, storing technical details in protected internal audit/logging systems. Some failures should use generic messages to minimize information leakage.

### 9.3. WS-Security and XML Signature Must Verify the Right Element

Checking "does the Header contain `<Signature>`" is insufficient. The security stack must verify the **cryptographic signature**, which references were actually signed, key trust, timestamp/replay protection, and that **the SOAP Body consumed by the application is the exact content authenticated** under policy. Guard against cases where the signed element differs from the processed element (XML Signature Wrapping).

## 10. Designing an Error Taxonomy: One Table Instead of Random Exceptions

Before writing `@Endpoint`, lock down the public error table:

| Public code | Category | Detection point | Retry identical request? | Disclosure level |
| --- | --- | --- | --- | --- |
| `INVALID_XML` | Contract | Parser/schema | No | Basic |
| `UNSUPPORTED_CONTRACT_VERSION` | Contract | SOAP mapping | No | Public version policy |
| `INVALID_SHIPMENT_ID` | Contract/business input | Cross-field/domain input | No | Permitted field path |
| `INVALID_STATE_TRANSITION` | Business | Domain policy | No unless state changes | Business code |
| `LIMIT_EXCEEDED` | Business | Account policy | No unless limit changes | Business code |
| `REQUEST_ID_CONFLICT` | Business | Idempotency/DB | No | Disclosable ID |
| `SERVICE_TEMPORARILY_UNAVAILABLE` | Technical | Infra/service | Conditionally, bounded | No backend internals |
| `PROCESSING_ERROR` | Technical | Unhandled exception | Not automatically | Correlation ID |
| `AUTHENTICATION_FAILED` | Security | Security boundary | Not until credentials fixed | Minimal |
| `ACCESS_DENIED` | Security | Authorization | No | No resource leakage |

The retry column is only **suggested policy to confirm per operation**. For write commands, even retryable technical codes require an idempotency/unknown-outcome protocol. Public codes are part of the contract: renaming a code or changing its semantics can break clients just like modifying an XSD.

### 10.1. Attributes Worth Publishing

A typed Fault detail may include:

- `code`: machine-readable, stable, versioned code.
- `message`: public message free of sensitive details.
- `correlationId`: ID for correlating logs/traces.
- `violations`: list of `fieldPath` + `code` for validation failures, if needed.
- `retryable`: only when semantics are clearly defined; never substitute a boolean for idempotency.
- `retryAfter`: when the contract publishes retry hints and defines their timing meaning.

Never return full raw XML requests, access tokens, Java exception names, or raw database errors.

## 11. Sample XSD: Request, Response, and Typed Fault Detail

Suppose a shipment service exposes `GetShipmentStatus` with v1 namespace `urn:example:shipment:v1`. The XSD publishes both normal payloads and a global Fault detail:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:shipment:v1"
    targetNamespace="urn:example:shipment:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="ShipmentIdType">
    <xs:restriction base="xs:token">
      <xs:minLength value="1"/>
      <xs:maxLength value="40"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="GetShipmentStatusRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="shipmentId" type="tns:ShipmentIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetShipmentStatusResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="shipmentId" type="tns:ShipmentIdType"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:complexType name="FaultViolationType">
    <xs:sequence>
      <xs:element name="fieldPath" type="xs:string"/>
      <xs:element name="code" type="xs:string"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="ShipmentFaultDetail">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="code" type="xs:string"/>
        <xs:element name="message" type="xs:string"/>
        <xs:element name="correlationId"
                    type="xs:string" minOccurs="0"/>
        <xs:element name="violations" minOccurs="0">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="violation"
                          type="tns:FaultViolationType"
                          minOccurs="1"
                          maxOccurs="unbounded"/>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

This is a **sample XSD**; `ShipmentFaultDetail` can serve as the root of a SOAP Fault detail when the WSDL declares it as a Fault. In SOAP 1.1, this application section sits under `<detail>`. In SOAP 1.2, it sits under `env:Detail`.

Because `violations` is optional, Faults unrelated to specific fields can omit the element. Never create an empty `violations` container when the schema requires at least one `violation` if the container is present.

### 11.1. Error Namespaces and Versioning

When releasing v2 under namespace `urn:example:shipment:v2`, the v2 typed detail should also carry the v2 contract QName if you keep namespaces aligned. Do not return `v2:ShipmentFaultDetail` to a v1 client generated from WSDL v1. The code `INVALID_SHIPMENT_ID` may stay identical if semantics are stable, while the XML shape must match the version.

## 12. WSDL 1.1: Properly Declaring a Typed Fault

An XSD element named `ShipmentFaultDetail` **does not automatically create a `wsdl:fault`**. The WSDL must declare the message, portType fault, and binding fault. Document/literal fragment example:

```xml
<wsdl:message name="GetShipmentStatusInput">
  <wsdl:part name="parameters"
             element="tns:GetShipmentStatusRequest"/>
</wsdl:message>

<wsdl:message name="GetShipmentStatusOutput">
  <wsdl:part name="parameters"
             element="tns:GetShipmentStatusResponse"/>
</wsdl:message>

<wsdl:message name="ShipmentFaultMessage">
  <wsdl:part name="fault"
             element="tns:ShipmentFaultDetail"/>
</wsdl:message>

<wsdl:portType name="ShipmentPortType">
  <wsdl:operation name="GetShipmentStatus">
    <wsdl:input message="tns:GetShipmentStatusInput"/>
    <wsdl:output message="tns:GetShipmentStatusOutput"/>
    <wsdl:fault name="ShipmentFault"
                message="tns:ShipmentFaultMessage"/>
  </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="ShipmentSoap11Binding"
              type="tns:ShipmentPortType">
  <soap:binding
      style="document"
      transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="GetShipmentStatus">
    <soap:operation
        soapAction="urn:example:shipment:v1/GetShipmentStatus"/>
    <wsdl:input>
      <soap:body use="literal"/>
    </wsdl:input>
    <wsdl:output>
      <soap:body use="literal"/>
    </wsdl:output>
    <wsdl:fault name="ShipmentFault">
      <soap:fault name="ShipmentFault" use="literal"/>
    </wsdl:fault>
  </wsdl:operation>
</wsdl:binding>
```

The snippet above is a **fragment**; to make a standalone WSDL you need `wsdl:definitions`, namespace declarations `wsdl`, `soap`, and `tns`, `wsdl:types` importing the XSD, `wsdl:service`, and `soap:address`. Here `tns` is `urn:example:shipment:v1`.

For WSDL 1.1 request-response operations, `wsdl:fault` enables client codegen to treat the typed fault as a published error branch. Verify your Java/JAX-WS/.NET/ESB toolchain, since Fault-to-exception/proxy mapping varies across generators.

### 12.1. Note on One-Way WSDL Operations

A WSDL 1.1 **one-way operation** has only an input, no output, and does not declare a typed Fault on that same operation. Do not claim a one-way client will reliably receive SOAP Fault details when the server throws; under WS-I Basic Profile, the HTTP response to a one-way exchange should not carry a SOAP Envelope.

If an operation must report business error codes within the same exchange, choose request-response or design a published callback/status-query flow.

### 12.2. WSDL Does Not Declare Every Transport Error

TLS handshake failures, DNS failures, or proxy HTTP 401 responses sit outside any WSDL-declared SOAP Fault. The Fault contract covers **SOAP messages that can be generated**, rather than converting every networking failure into typed SOAP exceptions.

## 13. Typed SOAP Fault Example for a Business Error

Suppose a client calls `GetShipmentStatus` with a shipment ID disallowed or not formatted acceptably. A SOAP 1.1 Fault response with the published detail might look like:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:sh="urn:example:shipment:v1">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Shipment request rejected</faultstring>
      <detail>
        <sh:ShipmentFaultDetail>
          <sh:code>INVALID_SHIPMENT_ID</sh:code>
          <sh:message>Shipment identifier is invalid</sh:message>
          <sh:correlationId>CORR-1042</sh:correlationId>
          <sh:violations>
            <sh:violation>
              <sh:fieldPath>shipmentId</sh:fieldPath>
              <sh:code>INVALID_FORMAT</sh:code>
            </sh:violation>
          </sh:violations>
        </sh:ShipmentFaultDetail>
      </detail>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

This example illustrates **invalid format**, not an authorization failure. For a shipment ID that exists yet the caller lacks read rights, return a policy-aligned public error that avoids revealing existence, tenant, or owner.

### 13.1. Separating Root Fault from Field Violations

You can return one overarching code `REQUEST_VALIDATION_FAILED` carrying multiple field errors instead of failing on one field at a time. That lets clients fix multiple issues in one pass; however, bound the number of issues and publish only contract-defined `fieldPath` values.

Do not expose Jakarta Validation message templates directly as contract codes if templates can change across provider upgrades or locales. Map them to stable public codes.

## 14. From Domain Exceptions to SOAP Faults in Spring-WS

A clean architecture keeps business rules in the application/domain layer while the SOAP adapter/resolver decides how errors are represented.

```mermaid
flowchart LR
    A[SOAP request] --> B["@Endpoint: contract mapper"]
    B --> C[Application service]
    C --> D[Domain policy]
    D -->|Business rule fail| E[Domain exception/result]
    E --> F[SOAP exception resolver / adapter]
    F --> G[SOAP Fault Code, Reason, Detail]
```

### 14.1. Internal Coded Exception Independent of SOAP

```java
public enum ShipmentErrorCode {
    INVALID_SHIPMENT_ID,
    INVALID_STATE_TRANSITION,
    LIMIT_EXCEEDED,
    REQUEST_ID_CONFLICT
}

public final class ShipmentBusinessException
        extends RuntimeException {

    private final ShipmentErrorCode code;

    public ShipmentBusinessException(
            ShipmentErrorCode code, String internalMessage) {
        super(internalMessage);
        this.code = code;
    }

    public ShipmentErrorCode getCode() {
        return code;
    }
}
```

This is an illustrative application/domain exception; in a normal Java project place `public` top-level types in separate files as appropriate. `internalMessage` is for controlled internal handling/logging only and must not be copied automatically into `faultstring`.

### 14.2. Thin Endpoint Without String-Concatenated Fault XML

```java
@Endpoint
public final class ShipmentStatusEndpoint {
    private static final String NS = "urn:example:shipment:v1";

    private final ShipmentQueryService service;
    private final ShipmentContractMapper mapper;

    public ShipmentStatusEndpoint(
            ShipmentQueryService service,
            ShipmentContractMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @PayloadRoot(
        namespace = NS,
        localPart = "GetShipmentStatusRequest")
    @ResponsePayload
    public GetShipmentStatusResponse getStatus(
            @RequestPayload GetShipmentStatusRequest request) {

        ShipmentStatus status =
                service.findAuthorized(request.getShipmentId());
        return mapper.toResponse(status);
    }
}
```

`GetShipmentStatusRequest`/`GetShipmentStatusResponse` are JAXB classes generated from the XSD in section 11. `ShipmentQueryService`, `ShipmentContractMapper`, and `ShipmentStatus` are hypothetical application abstractions.

If the service throws `ShipmentBusinessException`, the exception resolver or adapter converts it into a WSDL-compliant Fault. Never catch every exception in the endpoint and return an empty `new GetShipmentStatusResponse()`—that turns a failure into a silent, deceptive "success".

### 14.3. Role of Exception Resolvers

Spring-WS provides the `EndpointExceptionResolver` mechanism. Common implementations include:

- **`SoapFaultMappingExceptionResolver`:** maps exception classes to SOAP Fault definitions (code/reason/locale), with an optional default Fault.
- **`SoapFaultAnnotationExceptionResolver`:** reads annotations on exception classes when appropriate.
- **Custom resolver/extension:** needed when writing XSD/WSDL-compliant **typed Fault detail**, injecting correlation IDs, mapping multiple violations, or handling version differences.

Configuring `SoapFaultMappingExceptionResolver` alone to select `Client`/`Server` **does not automatically guarantee** the Fault `detail` matches `ShipmentFaultDetail` in your XSD. Add a custom detail writer or resolver and inspect the serialized XML.

## 15. Configuring Fault Code/Reason Mapping

Example configuration of `SoapFaultMappingExceptionResolver` for SOAP 1.1:

```java
import java.util.Properties;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;

@Configuration
public class SoapFaultConfiguration {

    @Bean
    public SoapFaultMappingExceptionResolver faultResolver() {
        SoapFaultMappingExceptionResolver resolver =
                new SoapFaultMappingExceptionResolver();

        Properties mappings = new Properties();
        mappings.setProperty(
            ShipmentBusinessException.class.getName(),
            "CLIENT,Shipment request rejected");

        resolver.setExceptionMappings(mappings);

        SoapFaultDefinition fallback = new SoapFaultDefinition();
        fallback.setFaultCode(SoapFaultDefinition.SERVER);
        fallback.setFaultStringOrReason(
            "The service could not process the request");

        resolver.setDefaultFault(fallback);
        return resolver;
    }
}
```

This is an illustrative configuration; include exact package imports and real exception classes. This mapping selects the top-level Fault, **but does not yet produce typed `ShipmentFaultDetail`**, does not distinguish interceptor security failures, and does not provide client idempotency policies.

**Better design for larger projects:** build an application error classification table with versioned public codes and handle translation at the SOAP boundary. When multiple Fault codes map from a single exception class, inspect `getCode()` in a custom resolver; mapping one class to one generic Fault code may be too coarse.

### 15.1. Example of Adding Detail: Responsibilities Without Guessing APIs

A custom resolver can execute:

```text
on ShipmentBusinessException:
    1. Read trusted correlationId from request context.
    2. Map internal error code -> public code + safe message.
    3. Create SOAP 1.1 Client (or SOAP 1.2 Sender) Fault
       according to configured SOAP version/policy.
    4. Create Fault Detail root:
          {urn:example:shipment:v1}ShipmentFaultDetail
    5. Marshal JAXB fault model via XML/SOAP writer into Detail.
    6. Validate resulting Detail XML against versioned XSD.
    7. Record internal diagnostics securely.
```

This is a **design algorithm**, not copy-paste Java API code. In Spring-WS, extend a resolver or use `SoapFault`, `SoapFaultDetail`, and `SoapFaultDetailElement` per your project's library version; avoid building Faults via XML string concatenation. When using JAXB `JAXBElement<T>`, construct the exact root QName; generated JAXB code must align on Jakarta/Javax packages with Spring-WS/runtime.

### 15.2. Mind the Resolver Order

An application may have multiple resolvers: business mapping, technical fallback, security interceptors, validation interceptors. Their ordering and scope determine the final Fault emitted. Test both a domain exception and an unexpected exception to verify the fallback **never shadows** typed business Faults or leaks stack traces.

Errors rejected before the endpoint may **not pass through the same resolver** as exceptions thrown inside application services. Therefore test schema validation, endpoint mapping, and WS-Security rejection independently.

## 16. Errors from `PayloadValidatingInterceptor` Differ from Domain Errors

When XSD validation is enabled, schema-invalid XML can be blocked before `@Endpoint`.

Configuration example:

```java
@Bean
public PayloadValidatingInterceptor shipmentSchemaValidator() {
    PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();
    validator.setSchema(
        new ClassPathResource("xsd/shipment-v1.xsd"));
    validator.setValidateRequest(true);
    validator.setValidateResponse(true);
    return validator;
}
```

Register this bean into the Spring-WS interceptor chain per your actual configuration; merely declaring the bean does not prove the interceptor runs. Test XML with a valid QName that violates the `maxLength` facet and verify the endpoint does not invoke the use case.

### 16.1. Do Not Turn Schema Errors into "Business Errors"

- Missing `shipmentId` or wrong `xs:sequence`: contract error.
- Well-formatted `shipmentId` that does not exist yet: may be business not-found, authorization policy, or empty result per WSDL.
- `shipmentId` already delivered so cancellation is disallowed: state-based business error.
- Database crash during lookup: technical error.

If everything maps to `INVALID_SHIPMENT_ID`, monitoring and clients lose the ability to distinguish contract fixes from data lookups.

### 16.2. Classifying Errors at the SOAP Boundary

A clean error classifier might define:

```text
XML parser/Schema failure -> CONTRACT_INVALID
Unknown payload QName     -> CONTRACT_OPERATION_UNSUPPORTED
Domain validation failure -> BUSINESS_INVALID_REQUEST
State conflict            -> BUSINESS_CONFLICT
Unexpected DB outage      -> TECHNICAL_UNAVAILABLE
WS-Security failure       -> SECURITY_REJECTED
TLS handshake failure     -> TRANSPORT_FAILURE (client side only)
```

Do not force every failure into `ShipmentFaultDetail` if the binding/interceptor cannot emit a compatible SOAP message or if security policy restricts detail content. Fault content policies can legitimately differ across contract, business, and security errors.

## 17. WS-Security and Certificate Failures: Not Every Error Reaches the Endpoint

Spring-WS can integrate WSS4J via a security interceptor, enforcing policies for signatures, timestamps, tokens, and certificates. A message failing policy can be blocked before the application handler runs.

### 17.1. Three Scenarios to Separate

1. **mTLS handshake failure:** untrusted client certificate, server cannot complete TLS; **no SOAP message** reaches the client.
2. **WS-Security signature failure:** HTTP(S) connection may succeed, yet the security header/message fails validation; the stack may emit a policy SOAP Fault or reject as configured.
3. **Application authorization denied:** identity is authenticated, yet lacks resource access; decided in the application service and mapped safely.

Never use `@SoapHeader` to manually parse `wsse:Security` and check for a `<Signature>` string instead of cryptographic verification. Never treat a custom `TenantCode` header as trusted identity.

### 17.2. Security Error Messages Should Be Minimal

Criteria:

- Never disclose private key material or secret verification details.
- Never reveal whether a tenant/resource exists if the caller lacks permission.
- Never log raw WS-Security tokens or sensitive SOAP payloads.
- Maintain internal security audits with permitted correlation IDs/tracing.
- Rate-limit/monitor invalid credential retries to prevent brute-force/lockout/DoS.

### 17.3. Signatures and Faults

A Fault returned after a security failure is **not automatically signed/encrypted** unless an outbound security policy is configured. If partners require signed/encrypted Faults, test actual SOAP response security with WSS4J/client stacks and the signed policy. Never assume request encryption automatically encrypts every Fault response.

## 18. Client Side: Reading a SOAP Fault Differs from Reading a Normal Response

With `WebServiceTemplate`, clients usually call `marshalSendAndReceive(...)` to marshal the JAXB request and unmarshal the JAXB response.

When receiving a SOAP Fault, the template detects the Fault via the message stack and invokes `FaultMessageResolver`. Under the corresponding default setup, `SoapFaultMessageResolver` throws `SoapFaultClientException`; **never coerce a SOAP Fault into `GetShipmentStatusResponse`**.

Example:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.ws.soap.client.SoapFaultClientException;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class ShipmentSoapGateway {
    private final WebServiceTemplate template;

    public ShipmentSoapGateway(WebServiceTemplate template) {
        this.template = template;
    }

    public GetShipmentStatusResponse getStatus(
            GetShipmentStatusRequest request) {

        try {
            Object result = template.marshalSendAndReceive(
                    request,
                    new SoapActionCallback(
                        "urn:example:shipment:v1/GetShipmentStatus"));

            if (!(result instanceof GetShipmentStatusResponse response)) {
                throw new UnexpectedShipmentResponseException();
            }
            return response;

        } catch (SoapFaultClientException fault) {
            throw translateSoapFault(fault);

        } catch (WebServiceIOException transportFailure) {
            throw new ShipmentTransportException(transportFailure);
        }
    }

    private RuntimeException translateSoapFault(
            SoapFaultClientException fault) {
        // Inspect Fault code/reason/detail per SOAP version and WSDL.
        // Never blindly map every Fault to a retryable error.
        return new ShipmentServiceFaultException(
                "Remote SOAP service returned a Fault");
    }
}
```

`UnexpectedShipmentResponseException`, `ShipmentTransportException`, and `ShipmentServiceFaultException` are **application/client adapter classes you define**, not built-in Spring-WS classes. The snippet uses Spring-WS 4.x-style imports; besides `WebServiceIOException`, other HTTP/transport exceptions can occur depending on your stack, so verify actual behavior.

This is a **client boundary sketch**. Returning `fault.getFaultStringOrReason()` is illustrative only; production code should parse typed `detail` by QName/XSD, map public codes to application error types, and handle Faults lacking typed detail. Never use `faultstring` as a logic key.

### 18.1. `JAXBElement` and Response Types

Generated JAXB models sometimes return `JAXBElement<GetShipmentStatusResponse>` instead of the direct class. The client mapper must unwrap appropriately if the root contract requires it and verify the QName. Never mix wrapper unwrapping with the SOAP Fault branch: a Fault is a distinct SOAP message, not a normal JAXB response.

### 18.2. What Should a Client Adapter Throw?

Instead of leaking framework exceptions into the domain, define a hierarchy:

```text
ShipmentGatewayException
  ├── ShipmentContractException
  ├── ShipmentBusinessRejectionException
  ├── ShipmentSecurityException
  ├── ShipmentServiceUnavailableException
  └── ShipmentUnknownOutcomeException
```

These names are **application design examples**, not built-in types. If a client sends a command with side effects and times out, `ShipmentUnknownOutcomeException` states the truth far better than "ShipmentCreationFailed", forcing callers into a status-check/idempotency workflow.

## 19. Retry and Idempotency Strategies by Error Category

| Error category | Automatic retry? | Conditions / notes |
| --- | --- | --- |
| Contract invalid XML/XSD/QName | Usually **no** | Fix client/WSDL/schema; identical request stays invalid |
| Business rejection under fixed conditions | Usually **no** | Retry only after state, permissions, or inputs change |
| Transient technical failure | **Conditionally** | Backoff, retry limits, circuit breaker/SLA; commands need idempotency |
| Security invalid credentials/signature | Usually **no** | Fix credentials/certificate/policy; avoid lockouts and spam |
| Timeout/connection reset | **Outcome cannot be inferred** | Query status by request ID or retry with same idempotency key per contract |
| `Receiver` SOAP Fault on pure query | Possibly | If query is idempotent and error is classified transient |

### 19.1. Idempotency Is Not Built into SOAP by Default

A `CreateShipment` operation should carry a stable `requestId`. The server persists the key scoped to caller/account plus a payload fingerprint so that:

- Same request ID + same payload: return the previous result or in-progress status.
- Same request ID + different payload: reject as a conflict.
- Concurrent requests with same key: enforce unique constraints/transactions so duplicate records are never created.
- Timeout after commit: client looks up by key without generating a new request ID.

A SOAP Fault only describes a call-level failure; it does not solve exactly-once delivery and cannot tell whether a commit happened.

### 19.2. When Should the SOAP Client Retry?

If the UI is running a pure status query, retrying after certain technical Faults may be reasonable. If the client is creating a payment or order, prioritize **status queries** after a timeout or retry with the same idempotency key per policy. After a business-rejection Fault, immediate retries will not change domain rules.

## 20. SOAP Header Errors and `mustUnderstand`

A client sending a mandatory Header not understood by the receiver may get a `MustUnderstand` Fault per the SOAP version and targeting rules. That is a **protocol/contract** error, not `ACCOUNT_BLOCKED`.

SOAP 1.1 example:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:MustUnderstand</faultcode>
      <faultstring>
        Required SOAP header was not understood
      </faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

Distinguish clearly:

- **Header with `mustUnderstand` that the node cannot process:** protocol Fault.
- **Missing `TenantCode` header required by WSDL/policy:** contract validation/security policy may reject, not necessarily `MustUnderstand`.
- **WS-Security header with invalid signature:** security failure.
- **XML-valid tenant header where caller lacks permission:** authorization failure.

Never apply a blanket "if any Header differs from expectations, return MustUnderstand" rule. SOAP 1.1 `actor` and SOAP 1.2 `role`/`relay` create distinct targeting semantics.

## 21. Faults and Contract Versions Across Multiple Endpoints

A Spring-WS application might serve both:

```text
{urn:example:shipment:v1}GetShipmentStatusRequest
{urn:example:shipment:v2}GetShipmentStatusRequest
```

Two distinct QNames can route via `@PayloadRoot` to two endpoint adapters. **Typed Fault details must also match each contract:**

| Request | Fault detail QName if versioned with contract | Testing |
| --- | --- | --- |
| v1 | `{urn:example:shipment:v1}ShipmentFaultDetail` | Validate against v1 XSD/WSDL |
| v2 | `{urn:example:shipment:v2}ShipmentFaultDetail` | Validate against v2 XSD/WSDL |

A shared resolver returning v2 detail to a v1 client can prevent old proxies from unmarshalling the Fault. If business errors are shared, maintain one internal error taxonomy with **version-specific SOAP mappers**.

### 21.1. Do Not Assume Routing or Security Stages Already Know the Version

Failures in the XML parser or TLS can happen before the Body QName is determined. In that case, you cannot arbitrarily construct a v1/v2 typed Fault by guessing a version from the HTTP URL. Return a generic protocol fault, HTTP transport error, or handle per published policy; the priority is leaking zero data and emitting no schema-invalid XML.

## 22. Testing: Verifying Each Error Category Against the Contract

Do not write unit tests solely for Java exceptions. A valid Fault must appear as **real SOAP XML** and be readable by cross-platform clients.

### 22.1. Unit Tests for the Domain Taxonomy

Example:

```java
@Test
void rejectsShipmentInInvalidState() {
    var shipment = Shipment.inState("DELIVERED");

    var error = assertThrows(
            ShipmentBusinessException.class,
            () -> shipment.requestCancellation());

    assertEquals(
            ShipmentErrorCode.INVALID_STATE_TRANSITION,
            error.getCode());
}
```

This is an illustrative example; `Shipment` and `requestCancellation` are hypothetical domain types/APIs. Unit tests do not require the SOAP runtime to prove business rules.

### 22.2. Spring-WS Endpoint Tests

Spring-WS provides `MockWebServiceClient` to send request payloads to the application context and assert responses/Faults. Sketch:

```java
MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);

client.sendRequest(
        withPayload(new StringSource(requestXml)))
      .andExpect(clientOrSenderFault());
```

`clientOrSenderFault()` is a Spring-WS test support matcher (typically statically imported from `ResponseMatchers`); verify the API on your version, then inspect Fault detail QName/code via XML/XPath or SOAP message inspection. The matcher checks only the **Fault category**, not typed details or business error codes.

For published error details, tests must assert:

- Fault code matching the SOAP version.
- Safe Fault reason.
- `ShipmentFaultDetail` with accurate QName and XSD element ordering.
- Public `code` matching the taxonomy.
- Valid `correlationId` containing no secrets.
- `violations` present/absent as appropriate for the error.
- Zero Java stack traces, SQL, hostnames, or certificate secrets.

### 22.3. Schema Validation Tests

Send payloads with:

1. Wrong root QName.
2. Missing `shipmentId`.
3. `shipmentId` exceeding `maxLength`.
4. Elements out of order.
5. Extra elements outside the XSD.
6. Unsupported `mustUnderstand` header.
7. SOAP 1.2 Envelope sent to a SOAP 1.1 binding.

Verify rejection happens at the right boundary and the domain service is **not invoked**. Never assert HTTP 500 alone; confirm whether a SOAP Fault or HTTP-only error occurred and verify any schema details.

### 22.4. Security Tests

Cases to include:

- Missing/untrusted mTLS certificate.
- Invalid WS-Security signature, expired timestamp, invalid token.
- SOAP Body modified after signing.
- Valid caller lacking permission on another tenant's shipment.
- Custom `TenantCode` header differing from authenticated identity.
- Replayed security token/message ID when policy mandates replay protection.

Verify **zero side effects**, proper Fault/transport rejection, and safe logging/auditing. A test showing `@Endpoint` throwing an exception does not prove WSS4J blocked the message.

### 22.5. Technical / Unknown-Outcome Tests

Simulate:

- DB unavailable before transaction: controlled technical error emitted.
- Network reset before server receives request: client sees transport error.
- Network reset **after commit**: client has unknown outcome and queries by request ID.
- Two concurrent retries with the same request ID: no duplicate resource created.
- Internal bug inside resolver: no stack trace leaked into SOAP Fault.
- Downstream SOAP Fault: upstream/downstream error classified properly without copying sensitive partner details into public Faults.

## 23. End-to-End Test Matrix

| Input / event | Classification | Expected response / Fault | Side effect? |
| --- | --- | --- | --- |
| Non-well-formed XML | Contract | Parser/transport/protocol error | No |
| Unknown Body QName | Contract | SOAP routing/contract rejection | No |
| XSD facet violation | Contract | Validation rejection, possibly Client/Sender Fault | No |
| Unsupported SOAP `mustUnderstand` Header | Contract/protocol | `MustUnderstand` Fault per binding | No |
| `INVALID_STATE_TRANSITION` | Business | Typed business Fault or `REJECTED` per WSDL | No state transition |
| `LIMIT_EXCEEDED` | Business | Stable business code; no other data leaked | No shipment created |
| `REQUEST_ID_CONFLICT` | Business | Conflict per contract | No duplicate created |
| DB timeout before commit | Technical | `Server/Receiver` Fault or transport error by failure point | Must verify |
| Timeout after commit | Technical/transport | No SOAP response, unknown outcome | May have committed |
| mTLS handshake fail | Security/transport | No SOAP Fault | Never enters application |
| WS-Security signature fail | Security | Security rejection per SOAP policy | No |
| Wrong tenant caller | Security/authorization | Safe access denial | No |
| Java and .NET clients receiving typed Fault | Interoperability | Code/QName compatible with WSDL | No |
| SOAP 1.2 Fault sent to SOAP 1.1 client | Contract/protocol | Version mismatch detected | Not misprocessed |

The "Side effect?" column should be verified via data/transaction assertions whenever possible. An HTTP error is never proof that no side effect occurred.

## 24. Observability: Public Errors vs. Internal Diagnostics

An enterprise system needs diagnostic visibility without exposing data:

| Signal | Example | Notes |
| --- | --- | --- |
| Public error code | `INVALID_STATE_TRANSITION` | Part of contract, stable per version |
| Correlation ID | `CORR-1042` | Links logs/traces; not a secret by itself |
| Contract version | `shipment:v1` | Separates metrics and Fault mappers |
| Operation name | `CreateShipment` | Avoid high-cardinality labels |
| Latency/error rate | p95, timeout, fault ratio | Grouped by category |
| Internal exception | DB connection pool exhausted | Access-restricted logs, never exposed in SOAP Fault |
| Security audit | Signature failure, denied resource access | Never log raw keys/tokens or sensitive XML |

Illustrative metrics:

```text
soap_faults_total{category="contract",version="v1"}
soap_faults_total{category="business",version="v1"}
soap_faults_total{category="technical",version="v1"}
soap_security_rejections_total{policy="signature-required"}
soap_transport_errors_total{cause="timeout"}
```

These are not default Spring-WS metrics; they illustrate labeling practices. Never put `shipmentId`, `requestId`, or correlation IDs into metric labels where cardinality explodes. Use access-controlled traces/logs when investigating by ID.

### 24.1. Never Log Full SOAP Messages by Default

SOAP payloads and WS-Security Headers may contain PII, tokens, passwords, signatures, addresses, or business secrets. Enable verbose tracing only under governed procedures with safe masking/redaction. Logging full signed messages also risks storing data disallowed by policy.

## 25. Common Mistakes

### 25.1. Everything Is a `Server` Fault

Clients cannot tell which field failed or distinguish business rejections from infrastructure outages.

**Fix:** build an error taxonomy separating contract/business/technical/security, using typed details or structured responses per WSDL.

### 25.2. Forcing Every Business Rejection into a Fault

Some operations treat rejection as a normal response outcome. Forcing everything into exceptions complicates clients unnecessarily.

**Fix:** decide based on operation semantics and partner agreements, keeping representations consistent.

### 25.3. Returning `Exception.getMessage()` Directly

SQL errors, file paths, usernames, or internal hostnames can slip into `faultstring`.

**Fix:** define safe public reasons/codes; keep internal details in protected audits/logs.

### 25.4. Defining XSD Detail Without a WSDL Fault

JAXB clients may fail to generate typed exceptions or recognize the fault detail.

**Fix:** declare `wsdl:message`, `wsdl:fault`, and `soap:fault` in the right binding; verify actual codegen.

### 25.5. Mapping Code/Reason and Assuming Detail Is Included

`SoapFaultMappingExceptionResolver` does not automatically serialize `ShipmentFaultDetail` to XSD merely because the WSDL declares it.

**Fix:** implement a custom fault detail writer/resolver and contract-test the real XML.

### 25.6. Treating Faults and HTTP Statuses as One

Proxy HTTP 401 is not a SOAP Fault; HTTP 500 does not guarantee a SOAP Envelope. Receiving `faultcode=Server` does not prove the DB rolled back.

**Fix:** have client adapters separate transport, SOAP protocol, and domain semantics.

### 25.7. Retrying Commands After Every Timeout with a New ID

Can create duplicate resources if the server already committed.

**Fix:** idempotency keys, request status lookup, and bounded backoff.

### 25.8. Using Detailed Error Codes to Leak Permissions or Resources

`SHIPMENT_EXISTS_BUT_NOT_YOURS` creates an enumeration oracle across tenants.

**Fix:** enforce authorization before disclosing resource info; use neutral public codes per threat model.

### 25.9. Catching Endpoint Exceptions and Returning an Empty Success Response

Clients see a success response while data went unprocessed; monitoring records no Fault.

**Fix:** return meaningful business rejection responses where contracted, and let technical exceptions flow through the proper error boundary.

### 25.10. Skipping Interceptor Failure Tests

Teams testing only domain exceptions fail to notice broken WS-Security signature checks or inactive schema validators.

**Fix:** send invalidly signed and schema-violating SOAP XML through the real message pipeline and verify the endpoint is never called.

## 26. Recommended Implementation Workflow

1. **Lock XSD/WSDL:** operations, inputs/outputs, typed Faults, SOAP version, and security policies.
2. **Define the error taxonomy:** 4 categories, public codes, safe reasons, field paths, and retryable semantics.
3. **Assign boundaries:** parser/schema, endpoint adapter, domain/app, infra, and security.
4. **Design internal exceptions/results** decoupled from Spring-WS/SOAP types.
5. **Configure schema validation** and SOAP endpoint mappings; verify interceptors actually fire.
6. **Configure Fault resolvers** for domain/technical exceptions; add a version- and XSD-compliant typed detail writer.
7. **Configure WS-Security/TLS** and certificate/replay/authorization policies; isolate transport-only security errors.
8. **Build the client adapter** to handle `SoapFaultClientException`, typed details, and distinct transport exceptions.
9. **Finalize idempotency/unknown-outcome handling** for side-effecting commands plus status lookup or recovery.
10. **Write unit, contract, endpoint, and security tests** across all error categories.
11. **Test cross-platform clients** (Java/JAXB, .NET/ESB) against the published WSDL; verify Fault detail QNames/schemas.
12. **Observe production** by category, public code, operation, version, and correlation ID without logging secrets.
13. **Version errors** alongside XSD/WSDL; plan partner migrations whenever Fault shapes or codes change.

## 27. Practice Exercises

### Exercise 1 — Error Classification

Classify eight failures into the four categories and mark which ones **may lack a SOAP Fault**: SOAP 1.2 request sent to a SOAP 1.1 endpoint, missing `shipmentId`, `INVALID_STATE_TRANSITION`, DB timeout, HTTP proxy 401, invalid XML Signature, unauthorized caller, and timeout after server commit.

### Exercise 2 — WSDL Typed Fault

Starting from the `ShipmentFaultDetail` XSD in section 11, write a complete WSDL 1.1 document/literal request-response definition with `wsdl:fault` and `soap:fault`. Generate both a Java/JAXB client and a .NET client, and compare how both represent the Fault detail.

### Exercise 3 — Spring-WS Resolver

Create `ShipmentBusinessException` carrying `INVALID_STATE_TRANSITION` and a custom SOAP Fault mapper. Send an invalid-state request, verifying Fault code `Client`, a safe reason, and `ShipmentFaultDetail` with the accurate v1 QName. Ensure no internal exception message leaks.

### Exercise 4 — Security Failures

Set up a WS-Security policy with signatures/timestamps and mTLS. Test an untrusted certificate, an invalid signature, and an unauthorized caller. Record which cases return a SOAP Fault to the client, which return no SOAP message, and whether the endpoint was called.

### Exercise 5 — Unknown Outcome / Idempotency

Build a `CreateShipment(requestId)` operation, simulate a successful commit followed by a dropped connection, and have the client query status or retry with the same key. Write a test proving no second shipment is created and timeout alone does not imply failure.

### Exercise 6 — Fault Versioning

Publish `ShipmentFaultDetail` v1/v2 with two distinct QNames. Send v1 and v2 requests triggering the same domain exception. Verify both SOAP Faults share **identical public codes where semantics match**, while each `detail` conforms to its respective schema version.

## 28. SOAP Fault Implementation Checklist

- [ ] Four categories—**contract/business/technical/security**—have clear definitions and owners.
- [ ] SOAP 1.1/1.2 Faults emit the exact envelope namespace, code, reason, and detail format.
- [ ] HTTP/TLS errors, SOAP Faults, and business rejections are not conflated into a single type.
- [ ] XSD Fault detail has a valid global root QName; WSDL declares `wsdl:fault`/`soap:fault` when contracted.
- [ ] Public codes are stable and versioned; Java exception names are never exposed as the contract.
- [ ] `@Endpoint` stays thin; domain logic is independent of `SoapFault`/HTTP status.
- [ ] Exception resolvers emit top-level Faults and XSD-compliant typed details, not just reason strings.
- [ ] Schema validation actually executes; malformed XML never reaches application services.
- [ ] Security interceptors and TLS/mTLS policies are tested; signatures are never verified via string matching.
- [ ] Authorization checks caller/resource rather than trusting caller-supplied account/tenant fields.
- [ ] Faults never leak tokens, stack traces, SQL, private keys, hostnames, or other tenants' data.
- [ ] Clients detect Faults before unmarshalling normal responses and handle absent Details safely.
- [ ] Technical Faults/timeouts do not blindly permit retrying side-effecting commands.
- [ ] Idempotency keys, status queries, and unknown-outcome recovery exist.
- [ ] One-way WSDL operations do not rely on typed Faults within the same exchange.
- [ ] Contract tests verify detail QNames/schemas, SOAP versions, and interceptor failures.
- [ ] Security tests confirm zero side effects when signatures or permissions fail.
- [ ] Interoperability tests run against Java/.NET or actual partner stacks.
- [ ] Metrics/logs track error category, operation, and version while protecting sensitive data.

## 29. References

- [W3C SOAP 1.1 Note](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/): SOAP 1.1 Envelope, Fault, and protocol conventions.
- [W3C SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/): SOAP 1.2 Fault Code, Subcode, Reason, Node, Role, and Detail.
- [W3C WSDL 1.1](https://www.w3.org/TR/wsdl.html): Operations, input/output, fault messages, and bindings.
- [Spring Web Services — Documentation](https://docs.spring.io/spring-ws/reference/): Spring-WS endpoints, interceptors, Fault resolvers, and client APIs (cross-check with your project version).

Protocol and framework documentation verify runtime behavior, yet **the WSDL/XSD and security policies agreed with partners** govern error codes, Fault details, retry rules, and business rejection representations in each integration.

## 30. Summary

**A SOAP Fault is a protocol-layer error mechanism, not an automatic business classifier.** Contract errors usually require fixing the message or version; business errors require correcting data/state or honoring rejection rules; technical errors may be transient and leave an **unknown outcome**; security errors can be rejected at TLS, interceptors, or authorization before any SOAP response is created.

A reliable **contract-first Spring Web Services** service designs its error taxonomy upfront, publishes typed `detail` elements via XSD/WSDL when required, applies Spring-WS exception resolvers at the SOAP boundary, keeps the domain decoupled from XML, protects security metadata, and tests real SOAP messages on both Java/JAXB and partner platforms. For write commands, **retries and idempotency** must be handled explicitly: never treat a Fault or timeout as proof that business work did not commit.
