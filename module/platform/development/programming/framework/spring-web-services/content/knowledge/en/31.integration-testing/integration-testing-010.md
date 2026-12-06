# Testing Old and New Contracts Using a Saved Message Corpus

## 1. Why Do We Need a Saved Corpus of SOAP Messages?

A contract-first SOAP service is often used by many partners over a long period. Clients may have been generated from older WSDLs and run on Java, .NET, or various ESBs. When the server changes an XSD, WSDL, namespace, `SOAPAction`, header, or Fault detail, existing clients can suddenly become incompatible even when the server application still builds cleanly.

A **message corpus** is a curated collection of requests, responses, SOAP Faults, and metadata archived as sample fixtures. When changing a contract or implementation, the team replays the corpus to check legacy behavior and evaluate compatibility between producers/consumers across versions.

The **SPRING_WEB_SERVICES** module covers contract-first SOAP development, XSD/WSDL design, JAXB/OXM, endpoints and SOAP clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. This lesson belongs to the **Integration Testing** chapter and walks through building and operating a message corpus to test old and new contracts.

### Learning Objectives

After this lesson, you will be able to distinguish schema/contract/regression/compatibility tests; construct a fixture manifest; compare XML by QName and semantics; test SOAP 1.1/1.2, `SOAPAction`, headers, Faults, WS-Security, and MTOM; build an old/new matrix; protect fixtures from PII/credentials; run the corpus in Spring-WS and CI; and manage reviewed golden baselines.

## 2. How Does a Corpus Differ from a Folder of Sample XMLs?

An XML folder becomes a useful corpus only when every fixture carries **testing intent and expected behavior**. Each message must identify its contract version, WSDL/XSD, direction (request/response/Fault), SOAP version, operation, root QName, headers, security, attachments, expected outcome, and data origin.

Reference structure:

~~~text
soap-message-corpus/
  manifest.yml
  contracts/
    shipment-v1/shipment.wsdl
    shipment-v1/shipment-types.xsd
    shipment-v2/shipment.wsdl
    shipment-v2/shipment-types.xsd
  messages/
    v1/create-request.xml
    v1/create-response.xml
    v2/create-request.xml
    faults/invalid-request.xml
    faults/access-denied.xml
    mtom/upload-request.mime
~~~

This is a suggested layout. Fixtures must be versioned alongside the manifest/schema identity; never infer version solely from file names.

## 3. Types of Tests to Distinguish

| Test Type | Question | Example |
| --- | --- | --- |
| Schema validation | Does XML conform to the XSD? | Required element, type, cardinality |
| Contract test | Does the message match the WSDL binding? | QName, `SOAPAction`, Fault |
| Regression test | Was previously accepted behavior broken? | Legacy JAXB mapping still works |
| Backward compatibility | Does the new producer understand old consumer messages? | v1 client calling v2 server |
| Forward compatibility | Does the new consumer read old producer messages? | v2 client reading v1 response |
| Interoperability | Do different stacks exchange cleanly? | Java with .NET |
| End-to-end | Does the entire pipeline work? | TLS, WSS4J, endpoint, database |

XML that is valid against the XSD can still violate the SOAP binding. Passing mock tests does not prove mTLS, proxies, MIME wire formats, or real interoperability.

## 4. Golden Messages Are Intentional Baselines

A **golden fixture** is a message reviewed and accepted as a baseline. Example v1 request:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:sh="urn:example:shipment:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <sh:CreateShipmentRequest>
      <sh:requestId>REQ-TEST-1001</sh:requestId>
      <sh:accountId>ACCT-TEST-A</sh:accountId>
      <sh:orderReference>ORDER-TEST-55</sh:orderReference>
      <sh:destinationCode>HCM-01</sh:destinationCode>
    </sh:CreateShipmentRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

