# Content-Length and Transfer-Encoding Errors When Combining HTTP Libraries

## Learning Objectives

In the **HTTP and Connections** chapter of the **SPRING_WEB_SERVICES** module, we address a common yet tricky integration failure: **Spring Web Services builds a SOAP message with JAXB/SAAJ, and another HTTP library packages the request, causing a conflict over who owns `Content-Length` or `Transfer-Encoding`**.

This is not merely a minor configuration snag. Those two headers tell the receiver where **an HTTP/1.1 message boundary ends**. Misstating them can truncate the SOAP Envelope, cause infinite hangs, break connection reuse, trigger HTTP 400/411/502, or create parsing discrepancies between proxies and backends. A **contract-first** SOAP contract (XSD/WSDL) can be completely valid while requests still fail at the HTTP layer before reaching the endpoint.

After this lesson, you will be able to:

1. Distinguish **HTTP message framing**, XML payload, SOAP Envelope, SOAP Header, HTTP `Content-Type`, `Content-Encoding`, and `SOAPAction`.
2. Explain accurately that `Content-Length` is the **octet/byte count** of HTTP message content after applicable transforms, not Java character count or JAXB object size.
3. Read `Transfer-Encoding: chunked` syntax and understand when an HTTP client uses fixed length, chunking, or HTTP/2 framing.
4. State the RFC 9112 rule: **never send both `Content-Length` and `Transfer-Encoding` in an HTTP/1.1 message**; distinguish sender obligations from receiver error handling.
5. Identify conflicts among **SOAP message factories/SAAJ**, Spring-WS `WebServiceTemplate`, Apache HttpClient 4/5, Java `HttpURLConnection`, and gateways.
6. Properly use `HttpComponents5MessageSender`, `SimpleHttpComponents5MessageSender`, and `HttpComponents5ClientFactory.withDefaults()` with Spring-WS 4.1.4.
7. Know when `RemoveSoapHeadersInterceptor` is required and why it must run **before the interceptor that creates HTTP entity-framing headers**.
8. Never confuse Apache HttpClient 4's `HttpComponentsMessageSender.RemoveSoapHeadersInterceptor` with Apache HttpClient 5's `HttpComponents5ClientFactory.RemoveSoapHeadersInterceptor`.
9. Write tests verifying **wire bytes and framing headers on real HTTP requests**, rather than relying solely on `MockWebServiceServer` payload matches.
10. Apply a safe diagnostic workflow without disabling HTTP protocol checks, hand-computing lengths, introducing request smuggling, or breaking TLS/WS-Security/transaction policies.

## 1. Scenario: Valid SOAP Body, Yet the Call Fails Before Reaching the Endpoint

Suppose you have a Spring-WS client calling a partner's orders service:

```java
Object response = webServiceTemplate.marshalSendAndReceive(
        "https://partner.example.com/ws/orders",
        request,
        new SoapActionCallback("urn:example:orders:v1/GetOrder"));
```

The partner publishes a WSDL with `GetOrderRequest` and `GetOrderResponse`. XJC generates schema-compliant JAXB classes. The request marshals into a valid SOAP Envelope, yet after switching from the default message sender to a custom Apache HttpClient, the application throws an error such as:

```text
org.apache.hc.core5.http.ProtocolException:
  Content-Length header already present
```

or:

```text
org.apache.hc.core5.http.ProtocolException:
  Transfer-encoding header already present
```

With Apache HttpClient 4, the stack trace uses package `org.apache.http.*` instead of `org.apache.hc.core5.*`. Similar errors can also surface on the server as HTTP 400/411, proxy 502, truncated request reads, or abrupt connection closes.

**Do not jump to conclusions like "wrong WSDL," "broken JAXB generation," or "unmapped SOAP Fault."** The exceptions above occur during **HTTP request processing/framing**, before the partner ever receives a SOAP message to dispatch.

### 1.1. Telltale Symptoms

| Symptom | First suspect | Do not rush to change |
| --- | --- | --- |
| `Content-Length header already present` | Both SOAP layer and Apache HttpClient set the header. | XSD, JAXB fields, `@PayloadRoot`. |
| `Transfer-encoding header already present` | Two layers manage transfer coding, or an HTTP interceptor sets it manually. | `SOAPAction` string. |
| Wrong `Content-Length` after changing encoding/gzip | Bytes counted at the wrong stage or characters counted instead of bytes. | Field types in WSDL. |
| HTTP 411 Length Required | Legacy server/proxy requires known body length and rejects chunked. | `GetOrder` business logic. |
| HTTP 400 when both CL and TE appear | Conflicting framing; server rejects per security policy. | SOAP exception resolver. |
| HTTP 502 or EOF reading response | Proxy/server framing mismatch; response truncated or closed. | Auto-retrying write commands. |
| `MockWebServiceServer` passes, production fails | Tests only check SOAP messages without traversing the real HTTP sender/proxy. | Dropping contract tests. |
| Fails only on large MTOM uploads | Streaming/buffering, multipart boundaries, length, gateway body limits. | Replacing MTOM with inline Base64 immediately. |

Ask first: **Which layer emitted the header, was a real HTTP request actually sent, and what does the wire byte stream look like?**

## 2. Drawing the Boundary: HTTP Is Not SOAP

A Spring Web Services call spans multiple layers:

```mermaid
flowchart TD
    A["Application service"] --> B["SOAP client adapter"]
    B --> C["JAXB / XSD contract model"]
    C --> D["WebServiceTemplate"]
    D --> E["WebServiceMessageFactory, SAAJ / SOAP Envelope"]
    E --> F["WebServiceMessageSender"]
    F --> G["Apache HttpClient 5 / 4 or HttpURLConnection"]
    G --> H["HTTP/1.1 framing or HTTP/2 framing"]
    H --> I["TLS / proxy / gateway"]
    I --> J["Server HTTP connector"]
    J --> K["SOAP parser, WS-Security, EndpointMapping"]
    K --> L["@Endpoint / application service"]
```

In a SOAP/HTTP system:

- **JAXB** defines XML content based on XSD types; it **does not** own HTTP `Content-Length`.
- **SOAP message factory** manages the SOAP Envelope, Headers, Body, and serialization; some implementations may populate HTTP/transport metadata.
- **`WebServiceTemplate`** coordinates the message factory, callbacks, client interceptors, sender, response, and Faults.
- **`WebServiceMessageSender`** connects the SOAP message to transport (Apache HttpClient, `HttpURLConnection`, ...).
- **HTTP client** packages the HTTP request, frames the entity, manages connections, timeouts, and pooling, and transmits bytes.
- **Gateway/proxy** may terminate TLS, translate HTTP/2 ↔ HTTP/1.1, decompress, or forward requests.
- **Spring-WS server** sees the SOAP Envelope only after the HTTP connector finishes reading and unwrapping framing.

When two components independently set a **connection-framing** header, they collide. The safe rule is **one HTTP stack owns final sizing and transfer encoding**.

### 2.1. Four Headers That Cannot Substitute for One Another

| Header or field | Layer | Role |
| --- | --- | --- |
| `Content-Length` | HTTP/1.1 | Content **octet** count when `Transfer-Encoding` is absent. |
| `Transfer-Encoding` | HTTP/1.1 | Hop-by-hop transfer coding, commonly `chunked`. |
| `Content-Encoding` | HTTP representation | Representation transform like `gzip`, **not** chunking. |
| `Content-Type` | HTTP representation | Media type, e.g., `text/xml` or `application/soap+xml`. |
| `SOAPAction` | SOAP 1.1 HTTP binding | Indicates SOAP action; does not determine body size. |
| `wsa:Action` | SOAP Header | WS-Addressing action **inside the XML Envelope**. |

**`SOAPAction` and `Content-Length` are both HTTP headers yet serve completely unrelated functions.** Changing the action or adding a SOAP Header will never fix request framing errors.

## 3. `Content-Length` Counts Bytes, Not Characters

Per HTTP specs, `Content-Length` is a non-negative decimal count of octets. In HTTP/1.1, when `Transfer-Encoding` is absent, it tells the receiver the message body's length.

### 3.1. Simple ASCII Example

