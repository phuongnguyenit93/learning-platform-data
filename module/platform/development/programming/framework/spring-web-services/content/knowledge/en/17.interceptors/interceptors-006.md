# PayloadLoggingInterceptor and Payload Content Logging

When a SOAP service integrated with a partner encounters an error like "the request was sent properly, yet the server returned a Fault," developers often want to inspect **the actual XML passing through Spring Web Services**. `PayloadLoggingInterceptor` helps observe the **XML payload** processed by Spring-WS. However, logging the contents of a SOAP Body can expose identifiers, customer data, order details, or business fields normally protected by TLS/WS-Security. An interceptor helpful in development can become a security vulnerability or performance bottleneck when enabled indiscriminately in production.

This lesson belongs to the **Interceptors** chapter of the **SPRING_WEB_SERVICES** module. Within a **contract-first** workflow, teams design XSD/WSDL, generate JAXB, build `@Endpoint` and `WebServiceTemplate`, and verify SOAP Faults, interceptors, XML security, WS-Security, and certificates. **Payload logging** fits into that picture as an **observability/diagnostic tool**, not as an XSD validator, signature verifier, or contract enforcer.

Focus: what part of the message `PayloadLoggingInterceptor` actually sees, when callbacks run, how to configure it in Spring-WS, how to avoid logging sensitive data, and an alternative **metadata-only logging** strategy for safe operations.

> Principle: **do not enable full SOAP payload logging in production just to "make debugging easier."** Log controlled metadata first; capture bounded payloads with strict access controls and clear retention limits only when an incident procedure genuinely requires it.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish `PayloadLoggingInterceptor`, `SoapEnvelopeLoggingInterceptor`, Spring-WS message tracing, HTTP access logs, and application logs.
- Configure `PayloadLoggingInterceptor` in the `EndpointInterceptor` chain via `WsConfigurer` and activate it only under an appropriate diagnostic profile.
- Understand the three cases **request**, **response**, and **SOAP Fault**, along with failure paths that may bypass endpoint interceptors.
- Explain why payload logging **does not** by default log HTTP headers, SOAP Headers, or the entire Envelope.
- Identify risks involving PII, business secrets, tokens appearing in the Body, log storage, correlation IDs, and XML Signatures.
- Select logging strategies based on **sensitivity level**, **diagnostic objective**, and **performance budget**.
- Build an alternative interceptor that logs metadata only without serializing raw payloads.
- Design tests verifying that loggers do not leak sensitive data, do not corrupt SOAP messages, and do not mix state across requests.

## 2. What Is the Payload in a SOAP Message?

A SOAP 1.1 request looks like:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:v1"
    xmlns:ctx="urn:example:context:v1">
    <soap:Header>
        <ctx:CorrelationId>corr-101</ctx:CorrelationId>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderStatusRequest>
            <ord:orderId>ORD-1001</ord:orderId>
        </ord:GetOrderStatusRequest>
    </soap:Body>
</soap:Envelope>
```

Here, the **SOAP Envelope** encompasses Header and Body, whereas the **payload** usually refers only to **the first business element inside the SOAP Body**:

```xml
<ord:GetOrderStatusRequest xmlns:ord="urn:example:order:v1">
    <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderStatusRequest>
```

`PayloadLoggingInterceptor` focuses on logging that payload from the SOAP message's XML source. It is **not a full HTTP request capturer** and is not the standard way to inspect `ctx:CorrelationId` in the SOAP Header or HTTP `SOAPAction`.

### 2.1. Comparing Logging Scopes

| Mechanism | Primary Observed Data | Key Caveats |
|---|---|---|
| **`PayloadLoggingInterceptor`** | XML payload in SOAP Body via server callbacks | Can contain PII/business data; usually excludes SOAP Headers |
| **`SoapEnvelopeLoggingInterceptor`** | Broader SOAP Envelope, including Header/Body | Much higher risk of exposing WS-Security tokens, signatures, and sensitive headers |
| **Spring-WS message tracing** | Messages via framework tracing loggers | Detail depends on log level, config, and version; verify actual output |
| **HTTP access logs** | URL, method, status, duration, network address | Does not understand payload QNames or SOAP Fault details |
| **Business application logs** | Operation, correlation ID, status codes, duration | Should use normalized, bounded, filtered data |
| **Gateway/proxy logs** | Transport behavior, TLS, authentication, routing | May miss failures at other layers; governed by separate access controls |

Do not enable all of these logs simultaneously at maximum verbosity without identifying **which data is duplicated** and who has read access.

### 2.2. Payload QName Remains the Contract Anchor

In a **contract-first** system, XSD declares global elements, WSDL `wsdl:part/@element` references that QName, and `@PayloadRoot` typically resolves endpoints by the payload's QName.

```text
XSD:  {urn:example:order:v1}GetOrderStatusRequest
WSDL: part element="ord:GetOrderStatusRequest"
SOAP: Body contains ord:GetOrderStatusRequest
Java: @PayloadRoot(namespace="urn:example:order:v1",
                   localPart="GetOrderStatusRequest")
```

The prefix `ord` can change to `x` or use a default namespace without **changing the QName**. Therefore, never compare raw logged XML by prefix strings and conclude a client broke the contract; use namespace-aware XML parsers, QName matchers, or XSD validation.

## 3. Sample Contract for Observing Requests and Responses

A condensed XSD `orders-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:order:v1"
    xmlns:ord="urn:example:order:v1"
    elementFormDefault="qualified">

    <xs:element name="GetOrderStatusRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderStatusResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
                <xs:element name="customerEmail" type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Sample request payload:

```xml
<ord:GetOrderStatusRequest xmlns:ord="urn:example:order:v1">
    <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderStatusRequest>
```

Sample response:

```xml
<ord:GetOrderStatusResponse xmlns:ord="urn:example:order:v1">
    <ord:orderId>ORD-1001</ord:orderId>
    <ord:status>SHIPPED</ord:status>
    <ord:customerEmail>private@example.org</ord:customerEmail>
</ord:GetOrderStatusResponse>
```

The `customerEmail` field is **synthetic data illustrating risk**. In production logs, even when a client is authorized to receive this value in the SOAP response, the logging system must enforce its own policy: operations staff or log-platform vendors **do not automatically have permission** to view all customer data.

The WSDL binds global elements to an operation's input/output. Adding a logging interceptor **does not alter the WSDL, change QNames, or validate schemas**.

## 4. Where Does `PayloadLoggingInterceptor` Sit in the Spring-WS Flow?

In a Spring-WS server using an HTTP servlet:

```mermaid
flowchart TD
    C["SOAP client"] --> H["HTTP/TLS and security filters"]
    H --> S["MessageDispatcherServlet / MessageFactory"]
    S --> M["Endpoint mapping"]
    M --> I["EndpointInterceptor chain"]
    I --> P["PayloadLoggingInterceptor"]
    I --> V["PayloadValidatingInterceptor"]
    I --> W["WS-Security interceptor if configured"]
    I --> E["@Endpoint / JAXB adapter"]
    E --> B["Business service"]
    B --> E
    E --> I
    I --> S
    S --> C
```

This diagram shows **possible responsibilities**, not a guaranteed ordering among security, validation, and logging. Actual ordering depends on interceptor configuration, Spring-WS version, and registered hooks.

`PayloadLoggingInterceptor` is a **server-side `EndpointInterceptor`**. It is normally registered via the endpoint interceptor chain configuration and runs after Spring-WS has located an eligible endpoint. Thus:

- **Valid SOAP, mapping succeeds:** the interceptor gets to log requests and responses/Faults per config.
- **HTTP 401/403 or TLS handshake fails:** the SOAP dispatcher may never receive the message; endpoint interceptors do not run.
- **Malformed XML or wrong Envelope version:** parser/message factory may fail prior to endpoint mapping.
- **Payload root QName matches no endpoint:** the endpoint-bound interceptor chain may not be called.
- **An earlier interceptor blocks the request:** downstream interceptors may not receive normal callbacks.

Consequently, never treat `PayloadLoggingInterceptor` logs as a **complete record of every request arriving at the network port**. To count early-rejected requests, use safe HTTP/gateway/transport metrics and logging at earlier points.

## 5. Request, Response, Fault, and Completion Callbacks

An `EndpointInterceptor` in Spring-WS participates in these phases:

```java
boolean handleRequest(MessageContext context, Object endpoint);
boolean handleResponse(MessageContext context, Object endpoint);
boolean handleFault(MessageContext context, Object endpoint);
void afterCompletion(
    MessageContext context,
    Object endpoint,
    Exception exception
);
```

These methods are **abbreviated signatures** to illustrate lifecycle; specific implementations/interfaces declare `throws Exception` depending on version.

| Callback | When Is It Meaningful? | What Is Typically Observed |
|---|---|---|
| `handleRequest` | Request entered the applied interceptor chain | Payload QName, filtered request ID, start time |
| `handleResponse` | Normal response path | Response QName, success status |
| `handleFault` | SOAP Fault handling path | Fault type, normalized application error code |
| `afterCompletion` | Cleanup/timing after endpoint-related processing | Latency, outcome, releasing context if any |

Callbacks do not automatically fire together for **every** network request. Exceptions in parsers, transport, security filters, or prior to endpoint selection can take different paths. Returning `false` or throwing in `handleRequest` alters subsequent callbacks; never rely on `afterCompletion` as the sole cleanup point for data created by an HTTP-layer filter.

### 5.1. Configuring the Logger and Callbacks Does Not Guarantee Output Appears

Even with `setLogRequest(true)`, you also need:

- The interceptor actually **registered** in the active chain.
- A request **reaching the endpoint** and traversing that callback.
- The logging backend **permitting the log level** and category.
- Appenders/collectors not filtering or dropping the lines.
- XML content having a readable payload under the message factory/transformer.
- Security policies allowing that logging in the running environment.

If any of these conditions fails, "not seeing payload log lines" is insufficient to conclude the server never received the request.

## 6. Configuring `PayloadLoggingInterceptor` via `WsConfigurer`

In the Spring Web Services stack, the typical class is:

```java
import org.springframework.ws.server.endpoint.interceptor.PayloadLoggingInterceptor;
```

A typical configuration for a **controlled diagnostic** environment:

```java
package org.example.orders.config;

import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.interceptor.PayloadLoggingInterceptor;

@Configuration
@Profile("soap-payload-diagnostics")
public class SoapPayloadLoggingConfiguration implements WsConfigurer {

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        PayloadLoggingInterceptor logging =
            new PayloadLoggingInterceptor();

        logging.setLogRequest(true);
        logging.setLogResponse(true);
        logging.setLogFault(false);

        interceptors.add(logging);
    }
}
```

Explanation:

1. `WsConfigurer` provides the `addInterceptors` hook to register interceptors with annotation-configured Spring-WS infrastructure.
2. `@Profile("soap-payload-diagnostics")` activates this config only when that profile is **deliberately enabled**. This is a scope-control example, not a built-in Spring profile name.
3. `setLogRequest(true)` enables request payload logging; `setLogResponse(true)` enables normal response payload logging.
4. `setLogFault(false)` illustrates **disabling full Fault payload logging** in this diagnostic mode. Adjust for isolated testing, but avoid logging raw Faults in production by default.
5. Register the interceptor **once** in the right configuration; avoid duplicate registration across Java config, XML config, and bean registration in the same chain.
6. Separate `@EnableWs`/Spring-WS infrastructure, servlet or transport, and `@Endpoint`s are still required. Creating a logging config alone **does not** expose a SOAP service.

This code targets Spring-WS versions supporting `setLogRequest`, `setLogResponse`, and `setLogFault`. When using another version, verify the public API of your resolved dependency rather than assuming signatures across generations.

### 6.1. Activate the Profile Only with Authorization

In an isolated test environment:

```properties
spring.profiles.active=soap-payload-diagnostics
```

This property **illustrates one way to activate the profile**; in systems with multiple active profiles, use operational configuration mechanisms that append rather than overwrite existing profiles. More importantly, enforce **log access control**, controlled storage, time bounds, and synthetic data wherever possible.

In production, never allow arbitrary toggling of the payload-logging profile via unchecked environment edits. Diagnostic activation must require approval, narrow scope, and revocation once the incident is resolved.

### 6.2. Do Not Confuse Bean Declaration with Interceptor Registration

The snippet below **only creates a bean**; Spring-WS does not automatically insert it into endpoint interceptor chains:

```java
@Bean
public PayloadLoggingInterceptor payloadLoggingInterceptor() {
    return new PayloadLoggingInterceptor();
}
```

To ensure endpoints use it, **register it via `WsConfigurer`** or your stack's equivalent mechanism. Declaring a `@Bean` and adding that exact bean via `addInterceptors` is valid, provided it is added **once**. Never assume every `EndpointInterceptor` bean automatically applies to every endpoint.

## 7. What Does Payload Logging Show, and What Does It Omit?

Given the request in section 2 and response in section 3, logged content pertains to the payloads:

```xml
<ord:GetOrderStatusRequest xmlns:ord="urn:example:order:v1">
    <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderStatusRequest>
```

```xml
<ord:GetOrderStatusResponse xmlns:ord="urn:example:order:v1">
    <ord:orderId>ORD-1001</ord:orderId>
    <ord:status>SHIPPED</ord:status>
    <ord:customerEmail>private@example.org</ord:customerEmail>
</ord:GetOrderStatusResponse>
```

This shows the **data shape**, not a verbatim Spring-WS log line: text formatting, XML prefixes, whitespace, log level, and logger category depend on version, serializer, and configuration.

**Do not expect** the payload interceptor to print:

- HTTP `Authorization`, cookies, TLS certificates, or the `SOAPAction` header.
- SOAP `Header` elements such as `wsse:Security`, `wsa:Action`, or correlation IDs outside the Body.
- Full HTTP status lines, proxy headers, or connection metadata.
- XML elements absent from the message.
- Data prior to an XML parser/transport failure.
- Whether "data was authenticated" or "XSD-valid"—logging is purely observational.

To inspect SOAP Headers during diagnostics, use dedicated tools or inspect headers via `SoapMessage.getSoapHeader()`, treating them as **sensitive paths**, especially with WS-Security. `SoapEnvelopeLoggingInterceptor` captures a wider envelope and carries far greater risk of leaking credentials/tokens; never enable it casually.

## 8. Is Logging SOAP Faults Different from Logging Responses?

SOAP Faults also reside in the SOAP Body, yet follow a dedicated protocol structure. SOAP 1.1 example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid order identifier</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

In SOAP 1.2, Faults use `Code`, `Reason`, and `Detail` in the SOAP 1.2 namespace rather than the SOAP 1.1 layout.

### 8.1. Paths That Create Faults

| Failure | Likely Origin | Guaranteed Visible to Payload Interceptor? |
|---|---|---|
| Business throws exception; resolver creates SOAP Fault | After endpoint selection | Possibly, depending on chain and `handleFault` config |
| `PayloadValidatingInterceptor` rejects XSD-invalid request | Inside endpoint interceptor chain | Depends on order/short-circuiting and callbacks |
| No endpoint for root QName | Endpoint mapping | **Not guaranteed**; may not have entered chain |
| Non-well-formed XML | XML parser/message factory | Usually before endpoint interceptors |
| SOAP version mismatch | SOAP protocol/message factory | Can fail before callbacks |
| Invalid WS-Security token/signature | Security interceptor or earlier security layer | Depends on order and policy |
| HTTP auth/TLS failure | Transport/security filter | Not guaranteed to have a SOAP message or callback |

Distinguish **SOAP Faults built as messages** from **exceptions or HTTP errors that never produce a SOAP Fault**. Setting `setLogFault(true)` does not mean every server error automatically has Fault XML to print.

### 8.2. Why Not Log Raw Fault Details?

Fault details sometimes contain:

- Invalid field values submitted by users, which may be PII.
- Business details such as customer IDs, contract numbers, or credit limits.
- Exception messages or backend system details.
- Information the API may return to an authorized client that the log pipeline is prohibited from storing.

In production, prefer logging **normalized error codes**, **operation**, **sanitized correlation IDs**, and **processing duration** instead of raw `faultstring`/`detail`. Also ensure logging interceptors never accidentally mutate Faults or swallow exceptions and break HTTP/SOAP behavior.

## 9. Log Levels, Logger Categories, and Log Collectors

`PayloadLoggingInterceptor` relies on the application's logging framework and backend. To observe output reliably, verify:

1. Whether the interceptor is registered in Spring-WS.
2. Which logger name/category the instance uses, including custom config if supported by your version.
3. The log level emitted by the interceptor vs. the minimum level allowed by app/collector config.
4. Whether appenders write to console, file, or a centralized system.
5. **Content filtering**, retention, access control, and encryption-at-rest policies at the log store.

A sample properties setting for controlled testing might configure the class namespace category:

```properties
logging.level.org.springframework.ws.server.endpoint.interceptor=DEBUG
```

**Warning:** this setting does not guarantee every Spring-WS version emits raw payloads at `DEBUG`; verify the actual implementation, emitted log level, and category. Make logging changes in **test environments with synthetic data**, never by turning all of Spring-WS to `TRACE` in production to hunt for messages.

### Why Is Console Logging Also Data Storage?

In container/cloud environments, stdout is typically shipped by an agent to centralized log aggregation. A single XML line printed to the console can be:

- Replicated across multiple observability systems.
- Retained far longer than the actual SOAP message.
- Searched and downloaded by many roles.
- Copied into alerts, tickets, or broad-access support tools.
- Persisted inside snapshots, backups, or analytics pipelines.

Therefore, **"only logging for debug" does not keep data confined to a developer's machine**. Apply data minimization, RBAC, encryption, retention limits, and deletion policies.

## 10. Why Is Raw Payload Logging a Security Risk?

Even though `PayloadLoggingInterceptor` does not actively dump `wsse:Security` from Headers, the Body itself can hold highly sensitive data:

| Data Category | Example in SOAP Body | Risk if Logged Raw |
|---|---|---|
| Identifiers | Order numbers, customer IDs, contract IDs | Cross-user data correlation |
| PII | Email, phone number, shipping address | Personal data exposure |
| Financial | Account numbers, payment details, balances | Fraud / compliance exposure |
| Business records | Request content, contract text | Trade secret exposure |
| Misplaced tokens | Session tokens, one-time codes inside Body | Credential leakage |
| Files/attachments | Binary/MTOM data or referenced contents | Volume explosion and data risk |
| Fault details | Bad field values, exception messages | Input or internal system exposure |

**TLS does not protect logs after SOAP messages are decrypted on the server.** With WS-Security XML Encryption, interceptor order determines whether logs see ciphertext or decrypted plaintext; **never** assume "we use WS-Security" makes raw logging safe.

Nor does a WS-Security signature render a message non-sensitive. An authenticated message can still contain data that must not be retained long-term.

### 10.1. Risks of Logging Before Authentication

When logging XML from requests whose identity/signature has not yet been verified:

- Callers can craft huge payloads to flood logs.
- Control characters/newlines can forge or disrupt log entries if the backend handles them unsafely.
- Spoofed payloads can mislead observability systems about which partner sent a request.
- Early raw XML logging may force re-parsing/transforming an untrusted document.

When pre-auth logging is required, restrict it to **transport metadata**, sizes, timestamps, rejection outcomes, and format-validated values. Never use client-supplied `sourceSystem` or `tenantId` to identify callers in security logs.

## 11. Environment-Based Logging Policies

Instead of a single global `logPayload=true` flag, define an explicit policy:

| Environment / Situation | Recommendation | Conditions |
|---|---|---|
| Unit/integration tests with fake XML | May enable `PayloadLoggingInterceptor` when needed | Test-only config, zero real data |
| Local developer | Enable temporarily via dedicated profile | Synthetic fixtures, safe local logs, disable after debugging |
| Staging with anonymized data | Temporary, controlled activation | Access control, size caps, short retention |
| Normal production | **Metadata-only** | Never log full payloads/credentials |
| Special production incident | Only consider vetted payload capture | Approval, narrow scope, masking, time limit, and audit |
| Security audit | Log standardized security events | Never store arbitrary secrets/tokens or signed XML |

### 11.1. What Should Be Logged by Default

- Timestamp, service/environment, and a stable event name.
- Operation/endpoint **resolved by the server**, if available.
- Payload QName obtained safely, not verbatim raw XML.
- Length/character-bounded correlation ID, preferably server-generated or normalized.
- Success/Fault outcome as a stable code.
- Processing duration, size/size bucket, and request counts as metrics.
- **Authenticated** caller identity/tenant only if genuinely required and allowed by privacy policy.

### 11.2. What Should Not Be Logged by Default

- Entire SOAP Body, SOAP Header, or Envelope.
- HTTP `Authorization`, cookies, passwords, API keys, private keys, OAuth tokens.
- WS-Security UsernameToken/Nonce/signature values or secrets.
- Email addresses, phone numbers, physical addresses, payment details.
- SOAP Fault details containing raw invalid inputs or stack traces.
- Unbounded copies of identical XML during partner retries.
- XML attachments/MTOM and file contents.

Sometimes regulations require storing **transaction records**. That is an **audit archive** problem with dedicated storage, access control, integrity, and retention policies—never solve it by turning on uncontrolled raw payload loggers.

## 12. Redaction: Not Just Regex Find-and-Replace

If a special workflow requires storing part of an XML payload, a safe solution must understand XML structure:

1. Define an **allowlist** of QNames/fields **permitted** in logs; drop unknown fields by default.
2. Parse using a **namespace-aware** and **hardened** parser; never assume fixed prefixes like `ord`.
3. Bound input size, element count, depth, and processing time; avoid unbounded work just for logging.
4. Operate on an **observability copy**, never mutating the live SOAP message.
5. Mask fields like email, address, account numbers, tokens, and sensitive business content.
6. Bound value lengths, collection item counts, total log characters, and emission rate.
7. Never store a **raw** copy first and redact later; filter **before data reaches the collector**.
8. Maintain regression tests whenever XSD/WSDL changes add new fields.

