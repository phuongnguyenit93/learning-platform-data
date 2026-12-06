# Designing Business Errors as a Structured Contract

## 1. Why Must Business Errors Be Part of the Contract?

In SOAP integration with Spring Web Services (Spring-WS), **contract-first** means designing XSD/WSDL and message-exchange rules before writing endpoints or SOAP clients. This approach applies not only to requests and success payloads: **business errors are also data that callers must understand and handle reliably**.

Suppose System A sends a payment creation request to System B. System B may return one of these outcomes:

- The transaction is accepted.
- The XML request is valid, yet rejected because a limit was exceeded or the account is blocked.
- The submitted data violates the contract.
- The caller failed authentication or lacks permission.
- Infrastructure failed or the response timed out.

If every case simply returns the string `"Operation failed"`, the client cannot tell whether to fix input data, display a user message, retry, or check transaction status. When errors are modeled with **stable codes, clear categories, typed fields, and agreed handling policies**, both sides can build compatible clients, automated tests, monitoring, and much more reliable troubleshooting.

Lesson objectives:

1. Distinguish business errors, SOAP/XML contract errors, security errors, and infrastructure errors.
2. Decide when to represent an error via a **structured response** vs. a **SOAP Fault with contract-declared `detail`**.
3. Design error types in XSD and, when needed, declare `wsdl:fault` in WSDL 1.1.
4. Map errors across JAXB, endpoints, exception resolvers, and Spring-WS SOAP clients.
5. Govern error codes, versioning, retryability, idempotency, security, and compatibility testing.

## 2. Classify Errors Before Choosing a Representation

A good error contract starts from the meaning of the event, not from Java exceptions.

| Category | Example | What the Client Needs to Know | Usually Appropriate Representation |
| --- | --- | --- | --- |
| **Expected business outcome** | Limit exceeded, ineligible profile, account blocked | Business decision, reason, and next action | Business response with `accepted`/`rejected` branch; may also use typed SOAP Fault if specified by contract |
| **Invalid request** | Missing required field, wrong namespace, invalid value, cross-field rule violation | Fix data or adjust invocation | Client/Sender SOAP Fault or standardized validation error response |
| **Security error** | Invalid XML signature, untrusted certificate, unauthorized | Do not blindly retry before fixing credentials/permissions | Security stack error mechanism, SOAP Fault, and/or HTTP status per policy |
| **Transient processing error** | Downstream dependency outage, exhausted processing capacity | May require retry/backoff, fallback, or alerting | Server/Receiver SOAP Fault or connection failure; do not disguise as business rejection |
| **Unknown outcome** | Client times out after sending a creation command | Transaction may already have executed; look up by request ID | Status lookup / idempotency workflow, never infer outcome from timeout |

**Key distinction:** "Rejected by business rules" is typically a **successfully completed request processing outcome**, even though the business goal was not met. By contrast, unparseable XML, invalid signatures, or server inability to process are failures in receiving or executing the message.

Therefore, do not use one generic Java exception and automatically turn everything into identical SOAP Faults.

### 2.1. Do Not Treat HTTP Status Codes as Business Error Codes

In a SOAP/HTTP binding, HTTP status codes belong to the transport layer, while SOAP Faults and business payloads belong to the message layer. In SOAP 1.1, a SOAP Fault over HTTP is normally returned with HTTP 500 per binding rules; avoid arbitrarily mapping `ACCOUNT_BLOCKED` to HTTP 403 or `LIMIT_EXCEEDED` to HTTP 429 unless WSDL/SOAP clients explicitly specify that convention.

Clients must inspect the **actual SOAP contract**: a response with a rejection branch, or a Fault with code and `detail`. Timeouts and dropped connections are a different case altogether because no SOAP message may have been received at all.

### 2.2. Separate Internal Technical Exceptions from Public Contract Codes

For example, the server might hit a `DuplicateKeyException` in the database, a `ConnectTimeoutException` calling a partner, or an `InvalidSignatureException` in the security handler. Those exception names must never become public `error.code` values.

The contract should publish codes meaningful to clients, such as `DUPLICATE_REQUEST_CONFLICT`, `DEPENDENCY_UNAVAILABLE`, or `SECURITY_VALIDATION_FAILED`, paired with concrete behavioral rules. A single database exception can map to different codes depending on context and must never leak infrastructure internals.