```http
POST /ws HTTP/1.1
Host: partner.example.com
Content-Type: text/plain; charset=utf-8
Content-Length: 5

hello
```

Five ASCII characters equal **five UTF-8 bytes**. You cannot generalize that rule to Vietnamese text or SOAP XML containing multi-byte characters.

### 3.2. Unicode Characters Skew Length

```java
import java.nio.charset.StandardCharsets;

String body = "<x>Đơn hàng</x>";

int wrong = body.length();
int correct = body.getBytes(StandardCharsets.UTF_8).length;
```

`String.length()` counts **UTF-16 code units**, whereas `getBytes(UTF_8).length` counts UTF-8 bytes. With characters like `Đ`, `ơ`, `à`, or supplementary characters, the two counts differ.

**Still, Spring-WS applications should generally never calculate and set this header manually even with `getBytes(...)`.** XML may be serialized with another encoding, XML declaration, canonicalization, MTOM attachments, gzip, or streaming. Only the HTTP sender knows the **actual bytes transmitted**.

### 3.3. Why Byte Length Can Still Change After Marshalling

- JAXB may emit a different XML declaration or namespace prefixes than a logged string.
- SAAJ or the message factory serializes the Envelope and Headers before sending.
- WS-Security may add Timestamps, UsernameTokens, Signatures, or encrypted blocks.
- MTOM/XOP can turn the request into `multipart/related` with MIME boundaries and binary parts.
- `Content-Encoding: gzip` compresses the representation, changing wire byte size.
- An HTTP client may switch from a known-length buffered entity to an unknown-length streaming entity.
- A gateway may downgrade HTTP/2 to HTTP/1.1 and regenerate framing.

Hence, measuring `<ord:GetOrderRequest>...` alone and setting it as `Content-Length` for the **SOAP Envelope or multipart body** is wrong.

## 4. How Does `Transfer-Encoding: chunked` Work?

In HTTP/1.1, a sender can use `Transfer-Encoding: chunked` when streaming data **without knowing the full length upfront**.

### 4.1. Chunked Example Illustrating the Mechanism

```http
POST /upload HTTP/1.1
Host: example.test
Transfer-Encoding: chunked
Content-Type: text/plain

4
Test
0

```

In the real byte stream, each chunk size is written in **hexadecimal**, followed by CRLF, the exact data bytes, and CRLF; a `0`-sized chunk marks the end (optionally followed by trailers and an empty line).

The text sample above illustrates framing visually without depicting literal CRLF bytes; it is **not a valid SOAP request** because the body is just `Test`.

### 4.2. Chunk Size Is Not Total Request Size

In chunked mode:

- `Transfer-Encoding: chunked` declares the HTTP body is split into chunks.
- Each chunk carries its own size.
- The HTTP layer reads until the terminating `0` chunk to know the body ended.
- The SOAP parser **receives de-chunked content from the HTTP layer** and never parses chunk sizes itself.
- Client or server may emit arbitrarily many chunks of varying sizes; chunk sizes are unrelated to XSD field counts.

**Never** simultaneously set `Content-Length` to the sum of chunk payloads. Under `Transfer-Encoding`, HTTP framing follows transfer coding rather than an application-supplied length.

### 4.3. When Is Fixed Length Used?

When the message body length is known upfront, an HTTP/1.1 sender can typically emit:

```http
Content-Length: 1457
```

instead of chunked. RFC 9112 recommends sending a valid `Content-Length` when the sender knows the length beforehand and no other transfer coding is needed, as some legacy systems reject chunked requests with HTTP 411.

That **does not mean** SOAP endpoint authors should compute length by hand: let the HTTP client determine length via a repeatable/buffered entity.

## 5. RFC 9112 Rule: Never Send Both CL and TE

This is the core rule of the lesson.

**RFC 9112 Section 6.2 prohibits a sender from sending `Content-Length` in any message that contains `Transfer-Encoding`.**

### 5.1. Validly Framed Requests

**Case A — fixed length:**

```http
POST /ws HTTP/1.1
Host: partner.example.com
Content-Type: text/xml; charset=utf-8
Content-Length: 1234
SOAPAction: "urn:example:orders:v1/GetOrder"

...1234 bytes of HTTP body...
```

`1234` is illustrative; the true length must match the exact serialized bytes.

**Case B — chunked:**

```http
POST /ws HTTP/1.1
Host: partner.example.com
Content-Type: text/xml; charset=utf-8
Transfer-Encoding: chunked
SOAPAction: "urn:example:orders:v1/GetOrder"

...hex-sized chunks followed by terminating chunk...
```

In both cases, the SOAP Body after the HTTP layer strips framing is identical.

### 5.2. Invalid Framing

```http
POST /ws HTTP/1.1
Host: partner.example.com
Content-Type: text/xml; charset=utf-8
Content-Length: 1234
Transfer-Encoding: chunked

...conflicting framing...
```

**Never send this sample against unauthorized external systems.** It illustrates an HTTP/1.1 message violating sender requirements, likely to be rejected by servers/gateways and posing request-smuggling risks.

### 5.3. Receiver Precedence Does Not Excuse a Non-Compliant Sender

RFC 9112 specifies that when a receiver sees both `Transfer-Encoding` and `Content-Length`, `Transfer-Encoding` overrides `Content-Length`; such a message should be treated as an error due to request-smuggling/response-splitting risks. A server may reject it or process it per `Transfer-Encoding`, yet must close the connection after responding under RFC rules.

**Never misread "TE overrides CL" as "send both and let the server pick."** The sender remains obligated to emit valid framing. Across multi-proxy paths or heterogeneous HTTP libraries, relying on receiver leniency is hazardous.

### 5.4. Duplicate, Negative, or Malformed `Content-Length`

Cases such as:

```text
Content-Length: -1
Content-Length: abc
Content-Length: 10
Content-Length: 11
```

must be treated as errors or handled under strict RFC rules. Never attempt to "normalize" by picking one arbitrarily. If a proxy and backend interpret them differently, HTTP request boundaries desynchronize.

### 5.5. Consequences in Proxy Topologies

```text
SOAP client → API gateway → reverse proxy → Spring-WS backend
```

If two hops disagree on message length, one hop waits for more bytes while the other thinks the request ended. Consequences include timeouts, HTTP 400/502, broken connection reuse, and request-smuggling vulnerabilities.

Defensive recommendation: **reject conflicting framing at trusted boundaries and keep HTTP parsers consistent and patched**; never hand-roll a second header parser in a SOAP endpoint.

## 6. HTTP/2 Does Not Use HTTP/1.1 Chunked `Transfer-Encoding`

Never mechanically copy HTTP/1.1 headers into HTTP/2.

In HTTP/2:

- Framing uses protocol **DATA frames**, requiring no `Transfer-Encoding: chunked`.
- HTTP/1.1 `Transfer-Encoding` is forbidden; `TE` in HTTP/2 is strictly restricted (typically only `trailers`).
- `Content-Length` may appear if semantically valid and must match total data bytes where present.
- When a gateway translates HTTP/2 → HTTP/1.1, the gateway must **generate valid HTTP/1.1 framing**, never copying forbidden HTTP/2 headers.

This lesson focuses on **classic** Spring-WS/Apache HTTP clients and HTTP/1.1 framing. When using HTTP/2-capable clients, evaluate protocol negotiation, ALPN/TLS, and HTTP/2 handling independently.

## 7. The Real-World Conflict: SOAP Message Factory and Apache HttpClient Both Set Headers

Some SAAJ-based or other SOAP message factory implementations populate or copy `Content-Length` or `Transfer-Encoding` before the HTTP sender prepares the entity.

Next, Apache HttpClient's request processing runs `RequestContent` to build HTTP entity framing. That interceptor detects the pre-existing header and rejects the request instead of overwriting it.

Failure flow:

```mermaid
sequenceDiagram
    participant App as Application
    participant WS as WebServiceTemplate / SAAJ
    participant Sender as Spring-WS MessageSender
    participant HC as Apache HttpClient
    participant Server as SOAP server

    App->>WS: Call SOAP operation
    WS->>WS: JAXB/SAAJ serialize SOAP
    WS->>Sender: SOAP message + metadata
    Sender->>HC: Build HTTP POST/entity
    Note over HC: CL or TE header already present
    HC->>HC: RequestContent validates framing
    HC-->>App: ProtocolException
    Note over Server: Server likely received nothing
```