### 12.1. Why Prefix-Based Regex Fails

Suppose code only replaces:

```text
<ord:customerEmail>...</ord:customerEmail>
```

A partner can validly send:

```xml
<x:customerEmail xmlns:x="urn:example:order:v1">
    private@example.org
</x:customerEmail>
```

or:

```xml
<customerEmail xmlns="urn:example:order:v1">
    private@example.org
</customerEmail>
```

All three share the exact same QName, yet a regex matching `<ord:customerEmail>` misses the other two. The log still leaks data even though SOAP processing works normally.

**Better strategy:** match fields to redact by expanded QName `{urn:example:order:v1}customerEmail` on a safely parsed XML tree, or build a **log event from selected fields** without serializing the entire Body.

### 12.2. Redaction Must Never Break WS-Security

Modifying SOAP XML **before verification or after signing** alters canonicalized octets, invalidates signatures, or corrupts business values. Therefore:

- Redact **a logging copy**, never the message being sent/received.
- Never write an interceptor that "strips sensitive nodes from the request" before passing that same request to the endpoint.
- Never assume changing prefixes while keeping the QName leaves **XML Signatures valid**; signatures/canonicalization can be sensitive to namespace declarations.
- Let WS-Security/WSS4J handle verification, decryption, and policy; the logger is not a security layer.
- If a logging utility reads a streaming `Source`, verify payload caching/replay support; never consume the stream before JAXB unmarshalling.

A metadata-only event logger is usually far simpler and more reliable than a hastily written XML redactor.

## 13. Building a Metadata-Only Interceptor for Production

Services handling routine SOAP traffic should use an interceptor that **never copies raw XML into logs**. The example below logs lifecycle events and stores the start timestamp per **dispatch** inside `MessageContext` instead of a mutable instance field:

```java
package org.example.orders.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public final class SoapMetadataLoggingInterceptor
        implements EndpointInterceptor {

    private static final Logger LOG =
        LoggerFactory.getLogger(SoapMetadataLoggingInterceptor.class);

    private static final String START_KEY =
        "app.soap.logging.startedNanos";

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {

        context.setProperty(START_KEY, System.nanoTime());
        LOG.info("soap_request_received");
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {

        LOG.info("soap_response_sent");
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {

        LOG.warn("soap_fault_sent");
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context,
            Object endpoint,
            Exception ex) {

        Object value = context.getProperty(START_KEY);
        if (value instanceof Long started) {
            long durationNanos = System.nanoTime() - started;
            long durationMillis =
                java.util.concurrent.TimeUnit.NANOSECONDS
                    .toMillis(durationNanos);

            LOG.info("soap_dispatch_completed durationMs={} failed={}",
                durationMillis, ex != null);
        }
    }
}
```

This Java 17 example sits at the **server extension point**; exact `afterCompletion` timing still depends on the chain. It deliberately **avoids** printing `SoapMessage`, payloads, tokens, `endpoint.toString()`, or exception messages. To log the exact operation, obtain it from server-resolved mapping/metadata via an appropriate API or attach a stable operation code in the service—never pull arbitrary untrusted text from XML.

### 13.1. Why Is This Approach Safer?

- No `currentRequest` or `lastPayload` field overwritten by concurrent requests.
- Each request stores its timestamp in its **own `MessageContext`**.
- Logs only simple event names, latency, and outcome.
- Zero second XML serialization just for logging.
- Minimizes PII exposure and is independent of serializer prefix choices.
- Pairs cleanly with metrics/tracing to count requests and errors.

Still, even metadata needs policies. A correlation ID read from a SOAP Header must be bounded and sanitized; never treat it as an authenticated identity. If adding a tenant ID, use the post-authentication/authorization value rather than an unverified `tenantHint` from raw XML.

### 13.2. Registering the Interceptor in `WsConfigurer`

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
public class ObservabilityConfiguration implements WsConfigurer {

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        interceptors.add(new SoapMetadataLoggingInterceptor());
    }
}
```

This **production approach** is separate from the `@Profile("soap-payload-diagnostics")` config. If both are active simultaneously, `PayloadLoggingInterceptor` will still log raw payloads; deployment policies must ensure the diagnostic profile **cannot be enabled outside permitted environments**.

This snippet shows registering an interceptor without singleton state. In real projects, declare the interceptor as a bean in a separate configuration if constructor dependencies are needed, while still registering it **once** in the chain.

## 14. Comparison with SOAP Client Interceptors

`PayloadLoggingInterceptor` in this chapter lives under `org.springframework.ws.server.endpoint.interceptor` and serves as a **server endpoint interceptor**.

`WebServiceTemplate` clients use a separate mechanism: `org.springframework.ws.client.support.interceptor.ClientInterceptor`. The two interfaces have **different callback signatures**; you cannot attach a server `PayloadLoggingInterceptor` directly to a client interceptor array.

On the client side, the flow typically runs:

```text
Business code / WebServiceTemplate
    -> marshal JAXB request
    -> client interceptor / callback
    -> HTTP/TLS + WS-Security transport
    -> SOAP server
    <- SOAP response / Fault
    -> client interceptor / fault resolver
    -> unmarshal to Java