## 3. Two Structured Error Design Patterns in SOAP

### 3.1. Option A: Error as a Branch of the Business Response

Use this when rejection is a normal, anticipated outcome in the business workflow:

```text
SubmitPaymentResponse
├── requestId
└── single choice
    ├── accepted
    │   ├── paymentId
    │   └── state
    └── rejected
        ├── code
        ├── category
        ├── message
        ├── retryDirective
        └── correlationId / violations (if any)
```

In XSD, `xs:choice` guarantees the response contains **exactly one** of `accepted` or `rejected`.

**Pros:** the operation has one expected response type; clients inspect business outcomes via JAXB objects; business rejections need not be turned into exceptions. **Trade-off:** clients must explicitly check the rejection branch; applications must agree that an HTTP 200/valid SOAP response does not imply business approval.

### 3.2. Option B: Typed SOAP Fault with `detail` Defined in XSD/WSDL

Use this when the contract treats a class of events as an operation failure and callers handle it via fault/exception paths. A SOAP Fault carries protocol-level fault fields, while `detail` carries structured application data.

**Pros:** cleanly separates normal responses from failure paths at the SOAP message level, and many client tools provide built-in Fault catching. **Trade-off:** requires testing codegen compatibility, WSDL `fault` declarations, SOAP versions, and `detail` parsing; different client stacks generate and map exceptions differently.

**There is no rule that "every business error must be a SOAP Fault."** Both options are valid when published in the contract and followed consistently by clients. What matters is not mixing them arbitrarily for the same error type.

| Criterion | `rejected` Response | Typed SOAP Fault |
| --- | --- | --- |
| Primary meaning | A processed business decision | Operation processing failure per contract convention |
| XSD declaration | Response type with `xs:choice` | Global element serving as `detail` content |
| WSDL declaration | `wsdl:output` referencing response type | `wsdl:fault` with fault message and binding fault |
| Client behavior | Unmarshal response, inspect branch | Read Fault and typed detail/exception |
| Tooling compatibility | Usually straightforward model mapping | Must test across each SOAP stack/codegen |
| Typical case | Limit exceeded as expected rejection | Request violates constraint preventing operation execution |

In legacy systems, other conventions may appear. When integrating with partners, **the partner's WSDL and documentation govern**, rather than changing representations merely to suit a new service's preference.

## 4. Fields That Should Be Standardized in Error Data

A structured business error type should answer these questions:

| Field | Meaning | Design Rule |
| --- | --- | --- |
| `code` | Machine-readable, stable over time | E.g., `LIMIT_EXCEEDED`; never branch logic on `message` text |
| `category` | Broad group for client fallback handling | E.g., `RULE_VIOLATION`, `VALIDATION`, `CONFLICT`; publish a clear category set |
| `message` | Short explanation for operators/users | Contains no secrets; may be localized, so never match against it |
| `retryDirective` | Contract-recommended safe next action | Distinguishes fixing request, waiting to retry, and querying status first |
| `correlationId` | Links logs and support requests | Lookup identifier only, not an authentication credential |
| `violations[]` | Field-specific errors | Each entry carries field name and error code; helps UI/partners fix input |
| `requestId` | Client-sent unique operation identifier | Supports idempotency and status lookup when both sides implement it |

**Not every field is mandatory in every system.** XSD should reflect actual needs; bloated models full of rarely used fields increase compatibility and maintenance costs.

For retries, a boolean `retryable=true` is often unsafe. For example, retrying a transfer command after a timeout could create a second transaction. A richer directive code is usually clearer:

- `NO_RETRY`: stop or notify the user; do not resend the same request.
- `FIX_REQUEST`: fix input data and submit a new request per business rules.
- `RETRY_LATER`: safe to retry after a delay **when both the operation and client support safe retries**.
- `QUERY_STATUS_FIRST`: look up the outcome by request ID before deciding whether to resend.

These codes are illustrative contract values; when implementing, clearly agree whether retries preserve the same request ID, backoff intervals, retry caps, and handling when an outcome was already recorded.

## 5. Contract-First XSD Design

Suppose an internal payment service uses namespace `urn:example:payments:v1`. The `SubmitPayment` operation accepts `requestId`, `accountId`, and `amount`. The response may accept or reject the request.