### 7.1. Apache HttpClient Rejects to Protect Consistency

In a standards-compliant HTTP client, encountering pre-set `Content-Length`/`Transfer-Encoding` triggers:

```text
Content-Length header already present
Transfer-encoding header already present
```

This indicates **two libraries colliding over HTTP framing**, not an invalid JAXB object or SOAP security token.

### 7.2. Why Does the Error Appear Only After Swapping Senders?

`HttpUrlConnectionMessageSender` and Apache HttpClient do not run identical request processors. An application can work fine on JDK connections and then break when injected with a custom `HttpClient` lacking Spring-WS's compatibility interceptor.

Equally, Apache HttpClient works cleanly with **Spring-WS's managed sender**, yet fails when replaced by a hand-built Apache client missing the interceptor that strips SOAP-origin framing headers.

### 7.3. Why Is It Named `RemoveSoapHeadersInterceptor`?

The class name is easily misread. In Spring-WS, this interceptor **does not strip XML SOAP Headers**, does not touch `wsse:Security`, and does not alter `SOAPAction`. It strips **pre-populated HTTP `Content-Length` and `Transfer-Encoding` headers** so the HTTP client can compute framing from the real entity.

It is an **Apache HTTP request interceptor**, not a Spring-WS server `EndpointInterceptor` or SOAP client `ClientInterceptor`.

## 8. Spring-WS HTTP Message Sender Options

| Option | Underlying stack | When to use | Things to verify |
| --- | --- | --- | --- |
| `HttpUrlConnectionMessageSender` | JDK `HttpURLConnection` | Simple integrations with minimal customization. | Framing and buffering managed by JDK connection; limited tuning. |
| `HttpComponentsMessageSender` | **Apache HttpClient 4** (`org.apache.http.*`) | Legacy projects or matching branches still on HC4. | HC4 interceptor classes and custom client wiring. |
| `HttpComponents5MessageSender` | **Apache HttpClient 5** (`org.apache.hc.*`) | Spring-WS 4.1.4 needing pooling/timeouts/flexible HTTP client. | `Duration` API, defaults, and header-removal interceptor. |
| `SimpleHttpComponents5MessageSender` | App/factory-supplied Apache HttpClient 5 | Managing custom HttpClient build, TLS, proxies, and pools directly. | With custom clients, ensure framing interceptor compatibility. |

**Similar names do not imply binary compatibility between major HttpClient releases.** Never pass `org.apache.http.client.HttpClient` (HC4) into a constructor expecting `org.apache.hc.client5.http.classic.HttpClient` (HC5). Never copy interceptor code across majors just because names look alike.

### 8.1. Version Notes

Example APIs are verified against **Spring-WS 4.1.4**. In Spring-WS 4.1.x, `HttpComponents5MessageSender(HttpClient)` and `setHttpClient(...)` are deprecated as of 4.1.0 in favor of `SimpleHttpComponents5MessageSender` when supplying a custom client.

Before applying to Spring-WS 5.x or legacy Spring-WS 3.x, check exact APIs and the Java/Jakarta/SAAJ stack rather than copying imports or constructors mechanically.

## 9. Safest Configuration: Default `HttpComponents5MessageSender`

If you have no specialized need to build the entire Apache client manually, start with the **Spring-WS-managed message sender**.

**`SoapClientConfig.java`**:

```java
package com.example.orders.soapclient;

import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.HttpComponents5MessageSender;

@Configuration
public class SoapClientConfig {

    @Bean
    public HttpComponents5MessageSender ordersMessageSender() {
        HttpComponents5MessageSender sender =
                new HttpComponents5MessageSender();

        sender.setConnectionTimeout(Duration.ofSeconds(3));
        sender.setReadTimeout(Duration.ofSeconds(15));
        sender.setMaxTotalConnections(40);

        return sender;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            HttpComponents5MessageSender ordersMessageSender) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMessageSender(ordersMessageSender);
        template.setDefaultUri("https://partner.example.com/ws/orders");

        // When using marshalSendAndReceive:
        // configure JAXB marshaller/unmarshaller as well.
        return template;
    }
}
```

**Code scope:** these beans omit TLS/mTLS, WS-Security, JAXB, and proxy configuration. The snippet illustrates **sender/timeout/pooling**, not a complete production SOAP client.

In Spring-WS 4.1.4, the default `HttpComponents5MessageSender` constructor configures the client under library control. If duplicate-header errors appear, check whether someone **replaced the default client** with a custom Apache client or custom interceptors that dropped the header-removal step.

### 9.1. Why Not Write `request.setHeader("Content-Length", "0")`?

A SOAP POST carries a body whose length must reflect the actual entity. Setting `0` tells the receiver the request has an empty body per CL framing, causing the SOAP parser to read empty input or corrupting connection reuse.

### 9.2. Why Not Set `Transfer-Encoding: chunked` Inside a SOAP Callback?

`WebServiceMessageCallback` is designed to modify SOAP messages, not select HTTP request entity framing. Injecting an HTTP transfer header early does not make the entity chunked and will collide with the HTTP client.

### 9.3. When Is a Custom Client Needed?

Real-world reasons include:

- Shared connection pool with specific sizing caps.
- HTTPS/mTLS truststores/keystores and rotation.
- Enterprise proxies, DNS strategies, and connection eviction.
- Custom HTTP authentication, telemetry, or response handling.
- Specific timeouts, connection reuse, or transport tracing.

In those cases, use Spring-WS's proper factory/adapter so you never lose default **framing hygiene**.

## 10. Recommended Approach for Custom HttpClient 5: `HttpComponents5ClientFactory.withDefaults()`

Spring-WS 4.1.4 provides `HttpComponents5ClientFactory` to build an HttpClient 5 with helpful defaults. Notably, the official API states:

**`HttpComponents5ClientFactory.withDefaults()` registers `RemoveSoapHeadersInterceptor` as the first interceptor.**

### 10.1. Full Sender-Side Bean Configuration

**`OrdersSoapHttpConfig.java`**:

```java
package com.example.orders.soapclient;

import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.HttpComponents5ClientFactory;
import org.springframework.ws.transport.http.SimpleHttpComponents5MessageSender;

@Configuration
public class OrdersSoapHttpConfig {

    @Bean
    public SimpleHttpComponents5MessageSender ordersSender() {
        HttpComponents5ClientFactory factory =
                HttpComponents5ClientFactory.withDefaults();

        factory.setConnectionTimeout(Duration.ofSeconds(3));
        factory.setReadTimeout(Duration.ofSeconds(15));
        factory.setMaxTotalConnections(40);

        return new SimpleHttpComponents5MessageSender(factory);
    }

    @Bean
    public WebServiceTemplate ordersTemplate(
            SimpleHttpComponents5MessageSender ordersSender) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMessageSender(ordersSender);
        template.setDefaultUri("https://partner.example.com/ws/orders");
        return template;
    }
}
```

**Read carefully:** `withDefaults()` is not a no-op helper. It applies vital Spring-WS defaults, including the interceptor that **strips `Content-Length` and `Transfer-Encoding` pre-set by the SOAP layer**, letting the HTTP client handle entity framing afterward.

`setConnectionTimeout(Duration)`, `setReadTimeout(Duration)`, and `setMaxTotalConnections(int)` are set on the factory. The example avoids hardcoding `Content-Length`, altering the SOAP Envelope, or disabling protocol validation.

### 10.2. Customizing the HTTP Client Builder

The factory offers `addClientBuilderCustomizer(...)` and `addConnectionManagerBuilderCustomizer(...)`. Add customizers when genuinely needed—e.g., configuring proxies or TLS via Apache's APIs.

**Never** use a customizer to re-inject `Content-Length` or `Transfer-Encoding` on every request. Adding an interceptor that sets framing headers manually *after* removal brings the conflict right back.

### 10.3. Warning When Passing a Hand-Built Client

Calling:

```java
CloseableHttpClient customClient = HttpClients.custom()
        // ... custom settings ...
        .build();

SimpleHttpComponents5MessageSender sender =
        new SimpleHttpComponents5MessageSender(customClient);
```

