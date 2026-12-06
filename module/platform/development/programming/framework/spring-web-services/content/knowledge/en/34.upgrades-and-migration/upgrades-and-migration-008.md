# Verifying Support Capabilities of the Active Message Factory and Transport

In a SOAP integration system, upgrading Spring Web Services (Spring-WS), Spring Framework, the JDK, or the HTTP library can alter how SOAP messages are constructed and sent/received, even when XSD and WSDL remain unchanged. Before switching versions, you must prove that the active **message factory** and **transport** still handle the protocols, message formats, security, and operational characteristics used by partner systems.

This lesson belongs to the **Upgrades and Migration** chapter of **SPRING_WEB_SERVICES**. Its scope covers *contract-first* SOAP services built with Spring-WS: XSD/WSDL definitions, JAXB mapping, endpoint and SOAP client implementation, SOAP Fault handling, interceptors, XML security, WS-Security, certificates, and compatibility testing in enterprise integrations.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the responsibilities of `WebServiceMessageFactory`, `WebServiceMessageSender`, and server-side SOAP reception.
2. Inventory the capabilities your application actually uses rather than merely checking whether libraries instantiate.
3. Verify creation/parsing of SOAP 1.1, SOAP 1.2, SOAP Faults, attachments, and large XML payloads.
4. Test HTTP or JMS transport along with authentication, proxies, TLS, timeouts, and required headers.
5. Design a regression suite and clear acceptance criteria to decide between upgrading or rolling back.

## 2. Understanding the Layers to Verify

A SOAP call typically traverses these layers:

```mermaid
flowchart LR
    A["XSD / WSDL<br/>Service contract"] --> B["JAXB / XML payload"]
    B --> C["WebServiceMessageFactory<br/>SOAP Envelope, Header, Body, MIME"]
    C --> D["Transport<br/>HTTP(S) / JMS / other mechanism"]
    D --> E["Partner system"]
```

- **XSD/WSDL contract** describes XML structure, operations, bindings, SOAP action, and published addresses/ports. A valid contract does not guarantee the runtime sends properly formatted messages.
- **JAXB (marshaller/unmarshaller)** converts between Java objects and XML payloads. Namespace mapping issues, `javax.xml.bind`/`jakarta.xml.bind` mismatches, or MTOM settings can surface before the message hits the network.
- **`WebServiceMessageFactory`** constructs outbound messages and parses inbound messages. For SOAP, the common class is `SaajSoapMessageFactory`. The factory must match the SOAP version and MIME format the application uses.
- **`WebServiceMessageSender`** is the *client-side* component opening connections and sending messages to the target URI. HTTP senders and JMS senders differ in timeouts, authentication, pooling, transactions, and error handling.
- **Server side** typically receives HTTP via a servlet container and `MessageDispatcherServlet` or another configured transport. The server needs a message factory compatible with incoming requests and registered endpoints/interceptors.
- **Security layers** can sit at transport level (HTTPS, mutual TLS, HTTP authentication) or inside the SOAP header (WS-Security). One layer working does not prove the other layer works.

**Key point:** both client and server applications can use a message factory, whereas `WebServiceMessageSender` is solely a sender-side concept; do not confuse swapping the HTTP client library with changing the SOAP-receiving servlet. Supporting a *protocol* is also different from being compatible with a *specific partner*.

## 3. Gathering a Pre-Upgrade Baseline

Record the running configuration (*baseline*) and planned configuration (*candidate*) from the application itself, deployment infrastructure, and an authorized set of requests/responses. At minimum capture:

| Group | What to Record | Why It Matters |
|---|---|---|
| Runtime | JDK, Spring Framework, Spring-WS, SAAJ implementation version, JAXB runtime, and HTTP/JMS libraries | Detects API, classpath, provider, and version compatibility changes |
| Message factory | Factory type, SOAP 1.1 or SOAP 1.2, attachment/MTOM config, message size limits | Verifies ability to create/parse MIME, SOAP Envelope, and body |
| Contract | XSD, WSDL, `soap:binding`/`soap12:binding`, operations, SOAP action, endpoint URL | Cross-checks exact conditions expected by partners |
| Client transport | URI scheme, sender implementation, connection/read timeouts, pool, redirects, proxy | Prevents bugs that only appear over real networks |
| Server transport | Servlet mappings, HTTP(S) connector, reverse proxy, payload limits, transfer encoding | Verifies requests reach endpoints and parse as SOAP |
| Security | TLS version, truststore/keystore, mTLS, HTTP authentication, WS-Security policy | Separates handshake, authentication, and SOAP signature failures |
| Operations | Load level, response times, retries, idempotency, XML size, attachments, logs/traces | Catches regressions that degrade operations even when logic appears right |

Focus on **features actually in use**. For example, if a client sends files via MTOM over HTTPS with WS-Security UsernameToken, passing a plain XML SOAP test over HTTP is insufficient proof to upgrade.

Also determine which dependencies are declared by the application itself vs. managed by Spring Boot or the deployment platform. When upgrading to a Jakarta generation, audit related packages such as `javax.xml.soap`/`jakarta.xml.soap` and `javax.xml.bind`/`jakarta.xml.bind`. Package names, runtime modules, and providers must align with the target version; never mix old-generation APIs with new-generation implementations.

## 4. Building a Behavioral Compatibility Matrix

Do not mark "supported" just because a class exists on the classpath. Every requirement must have verification steps and evidence:

| Capability | Verification Question | Passing Evidence |
|---|---|---|
| SOAP 1.1 | Does the factory create and parse SOAP 1.1 Envelopes; does HTTP use `text/xml` and `SOAPAction` per contract? | Live requests/responses with right namespace, `Content-Type`, action |
| SOAP 1.2 | Do factory and receiver understand 1.2 envelopes; does HTTP use `application/soap+xml`? | Successful calls matching WSDL binding and media type |
| SOAP Fault | Are fault codes, reason/detail, and HTTP status handled properly by clients? | Predictable error cases decoded into SOAP Faults |
| JAXB / XSD | Does XML after marshal/unmarshal keep exact QNames, namespaces, order, and data types? | XSD match and payload tests through endpoint/client |
| Attachment / MTOM | Are MIME multipart, `xop:Include`, `Content-ID`, and binary data intact? | File send/receive with hash and size verification |
| HTTP(S) | Do DNS, proxy, TLS, auth, timeouts, pooling, and keep-alive work? | Real network tests through a production-equivalent deployment path |
| JMS (if used) | Are destination, reply-to, correlation ID, timeout, and transactions compatible? | Exchanges via a real broker with timing and correlation checks |
| WS-Security | Are headers, timestamps, signatures, encryption, and certs/trust verified? | Both valid and rejected messages behave as expected |
| Load & transient faults | How does the system behave on timeouts, connection resets, 503s, or high volume? | Outcomes adhere to retry policies, alerting, and resource caps |

For each row, mark `PASS`, `FAIL`, or `NOT_APPLICABLE` and record version, environment, timestamp, request ID, test type, and evidence. `NOT_APPLICABLE` is valid only when the feature is genuinely unused.

## 5. Checking the Message Factory

### 5.1. SOAP Version Must Match the Binding

SOAP 1.1 and SOAP 1.2 look similar yet are not arbitrarily interchangeable:

| Attribute | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common HTTP `Content-Type` | `text/xml; charset=utf-8` | `application/soap+xml; charset=utf-8` |
| HTTP action representation | `SOAPAction` header per binding/partner | `action` parameter on `application/soap+xml` when required by binding |
| WSDL 1.1 binding | Typically `soap:binding` element | Typically `soap12:binding` element |

A SOAP 1.1 endpoint receiving a SOAP 1.2 request may return a version mismatch or unsupported media type error. Do not merely tweak `Content-Type` to "upgrade" a SOAP 1.1 request to SOAP 1.2; **the envelope, factory, WSDL binding, and partner policy must be consistent**.

### 5.2. Probing Message Creation for the Target SOAP Version