### 5.1. Sample XSD

Below is a complete illustrative schema for the elements used in this lesson:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:pay="urn:example:payments:v1"
    targetNamespace="urn:example:payments:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="RetryDirectiveType">
    <xs:restriction base="xs:string">
      <xs:enumeration value="NO_RETRY"/>
      <xs:enumeration value="FIX_REQUEST"/>
      <xs:enumeration value="RETRY_LATER"/>
      <xs:enumeration value="QUERY_STATUS_FIRST"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="FieldViolationType">
    <xs:sequence>
      <xs:element name="field" type="xs:string"/>
      <xs:element name="code" type="xs:string"/>
      <xs:element name="message" type="xs:string" minOccurs="0"/>
    </xs:sequence>
  </xs:complexType>

  <xs:complexType name="BusinessErrorType">
    <xs:sequence>
      <xs:element name="code" type="xs:string"/>
      <xs:element name="category" type="xs:string"/>
      <xs:element name="message" type="xs:string"/>
      <xs:element name="retryDirective" type="pay:RetryDirectiveType"/>
      <xs:element name="correlationId" type="xs:string" minOccurs="0"/>
      <xs:element name="violations" minOccurs="0">
        <xs:complexType>
          <xs:sequence>
            <xs:element
                name="violation"
                type="pay:FieldViolationType"
                minOccurs="1"
                maxOccurs="unbounded"/>
          </xs:sequence>
        </xs:complexType>
      </xs:element>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="SubmitPaymentRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="xs:string"/>
        <xs:element name="accountId" type="xs:string"/>
        <xs:element name="amount" type="xs:decimal"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="SubmitPaymentResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="xs:string"/>
        <xs:choice>
          <xs:element name="accepted">
            <xs:complexType>
              <xs:sequence>
                <xs:element name="paymentId" type="xs:string"/>
                <xs:element name="state" type="xs:string"/>
              </xs:sequence>
            </xs:complexType>
          </xs:element>
          <xs:element name="rejected" type="pay:BusinessErrorType"/>
        </xs:choice>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <!-- Used if the contract specifies a typed SOAP Fault. -->
  <xs:element name="PaymentFaultDetail" type="pay:BusinessErrorType"/>
</xs:schema>
```

Notable design choices:

1. `elementFormDefault="qualified"` requires child elements to carry the target namespace. Clients must produce exact QNames, not just local text names.
2. `xs:choice` guarantees only one of `accepted` or `rejected` appears. Dropping `choice` for two independent `minOccurs="0"` elements would allow a server to return both or neither.
3. `code` and `category` intentionally use `xs:string` so new error codes can be added without forcing enum regeneration on older JAXB clients. Valid values must still be governed in an **error code registry**.
4. `RetryDirectiveType` is a small, stable enum. Adding enum values in the future can still break generated clients; consider versioning or fallback handling.
5. `correlationId` and `violations` are optional because not every error carries them. If distinguishing "absent" from "present but empty" matters, specify it in the contract rather than inferring from Java `null`.
6. `xs:decimal` is far more suitable than floating-point numbers for money in this example. Production systems must also specify currency units, scale, precision, rounding rules, and valid ranges.
7. Schema checks only **structure and types**; conditions like "account is blocked" or "amount exceeds current limit" belong to business logic.

### 5.2. Rejected Response That Is Still Valid XML

A request exceeding the limit can return:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:pay="urn:example:payments:v1">
  <soap:Body>
    <pay:SubmitPaymentResponse>
      <pay:requestId>REQ-2026-0218</pay:requestId>
      <pay:rejected>
        <pay:code>LIMIT_EXCEEDED</pay:code>
        <pay:category>RULE_VIOLATION</pay:category>
        <pay:message>Amount exceeds allowed limit</pay:message>
        <pay:retryDirective>FIX_REQUEST</pay:retryDirective>
        <pay:correlationId>CORR-83e6b2</pay:correlationId>
      </pay:rejected>
    </pay:SubmitPaymentResponse>
  </soap:Body>
</soap:Envelope>
```

This is **not a SOAP Fault**. The server processed the request and made a rejection decision. The caller must inspect `rejected` from the response rather than assuming success merely from HTTP 200.

The example uses an ASCII message for XML illustration; in real deployments, UTF-8 localized messages can be used, and message prose must never be treated as a logic key.