This is a synthetic fixture; validate it against the real WSDL/XSD before accepting. Golden baselines are not immutable forever. They can change when a new contract is approved or an old fixture was wrong; every baseline update needs a rationale, semantic diff, compatibility evidence, and review. Never update expected snapshots just to make CI green.

## 5. Manifest Describing Fixtures

~~~yaml
corpusVersion: 1
suite: shipment-soap-contract
fixtures:
  - id: v1-create-valid
    file: messages/v1/create-request.xml
    direction: request
    contract: shipment-v1
    soapVersion: "1.1"
    operation: CreateShipment
    payloadQName: "{urn:example:shipment:v1}CreateShipmentRequest"
    expected:
      outcome: accepted
      responseFixture: v1-create-response
    sensitivity: synthetic
    tags: [backward-compatibility, create]
  - id: v1-invalid-account
    file: messages/v1/invalid-account.xml
    direction: request
    contract: shipment-v1
    soapVersion: "1.1"
    operation: CreateShipment
    expected:
      outcome: soap-fault
      faultCode: CLIENT
~~~

This is a project-defined manifest schema, not a Spring-WS standard. Validate the manifest, ID uniqueness, fixture existence, and that paths stay inside the corpus root. Minimum metadata includes fixture ID, file, direction, contract, SOAP version, operation, QName, expected outcome, sensitivity/origin, schema digest, and tags.

## 6. QNames and Namespaces Are Part of the Contract

An XML prefix is not an element's identity. Two payloads with different prefixes but the same namespace URI/local name have the same expanded QName. Conversely, keeping the prefix while changing the namespace URI from v1 to v2 yields a different QName, which can cause a Spring-WS endpoint routed by `@PayloadRoot` to stop matching.

Verify namespace URI, local name, element qualification, XSD sequence/order, cardinality, `xsi:nil`, absent/empty distinction, and SOAP Envelope/Fault namespaces. Do not depend on prefixes unless specifically testing a workaround for a particular consumer.

Example:

~~~xml
<a:CreateShipmentRequest xmlns:a="urn:example:shipment:v1">
  <a:requestId>REQ-1</a:requestId>
</a:CreateShipmentRequest>
~~~

~~~xml
<shipment:CreateShipmentRequest
    xmlns:shipment="urn:example:shipment:v1">
  <shipment:requestId>REQ-1</shipment:requestId>
</shipment:CreateShipmentRequest>
~~~

Both fragments share the same root QName because the namespace URI and local name match.

## 7. XSD/WSDL Evolution and Breaking Changes

| Change | Risk |
| --- | --- |
| Add optional response element | Usually compatible, though old clients must be tested |
| Add required request element | Old clients omit it, breaking |
| Change namespace | QName changes, usually breaking |
| Change type `string` to `integer` | Binding/serialization changes |
| Narrow enum | Clients sending old values may be rejected |
| Widen enum | Strict consumers may reject new values |
| `minOccurs` 0 to 1 | Field becomes required |
| Change `nillable`/absent semantics | JAXB mapping changes |
| Change element order | XSD `sequence` may reject old messages |
| Remove Fault detail | Client error mapping may break |
| Change `SOAPAction`/binding | Routing may fail |

There is no rule that "adding a field is always compatible." Code generators, XSD validators, and deserializers handle unknown fields differently. Compatibility must be tested against actual consumer implementations and published policies.

## 8. Backward Compatibility: Old Client with New Server

Backward compatibility typically means the new producer/server still understands messages from old consumers/clients and returns responses that old clients can process.

| Message/Client | Old Server | New Server |
| --- | --- | --- |
| Request v1 | Baseline | Backward compatibility |
| Request v2 | Not necessarily supported | Native v2 |
| Invalid request v1 | Rejected per contract | Still rejected accordingly |
| WS-Security v1 | Policy v1 | Must not silently weaken policy |

Test QName routing, SOAP version, WSS4J actions, JAXB mapping, business commands, and response/Fault shape. Verify new server responses using the old consumer model: a server might accept a v1 request yet serialize a new response that breaks old clients.