```

For client diagnostics, you can:

- Use a dedicated **`ClientInterceptor`** under the same no-raw-XML policy.
- Run a mock SOAP server with `MockWebServiceServer` to assert outbound request XML sent by the template instead of logging production XML.
- Enable Spring-WS message tracing in an isolated test environment when raw XML is genuinely needed.
- Inspect SOAPAction, endpoint URI, TLS handshake, timeouts, and security policy at the transport layer.
- Use correlation IDs and standardized event codes to link logs across client and server.

Never conclude a client failed to send a request solely because server `PayloadLoggingInterceptor` logged nothing: the message may have been dropped on the network or rejected at HTTP security, the SOAP parser, or endpoint mapping.

## 15. Interceptor Ordering: Logging, Validation, WS-Security

A server may register multiple interceptors:

```java
@Override
public void addInterceptors(
        java.util.List<EndpointInterceptor> interceptors) {

    interceptors.add(securityInterceptor);
    interceptors.add(validationInterceptor);
    interceptors.add(metadataInterceptor);
}
```

This is **illustrative structural code**: `securityInterceptor`, `validationInterceptor`, and `metadataInterceptor` must be beans/instances configured per real policies. Do not treat this order as a universal formula for every system.

Questions to answer before choosing order:

1. Which security interceptor verifies signatures and decrypts payloads? Does it alter message form before the validator reads it?
2. Does the XSD validator run on **verified plaintext** or on ciphertext/malformed input?
3. Does the logger record metadata only or serialize full XML?
4. If an interceptor returns `false`, which downstream interceptors skip execution?
5. In what order do response and Fault callbacks traverse the chain in your active version?
6. If SOAP signatures are applied outbound, does logging/transformation alter the message before or after signing?

Do not "log before security to see the raw XML" if doing so captures tokens or unauthenticated inputs. Nor assume "logging after security" is automatically safe, because decrypted payloads can be **even more sensitive**.

### 15.1. Logging Raw Payloads Can Impact Performance and Streams

Some SOAP message sources are buffer-backed while others are stream-backed depending on the message factory and transport. Reading XML for logging can:

- Force an extra transform/serialization pass.
- Allocate additional memory proportional to payload size.
- Increase CPU usage, GC pressure, and latency.
- Reprocess namespace declarations and character encodings.
- In custom streaming code, consume the XML source before JAXB processes it.

Framework-provided `PayloadLoggingInterceptor` normally works with framework APIs, whereas adding a **custom logging/redaction interceptor** that reads `Source` directly must be tested thoroughly against your real message factory. **Never assume an arbitrary `Source` can be read multiple times.**

### 15.2. Logging Must Not Alter Business Outcomes

Observability interceptors should produce zero side effects:

- Never modify QNames, XML Bodies, or SOAP Headers.
- Never add or remove elements inside messages undergoing signature verification.
- Never alter schema validation behavior depending on whether logging is enabled.
- Never turn a normal response into a Fault just because a log collector is unavailable.
- Never block SOAP requests indefinitely when the log backend slows down.
- Never hold mutable request data in instance fields across threads.

If logging fails due to transformer/IO/collector issues, follow a clear operational policy: record the logging error safely while preserving business integrity where permitted. For legally mandated auditing, design dedicated transactional/audit trails rather than mixing them with debug payload loggers.

## 16. Size Limits, Rate Limits, and DoS Resistance

In production, a SOAP request may contain thousands of repeated elements or large attachments. If full payloads are logged, a single anomalous request can produce megabytes of logs, multiple RAM copies, and high storage costs.

| Risk | Manifestation | Mitigation |
|---|---|---|
| Oversized payload | Heap/GC spikes and log volume surge | Enforce request size limits at gateway/server; disable raw logs |
| Repeated requests | Log flooding and collector cost spikes | Rate limiting, metric aggregation, deliberate sampling |
| Deeply nested XML | Heavy CPU/resource use in parser/transformer | XML parser hardening and depth/element limits |
| Attachments/MTOM | Huge binary data or referenced content | Log size/content-type metadata only, never file bytes |
| Synchronous logging | Latency spikes when disk/collector slows | Asynchronous backend with bounded queue and explicit drop policy |
| Mass error bursts | Fault logging explosion | Log stable error codes + counts, not full `detail` |
| Fake payloads with newlines/log text | Log forging or noisy alerts | Structured fields, input validation/sanitization |
| Long retention | Sensitive data outlives operational need | TTL, RBAC, encryption, deletion policies |

**Sampling alone does not solve privacy.** If 1% of payloads are logged and each still contains payment details, those records remain sensitive data requiring protection. Prefer sampling **metadata events** before considering raw XML sampling.

### 16.1. Never Use Raw Logs to Measure Business Volume

Counting orders or latency should rely on defined metrics/counters—such as SOAP calls by operation and outcome—never on counting `PayloadLoggingInterceptor` log lines. One request can emit multiple log lines, while requests failing before the interceptor emit **none**.

## 17. Testing Functionality and Security of Payload Logging

In tests, verify **both that logs appear when intended and do not appear when prohibited**.

| ID | Test Case | Expected Behavior |
|---|---|---|
| P01 | Diagnostic profile enabled, valid request | Interceptor registered and logs request payload in test |
| P02 | Diagnostic profile enabled, valid response | Logs response payload when configured |
| P03 | XML prefix changes while URI/local name stay identical | Endpoint/validator treats it as the same QName |
| P04 | Metadata-only interceptor in normal environment | Logs only events/latency, no XML Body |
| P05 | Two requests with different IDs run concurrently | Events, correlation, and responses do not mix |
| N01 | Diagnostic profile disabled | Zero raw payload logs from this interceptor |
| N02 | Response contains synthetic email `private@example.org` | Production logs **do not contain** that address |
| N03 | SOAP Header contains synthetic UsernameToken | Raw SOAP Header is not logged under normal policy |
| N04 | Root QName matches no endpoint | Do not assume payload interceptor sees the request |
| N05 | Non-well-formed XML | Parser may block before interceptor; safe metrics/errors still recorded |
| N06 | HTTP auth/TLS fails | Do not expect SOAP payload logs |
| N07 | SOAP Fault has sensitive detail | Logs only error code/metadata per policy |
| N08 | Client sends very large payload | Does not exhaust logs/heap; size limits apply |
| N09 | Invalid WS-Security signature | Business service not invoked; no raw secret logged |
| N10 | Both logging configs enabled | Policy not violated by accidentally enabling diagnostic profile |

### 17.1. Testing Endpoints with `MockWebServiceClient`

`MockWebServiceClient` sends payloads into the Spring-WS application context to test endpoints and interceptors without a real HTTP server.

Conceptual test example using the XSD from section 3:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.validPayload;

import org.springframework.context.ApplicationContext;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

StringSource request = new StringSource("""
    <o:GetOrderStatusRequest xmlns:o="urn:example:order:v1">
        <o:orderId>ORD-1001</o:orderId>
    </o:GetOrderStatusRequest>
    """);

client.sendRequest(withPayload(request))
      .andExpect(noFault())
      .andExpect(validPayload(
          new ClassPathResource("xsd/orders-v1.xsd")
      ));
```