is valid API usage, yet **factory defaults are no longer applied automatically to this client**. Ensure your custom client runs early header removal alongside timeouts, TLS, pooling, and cleanup. Never assume the sender constructor patches an already-built client **as-is**.

## 11. When Building Apache HttpClient 5 Manually: The Interceptor Must Run Before Request Framing

If you truly cannot use `HttpComponents5ClientFactory.withDefaults()`, register Spring-WS's interceptor at the front of Apache HttpClient 5's request interceptor chain.

### 11.1. Client Builder Example

```java
package com.example.orders.soapclient;

import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.HttpComponents5ClientFactory;

@Configuration
public class CustomApacheClientConfig {

    @Bean(destroyMethod = "close")
    public CloseableHttpClient ordersHttpClient() {

        return HttpClients.custom()
                .addRequestInterceptorFirst(
                    new HttpComponents5ClientFactory.RemoveSoapHeadersInterceptor())
                // TLS, proxy, timeouts, pool: configure per policy.
                .build();
    }
}
```

In practice, **`HttpComponents5ClientFactory.withDefaults()` is preferable** so you do not manage request interceptor ordering by hand.

This bean manages the `CloseableHttpClient` lifecycle when instantiated by the Spring context. When passing it into `SimpleHttpComponents5MessageSender`, establish clear close/ownership rules so it is neither closed twice nor leaked; for complex customizations, prefer the unified factory.

### 11.2. Why Must It Be Added "First"?

`HttpRequestInterceptor` runs during Apache client request processing. Spring-WS's interceptor must **remove pre-existing headers before HttpCore's `RequestContent` validates and adds fresh framing headers**.

If registered too late:

```text
SAAJ/SOAP copies Content-Length
    ↓
Apache RequestContent validates → ProtocolException
    ↓
RemoveSoapHeadersInterceptor runs later? NEVER REACHED.
```

The interceptor's **exact position in the builder/HTTP execution chain**—not merely its presence—determines whether it works.

### 11.3. Never Substitute a SOAP `ClientInterceptor`

A `WebServiceTemplate` `ClientInterceptor` operates on `MessageContext`/SOAP messages, distinct from Apache's `HttpRequestInterceptor`. It is the wrong layer for controlling how HttpCore frames entity bytes.

Do not write a SOAP client interceptor called `RemoveContentLength` expecting Apache HttpClient to see the header gone. Use the interceptor in the **HTTP request chain**, or use Spring-WS's preconfigured factory.

### 11.4. Removing Those Two Headers Does Not Break Integrity

`RemoveSoapHeadersInterceptor` strips **early-copied HTTP framing metadata**, not the SOAP Body or WS-Security signatures. The HTTP client then computes accurate framing for the entity it sends.

This does not replace **message security**: if an HTTP client or proxy alters signed XML bytes, signature verification still fails; test WS-Security and signed parts independently.

## 12. Apache HttpClient 4 (Legacy): Use the Right HC4 Class

In Spring-WS projects still on Apache HttpClient 4, the legacy API is:

```java
org.springframework.ws.transport.http.HttpComponentsMessageSender
```

with nested interceptor:

```java
HttpComponentsMessageSender.RemoveSoapHeadersInterceptor
```

### 12.1. Illustrative Custom HttpClient 4 Configuration

```java
import org.apache.http.impl.client.CloseableHttpClient;
import org.apache.http.impl.client.HttpClients;

import org.springframework.ws.transport.http.HttpComponentsMessageSender;

CloseableHttpClient httpClient = HttpClients.custom()
        .addInterceptorFirst(
            new HttpComponentsMessageSender.RemoveSoapHeadersInterceptor())
        .build();

HttpComponentsMessageSender sender =
        new HttpComponentsMessageSender(httpClient);
```

This Java snippet fits HC4; **never paste it into an HC5-only project**. HC4's `addInterceptorFirst` differs from HC5's `addRequestInterceptorFirst`.

### 12.2. Comparison Table

| Aspect | Apache HC4 | Apache HC5 |
| --- | --- | --- |
| HTTP client packages | `org.apache.http.*` | `org.apache.hc.client5.*` / `org.apache.hc.core5.*` |
| Spring-WS sender | `HttpComponentsMessageSender` | `HttpComponents5MessageSender` or `SimpleHttpComponents5MessageSender` |
| Nested interceptor | `HttpComponentsMessageSender.RemoveSoapHeadersInterceptor` | `HttpComponents5ClientFactory.RemoveSoapHeadersInterceptor` |
| Interceptor interface | `org.apache.http.HttpRequestInterceptor` | `org.apache.hc.core5.http.HttpRequestInterceptor` |
| Register at head of chain | `addInterceptorFirst(...)` | `addRequestInterceptorFirst(...)` |
| Sender timeout setters noted above | `int` milliseconds in HC4 | `Duration` in HC5 |
| `withDefaults()` factory in Spring-WS 4.1.4 | No HC5 factory class | Yes, registers interceptor first automatically |

**Never swap packages with blind search-and-replace.** Inspect BOM, version, dependency graph, and actual bean types in the Spring context.

## 13. Why Not "Fix" with `RequestContent(true)` or Disabling Protocol Checks?

Apache HttpCore's `RequestContent` sets and validates HTTP entity headers. Some versions offer an overwrite mode that replaces pre-existing framing headers.

The tempting shortcut:

```text
"ProtocolException because Content-Length already exists"
    → disable checks / overwrite all headers / skip HTTP compliance?
```

**Never treat this as a default fix.** Reasons:

1. The **ownership conflict** between the SOAP layer and HTTP transport remains unresolved.
2. Another interceptor may still inject `Transfer-Encoding` after the overwrite step.
3. Disabling client validation does not help backends/proxies handle inconsistent framing.
4. Altering request processing causes subtle bugs under retries, chunked streaming, or pooling.
5. This directly touches **HTTP request smuggling** risks if hops interpret boundaries differently.

The durable fix: **let the HTTP client own framing and strip SOAP-copied headers early**, using Spring-WS's built-in config and verifying on the wire.

## 14. When Using `HttpURLConnection`: Do Not Carry Over Apache Assumptions

`HttpUrlConnectionMessageSender` uses JDK `HttpURLConnection`. It has no Apache HttpClient request interceptor chain.

Java's `HttpURLConnection` offers `setFixedLengthStreamingMode(...)` and `setChunkedStreamingMode(...)`, yet those belong to the **JDK HTTP connection** API; do not call them directly from SOAP endpoints/`WebServiceTemplate` while the sender manages connections.

If a project hits HTTP 411 because the receiver rejects chunked requests:

- Confirm whether the active sender is JDK or Apache.
- Verify the real request actually emits `Transfer-Encoding: chunked`.
- Find a **buffering/repeatable entity** option suited to the sender rather than guessing a length.
- If total length must be known upfront, evaluate memory/disk buffering and size caps.
- Clarify the constraint with the partner/gateway; HTTP/1.1 mandates chunked support, though legacy gateways sometimes demand CL.
- Re-test with MTOM and large payloads, not just tiny test messages.

**There is no universal `WebServiceTemplate.setContentLength(...)` flag across senders.** Framing lives at the HTTP transport/entity layer.

## 15. SOAP 1.1, SOAP 1.2, `Content-Type`, and Framing

Framing is independent of SOAP semantics, though multiple errors can strike together.

### 15.1. SOAP 1.1

Commonly uses:

```http
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
Content-Length: 1234
```

or replaces CL with `Transfer-Encoding: chunked`. SOAP Envelope namespace is `http://schemas.xmlsoap.org/soap/envelope/`.

### 15.2. SOAP 1.2

HTTP binding commonly uses:

```http
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1/GetOrder"
Transfer-Encoding: chunked
```

with SOAP Envelope namespace `http://www.w3.org/2003/05/soap-envelope`. Action may appear in the media-type parameter per binding. **Never** apply SOAP 1.1's `SOAPAction` header as a blanket rule for SOAP 1.2 clients.

### 15.3. Errors from Different Layers That Look Similar