## 9. Forward Compatibility: New Client with Old Server

Forward compatibility typically describes a new consumer/client handling messages from an old producer/server, useful during rolling deployments.

| Response/Message | Old Consumer | New Consumer |
| --- | --- | --- |
| Response v1 | Baseline | Forward compatibility |
| Response v2 | May not be supported | Native v2 |
| Fault v1 | Baseline | New client maps legacy errors |
| Missing optional field | Per contract | Must handle explicitly |

A v2 client can read a v1 response missing a new field if semantics allow. Do not invent business-critical defaults unless defined by the contract. The compatibility window must state supported versions, deprecation deadlines, endpoint routing, and retirement dates.

## 10. Old/New Producer-Consumer Matrix

| Producer | Consumer | Purpose |
| --- | --- | --- |
| Old | Old | Historical baseline |
| New | Old | Backward compatibility |
| Old | New | Forward compatibility |
| New | New | Native contract |
| New | Unsupported old client | Controlled rejection |

Test reports must specify who sends and who receives the message. For requests, the consumer generates the request and the provider receives it; for responses, the provider emits and the consumer receives. Recording only "old/new passed" without stating direction causes confusion.

## 11. SOAP 1.1, SOAP 1.2, and Fault Fixtures

Envelope namespaces differ:

- SOAP 1.1: `http://schemas.xmlsoap.org/soap/envelope/`
- SOAP 1.2: `http://www.w3.org/2003/05/soap-envelope`

Beyond namespaces, content types, action parameters, bindings, and Fault structures also differ. SOAP 1.1 Faults have `faultcode`/`faultstring`/`detail`; SOAP 1.2 Faults have `Code`/`Reason`/`Detail` in their own namespace structure.

The corpus needs fixtures for Sender/Client, Receiver/Server, authentication/authorization, business validation, transient dependency failures, and sanitized internal errors. Test protocol, Fault QName/code, public reason, detail element QName/fields, HTTP status/content type, and client exception mapping. Never expose stack traces, SQL, secrets, file paths, or tenant data. Never collapse all errors into one generic Fault fixture.

## 12. WS-Addressing and Custom Headers

If the contract uses WS-Addressing, verify `Action`, `To`, `MessageID`, `RelatesTo`, and addressing Faults. `MessageID` may change per attempt, so semantic comparison should normalize it or use a fixed fixture value.

For custom headers, check QName, namespace version, `mustUnderstand`, signed coverage, unknown-header behavior, and mapping. Client-sent `Role`/`TenantId` headers do not grant authority or prove identity on their own. When headers are signed, test certificate trust and which message parts are actually signed.

## 13. WS-Security Fixtures Should Not Be Replayed Indefinitely

WS-Security involves `UsernameToken`, `Timestamp`, XML Signature, and Encryption. Raw production envelopes are unsuitable as golden tests because timestamps expire, nonces are rejected by replay caches, signatures depend on exact signed bytes, certificates expire, and secrets must never be stored in repositories.

Separate **business payload fixtures** from runtime security headers. Each test generates fresh `UsernameToken`, nonce, timestamp, and signature using test-only credentials and sends via WSS4J. When testing signature verification, preserve the signed fixture intact; if content changes, re-sign with test keys.

A security replay cache prevents replaying messages/tokens; it does not replace business idempotency or a contract corpus.

## 14. Semantic XML Comparison

Raw string comparison easily fails due to prefixes, indentation, line endings, attribute ordering, or XML declarations. Use a hardened XML parser, QName/XPath assertions, XSD validation, or semantic projections.

Do not blindly normalize all whitespace: text nodes, mixed content, and `xml:space="preserve"` can be meaningful. XML canonicalization has its own rules and is not equivalent to business normalization.

Compare by layer:

1. Envelope: SOAP version, Header, Body, Fault.
2. Contract: QName, cardinality, XSD types.
3. Business payload: fields and domain semantics.
4. Security: tokens, signatures, timestamps, trust policy.
5. Transport: content type, action, status, MIME attachments.

