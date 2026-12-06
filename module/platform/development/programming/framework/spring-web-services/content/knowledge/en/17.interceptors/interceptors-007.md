# SoapEnvelopeLoggingInterceptor and SOAP Envelope Logging

When integrating a **contract-first** **Spring Web Services (Spring-WS)** service, a SOAP client can fail even when the XSD/WSDL is valid: a request element has the right type but wrong namespace, the SOAP Header lacks WS-Security info, SOAPAction mismatches the binding, or the server returns a SOAP Fault before reaching `@Endpoint`. At that moment, you need to observe **the actual SOAP Envelope being processed** rather than just JAXB-mapped Java objects.

`SoapEnvelopeLoggingInterceptor` is a Spring-WS **server-side** interceptor used to log **SOAP Envelope** contents when requests, responses, or Faults pass through eligible callbacks. It is useful in development and integration diagnostics, yet carries serious risk: an Envelope holds both the SOAP Header and Body, potentially exposing UsernameTokens, XML signatures, certificate info, customer data, or transaction details.

This lesson belongs to the **Interceptors** chapter of the `SPRING_WEB_SERVICES` module. The focus is on **what is logged, where it is logged, how to configure it, when not to log entire Envelopes, and how to test**. Java examples illustrate the APIs of Spring-WS versions supporting this class and properties; verify Javadoc/dependencies for the exact Spring-WS, Spring Framework, and Java/Jakarta versions in your project.

## 1. What Does a SOAP Envelope Include?

A SOAP message is more than its business payload. In **SOAP 1.1**, a typical structure is:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:ctx="urn:example:context:v1">

  <soap:Header>
    <ctx:CorrelationId>corr-27a</ctx:CorrelationId>
  </soap:Header>

  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>1250000.00</ord:amount>
      <ord:currency>VND</ord:currency>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

Each section plays a distinct role:

| Part | What It Contains | Why Observe It? |
| --- | --- | --- |
| `soap:Envelope` | Root element and SOAP version namespace. | Confirm SOAP 1.1 vs. SOAP 1.2 and valid envelope structure. |
| `soap:Header` | Metadata such as correlation, WS-Addressing, WS-Security. | Check presence, QName/role, `mustUnderstand`, and header processing order. |
| `soap:Body` | Business XML payload or SOAP Fault. | Verify QName, XSD structure, request/response data, and Faults. |
| `soap:Fault` | Protocol/application error details when present. | Distinguish server Faults from HTTP/TLS/proxy errors. |

A message may **omit a Header**, whereas **Body is a core required component** of SOAP structure. Inside the Body sits a global element from the XSD, e.g., QName `{urn:example:orders:v1}CreateOrderRequest`. Spring-WS can route to a `@PayloadRoot` method using that QName.

### 1.1. A SOAP Envelope Is Not a Raw HTTP Request

When logging an Envelope, you usually do not capture:

- HTTP lines like `POST /ws HTTP/1.1` and HTTP response statuses.
- HTTP headers such as `Host`, `Content-Type`, `Authorization`, `Cookie`, or `traceparent`.
- TLS handshake info, peer certificate chains, or proxy networking details.
- Guaranteed wire-exact representation of all MIME/MTOM attachments.

An XML Envelope log **is not a byte-for-byte capture of the HTTP request**. The message factory may parse and re-serialize XML, altering prefixes/whitespace/XML declarations or representing attachments via XOP references. Thus, diagnosing `415 Unsupported Media Type`, TLS handshakes, proxy timeouts, or MIME boundaries sometimes requires separate **transport-level diagnostics** with corresponding data-protection rules.

### 1.2. Differences with SOAP 1.2

SOAP 1.2 uses a different Envelope namespace:

~~~xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope">
  <env:Header/>
  <env:Body>
    <!-- XML payload or env:Fault per SOAP 1.2 -->
  </env:Body>
</env:Envelope>
~~~

SOAP 1.1 typically uses HTTP `Content-Type: text/xml`; SOAP 1.2 uses `application/soap+xml` in matching bindings. SOAP Fault structures also differ: SOAP 1.1 has `faultcode`/`faultstring`/`detail`; SOAP 1.2 uses elements such as `Code`/`Reason`/`Detail`. Logging helps spot mismatches, but **does not fix SOAP version errors**—check WSDL bindings, message factories, and clients.

## 2. Envelope Logging vs. Payload Logging vs. HTTP Protocol Logging

Spring-WS offers several ways to observe messages; picking the right tool prevents excessive data capture.

| Observation Method | Typical Logged Scope | Goal | Main Limitation |
| --- | --- | --- | --- |
| `PayloadLoggingInterceptor` | XML payload inside SOAP Body. | Check QName/schema and business data. | Does not reveal full SOAP Headers/WS-Security. |
| **`SoapEnvelopeLoggingInterceptor`** | SOAP Envelope, including Header + Body at the interceptor. | Diagnose headers, Envelope, Faults, namespaces. | High risk of leaking sensitive data; serialization cost. |
| Spring-WS `MessageTracing` | Depending on log level & version: summaries or full messages on server/client. | Trace sent/received messages without writing a custom interceptor. | Must verify scope/log levels and protect logs. |
| Custom `EndpointInterceptor` | Selective metadata like correlation ID, SOAPAction, outcome. | Safe, structured production logging. | Does not replace raw XML for deep debugging. |
| Client `ClientInterceptor` | Outbound/inbound messages on the client stack. | Diagnose SOAP caller side. | Cannot directly drop a server interceptor into client chains. |
| HTTP transport/proxy tracing | HTTP method, URL, headers, status, timing, possibly raw bytes. | Find network, gateway, or TLS/HTTP failures. | Can collect HTTP-layer secrets; separate from SOAP XML. |

**Do not enable all of these mechanisms at high detail simultaneously in production.** Each request would be logged redundantly, straining I/O and heap while scattering sensitive data everywhere.

### 2.1. Why Payload Logging Alone Is Not Enough for Header Errors

Suppose a client sends an XSD-valid `CreateOrderRequest` missing `wsse:Security`. `PayloadLoggingInterceptor` will show a Body that looks completely valid. Meanwhile, **Envelope logging** reveals the Header is missing or uses the wrong QName, though confirming **signature validity** still requires checking security interceptor results rather than reading XML by eye.

Conversely, if you only need to confirm `amount` and the `CreateOrderRequest` namespace, logging the entire WS-Security Header over-collects sensitive data. In many cases, **metadata logging** with QName, correlation ID, and outcome code suffices.

### 2.2. Why Envelope Logging Does Not Replace XSD Validation

Logging interceptors serve primarily for **observation**. They do not verify `xs:pattern`, `xs:enumeration`, `minOccurs`, or value ranges. You still need `PayloadValidatingInterceptor` or equivalent schema validation under contract-first design.

