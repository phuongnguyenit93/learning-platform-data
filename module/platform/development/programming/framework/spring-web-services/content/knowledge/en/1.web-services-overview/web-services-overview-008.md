# When SOAP Fits and the Trade-offs in Complexity and Performance

## 1. Objectives and context

SOAP (Simple Object Access Protocol) is an XML-structured message exchange protocol. In enterprise systems, SOAP commonly pairs with WSDL to describe the service contract, XSD to define data structures, and WS-* specifications to address security or cross-system communication needs. Spring Web Services (Spring-WS) is a strong choice for building SOAP services using a **contract-first** approach: define the XML/XSD/WSDL contract first, then develop endpoints and clients implementing that contract.

Not every system needs SOAP. What must be decided is whether SOAP's properties and accompanying standards ecosystem deliver enough value to outweigh the cost of contract design, XML processing, security integration, and operations.

After this lesson, you will be able to:

- Recognize scenarios where SOAP has a clear advantage and scenarios where REST/JSON, gRPC, or asynchronous mechanisms should be considered.
- Distinguish the benefits of WSDL/XSD, SOAP Faults, and WS-Security from guarantees that SOAP itself **does not automatically provide**.
- Evaluate costs across development, compatibility, security, message size, latency, and processing resources.
- Make decisions grounded in partner constraints and measured metrics, and apply them to contract-first Spring-WS design.

## 2. What does SOAP actually deliver?

A SOAP message has an `Envelope`, an optional `Header`, and a `Body`. `Body` carries business data or a `Fault`; `Header` can carry metadata and processing information such as WS-Security elements. SOAP typically operates over HTTP/HTTPS, yet the SOAP concept is not synonymous with HTTP or HTTPS.

In a typical SOAP integration, the layers serve distinct roles:

| Component | Role | Things to keep in mind |
| --- | --- | --- |
| **SOAP Envelope** | Defines XML message formatting and exchange rules. | SOAP does not itself define business rules, user authentication, or retry policies. |
| **XSD** | Defines data types, elements, requiredness, constraints, and namespaces. | XSD excels at XML structure; business rules involving system state still belong in application logic. |
| **WSDL** | Describes operations, requests/responses, bindings, and service access addresses. | Explicit contracts enable client code generation, yet versions and compatibility rules must be aligned. |
| **JAXB** | Maps between XML and Java objects. | Mapping and generated classes depend on the XSD and JAXB runtime version. |
| **Spring-WS** | Maps SOAP payloads to endpoints, supporting marshalling, interceptors, clients, and SOAP Faults. | Schema validation, security, and error handling must be configured as required; not every WS-* extension is built in by default. |
| **WS-Security** | Family of message-level security mechanisms, such as digital signatures, encryption, and timestamps. | Requires configuration, key/certificate management, and partner interoperability testing. |
| **TLS/HTTPS** | Protects the transport channel between TLS endpoints. | Does not replace message-level digital signatures when content must be verified across intermediaries. |

A note on comparisons: SOAP is a messaging protocol, whereas REST is an API architectural style. In practice, people typically compare **SOAP/WSDL/XML over HTTP** with **REST-style HTTP APIs exchanging JSON**; those are the two concrete implementation options to weigh.

## 3. Cases where SOAP should be chosen

### 3.1. A partner or existing platform mandates WSDL/SOAP

This is the strongest reason. For example, a partner payment gateway, core banking platform, insurance system, customs portal, or long-standing ERP only exposes a WSDL and requires clients to send SOAP per the exact binding.

Here, choosing SOAP is primarily about **meeting the integration contract**. Switching to JSON internally could add an extra translation layer while external partner communication must still conform to SOAP.

Before starting, confirm the SOAP version, canonical WSDL/XSD, authentication method, certificate policies, error codes, size limits, timeouts, test suites, and sandbox environment. Never infer these details from WSDL operation names alone.

### 3.2. Data contracts must be strictly governed and long-lived

WSDL/XSD helps when multiple teams or companies share an API over many years:

- Elements, data types, element order, namespaces, and requiredness are published by contract.
- Tooling across multiple languages can generate data models and clients from WSDL/XSD.
- Contract testing can verify requests/responses match the schema before invoking business logic.
- Breaking changes are identified and managed by version.