| Error | Actual layer | Example |
| --- | --- | --- |
| `Content-Length header already present` | Apache HTTP request processing | Conflicting framing headers. |
| HTTP 415 | HTTP representation/binding | SOAP 1.2 client sends `text/xml`. |
| HTTP 411 | HTTP framing/proxy | Endpoint demands fixed CL while client chunks. |
| SOAP Fault `VersionMismatch` | SOAP protocol | Wrong Envelope namespace. |
| SOAP Fault `MustUnderstand` | SOAP Header processing | Mandatory header not understood. |
| SOAP Fault `OrderNotFound` | Domain/resolver | Valid request, missing data. |
| JAXB marshal error | XML binding | Wrong root element/namespace/class. |

Do not catch HTTP framing errors in a server `EndpointExceptionResolver` expecting it to run—the failure may happen **before the SOAP Envelope is ever parsed**.

## 16. MTOM, Multipart, and Attachments Make Manual Length Calculations Even Riskier

A SOAP document-upload service may use MTOM/XOP:

```http
Content-Type: multipart/related;
    type="application/xop+xml";
    boundary="MIME_BOUNDARY_EXAMPLE";
    start="<root.message@example>"
Transfer-Encoding: chunked
```

This **illustrative header** is line-wrapped for readability, not a literal folded HTTP block to copy verbatim into a client.

The actual HTTP message contains:

- MIME preamble and boundaries.
- SOAP root part with XOP references.
- Binary attachments and their own MIME headers.
- Closing boundary.
- Additional signatures, encryption, or profile transforms.

Computing bytes from the SOAP root part alone and setting `Content-Length` cuts off the message. When streaming, total bytes may be unknown when opening the connection; `chunked` is valid HTTP/1.1 framing when supported by the server.

### 16.1. Buffering Trade-Offs

- Buffered entity: allows known CL, at the cost of memory or disk I/O.
- Streaming entity: lowers peak memory, yet may require chunking and be non-repeatable.
- Retries/redirects: a streamed, non-repeatable entity cannot be replayed arbitrarily.
- WS-Security/MTOM: signing, encryption, and canonicalization alter size and repeatability.

Design around **payload limits, security policies, and partner streaming support**. Never buffer 500 MB MTOM files in RAM just because a legacy proxy returned 411.

## 17. Server Layer: Servlets, Filters, Reverse Proxies, and Responses

Clients are not the only source of errors. A Spring-WS server behind `MessageDispatcherServlet` or an HTTP gateway can hit inconsistent framing on **inbound requests** or **outbound responses**.

### 17.1. Response Path

```text
@Endpoint
  → JAXB/SAAJ builds SOAP response or SOAP Fault
  → Servlet container / HTTP response handling
  → compression filter or gateway
  → HTTP/1.1 Content-Length or Transfer-Encoding
  → SOAP client
```

If a gzip filter compresses **after** CL was computed from uncompressed bytes without updating it, the client reads the wrong length. That is an HTTP response-layer bug, not JAXB/XSD.

### 17.2. Server-Side Anti-Patterns

**Avoid:**

```java
// Illustrative anti-pattern, not a complete Servlet filter:
response.setHeader("Content-Length", "9999");
chain.doFilter(request, response);
```

Inside a filter, the app does not yet know the exact final byte count produced by Spring-WS and compression filters. Setting CL upfront breaks framing.

Likewise, never manually call:

```java
response.setHeader("Transfer-Encoding", "chunked");
```

trying to "tell the container to chunk." The servlet container owns response framing; bodyless status codes also follow strict framing rules.

### 17.3. Response Headers Do Not Automatically Imply a SOAP Fault

An HTTP 500 may carry a valid SOAP 1.1 Fault; an HTTP 502 from a proxy may carry HTML or no SOAP Envelope. When `WebServiceTemplate` receives a reply, it separates transport errors from SOAP Faults based on HTTP/message inspection.

Never force every HTTP 4xx/5xx into `SoapFaultClientException` when no SOAP message exists. Classify accurately.

## 18. Security: Preventing Framing Discrepancies Across Hops

RFC 9112 details risks when HTTP components disagree on CL and TE, including **request smuggling** and **response splitting**. In enterprise topologies with gateways, load balancers, WAFs, and SOAP backends:

- **Reject or strictly normalize** RFC-invalid framing.
- Never allow senders to emit CL+TE together.
- Never forward hop-by-hop headers through gateways as business headers.
- Avoid hand-written HTTP parsers and keep HTTP libraries patched.
- When translating HTTP/2 ↔ HTTP/1.1, revalidate semantics and build fresh protocol-compliant framing.
- Test framing failures only in **authorized test environments**, never sending malformed framing against production or partner systems.
- Never bypass protocol exceptions just to obtain a prettier SOAP Fault.

### 18.1. SOAP XML Security Is a Separate Protection Layer

Valid HTTP framing does not prove:

- A valid WS-Security token.
- An XML Signature covering the exact SOAP Body/Headers consumed by the endpoint.
- Trusted mTLS certificates.
- Caller authorization for `order:cancel` or tenant data access.
- Protection against XXE, entity expansion, or resource exhaustion.

Keep both layers **complementary**: the HTTP layer guarantees clean framing/transport, while SOAP/security/application layers enforce XML, identity, and authorization contracts.

### 18.2. Never Log Full Wire Dumps in Production

HTTP wire logs during debugging can capture:

- `Authorization`, cookies, and session tokens.
- SOAP `wsse:Security`, certificate data, or signatures.
- XML business payloads, customer data, and attachments.
- Internal hostnames and infrastructure topology.

Prefer logging **`Content-Length`/`Transfer-Encoding` presence, method, URI alias, status, duration, and request ID** without raw payloads or secrets. Enable temporary captures only in controlled test environments.

## 19. Systematic Diagnostic Workflow

When a client hits a CL/TE error, follow these steps before editing code:

### Step 1 — Classify When the Error Occurs

- **Before sending the request:** Java exception from Apache HttpClient such as `Content-Length header already present`.
- **After sending HTTP:** server/proxy returns HTTP 400/411/502.
- **After the SOAP parser runs:** received SOAP Fault with Code/Reason.
- **After the server committed state:** client timeout/EOF where side-effect state is unknown.

The failure point dictates which layer to fix.

### Step 2 — Identify Exact Runtime Versions

Record:

```text
Spring-WS version:
Spring Boot/Spring Framework version:
SOAP message factory: SAAJ / other
HTTP sender class:
Apache HttpClient major: 4 / 5 / none
HTTP protocol: 1.1 / 2
Proxy/gateway path:
SOAP version/binding: 1.1 / 1.2
MTOM / WS-Security / compression:
```

Never guess the Apache major version from a dependency name like "httpclient." Check actual class names, runtime JARs, and dependency management.

### Step 3 — Find Who Is Setting CL/TE

Audit sender configuration:

- Default `new HttpComponents5MessageSender()` or a custom `CloseableHttpClient`?
- Using `HttpComponents5ClientFactory.withDefaults()` or manual factory?
- Is `RemoveSoapHeadersInterceptor` at the **start** of the chain?
- Does the SOAP message factory/SAAJ copy HTTP headers onto the request?
- Is any custom HTTP request interceptor/filter setting CL/TE?
- Is compression, MTOM, streaming, or a retry interceptor modifying the entity?

### Step 4 — Reproduce Against a Loopback HTTP Stub

Use a local test server you control. Capture:

- Method, URI, HTTP version.
- `Content-Type` and `SOAPAction` if using SOAP 1.1.
- **Exactly one of CL or TE**, never both in HTTP/1.1.
- Actual byte count of the SOAP Envelope read by the HTTP parser.
- Whether the response body is a valid SOAP Envelope.
- Keep tokens, signatures, and sensitive data out of public logs.

### Step 5 — Fix Configuration Rather Than Faking Length

Prioritize:

1. Use the Spring-WS sender/factory with built-in framing hygiene.
2. If a custom `HttpClient` is required, register the exact major's `RemoveSoapHeadersInterceptor` **before** `RequestContent`.
3. Never set CL/TE in SOAP callbacks, other Apache interceptors, or Servlet filters.
4. If a partner rejects chunked, design bounded buffering/repeatable entities and measure cost.
5. Re-test with MTOM, WS-Security, compression, and through gateways.

### Step 6 — Regression and Risk Review

