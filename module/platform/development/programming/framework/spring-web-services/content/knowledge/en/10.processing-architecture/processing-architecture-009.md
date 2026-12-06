# Boundaries Between Transport, SOAP Protocol, and Application Business Logic

## 1. The Architectural Problem

When building a SOAP service with **Spring Web Services (Spring-WS)**, a seemingly simple call—"create a shipment" or "check payment status"—actually crosses multiple kinds of responsibility:

- **Transport** transfers bytes between two systems, manages connections, TLS, timeouts, and transport-level success/failure signals.
- **SOAP protocol** defines XML message structure, how Envelope, Header, Body, SOAP version, and Faults are interpreted.
- **Application/business logic** decides whether the call is authorized, whether data is business-valid, which state must change, and which result must be stored.

A design without clear boundaries ends up cramming HTTP headers, XML parsing, SQL, authentication, and business logic into the endpoint; a small change in SOAP binding or security policy then ripples into unrelated layers. Conversely, when responsibilities are separated cleanly, the system becomes easy to test with real XML, easy to update when WSDL/XSD evolves, and easy to integrate with other enterprise platforms.

This lesson belongs to the **Processing Architecture** chapter of the **SPRING_WEB_SERVICES** module. The unifying context is **contract-first** SOAP service development with XSD/WSDL, JAXB, Spring-WS endpoints, and SOAP clients, covering SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing.

After this lesson, you will be able to:

1. Trace the path of a SOAP request/response and assign the right responsible layer to each step.
2. Distinguish **transport errors**, **SOAP protocol errors**, **XML contract errors**, and **business rejections**.
3. Organize Spring-WS endpoints, JAXB mappers, application services, and repositories without mixing layers.
4. Place TLS/mTLS, SOAP Headers, WS-Security, schema validation, authorization, and transactions in the right spots.
5. Design safe timeouts/retries/idempotency, even when the client does not know whether the server already processed the transaction.
6. Write separate tests for transport, SOAP boundaries, and business logic, then verify compatibility with real messages.

## 2. The Three Core Boundaries

### 2.1. Responsibility Table

| Boundary | Input / Output | Responsibilities | Should Not Handle |
| --- | --- | --- | --- |
| **Transport** | HTTP(S) connection, request/response bytes, status codes, TLS session | Network routing, connectivity, certificate trust, proxies, timeouts, size limits, HTTP status | Checking account limits, defining business error codes |
| **SOAP protocol/binding** | SOAP Envelope, Header, Body, Fault, version, SOAPAction | Decoding messages, routing operations, interpreting headers, Faults, SOAP message policy | SQL, fee calculation, deciding resource ownership |
| **Contract/XML mapping** | XSD/WSDL, QNames, JAXB objects | Structural constraints, marshalling/unmarshalling, contract versioning, schema validation | Managing connection pools, network retries, transaction commits |
| **Application/domain** | Commands/queries and domain results | Permission/business checks, workflow orchestration, transactions, idempotency, state | SOAP Envelopes, HTTP statuses, XML namespaces |
| **Infrastructure adapter** | Databases, brokers, partners | Persisting data, publishing events, calling downstreams, implementing integration ports | Defining public business semantics via library exceptions |

At a high level, contract/XML mapping can be grouped into the SOAP boundary, yet in source code treat **JAXB models and OXM** as a dedicated translation layer: they bridge XML contracts and application data without holding business rules.

### 2.2. Overall Illustration

```mermaid
flowchart LR
    subgraph Client["Calling system"]
      C1[Business caller] --> C2[SOAP client adapter]
      C2 --> C3[WebServiceTemplate + JAXB]
    end
    subgraph Edge["Wire / edge"]
      N1[HTTPS / TLS / proxy]
    end
    subgraph Server["Spring-WS server"]
      S1[MessageDispatcherServlet]
      S2[SOAP message + EndpointMapping]
      S3[Interceptor / Adapter / OXM]
      S4["@Endpoint"]
      S5[Contract Mapper]
      S6[Application Service]
      S7[Domain / Repository]
    end
    C3 --> N1 --> S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7
```

In practice, endpoint mappings and endpoint interceptors follow specific execution ordering inside `MessageDispatcher`; the diagram illustrates **responsibility boundaries**, not a claim that every interceptor runs prior to endpoint selection. HTTP security filters or reverse proxies may process requests before the servlet. Never infer from this diagram that an OXM bean auto-configures all interceptors.

## 3. Contract-First: XSD/WSDL Defines the Public Boundary

A reliable SOAP service defines the **contract before implementing the endpoint**:

- **XSD** publishes global elements, data types, namespaces, element sequence, cardinality, and XML-checkable constraints.
- **WSDL** describes operations, input/output messages, Faults, bindings, and endpoint addresses.
- **JAXB/XJC** generates or maps Java contract models from XSD.
- **Spring-WS** receives/sends SOAP adhering to the contract; endpoints invoke application logic via service interfaces.
- **Partner clients** can generate proxies from the WSDL or construct compatible XML messages without knowing internal Java domain classes.

Relationships:

```mermaid
flowchart TD
    A[Business requirements] --> B[XSD payload contract]
    B --> C[WSDL operation / binding]
    B --> D[JAXB generated types]
    C --> E[Partner SOAP client]
    D --> F[Spring-WS endpoint]
    F --> G[Contract ↔ domain mapper]
    G --> H[Use case / domain service]
    E --> I[Contract-compliant SOAP XML]
    I --> F
```

Hence, the XSD name `GetShipmentRequest`, namespace `urn:example:shipment:v1`, and public error code `ALREADY_EXISTS` must stay stable per the contract; internal Java class names can change without affecting partners as long as the XML stays unchanged.

**Inferences you must never make:** valid XSD does not prove the SOAP binding is right; readable WSDL does not prove WS-Security is compatible; a generated Java client succeeding does not prove .NET or Python clients handle all edge cases cleanly.

## 4. From HTTP Bytes to the Endpoint Method in Spring-WS