For instance, with a required `paymentId` and `status` restricted to `PROCESSING`, `SETTLED`, `REJECTED`, XSD establishes an explicit data boundary. However, **a valid WSDL does not guarantee real-world interoperability**: clients can still interpret timezones, null values, XML signature order, or duplicate-transaction behavior differently.

### 3.3. Message-level security is required and the partner specifies WS-Security

HTTPS is usually sufficient to protect data over a controlled point-to-point connection. Yet if messages traverse intermediaries, get stored for replay/deferred processing, or require content-signature verification independent of individual TLS links, WS-Security may be necessary.

XML digital signatures let receivers verify integrity and signer identity for signed content; XML encryption protects encrypted parts per policy. Proper enforcement still depends on which parts are signed/encrypted, key management, timestamp verification, and replay prevention.

Spring-WS can integrate security interceptors like `Wss4jSecurityInterceptor`. Even so, merely picking SOAP does not mean signing, encryption, tokens, replay protection, or certificate management come preconfigured.

### 3.4. Alignment with an enterprise integration standards ecosystem

Some partners require specific policies or specifications in the WS-* family (such as WS-Addressing, WS-Security, WS-ReliableMessaging) along with dedicated interoperability test suites. SOAP fits when both parties explicitly agree on **which specification, which version, and which mechanisms are actually supported**.

In particular, do not assume every WS-* utility is built into Spring-WS. Requirements like reliable messaging, distributed transaction coordination, or exactly-once delivery require checking the entire stack's capabilities and usually implementing additional business mechanisms.

### 3.5. Service interfaces prioritize stability over rapid change

For enterprise transactions with strict forms, low churn, and long integration lifecycles, the upfront cost of contract design can pay off through operational stability, testability, and controlled evolution.

Conversely, if an API changes rapidly alongside UI iterations and has no WSDL/WS-* mandate, the rigidity of XML contracts can slow down development cycles.

## 4. When is SOAP usually not an effective choice?

| Context | Option worth considering | Reason |
| --- | --- | --- |
| Simple CRUD API for web/mobile where data is mostly JSON | HTTP API/REST with JSON | Easier to consume in browsers and apps; documentation and observability are typically simpler. |
| Very high-frequency internal calls needing compact encoding and strict RPC | gRPC/Protocol Buffers or suitable protocol | Binary payloads and RPC streaming can reduce serialization/parse overhead on certain workloads; benchmark on real data. |
| Continuous events, logs, or notifications without immediate request/response | Broker/message streaming | Decouples producers and consumers and supports backpressure and asynchronous processing. |
| Transferring large files or binary blobs | Object storage/file transfer; or MTOM if both sides mandate SOAP | Inline base64 inflates payload size; MTOM requires compatibility and dedicated configuration. |
| System and partners have no need for XML schemas, WS-*, or WSDL | HTTP API/JSON or lighter alternatives | Operational overhead of XML tooling, namespaces, and SOAP contracts may not pay off. |

These are selection tendencies, not absolute rules. An application can serve JSON APIs to mobile apps, use gRPC between internal services, and simultaneously use Spring-WS at the boundary connecting to enterprise partners.

## 5. Trade-offs that must be accounted for

### 5.1. Development complexity and contract lifecycle

With contract-first Spring-WS, the workflow typically looks like:

```mermaid
flowchart LR
    A[Capture business requirements] --> B[XSD and versioning]
    B --> C[WSDL/binding]
    C --> D[Generate JAXB classes]
    D --> E[Spring-WS endpoint]
    E --> F[Validation, SOAP Faults, and security]
    F --> G[Client and interoperability tests]
    G --> H[Deploy, monitor, and version upgrades]
```

Practical costs arise from concrete tasks:

1. Maintaining namespaces, date/time formats, decimals, optional elements, cardinality, and XSD/WSDL versions.
2. Keeping JAXB classes generated from XSD in sync; controlling build setups, data types, and contract changes.
3. Configuring `@Endpoint`, payload mappings, schema validation, SOAP Faults, interceptors, and security.
4. Testing against real partner clients, including SOAPAction, namespaces, headers, certificates, and parser behavior.
5. Maintaining documentation and change processes when multiple parties update their clients on independent schedules.