The following example is a quick probe with Spring-WS using `SaajSoapMessageFactory`. Place it in your application's test code using Spring-WS/SAAJ dependencies matching the version under evaluation:

```java
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

public final class SoapFactoryProbe {
    private SoapFactoryProbe() {}

    public static void verify(SoapVersion expectedVersion) {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(expectedVersion);
        factory.afterPropertiesSet();

        WebServiceMessage created = factory.createWebServiceMessage();
        if (!(created instanceof SoapMessage)) {
            throw new IllegalStateException("Factory did not produce a SOAP message");
        }

        SoapVersion actualVersion = ((SoapMessage) created).getVersion();
        if (!expectedVersion.equals(actualVersion)) {
            throw new IllegalStateException(
                    "Unexpected SOAP version: " + actualVersion);
        }
    }

    public static void main(String[] args) {
        verify(SoapVersion.SOAP_11);
        verify(SoapVersion.SOAP_12);
    }
}
```

This probe confirms the factory and SAAJ provider **can initialize and construct messages** for both versions. It does not prove response parsing, attachment handling, or partner interoperability. If an application only implements one version, test the exact version committed in the WSDL; not every system must support both simultaneously.

If initialization fails, investigate SAAJ API and implementation dependencies, the runtime-loaded provider, classpath/module path, `javax`/`jakarta` package changes, and `SaajSoapMessageFactory` configuration. Never work around it by silently switching the service's SOAP version.

### 5.3. Verifying the Read Path and Complex Cases

Beyond creating empty messages, use realistic fixtures to test:

- **SOAP Headers:** WS-Addressing, business headers, and `mustUnderstand` preserved or processed properly; interceptors do not strip needed headers.
- **SOAP Faults:** receive valid Faults, read code/subcode and detail per version; distinguish business Faults from transport parsing failures.
- **Namespaces:** prefixes may vary, but QNames and namespace URIs must preserve semantics; do not rely solely on raw XML string comparisons.
- **Encoding:** UTF-8, Vietnamese characters, XML escaping, empty/`xsi:nil` contents, and date/time values.
- **Size:** large XML, large headers, streaming/DOM, and memory limits; observe both parse latency and heap usage.
- **MIME attachments:** `multipart/related` `Content-Type`, boundary, `Content-ID`, SOAP root part, and binary data read/written intact.
- **XML security:** parser blocks unsafe settings such as external entities when handling untrusted XML; verify with organization-approved security settings.

If the legacy system used an alternative factory based on Axiom or another streaming engine, verify whether the **target Spring-WS version and module** still provide a compatible implementation. Never assume an implementation that used to exist remains available after upgrading; also assess RAM and attachment impacts when switching implementations.

## 6. Checking Client-Side and Server-Side Transport

### 6.1. Client: The Sender Must Support the URI and Connection Characteristics

`WebServiceTemplate` uses `WebServiceMessageFactory` to build messages and `WebServiceMessageSender` to send them to the endpoint. For HTTP, a minimal configuration might look like:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

SaajSoapMessageFactory messageFactory = new SaajSoapMessageFactory();
messageFactory.setSoapVersion(SoapVersion.SOAP_11);
messageFactory.afterPropertiesSet();

WebServiceTemplate client = new WebServiceTemplate(messageFactory);
client.setMessageSender(new HttpUrlConnectionMessageSender());