### 5.3. Accepted Response

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:pay="urn:example:payments:v1">
  <soap:Body>
    <pay:SubmitPaymentResponse>
      <pay:requestId>REQ-2026-0219</pay:requestId>
      <pay:accepted>
        <pay:paymentId>PMT-97241</pay:paymentId>
        <pay:state>PROCESSING</pay:state>
      </pay:accepted>
    </pay:SubmitPaymentResponse>
  </soap:Body>
</soap:Envelope>
```

The `PROCESSING` state means the task was accepted for processing, not necessarily financially settled. The contract must define terminal states and a lookup operation when processing is asynchronous.

## 6. Designing a SOAP Fault with Typed `detail`

For operation errors under service policy, a SOAP Fault can be used. For example, the XML parses and matches the schema, yet violates an additional operation validation rule so the server refuses to execute it.

### 6.1. SOAP 1.1 Fault Structure

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:pay="urn:example:payments:v1">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Request validation failed</faultstring>
      <detail>
        <pay:PaymentFaultDetail>
          <pay:code>REQUEST_VALIDATION_FAILED</pay:code>
          <pay:category>VALIDATION</pay:category>
          <pay:message>Invalid request</pay:message>
          <pay:retryDirective>FIX_REQUEST</pay:retryDirective>
          <pay:correlationId>CORR-a1642f</pay:correlationId>
          <pay:violations>
            <pay:violation>
              <pay:field>amount</pay:field>
              <pay:code>MIN_VALUE</pay:code>
              <pay:message>Value must be greater than 0</pay:message>
            </pay:violation>
          </pay:violations>
        </pay:PaymentFaultDetail>
      </detail>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

In SOAP 1.1, `faultcode` typically uses `Client` when the message must be fixed before resending, and `Server` when the receiver failed to process an otherwise valid message. Never assume every business rejection is `Client`; base the choice on explicit policy. `faultstring` is for human readers; clients should branch on structured codes in `detail` when defined by the contract.

SOAP 1.2 uses Envelope namespace `http://www.w3.org/2003/05/soap-envelope`, a different Fault structure (`Code`, `Reason`, `Detail`), and base codes `Sender`/`Receiver` serving the roles of `Client`/`Server`. Never send raw SOAP 1.1 Fault XML under a SOAP 1.2 binding.

### 6.2. Publishing `wsdl:fault` So Clients Understand the Contract

The XSD in Section 5 declared the global element `PaymentFaultDetail`. If you decide this is a typed fault of the operation, WSDL 1.1 must declare the fault message and matching binding fault.

The snippet below is a **WSDL 1.1 excerpt** for document/literal style; a complete WSDL file requires `definitions`, namespaces, schema declaration/import, `service`, and endpoint address:

```xml
<wsdl:message name="SubmitPaymentInput">
  <wsdl:part name="parameters" element="tns:SubmitPaymentRequest"/>
</wsdl:message>

<wsdl:message name="SubmitPaymentOutput">
  <wsdl:part name="parameters" element="tns:SubmitPaymentResponse"/>
</wsdl:message>

<wsdl:message name="PaymentValidationFaultMessage">
  <wsdl:part name="fault" element="tns:PaymentFaultDetail"/>
</wsdl:message>

<wsdl:portType name="PaymentPortType">
  <wsdl:operation name="SubmitPayment">
    <wsdl:input message="tns:SubmitPaymentInput"/>
    <wsdl:output message="tns:SubmitPaymentOutput"/>
    <wsdl:fault
        name="PaymentValidationFault"
        message="tns:PaymentValidationFaultMessage"/>
  </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="PaymentBinding" type="tns:PaymentPortType">
  <soap:binding
      style="document"
      transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="SubmitPayment">
    <soap:operation soapAction="urn:example:payments:v1/SubmitPayment"/>
    <wsdl:input>
      <soap:body use="literal"/>
    </wsdl:input>
    <wsdl:output>
      <soap:body use="literal"/>
    </wsdl:output>
    <wsdl:fault name="PaymentValidationFault">
      <soap:fault name="PaymentValidationFault" use="literal"/>
    </wsdl:fault>
  </wsdl:operation>
</wsdl:binding>
```