A seemingly minor change—such as changing a namespace, element name, or element order in `xs:sequence`—can prevent legacy clients from reading messages. Even adding an optional field requires evaluating whether existing clients and validators accept unknown elements; **never assume every additive change is backward compatible**.

### 5.2. Payload size and bandwidth

SOAP uses XML with tags, namespaces, an Envelope, and sometimes multiple headers. For the same business model, SOAP/XML messages are usually larger than JSON, especially when the core data is small or carries heavy security metadata.

The impact depends on context:

- **Small, high-volume messages:** fixed envelope overhead and XML creation/parsing can be noticeable.
- **Deeply nested structures:** size grows with nesting depth, tag names, and namespaces.
- **Signed/encrypted messages:** add elements, digests, signatures, or ciphertext.
- **Compressed links:** gzip can narrow wire-size differences, though compression/decompression itself consumes CPU.
- **Binary payloads:** inline base64 substantially inflates size; MTOM/XOP helps if both sides support and test it properly.

There is no fixed rule like "SOAP is always X% slower": results vary by payload, XML libraries, security, network, data, JVM, and configuration.

### 5.3. Latency, throughput, and CPU

Total request processing time can be broken down as:

```text
Total time ≈ network + TLS + data conversion + XML parsing
           + validation + signature/encryption verification
           + business logic and data access + queueing/resource contention
```

This is an analytical model, not an exact additive formula measurable in isolation on every system. When database queries dominate request time, SOAP overhead may be negligible. At thousands of small requests per second, XML processing and WS-Security overhead can become a bottleneck.

Distinguish three metrics:

| Metric | Question to answer |
| --- | --- |
| **Latency (p50, p95, p99)** | How long does it take to complete a request? Do tail-latency requests violate SLAs? |
| **Throughput** | How many requests/second can one instance sustain within error and latency budgets? |
| **CPU, memory, GC** | How many resources do XML parse/marshal, schema validation, and XML signatures consume? |

SOAP alone does not dictate scalability. Connection pool sizes, thread pools, timeouts, caching, backend speed, ingress limits, and concurrency also shape the final result.

### 5.4. Security and operational complexity

WS-Security can fulfill requirements TLS alone cannot solve, at a cost:

- Securing secret keys, tracking certificate expiration, rotating keys, managing trust chains, and handling revocation.
- Synchronizing clocks, handling `Timestamp`, checking replay/nonces when policy requires.
- Aligning algorithms, XML canonicalization, signed element scopes, signing/encryption order, and token formats with partners.
- Preventing leaks of account numbers, tokens, sensitive payloads, or certificate details in logs.
- Hardening XML parsers against malicious inputs (such as external entities and entity expansion), bounding document size and depth.

These costs are justified only when matching security requirements exist. Do not enable complex mechanisms merely because the system uses SOAP.

### 5.5. Observability and error handling

SOAP Faults provide a protocol-level error format. Yet applications must still define how to distinguish:

- **Contract/technical errors:** schema-invalid XML, invalid SOAP headers, bad signatures, unroutable endpoints.
- **Business errors:** transaction does not exist, limit exceeded, rejected per partner rules.
- **Transient infrastructure errors:** timeouts, backend outages, overload.

There is no single mapping universal to all domains. Some systems use SOAP Faults for invalid requests; others model business errors as structured responses in the WSDL. What matters is **a stable definition in the contract** so clients know when to fix input, stop processing, or retry.

## 6. End-to-end example: payment status lookup

Suppose a payment provider requires partners to call a `GetPaymentStatus` operation. Both sides agree on SOAP 1.1, namespace `urn:corp:payments:v1`, WSDL 1.1, and an XSD defining request/response. The following example only illustrates the pieces to align on; addresses and partner names are hypothetical.