Do not use a single comparator across all five layers.

## 15. XSD Validation and JAXB-Generated Models

Validate fixtures against the exact schema version and import/include closure. Check the entrypoint, resolver/catalog, and namespaces; prevent parsers from fetching arbitrary external schemas.

JAXB models must be generated from the exact XSD version. Regenerating code does not by itself prove compatibility. The corpus should include fixtures for absent elements, `xsi:nil`, empty elements, optional/required fields, unknown enums, repeated elements/order, date/time, and `choice`/substitution groups where applicable.

JAXB providers may represent absent and nil differently. Test object mapping, not only XML validation.

## 16. SOAPAction and HTTP Transport

WSDL bindings may define `SOAPAction` (SOAP 1.1) or the `action` parameter in `Content-Type` (SOAP 1.2). Wire-level tests must verify HTTP method/path, `Content-Type`/charset, `SOAPAction`, envelope version, HTTP status for success/Faults, redirects/proxies, compression/chunking if used, and TLS hostname/SAN/mTLS.

Mock payloads do not verify HTTP headers. Use an HTTP server fixture, transport recorder, or partner sandbox.

## 17. MTOM and MIME Attachments

A SOAP body containing `xop:Include` is insufficient without its MIME parts. An MTOM corpus must retain `multipart/related` content type/boundary, SOAP part, `Content-ID`, XOP `href`, attachment content type/length, binary bytes/checksum, and MTOM policy.

Boundaries may vary per serialization; semantic comparison should match MIME parts by `Content-ID` and check bytes/checksums rather than comparing raw multipart strings. Use synthetic attachments, bound part count/size/memory, and optionally separate a smoke suite from an extended attachment suite.

## 18. Sanitizing Data Before Archiving in the Corpus

Production captures can contain PII, account/order IDs, `Authorization`, `UsernameToken`, SAML assertions, certificate metadata, correlation IDs, hostnames, IPs, and attachment documents. Never commit raw production SOAP messages merely because regression tests are needed.

Data-minimize, use synthetic values, review redaction, and confirm usage rights. Replacing strings arbitrarily can break signatures, XSD patterns, checksums, or cross-field relationships. Separate structural fixtures without credentials; re-sign sanitized business fixtures with test keys; store restricted forensic captures outside the source corpus with separate access/retention controls.

Never store test secrets inside fixtures; use a separate test keystore/provider.

## 19. Security Metadata and Baseline Versioning

The manifest can record `sensitivity`, `source`, applied redactions, `usesTestCertificate`, `containsRuntimeSignature`, and review date. These are project-defined metadata; never mark a fixture sanitized by guesswork.

Version WSDL/XSD/policy dependencies, fixtures/manifest, runner/comparator, and expected outcomes together. You can store SHA-256 digests to identify artifact bytes; a digest does not prove the contract was approved.

Every baseline update should state fixture ID, contract version, changed behavior, old/new matrix, sanitizer changes, and reviewer. Never automatically overwrite golden snapshots with actual output in CI.

## 20. Multiple Contract Versions and Anti-Corruption Mapping

If v1/v2 coexist, keep JAXB DTOs per version:

~~~text
SOAP v1 DTO -> V1 mapper -> Application command
SOAP v2 DTO -> V2 mapper -> Application command
Application result -> V1 response mapper -> v1 response
Application result -> V2 response mapper -> v2 response
~~~

v1/v2 fixtures can represent the same business intent. Test mappers so semantics are not lost. Never let new generated DTOs leak into domain services and accidentally alter legacy logic.

## 21. Corpus Runner

The runner should load the manifest, validate metadata/digests, resolve paths inside the corpus root, parse XML safely, validate XSD, send messages to an in-memory context or HTTP integration endpoint, verify responses/Faults, compare semantic output, and produce fixture-level reports.