For instance, a `clientOrderId` violating an XSD pattern still logs as well-formed XML. Never mistake a logger for a validator or proof of business acceptance.

## 3. Where Does `SoapEnvelopeLoggingInterceptor` Sit in the Pipeline?

A partner SOAP request typically passes through HTTP transport, SOAP message factory, endpoint mapping, interceptor chain, endpoint adapter, and business service:

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as MessageDispatcherServlet
    participant M as MessageFactory/Dispatcher
    participant L as EnvelopeLoggingInterceptor
    participant V as Validation/Security Interceptors
    participant E as @Endpoint/Business
    C->>S: HTTP POST + SOAP Envelope
    S->>M: Parse SOAP message
    M->>L: handleRequest()
    L->>V: Continue interceptor chain
    V->>E: Invoke if valid
    E-->>V: Response or exception
    V-->>L: handleResponse()/handleFault()
    L-->>M: Finish processing
    M-->>C: SOAP response/Fault
~~~

This diagram illustrates one possible interceptor ordering. **Exact ordering and whether the interceptor runs depend on configuration**, endpoint mapping outcomes, the layer where errors occur, and Spring-WS exception resolution.

`EndpointInterceptor` callbacks generally correspond to:

| Callback | When Can It Run? | Meaning for Logging |
| --- | --- | --- |
| `handleRequest(MessageContext, Object)` | Before endpoint method invocation, after request becomes a message and endpoint is resolved. | Can log request Envelope. |
| `handleResponse(MessageContext, Object)` | When processing produces a normal SOAP response. | Can log response Envelope. |
| `handleFault(MessageContext, Object)` | When the response message is a SOAP Fault through the corresponding pipeline. | Can log Fault Envelope. |
| `afterCompletion(MessageContext, Object, Exception)` | After the interceptor's processing lifecycle when the framework invokes the callback. | Good for MDC/resource cleanup; not guaranteed to have full bodies. |

**Important consequence:** `SoapEnvelopeLoggingInterceptor` is an **endpoint interceptor**, not an HTTP filter running on every incoming byte. If SOAP XML is malformed and the parser fails before endpoint selection, or if TLS/proxy fails, the interceptor may **never run**. "No Envelope log" does not prove the client never sent a request.

### 3.1. When No Handler Is Found

A request carries QName `{urn:example:orders:v2}CreateOrderRequest`, while the server only registers `@PayloadRoot(namespace="urn:example:orders:v1", ...)`. Mapping fails to select an endpoint. Because the interceptor attaches to the endpoint lifecycle, missing interceptor logs **do not prove** the XML Body never reached the server.

When investigating such failures, enable framework mapping diagnostics/tracing in a test environment, check mapping logs, or use transport-level metadata tracing. Never disable security or turn on broad raw production logging "just to be sure."

### 3.2. When Validation or Security Rejects a Request

An interceptor positioned **after** a security interceptor may never see a request if security rejects and stops the chain first. An interceptor positioned **before** security sees **unverified** messages, including tokens or attacker-crafted XML.

Neither "before security" nor "after security" is always right:

- **Logging before security** aids debugging, yet risks capturing raw secrets and untrusted data.
- **Logging after security** avoids logging rejected requests, yet makes security failures harder to inspect and still captures sensitive data inside valid messages.
- In production, prefer **filtered metadata logging** at controlled boundaries and use strictly controlled diagnostic capture only when an Envelope is genuinely required.

## 4. Configuring `SoapEnvelopeLoggingInterceptor` in Spring-WS

In Spring-WS versions providing `SoapEnvelopeLoggingInterceptor`, register it via `WsConfigurer#addInterceptors`. The example below **activates only under a dedicated debug profile**, never by default in production:

~~~java
package com.example.orders.config;

import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.SoapEnvelopeLoggingInterceptor;

@Configuration
@Profile("soap-envelope-debug")
public class SoapEnvelopeDebugConfig implements WsConfigurer {

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        SoapEnvelopeLoggingInterceptor logging =
                new SoapEnvelopeLoggingInterceptor();

        logging.setLogRequest(true);
        logging.setLogResponse(true);
        logging.setLogFault(true);

        interceptors.add(logging);
    }
}
~~~

**Example assumptions:** the application already enables Spring-WS endpoint configuration (e.g., via `@EnableWs` and `MessageDispatcherServlet`), `WsConfigurer` is picked up by the framework, and your Spring-WS version includes this class and these setters. `@Profile("soap-envelope-debug")` registers this configuration only when that profile is active; another Spring profile can register additional interceptors.

This is a **server interceptor**. Do not pass it directly into `WebServiceTemplate#setInterceptors(...)` if it does not implement `ClientInterceptor`: server endpoint interceptors and client interceptors belong to separate interfaces and lifecycles.

### 4.1. Logging Properties

| Property | Meaning When Enabled | What to Verify |
| --- | --- | --- |
| `setLogRequest(true)` | Enables request logging in the eligible callback. | Only logs when logger level and callback/endpoint mapping allow. |
| `setLogResponse(true)` | Enables normal response logging. | No response exists to log if transport fails earlier. |
| `setLogFault(true)` | Enables logging SOAP Faults traversing the Fault path. | Does not cover HTTP, TLS, or proxy errors outside SOAP. |
| Logger name / log level | Determines whether records emit to the logging backend. | Implementation/version dependent; verify actual category/level. |
| Registration order | Governs relation to validation/security/logging interceptors. | Can alter which message form is logged and when. |

Before using a setter, check the Javadoc/bytecode of your `spring-ws-core` artifact. If copied config from another version fails to compile, never ignore it or assume the property is active—use the API matching your runtime.

### 4.2. Enabling the Debug Profile Safely

Example Spring Boot configuration for local testing:

~~~yaml
spring:
  profiles:
    active: soap-envelope-debug

logging:
  level:
    org.springframework.ws.soap.server.endpoint.interceptor: DEBUG
~~~

This YAML only shows that both profile and log level must align. **Never put `spring.profiles.active: soap-envelope-debug` into shared production configuration.** In real deployments, activate profiles through deployment tooling, isolated test environments, or managed runtime parameters for short durations.

Logger categories/levels can vary by version or logging backend, so **verify actual log output**. If registered without producing logs, check in order: active profile, bean config, logger name, logger level, endpoint mapping, callbacks, appenders/filters, and whether requests reach `MessageDispatcherServlet`.

In some versions/configs, the logger builds the XML string only when the log level is enabled; in others, paths may vary. Never skip benchmarking logging overhead based on assumptions.

### 4.3. Ordering with Other Interceptors

Illustrative optional ordering:

~~~java
@Override
public void addInterceptors(List<EndpointInterceptor> interceptors) {
    // Illustrates order only; not a general recommendation
    // for environments with real data.
    interceptors.add(correlationInterceptor);
    interceptors.add(envelopeLoggingInterceptor);
    interceptors.add(validationInterceptor);
    interceptors.add(securityInterceptor);
}
~~~

This is an **excerpt**: interceptor fields must be created/injected by the application, and real ordering policies must be designed around framework capabilities, security, and request mapping. Ordering determines:

- Whether correlation IDs are available before or after XML is printed.
- Whether Envelopes are logged before or after validation/security.
- Whether an interceptor returning `false` or throwing an exception prevents downstream interceptors from running.
- In what sequence response/Fault callbacks run along the chain.

**Never rely on logging order to change trust levels of data.** If signatures must be verified before business processing, configure a proper security interceptor; loggers perform no authentication. Unsigned/unverified Header values must be treated as untrusted data.

## 5. How Are Requests, Responses, and SOAP Faults Logged?

Assume the XSD/WSDL defines `CreateOrder` and an endpoint bean is registered for QName `{urn:example:orders:v1}CreateOrderRequest`.

### 5.1. Request Envelope on the Server

The SOAP client POSTs to the WSDL's `soap:address`, e.g.:

~~~http
POST /ws HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/CreateOrder"
~~~

The HTTP headers above are not necessarily logged by `SoapEnvelopeLoggingInterceptor`. The corresponding SOAP XML:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:context:v1"
    xmlns:ord="urn:example:orders:v1">
  <soap:Header>
    <ctx:CorrelationId>corr-27a</ctx:CorrelationId>
  </soap:Header>
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>1250000.00</ord:amount>
      <ord:currency>VND</ord:currency>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

An **illustrative** debug log entry, not a guaranteed verbatim output across every Spring-WS version:

~~~text
DEBUG [SoapEnvelopeLoggingInterceptor] Request SOAP Envelope:
<soap:Envelope ...>
  <soap:Header>...</soap:Header>
  <soap:Body><ord:CreateOrderRequest>...</ord:CreateOrderRequest></soap:Body>
</soap:Envelope>
~~~

In real logs, prefixes, whitespace, XML declarations, and log line formatting can differ. Do not build monitoring rules matching exact strings like `Request SOAP Envelope:` unless guaranteed by your implementation.

### 5.2. Successful Response

Once the endpoint completes and JAXB/return handlers build a response, an expected Envelope is:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:context:v1"
    xmlns:ord="urn:example:orders:v1">
  <soap:Header>
    <ctx:CorrelationId>corr-27a</ctx:CorrelationId>
  </soap:Header>
  <soap:Body>
    <ord:CreateOrderResponse>
      <ord:orderId>ORD-000184</ord:orderId>
      <ord:status>ACCEPTED</ord:status>
    </ord:CreateOrderResponse>
  </soap:Body>
</soap:Envelope>
~~~

If `setLogResponse(true)` is set and the response callback runs, the logger records the response XML. A SOAP response **does not automatically echo request Headers**: correlation headers appear in the response only if server code/interceptors explicitly add them per contract.

If the SOAP response streams, log timing can depend on whether the payload is materialized. Never assume logged content is a bitwise copy of the HTTP response after passing through serializers/proxies.

### 5.3. SOAP Fault

When schema validation or business logic fails, Spring-WS can emit a SOAP 1.1 Fault:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Invalid request</faultstring>
      <detail>
        <errorCode>INVALID_ORDER_REQUEST</errorCode>
      </detail>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
~~~

`setLogFault(true)` logs Faults in `handleFault` when execution reaches it. However, **not every error produces a SOAP Fault**. Requests blocked at a WAF/gateway, failed TLS handshakes, unparseable HTTP bodies, or dropped connections may produce no SOAP response at all.

### 5.4. When Logs Are Missing Requests or Responses

| Observation | Causes to Inspect |
| --- | --- |
| Request logged, no response logged | Server failed before response; response property/callback skipped; one-way endpoint; logger filter. |
| SOAP Fault logged, no success log | Execution went through `handleFault` instead of `handleResponse`. |
| HTTP access log present, no Envelope log | No endpoint mapping, early parser failure, profile/log level off, or interceptor unregistered. |
| SOAP response present, no HTTP status | Envelope logger does not log HTTP status; inspect transport metadata. |
| Header present, attachment data missing | XML Envelope may contain only a reference to MIME attachments, not raw MIME bytes. |

Inspect **server logs, client-observed messages, WSDL/XSD, and failure points together** before blaming the interceptor.

## 6. Observation Scope: SOAP 1.1, SOAP 1.2, and Attachments

### 6.1. Do Not Equate SOAP Faults with HTTP 500

In SOAP 1.1 over HTTP, Faults commonly accompany an error HTTP status per binding, depending on server, SOAP version, and transport. HTTP 500 **may** carry a SOAP Fault, or it may be an HTML error page from a proxy. Other HTTP statuses likewise do not prove business success.

Envelope logging reveals a SOAP `Fault` if a message was actually constructed; transport-level logs reveal HTTP status, response time, and TCP/TLS errors. Both signals are needed when debugging integrations.

### 6.2. MTOM and MIME Attachments

SOAP with Attachments or MTOM/XOP can transmit binary data as MIME parts while the XML Body holds references like `xop:Include` rather than raw bytes. Envelope logging:

- Does not necessarily capture full attachment bytes.
- May still expose sensitive metadata, content IDs, or filenames.
- Can spike memory and I/O if code converts attachments to base64 or reads entire streams for logging.
- Cannot verify MIME boundaries, `Content-Type`, or file integrity the way transport/attachment diagnostics do.

When testing MTOM, log bounded attachment counts/sizes, sanitize content IDs per policy, and test streams, MIME parsers, and WSDL/XSD bindings independently.

### 6.3. SOAP Headers and `mustUnderstand`

A Header carrying `soap:mustUnderstand="1"` causes the receiver to return a `MustUnderstand` Fault if no processor handles it. Envelope logs show the QName, namespace, and attributes present in the **parsed** message; proper Header handling depends on the SOAP processor and WS-Security/WS-Addressing stack, not the logger.

Even if a log displays `wsse:Security`, never assume the token or signature is valid. Check verification outcomes from the security interceptor and certificate/trust policies.

## 7. Biggest Risk: Envelopes Can Contain Sensitive Data

A valid SOAP request can carry authentication credentials and sensitive business data inside the **same Envelope**. Logging the entire Envelope means **copying that data into the logging backend**, where retention policies, read permissions, and distribution differ from your application database.

### 7.1. Fields at Risk of Exposure