// Next configure marshaller/unmarshaller, endpoint URI,
// authentication, timeouts, and interceptors per the actual contract.
```

This example illustrates **wiring a factory with a sender**, not a complete production setup. When adopting another HTTP client implementation for connection pooling, proxies, authentication, or granular timeouts, select a sender compatible with that exact HTTP library version. In particular, different Apache HttpClient generations have different APIs and dependencies; swapping dependencies may require changing the sender class and connection config.

Verify concurrently:

1. The selected `WebServiceMessageSender` supports the endpoint URI (`http`, `https`, or other transport).
2. Connection timeout and read/response timeout work as expected, even when DNS, proxies, or partners are slow.
3. TLS handshake, hostname verification, truststore, client certificate (for mTLS), and TLS policies align.
4. Required HTTP headers (`SOAPAction`, `Content-Type`, `Authorization`, correlation/tracing headers) are sent per contract.
5. HTTP keep-alive, connection pools, idle connections, and concurrent requests neither leak resources nor reuse broken connections.
6. Redirects, proxy authentication, 401/403, 407, 429, 502/503, and connection resets are handled explicitly.
7. Retry policies do not automatically replay non-idempotent operations and cause double writes.

### 6.2. Server: Servlet/Container/Proxy Are Also Part of Transport

On the provider side, verify the chain **reverse proxy -> HTTP connector/container -> `MessageDispatcherServlet` -> message factory -> endpoint**.

Common post-upgrade failures include: servlet mappings shifting paths; proxies stripping headers or blocking `application/soap+xml`; body size limits smaller than SOAP/attachment payloads; connectors rejecting HTTP transfer encoding; interceptors firing in the wrong order; requests reaching the right URL yet failing endpoint mapping on namespace/`localPart`; and HTTPS termination causing WSDLs to advertise internal URLs instead of public ones.

For contract-first services, send a request built from the **actual published WSDL through the real consumer-facing address**. Verify the message parses, routes to the right operation, and returns responses/faults matching the binding. Unit tests invoking endpoint Java methods directly cannot catch these transport issues.

### 6.3. JMS or Non-HTTP Transports

If SOAP travels over JMS, test both directions through the actual broker in use: destination and reply destination, message type, correlation ID, response wait timeout, persistence, transactions, acknowledgments, redelivery, dead-letter queues, and message size limits. SOAP payload compatibility does not guarantee JMS envelope or broker configuration compatibility.

Do not apply HTTP status or HTTP `SOAPAction` header expectations to a JMS transport; follow the corresponding transport rules and integration contract.

## 7. Testing Contract-Accurate HTTP Interoperability

Prepare two XML payloads **conforming to the target system's WSDL and XSD**. You can use the structural templates below to visualize differences between versions, then substitute namespaces, operation names, and fields from your real contract.

SOAP 1.1 (illustrative):

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:m="urn:example:status">
  <soapenv:Header/>
  <soapenv:Body>
    <m:GetStatusRequest>
      <m:requestId>REQ-001</m:requestId>
    </m:GetStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

SOAP 1.2 (illustrative):

```xml
<soap12:Envelope
    xmlns:soap12="http://www.w3.org/2003/05/soap-envelope"
    xmlns:m="urn:example:status">
  <soap12:Header/>
  <soap12:Body>
    <m:GetStatusRequest>
      <m:requestId>REQ-001</m:requestId>
    </m:GetStatusRequest>
  </soap12:Body>
</soap12:Envelope>
```

After saving the payloads to `soap11.xml` and `soap12.xml`, use the example commands below against an authorized test environment:

```bash
# SOAP 1.1: SOAPAction and URI are illustrative values only.
curl -i -v --connect-timeout 5 --max-time 20 \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: "urn:getStatus"' \
  --data-binary @soap11.xml \
  https://soap-test.example.org/services/status

# SOAP 1.2: action goes in the Content-Type parameter when required by the binding.
curl -i -v --connect-timeout 5 --max-time 20 \
  -H 'Content-Type: application/soap+xml; charset=utf-8; action="urn:getStatus"' \
  --data-binary @soap12.xml \
  https://soap-test.example.org/services/status