A typical synchronous call over HTTP(S) goes through these stages:

1. **Client** uses `WebServiceTemplate` to marshal a JAXB payload, construct the SOAP message, and send it over configured transport.
2. **TLS/proxy/HTTP server** accepts the connection, verifies certificates/channel policies, and enforces limits.
3. **`MessageDispatcherServlet`** (in a Spring-WS servlet setup) handles the HTTP request and obtains the SOAP message via an appropriate `WebServiceMessageFactory`.
4. **`MessageDispatcher`** finds the endpoint via mappings such as `@PayloadRoot`, then coordinates configured endpoint interceptors.
5. **Endpoint adapter/argument resolver** converts the SOAP Body into the target Java type using JAXB/OXM or another XML-handling approach per configuration.
6. **`@Endpoint`** translates the contract request into a command/query, calls the application service, and receives the domain result.
7. **Response mapper** translates the domain result into a JAXB response; the framework marshals it to XML inside the SOAP Body.
8. **Spring-WS and transport** send the SOAP response or SOAP Fault to the client; the client distinguishes normal payloads, Faults, and network errors.

```mermaid
sequenceDiagram
    participant App as Client application
    participant T as WebServiceTemplate
    participant Net as HTTPS transport
    participant D as MessageDispatcher
    participant E as @Endpoint
    participant U as Application service
    App->>T: CreateShipmentCommand
    Note over App,T: Contract mapper creates JAXB request
    T->>Net: SOAP Envelope / XML
    Net->>D: HTTP request + SOAP message
    D->>E: @RequestPayload JAXB request
    E->>U: Domain command
    U-->>E: Domain result
    E-->>D: JAXB response
    D-->>Net: SOAP response
    Net-->>T: HTTP response + SOAP message
    T-->>App: JAXB result -> domain result
```

Other configurations may use `Source`/`DOM` or `SoapMessage` directly. The architectural invariant stays constant: **a business call should never need to know Servlet APIs or XML parsers just to return a result**.

### 4.1. `MessageDispatcherServlet` and Processing Components

| Spring-WS Component | Typical Role |
| --- | --- |
| `MessageDispatcherServlet` | Bridge between HTTP servlet infrastructure and Spring-WS's SOAP model. |
| `WebServiceMessageFactory` | Creates/reads `WebServiceMessage`; for SOAP, may use `SaajSoapMessageFactory` depending on stack and version. |
| `MessageDispatcher` | Selects and invokes endpoints via mappings/adapters and handles interceptors/Faults. |
| `PayloadRootAnnotationMethodEndpointMapping` | Supports routing by the QName of the root element inside the SOAP Body from `@PayloadRoot`. |
| `DefaultMethodEndpointAdapter` | Invokes endpoint methods when argument/return-value resolvers support the corresponding types. |
| `Jaxb2Marshaller` | Converts JAXB models ↔ XML when configured and applied properly at the boundary. |
| `EndpointInterceptor` | Shared pre/post-endpoint hook in Spring-WS, e.g., validation, safe logging, or security. |
| `EndpointExceptionResolver` | Helps turn eligible exceptions into SOAP Faults per policy and contract. |

Do not hardcode all these class names inside business code. They belong to the **SOAP reception and processing machinery**. Exact adapter/resolver capabilities depend on Spring-WS version and endpoint configuration.

## 5. Transport Boundary: HTTP, TLS, Proxies, and Connections

Transport cares about delivering messages to the destination and returning responses; it knows nothing about whether an amount exceeds an account limit or whether a shipment is approved.

### 5.1. Essential Transport Configurations

| Concern | Example Decisions |
| --- | --- |
| Endpoint URL | Domain, `/ws/shipments` path, staging/production environments. |
| TLS | Accepted TLS versions, trust store, certificate validation. |
| mTLS (if used) | Server requires client certificates; certificate lifecycle and trust management. |
| HTTP client | Connection/read timeouts or transport-specific timeouts, pools, and concurrency caps. |
| Proxy/load balancer | Forwarded headers, request limits, keep-alive behavior, routing, and health checks. |
| Request size | Body limits, attachment limits, and read timeouts to mitigate overload. |
| Tracing | Correlation IDs, permitted request metadata; never log sensitive payloads by default. |

Relationship to SOAP:

- HTTP 200 only indicates a successful HTTP response at the transport layer; it **does not prove business approval**.
- A connection timeout may return no SOAP response at all; the client cannot know for sure whether the server already executed the command.
- HTTP 401/403 from a proxy or server may be returned prior to SOAP processing without containing a SOAP Fault.
- Successful TLS protects the authenticated connection per config, yet does not verify SOAP content across all intermediaries or grant business authorization.

### 5.2. Never Put Network Retries Inside a Domain Service

If an endpoint contains code like:

```java
if (httpStatus == 503) {
    Thread.sleep(3000);
    retrySamePayment();
}
```

the code mixes client transport responsibility with business logic and risks retrying an already-completed operation. Low-level HTTP statuses must be translated by the client adapter into **availability errors** or **indeterminate outcomes**; the application layer then decides recovery based on idempotency and business rules.

## 6. SOAP Boundary: Envelope, Header, Body, and Fault

SOAP governs message structure. In SOAP 1.1:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:sh="urn:example:shipment:v1">
  <soapenv:Header>
    <!-- Technical SOAP Headers if required by contract. -->
  </soapenv:Header>
  <soapenv:Body>
    <sh:CreateShipmentRequest>
      <sh:requestId>REQ-2026-1042</sh:requestId>
      <sh:accountId>ACCT-009</sh:accountId>
      <sh:recipientCode>DEST-78</sh:recipientCode>
    </sh:CreateShipmentRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

This is a SOAP 1.1 message carrying business payload `CreateShipmentRequest`. Prefix `sh` can vary; the payload's real identifier is QName `{urn:example:shipment:v1}CreateShipmentRequest`.