This is a **core test snippet**, not a standalone JUnit class: `applicationContext` must come from a Spring test context with XSD, `@Endpoint`, mappers, and business services present. This test only verifies the response has no SOAP Fault and matches the XSD; to verify logs directly, attach/capture a **test logger appender** for your logging backend or verify interceptor configuration.

**Never put real production data inside test fixtures** just to verify logging works. Use synthetic values and clear log appenders/test contexts between cases to avoid cross-test interference.

### 17.2. Testing "No Sensitive Data Logged" Matters More Than Testing Raw Logs

With a production metadata-only setup, return a SOAP response containing synthetic email `private@example.org`, send a request, and assert test appender output:

```text
Expected:
  soap_request_received
  soap_response_sent
  soap_dispatch_completed durationMs=...

Must NOT appear:
  private@example.org
  <ord:GetOrderStatusResponse
  UsernameToken
  Authorization: Bearer
```

This expresses test assertions, not a fixed framework log format. Capture mechanisms vary across logging backends. If masking policies apply to specific fields, test namespace/prefix variants to catch regex gaps.

### 17.3. Integration Testing Over HTTP/TLS

Mock tests do not verify:

- Whether access/gateway logs capture raw bodies.
- TLS/mTLS certificates and HTTP security.
- SOAPAction and binding content types.
- Errors prior to endpoint mapping or parsing.
- Responses/Faults via the real network message factory.
- Interoperability with partners and log backends in the deployment environment.

Run integration tests against a real server using valid/contract-violating requests and proxies if a gateway exists. That confirms logs are not unintentionally duplicated and endpoints still process SOAP properly.

## 18. Troubleshooting: Interceptor Configured Yet No Logs Appear

| Symptom | Common Cause | How to Check |
|---|---|---|
| No payload logs | Profile disabled or `WsConfigurer` not loaded | Check component scan/profile and interceptor list |
| Metadata logs appear but no XML | Production config intentionally avoids raw logs | Confirm policy before enabling diagnostics |
| Valid request produces no logs | Logger category/level filtered or interceptor not in chain | Inspect logging backend config and mapping |
| WSDL loads yet SOAP POST logs nothing | WSDL publication differs from endpoint dispatch | Check servlet mapping, `@PayloadRoot` |
| HTTP 401/403 | HTTP/TLS security blocks before interceptor | Inspect gateway/filter/certificates |
| No endpoint mapping | Root QName has wrong `targetNamespace`/local name | Use namespace-aware parser; compare against XSD/WSDL |
| Request logs appear but response does not | Interceptor chain or `setLogResponse(false)` or processing failure | Check callbacks/outcome and configuration |
| Faults produce no logs | `setLogFault(false)` or Fault occurred before chain | Classify failure stage |
| Logs omit SOAP Headers | Expected behavior of `PayloadLoggingInterceptor` | Do not jump straight to production raw Envelope logging |
| Logged XML uses different prefixes than sample | Serializer chose different namespace prefixes | Compare QNames and validation, not raw strings |
| CPU/GC spikes during debugging | Extra XML serialization, large payloads, slow logger | Disable raw logs, measure latency, apply size/rate limits |
| Emails/tokens appear in logs | Inadequate masking/collector policy | Stop raw logging, quarantine/clean collected logs, review access |
| No logs for malformed requests | Parser failed before endpoint interceptors | Observe errors safely at transport/parser layer |
| Duplicate payload lines | Interceptor registered twice or extra tracing enabled | Audit Java/XML configs and logger levels |

### 18.1. Step-by-Step Debugging Workflow

1. Verify the request reaches the host/port/servlet mapping and is not blocked by TLS/HTTP auth.
2. Inspect the SOAP Envelope and binding version.
3. Read the expanded QName of the payload root and compare with `@PayloadRoot`/WSDL part.
4. Confirm endpoint mapping succeeded; without an endpoint, payload interceptors may not run.
5. Check profiles, `WsConfigurer`, and that the interceptor is registered **once**.
6. Check logger category, level, appenders, and collectors; never blindly set `TRACE` across everything.
7. If request payloads appear without responses, check response/Fault callbacks, validation, and exception resolvers.
8. Validate XML against XSD/JAXB; logging does not replace validation.
9. For security issues, inspect **filtered** WS-Security and transport logs without recording tokens/signatures.
10. Turn diagnostics back off, check retention policies, and clean up generated logs.

## 19. Practice Exercise: Designing an Observability Policy for a SOAP Service