```

The addresses, actions, and QNames in the example are **not real endpoints**. Replace them with values from your WSDL and service configuration. Avoid embedding credentials or secret keys directly in shared commands/logs.

When evaluating results, compare at minimum: HTTP status, response `Content-Type`, Envelope namespace, SOAP Fault if present, request ID, response payload against XSD, and corresponding server logs. HTTP 200 does not guarantee valid SOAP content; conversely, HTTP 500 can carry a **valid SOAP Fault** that the client must parse rather than dismissing immediately as an infrastructure error. Some authentication or media-type errors are rejected at the HTTP layer before any SOAP Fault is generated.

## 8. Required Regression Test Suite

Combine multiple test levels because each catches a distinct class of failures:

| Level | Tool / Approach | What It Proves | What It Cannot Prove Alone |
|---|---|---|---|
| Unit/component | Factory instantiation, marshal/unmarshal, XML schema validation | SOAP version, payload mapping, local config | Proxy/TLS/partner behavior |
| Spring-WS mock | `MockWebServiceServer` for SOAP clients; `MockWebServiceClient` for endpoints | Requests/responses, interceptors, routing errors in a mock context | Real network transport execution |
| Integration | Run real client/server over equivalent HTTP(S) or JMS broker | Serialization, transport, TLS, timeouts, attachments | Partner-specific policies outside test env |
| Contract/compatibility | Send requests to partner sandbox and inspect WSDL/XSD/faults | Compatibility along a specific integration path | Long-term production load endurance |
| Performance/resilience | Load, timeouts, connection resets, slow or failing servers | Resource usage, retries, pools, and degraded-mode behavior | Correctness of untested business edge cases |

A minimum suite should cover:

- **Happy path:** a successful operation with real SOAP version, binding, action, and payload.
- **Fault path:** a business error returning a well-structured SOAP Fault; client distinguishes faults from network failures.
- **Malformed format:** send mismatched `Content-Type` or Envelope version and verify clear error reporting with no unintended data writes.
- **Security:** valid messages pass TLS/WS-Security; untrusted certs, invalid signatures, or expired timestamps are rejected.
- **Boundary data:** Unicode characters, optional fields, `xsi:nil`, MTOM files (if used), and large XML near supported limits.
- **Network faults:** connect timeout, read timeout, proxy errors, connection resets, 503s, and retry count checks.
- **Concurrent load:** many SOAP calls through the same client/sender; verify pools do not leak connections/threads.
- **Deployment:** verify endpoint URLs, published WSDL, servlet mappings, and reverse proxy policies in a production-like environment.

For contract-first apps, validate serialized XML against XSD/WSDL and archive sensitive-data-redacted request/response **golden samples**. Compare XML structure and QNames cleanly, since differing attribute order or namespace prefixes do not necessarily indicate a semantic change.

## 9. Diagnosing Common Symptoms

| Symptom | First Area to Inspect | Remediation |
|---|---|---|
| Failure creating `SaajSoapMessageFactory` | SAAJ API/implementation, provider, Javax/Jakarta, dependency graph | Align dependencies and verify runtime provider availability |
| HTTP 415 Unsupported Media Type | `Content-Type`, SOAP 1.1/1.2, proxy filters | Align factory, Envelope, HTTP headers, and WSDL binding |
| SOAP `VersionMismatch` | Envelope namespace and configured SOAP version on both sides | Configure the right version for the called operation/port |
| HTTP 404/405 or endpoint never reached | URL, servlet mapping, HTTP method, gateway routes | Trace routing from outside the gateway to container and endpoint mapping |
| HTTP 200 yet client fails to parse | Envelope, charset, MIME, XML namespaces, non-SOAP response | Save redacted response to analyze factory/parser behavior |
| HTTP 500 with SOAP Fault | Fault code/reason/detail and business rules | Handle as SOAP Fault; identify which layer generated the Fault |
| TLS handshake failure | Trust chain, hostname, TLS protocol/ciphers, mTLS client cert | Check keystore/truststore and certificates in both directions |
| HTTP 401/403/407 | Service, gateway, or proxy authentication | Inspect auth headers/policies and exact rejection point |
| WS-Security signature invalid | Canonicalization, namespaces, certificates, keys, timestamps, clock skew | Check WS-Security config, clocks, keys, and policies |
| Corrupted MTOM/attachments | MIME boundary, `Content-ID`, `xop:Include`, proxy limits | Compare end-to-end sizes/hashes, multipart config, and memory |
| Works standalone, fails under load | Pools, threads, timeouts, idle connections, streaming | Measure resources and tune limits for the active sender |
| JMS request receives no response | Reply-to, correlation ID, broker routes, TTL, transactions | Inspect messages on the broker and reply/correlation mappings |

Triage errors from the outside in: **connectivity/TLS -> HTTP or JMS -> MIME/Envelope -> SOAP Header/WS-Security -> XML/JAXB -> business logic**. This prevents editing XSDs when the real cause is a proxy blocking `Content-Type` or a missing SAAJ provider.

## 10. Verification Workflow When Changing Versions

1. **Freeze baseline:** record dependency versions, active factory/sender, WSDL/XSD, TLS/WS-Security config, and representative requests/responses that pass on the old version.
2. **Read target compatibility:** check release notes/APIs for Spring-WS, Spring Framework, SAAJ/JAXB implementations, HTTP/JMS libraries, and JDK. Identify renamed/removed classes and Javax/Jakarta package changes.
3. **Upgrade on an isolated branch:** adjust dependencies and factory/sender config for the target version; verify startup and SOAP message creation before touching business logic.
4. **Test layer by layer:** from factory/JAXB to mocks, HTTP(S)/JMS integration, WS-Security, MTOM, and contract tests against partner systems.
5. **Compare baseline vs. candidate:** verify schema, Faults, actions, `Content-Type`, headers, and latency/throughput. Document any intentional or unresolved differences.
6. **Controlled rollout:** validate in a production-equivalent environment while monitoring success rate, SOAP Faults, TLS errors, timeouts, connection pools, and broker backlogs.
7. **Prepare rollback:** preserve pre-upgrade dependencies/config, certificates, and deployment artifacts; define stop signals if error rates rise or contracts drift.

When switching message factories for performance, benchmark with real payloads. A factory holding the XML tree in memory can have very different resource characteristics from a streaming implementation; results on small messages do not represent large XML payloads or attachments.

## 11. Sample Upgrade Decision Record

Suppose a status-lookup service uses SOAP 1.1 over HTTPS with `SOAPAction`, JAXB, and WS-Security signatures, while another client uploads MTOM attachments. The team cannot declare compatibility merely because unsigned SOAP requests succeed.

A verification record might look like:

| Criterion | Sample Result | Decision |
|---|---|---|
| Create and parse SOAP 1.1 via SAAJ | PASS | Allowed to proceed |
| HTTP(S) calls behind proxy with mTLS | PASS | Allowed to proceed |
| `SOAPAction` and response match WSDL/XSD | PASS | Allowed to proceed |
| Business and technical SOAP Faults | PASS | Allowed to proceed |
| Verify partner WS-Security signatures | PASS | Allowed to proceed |
| Large MTOM file upload/download | FAIL: attachment truncated by gateway | **Block upgrade** until fixed and retested |
| Timeouts, retries, connection pool under load | NOT_TESTED | **Block upgrade** until evidence collected |

This is an illustrative scenario, not a live application report. The acceptance rule should be: **all contract- and operations-mandated capabilities PASS; non-applicable cases are justified; zero critical failures or skipped mandatory tests remain**.

## 12. Completion Checklist

- [ ] Verified Spring-WS/JDK/SAAJ/JAXB and transport libraries are compatible with the target version.
- [ ] Confirmed active SOAP 1.1/1.2 version, Envelope, `Content-Type`, and `SOAPAction`/action match the WSDL.
- [ ] Message factory passed both creation **and parsing** tests for SOAP messages, Faults, Headers, and attachments if used.
- [ ] JAXB/XML schema validation ensures contract-first semantics have no unintended changes.
- [ ] Client sender and server transport tested over real connections, including proxies, timeouts, and network errors.
- [ ] TLS, certificates, HTTP authentication, WS-Security, and XML security verified for both valid and rejected paths.
- [ ] Tested large payloads, MTOM, and concurrent load where used by the application.
- [ ] Mock, integration, and partner tests have recorded results and evidence, with no `FAIL` or `NOT_TESTED` on required criteria.
- [ ] Baseline, monitoring plan, and executable rollback path are ready.

**Key takeaway:** a successful SOAP upgrade is measured by **exchanging valid messages over real integration paths**, not merely a passing build or bean initialization. In Spring Web Services, the message factory, XSD/WSDL contract, and transport must be verified together as one unified chain.