~~~java
public interface SoapCorpusCase {
    String id();
    String contractVersion();
    Path requestFixture();
    ExpectedOutcome expected();
}
~~~

This is a project-defined abstraction, not a Spring-WS API. Paths must resolve within the corpus root with directory-traversal protection. The runner must fail if the manifest is missing, XML fails to parse, or a schema is missing; never swallow exceptions and report pass.

## 22. MockWebServiceServer for Testing SOAP Clients

Spring-WS provides `MockWebServiceServer` to verify requests built by `WebServiceTemplate` and return response fixtures:

~~~java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.test.client.MockWebServiceServer;

MockWebServiceServer server =
        MockWebServiceServer.createServer(webServiceTemplate);

server.expect(payload(new ClassPathResource(
        "corpus/v1/get-status-request-payload.xml")))
    .andRespond(withPayload(new ClassPathResource(
        "corpus/v1/get-status-response-payload.xml")));

GetShipmentStatusResponse response =
        client.getStatus("SHP-TEST-1");

server.verify();
~~~

This is an illustrative API pattern; templates/clients/JAXB classes must be configured in tests. The `payload` matcher inspects the payload; if full Envelope, headers, `SOAPAction`, MTOM, or WS-Security checks are needed, add custom matchers/transport tests. `MockWebServiceServer` does not prove TCP resets, TLS, proxies, or cross-runtime interoperability.

## 23. MockWebServiceClient for Testing SOAP Servers

Spring-WS provides `MockWebServiceClient` to send payloads into the application context:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.test.server.MockWebServiceClient;

MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);

client.sendRequest(withPayload(new ClassPathResource(
        "corpus/v1/create-request.xml")))
    .andExpect(noFault())
    .andExpect(payload(new ClassPathResource(
        "corpus/v1/create-response.xml")));
~~~

The context must contain the real `MessageDispatcher`, endpoints, interceptors, marshaller, and exception resolvers. When testing WS-Security, ensure requests pass through `Wss4jSecurityInterceptor`; payload-only tests omitting Envelope/Headers do not prove the security chain.

Include both positive and negative fixtures: missing required fields, unknown namespaces, unsupported `mustUnderstand` headers, oversized XML, invalid/expired tokens, and unauthorized resources.

## 24. Security Negative Corpus and Parser Hardening

Archive negative fixtures for malformed XML, DTD/external entities, XInclude, deep nesting, huge text nodes, duplicate IDs, signature wrapping, invalid timestamps/replays, malformed MIME boundaries, and oversized attachments.

Run inside a sandbox with resource limits, a network-deny harness, and expected rejections. For XXE/SSRF, use mock resolvers/blocked networking to confirm the parser never contacts external hosts. Never replay exploit payloads against production.

## 25. Multi-Tier CI Pipeline

~~~mermaid
flowchart TD
    A[Pull request] --> B[Manifest and fixture integrity]
    B --> C[Compile WSDL and XSD versions]
    C --> D[Schema and XML security checks]
    D --> E[Fast corpus tests]
    E --> F[Old consumer with new provider]
    F --> G[New consumer with old provider]
    G --> H[SOAP Fault and header tests]
    H --> I[HTTP TLS and MTOM integration]
    I --> J[Partner sandbox tests]
    J --> K[Compatibility report]
~~~

Suggested tiering: fast PR checks run manifest/schema/in-memory corpus; nightly/merge runs the old/new matrix, DB, security, and transport; release candidates run TLS/mTLS, attachments, cross-runtime, and partner sandbox tests. If fixtures are skipped, reports must state IDs/reasons/follow-up pipelines. Never report full-suite pass when part of the suite was skipped silently.

## 26. Reporting Incompatibilities and Reviewing Golden Updates

Example report:

~~~text
Fixture: v1-create-valid
Producer under test: server-v2
Consumer model: client-v1
Result: FAIL
Layer: SOAP payload QName
Expected: {urn:example:shipment:v1}CreateShipmentResponse
Actual:   {urn:example:shipment:v2}CreateShipmentResponse
Impact: old client cannot route/unmarshal response
Classification: BREAKING
Evidence: corpus report + WSDL/XSD digest
~~~