| Component | Example | Risk When Logging Envelope |
| --- | --- | --- |
| `wsse:UsernameToken/wsse:Password` | PasswordText or PasswordDigest. | Exposes credentials or data aiding replay/offline attacks. |
| `wsse:BinarySecurityToken` | Encoded X.509 certificate. | Exposes identity/certificate details (though not the private key). |
| `ds:Signature` and references | XML signature, digest, KeyInfo. | Exposes security metadata aiding structural analysis. |
| SAML assertion or policy tokens | Subject/claims/conditions. | Exposes identity, roles, tenant, and sensitive attributes. |
| Business SOAP Body | Customer name, address, account number, amount. | Exposes PII, financial records, or trade secrets. |
| Correlation/trace headers | Request ID, trace ID. | Enables cross-log correlation; unauthorized tracking risk if logs lack RBAC. |
| SOAP Fault detail | Application errors, message details. | Can leak stack traces or internal structure if exception mapping is unsafe. |

**Synthetic data** example illustrating how one Envelope can hold both security Headers and sensitive Bodies:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:ord="urn:example:orders:v1">
  <soap:Header>
    <wsse:Security>
      <wsse:UsernameToken>
        <wsse:Username>test-user</wsse:Username>
        <wsse:Password>NOT_A_REAL_PASSWORD</wsse:Password>
      </wsse:UsernameToken>
    </wsse:Security>
  </soap:Header>
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>1250000.00</ord:amount>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

Never copy real messages into documentation, tickets, chat, or logs for illustration. Use clearly synthetic values; **never print real passwords, access tokens, private keys, card data, or customer records**.

### 7.2. TLS Does Not Protect Logged Content

HTTPS/TLS protects data **in transit between endpoints**. Once the application reads an Envelope and the logger writes XML to files, stdout, collectors, or centralized logging, it becomes a separate copy with its own permissions and retention. Thus:

- TLS on a SOAP endpoint **does not** encrypt individual log lines at rest in downstream stores.
- mTLS/client certificates authenticate peers; they **do not** make Envelope logs harmless.
- WS-Security protects messages at the XML layer, yet loggers can still capture metadata or plaintext at processing stages.
- Even a `UsernameToken` or hashed/digested token in logs **remains a risk**; do not dismiss it simply because it is "not a plaintext password."

### 7.3. Logging Before vs. After WS-Security Both Have Trade-offs

Before the security interceptor **verifies** a request, Envelope content may be attacker-controlled; malformed values and malicious XML remain untrusted inputs. After an interceptor **decrypts** part of a message, logging at that stage may expose decrypted sensitive data (depending on stack/processing).

Never force an ordering in production just to "log everything before verification." Instead, emit categorized **security outcome** events—such as `AUTH_FAILED`, `SIGNATURE_INVALID`, `TOKEN_EXPIRED`—alongside server-generated correlation IDs and authenticated actor info when permitted. Never log raw tokens/certificates/private data.

### 7.4. Never Mutate Signed Messages Just to Redact Logs

XML Signatures verify XML data using explicit references and canonicalization. If an interceptor strips `wsse:Security` or edits the Body **directly on `SoapMessage`** before verification, signatures fail—or worse, the app processes data different from what was verified.

If logging redacted XML is mandatory:

1. Consider **not logging XML** at all—log metadata only (preferred).
2. If special diagnostics require XML, work on an **observation copy**, never mutating the live business message.
3. Parse the copy with a hardened XML parser; redact by **QName/namespace and schema**, not naive string-replace regexes.
4. Control size, read permissions, TTL, encryption, and audit access to those records.
5. Test that redaction neither leaks plaintext into another logger/trace nor alters the message reaching the endpoint.

A regex stripping `<Password>` to `</Password>` breaks easily when namespace prefixes, whitespace, attributes, or serializers vary, and misses tokens in `wsse:BinarySecurityToken`, `saml:Assertion`, or the business Body.

## 8. Safer Logging Approaches in Production

For routine operations, tracing typically requires **metadata**, not full XML. A clean log record might look like:

~~~text
timestamp=2026-11-27T03:00:00Z
service=orders-soap
operation=CreateOrder
soapVersion=1.1
correlationId=corr-27a
requestId=req-001
direction=inbound
outcome=VALIDATION_FAULT
durationMs=45
~~~

These values are illustrative. In production, derive `operation`, `correlationId`, and `outcome` from verified/normalized sources; never log arbitrary client-supplied strings without stripping control characters and bounding length.

### 8.1. A Custom EndpointInterceptor Logging Only Metadata

The snippet below demonstrates reading **SOAPAction** from a SOAP request and a **correlation ID already checked by an earlier interceptor** from `MessageContext`, logging status instead of serializing the Envelope:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapMessage;

public final class SoapMetadataLoggingInterceptor
        implements EndpointInterceptor {

    private static final Logger LOG =
        LoggerFactory.getLogger(SoapMetadataLoggingInterceptor.class);

    private static final String CORRELATION_KEY =
        "com.example.soap.correlationId";

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        SoapMessage request = (SoapMessage) context.getRequest();
        String correlationId =
            safeId(context.getProperty(CORRELATION_KEY));

        // Log only presence of SOAPAction; do not print
        // raw unvalidated header values.
        LOG.info(
            "soap.in correlationId={} soapActionPresent={}",
            correlationId,
            request.getSoapAction() != null);
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        LOG.info("soap.out correlationId={} outcome=SUCCESS",
            safeId(context.getProperty(CORRELATION_KEY)));
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        LOG.warn("soap.out correlationId={} outcome=SOAP_FAULT",
            safeId(context.getProperty(CORRELATION_KEY)));
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        // Clear MDC in the layer owning MDC, if applicable.
    }

    private static String safeId(Object value) {
        if (!(value instanceof String id)) {
            return "-";
        }
        String clipped = id.substring(0, Math.min(id.length(), 64));
        return clipped.replaceAll("[^A-Za-z0-9._:-]", "_");
    }
}
~~~

This example deliberately **avoids** reading `getPayloadSource()` to inspect QNames: reading the payload can consume streams or add overhead when Spring-WS's message factory uses streaming. `correlationId` should be issued/validated by a trusted prior interceptor or gateway before logging; if absent, log `-` and let a designated component generate the ID.

This snippet also omits full HTTP status and timing; measure those at the transport/metrics layer or via lifecycle-managed timers. `handleFault` only records Faults flowing through its callback, not errors before the SOAP parser.

### 8.2. Attaching Correlation ID, Request ID, and Trace ID Properly

| Identifier | Scope | How to Log It |
| --- | --- | --- |
| `correlationId` | Workflow or task chain. | Propagate across SOAP hops if required by contract; validate before storing. |
| `requestId` | One specific inbound request. | Generate/log per hop by convention. |
| `wsa:MessageID` | One SOAP message per WS-Addressing. | Log when supported and checked for format/trustworthiness. |
| `traceId`/`spanId` | Distributed tracing context. | Managed by tracing SDK/instrumentation, not copied manually as business IDs. |
| `idempotencyKey` | Business intent to prevent duplicates. | Log only hashed/sanitized form if sensitive; never treat as credential. |