| SOAP Section | Function | Layer That Should Handle It |
| --- | --- | --- |
| `Envelope` | Wraps message, identifies SOAP version via namespace. | SOAP message stack. |
| `Header` | Metadata/protocol extensions, security, routing per policy. | SOAP interceptors/callbacks/security adapters. |
| `Body` | Business payload or SOAP Fault. | Endpoint mapping, OXM, and contract adapters. |
| `Fault` | Expresses SOAP processing errors per protocol version. | SOAP exception resolvers and client Fault handlers. |

### 6.1. SOAP 1.1 Differs from SOAP 1.2

| Property | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Typical HTTP media type | `text/xml` | `application/soap+xml` |
| Base Fault | `faultcode`, `faultstring`, optional `detail` | `Code`, `Reason`, optional `Detail` |
| Sender/receiver codes | `Client` / `Server` | `Sender` / `Receiver` |
| Action | `SOAPAction` HTTP header typically used per SOAP 1.1 binding | Action parameter and SOAP 1.2 binding policies per WSDL |

Never swap the two namespaces or Fault formats. If a partner requires SOAP 1.1, a client sending SOAP 1.2 can fail before the endpoint receives the request even though the payload XSD is identical.

### 6.2. SOAP Headers Are Protocol Data, Not Arbitrary Domain Fields

Headers can carry WS-Addressing, WS-Security tokens, timestamps, or routing metadata. Some headers carry `mustUnderstand`, requiring SOAP nodes to understand/process them per protocol rules; never ignore or swallow mandatory headers just because the `Body` parses cleanly.

Sensitive items such as private keys, certificate key material, bearer tokens, or security header values must not be copied into domain commands or persisted as business fields without explicit justification.

### 6.3. Dispatching by Payload QName and SOAPAction

Spring-WS commonly routes endpoints via `@PayloadRoot` using **namespace + localPart of the Body root element**. SOAPAction, if declared in the WSDL, is a separate binding signal; it may be used by certain mappings or infrastructure, yet not every `@Endpoint` routes by SOAPAction automatically.

Never assume a valid SOAPAction suffices when the payload QName is wrong. Partners must match SOAP version, WSDL binding, message structure, and agreed policies together.

## 7. JAXB/OXM Boundary: Translates XML, Never Decides Business Rules

Marshallers/unmarshallers convert Java objects ↔ XML. Example Spring OXM bean:

```java
@Bean
Jaxb2Marshaller shipmentMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("com.example.shipment.contract");
    return marshaller;
}
```

This bean is purely a configuration example, assuming generated JAXB classes live in the package above and JAXB API/runtime versions align with Spring-WS. For Jakarta-based Spring Framework 6/Spring-WS 4, generated code must use `jakarta.xml.bind.*`, never mixing `javax.xml.bind.*` annotations from older toolchains.

Responsibility flow:

```text
SOAP Body XML
  |
  v
Spring-WS/JAXB OXM
  |
  v
Generated contract DTO (CreateShipmentRequest)
  |
  v
ContractMapper -> Domain command
  |
  v
Application service / domain
```

The marshaller does not automatically:

- Decide whether an `accountId` is allowed to create shipments.
- Enforce transactions or idempotency.
- Negotiate TLS/mTLS or timeouts.
- Generate WS-Security signatures without a security stack.
- Emit WSDL-compliant SOAP Faults merely because the schema contains `FaultDetail`.

**Schema validation must also be configured.** Successfully creating a JAXB object does not guarantee all XSD facets were checked; successful XML routing/parsing does not prove business validity.

### 7.1. Optionals, Nulls, and QNames at the Mapping Boundary

Generated Java models vary depending on XSD design:

- `@XmlRootElement` or `JAXBElement<T>` determines how the root marshals.
- `minOccurs="0"` permits omitted elements; `nillable="true"` may permit `xsi:nil="true"`.
- `xs:sequence` requires strict element order in XML.
- `xs:dateTime` can represent timezone-less values unless additional rules exist.
- `xs:decimal` suits monetary values better than binary floating-point numbers.

The mapper should translate these details into unambiguous domain types; never force domain services to inspect XML prefix names or unwrap `JAXBElement`.

## 8. Business Boundary: What Does the Application Service Decide?

For the **CreateShipment** use case, the application layer may need to:

1. Verify the caller is authenticated and authorized to create shipments for the specified account.
2. Check whether `recipientCode` is usable.
3. Detect duplicate requests by `requestId` to enforce idempotency.
4. Create or retrieve the existing shipment per published rules.
5. Persist state changes inside an appropriate transaction.
6. Record events/audits when needed; never assume publishing events to an external broker inside the same DB transaction is atomic without a reliability mechanism.
7. Return a business result independent of HTTP/SOAP.

Domain model example (Java 17):

```java
public record CreateShipmentCommand(
        String requestId,
        String accountId,
        String recipientCode,
        String callerId) {}

public record ShipmentCreation(
        String requestId,
        String shipmentId,
        String status) {}

public interface CreateShipmentUseCase {
    ShipmentCreation create(CreateShipmentCommand command);
}
```

`callerId` in the command must come from the **authenticated identity at the boundary**—such as a verified security context—never trusting an arbitrary string claimed by the caller inside the SOAP Body. If `accountId` arrives in the payload, domain/application authorization must verify permissions on that exact account.

### 8.1. Business Logic Can Be Invoked by Other Adapters

A well-isolated use case can be called from a SOAP endpoint, an HTTP/JSON adapter, a message consumer, or an internal job:

```mermaid
flowchart LR
    A[SOAP endpoint] --> D[CreateShipmentUseCase]
    B[REST controller] --> D
    C[Message consumer] --> D
    D --> E[Domain]
    D --> F[Repository port]
    F --> G[Database adapter]
```

You do not need to build all three adapters. The diagram shows that business logic **knows nothing about whether messages arrived over SOAP or another channel**. If a domain service accepts `HttpServletRequest` or returns `SoapFault`, boundaries have leaked.

### 8.2. Where Do Transactions Live?