Test `GetOrder`, `SubmitOrder`, and attachment uploads across success responses, SOAP Faults, timeouts, reconnects, retries, and concurrent calls. For writes, never auto-retry merely because an HTTP framing/EOF error dropped the response: the server **may already have processed it**.

## 20. Unit Test: Proving Length Comes from Bytes, Not Java `String`

A short test illustrates the fundamental mistake.

**`Utf8ByteLengthTest.java`**:

```java
package com.example.orders.soapclient;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class Utf8ByteLengthTest {

    @Test
    void utf8BytesDifferFromJavaStringLength() {
        String xml = "<message>Đơn hàng</message>";

        int characters = xml.length();
        int bytes = xml.getBytes(StandardCharsets.UTF_8).length;

        assertTrue(bytes > characters);
    }

    @Test
    void asciiHasSameLengthUnderUtf8() {
        String text = "hello";

        assertEquals(
                text.length(),
                text.getBytes(StandardCharsets.UTF_8).length);
    }
}
```

This test proves **why `String.length()` cannot be used as CL**. It does not test SOAP serialization or Apache senders; in production, **let the HTTP client determine framing**.

### 20.1. Byte Length and `Content-Encoding`

If gzip compresses the XML after UTF-8 encoding, the real HTTP content length is the **compressed byte length**, not the raw XML byte length. Therefore "take UTF-8 XML byte length and set CL" is still wrong.

### 20.2. Byte Length and MTOM

With MTOM, fixed CL must include multipart boundaries, MIME headers, and attachments. Measuring the SOAP root part alone is wrong. The HTTP sender may choose chunked to avoid buffering the entire message.

## 21. Real HTTP Integration Test: Verifying Conflict-Free Framing

`MockWebServiceServer` tests the SOAP client at the message layer; it **does not replace** a real HTTP server observing request headers.

The example below uses **JDK `HttpServer` on loopback**, suitable for local tests of the Apache HttpClient 5 sender. It needs no JAXB classes because it sends `StringSource`.

**`SoapHttpFramingIntegrationTest.java`**:

```java
package com.example.orders.soapclient;

import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import javax.xml.transform.stream.StreamResult;

import com.sun.net.httpserver.HttpServer;

import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;
import org.springframework.ws.transport.http.HttpComponents5ClientFactory;
import org.springframework.ws.transport.http.SimpleHttpComponents5MessageSender;
import org.springframework.xml.transform.StringSource;

class SoapHttpFramingIntegrationTest {

    record CapturedRequest(
            String contentLength,
            String transferEncoding,
            String contentType,
            int bodyBytes) {
    }

    @Test
    void sendsExactlyOneHttp11FramingMechanism() throws Exception {
        AtomicReference<CapturedRequest> observed =
                new AtomicReference<>();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        String soapResponse = """
            <soap:Envelope
                xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:ord="urn:example:orders:v1">
                <soap:Body>
                    <ord:GetOrderResponse>
                        <ord:status>CONFIRMED</ord:status>
                    </ord:GetOrderResponse>
                </soap:Body>
            </soap:Envelope>
            """;

        server.createContext("/ws", exchange -> {
            try {
                byte[] received =
                        exchange.getRequestBody().readAllBytes();

                observed.set(new CapturedRequest(
                    exchange.getRequestHeaders()
                            .getFirst("Content-Length"),
                    exchange.getRequestHeaders()
                            .getFirst("Transfer-Encoding"),
                    exchange.getRequestHeaders()
                            .getFirst("Content-Type"),
                    received.length));

                byte[] response =
                        soapResponse.getBytes(StandardCharsets.UTF_8);

                exchange.getResponseHeaders().set(
                        "Content-Type", "text/xml; charset=utf-8");
                exchange.sendResponseHeaders(200, response.length);
                exchange.getResponseBody().write(response);
            } finally {
                exchange.close();
            }
        });

        server.start();

        try {
            SimpleHttpComponents5MessageSender sender =
                new SimpleHttpComponents5MessageSender(
                    HttpComponents5ClientFactory.withDefaults());

            WebServiceTemplate template = new WebServiceTemplate();
            template.setMessageSender(sender);

            String payload = """
                <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
                    <ord:orderId>ORD-000042</ord:orderId>
                </ord:GetOrderRequest>
                """;

            String target = "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/ws";

            boolean hasResponse = template.sendSourceAndReceiveToResult(
                    target,
                    new StringSource(payload),
                    new SoapActionCallback(
                        "urn:example:orders:v1/GetOrder"),
                    new StreamResult(new java.io.StringWriter()));

            assertTrue(hasResponse);
            CapturedRequest received = observed.get();
            assertNotNull(received);
            assertTrue(received.bodyBytes() > 0);

            boolean hasContentLength =
                    received.contentLength() != null;
            boolean hasTransferEncoding =
                    received.transferEncoding() != null;

            // HTTP/1.1 request with body: CL or TE, never both.
            assertTrue(hasContentLength ^ hasTransferEncoding);

            if (hasContentLength) {
                assertEquals(
                    received.bodyBytes(),
                    Integer.parseInt(received.contentLength()));
            }
        } finally {
            server.stop(0);
        }
    }
}
```

### 21.1. Interpreting Test Results

- The test **does not call any partner system**, targeting loopback `127.0.0.1` only.
- `HttpServer` has already parsed HTTP framing, so `readAllBytes()` returns **de-chunked message content**, not raw chunk size markers.
- For an HTTP/1.1 request with a SOAP body, the test asserts **exclusively one** of CL or TE without forcing Apache to always pick fixed CL.
- When CL is present, it verifies the integer value matches received byte count.
- `Content-Type` is captured so SOAP 1.1 or 1.2 assertions can be added per profile.
- The test does not exercise TLS, mTLS, WS-Security, or reverse proxies; test those separately per real environment.
- This is a learning example; before adding it to a repository, ensure dependencies provide JDK module `jdk.httpserver`, Spring-WS, Apache HC5, and JUnit 5. **Not executed in this workspace.**

**Resource note:** this short example focuses on framing. In production or large test suites, manage the lifecycle of `SimpleHttpComponents5MessageSender`/Apache clients, executors, and response resources per project conventions. Never treat a loopback test as proof that the sender behaves well under heavy load or proxies.

### 21.2. If Your Project Uses HC4

Swap the HC5 sender/factory for the matching HC4 `HttpComponentsMessageSender` configuration, **keeping the exact same real-HTTP test goal**: never CL+TE simultaneously, full body bytes received, valid SOAP response parsed.

Never mix HC4 and HC5 in the same bean unless explicitly reviewed and verified in the dependency graph.

## 22. `MockWebServiceServer` Remains Valuable—Within Its Scope

Spring-WS provides `MockWebServiceServer` for SOAP clients:

```java
MockWebServiceServer server =
        MockWebServiceServer.createServer(webServiceTemplate);

server.expect(
        payload(new StringSource(expectedRequestXml)))
      .andRespond(
        withPayload(new StringSource(expectedResponseXml)));

webServiceTemplate.marshalSendAndReceive(request);
server.verify();
```

This is an **example skeleton** requiring imports for `RequestMatchers.payload`, `ResponseCreators.withPayload`, JAXB request, marshaller, and matching response XML.

This test excels at catching:

- Wrong payload QName namespace.
- JAXB marshal/unmarshal contract mismatches.
- Wrong `SOAPAction` when adding a `soapAction(...)` matcher.
- Client SOAP Fault mapping against mocked responses.
- Callbacks/`ClientInterceptor`s altering SOAP Headers or payloads.

**However**, `MockWebServiceServer` opens no real HTTP sockets via Apache HttpClient, so it cannot prove `Content-Length`, `Transfer-Encoding`, chunked framing, proxies, TLS, or HTTP/2 translation work properly.

Keep **both test tiers**: SOAP contract mocks and HTTP transport integration tests.

## 23. Recommended Regression Test Matrix