In this excerpt, the prefix `wsdl` must map to `http://schemas.xmlsoap.org/wsdl/`, `soap` to `http://schemas.xmlsoap.org/wsdl/soap/`, and `tns` to `urn:example:payments:v1` in the full WSDL file.

A typed fault is often turned by tooling into a dedicated class or exception, though actual behavior varies by SOAP client stack. **Declaring `wsdl:fault` does not automatically cause the server to emit the right `detail`.** Spring-WS still requires a matching resolver to construct the Fault per contract; clients must be tested against real Fault XML.

If an error is already represented by the `rejected` branch in a normal response, **do not** declare a separate `wsdl:fault` for that exact same error. One operation can have both business rejections in its response and a typed Fault for invalid requests or special processing errors.

## 7. Mapping into Spring-WS Endpoints and JAXB

### 7.1. Keep Error Codes in the Domain, Independent of Transport Exceptions

Define a domain model decoupled from XML and Spring-WS. For example:

```java
public record BusinessRejection(
        String code,
        String category,
        String message,
        RetryDirective retryDirective) {}

public sealed interface PaymentDecision {
    record Accepted(String paymentId, String state)
            implements PaymentDecision {}
    record Rejected(BusinessRejection error)
            implements PaymentDecision {}
}
```

The example uses modern Java features; projects on older Java versions can substitute standard classes/interfaces. `RetryDirective` in the domain is an independent enum or value type, not necessarily identical to the JAXB enum generated from XSD.

Benefit: the business layer knows nothing about `xs:choice`, namespaces, or Spring-WS exception classes. The mapping layer translates `PaymentDecision` into the contract response XML.

### 7.2. Endpoint Returning the Expected Response

```java
@Endpoint
public class SubmitPaymentEndpoint {

    private static final String NS = "urn:example:payments:v1";

    private final PaymentService paymentService;
    private final PaymentContractMapper contractMapper;

    public SubmitPaymentEndpoint(
            PaymentService paymentService,
            PaymentContractMapper contractMapper) {
        this.paymentService = paymentService;
        this.contractMapper = contractMapper;
    }

    @PayloadRoot(namespace = NS, localPart = "SubmitPaymentRequest")
    @ResponsePayload
    public SubmitPaymentResponse submit(
            @RequestPayload SubmitPaymentRequest request) {

        PaymentDecision decision = paymentService.submit(
                request.getRequestId(),
                request.getAccountId(),
                request.getAmount());

        return contractMapper.toResponse(request.getRequestId(), decision);
    }
}
```

This example illustrates the boundary of responsibilities. `SubmitPaymentRequest`/`SubmitPaymentResponse` and how `accepted`/`rejected` are constructed depend on JAXB classes generated from XSD. Under some codegen styles, Spring-WS endpoints may use `JAXBElement<T>` rather than `T` directly; check `ObjectFactory` and actual marshaller settings.

`PaymentContractMapper` must ensure:

- For `Accepted`: populate only the `accepted` branch.
- For `Rejected`: populate only the `rejected` branch, mapping `code`, `category`, `retryDirective`, and optional fields.
- Never populate both branches or omit both.
- Never synthesize error codes by inspecting `message` text.
- Marshalling/unmarshalling and schema validation are tested on the resulting XML.

Do not throw an exception just to represent an expected business rejection and let a generic resolver turn it into a `Server` Fault.

### 7.3. Translating Exceptions to SOAP Faults Deliberately

Spring-WS provides mechanisms such as `SoapFaultAnnotationExceptionResolver` and `SoapFaultMappingExceptionResolver` to map exceptions to SOAP Faults. Annotations can define basic Fault shapes:

```java
@SoapFault(
        faultCode = FaultCode.CLIENT,
        faultStringOrReason = "Request validation failed")
public final class RequestValidationSoapException
        extends RuntimeException {
    public RequestValidationSoapException(String message) {
        super(message);
    }
}
```

This only declares the fault code and reason for an annotation-aware resolver; it **does not automatically generate** `PaymentFaultDetail`. When the WSDL specifies a typed fault, use a custom `EndpointExceptionResolver` or a customized `SoapFaultMappingExceptionResolver` to build `SoapFaultDetail` and marshal the error payload with the exact QName/namespace/XSD.

Recommended flow:

```mermaid
flowchart TD
    A[Receive SOAP request] --> B[Parse and XSD validation]
    B -->|Contract violation| C[SOAP Fault: request invalid]
    B -->|Valid| D[Authentication and authorization]
    D -->|Failed| E[Security Fault per policy]
    D -->|Authorized| F[Business processing]
    F -->|Accepted| G[Accepted response]
    F -->|Expected rejection| H[Rejected response]
    F -->|Operation violation requiring fault| I[Typed SOAP Fault]
    F -->|Backend failure| J[Server Fault / connection error]
```

For errors raised by Spring-WS or interceptors before the endpoint runs, custom resolvers must also consider ordering and framework error hooks. Not every XML or security failure passes through the application's exception resolver.

### 7.4. Clients Handle Both Responses and Faults

A client using `WebServiceTemplate` with a JAXB marshaller/unmarshaller must distinguish:

```java
try {
    Object payload = webServiceTemplate.marshalSendAndReceive(request);

    // Depending on XSD/JAXB, payload may be a JAXBElement<...>.
    SubmitPaymentResponse response =
            contractMapper.unwrapSubmitPaymentResponse(payload);

    if (response.getRejected() != null) {
        handleBusinessRejection(response.getRejected());
    } else {
        handleAccepted(response.getAccepted());
    }
} catch (SoapFaultClientException ex) {
    // SOAP Fault; read fault code and typed detail when defined in contract.
    handleSoapFault(ex);
}
```

This is a flow design example where `contractMapper.unwrapSubmitPaymentResponse`, `handleBusinessRejection`, `handleAccepted`, and `handleSoapFault` are application methods to implement. Actual Fault handling also depends on the `FaultMessageResolver` configured on `WebServiceTemplate`; by default, typed details are not guaranteed to convert automatically into a specific JAXB exception.

Keep three paths clearly separated: **business response**, **SOAP Fault**, and **connection failure with no SOAP response**. The third case needs independent timeout, status-lookup, and retry policies.

## 8. Designing a Stable Error Code Catalogue

Do not let each endpoint invent ad-hoc error codes. An error code registry can be a versioned document or controlled configuration artifact. For example:

| Code | Category | Stable Meaning | Recommended Action |
| --- | --- | --- | --- |
| `LIMIT_EXCEEDED` | `RULE_VIOLATION` | Requested amount exceeds applicable limit | `FIX_REQUEST` |
| `ACCOUNT_BLOCKED` | `RULE_VIOLATION` | Account is currently barred from this operation | `NO_RETRY` |
| `INVALID_AMOUNT` | `VALIDATION` | Amount violates business constraints | `FIX_REQUEST` |
| `DUPLICATE_REQUEST_CONFLICT` | `CONFLICT` | Request ID already used with different content | `NO_RETRY`, check request ID |
| `DEPENDENCY_UNAVAILABLE` | `TECHNICAL` | Downstream dependency unavailable | `RETRY_LATER`, subject to safe retry rules |
| `PROCESSING_OUTCOME_UNKNOWN` | `TECHNICAL` | Server accepted request, final state still unknown | `QUERY_STATUS_FIRST` |

Track at least the following for every code: name, description, applicable operations, trigger conditions, lifecycle status, client action, versioning notes, and sample XML.

**Never encode variable data inside error codes.** For instance, instead of `LIMIT_EXCEEDED_5000000`, use `LIMIT_EXCEEDED` plus a typed numeric field if the business wants to disclose the limit. Never put sensitive data in codes or messages.

### 8.1. Messages Can Change; Codes Must Stay Stable

Clients must never write:

```java
if (error.getMessage().contains("limit exceeded")) {
    // ...
}
```

Reason: messages can change for translations, phrasing, or security policy. Prefer:

```java
switch (error.getCode()) {
    case "LIMIT_EXCEEDED" -> showAmountCorrection();
    case "ACCOUNT_BLOCKED" -> showContactSupport();
    default -> showGenericBusinessError();
}
```

This `switch` illustrates safe fallback handling for unknown codes. Behavior must match the project's Java version and the service contract.

### 8.2. Adding New Error Codes Is Also a Contract Change

If `code` is an `xs:enumeration`, many JAXB tools generate a closed Java enum. When the server returns a new value, older clients may fail unmarshalling or throw errors. Therefore, you can choose `xs:string` for extensible code lists and require clients to fall back via `category` or safe default behavior.