Typically, the application service coordinates operations needing consistency and defines the transaction boundary. The SOAP endpoint only receives the request and invokes the use case; never wrap distributed external calls inside a transaction expecting atomicity.

When both writing to a database and publishing an event to a broker, a single database transaction does not guarantee atomicity with the broker. Options such as the **transactional outbox** or explicit state workflows should be considered when consistency and recovery are required. SOAP and WSDL do not provide business-level exactly-once guarantees.

## 9. Contract-First Example: Creating a Shipment

The example below uses a **write operation** to highlight error handling and idempotency boundaries. Assumed namespace: `urn:example:shipment:v1`.

### 9.1. XSD for Request/Response and Fault Detail

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:shipment:v1"
    targetNamespace="urn:example:shipment:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="NonBlankId">
    <xs:restriction base="xs:string">
      <xs:whiteSpace value="collapse"/>
      <xs:minLength value="1"/>
      <xs:maxLength value="80"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="CreateShipmentRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="tns:NonBlankId"/>
        <xs:element name="accountId" type="tns:NonBlankId"/>
        <xs:element name="recipientCode" type="tns:NonBlankId"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CreateShipmentResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="tns:NonBlankId"/>
        <xs:element name="shipmentId" type="tns:NonBlankId"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:complexType name="ServiceFaultType">
    <xs:sequence>
      <xs:element name="code" type="xs:string"/>
      <xs:element name="message" type="xs:string"/>
      <xs:element name="correlationId"
                  type="xs:string" minOccurs="0"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="ShipmentFaultDetail"
              type="tns:ServiceFaultType"/>
</xs:schema>
```

For a complete implementation, WSDL 1.1 must declare the `CreateShipment` operation, `wsdl:message` definitions referencing the global elements, document/literal binding, and the agreed `soapAction`. If `ShipmentFaultDetail` is a published typed Fault, matching `wsdl:fault` and `soap:fault` definitions are required. **Merely declaring a global element in XSD does not make WSDL or Spring-WS automatically emit a typed SOAP Fault.**

### 9.2. Endpoint Acting as an Adapter

Assuming XJC generated matching JAXB classes and the mapper handles all XML/JAXB details:

```java
@Endpoint
public final class ShipmentEndpoint {
    private static final String NS = "urn:example:shipment:v1";

    private final CreateShipmentUseCase useCase;
    private final ShipmentContractMapper mapper;
    private final CallerIdentityProvider identities;

    public ShipmentEndpoint(
            CreateShipmentUseCase useCase,
            ShipmentContractMapper mapper,
            CallerIdentityProvider identities) {
        this.useCase = useCase;
        this.mapper = mapper;
        this.identities = identities;
    }

    @PayloadRoot(namespace = NS,
                 localPart = "CreateShipmentRequest")
    @ResponsePayload
    public CreateShipmentResponse create(
            @RequestPayload CreateShipmentRequest request) {

        String callerId = identities.requireAuthenticatedCaller();
        CreateShipmentCommand command =
                mapper.toCommand(request, callerId);

        ShipmentCreation result = useCase.create(command);
        return mapper.toResponse(result);
    }
}
```

`ShipmentContractMapper` and `CallerIdentityProvider` are **application abstractions**, not built-in Spring-WS classes. The example assumes direct JAXB model mapping; depending on XSD/codegen and adapters, parameters/returns may use `JAXBElement<T>`. JAXB configuration, method argument resolvers, schema validation, and security must be properly configured before execution.

**Key takeaway:** the endpoint contains no SQL, no `HttpServletResponse.setStatus(...)`, no manual XML parsing, and no HTTP retries. It translates contract → use case → contract.

### 9.3. Dedicated Mapper Example

```java
public final class ShipmentContractMapper {

    public CreateShipmentCommand toCommand(
            CreateShipmentRequest request, String callerId) {
        return new CreateShipmentCommand(
                request.getRequestId(),
                request.getAccountId(),
                request.getRecipientCode(),
                callerId);
    }

    public CreateShipmentResponse toResponse(
            ShipmentCreation result) {
        CreateShipmentResponse response =
                new CreateShipmentResponse();
        response.setRequestId(result.requestId());
        response.setShipmentId(result.shipmentId());
        response.setStatus(result.status());
        return response;
    }
}
```

The mapper does not enforce authorization; it merely translates data. `callerId` comes from the security boundary, and the use case still checks account/resource authorization. If one day partners change the JAXB response shape while domain results remain unchanged, the mapper absorbs that translation.

### 9.4. Returning a Successful SOAP Response

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:sh="urn:example:shipment:v1">
  <soapenv:Body>
    <sh:CreateShipmentResponse>
      <sh:requestId>REQ-2026-1042</sh:requestId>
      <sh:shipmentId>SHP-51042</sh:shipmentId>
      <sh:status>CREATED</sh:status>
    </sh:CreateShipmentResponse>
  </soapenv:Body>
</soapenv:Envelope>
```

`CreateShipmentResponse` conforms to the XSD; every child element carries the right namespace and sequence. Clients on other platforms may use different prefixes yet still decode the XML cleanly via QNames.

## 10. Placing Validation at the Right Layer

"Validation" has several distinct meanings and should never be dumped into a single method.

| Check | Question | Where It Belongs |
| --- | --- | --- |
| HTTP/transport | Is body too large, connection valid, TLS trusted? | Reverse proxy, HTTP server/client, transport config. |
| SOAP protocol | Right Envelope version, mandatory headers understood, valid Fault format? | Spring-WS SOAP message stack/interceptors. |
| XML/XSD | Right QName, types, `xs:sequence`, min/max, cardinality? | Schema validator/interceptor, OXM validation, and contract tests. |
| Authentication | Who is the caller? Do certificate/token/signature match policy? | TLS/security filters/WS-Security. |
| Authorization | Is the caller allowed to create shipments for this `accountId`? | Application/security/domain authorization. |
| Business rules | Is destination supported, shipment quota available? | Domain/application service. |
| Data integrity | Does `requestId` collide with a different payload; DB constraints intact? | Application service + persistence constraints. |