SLF4J `MDC` attaches correlation IDs to logs within the **same execution context**. It does not automatically propagate across thread pools, async workers, message brokers, or HTTP clients; use dedicated propagation mechanisms. Always clear/restore MDC cleanly at lifecycle end so subsequent requests never inherit stale IDs.

### 8.3. Redaction and Log Access Control

If compliance mandates storing XML, enforce clear policies:

- Classify sensitive fields/elements by **XSD, namespace, SOAP Header, and business domain**.
- Log only essential content with strict size, count, and retention caps.
- Use encrypted, access-controlled log destinations; restrict exports, pasting into tickets/chat, and external sharing.
- Never dump full messages from production traffic without justification and approval.
- Add alerts for sudden log volume spikes or unexpected sensitive fields in logs.
- Audit exception/validator/security paths too: data can leak via stack traces or other debug loggers outside your interceptor.

**Never treat built-in `SoapEnvelopeLoggingInterceptor` as an automatic masking tool.** Treat it as a raw Envelope dumper for diagnostics, and run it only on synthetic or controlled inputs.

## 9. Performance Cost and Interaction with Axiom Streaming

Logging a SOAP Envelope may require **accessing/serializing the full XML content**, allocating Strings/byte buffers, or performing I/O to logging backends. With large requests, high concurrency, or repeated logging, this significantly affects latency and heap usage.

### 9.1. SAAJ and Axiom Have Different Characteristics

| Message Factory | Logging-Related Behavior |
| --- | --- |
| `SaajSoapMessageFactory` | Tree-based SOAP/SAAJ model makes re-reading convenient; full Envelope logging still incurs serialization/buffering cost. |
| `AxiomSoapMessageFactory` with `payloadCaching=true` | Can access cached payloads under compatible version/runtime conditions; benchmark full Envelope logging. |
| `AxiomSoapMessageFactory` with `payloadCaching=false` | **Never assume payloads can be re-read**; loggers or mapping/validation can consume the stream before the adapter. |

According to Axiom documentation in supported versions, `payloadCaching=false` reads the SOAP Body directly from the stream once; components like `PayloadRootAnnotationMethodEndpointMapping`, `PayloadValidatingInterceptor`, and `PayloadLoggingInterceptor` can conflict when reading the payload together. **Envelope logging must also be verified as an XML consumer**, never assumed safe under non-caching mode.

Example when a request is logged before the JAXB adapter unmarshals it:

~~~text
Inbound HTTP stream
    → Axiom non-caching Body
    → Envelope logging reads Body
    → JAXB endpoint tries to read Body again
    → may see empty payload / parser error
~~~

**Conclusion:** do not combine Envelope logging with non-caching Axiom merely because both are valid API options. Test the entire real pipeline; if logging is needed for diagnostics, keep caching enabled or turn off XML dumping.

### 9.2. Why Does Asynchronous Logging Still Have Costs?

Asynchronous appenders reduce disk/network wait times on the request thread, yet:

- XML may still need to be **serialized/converted to String** before queuing.
- The queue can hold many Envelope copies in heap memory.
- Under log bursts, queues fill up, causing dropped logs or backpressure depending on config.
- Sensitive data still resides in buffers and log destinations.

Never treat async logging as a fix for memory exhaustion on huge SOAP requests or MTOM uploads. Enforce request-size limits at the gateway/container/message factory per version, cap attachments, and benchmark concurrency.

### 9.3. Metrics to Measure

When comparing with/without Envelope logging, hold XSD/WSDL, payload sizes, and security interceptors constant. Measure:

| Metric | Meaning |
| --- | --- |
| Request latency p50/p95/p99 | Does logging increase tail latency? |
| Throughput | SOAP operations/second. |
| Peak heap and allocation rate | Are large XML/String/DOM copies allocated? |
| GC pauses and CPU | Do serialization/formatting add pressure? |
| Log bytes/sec and queue depth | Can the logging backend sustain load? |
| SOAP Fault/error rate | Did logging alter correctness by consuming streams? |
| Response time-to-first-byte | Does serialization/logging delay sending responses? |
| Attachment memory/disk | Are MIME attachments unintentionally read/buffered? |

If enabling logging breaks XSD validation or WS-Security, that setup **is unacceptable** regardless of how good throughput/heap numbers look.

## 10. Spring-WS `MessageTracing` and Client-Side Diagnostics

Not every situation requires writing another interceptor. Spring-WS includes **message tracing** via client/server logging categories in supported versions. Distinguish them from `SoapEnvelopeLoggingInterceptor`.

### 10.1. At What Level Does `MessageTracing` Operate?

Common logger categories in Spring-WS versions supporting message tracing:

~~~text
org.springframework.ws.server.MessageTracing.received
org.springframework.ws.server.MessageTracing.sent
org.springframework.ws.client.MessageTracing.sent
org.springframework.ws.client.MessageTracing.received
~~~

Depending on configuration/version, lower levels may log summaries while detailed levels like `TRACE` log full XML messages. **Check documentation and actual output for your version**, since formatting, detail levels, code paths, and sent/received behavior can change.

Example Spring Boot logging config **for test environments with synthetic data**:

~~~yaml
logging:
  level:
    org.springframework.ws.server.MessageTracing: DEBUG
    org.springframework.ws.client.MessageTracing: DEBUG
~~~

Never enable `TRACE` for all SOAP traffic in production without evaluating logged data, retention, and load. Verify exact logger names/patterns and what each level emits on your backend.

### 10.2. `MessageTracing` Is Not a Server `EndpointInterceptor`

| Aspect | `SoapEnvelopeLoggingInterceptor` | `MessageTracing` |
| --- | --- | --- |
| Position | Server endpoint interceptor path. | Spring-WS client/server message logging/tracing mechanism depending on version. |
| Condition to see request | Needs SOAP message and endpoint/interceptor pipeline reaching callbacks. | May have different scope than interceptors depending on sender/dispatcher. |
| Control | Interceptor registration and request/response/fault flags. | Logger category/level configuration. |
| Logs SOAP Header/Body | Specifically targets SOAP Envelopes. | Depends on log level; may be summary or full detail. |
| Client-side usage | Not a `ClientInterceptor`. | Has dedicated client logger categories. |
| Data exposure risk | Very high when logging full Envelopes. | Also very high when enabling full message tracing. |

When a SOAP client reports "the server did not receive my request," you may need to check **both sides**:

1. Did the client send the right WSDL binding/endpoint/SOAPAction?
2. Did the request traverse TLS/proxies to reach the servlet?
3. Could the server parse the Envelope?
4. Did `EndpointMapping` select a handler?
5. Did validation/security generate a SOAP Fault?
6. Did the client receive the response and unmarshal it per XSD?