**Context:** A contract-first SOAP service provides `GetOrderStatus`. Requests carry only `orderId`; responses carry `status` and optionally `customerEmail`. The system uses HTTPS/mTLS and WS-Security Signatures for partners needing message-level authentication. The team wants to detect wrong-namespace requests and SOAP Faults in production without ever storing emails or credentials.

### 19.1. Design Requirements

1. In local environments with synthetic data, allow enabling `PayloadLoggingInterceptor` via the `soap-payload-diagnostics` profile.
2. Production must run only `SoapMetadataLoggingInterceptor` by default; raw payload logging must stay off.
3. Log events include resolved operation name, outcome, latency, and a sanitized correlation ID if applicable.
4. Never log `customerEmail`, `wsse:Security`, HTTP `Authorization`, or raw SOAP Fault details.
5. When a request has a wrong QName and matches no endpoint, the system still records error metrics at the appropriate HTTP/dispatcher layer without relying on `PayloadLoggingInterceptor`.
6. When a SOAP Fault occurs, log a normalized fault category/code without exposing raw exception stack traces to clients.
7. Test valid SOAP 1.1 requests, wrong-namespace requests, validation failures, and signature failures.
8. Verify payload logging does not alter XML or break WS-Security signatures.
9. Establish an approval, expiration, and log-cleanup workflow whenever special diagnostics are needed.

### 19.2. Choosing the Right Mechanism for Each Need

| Need | Preferred Mechanism |
|---|---|
| Inspecting payloads during development to verify QName/XSD | `PayloadLoggingInterceptor` in controlled local/test environments |
| Observing production request counts and latency | Metadata-only interceptor + metrics |
| Validating request/response XSDs | `PayloadValidatingInterceptor` |
| Verifying tokens/signatures | WS-Security interceptor and security policy |
| Monitoring URL, TLS, HTTP 401/403 | HTTP/gateway/transport observability |
| Checking SOAP Headers in tests | SOAP-aware matchers/interceptor test fixtures, never production raw logs |
| Verifying client sends the right payload | `MockWebServiceServer` or client integration tests |
| Verifying server processes correctly | `MockWebServiceClient` and HTTP integration tests |
| Storing legally binding transaction audits | Dedicated audit system with access control/retention/integrity |

### 19.3. Self-Check Questions

1. What does `PayloadLoggingInterceptor` primarily log: the full SOAP Envelope, HTTP headers, or the SOAP Body payload?
2. Why should a `soap:Header` containing a WS-Security UsernameToken not be logged verbatim to "investigate errors"?
3. Why might a request rejected with HTTP 401 never appear in this interceptor's logs?
4. If the root QName is wrong, is the endpoint interceptor guaranteed to run?
5. Does `setLogResponse(true)` mean every SOAP Fault is logged?
6. Why does changing prefix `ord` to `x` not necessarily make a request violate the contract?
7. Why does a regex matching `<ord:customerEmail>` fail to guarantee data masking?
8. Should a signed SOAP message have its payload edited directly to strip an email before reaching the endpoint?
9. When production only logs `soap_dispatch_completed durationMs`, how can latency and error rates still be monitored?
10. Do server and client interceptors share the same interface?
11. If enabling payload logging causes a sudden heap spike, which costs should be examined?
12. Does metadata-only logging replace XSD validation, token authentication, or caller authorization?

**Reference Answers:** (1) SOAP Body payload; (2) exposes tokens/signatures and security data; (3) blocked at HTTP before SOAP endpoints; (4) no; (5) no, depends on callbacks/failure points and config; (6) QName still has the same URI/local part; (7) prefixes and default namespaces can vary; (8) no, it can break signatures and contracts; (9) payload-free metrics/structured events; (10) no, server `EndpointInterceptor` differs from client `ClientInterceptor`; (11) extra XML serialization, buffering, GC, slow appenders/collectors; (12) no.

### 19.4. Extended Verification

Run three test passes on the same configuration set:

- **Local diagnostics:** profile enabled, synthetic data; confirm request/response payloads appear in logs and zero real data is present.
- **Simulated production:** profile disabled; execute a request returning `customerEmail=private@example.org` and verify zero logs anywhere contain that address.
- **Concurrent load:** send many concurrent requests with distinct order IDs, including a Fault subset; verify metadata never mixes across requests, latency stays stable, and log volume does not scale with Body size.

In every pass, confirm SOAP responses/Faults **still conform to XSD/WSDL**; business behavior must never change merely because a logger is enabled or disabled.

## 20. Summary

`PayloadLoggingInterceptor` is a helpful Spring Web Services tool for **logging XML payload contents** while the server processes a SOAP endpoint. It aids development and debugging of QNames, JAXB, and contracts, yet **it is neither** a full Envelope recorder, an XSD validator, nor a security layer. Failures such as TLS, HTTP auth, parsing, SOAP version mismatches, or endpoint mapping misses can occur before the interceptor is ever invoked.

Because SOAP Bodies can contain PII, trade secrets, or protected records, **raw payload logging must only be enabled in controlled environments and bounded time windows**. In production, prefer standardized events/metrics, sanitized correlation IDs, stable error codes, and processing durations. Whenever XML must be captured, work on a copy, enforce a QName allowlist, mask safely, bound resources, and enforce strict access/retention policies—never rely on prefix regexes or modify signed messages.

Combining properly scoped observability with **contract-first XSD/WSDL**, JAXB/OXM, `@PayloadRoot`, `PayloadValidatingInterceptor`, SOAP Faults, XML parser hardening, TLS, and WS-Security keeps enterprise integrations easy to diagnose without trading away security for log convenience.