In Spring-WS, `PayloadValidatingInterceptor` can validate payloads against XSD. `Wss4jSecurityInterceptor` can enforce WS-Security policies in compatible stacks. However, **merely declaring an XSD or choosing SOAP does not turn these interceptors on automatically**.

Check interceptor ordering in actual configuration; for example, if validation must run before the use case, verify invalid requests are rejected before business code executes. Authentication/authorization must happen early enough to avoid leaking sensitive data, while still separating XML parser errors, SOAP stack errors, and security policy errors.

## 11. Error Boundaries: Transport Failure, SOAP Fault, and Business Rejection

A practical question: **What does "creating a shipment failed" mean?** There are at least four distinct cases.

### 11.1. Classification Matrix

| Phenomenon | Example | What the Client Can Conclude | How to Handle |
| --- | --- | --- | --- |
| **Transport failure** | TLS handshake fail, timeout, connection reset | No SOAP response; shipment creation outcome may be unknown | Check connectivity, query status by request ID; retry only when safe |
| **SOAP protocol/contract Fault** | Wrong SOAP version, unrecognized mandatory header, schema violation | Message was not processed normally under contract | Fix binding/schema/security; inspect fault code/detail |
| **Technical processing error** | Downstream service failure, database unavailable | Operation may have failed or outcome unknown if response lost | Recognize Fault/transport error; recover per contract |
| **Business rejection** | Account suspended, region unsupported | Server likely processed request cleanly and made a rejection decision | Read structured business error code; never retry blindly |
| **Success** | Shipment created, `shipmentId` returned | Published outcome achieved | Use status ID to continue workflow |

**HTTP 200 does not guarantee business success.** A normal SOAP response can carry a `rejected` branch if the XSD models business outcomes that way. Conversely, HTTP 500 may contain a SOAP 1.1 Fault, or an HTTP/proxy error lacking a SOAP Envelope. Clients must inspect the actual message type.

### 11.2. Illustrative SOAP 1.1 Fault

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
          <sh:code>RECIPIENT_CODE_INVALID</sh:code>
          <sh:message>Recipient code is invalid</sh:message>
          <sh:correlationId>CORR-9204</sh:correlationId>
        </sh:ShipmentFaultDetail>
      </detail>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

In SOAP 1.1 over HTTP, a SOAP Fault normally accompanies HTTP 500 per binding. `faultcode`/`faultstring` follow the protocol; `ShipmentFaultDetail` holds the application error designed in XSD/WSDL. If partners use SOAP 1.2, Fault structure and fault codes differ; this exact XML cannot be reused verbatim.

Never return stack traces, SQL, internal hostnames, or private keys in `faultstring` or `detail`. `correlationId` is only controlled tracing data, not an authentication token.

### 11.3. Typed Fault Details Need Contract-Aligned Resolvers

Java exceptions like `IllegalArgumentException` or `DataIntegrityViolationException` should never leak raw as public contract data. Spring-WS provides `EndpointExceptionResolver` and implementations like `SoapFaultMappingExceptionResolver` to translate exceptions into SOAP Faults.

However, mapping fault code/reason **does not automatically ensure** `detail` matches `ShipmentFaultDetail`. When WSDL declares a typed Fault, add appropriate custom handling to build XML details matching the QName and schema, and test with real WSDL-generated clients.

For common business rejections, teams may choose a **response with a rejected outcome branch** instead of a Fault. Both designs require a clear contract. Never randomly emit the same `ACCOUNT_BLOCKED` code as a normal response in one place and a SOAP Fault in another, making client handling brittle.

### 11.4. Mapping Errors by Responsibility

```mermaid
flowchart TD
    A[Receive CreateShipment command] --> B{Valid SOAP message?}
    B -->|No| C[Transport/protocol/schema failure]
    B -->|Yes| D{Auth & permissions valid?}
    D -->|No| E[Security/auth failure]
    D -->|Yes| F{Business rules accept?}
    F -->|No| G[Structured rejection or WSDL-typed Fault]
    F -->|Yes| H[Commit per policy and return result]
    H --> I{Client receives response?}
    I -->|Yes| J[Completed on client side]
    I -->|No| K[Unknown outcome: query status]
```

This diagram expresses **outcome semantics**, without implying SOAP endpoint mapping always runs after one fixed interceptor. When a connection drops, not every client-side failure can even be detected by the server or answered with a SOAP Fault.

## 12. SOAP Client: Separating Transport Config from Service-Calling Business Logic

The calling side should enforce clear boundaries too. `WebServiceTemplate` handles SOAP messages, marshallers/unmarshallers, and transport. A client adapter accepts business inputs, converts them to JAXB requests, and translates SOAP responses/Faults into domain outcomes.

```java
public final class ShipmentSoapGateway {
    private final WebServiceTemplate template;
    private final ShipmentClientMapper mapper;

    public ShipmentSoapGateway(
            WebServiceTemplate template,
            ShipmentClientMapper mapper) {
        this.template = template;
        this.mapper = mapper;
    }

    public ShipmentCreation create(CreateShipmentCommand command) {
        CreateShipmentRequest request = mapper.toRequest(command);

        Object payload = template.marshalSendAndReceive(
                request,
                new SoapActionCallback(
                        "urn:example:shipment:v1/CreateShipment"));

        CreateShipmentResponse response =
                mapper.requireCreateShipmentResponse(payload);
        return mapper.toDomain(response);
    }
}
```

`ShipmentClientMapper` is a hypothetical adapter. SOAPAction in the example must match the real WSDL. If XJC generates `JAXBElement<T>`, the mapper must construct the wrapper with the exact QName before marshalling. `WebServiceTemplate` needs properly configured message factory, marshaller/unmarshaller, transport, and Fault handling; the snippet above only illustrates responsibility boundaries.

### 12.1. What Should the Client Adapter Handle?