| Case | Sender / payload | What to verify |
| --- | --- | --- |
| A | HC5 default, small SOAP | Never CL+TE together; response parses cleanly. |
| B | HC5 custom with `withDefaults()` | No `ProtocolException`; removal interceptor applied. |
| C | HC5 manual custom | `RemoveSoapHeadersInterceptor` at head of chain; wire framing tested. |
| D | HC4 legacy | Right HC4 interceptor/API and wire test. |
| E | JDK `HttpURLConnection` sender | No Apache config copied by mistake; wire framing checked. |
| F | UTF-8 with Vietnamese diacritics | CL matches **bytes**, not `String.length()`. |
| G | SOAP 1.2 | `application/soap+xml` and framing valid. |
| H | Different `SOAPAction` / wrong payload QName | Routing/contract checked without confusing with CL/TE errors. |
| I | MTOM attachment 1 MB+ | No truncation; gateway limits and streaming work cleanly. |
| J | `Content-Encoding: gzip` when enabled | Length/content bytes recomputed after compression. |
| K | HTTP/2 → HTTP/1.1 proxy | Gateway emits valid HTTP/1.1 framing. |
| L | SOAP 1.1/1.2 Faults | Full Fault bytes read and decoded properly. |
| M | Server sends chunked response | Client reads full message; connection reuse never mixes replies. |
| N | Server returns HTTP 411 | Client separates gateway CL demand from business SOAP errors. |
| O | Timeout/retry on write operations | No duplicate side effects from blind retries. |
| P | High concurrency | Sender/client pool holds no mutable CL/TE request state. |
| Q | WS-Security signed SOAP | Signatures verify cleanly after serialization/framing. |
| R | mTLS/gateway | Secure connection works; certs/secrets never logged. |
| S | Response via compression proxy | Valid CL/TE post-compression; client suffers no EOF. |
| T | Invalid request framing in authorized test env | Gateway/server safely rejects per policy; no bypasses. |

**Rule:** positive tests prove valid requests transmit cleanly; negative tests prove the system **never accepts** conflicting framing and opens no bypasses.

## 24. Mistakes to Avoid

### 24.1. Fixing `Content-Length` by Summing Bytes Manually

Byte count after JAXB/SAAJ/MTOM/compression differs from a payload string. Unless writing a **low-level HTTP entity implementation** with full wire tests, let the HTTP client compute it.

### 24.2. Adding Both CL and TE "Just to Be Safe"

Violates RFC 9112 sender rules, risking rejections and smuggling vulnerabilities.

### 24.3. Disabling Apache `RequestContent` Checks

Masks the ownership bug rather than fixing the root cause, leaving proxies and backends vulnerable to diverging interpretations.

### 24.4. Using an Interceptor from the Wrong HttpClient Major

HC4's `org.apache.http.HttpRequestInterceptor` cannot replace HC5's `org.apache.hc.core5.http.HttpRequestInterceptor`. Fixing imports alone fails.

### 24.5. Removing `SOAPAction` or `wsse:Security` Because of the Name "RemoveSoapHeaders"

The official interceptor targets only **HTTP request** `Content-Length` and `Transfer-Encoding`. Stripping `SOAPAction` or WS-Security breaks routing and authentication.

### 24.6. Treating HTTP 411 as a Business SOAP Fault

411 is an HTTP framing/policy failure. Never map it to `ORDER_NOT_FOUND` or `InvalidOrderStateException`.

### 24.7. Replacing Every Chunked Request with an Unbounded Buffer

May appease a legacy proxy yet causes OOM on large MTOM uploads. Enforce payload caps, streaming policies, or partner-approved alternative transports.

### 24.8. Relying Exclusively on `MockWebServiceServer`

SOAP mocks skip Apache request processors. Always verify HTTP headers and bytes against a real test server.

### 24.9. Unbounded Retries on Writes After EOF

The server may have committed before dropping the response. Enforce idempotency, transaction policies, and reconciliation.

### 24.10. Logging Full Wire Dumps Containing Secrets

Protecting logs and partner data is mandatory; collect only minimal diagnostic metadata in authorized environments.

## 25. Practice Exercises with Answers

### Exercise 1 — Counting Bytes or Characters?

A SOAP request contains Vietnamese characters. A developer sets `Content-Length = xml.length()`. Right or wrong?

**Answer:** Wrong. HTTP `Content-Length` is the **octet count** of the real message content. `String.length()` counts UTF-16 code units; XML may include multi-byte UTF-8, SOAP Envelope, security headers, and MTOM. Let the HTTP sender compute it.

### Exercise 2 — Two Headers Together

An HTTP/1.1 request carries both `Content-Length` and `Transfer-Encoding: chunked`. May a client send both because "`Transfer-Encoding` takes precedence"?

**Answer:** No. RFC 9112 forbids senders from sending `Content-Length` alongside `Transfer-Encoding`. Receiver defensive precedence never makes a non-compliant sender message valid.

### Exercise 3 — Why Did Swapping the Apache Client Break?

An app runs with `new HttpComponents5MessageSender()`, then switches to `new SimpleHttpComponents5MessageSender(customHttpClient)` and throws `Content-Length header already present`. What is the likely cause?

**Answer:** The custom Apache client likely lacks the early `RemoveSoapHeadersInterceptor` included in Spring-WS defaults/factories. Switch to `HttpComponents5ClientFactory.withDefaults()` or add the HC5 interceptor at the head of the chain and test over real HTTP.

### Exercise 4 — HC4 vs. HC5

Code uses `org.apache.http.impl.client.HttpClients`. Can you plug in `HttpComponents5ClientFactory.RemoveSoapHeadersInterceptor` directly?

**Answer:** No. That is HC4; use HC4's `HttpComponentsMessageSender.RemoveSoapHeadersInterceptor` with `addInterceptorFirst`, or migrate the whole stack cleanly to HC5 APIs and dependencies.

### Exercise 5 — Which Layer Does the Interceptor Belong To?

Is `RemoveSoapHeadersInterceptor` an `EndpointInterceptor` wrapping a Spring-WS server `@Endpoint`?

**Answer:** No. It is an **Apache `HttpRequestInterceptor`** stripping the two HTTP framing headers before Apache computes them. Server `EndpointInterceptor`s handle SOAP validation, tracing, and security after endpoint mapping.

### Exercise 6 — Is `Transfer-Encoding: chunked` an Error?

A client sends a chunked SOAP/HTTP 1.1 request and the server replies normally. Is chunking itself invalid?

**Answer:** No. Chunking is a standard HTTP/1.1 mechanism. Errors arise from malformed framing, simultaneous CL+TE, or legacy partners/gateways disallowing chunked per policy (returning 411).

### Exercise 7 — SOAP 1.2

A developer changes `Content-Type` to `application/soap+xml` while leaving the Envelope as SOAP 1.1. Will CL/TE adjustments fix this?

**Answer:** No. Framing and SOAP version are separate layers. Fix the message factory, Envelope namespace, and SOAP 1.2 binding first, then verify HTTP framing.

### Exercise 8 — MTOM

A SOAP request has an 800-byte SOAP root part and a 10 MB attachment. Can you set `Content-Length: 800`?

**Answer:** No. The HTTP body comprises the **entire multipart** payload—MIME headers, boundaries, attachments, plus any compression/security transforms. When length is unknown upfront, use streaming with valid framing and verify gateway support.

### Exercise 9 — Mock Tests

`MockWebServiceServer` passes XML payload and `SOAPAction` checks, yet production throws `Transfer-encoding header already present`. Why didn't the test catch it?

**Answer:** The mock server verifies SOAP messages without running Apache HTTP request processors or real sockets. Add an HTTP loopback/stub integration test verifying CL/TE on the wire.

### Exercise 10 — Gzip Proxy

A server computed CL from uncompressed bytes; a proxy later gzip-compresses the response while leaving the old CL unchanged. What can the client experience?

**Answer:** Broken framing, under-reads/over-reads, EOF/timeouts, or corrupted connection reuse. Whichever layer applies compression must update framing headers to reflect the transformed content or switch to valid chunked framing.

### Exercise 11 — HTTP/2

In HTTP/2, should you add `Transfer-Encoding: chunked` like HTTP/1.1?

**Answer:** No. HTTP/2 frames data with DATA frames and forbids HTTP/1.1 chunked `Transfer-Encoding`; a proxy translating to HTTP/1.1 is responsible for constructing valid HTTP/1.1 framing.

### Exercise 12 — SOAP Security