### 6.1. Starting from the XSD

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:corp:payments:v1"
           targetNamespace="urn:corp:payments:v1"
           elementFormDefault="qualified">

  <xs:simpleType name="PaymentStatus">
    <xs:restriction base="xs:string">
      <xs:enumeration value="PROCESSING"/>
      <xs:enumeration value="SETTLED"/>
      <xs:enumeration value="REJECTED"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="GetPaymentStatusRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="paymentId" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetPaymentStatusResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="paymentId" type="xs:string"/>
        <xs:element name="status" type="tns:PaymentStatus"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

The XSD specifies exact names, namespace, field order, and data types. WSDL adds operations, messages, bindings, and the endpoint address. For production systems, extend rules for `paymentId` length, timestamps, error classification, and pagination if required by the domain.

### 6.2. SOAP request and response

Example SOAP 1.1 request over HTTP (`SOAPAction` value must match the actual WSDL contract):

```http
POST /ws/payments HTTP/1.1
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:GetPaymentStatus"
```

```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:pay="urn:corp:payments:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <pay:GetPaymentStatusRequest>
      <pay:paymentId>PMT-2026-0042</pay:paymentId>
    </pay:GetPaymentStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:pay="urn:corp:payments:v1">
  <soapenv:Body>
    <pay:GetPaymentStatusResponse>
      <pay:paymentId>PMT-2026-0042</pay:paymentId>
      <pay:status>SETTLED</pay:status>
    </pay:GetPaymentStatusResponse>
  </soapenv:Body>
</soapenv:Envelope>
```

In SOAP 1.1, the Envelope uses namespace `http://schemas.xmlsoap.org/soap/envelope/` and HTTP typically uses `Content-Type: text/xml`. SOAP 1.2 uses a different Envelope namespace (`http://www.w3.org/2003/05/soap-envelope`) and media type `application/soap+xml`; never swap the two variants arbitrarily once both sides have committed to a specific binding.

### 6.3. Mapping into Spring-WS

After generating JAXB classes from the XSD, the endpoint receives the payload and calls the business layer. The snippet below illustrates the structure; it assumes `GetPaymentStatusRequest` / `GetPaymentStatusResponse` classes have been generated and `PaymentQueryService` exists.

```java
@Endpoint
public class PaymentStatusEndpoint {
    private static final String NS = "urn:corp:payments:v1";
    private final PaymentQueryService paymentQueryService;

    public PaymentStatusEndpoint(PaymentQueryService paymentQueryService) {
        this.paymentQueryService = paymentQueryService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetPaymentStatusRequest")
    @ResponsePayload
    public GetPaymentStatusResponse getPaymentStatus(
            @RequestPayload GetPaymentStatusRequest request) {

        PaymentResult result =
                paymentQueryService.findById(request.getPaymentId());

        GetPaymentStatusResponse response =
                new GetPaymentStatusResponse();
        response.setPaymentId(result.paymentId());
        response.setStatus(result.status());
        return response;
    }
}
```

`@PayloadRoot` selects the endpoint by the full name (namespace + local name) of the root element in the SOAP Body. JAXB marshals/unmarshals between XML and Java; depending on code-generation settings, generated classes may use `JAXBElement<T>` instead of the direct mapping shown.

On the client side, `WebServiceTemplate` is commonly used with an appropriate marshaller/unmarshaller. When the WSDL requires a SOAPAction, the client must send the matching value (for example via `SoapActionCallback`). `WebServiceTemplate` alone only handles sending/receiving messages; retries, idempotency, certificates, error inspection, and security policies must still be designed.

### 6.4. SOAP Faults need an explicit contract

Example SOAP 1.1 Fault for an invalid request:

```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>paymentId is invalid</faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

In practice, `detail` can carry XSD-structured error information if specified by the contract. When using SOAP 1.1 over HTTP, SOAP Faults are typically paired with HTTP 500 per binding rules; clients should interpret errors from the SOAP Fault and contract rather than looking solely at the status code. SOAP 1.2 uses a different Fault structure, so do not mix this example across versions.

Never return Java stack traces, SQL queries, or secrets in `faultstring` or `detail`. That information belongs in controlled internal logs.

## 7. Measure performance before deciding

Comparing SOAP against another alternative is meaningful only when both implementations perform **the same business work, on equivalent data and infrastructure**.

A practical benchmarking workflow:

1. **Define SLAs and workload:** such as requests/second, maximum p95, typical and peak payload sizes, concurrent clients, and acceptable error rates.
2. **Build equivalent cases:** identical data and backend operations for SOAP/XML and JSON/gRPC; explicitly record whether schema validation, WS-Security, TLS, compression, or caching are enabled.
3. **Warm up the application:** ensure results are not skewed by JVM/JIT warmup or initial connection setup.
4. **Run multiple load levels:** from normal traffic up to saturation; record network bytes, p50/p95/p99, throughput, CPU, memory, GC, errors, and timeouts.
5. **Isolate bottlenecks:** measure marshalling, validation, security interceptors, and backend calls separately where possible; do not blame SOAP for all latency.
6. **Evaluate total cost:** include operational effort, partner compatibility, certificate rotation, contract testing, and change risk over multiple years.

Guide for interpreting results:

| Empirical observation | Implication to investigate |
| --- | --- |
| SOAP payload is larger, yet p95 is nearly identical to the alternative | Backend/network likely dominates; optimizing wire format may yield little gain. |
| CPU jumps noticeably when XML signatures are enabled | Check algorithms, configuration, volume of signed content, and instance scaling. |
| p99 degrades under high concurrency | Check thread/connection pools, queueing, GC, timeouts, and backend capacity. |
| Partner client fails even though XML "looks right" | Re-verify XSD, namespaces, SOAP version, SOAPAction, element order, and security policy. |
| Errors rise after automatic retries | Check timeouts, idempotency keys, retry conditions, and load limits. |

Do not claim one option is "faster" or "slower" without measurements on the actual target workload.

## 8. Designing Spring-WS to control cost and risk

### 8.1. Manage the contract before writing endpoints

- Treat XSD/WSDL as versioned artifacts with a clear review process.
- Separate public XML types from internal database models so database changes do not directly break the contract.
- Explicitly define required/optional fields, decimal types, timezones, contract errors, and namespaces.
- Generate JAXB classes inside a controlled build process; inspect diffs of generated code when updating XSDs.
- Test both sender and receiver requests/responses against the exact deployed XSD/WSDL version.

### 8.2. Use interceptors and validation intentionally

In Spring-WS, interceptors can handle cross-cutting concerns across endpoints such as proper logging, schema validation, or WS-Security. Choose interceptor order and behavior based on actual requirements; validation/security errors must be returned per published policy while avoiding logging sensitive data.

Schema validation ensures XML conforms to types and structure, yet does not replace authentication, authorization, or business validation. For example, a `paymentId` being a valid string in the XSD does not mean the caller is authorized to view that payment's status.

### 8.3. Separate identity authentication from business authorization

- **TLS/mTLS:** verifies the channel and/or identity at the connection level depending on configuration.
- **WS-Security:** verifies message components according to partner policy.
- **Authorization:** checks whether the calling account is allowed to access the specific payment.
- **Audit:** records business trails and correlation IDs sufficient for investigation while stripping sensitive data.

Never treat a validly signed request as automatically authorized to run every operation.

### 8.4. Design retries and idempotency

SOAP does not inherently guarantee exactly-once delivery. For state-changing operations like `SubmitPayment`, if the client times out after the server already recorded the transaction, blind retries can cause duplicate processing.

The common solution is a unique request identifier, recording processed requests, returning consistent results upon receiving the same ID again, and distinguishing retryable errors from business errors that must not be retried. This mechanism belongs to business and infrastructure design; it does not appear automatically from using WSDL or Spring-WS.

### 8.5. Test compatibility with real messages

At minimum, include:

- Valid and invalid request/response suites per XSD, including missing elements, wrong namespaces, and unsupported enum values.
- Tests for SOAP 1.1 or 1.2 matching binding, `SOAPAction`, and HTTP content types.
- Tests for SOAP Faults, timeouts, downstream failures, and client retry scenarios.
- Tests for expired/untrusted certificates, skewed timestamps, bad signatures, or replay attempts when WS-Security is enabled.
- Tests using actual partner tools or clients; a readable WSDL alone is not enough to prove end-to-end operation.
- Performance tests with security/validation matching the target production environment.

## 9. Practical decision framework

Suggested diagram:

```mermaid
flowchart TD
    A[Start selecting integration protocol] --> B{Partner mandates WSDL/SOAP?}
    B -->|Yes| C[Choose SOAP; confirm profile and security]
    B -->|No| D{Need WS-Security or existing XML contract?}
    D -->|Yes| E[Evaluate SOAP and compatibility]
    D -->|No| F{Does workload have special needs?}
    F -->|Fast, compact RPC| G[Consider gRPC]
    F -->|Event/asynchronous| H[Consider message broker]
    F -->|Standard HTTP API| I[Consider REST/JSON]
    E --> J[Benchmark and assess total cost of ownership]
    C --> J
    G --> J
    H --> J
    I --> J