- Selecting configured endpoint URI, message factory, and WSDL-defined SOAPAction.
- Configuring connection/read timeouts, TLS/mTLS, proxies, and certificate trust.
- Marshalling/unmarshalling XML payloads via OXM.
- Distinguishing business responses, SOAP Faults, and connection errors lacking responses.
- Attaching correlation/request IDs and use-case retry policies with safe bounds.
- Translating contract error codes into application exceptions/results without leaking raw SOAP stack exceptions everywhere.

### 12.2. What Should the Client Adapter Not Handle?

Do not enforce account limits, inspect server-internal financial databases, invent SOAP Fault codes for partners, or treat "no response received" as "the server never executed it."

## 13. Retries, Idempotency, and Transactions: Boundaries You Must Not Confuse

For a write command, consider this scenario:

1. Client sends `CreateShipmentRequest` with `requestId=REQ-2026-1042`.
2. Server processes and commits creating shipment `SHP-51042`.
3. Connection resets before the SOAP response reaches the client.
4. Client catches `WebServiceIOException` or an equivalent transport exception.

If the client resends the request with a brand-new ID and the server creates another shipment, the system produces duplicate data even though the first call succeeded.

**SOAP, WSDL, and HTTP timeouts do not provide exactly-once delivery.** Business-level rules are required.

### 13.1. Designing Idempotency per Command

An implementation can use a stable `requestId` scoped to the identity/account plus a payload fingerprint:

```text
CreateShipment(account, requestId, payloadHash)
  ├── requestId unseen
  │   └── Create shipment, save result, commit
  ├── requestId seen + same payload
  │   └── Return saved result or in-progress status
  └── requestId seen + different payload
      └── Return conflict error with stable code
```

Policy must define: who scopes the idempotency key, retention period, how `PROCESSING` state is handled, when retries are permitted, and when status lookup must precede retry. Use database constraints/transactions to prevent race conditions between concurrent requests sharing the same ID.

### 13.2. Where to Place Retries

| Scenario | Recommendation |
| --- | --- |
| Pure GET/query, idempotent, transient failure | Client adapter may retry within bounds if SLA and policy allow. |
| Write command with solid request ID/idempotency | Retry per contract keeping the exact same request ID and payload; cap backoff. |
| Timeout after sending command, outcome unknown | Prefer querying status by request ID; do not immediately issue a new command ID. |
| Deterministic business rejection | Never retry identically unless inputs or business state changed. |
| Invalid SOAP schema, signature, or credentials | Fix root cause; repeated retries will fail and may cause lockouts/overload. |

Values like `Retry-After`, HTTP 503, or Fault codes can serve as useful signals when the contract/stack documents their use; **no signal replaces idempotency**.

## 14. Security: Layering to Protect the Right Assets

In enterprise integrations, security often operates across multiple layers simultaneously:

| Layer | Mechanism | What It Protects |
| --- | --- | --- |
| Transport | HTTPS/TLS, mTLS, certificate validation | Transport channel and/or connection-level peer identity. |
| SOAP message | WS-Security XML Signature, Encryption, Timestamp, tokens | Integrity, signer provenance, message confidentiality per policy. |
| XML parsing | Disable DTDs/external entities when unneeded; cap entity expansion | Reduces XML parser exploitation and resource exhaustion. |
| Application | Authentication context, account/resource authorization, audit | Permission to execute operations and access specific data. |
| Infrastructure | Secret/keystore management, rotation, revocation checks per policy | Lifecycle of keys, certificates, and confidential material. |

A valid mTLS certificate **does not mean** the caller owns every customer account; a valid WS-Security signature **does not mean** the command is allowed to modify arbitrary shipments.

### 14.1. Security Processing Order

Depending on topology:

- Reverse proxy/HTTP container can verify TLS/mTLS before `MessageDispatcherServlet`.
- SOAP security interceptor can verify signatures, timestamps, tokens, and relevant headers once the message is parsed.
- Application service checks authorization against the resolved account/resource.
- Repository/adapter can enforce tenant isolation, constraints, and auditing.

Never write business code assuming `request.getAccountId()` is trustworthy merely because it appears in the SOAP Body. Combine authenticated identity with authorization rules.

### 14.2. Preventing XML Wrapping and Excessive Logging

When using XML Signature, the signed element scope and the element consumed by the application must align per policy. Never reserialize signed messages arbitrarily or merely check "a signature exists" while processing a different SOAP Body.

All logs must avoid tokens, passwords, signatures, private keys, sensitive financial details, or unnecessary personal data. Logging operation, outcome, correlation ID, and permitted error codes usually suffices for system observability.

## 15. Interceptors: Cross-Cutting Processing, Not Business Logic

Spring-WS interceptors suit cross-cutting concerns across endpoints: schema validation, WS-Security, tracing/correlation, error guardrails, or safe logging.

Conceptual configuration example for validation and security:

```java
@Configuration
@EnableWs
public class SoapInfrastructureConfig implements WsConfigurer {

    private final PayloadValidatingInterceptor validator;

    public SoapInfrastructureConfig(
            PayloadValidatingInterceptor validator) {
        this.validator = validator;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(validator);
    }
}
```

This is a structural template assuming `validator` is instantiated with the matching XSD and the Spring context includes `MessageDispatcherServlet` and the required JAXB endpoint adapter. Real setups may need additional beans and imports. Never copy this abbreviated snippet and assume schema validation or WS-Security is fully configured.

### 15.1. Things Unsuitable for Interceptors

- Calculating fees or checking account balance limits.
- Persisting shipment records as a side effect of logging.
- Running multi-endpoint business transactions.
- Modifying XML payloads after signature verification without an explicit design.
- Returning distinct business error codes based solely on infrastructure exception classes.

If an interceptor needs to call a domain service to make core business decisions, revisit putting that logic inside the use case and authorization service instead of hiding hard-to-test mechanics.

### 15.2. Interceptor Order Is Part of the Architecture

With multiple interceptors, verify ordering and error-handling behavior in your Spring-WS version:

- Validation should run before the use case handles invalid XML data.
- WS-Security must enforce policy before the application trusts the payload.
- Audit/logging must never expose sensitive data or swallow Faults.
- If an interceptor rejects a request, the endpoint may never run; tests must verify this using real SOAP XML.

Never assume execution order merely from how boxes appear in a diagram unless runtime behavior is verified.

## 16. Observability and Performance by Boundary

To find the exact bottleneck, measure each component instead of merely reporting "SOAP is slow."

| Metric | Layer | What It Helps Detect |
| --- | --- | --- |
| DNS/TCP/TLS handshake, connection reuse | Transport | Slow connections, certificate trust errors, poor pool config |
| Request size, upload/download duration | Transport | Huge payloads, suboptimal compression |
| XML parse/marshal time, validation cost | SOAP/OXM | XML, schema, and object-allocation overhead |
| WS-Security signature/encryption time | SOAP security | CPU spikes, unexpected policy/timestamp settings |
| Endpoint dispatch and interceptor latency | Spring-WS boundary | Slow handler mapping, validation, or security steps |
| Business service latency, DB queries | Application/infra | Locks, DB pool exhaustion, slow downstreams, transactions |
| p50/p95/p99, throughput, error rate | End-to-end | SLA/SLO compliance under realistic load |

Attach correlation IDs via client adapters, SOAP headers, or appropriate contract metadata. Propagate IDs to logs/traces without invalidating XML signatures. Avoid full SOAP message logging by default in production.

### 16.1. An Analysis Scenario

Suppose `CreateShipment` p95 jumps from 200 ms to 900 ms after enabling WS-Security signatures. Do not conclude "SOAP doesn't scale" before measuring:

1. Are TLS handshakes reused?
2. Is XML Signature signing only the required parts with the policy-specified algorithms?
3. Did payload size/DOM overhead increase?
4. Did DB queries or locks change?
5. Are CPU/GC saturated at active concurrency?

Separating layers prevents modifying domain code when the real bottleneck sits in security/transport, or vice versa.

## 17. Anti-Patterns and Boundary-Aligned Fixes

### 17.1. Endpoint Manipulating `HttpServletRequest` Directly for Business Decisions

**Symptom:** endpoint method inspects an HTTP header and decides shipment state itself instead of pulling identity from the security boundary and invoking a use case.

**Improvement:** pass authenticated identity into context/command and let application authorization enforce permissions. Raw HTTP headers are untrusted external data until verified by a trusted mechanism.

### 17.2. Domain Service Returning `SoapFault` or HTTP Statuses

**Symptom:** `CreateShipmentUseCase` depends on `SoapFault`, `WebServiceTemplate`, or `HttpStatus`.

**Improvement:** domain returns internal business results/exceptions with stable codes; the SOAP adapter maps them per WSDL. Other adapters can map the same results to their own protocols.

### 17.3. Turning Every Error into a Generic `Server` SOAP Fault

**Symptom:** suspended accounts, invalid schemas, and database timeouts all emit the exact same codeless `Server` Fault.

**Improvement:** design a classification table and consistent typed details/rejected responses. Never leak internal exceptions; give clients clear signals on what to do next.

### 17.4. Parsing XML Strings Manually Inside the Endpoint

**Symptom:** endpoint uses regex or `String.indexOf("<accountId>")` to extract values.

**Improvement:** use QNames, XSD validation, and OXM/JAXB or hardened XML parsers. Prefix/namespace variations break regexes, and XML carries specific encoding and entity rules.

### 17.5. Retrying Any Request That Times Out

**Symptom:** client resends the command with a fresh request ID after a dropped connection.

**Improvement:** enforce idempotency keys and status queries. A lost connection does not prove the server never committed.

### 17.6. Passing JAXB DTOs Straight into Repositories

**Symptom:** repository interfaces accept `CreateShipmentRequest`, coupling persistence directly to schema changes.

**Improvement:** use a contract → command/domain mapper; repositories depend on domain types or dedicated persistence types.

### 17.7. Skipping WS-Security or Certificate Policies Because HTTPS Is Enabled

**Symptom:** partner WSDL requires signed messages, yet the app only configures TLS and assumes that satisfies the policy.

**Improvement:** distinguish TLS/mTLS from XML Signature/Encryption; test policy, trust, timestamps, and interoperability on real SOAP messages.

## 18. Testing by Each Boundary

A well-bounded design allows testing each part independently and integrating at the outer layer.

### 18.1. Business Unit Tests

No SOAP Envelope or HTTP server is needed to test:

- Caller lacks permission on `accountId` → rejected.
- Unsupported `recipientCode` → returns matching business error code.
- Same `requestId` and identical payload → does not create a second shipment.
- Same `requestId` with different payload → returns conflict.
- Repository failure or transaction rollback → leaves no partial state per internal contract.
- Outbound events required → verifies outbox or recovery rules.

The goal is proving **business logic is right** even without SOAP transport.

### 18.2. XML/XSD and JAXB Tests

- Requests/responses have the exact QName, namespace, and `xs:sequence`.
- Missing required fields, wrong types, max-length violations, and wrong-namespace elements are caught.
- `JAXBElement`/`@XmlRootElement` emits the right root QName.
- SOAP 1.1/1.2 uses the matching binding.
- Typed Fault details conform to schema when required by contract.

Java object → XML → Java object round-trips are useful, yet must include XSD validation; two sides sharing the same broken serializer can still pass round-trip tests.

### 18.3. Spring-WS Endpoint and Client Tests

Spring-WS provides mock helpers such as `MockWebServiceClient` and `MockWebServiceServer` to test SOAP messages without live network calls. Conceptual example:

```java
MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);

client.sendRequest(withPayload(new StringSource(requestXml)))
      .andExpect(noFault())
      .andExpect(payload(new StringSource(expectedResponseXml)));
```

This example assumes `applicationContext` configures endpoints/mappings, and `requestXml`/`expectedResponseXml` are **XML payloads** inside the SOAP Body, not full HTTP responses. Add the static imports matching the Spring-WS test API in your project.