Classification can be `COMPATIBLE`, `CONDITIONALLY_COMPATIBLE`, `BREAKING`, or `UNVERIFIED`. Never turn a breaking change into compatible simply by editing expected snapshots.

Fixture update process: add/edit with description; validate XML/manifest/schema; review sanitizer; inspect semantic diff; run old/new matrix; contract owner review; update baseline only when behavior is approved; retain fixture versions still under support.

## 27. Anti-Patterns

- Raw XML string comparison: prefixes/indentation cause false failures. Compare QName/semantics.
- XSD validation alone: misses bindings, Faults, security, and business mappings. Add layered tests.
- Archiving only happy paths: lacks Fault/edge/security fixtures. Archive negative cases.
- Committing production captures: leaks PII/tokens. Sanitize and review.
- Replaying signed envelopes forever: timestamps/nonces expire. Generate fresh headers.
- Auto-updating golden files: hides breaking changes. Require semantic diff/approval.
- Testing only new/new: misses legacy clients. Run the old/new matrix.
- Fixtures missing schema version: unclear which XSD validates them. Attach artifact identity.
- Separating MTOM XML from binaries: loses MIME/CID. Keep multipart fixtures.
- Swallowing runner errors: false-green CI. Missing fixtures/schemas must fail.
- Assuming adding fields is always non-breaking: strict clients/enums/sequences can fail. Test consumers.
- Logging raw XML: leaks data. Report redacted XPath/metadata.

## 28. Recommended Implementation Workflow

1. Inventory contract versions, endpoints/bindings, and consumer owners.
2. Collect synthetic/sandbox messages; obtain approval before retaining captures.
3. Sanitize PII, tokens, security material, hostnames, and attachments.
4. Create a manifest recording fixture ID, direction, operation, contract, and SOAP version.
5. Version WSDL/XSD together with imports/includes and digests.
6. Validate fixtures against the exact schema version.
7. Separate semantic comparison from security/transport validation.
8. Create negative fixtures for Faults/headers/invalid fields/security.
9. Build the old/new matrix per the compatibility promise.
10. Use `MockWebServiceServer`/`MockWebServiceClient` for in-memory tests.
11. Add HTTP/TLS/MTOM integration where wire-level evidence is needed.
12. Use test credentials and runtime-generated WS-Security headers.
13. Run fast/nightly/release-candidate suites in CI.
14. Report fixture-level outcomes without logging raw SOAP.
15. Review golden updates and deprecate fixtures along the contract lifecycle.

## 29. Hands-On Exercises

1. **Create v1 corpus:** create WSDL/XSD for `GetShipmentStatus`/`CreateShipment`; store request, response, Fault, and manifest.
2. **Switch to v2 namespace:** run v1 requests against v2 server; determine routing/rejection and compatibility strategy.
3. **Optional response element:** add optional `estimatedDeliveryAt` and test v1 consumers; then add a required field to observe a breaking change.
4. **Absent/nil/empty:** create three fixtures and verify XSD/JAXB mapping.
5. **SOAP Fault 1.1/1.2:** verify code/reason/detail and exception mapping.
6. **Semantic comparator:** changing prefix/indentation must pass; changing namespace URI must fail.
7. **WS-Security:** generate fresh timestamp/nonce/signature using test keys and test replay.
8. **MTOM:** verify `Content-ID`, XOP, checksums, boundary normalization, and size limits.
9. **Old/new matrix:** report both consumer/provider directions.
10. **CI baseline review:** introduce a QName regression, then review the update with compatibility evidence.

## 30. Pre-Release Checklist