```

Before finalizing the architecture, answer:

| Question | Impact on decision |
| --- | --- |
| **Are there partner contract constraints?** | Mandatory WSDL/SOAP typically dictates the choice at the integration boundary. |
| **What data and business flows must be guaranteed?** | XSD, versioning, authorization, Faults, idempotency, and SLAs must be defined. |
| **Are security requirements transport-level or message-level?** | WS-Security adds value for concrete policies, yet carries higher integration cost. |
| **Do client and server share the same technical profile?** | SOAP version, encoding, WS-* policies, and certificates determine interoperability. |
| **What are the target payload sizes, rate, and latency?** | Real metrics reveal whether XML/security will be a bottleneck. |
| **Who maintains the contract and long-term operations?** | Teams need processes for XSD/WSDL changes, certificate rotation, and error monitoring. |

### Three sample scenarios

**Scenario A – Connecting to a partner's payment system.** The partner supplies a fixed WSDL, SOAP 1.1, requires signing messages with X.509 certificates, and provides an interoperability test suite. **Choose Spring-WS/SOAP** at the integration layer, design XSD/WSDL per contract, configure WS-Security, and cross-test with the partner. Other internal APIs can still use more suitable communication styles.

**Scenario B – Product catalog API for a mobile app.** Clients need to read, filter, and update catalog items, with no WSDL or WS-Security, small payloads, and frequent changes. **HTTP API/JSON is usually more sensible** due to ease of consumption and lower tooling cost.

**Scenario C – Multi-service communication inside a data center.** Services make high-frequency RPC calls needing compact payloads and stable latency; no SOAP partner exists. **Benchmark gRPC/Protobuf and alternatives** for the specific workload, weighing debugging, streaming, client support, and operational overhead as well.

## 10. Common mistakes and self-check

| Easy-to-miss misconception | Accurate understanding |
| --- | --- |
| "SOAP is more secure because it uses XML." | XML is not inherently secure. You still need TLS, authentication, authorization, and WS-Security matched to the threat model. |
| "SOAP is slower than JSON in every case." | Messages and parsing add overhead, yet end-to-end latency depends on workload; measure it. |
| "Having a WSDL makes languages automatically compatible." | You must verify SOAP bindings, WS-I/profiles if applicable, namespaces, data types, and security policies. |
| "Using SOAP Faults is enough for error management." | You still must standardize business errors, retries, idempotency, monitoring, and correlation IDs. |
| "Choosing Spring-WS provides every WS-* feature." | Each extension requires checking stack support, configuring specifically, and testing with partners. |
| "Adding an optional field never breaks legacy clients." | Legacy clients/schemas may reject undeclared elements; testing and a versioning strategy are required. |
| "With digital signatures, access control checks are unnecessary." | Signatures prove message properties per signing policy; business authorization is a separate step. |

## 11. Conclusion

**SOAP fits best when integration contracts, interoperability, and message-level security requirements are explicit constraints.** With Spring-WS, a contract-first strategy helps teams treat XSD/WSDL as a stable interface, map JAXB into endpoints, standardize SOAP Faults, and place validation/security interceptors at the right points.

In return comes the effort of managing contracts, namespaces, client codegen, certificates, cross-system testing, and XML processing resources. A sound architectural decision weighs **partner constraints + real SLAs + total maintenance cost**, verified through benchmarks and compatibility tests. SOAP is a strong tool when those capabilities are genuinely needed; for simpler APIs or specialized workloads, another option may be more optimal.