On the client side, `MockWebServiceServer` verifies payloads, SOAPAction, and Faults; test timeouts/TLS using transport mocks or an appropriate integration environment.

### 18.4. Integration and Interoperability Matrix

| Scenario | Expected Result |
| --- | --- |
| Valid request, valid permissions | Schema-valid SOAP response matching domain result. |
| XML with wrong QName or missing required field | Rejected at boundary; business logic never runs. |
| SOAP 1.2 sent to SOAP 1.1 endpoint | Rejected per version/binding policy. |
| Invalid WS-Security signature | Business logic never runs; fails per security policy. |
| Valid caller lacking account permissions | Application authorization rejects without leaking sensitive details. |
| Domain business rejection | `rejected` response or WSDL-typed Fault; client handles code. |
| Backend failure | Infrastructure error mapped safely; no stack trace leaked. |
| Timeout after commit | Client queries status by request ID; no duplicate shipment created. |
| Retry with same ID and payload | Idempotent result; no duplicate record created. |
| Java/JAXB and .NET client | Both agree on namespaces, data types, Faults, and security policies. |

## 19. Package Layout and Dependency Structure for Larger Projects

An illustrative reference layout:

```text
src/main/java/com/example/shipment/
├── contract/               # XSD-generated JAXB classes (usually under build/)
├── soap/
│   ├── ShipmentEndpoint.java
│   ├── ShipmentSoapGateway.java
│   ├── ShipmentContractMapper.java
│   └── SoapInfrastructureConfig.java
├── application/
│   ├── CreateShipmentUseCase.java
│   ├── CreateShipmentCommand.java
│   └── CreateShipmentService.java
├── domain/
│   ├── Shipment.java
│   ├── ShipmentPolicy.java
│   └── ShipmentRepository.java
└── infrastructure/
    ├── JpaShipmentRepository.java
    └── OutboxPublisher.java
```

**Note:** `contract/` in the diagram denotes a logical Java package; actual generated JAXB sources should go into `target/generated-sources/...` or `build/generated/...` and be added to compiler source roots rather than edited by hand in `src/main/java`.

Dependency direction to enforce:

```mermaid
flowchart TD
    A[SOAP adapters + JAXB contract] --> B[Application/use case]
    B --> C[Domain types + ports]
    D[Persistence/outbound adapters] --> C
    E[Spring-WS infrastructure] --> A
```

Domain code never imports `org.springframework.ws.*`, `jakarta.xml.bind.*`, or `jakarta.servlet.*` to model business rules. Outer adapter layers depend on those libraries and convert data. Smaller projects can use packages instead of separate modules; what matters is dependency direction and clear responsibility.

## 20. Practice Exercises

### Exercise 1 — Classify Responsibilities

Given these tasks: TLS handshake, checking `mustUnderstand`, parsing XSD, calculating shipping fees, querying a shipment in DB, retrying timeouts, computing XML Signature, emitting a SOAP Fault. Assign each to transport, SOAP/protocol, OXM/contract, application, or infrastructure. For tasks spanning multiple layers, state which layer decides and which executes.

### Exercise 2 — Refactor an Overloaded Endpoint

Suppose an `@Endpoint` opens HTTP connections directly, parses XML with DOM, checks permissions with SQL queries, and updates the database. Redesign it into endpoint + contract mapper + application service + repository port; describe dependency direction and unit-test scope.

### Exercise 3 — Verify Post-Commit Timeouts

Build a `CreateShipment` use case taking `requestId` and recording processed requests. Simulate the server committing successfully while dropping the connection before returning the response. Retry with the same ID and query status; prove no second shipment is created.

### Exercise 4 — Contracted SOAP Faults

Define codes `RECIPIENT_CODE_INVALID` and `DEPENDENCY_UNAVAILABLE`. Decide which scenario is a business rejection and which requires a SOAP Fault; design typed `detail` elements and matching client handling. Test against SOAP 1.1/1.2 bindings.

### Exercise 5 — Multi-Layer Security

Set up a test environment enforcing mTLS and policy-based WS-Security; send messages with an untrusted certificate, an invalid signature, and valid XML targeting an unauthorized account. Confirm each request is blocked at its proper boundary with zero unauthorized data modifications.

## 21. Architecture Review Checklist

- [ ] XSD/WSDL is the single source of truth for the contract, with explicit namespaces and versions.
- [ ] Transport manages URIs, TLS/mTLS, timeouts, connection pools, and HTTP errors.
- [ ] SOAP layer manages Envelope, Header, Body, Faults, versions, and bindings.
- [ ] JAXB/OXM converts payload XML without holding business rules.
- [ ] `@Endpoint` translates contract request → use case → contract response; no manual XML parsing or direct DB access.
- [ ] Application services accept commands/domain types independent of SOAP/HTTP.
- [ ] Identity is authenticated, and authorization validates real accounts and resources.
- [ ] Schema validation, SOAP security, and Fault mapping are explicitly configured and tested.
- [ ] Business rejections, SOAP Faults, and response-less connection errors are cleanly distinguished.
- [ ] Idempotency/recovery exists for side-effecting commands under timeouts/retries.
- [ ] SOAPAction, SOAP version, typed Faults, and client interoperability are tested with real XML.
- [ ] Logging/tracing neither leaks sensitive data nor breaks XML signatures.
- [ ] CI runs contract tests, endpoint/client tests, and required security/integration tests.

## 22. Summary

**Transport answers "was the message delivered over the connection?"; SOAP answers "does the message follow protocol structure and semantics?"; the application answers "is this request permitted and what business outcome must be produced?".** XSD/WSDL, JAXB/OXM, and Spring-WS endpoints connect those boundaries into a testable system.

In a contract-first Spring Web Services architecture, the endpoint is merely the SOAP adapter; application/domain logic owns business rules, transactions, and idempotency; security and validation sit at well-defined checkpoints. Clear boundaries enable accurate SOAP Fault handling, safe timeout recovery, strong protection via TLS/WS-Security/certificates, and lasting interoperability across enterprise systems.