- [ ] Corpus has a manifest and stable fixture IDs.
- [ ] Fixtures record direction, operation, contract version, and SOAP version.
- [ ] WSDL/XSD dependency closure is versioned.
- [ ] Requests/responses/Faults validate against the right schema version.
- [ ] QNames are verified by namespace URI/local name.
- [ ] SOAP 1.1/1.2, content types, and actions are tested separately.
- [ ] Optional/required/nillable/absent/empty/enum/cardinality cases have fixtures.
- [ ] Fault detail QNames/codes are versioned.
- [ ] WS-Addressing/custom headers/`mustUnderstand` have tests.
- [ ] WS-Security uses test credentials and runtime timestamps/nonces/signatures.
- [ ] No raw production envelopes or secrets/tokens committed.
- [ ] Production-derived fixtures are sanitized and reviewed.
- [ ] MTOM preserves MIME parts, `Content-ID`, and binary checksums.
- [ ] XML comparison runs across semantic layers.
- [ ] Volatile fields are intentionally normalized.
- [ ] Old consumer + new producer is tested.
- [ ] New consumer + old producer is tested per compatibility promise.
- [ ] Both new/new baseline and negative cases run.
- [ ] Mock tests are not treated as substitutes for HTTP/TLS interoperability.
- [ ] Missing fixtures/schemas fail tests rather than silently skipping.
- [ ] Golden updates include semantic diffs, review, and evidence.
- [ ] CI reports fixture-level failures/skips.
- [ ] Logs contain no PII/credentials/raw sensitive SOAP.
- [ ] Retention/deprecation policy exists.

## 31. References

- [Spring Web Services — Reference](https://docs.spring.io/spring-ws/reference/): contract-first, WSDL/XSD, endpoints, interceptors, and clients.
- [Spring Web Services — Testing](https://docs.spring.io/spring-ws/reference/testing.html): `MockWebServiceServer`, `MockWebServiceClient`, and testing support.
- [WebServiceTemplate Javadoc](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/client/core/WebServiceTemplate.html): marshal/send/receive and fault handling.
- [W3C — XML Schema 1.1](https://www.w3.org/TR/xmlschema11-1/): elements/types/cardinality, nil, and validation.
- [W3C — Namespaces in XML](https://www.w3.org/TR/xml-names/): namespace URI, prefix, and expanded QName.
- [W3C — SOAP 1.2](https://www.w3.org/TR/soap12-part1/): Envelope, processing model, and Fault.
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/): Envelope, binding, and Fault.
- [W3C — XML Canonicalization](https://www.w3.org/TR/xml-c14n11/): canonical XML.
- [W3C — SOAP MTOM](https://www.w3.org/TR/soap12-mtom/): MTOM/XOP.
- [OASIS — WS-Security 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html): SOAP tokens, signatures, and encryption.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): redaction and log protection.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle/access control.
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics.

Examples use Spring-WS illustratively. Cross-check against your actual Spring-WS, JAXB provider, WSS4J, SOAP stack, and WSDL/XSD. The manifest, runner, and comparator are project-built components, not automatic features of Spring-WS.

## 32. Summary

**A message corpus turns approved SOAP interactions into a repeatable safety net of regression and compatibility tests.** A useful fixture must specify contract version, operation/QName, SOAP version, expected outcome, and sanitization level.

When releasing a new contract, test both directions per your compatibility promise: **old consumer with new producer** to evaluate backward compatibility, and **new consumer with old producer** to evaluate forward compatibility. XSD/WSDL are the foundation, yet you must also verify bindings/actions, namespaces, headers, Faults, JAXB semantics, WS-Security, MTOM, and transport.

In **SPRING_WEB_SERVICES**, pair `MockWebServiceServer`/`MockWebServiceClient` for in-memory tests with HTTP/TLS/partner integration where needed. Compare by QName and business semantics, protect the corpus from PII/credentials, review every golden baseline update, and report fixture pass/fail/skip clearly. When the corpus is versioned and executed in CI, every WSDL/XSD change carries compatibility evidence before reaching partner systems.