Checking only the server Envelope interceptor cannot confirm step 1 or failures prior to endpoint mapping.

### 10.3. `WebServiceTemplate` Has Its Own Client Interceptors

A Spring-WS SOAP client typically uses `WebServiceTemplate` with `Jaxb2Marshaller` or `Source`. `WebServiceTemplate` registers **`ClientInterceptor`s**, separate from server `EndpointInterceptor`s.

~~~text
Client:
  JAXB / XML Source
    → WebServiceTemplate
    → ClientInterceptor(s)
    → HTTP message sender / TLS
    → SOAP endpoint

Server:
  HTTP servlet / SOAP message factory
    → EndpointMapping
    → EndpointInterceptor(s)
    → @Endpoint
~~~

To inspect full outbound/inbound messages on the **client**, use `MessageTracing`, a suitable client interceptor, or transport test tools in a synthetic-data environment; never force `SoapEnvelopeLoggingInterceptor` into the client stack where its interface does not apply.

When diagnosing client errors, log safe exception metadata:

- Permitted SOAP Fault code/reason/detail.
- Configured endpoint URI and SOAPAction/binding if non-sensitive.
- Verified correlation ID, request ID, and trace ID.
- Error category: transport, TLS, timeout, validation, unmarshalling, or SOAP Fault.

Never print raw SOAP Bodies containing live data merely because the client failed to unmarshal a response.

## 11. Testing Logging Interceptors Without a Live System

Testing aims to confirm **the interceptor is active and logs the right message types** without introducing side effects on SOAP processing.

### 11.1. Testing with `MockWebServiceClient`

Spring-WS Test provides `MockWebServiceClient` to dispatch payloads to endpoints inside a Spring test ApplicationContext. Condensed example:

~~~java
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;

// applicationContext contains endpoint, endpoint adapter, mapping,
// interceptors, and test services.
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

String xml =
    "<ord:CreateOrderRequest " +
    "xmlns:ord=\"urn:example:orders:v1\">" +
    "<ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>" +
    "<ord:amount>1250000.00</ord:amount>" +
    "<ord:currency>VND</ord:currency>" +
    "</ord:CreateOrderRequest>";

client.sendRequest(withPayload(new StringSource(xml)))
      .andExpect(noFault());
~~~

This assumes a fully wired test ApplicationContext, XSD/JAXB model, business service, and interceptors; it is **not a runnable standalone test**. `noFault()` only checks that no Fault returned, not the exact response payload. In real tests, add XML response assertions by QName, values, schema, and exception cases.

To verify interceptor log output, use an **in-memory test appender** from your logging backend or your team's log-capture utility. Verify expected output in test memory **without writing log files containing PII**.

### 11.2. Recommended Test Matrix

| Test Case | Input / Condition | Expected Result |
| --- | --- | --- |
| Success request/response | SOAP 1.1 valid QName, valid Body. | Endpoint executes; request/response logged when flags and logger permit. |
| `logRequest` disabled | Valid request. | No request Envelope logged by this interceptor. |
| `logResponse` disabled | Successful response. | No response Envelope logged by this interceptor. |
| `logFault` enabled | Endpoint/validator creates SOAP Fault. | Fault logged if `handleFault` callback executes. |
| Custom SOAP Header | Includes `CorrelationId`. | Envelope log shows Header at debug level; service metadata correct. |
| WS-Security SOAP Header | **Synthetic** test data, zero real credentials. | Test detects/limits secret logging per policy. |
| Different prefix | XML changes `ord` to `x` with same namespace. | Handler/response matches QName; no fragile prefix-dependent snapshot assertions. |
| Duplicate/wrong-namespace Header | Invalid data. | Handled per contract; logging never turns invalid request into valid. |
| XSD-invalid Body | Violates `xs:sequence` or `xs:pattern`. | Validator rejects with proper Fault; logged if pipeline permits. |
| SOAP 1.2 | Envelope with SOAP 1.2 namespace. | Works only if binding/factory supports it; logs and Faults match version. |
| Endpoint not found | Root QName fails `@PayloadRoot`. | Endpoint interceptor logs may be absent; check mapping/tracing. |
| Malformed XML | Parser cannot build message. | Interceptor logs may be absent; logging backend does not crash. |
| Axiom non-caching | Pipeline uses single-read streaming. | Logging must not strip payload before endpoint; keep caching or redesign. |
| Concurrent requests | Multiple concurrent correlation IDs. | Log metadata never mixes IDs; no mutable fields used. |
| Large attachments | Permitted MTOM/MIME test data. | No accidental binary dump; memory/disk stay bounded. |
| Debug profile off | Production-like environment. | No Envelope interceptor registered; zero raw SOAP XML logged. |

**Never assert "log must contain the exact original XML string"**: when the SOAP message factory parses/re-serializes, prefixes, attribute order, and whitespace can change. Assert that the right event type, required metadata, absence of secrets, and unchanged responses hold.

### 11.3. End-to-End HTTP Verification

When the test app runs at `http://localhost:8080/ws` and WSDL specifies SOAP 1.1, save this SOAP Envelope to `request.xml` in UTF-8:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:ctx="urn:example:context:v1">
  <soap:Header>
    <ctx:CorrelationId>corr-test-27a</ctx:CorrelationId>
  </soap:Header>
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>1250000.00</ord:amount>
      <ord:currency>VND</ord:currency>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

In PowerShell, send with:

~~~powershell
curl.exe --include --request POST --header 'Content-Type: text/xml; charset=utf-8' --header 'SOAPAction: "urn:example:orders:v1/CreateOrder"' --data-binary '@request.xml' "http://localhost:8080/ws"
~~~

`SOAPAction` and endpoint address are **illustrative**; verify `soap:operation` and `soap:address` from the real WSDL. Never send real data or real credentials when debugging Envelope logging.

Inspect **three separate outputs**:

1. HTTP status and response Envelope received by the client.
2. Presence/absence of Spring-WS Envelope logs per log flags, profile, and logger level.
3. Endpoint, XSD validation, and security behavior remain identical to when logging is off.

If an error response holds a SOAP Fault, inspect both Fault XML and exception mapping; if you get plain HTML from a gateway, the Envelope interceptor likely never ran.

## 12. Symptom-Based Troubleshooting Guide