When adding new XML fields, verify whether existing clients and their schema validators accept the new element. **`minOccurs="0"` alone does not guarantee two-way compatibility.** Changes such as altering namespaces, reordering elements in `xs:sequence`, changing data types, or redefining code semantics can break the contract.

## 9. Safety Rules for Error Handling

### 9.1. Retries, Timeouts, and Idempotency

For state-changing operations such as creating a payment, a timeout does not tell you whether the server processed it. A safe flow normally includes:

1. The client generates a stable `requestId` for one business intent.
2. The server persists processing state keyed by request ID and checks payloads on repeated calls.
3. If the same request ID arrives with identical data, the server returns a consistent outcome per idempotency policy.
4. If the same request ID arrives with different data, the server returns a structured conflict code.
5. When no response arrives, the client prefers calling a status-lookup operation or following agreed reconciliation rules, rather than assuming the first attempt failed.

The `RETRY_LATER` directive does not replace idempotency. Retry safety depends on the operation, execution tracking, idempotency key retention window, and retry limits agreed by both sides.

### 9.2. Security and Access Control

A request that passes XSD validation and carries a valid WS-Security signature may still lack permission to act on the target account. Enforce authorization at the business layer.

In public error messages:

- Never return stack traces, SQL statements, table names, network topology, tokens, or private keys.
- Never place customer data, sensitive identifiers, or credentials inside `faultstring`/`message`.
- For authentication/authorization errors, limit detail that could aid account enumeration or probing internal policy.
- Use `correlationId` strictly for internal lookups; logging systems must mask sensitive data and enforce retention policies.
- For inbound XML, configure parsers against external entities and entity expansion, with appropriate size and depth limits.
- When using WS-Security, test signatures, timestamps, replay protection, and certificates against the partner profile.

A clear error contract improves diagnostics, yet **cannot provide security on its own** if XML/WS-Security processing and authorization are misconfigured.

### 9.3. Do Not Make Unstable Details Part of the Contract

For instance, never include `ExceptionClass`, `stackTrace`, or filesystem paths in `detail`. Those change with source code and libraries, coupling clients to internals and increasing data-leak risk.

The contract should include only attributes the engineering team commits to maintaining and explaining to partners.

## 10. SOAP Faults, Transport Failures, and Observability

For stable operations, track at least these dimensions:

| Observation Type | Metrics to Collect |
| --- | --- |
| Business outcomes | Counts of `accepted`, `rejected`, and distribution of `code` |
| SOAP Faults | Counts, Client/Sender vs. Server/Receiver breakdown, typed detail codes (if any) |
| Connection errors | Timeouts, DNS, TLS handshakes, connection resets, missing responses |
| Latency | p50/p95/p99 per operation and outcome group |
| Compatibility | Schema errors, SOAP version, namespace, `SOAPAction`, XML signature mismatches |
| Traceability | Correlation ID, request ID, timestamp, and involved services, with sensitive data protected |

Do not count every `rejected` response as a system failure distorting infrastructure SLOs. Many over-limit transactions may be completely accurate business outcomes. Even so, an unusual spike in rejection rates remains an important signal about business activity and input quality.

## 11. Testing Error Contracts Across Multiple Client Types

A solid test suite must verify wire XML and client behavior, not merely that a Java method returns a Java object.

| Test Case | Expected Behavior |
| --- | --- |
| Valid request, processed successfully | Response has `accepted`, no `rejected`, XML matches XSD |
| Valid request, limit exceeded | Response has `rejected/code=LIMIT_EXCEEDED`, no `accepted` |
| Request violating operation constraints | Client/Sender SOAP Fault or validation error per published rules |
| Wrong namespace, missing required element | Rejected at validation or handler; never enters business logic |
| Fault with `detail` | QName `PaymentFaultDetail` and XSD-compliant structure; client parses it |
| Wrong SOAP version or `SOAPAction` | Fault behavior matches binding; never mixes SOAP 1.1 and 1.2 |
| Server adds an error code unknown to client | Client executes safe default fallback without crashing/failing unmarshal |
| Response with both `accepted` and `rejected` | Invalid XML under `xs:choice` |
| Duplicate request with same ID and same content | Idempotent behavior per agreement, no second transaction |
| Duplicate request with same ID and different content | Returns clear conflict code |
| Timeout after server recorded request | Client looks up status or recovers per contract without duplicating |
| Invalid signature/timestamp/certificate | Rejected per WS-Security policy without leaking secrets |