After fixing the Apache sender, `ProtocolException` vanishes, yet the server rejects the WS-Security signature. Should you drop signatures to make tests pass?

**Answer:** No. Framing is fixed, leaving a separate security issue. Check the message factory, signed parts, certificates/trust, timestamps, and serialization—never disable security or authorization.

### Exercise 13 — HTTP 411 from a Partner

A legacy server returns 411 to chunked SOAP requests. What is better than guessing a CL?

**Answer:** Review the operational contract; pick a sender/buffering mode that yields known entity length, enforce size caps, and verify wire bytes. For huge MTOM payloads, negotiate streaming support or an approved file-transfer mechanism.

### Exercise 14 — Retries and Side Effects

`SubmitOrder` hits EOF after transmitting the request. The client auto-retries and creates two orders. Is the root issue purely CL/TE?

**Answer:** CL/TE may have caused the dropped response, yet creating two orders is an **idempotency and retry-strategy** flaw. Implement idempotency keys, reconciliation, and transaction boundaries—do not only fix framing.

### Exercise 15 — Shortest Debug Checklist

When hitting `Content-Length header already present`, what three things do you check first?

**Answer:** (1) Which sender and Apache major version are actually running; (2) Whether a custom `HttpClient` bypassed defaults and lacks CL/TE removal before `RequestContent`; (3) What CL/TE headers appear on the wire if any request leaves. Only then examine MTOM, compression, proxies, and retries.

## 26. Implementation and Code Review Checklist

- [ ] SOAP XML separated from HTTP/1.1 framing; CL never computed from JAXB or Java `String`.
- [ ] No HTTP/1.1 request ever sends both `Content-Length` and `Transfer-Encoding`.
- [ ] CL header (when used) matches actual HTTP content bytes, not just the SOAP Body.
- [ ] `chunked` used where appropriate for HTTP/1.1 and supported by partner/gateway; chunked not treated as an error.
- [ ] SOAP message factory, sender, and HTTP client verified against **exact runtime versions**.
- [ ] With Spring-WS 4.1.4 HC5, `HttpComponents5MessageSender` or `HttpComponents5ClientFactory.withDefaults()` preferred.
- [ ] When hand-building Apache HC5, `HttpComponents5ClientFactory.RemoveSoapHeadersInterceptor` runs first.
- [ ] On legacy HC4, `HttpComponentsMessageSender.RemoveSoapHeadersInterceptor` and HC4 APIs used cleanly.
- [ ] SOAP `ClientInterceptor` never used in place of Apache `HttpRequestInterceptor`.
- [ ] `RequestContent(true)` / disabling protocol checks never used as a default workaround.
- [ ] `Content-Length` and `Transfer-Encoding` never manually set inside `WebServiceTemplate` callbacks.
- [ ] MTOM attachment limits, timeouts, connection pooling, and buffering/streaming policies defined.
- [ ] Tests cover UTF-8, MTOM, gzip/compression, SOAP 1.1, and SOAP 1.2.
- [ ] `MockWebServiceServer` covers contracts and **HTTP loopback/stub** covers wire framing.
- [ ] Gateway HTTP/2 ↔ HTTP/1.1 translation and proxy headers tested in realistic deployment paths.
- [ ] `SOAPAction` or WS-Addressing never altered to mask CL/TE bugs.
- [ ] TLS/mTLS, WS-Security signatures, certificate trust, and authorization tested independently.
- [ ] SOAP Faults distinguished from HTTP 400/411/502, TLS errors, and EOF.
- [ ] Write operations never retried unboundedly; idempotency or status reconciliation enforced.
- [ ] Logs capture minimal metadata only—never tokens, keys, or sensitive SOAP Bodies.
- [ ] Wire framing tests and regression suites re-run whenever upgrading Spring-WS or Apache HttpClient majors.
- [ ] All negative/security tests executed strictly in authorized environments.
- [ ] Passing loopback HTTP tests never treated as sufficient proof of production proxy/mTLS compatibility.
- [ ] HTTP statuses, bytes sent/received, and connection closures observable for diagnostics.

## 27. Official References

Primary APIs are verified against **Spring Web Services 4.1.4** and HTTP specifications. When running newer or legacy releases, always check the docs matching your exact dependency/BOM.

1. [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html) — Section 6 on message bodies, 6.1 Transfer-Encoding, 6.2 Content-Length, 6.3 message body length, and 11 framing inconsistency risks.
2. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — `Content-Type`, `Content-Encoding`, representations, and HTTP status semantics.
3. [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) — DATA frames, valid headers, and `TE` restrictions.
4. [Spring-WS 4.1.4 — HttpComponents5MessageSender](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/HttpComponents5MessageSender.html) — HC5 sender with `Duration` timeouts, pooling, and default/custom client notes.
5. [Spring-WS 4.1.4 — HttpComponents5ClientFactory](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/HttpComponents5ClientFactory.html) — `withDefaults()` and HTTP framing header removal configuration.
6. [Spring-WS 4.1.4 — HC5 RemoveSoapHeadersInterceptor](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/HttpComponents5ClientFactory.RemoveSoapHeadersInterceptor.html) — strips `Content-Length`/`Transfer-Encoding` prior to Apache request processing.
7. [Spring-WS 4.1.4 — SimpleHttpComponents5MessageSender](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/SimpleHttpComponents5MessageSender.html) — integrates preconfigured Apache client/factory into Spring-WS.
8. [Spring-WS 4.1.4 — HttpComponentsMessageSender](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/HttpComponentsMessageSender.html) — legacy Apache HC4 sender.
9. [Spring-WS 4.1.4 — HC4 RemoveSoapHeadersInterceptor](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/HttpComponentsMessageSender.RemoveSoapHeadersInterceptor.html) — matching HC4 interceptor.
10. [Spring-WS 4.1.4 — HttpUrlConnectionMessageSender](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/HttpUrlConnectionMessageSender.html) — JDK `HttpURLConnection`-backed sender.
11. [Apache HttpCore 5 — RequestContent](https://hc.apache.org/httpcomponents-core-5.4.x/5.4.2/httpcore5/apidocs/org/apache/hc/core5/http/protocol/RequestContent.html) — request framing processor checking pre-existing headers.
12. [Spring-WS 4.1.4 — WebServiceTemplate](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/core/WebServiceTemplate.html) — client request lifecycle, send/receive, SOAP Fault vs. transport error.
13. [Spring-WS 4.1.4 — MockWebServiceServer](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/MockWebServiceServer.html) — client SOAP mock tests without real HTTP sockets.
14. [W3C SOAP 1.2 Part 2](https://www.w3.org/TR/soap12-part2/) — SOAP HTTP binding and `application/soap+xml`.
15. [W3C WSDL 1.1](https://www.w3.org/TR/wsdl11/) — contract-first SOAP messages, operations/bindings/services.
16. [Jakarta XML SOAP with Attachments (SAAJ)](https://jakarta.ee/specifications/soap-attachments/) — SOAP message/attachments serialization.

**Version note:** In Spring-WS 4.1.4, `HttpComponents5ClientFactory.withDefaults()` is documented in API docs to register `RemoveSoapHeadersInterceptor` first. Do not assume this holds for externally built custom Apache clients. All sample code here is educational; this lesson does not run Maven/Gradle or generate standalone projects.

## Summary

**`Content-Length` and `Transfer-Encoding` belong to HTTP framing—not XSD, JAXB, or `SOAPAction`.** When combining Spring-WS/SAAJ with Apache HttpClient, "header already present" errors stem from two layers trying to own framing headers at once. Fix it by **letting the HTTP client determine final framing**, using the proper Spring-WS sender/factory—notably `HttpComponents5ClientFactory.withDefaults()` in Spring-WS 4.1.4—or registering the matching HC4/HC5 `RemoveSoapHeadersInterceptor` **before** HTTP request content processing.

Never "fix" by guessing CL, sending both CL+TE, disabling protocol validation, or blaming JAXB. Inspect **wire HTTP bytes and headers**, separate HTTP errors from SOAP Faults, bound streaming/MTOM/compression cleanly, and preserve TLS/WS-Security alongside business authorization. That is how a contract-first SOAP client runs reliably, remains diagnosable, and stays compatible across HTTP libraries, proxies, and enterprise partners.