| Symptom | Possible Cause | Priority Check |
| --- | --- | --- |
| Bean defined yet no logs appear | Profile inactive, logger level too high, `WsConfigurer` not applied. | Check bean/profile, logging category, whether requests reach servlet. |
| Only request logged, no response | `logResponse` off, Fault instead of success, endpoint error, or one-way. | Check `handleFault`, exception resolver, and HTTP response. |
| Fault not logged | `logFault` off, failure outside SOAP pipeline, or interceptor not called. | Inspect transport logs, XML parser, Fault resolver. |
| Logged XML lacks HTTP headers | Envelope logger does not log raw HTTP metadata. | Use controlled access logs or message sender/gateway tracing. |
| `wsse:Security` missing | Client omitted it, header stripped elsewhere, or payload-only logger used. | Check client setup, logger type, security ordering. |
| Header present yet `MustUnderstand` Fault occurs | Receiver does not process mandatory Header. | Check QName, role/actor, `mustUnderstand`, registered processors. |
| WSDL GET works, no logs on GET | Interceptors run on SOAP endpoint dispatch, not WSDL GET. | Distinguish contract GET from SOAP POST. |
| Empty Body logged under Axiom streaming | Payload already consumed by another reader; `payloadCaching=false`. | Check message factory and mapping/validation/logging chain. |
| Logs missing attachment bytes | Envelope XML excludes full MIME binary parts. | Use attachment diagnostics without dumping raw binaries. |
| Latency rises when logging enabled | XML serialization, String buffers, I/O/appender backlog. | Benchmark heap, GC, p95/p99, queues, log bytes. |
| Duplicate logs emitted | `MessageTracing`, `PayloadLogging`, and Envelope logging all enabled. | Pick one tool matching your goal; narrow debug scope. |
| Logs contain secrets | Full Envelope dumped without masking/policy. | Disable immediately where prohibited, handle incident, switch to metadata. |
| Correlation IDs mix across requests | ID held in singleton field or uncleaned MDC. | Use `MessageContext`/scope and clean context properly. |

### 12.1. Ordered Debugging Workflow

1. Verify actual SOAP URL from `soap:address`, HTTP status, and WSDL SOAP version.
2. Verify debug profile/config and the interceptor's logger category.
3. Confirm client requests traverse gateway/servlet.
4. Compare XML Envelope, namespaces, and `@PayloadRoot`; remember unmapped requests may skip interceptors.
5. Check validation/security interceptors, order, `handleRequest` outcomes, and Fault resolvers.
6. Once a response exists, inspect SOAP Body or Fault and correlation ID.
7. If Axiom/streaming is enabled, confirm no logging step consumes the payload before JAXB.
8. To debug transport/TLS or MIME attachments, use dedicated tools with synthetic data and proper access controls.

A common mistake is seeing "no Envelope log on the server" and immediately concluding **the client never sent the HTTP request**. That conclusion is premature: the request may have been rejected by a proxy, parser, servlet mapping, or endpoint mapping before any interceptor ran.

## 13. Case Studies

### Case A — Missing WS-Security Header

A client sends an XSD-valid `CreateOrderRequest` Body, yet the server returns a SOAP Fault because no UsernameToken was found. The team enabled `PayloadLoggingInterceptor` and sees only the Body.

**Suggested Answer:** `PayloadLoggingInterceptor` does not display full Headers. Check metadata/security outcomes first; if needed, enable Envelope logging in a test environment with synthetic tokens to verify the Header is generated with the right QName. Never turn on full Envelope logging on production traffic carrying real credentials.

### Case B — Interceptor Misses Wrong-Namespace Request

A client sends `{urn:example:orders:v2}CreateOrderRequest` while only a v1 endpoint mapping exists. HTTP transport logs show the POST, yet `SoapEnvelopeLoggingInterceptor` logs no XML.

**Answer:** Endpoint interceptors belong to the endpoint pipeline; if mapping fails beforehand, callbacks may not execute. Inspect endpoint mapping logs/`MessageTracing` in an appropriate environment and test raw XML to verify namespaces.

### Case C — SOAP Fault Returned, No Success Response Log

A business service throws an exception; the server generates `soap:Fault`. `handleFault` runs instead of `handleResponse`.

**Answer:** Verify `setLogFault(true)` and logging backend filters. Never assume Faults appear on the same channel as normal responses. If an error occurred before a SOAP message was created, no Fault log may exist at all.

### Case D — Envelope Logging Breaks JAXB When Axiom Caching Is Off

An application configures `AxiomSoapMessageFactory#setPayloadCaching(false)` and routes by SOAPAction. Before enabling the logger, the JAXB endpoint worked; afterward, the unmarshaller reports an empty payload.

**Answer:** Envelope logging likely consumed the stream. Turn off full Envelope logging, enable caching, or redesign so consumers do not re-read the stream—never disable XSD validation and WS-Security just to keep logging working. Re-test requests, responses, and Faults.

### Case E — Audit Team Requests Full Payment SOAP Body Logging

Operations wants to store full Bodies and WS-Security Headers in centralized logs for easier troubleshooting.

**Answer:** Evaluate data and security policies first; never treat "log everything" as the default. Usually storing metadata—correlation ID, operation, outcome, Fault category, and masked transaction ID—is sufficient. If XML retention is genuinely required, enforce QName-based redaction, encryption, retention caps, RBAC, volume limits, and access audits. Never turn log backends into uncontrolled stores of credentials or sensitive data.

## 14. Environment-Specific Logging Decisions

Debugging needs differ across local, integration testing, staging, and production. Clear policies prevent development defaults from shipping to enterprise services.

| Environment | Preferred Logging Approach | When to Consider Envelope Logging? |
| --- | --- | --- |
| Local with synthetic XML | Full Payload/Envelope XML when needed. | Enable via dedicated profile; synthetic data only. |
| Integration test / CI | Test assertions, metadata, bounded capture. | Enable in targeted tests checking Headers, Faults, or namespaces. |
| Staging | Structured metadata, correlation/trace IDs, security outcomes. | Only when authorized, masked/synthetic data, short duration. |
| Production | Request/trace ID, operation, latency, outcome, Fault category. | Approval-gated exception, narrow scope, audited access, strict retention. |
| Security incident | Categorized security events, permitted metadata. | Never reflexively enable full dumps; follow incident response process. |

In production, **turning on logging is a sensitive operational change**. It alters not just verbosity, but data collection volume, stored copies, and resource usage.

### 14.1. Safe Debug Activation Checklist

Before enabling `SoapEnvelopeLoggingInterceptor`:

1. Confirm a **concrete technical goal**, e.g., verifying a SOAP Header QName in a contract test.
2. Ensure the environment uses **synthetic or approved data**. Never place real credentials in fixtures.
3. Verify your Spring-WS version supports the class, setters, and active message factory.
4. Enable via an explicitly scoped profile/config flag, **disabled by default**.
5. Identify logger category, level, appenders, destination, and log read permissions.
6. With WS-Security, assess exposure risk for UsernameTokens, BinarySecurityTokens, assertions, signatures, and decrypted plaintext.
7. Set request/attachment size limits, timeouts, and log volume caps if needed.
8. Confirm XSD validation, SOAP Fault handling, JAXB, and Axiom streaming remain intact.
9. Rely on correlation IDs and **filtered logs** rather than keeping SOAP XML indefinitely.
10. Plan how to **disable debug logging and purge generated records** after diagnosis.