Test with at least one client generated from the WSDL on the partner's stack when real integration requires it. A JAXB round-trip inside the same application does not prove cross-platform interoperability.

### 11.1. Layered Testing in Spring-WS

- **Schema tests:** validate requests, responses, and Fault details against XSD, checking QNames, namespaces, element order, and data types.
- **Endpoint tests:** send real SOAP XML to endpoints, asserting `accepted`/`rejected` branches, mapping logic, and SOAP Faults.
- **Exception resolver tests:** trigger controlled exceptions and verify SOAP Fault codes, reasons, and published `detail` payloads.
- **Client contract tests:** handle both business responses and Faults; test new codes, optional fields, varying message prose, and timeouts.
- **Security/interceptor tests:** verify authentication, authorization, WS-Security, certificates, schema validation, and zero data leaks in Faults/logs.
- **Interoperability tests:** use partner clients/tools in the integration environment, confirming SOAP version, binding, and WS-* standards actually supported by both sides.

Spring-WS can use interceptors for schema validation, yet XSD validation cannot verify all business rules. Errors raised by validation interceptors must also be observed and tested against the service's Fault policy.

## 12. Integration Case Study: From Plain String Errors to a Clear Contract

An enterprise service initially returned:

```xml
<SubmitPaymentResponse>
  <result>FAILED</result>
  <errorMessage>Transaction failed</errorMessage>
</SubmitPaymentResponse>
```

This caused three problems: unknown root cause, no distinction between transient and permanent failures, and different clients interpreting the same string differently.

During redesign, the team agreed on:

1. **Expected business rejections** such as `LIMIT_EXCEEDED` and `ACCOUNT_BLOCKED` use the `rejected` branch with stable codes and directives.
2. **Contract violations or operation processing failures** use SOAP Faults; faults needing typed details declare matching XSD elements and WSDL Faults.
3. **Timeouts without a response** never fabricate "fake business errors"; clients use request IDs and lookup operations to determine outcomes.
4. **Legacy clients** unfamiliar with new codes apply safe fallbacks; schema-breaking changes move to a new version.
5. **Operations teams** monitor business rejection rates separately from SOAP Faults and infrastructure incidents.

The intended outcome is accurate client behavior: prompting users to adjust amounts, directing them to support, querying status, or retrying conditionally. Handling policies are verified with XML and automated tests instead of guessing from a prose error string.

## 13. Pre-Freeze Contract Checklist

Use these questions when reviewing XSD/WSDL and implementation:

- [ ] Distinguished business rejections, validation errors, security errors, infrastructure failures, and unknown-outcome states.
- [ ] Consistently chose `rejected` response vs. typed SOAP Fault for each error group.
- [ ] Required and optional fields have clear types, namespaces, cardinalities, and semantics in XSD.
- [ ] If using typed SOAP Faults, XSD global elements and binding-matched `wsdl:fault` exist; server actually emits matching `detail`.
- [ ] Error codes are stable, catalogued, and have unknown-code fallbacks; clients never parse `message` text.
- [ ] Retry, timeout, request ID, and idempotency rules prevent dangerous duplicate actions.
- [ ] No stack traces, security details, or sensitive customer data appear in Faults or logs.
- [ ] Tests cover real XML, WSDL-generated clients, schemas, security, and SOAP version compatibility.
- [ ] A versioning strategy covers adding/changing elements, enums, or error code semantics.
- [ ] Observability separates business rejections from system errors.

## 14. Conclusion

Designing structured business errors is a core pillar of **contract-first design with Spring Web Services**. XSD describes machine-readable error data; WSDL declares when an operation raises a typed Fault; JAXB and Spring-WS handle message mapping, endpoints, SOAP clients, and runtime Fault translation.

A well-designed contract distinguishes **business rejection decisions**, **SOAP processing faults**, and **uncertain outcomes after connection loss**. It commits to stable error codes, clear recovery directives, versioning policies, and compatibility tests using real wire messages. As a result, cross-system integrations stay reliable even as backends, clients, certificates, and business rules evolve over time.