Whenever the full Envelope is unnecessary, prefer metadata logging or targeted test assertions on selected XML parts. **Never build a debug toggle that is easy to turn on without an explicit turn-off and cleanup procedure.**

### 14.2. Verification Checklist When Disabling Logging

After finishing diagnosis, confirm:

- The `soap-envelope-debug` profile is no longer active in the target environment.
- `SoapEnvelopeLoggingInterceptor` is no longer registered, or flags/log levels are disabled per policy.
- `MessageTracing` `TRACE` or transport raw-body loggers are likewise not capturing full messages.
- The application still handles normal requests, SOAP Faults, and WS-Security as before.
- No sidecar/gateway/pipeline continues copying Envelopes outside intended scope.
- Generated diagnostic logs are handled under retention and data-disposal policies.

## 15. Mini Case Study: Payment Failure After Adding a Correlation Header

An existing Spring-WS `OrdersService` runs on SOAP 1.1. After adding a custom `CorrelationId` to the SOAP Header, a .NET client receives a `MustUnderstand` SOAP Fault. The development team plans to enable `SoapEnvelopeLoggingInterceptor` in production to inspect every request. Walk through the investigation step by step:

**Step 1 — Form Hypotheses.** The Header may specify `soap:mustUnderstand="1"` while the receiver has no processor supporting that QName/role. Or the WSDL and runtime disagree on the contract. A tracking `CorrelationId` may not even require `mustUnderstand`.

**Step 2 — Reproduce with Synthetic Data.** In integration, send two requests with identical payloads: one with a valid correlation header without `mustUnderstand` and one with `mustUnderstand` set. Verify Fault codes, Header inside the Envelope, endpoint mapping, and interceptor ordering.

**Step 3 — Choose Tools.** Enable Envelope logging in a test profile if Header inspection is needed. Meanwhile, inspect WSDL `soap:header`, WS-Addressing/WS-Security policies, and SOAP processors. Never print headers containing real tokens.

**Step 4 — Fix per Contract.** If the correlation header does not require mandatory SOAP processing semantics, adjust header construction accordingly and align with partners. If mandatory, implement the processor and `mustUnderstand` handling on both sides per contract.

**Step 5 — Regression Test.** Test normal request/response, Faults on invalid headers, response correlation, WS-Security, and .NET + Java clients; then disable the Envelope logging profile and keep metadata logs.

A **SOAP Envelope** issue was resolved through QName/role/contract checks; logging served purely as an observational aid, not the enforcer of SOAP semantics.

## 16. Review Questions

1. How does `SoapEnvelopeLoggingInterceptor` differ from `PayloadLoggingInterceptor` in logging scope?
2. Why can a request appear in HTTP access logs yet produce zero logs from `SoapEnvelopeLoggingInterceptor`?
3. Which execution paths do `handleResponse` and `handleFault` serve?
4. Does SOAP Envelope logging capture all HTTP headers and raw MIME attachment bytes? Why or why not?
5. Why do `wsse:PasswordDigest`, `BinarySecurityToken`, and SAML assertions still require protection?
6. Why must you never mutate a signed `SoapMessage` to redact data before logging?
7. With Axiom `payloadCaching=false`, what error can Envelope logging cause for JAXB adapters?
8. Why does enabling an async appender fail to solve heap and PII concerns?
9. How does Spring-WS `MessageTracing` differ from a server `EndpointInterceptor`?
10. When is metadata logging with correlation ID, SOAPAction presence, and Fault category preferable to a full XML dump?
11. Is an HTTP 502 from a proxy guaranteed to enter `handleFault`?
12. In contract-first development, what tests verify that logging does not alter XSD validation or WS-Security behavior?

## 17. Final Checklist

| Question | Sign of Completion |
| --- | --- |
| Right tool chosen? | Use Envelope logging only when SOAP Header + Body are needed, not confused with payload-only or HTTP transport. |
| Interceptor on the right side? | `SoapEnvelopeLoggingInterceptor` is a server `EndpointInterceptor`; clients use separate mechanisms. |
| Know where it runs in the pipeline? | Understand parsers, endpoint mapping, validation/security, and callbacks that can prevent execution. |
| Request/response/Fault configured? | Flags and logger levels match needs and are verified at runtime. |
| Debug profile safe? | Disabled by default; enabled only in permitted environments/scopes. |
| XSD/WSDL untouched? | Logging never alters QNames, operations, bindings, Headers, or Bodies. |
| Credentials protected? | Never store WS-Security tokens, private data, or PII against policy. |
| Signatures preserved? | Never mutate signed content to redact; test the security stack independently. |
| Correlation/trace metadata logged? | Log validated IDs without relying on raw XML to trace every request. |
| Resources bounded? | Request/attachment size, log volume, queues, heap, and retention are controlled. |
| Streaming compatible? | Loggers never consume payloads under Axiom non-caching mode. |
| SOAP Faults classified properly? | Fault messages distinguished from HTTP/TLS/proxy failures. |
| Thoroughly tested? | Tests cover success, Faults, invalid XML, missing endpoints, SOAP versions, security, and concurrency. |
| Way to turn off debug? | Post-diagnosis verification and retention cleanup enforced. |

### Key Takeaways

- **`SoapEnvelopeLoggingInterceptor` logs SOAP Envelopes on the server side** when requests, responses, or Faults pass through eligible callbacks. An Envelope covers **SOAP Header + Body**; it is not equivalent to raw HTTP requests or full MIME attachments.
- **`PayloadLoggingInterceptor` targets only the payload**, while `MessageTracing` and client/transport tracing are distinct tools. Pick based on diagnostic need rather than enabling everything.
- **Absence of Envelope logs does not prove the client never sent a request**: the request may have failed prior to endpoint mapping or at a proxy/parser.
- **Full Envelope logging carries major security risk**: WS-Security Headers, business data, and Fault details can contain secrets or PII. Prefer structured metadata logging in production.
- **Logging does not validate XSDs, verify WS-Security, or fix SOAP Faults.** Those belong to validators, security interceptors, exception resolvers, and the SOAP runtime.
- **Axiom streaming and logging must be tested together**: reading/serializing an Envelope can consume the stream before JAXB adapters or inflate memory overhead.
- **A reliable Spring-WS integration workflow** tests WSDL/XSD, JAXB endpoints/clients, SOAP Envelopes, Headers, interceptors, WS-Security, SOAP Faults, and HTTP transport—and turns raw message logging off once diagnosis completes.
