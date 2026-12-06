# One-Way Calls, Empty Responses, and Verifying Each API's Semantics

## 1. Problem: what does "no data returned" actually mean?

An order management system uses **Spring Web Services (Spring-WS)** to call a partner's SOAP service. The partner publishes an operation receiving delivery notifications that declares **no output message** in the WSDL. The client invokes the operation and sees the Java method return `null`. One developer concludes "sent successfully"; another concludes "the server returned empty data."

Both conclusions can be wrong without reading the contract and inspecting real wire messages.

In SOAP over HTTP, at least seven cases must be distinguished:

1. **WSDL one-way operation**: the contract declares an input message with no output message.
2. **No SOAP response message**: HTTP still returns a status and headers, yet carries no SOAP Envelope for the client to extract.
3. **SOAP Envelope present, empty Body**: a response message exists, merely lacking a business payload element.
4. **Empty response element present**: for example `<n:AckResponse/>`—this is **still an XML payload with a QName**.
5. **Payload with `xsi:nil="true"` element**: XML represents a nil value per XSD; it does not mean no message arrived.
6. **SOAP Fault**: the server returned an error structure, not an "empty response."
7. **No response due to network failure or timeout**: you cannot infer the one-way operation completed on the server.

Picking the wrong client API or misinterpreting return values causes dropped events, duplicate notifications, ignored security failures, and reconciliation headaches.

In the **Spring-WS Client** chapter, this lesson focuses on **the semantics of one-way calls, empty response states, and the return values of each `WebServiceTemplate` API**. This connects directly to contract-first SOAP with XSD/WSDL, JAXB, SOAP Actions, WS-Security, certificates, SOAP Faults, and enterprise interoperability testing.

## 2. Two semantic layers: WSDL operation and HTTP transport

Overview model:

~~~mermaid
flowchart TD
    A["WSDL defines operation"] --> B{"Has output message?"}
    B -- "No: one-way" --> C["Client sends SOAP request"]
    B -- "Yes: request-response" --> D["Client sends and awaits SOAP response"]
    C --> E["HTTP(S) transport"]
    D --> E
    E --> F{"Connection outcome"}
    F -- "Status/headers, no SOAP body" --> G["No SOAP message to unmarshal"]
    F -- "SOAP Envelope + payload" --> H["Extract/unmarshal response"]
    F -- "SOAP Fault" --> I["SOAP error path handling"]
    F -- "Timeout/TLS/non-SOAP HTTP" --> J["Transport error; outcome may be uncertain"]
~~~

**One-way is a property of the message contract**, not a promise that the client waits for nothing. Over HTTP, the client still opens a connection, writes the request, and waits for an HTTP status/response per transport rules. Even a transport-level success status does not prove business processing finished.

### 2.1. One-way definition in WSDL 1.1

A WSDL 1.1 one-way operation declares **`wsdl:input` without `wsdl:output`**:

~~~xml
<wsdl:portType name="NotificationPort">
    <wsdl:operation name="PublishEvent">
        <wsdl:input message="tns:PublishEventInput"/>
    </wsdl:operation>
</wsdl:portType>
~~~

This is an excerpt assuming `wsdl:definitions` declares `wsdl`/`tns` namespaces, message `PublishEventInput`, and the payload schema. In WSDL 1.1, a one-way operation has no normal output message for the client to unmarshal.

A request–response operation adds `wsdl:output`:

~~~xml
<wsdl:operation name="GetDeliveryStatus">
    <wsdl:input message="tns:GetDeliveryStatusInput"/>
    <wsdl:output message="tns:GetDeliveryStatusOutput"/>
</wsdl:operation>
~~~

Both operations can share **the same SOAP URL**. The difference comes from the WSDL operation and bindings, never automatically from whether the URL contains "publish" or "status."

### 2.2. An HTTP acknowledgment is not a SOAP output

Illustrative exchange:

~~~http
POST /ws/notifications HTTP/1.1
Host: partner.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:notifications:PublishEvent"
~~~

The client sends a SOAP Envelope containing `PublishEventRequest`. Depending on the contract and HTTP binding, the partner might reply:

~~~http
HTTP/1.1 202 Accepted
Content-Length: 0
~~~

This is **one illustrative scenario**, not a claim that every one-way SOAP operation must return HTTP 202. HTTP 202 indicates acceptance at the HTTP layer; by itself it **does not guarantee** the event finished processing, persisted durably, or forwarded downstream.

Other transports/bindings may return different HTTP statuses or responses. Always inspect the WSDL, integration agreement, and live partner behavior.

## 3. Four forms of "empty" on the wire

### 3.1. No SOAP message in the response

~~~http
HTTP/1.1 202 Accepted
Content-Length: 0
~~~

Here an HTTP response exists yet contains **no XML SOAP Envelope**. A `WebServiceTemplate` method designed to read responses may skip running its extractor/unmarshaller; return values and exceptions depend on the API, transport, and how the server frames replies.

### 3.2. SOAP Envelope present, Body has no payload

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Header/>
    <soap:Body/>
</soap:Envelope>
~~~

This is a **real SOAP message**. `SoapMessage` exists even though `getPayloadSource()` yields no business element to read. Never equate an empty Envelope with no transport response.

### 3.3. Empty response element present

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:n="urn:example:notifications:v1">
    <soap:Body>
        <n:AckResponse/>
    </soap:Body>
</soap:Envelope>
~~~

The Body here is **not empty**: it holds payload element `{urn:example:notifications:v1}AckResponse`. The XSD may define `AckResponse` as an empty complex type, and JAXB maps it to a response object with no inner business fields.

An API checking "whether a payload exists" must distinguish `<AckResponse/>` from `<soap:Body/>`.

### 3.4. Element with `xsi:nil`

~~~xml
<n:AckResponse
    xmlns:n="urn:example:notifications:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

This element has a QName and an `xsi:nil` attribute. It is valid only when the **XSD allows `nillable="true"`** at that element. Under JAXB unmarshalling, nil can produce Java `null` in certain mappings, yet that **does not prove a SOAP message was absent**.

### 3.5. Comparison table

| Phenomenon | HTTP response? | SOAP Envelope? | Payload QName? |
| --- | --- | --- | --- |
| HTTP 202, 0-byte body | Yes | No | No |
| SOAP Envelope with `<Body/>` | Yes | Yes | No |
| SOAP Body containing `<AckResponse/>` | Yes | Yes | Yes |
| SOAP Body containing `<AckResponse xsi:nil="true"/>` | Yes | Yes | Yes |
| SOAP Body containing `<Fault>` | Yes | Yes | Fault structure, not a business response |
| Read timeout before full response | Incomplete response | Cannot conclude | Cannot conclude |

**Never write `if (result == null) success` without defining which exact case `null` represents for that specific API.**

## 4. Running XSD/WSDL example: `PublishEvent` and `GetDeliveryStatus`

### 4.1. Schema for the one-way and status operations

File `src/main/resources/xsd/notifications.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:notifications:v1"
    targetNamespace="urn:example:notifications:v1"
    elementFormDefault="qualified">

    <xs:element name="PublishEventRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="eventId" type="xs:string"/>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="occurredAt" type="xs:dateTime"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetDeliveryStatusRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="eventId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetDeliveryStatusResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="AckResponse">
        <xs:complexType/>
    </xs:element>
</xs:schema>
~~~

Worth noting: **having `AckResponse` in the XSD does not give `PublishEvent` an output automatically**. The XSD merely declares reusable types/elements; the **WSDL `portType`** governs whether a specific operation has input and output messages. `AckResponse` may belong to another operation or an alternate request–response contract version.

### 4.2. Illustrative abstract WSDL

~~~xml
<wsdl:message name="PublishEventInput">
    <wsdl:part name="payload"
               element="tns:PublishEventRequest"/>
</wsdl:message>

<wsdl:message name="GetDeliveryStatusInput">
    <wsdl:part name="payload"
               element="tns:GetDeliveryStatusRequest"/>
</wsdl:message>

<wsdl:message name="GetDeliveryStatusOutput">
    <wsdl:part name="payload"
               element="tns:GetDeliveryStatusResponse"/>
</wsdl:message>

<wsdl:portType name="NotificationPort">
    <wsdl:operation name="PublishEvent">
        <wsdl:input message="tns:PublishEventInput"/>
    </wsdl:operation>

    <wsdl:operation name="GetDeliveryStatus">
        <wsdl:input message="tns:GetDeliveryStatusInput"/>
        <wsdl:output message="tns:GetDeliveryStatusOutput"/>
    </wsdl:operation>
</wsdl:portType>
~~~

This is **not a complete WSDL**: it needs `wsdl:definitions` with namespace declarations, `types` embedding/importing the XSD, SOAP bindings per operation, `service`, `port`, and `soap:address`. For document/literal SOAP, bindings must align with the messages and XSD elements.

### 4.3. Partner contract must define acceptance signals

For a one-way operation like `PublishEvent`, agree explicitly on:

- When does the receiver consider the event **accepted**?
- Is there durable queue/outbox persistence before returning HTTP 202?
- Is there an event ID or idempotency key to prevent duplicates?
- If the server fails to process after accepting, which channel reports the error?
- Can the client query `GetDeliveryStatus` by event ID?
- What are the SLA/TTL, retry policy, dead-letter queue, or async callbacks?

Without those guarantees, one-way merely removes the **output message**—it does not magically provide reliable delivery.

## 5. Accurate view of `WebServiceTemplate` responsibilities

`org.springframework.ws.client.core.WebServiceTemplate` is Spring-WS's high-level client API. It builds `WebServiceMessage`, sends via `WebServiceMessageSender`, receives SOAP responses when present, and dispatches accordingly. In a call, the template coordinates:

~~~mermaid
flowchart LR
    A["Java object or XML Source"] --> B["WebServiceTemplate"]
    B --> C["WebServiceMessageCallback / Marshaller"]
    C --> D["SoapMessage request"]
    D --> E["Message sender / HTTP(S)"]
    E --> F["SOAP server"]
    F --> G{"Valid reply?"}
    G --> H["No SOAP response"]
    G --> I["Normal SOAP response"]
    G --> J["SOAP Fault"]
    I --> K["Extractor / Unmarshaller"]
    J --> L["Fault resolver or exception"]
~~~

Many methods contain **`sendAndReceive`** because they support the request/response cycle, yet calling them never converts a one-way WSDL into request–response. Conversely, calling `marshalSendAndReceive` is no proof the server returned a response object.

### 5.1. Abstractions to distinguish

| Abstraction | What it represents |
| --- | --- |
| `WebServiceMessageCallback` | Prepares the request message before sending; sets payload, SOAPAction, or headers |
| `WebServiceMessageExtractor<T>` | Extracts data from the **response message** when a response is processed by the API |
| `Marshaller` / `Unmarshaller` | Converts Java objects ↔ XML payloads per OXM/JAXB |
| `Source` / `Result` | XML input or output handle; carries no business `accepted`/`delivered` semantics |
| `SoapMessage` | Envelope/Header/Body/Action/Fault of a SOAP message |
| `WebServiceMessageSender` | Connects and transmits messages over transport |
| `ClientInterceptor` | Hooks into client chain before/after requests, responses, or faults |

Invoking a request callback **does not mean** the server received the request. Invoking an extractor means a response message reached that handling path—**not business success** if the contract response is only an acknowledgment.

## 6. Comparing semantics of common client APIs

This is the key decision table of this lesson:

| `WebServiceTemplate` API | Primary input | Output returned/written | When appropriate |
| --- | --- | --- | --- |
| `marshalSendAndReceive(...)` | Java object via marshaller | Unmarshalled object when a matching SOAP response payload arrives; may return `null` when no result is produced | Request–response contracts with JAXB |
| `sendSourceAndReceiveToResult(...)` | XML `Source` | Writes response XML to `Result` when a response is present and processed; returns `boolean` indicating whether a response was handled by the API | Direct XML clients checking whether a response was written |
| `sendSourceAndReceive(...)` | XML `Source` | Value returned by `SourceExtractor<T>` from response payload when present | Custom XML response parsing |
| `sendAndReceive(callback, extractor)` | `WebServiceMessageCallback` | `T` returned by `WebServiceMessageExtractor<T>`, or no value if no response is extracted | Observing full `SoapMessage` and customizing request |

**Never infer semantics solely from a method name.** Read the method signature, sender/marshaller config, callback/extractor behavior, WSDL operation, and real responses. Exact overloads vary across Spring-WS versions; verify compile-time signatures against your locked dependencies.

### 6.1. Why `null` is not a business status code

Suppose:

~~~java
Object result = template.marshalSendAndReceive(request);
~~~

Observing `result == null` is **not enough** to conclude:

- The event was durably persisted.
- The partner finished business processing.
- HTTP 202 arrived.
- The SOAP Body was empty vs. the Envelope was absent.
- JAXB unmarshalling succeeded and returned `null` from a nil mapping.

Evaluate the live flow, contract, and exception paths. With `xsi:nil` responses, JAXB itself can yield `null`, which differs completely from a one-way call lacking output.

### 6.2. Why `boolean` does not mean "business success"

With `sendSourceAndReceiveToResult(...)` returning `boolean`, the boolean indicates whether the API processed **a response message into `Result`** per method contract—**not business status**.

For instance, `true` merely confirms the response path executed; the returned payload may still state `REJECTED` or `PENDING` per the application XSD. `false` means no response was written, not necessarily that the transport dropped packets.

Interpret the boolean alongside the HTTP/SOAP contract; never write:

~~~java
// Semantically WRONG:
boolean accepted = template.sendSourceAndReceiveToResult(
        requestSource, responseResult);
if (accepted) {
    markInvoiceAsPaid();
}
~~~

Naming the variable `accepted` and calling `markInvoiceAsPaid()` invents a business guarantee the method never provides.

## 7. Building a SOAP client with minimal configuration

Suppose a Spring Boot app includes `spring-boot-starter-web-services` and XSD-generated JAXB classes. Beans:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class NotificationSoapClientConfig {

    @Bean
    public Jaxb2Marshaller notificationMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("example.notifications.generated");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate notificationWebServiceTemplate(
            Jaxb2Marshaller notificationMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(notificationMarshaller);
        template.setUnmarshaller(notificationMarshaller);
        return template;
    }
}
~~~

`example.notifications.generated` is an illustrative package for JAXB/XJC generated classes. Generate real classes from your XSD with compatible JAXB runtimes and namespaces. Under Jakarta JAXB in modern Spring, never mix legacy `javax.xml.bind` DTOs into a `jakarta.xml.bind` runtime.

This is a **minimal** configuration lacking timeouts, TLS truststores/keystores, HTTP auth, WS-Security, logging, default URI, or SOAP 1.1/1.2 selection. Add those per contract and Spring-WS version.

### 7.1. SOAP action for a call

For SOAP 1.1, set the action via a callback:

~~~java
import org.springframework.ws.soap.client.core.SoapActionCallback;

Object response = notificationWebServiceTemplate
        .marshalSendAndReceive(
                "https://partner.example.test/ws/notifications",
                publishEventRequest,
                new SoapActionCallback(
                        "urn:example:notifications:PublishEvent"));
~~~

`publishEventRequest` must be a marshaller-supported JAXB object carrying the `PublishEventRequest` root QName (sometimes wrapped as a `JAXBElement` from `ObjectFactory`). `SoapActionCallback` sets the SOAP action; it does not choose the HTTP URL or conjure a response. Action wire formatting differs between SOAP 1.1 and 1.2.

**Important note:** this snippet demonstrates API usage and does not assert `Object response` exists for a one-way operation. Test what happens when no response arrives or a SOAP Fault returns; never treat `null` as `accepted`.

## 8. `marshalSendAndReceive(...)`: when does it make sense?

`marshalSendAndReceive` fits best when:

- XSD/WSDL defines request and response payloads suitable for JAXB marshalling/unmarshalling.
- The application wants Java DTOs rather than raw XML `Source`s.
- Responses carry clear business structures (such as `GetDeliveryStatusResponse` containing `status`).

Example response contract:

~~~xml
<n:GetDeliveryStatusResponse
    xmlns:n="urn:example:notifications:v1">
    <n:status>DELIVERED</n:status>
</n:GetDeliveryStatusResponse>
~~~

Illustrative code using XJC-generated classes:

~~~java
GetDeliveryStatusRequest request =
        new GetDeliveryStatusRequest();
request.setEventId("EVT-1001");

Object raw = notificationWebServiceTemplate.marshalSendAndReceive(
        "https://partner.example.test/ws/notifications",
        request,
        new SoapActionCallback(
                "urn:example:notifications:GetDeliveryStatus"));

// Depending on XJC/JAXB bindings, raw may be JAXBElement<...>
// or a direct root object.
~~~

Never cast `raw` solely from the WSDL name; verify how JAXB binds root elements and how the marshaller is configured. If the response carries `status=PENDING`, the call **received a response**, yet the business event is not finished.

### 8.1. When a one-way call still uses this API

Some applications call a one-way operation via `marshalSendAndReceive` simply because a marshaller is already wired to send the request. However, that style can mislead readers into expecting a JAXB response. If your goal is confirming "no SOAP output" and recording the HTTP status, add transport tests, correlation logging, and partner acceptance checks.

In real contracts, consider callback/extractor APIs to **distinguish whether a message was extracted or not**, though even that never turns a Java return value into business confirmation.

### 8.2. What if a SOAP Fault occurs?

A SOAP Fault is not `GetDeliveryStatusResponse`. `WebServiceTemplate` normally detects Faults and throws `SoapFaultClientException` via the default fault resolver. Never write code expecting every error to return `null`:

~~~java
try {
    Object raw = notificationWebServiceTemplate
            .marshalSendAndReceive(uri, request);
    // raw belongs only to the non-fault / no-result path,
    // not proof of business completion.
} catch (SoapFaultClientException fault) {
    // Read fault code/reason/detail per contract.
}
~~~

`uri` and `request` are application variables; import `org.springframework.ws.soap.client.SoapFaultClientException`. Other failures such as TLS, HTTP gateways, XML parsing, and JAXB mapping are not necessarily caught by this exception type.

## 9. `sendSourceAndReceiveToResult(...)`: was a response written?

For direct XML exchange without JAXB, Spring-WS provides `sendSourceAndReceiveToResult` taking a request `Source` and response `Result`:

~~~java
import java.io.StringWriter;
import org.springframework.xml.transform.StringSource;
import javax.xml.transform.stream.StreamResult;

String requestXml =
        "<n:GetDeliveryStatusRequest " +
        "xmlns:n=\"urn:example:notifications:v1\">" +
        "<n:eventId>EVT-1001</n:eventId>" +
        "</n:GetDeliveryStatusRequest>";

StringWriter writer = new StringWriter();

boolean responseHandled =
        notificationWebServiceTemplate.sendSourceAndReceiveToResult(
                new StringSource(requestXml),
                new StreamResult(writer));

if (responseHandled) {
    String xml = writer.toString();
    // Parse XML payload per XSD and domain status.
} else {
    // No response was handled per this API's semantics.
    // Do not assume the event succeeded or failed.
}
~~~

This example assumes a configured **default URI**. Otherwise use an explicit-URI overload supported by your version or configure `template.setDefaultUri(...)`.

**The returned boolean does not mean HTTP 2xx, SOAP accepted, or business success.** On a SOAP Fault, the framework may invoke the fault resolver and throw before returning a boolean. Always check exception paths too.

### 9.1. Beware of `Result` even when `boolean` is `true`

A SOAP Envelope with an empty Body or missing expected payload can behave differently during `Source → Result` copying than a normal XML root response. Exact behavior depends on the stack and response. An empty `StringWriter` does not by itself prove the server omitted a SOAP Envelope.

Therefore, never treat:

~~~java
writer.toString().isEmpty()
~~~

as the sole check for **no SOAP response**. When you must tell them apart, use a `WebServiceMessage`-level extractor as shown next and test against concrete wire responses.

## 10. `sendAndReceive(callback, extractor)`: sharper message-level visibility

`WebServiceMessageCallback` prepares the request; `WebServiceMessageExtractor<T>` inspects the response message whenever the response path executes. This is the cleanest choice when you must separately observe **SOAP message presence** and **payload presence**.

Example using a Java 17 `record` as a non-null return value:

~~~java
import javax.xml.transform.Source;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamResult;
import java.io.StringWriter;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.xml.transform.StringSource;

record ResponseObservation(boolean soapMessageSeen,
                           boolean payloadPresent,
                           String payloadXml) {}

String payload =
        "<n:PublishEventRequest " +
        "xmlns:n=\"urn:example:notifications:v1\">" +
        "<n:eventId>EVT-1001</n:eventId>" +
        "<n:orderId>ORD-1001</n:orderId>" +
        "<n:occurredAt>2026-11-27T09:00:00+07:00</n:occurredAt>" +
        "</n:PublishEventRequest>";

ResponseObservation observation =
        notificationWebServiceTemplate.sendAndReceive(
            "https://partner.example.test/ws/notifications",
            message -> {
                TransformerFactory.newInstance()
                        .newTransformer()
                        .transform(
                            new StringSource(payload),
                            message.getPayloadResult());
                ((SoapMessage) message).setSoapAction(
                    "urn:example:notifications:PublishEvent");
            },
            message -> {
                Source source = message.getPayloadSource();
                if (source == null) {
                    return new ResponseObservation(true, false, "");
                }
                StringWriter output = new StringWriter();
                TransformerFactory.newInstance()
                        .newTransformer()
                        .transform(source, new StreamResult(output));
                return new ResponseObservation(
                    true, true, output.toString());
            });
~~~

**This example illustrates the callback APIs**, assuming trusted sources/payloads and compatible transport/SOAP version configuration. Checked XML transformation exceptions are permitted by the callback signatures; in production code, verify compilation on your version and handle exceptions properly.

Interpreting `ResponseObservation`:

- If the **extractor runs**, it returns a non-null object confirming a SOAP response message passed through the extractor.
- `payloadPresent=false` means the extractor observed `getPayloadSource()==null` in that runtime; it does not rule out a raw HTTP body earlier on the transport.
- If `observation==null`, extraction did not run because no applicable response message was present; still correlate sender, HTTP status, and extractor behavior per API.
- On a SOAP Fault, the fault resolver can intervene **before** the extractor; never rely on the extractor to catch all Faults.

This snippet creates a fresh `Transformer` per transform to avoid sharing mutable `Transformer` instances across requests. In production, harden XML factories against untrusted inputs and avoid dumping sensitive XML into logs.

## 11. `sendSourceAndReceive(...)` and the scope of `SourceExtractor`

`sendSourceAndReceive(...)` is a middle-ground API: the request passes as a `Source`, and a `SourceExtractor<T>` reads the **payload `Source`** rather than the full SOAP Envelope.

Example for `GetDeliveryStatus`:

~~~java
import java.io.StringWriter;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamResult;
import org.springframework.xml.transform.StringSource;

String requestXml =
        "<n:GetDeliveryStatusRequest " +
        "xmlns:n=\"urn:example:notifications:v1\">" +
        "<n:eventId>EVT-1001</n:eventId>" +
        "</n:GetDeliveryStatusRequest>";

String responsePayloadXml =
        notificationWebServiceTemplate.sendSourceAndReceive(
            "https://partner.example.test/ws/notifications",
            new StringSource(requestXml),
            source -> {
                StringWriter output = new StringWriter();
                TransformerFactory.newInstance()
                        .newTransformer()
                        .transform(source, new StreamResult(output));
                return output.toString();
            });
~~~

This is a **payload-reading example**, not delivery confirmation. When you need SOAP Headers, SOAP versions, actions, or Fault details, `SourceExtractor` is too narrow; use `WebServiceMessage` callbacks/extractors or client interceptors.

### 11.1. Does `SourceExtractor` see only the payload?

On the normal path, the extractor receives the `Source` of the **response payload**—the business XML inside the SOAP Body. It is not an API for accessing:

- Full HTTP status or headers.
- SOAP Headers (WS-Security, WS-Addressing, correlation IDs).
- The full SOAP Envelope.
- MIME/MTOM attachments across all implementations.
- Fault XML once intercepted by a fault resolver on the error path.

If the Body holds no payload, the extractor may receive no usable XML source; test how your API and implementation handle that case. **Never pass `null` into a `Transformer`** and blame every error on "empty server response."

### 11.2. Do not confuse the two XML APIs

`sendSourceAndReceiveToResult(...)` focuses on **writing the payload into a `Result`** and returning a boolean per overload semantics; `sendSourceAndReceive(...)` focuses on **returning `T` built by `SourceExtractor`**. Both differ from `sendAndReceive(callback, extractor)`, which exposes the full message object including SOAP headers and actions.

When the application needs exact HTTP statuses—such as separating 200, 202, and 204—never assume any of those three APIs returns the status code directly. **Observe transport via supported sender/callback hooks or HTTP integration tests**, avoiding fragile reliance on undocumented implementation details.

## 12. Is one-way "fire-and-forget"?

In business parlance, *fire-and-forget* suggests "send and ignore the reply." Over SOAP/HTTP, that phrasing misleads:

1. **In WSDL:** one-way has an input message and no output message.
2. **In Java APIs:** `WebServiceTemplate` calls are **synchronous over transport I/O**; the caller thread blocks while connecting, writing the request, and reading the HTTP reply.
3. **On the receiver:** it may enqueue for later work or fail prior to queuing.
4. **In business terms:** lacking a SOAP output does not guarantee "at most once", "exactly once", or completed work.

### 12.1. Three milestones to manage

~~~mermaid
sequenceDiagram
    participant C as SOAP Client
    participant G as HTTP Gateway
    participant S as SOAP Server
    participant Q as Queue/Worker
    C->>G: PublishEventRequest (eventId)
    G->>S: SOAP request
    S->>Q: Persist event
    S-->>G: HTTP 202, no SOAP Envelope
    G-->>C: HTTP 202
    Note over C: Knows HTTP replied; worker may not be done
    Q-->>S: Async processing
    Note over S: Separate status/receipt needed for reconciliation
~~~

**Transport responded** differs from **accepted durably**, which differs from **processed successfully**. The diagram assumes the server enqueues before returning 202, yet real implementations vary. The integration contract must specify which milestone is guaranteed rather than guessing from HTTP status codes.

### 12.2. Idempotency and retries

Suppose a client sends `PublishEventRequest` with `eventId=EVT-1001` and hits a **read timeout**. Two possibilities exist:

- The server never received or persisted the event.
- The server persisted the event, yet the HTTP response dropped on the network.

Retrying blindly can create duplicate records or events. For side-effecting workflows:

- Send a stable **event ID / idempotency key** across retries of the same event.
- Store and deduplicate incoming keys on the server per business rules.
- Expose a status query API or acknowledgment flow to inspect progress.
- Configure backoff, retry caps, and distinguish transient errors from non-retryable ones.
- Reconcile uncertain events rather than recording false successes.

**No `WebServiceTemplate` method provides business idempotency automatically** just because an operation is one-way.

### 12.3. Designing when synchronous confirmation is genuinely required

If callers must know whether processing succeeded **before proceeding**, change the contract to request–response with a response message:

~~~xml
<n:PublishEventResponse
    xmlns:n="urn:example:notifications:v1">
    <n:receiptId>RCPT-1001</n:receiptId>
    <n:status>ACCEPTED</n:status>
</n:PublishEventResponse>
~~~

Even `ACCEPTED` may still mean queued rather than fully processed. If completion must be verified, reflect that milestone in the response or provide a status-query operation. **Never unilaterally add an output message to a WSDL without assessing breaking changes for existing clients.**

## 13. `SOAPAction`, WS-Addressing, and Body in one-way calls

One-way does not exempt a call from **SOAP binding** compliance. Under SOAP 1.1, requests typically carry:

~~~http
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:notifications:PublishEvent"
~~~

and SOAP Body:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:n="urn:example:notifications:v1">
    <soap:Body>
        <n:PublishEventRequest>
            <n:eventId>EVT-1001</n:eventId>
            <n:orderId>ORD-1001</n:orderId>
            <n:occurredAt>2026-11-27T09:00:00+07:00</n:occurredAt>
        </n:PublishEventRequest>
    </soap:Body>
</soap:Envelope>
~~~

**Do not conflate three distinct items:**

- HTTP URL `https://partner.example.test/ws/notifications` delivers the message to the server.
- SOAP action `urn:example:notifications:PublishEvent` identifies the operation per binding/`@SoapAction`.
- Root QName `{urn:example:notifications:v1}PublishEventRequest` routes by payload, e.g., `@PayloadRoot`.

Changing one does not update the others. In Spring-WS, `SoapActionCallback` sets the action on the request message—**it never alters the XML root QName created by JAXB or `Source`**.

### 13.1. SOAP 1.2

SOAP 1.2 uses Envelope namespace `http://www.w3.org/2003/05/soap-envelope` and typically media type `application/soap+xml`. Actions can appear in the `action` parameter:

~~~http
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:notifications:PublishEvent"
~~~

Never blindly apply SOAP 1.1 `SOAPAction` header rules to SOAP 1.2 services. Client factory, WSDL binding, `Content-Type`, and Fault codes must match the version.

### 13.2. WS-Addressing is not HTTP `SOAPAction`

If the partner requires WS-Addressing, a SOAP Header may carry `wsa:Action`, `wsa:MessageID`, or `wsa:ReplyTo`. Some profiles/policies use `ReplyTo` for asynchronous response routing.

That does **not** mean every one-way SOAP service automatically uses WS-Addressing, or that `wsa:ReplyTo` works just by setting HTTP `SOAPAction`. Configure the exact standard/policy and test signed headers, address validation, routing errors, and correlation.

## 14. Missing SOAP response, SOAP Fault, and connection failure are three distinct paths

In production code, design an explicit **service-call outcome model** instead of returning raw `boolean` or `null` from wrappers:

| Outcome group | Observable signal | Handling approach |
| --- | --- | --- |
| No SOAP output as contract expects | Request sent over HTTP and received contract-compliant acknowledgment | Record transport acknowledgment; keep tracking event |
| SOAP response with business payload | JAXB/`Source` extractor receives response | Read status/details in payload; validate XSD |
| SOAP Envelope present with empty Body | SOAP message exists, no payload | Check WSDL: is empty Body allowed? |
| Empty `<AckResponse/>` present | Payload has root QName yet no child fields | Handle per response element contract |
| SOAP Fault present | Contract Fault code/reason/detail | Classify SOAP error; never treat as success |
| HTTP error returning HTML/JSON | No SOAP Envelope | Handle HTTP/proxy as transport failure |
| Connect timeout / DNS / TLS | No valid SOAP response | Report connection failure; apply retry/reconciliation |
| Read timeout after writing request | Unknown server-side outcome | Never retry writes without deduplication |
| JAXB unmarshal failure | XML cannot map to expected object | Check schema, root QName, adapters, compatibility |

### 14.1. Where are SOAP Faults handled?

With `WebServiceTemplate`, a SOAP Fault passes through fault detection and `FaultMessageResolver`, throwing `SoapFaultClientException` under default configuration. Classification pattern:

~~~java
import org.springframework.ws.soap.client.SoapFaultClientException;

try {
    Object response = notificationWebServiceTemplate
            .marshalSendAndReceive(
                    "https://partner.example.test/ws/notifications",
                    request);
    // Handle only the contract-compliant non-Fault path.
} catch (SoapFaultClientException fault) {
    String reason = fault.getFaultStringOrReason();
    // Read fault code/detail if published.
    // Never log secrets or raw SOAP messages verbatim.
}
~~~

Note: **whether a SOAP Fault occurs on a one-way operation** depends on the partner's binding and server behavior; a one-way WSDL simply omits a business output to unmarshal. HTTP transport can still fail, and some SOAP stacks still emit Faults on validation/security failures. Never design clients assuming "one-way never fails."

### 14.2. Never catch every exception and return "accepted"

Anti-pattern:

~~~java
try {
    template.marshalSendAndReceive(request);
    return true;
} catch (Exception ignored) {
    return true; // WRONG: silently ignores TLS, transport, XML errors...
}
~~~

This hides authentication failures, HTTP errors, gateway outages, and XML bugs. In payment or order pipelines, fake "success" causes silent event loss without reconciliation.

Distinguish:

1. **SOAP Fault**: structured SOAP error; inspect code and contract details.
2. **Transport failure**: DNS, connection, TLS, non-SOAP HTTP statuses, timeouts.
3. **XML conversion failure**: JAXB, XSD validation, parsing, namespaces.
4. **Business status**: `ACCEPTED`, `QUEUED`, `DELIVERED`, `REJECTED` per contract—**not identical to Java method return values**.

## 15. XML security, certificates, and WS-Security on SOAP clients

One-way clients still transmit sensitive payloads. Not waiting for a SOAP output never relaxes security requirements.

### 15.1. TLS/mTLS

- **HTTPS** protects the channel and authenticates the server via certificates.
- **mTLS** also authenticates the client via a client certificate when required.
- Manage truststores/keystores per environment and monitor expiration and rotation.
- Never disable hostname verification or skip certificate checks just "to make the SOAP client work."
- A TLS handshake error happens **before** any SOAP response arrives; never map it as a server-returned business SOAP Fault.

`WebServiceTemplate` uses an HTTP client/transport `WebServiceMessageSender`. Exact TLS and timeout configuration depends on the Spring-WS version, HTTP client implementation, and Spring Boot setup; never assume the template automatically picks up custom truststores merely because a bean exists in the context.

### 15.2. WS-Security

WS-Security may require tokens, timestamps, signatures, and encryption in the SOAP Header. A client sending a one-way operation may still need to sign requests and satisfy partner policies.

Questions to verify:

- Which parts must be signed or encrypted?
- Which headers require timestamps or username tokens?
- Which certificates does the partner trust?
- What clock-skew limits and replay protections apply?
- If the server returns signed SOAP Faults, does the client verify them?
- With async acknowledgments, how are correlation IDs and message IDs protected?

Never add headers to a message **after it has been signed** if doing so invalidates the signature. With a `ClientInterceptor` such as WSS4J's security interceptor, verify callback order and active policies.

### 15.3. Never log full XML by default

`PublishEventRequest` can contain order IDs, recipient identities, addresses, or shipping details. SOAP Headers can carry UsernameTokens and signatures. In production, prefer logging:

~~~text
eventId / correlationId
operation QName
SOAP version
endpoint logical name (no URLs with credentials)
transport outcome category
SOAP Fault code (if present)
durationMs
retryAttempt
~~~

For sensitive data, enforce masking, log access controls, and retention limits. Never serialize entire SOAP messages just for debugging, as large payloads/attachments and credentials can leak.

### 15.4. Direct XML parsing

When using `sendSourceAndReceive(...)` or `sendAndReceive(...)` with `Source`/`Transformer`, harden parsers and block DTDs, external entities, and external stylesheet access on untrusted XML sources. XSD validation is necessary yet does not replace pre-parse XXE hardening. With JAXB, align schema validation with contract requirements; successful unmarshalling alone does not verify every XSD facet.

## 16. Building a client wrapper with explicitly named outcomes

To keep `null`/`boolean` misunderstandings out of business layers, build an adapter with clear outcome types:

~~~java
public enum PublishTransportOutcome {
    HTTP_ACK_OBSERVED,
    SOAP_RESPONSE_OBSERVED,
    SOAP_FAULT,
    TRANSPORT_FAILURE,
    UNKNOWN_AFTER_SEND
}
~~~

This is an **illustrative model**, not a Spring-WS enum or built-in classifier. Selecting `HTTP_ACK_OBSERVED` requires observing the transport status through an appropriate hook; `marshalSendAndReceive`'s return value alone is insufficient.

For business tracking, maintain a separate model:

~~~java
public enum DeliveryBusinessStatus {
    UNKNOWN,
    ACCEPTED,
    QUEUED,
    DELIVERED,
    REJECTED
}
~~~

Separating **transport outcome** from **business status** prevents the system from:

- Marking `DELIVERED` immediately on HTTP 202.
- Retrying blindly when errors are non-transient vs. transient Faults.
- Skipping reconciliation on uncertain outcomes.
- Merging transport error, SOAP Fault, and business rejection metrics.
- Updating accounting records or firing completion notifications off a Java `null`.

### 16.1. Never mask uncertainty

A client wrapper must not coerce every `null` into `HTTP_ACK_OBSERVED`. When observations are insufficient to classify:

~~~text
UNKNOWN_AFTER_SEND
~~~

is far more accurate than guessing "success" or "failed." Use a stable event ID to query the receiver. Even when an HTTPS call succeeds, confirm in the contract which workflow milestone the acknowledgment represents.

### 16.2. When to choose request–response instead of one-way?

| Business requirement | Typically suitable design |
| --- | --- |
| Fire signal with outbox/queue and separate reconciliation | WSDL one-way can fit |
| Must receive a receipt ID for later lookup | Request–response returning `ReceiptResponse` |
| Must know processing outcome synchronously within the call | Request–response with status or typed Fault |
| Huge payload, async processing | One-way or submit+poll, per partner support |
| Client must distinguish accepted/rejected synchronously | Contract must declare explicit reply signals |

No single default fits every system. SOAP contracts, idempotency properties, and SLAs matter far more than whether a Java method returns `void` or `Object`.

## 17. Layered testing strategy

Testing this problem properly requires distinguishing **WSDL**, **SOAP messages**, and **HTTP transport**. A test that merely invokes a Java method or asserts `result == null` is not enough.

### 17.1. Testing matrix

| Case | What to observe |
| --- | --- |
| WSDL `PublishEvent` has `wsdl:input` only | Truly one-way contract, no `wsdl:output` |
| WSDL `GetDeliveryStatus` has input/output | Request–response contract with output schema |
| HTTP 202, 0-byte body | Client API handles missing SOAP response without assuming business completion |
| SOAP Envelope with `<Body/>` | Distinguishes existing SOAP message from missing payload |
| SOAP Body with `<AckResponse/>` | Has payload root QName despite zero child fields |
| SOAP response with `xsi:nil="true"` | Distinguishes XSD nil from absent message |
| SOAP Fault `Client/Sender` | Takes SOAP error path; never treated as accepted |
| SOAP Fault `Server/Receiver` | Classified per contract; no blind retries |
| HTTP 500 + HTML | Reports HTTP/proxy error; never parsed as SOAP Fault |
| HTTP 404/405/415 | Checks URL, method, Content-Type, and SOAP binding |
| DNS/connect timeout | Transport error; request may never have been sent |
| Read timeout after writing request | Uncertain outcome; triggers reconciliation |
| SOAP 1.1 vs. SOAP 1.2 | Envelope, action, media type, and binding align |
| `SOAPAction` mismatches QName | Server follows real mapping/policy; check consistency |
| JAXB response missing required element | XSD validation or unmarshalling reports error properly |
| Repeated requests with identical event ID | Server deduplicates per idempotency contract |
| Wrong WS-Security signature/token | Rejected per security policy |
| Untrusted TLS certificate | TLS fails before SOAP; never treated as empty response |

### 17.2. Testing Spring-WS clients with mocks

`MockWebServiceServer` is useful for verifying **request payloads**, SOAP actions, and response bodies on `WebServiceTemplate` at the Spring-WS layer:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import java.io.StringWriter;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamResult;
import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

class NotificationClientTest {
    @Test
    void readsDeliveryStatusResponse() {
        WebServiceTemplate template = new WebServiceTemplate();
        MockWebServiceServer server =
                MockWebServiceServer.createServer(template);

        String requestXml =
                "<n:GetDeliveryStatusRequest " +
                "xmlns:n=\"urn:example:notifications:v1\">" +
                "<n:eventId>EVT-1001</n:eventId>" +
                "</n:GetDeliveryStatusRequest>";

        String responseXml =
                "<n:GetDeliveryStatusResponse " +
                "xmlns:n=\"urn:example:notifications:v1\">" +
                "<n:status>DELIVERED</n:status>" +
                "</n:GetDeliveryStatusResponse>";

        server.expect(payload(new StringSource(requestXml)))
              .andRespond(withPayload(new StringSource(responseXml)));

        String actual = template.sendSourceAndReceive(
                "https://partner.example.test/ws/notifications",
                new StringSource(requestXml),
                source -> {
                    StringWriter output = new StringWriter();
                    TransformerFactory.newInstance()
                            .newTransformer()
                            .transform(source, new StreamResult(output));
                    return output.toString();
                });

        assertTrue(actual.contains("DELIVERED"));
        server.verify();
    }
}
~~~

This test sends a request through `WebServiceTemplate` and confirms the mock server received the expected XML. It is an **illustrative Spring-WS-level test**, not an end-to-end HTTP(S) test. `contains("DELIVERED")` only checks substring presence; for strict contract-first tests, parse the XML and assert QName, namespace, value, and XSD conformance. Include the matching Spring-WS test dependency.

Mock tests verify SOAP XML at the template layer, yet **do not prove** a real remote server returns HTTP 202 with no body, nor do they test TLS, reverse proxies, or HTTP status codes. Some mock frameworks do not accurately simulate zero-body replies or dropped connections; never fake mock responses to conclude one-way works in production.

### 17.3. Testing real HTTP(S) or a controlled stub server

To reliably separate:

1. Server returning HTTP 202 with no body.
2. Server returning HTTP 200 with empty SOAP Envelope/Body.
3. Server returning HTTP 200 with `<AckResponse/>`.
4. Server returning HTTP 500 with SOAP Fault.
5. Gateway returning HTTP 502 with HTML.
6. Server responding slower than read timeout.

use an HTTP test server/gateway where you control exact status, headers, and body, and run the **real `WebServiceTemplate`** through its configured message sender. Observe exact return values and exceptions for your Spring-WS version instead of guessing from docs or mocks.

### 17.4. Prefix-independent XML fixtures

When asserting SOAP XML, compare **expanded QNames** (namespace URI + local name), values, and schemas—never require identical prefixes or whitespace. For example:

~~~xml
<n:PublishEventRequest xmlns:n="urn:example:notifications:v1"/>
~~~

and:

~~~xml
<p:PublishEventRequest xmlns:p="urn:example:notifications:v1"/>
~~~

share the same root QName. By contrast:

~~~xml
<PublishEventRequest/>
~~~

has no namespace and is not contract-equivalent.

## 18. Practice scenario: two partners both yielding `null`

An integration team calls two SOAP services:

**Partner A** publishes WSDL operation `PublishEvent` with input only. When called, it returns HTTP 202 with no SOAP body. `marshalSendAndReceive` on the client returns `null`.

**Partner B** publishes request–response operation `GetAck` with output element `AckResponse` marked `nillable="true"`. It returns a SOAP Envelope containing `<AckResponse xsi:nil="true"/>`; depending on DTO/root handling, JAXB mapping can also yield `null`.

The team has this code:

~~~java
Object result = template.marshalSendAndReceive(uri, request);
if (result == null) {
    markAsDelivered();
}
~~~

**Answer:**

1. Does `null` mean the same thing in both cases?
2. Does Partner A's 202 prove the event finished processing?
3. What should you inspect to know whether Partner B sent a SOAP Envelope?
4. If Partner A hits a read timeout after sending, should you retry with a new event ID?
5. Can `sendAndReceive(callback, extractor)` help distinguish a response message from an empty payload?
6. When must you update the WSDL instead of just client code?

**Suggested answers:**

1. **No.** A may have no SOAP response; B has a SOAP message with an XSD nil element.
2. **No.** HTTP 202 does not commit worker completion; you need a receipt/status contract or reconciliation.
3. Inspect the SOAP Envelope/Body and QName using a message-level extractor or real HTTP tests rather than looking only at JAXB return values.
4. **No.** Reuse the same idempotency key / event ID for the same event and reconcile the uncertain outcome.
5. **Yes.** Returning a non-null sentinel object from the extractor reveals whether extraction ran and inspected the payload, while still testing Fault/transport paths separately.
6. When business needs demand receipts, synchronous status, or typed outputs absent from a one-way WSDL; that is a contract change requiring partner agreement and compatibility testing.

### 18.1. Extended hands-on exercise

Build a SOAP client for `PublishEventRequest` and `GetDeliveryStatusRequest` per section 4's contract:

- Generate JAXB classes from the XSD using tooling matching your Java/Jakarta stack.
- Configure `WebServiceTemplate`, SOAP version, and `SoapActionCallback`.
- Implement one JAXB path (`marshalSendAndReceive`) and one XML path (`sendAndReceive(callback, extractor)`).
- Create HTTP test fixtures for 202/no body, empty Envelope/Body, empty `AckResponse`, and SOAP Fault.
- Record **transport outcome** and **business status** in two separate fields.
- Configure HTTP connect/read timeouts and bounded retries keeping the event ID stable.
- Add XML namespace/XSD checks and WS-Security/TLS when required by contract.
- Log safe metadata only, never dumping tokens or full SOAP messages.

**Passing criteria:** the system never marks delivery complete merely from Java `null`/`true`, never mistakes SOAP Faults for HTTP errors, and supports reconciling uncertain post-send outcomes.

## 19. Common anti-patterns

| Anti-pattern | Why it fails | Replacement |
| --- | --- | --- |
| "One-way means the Java call doesn't wait on the network" | HTTP sender still performs synchronous I/O per API | Define transport timeouts and acceptance contracts |
| "`marshalSendAndReceive()==null` means accepted" | `null` carries no single business status | Dedicated receipt/status or controlled transport observation |
| "`sendSourceAndReceiveToResult` returning `true` means delivered" | Boolean reflects response-path handling, not delivery | Inspect payload/status and reconcile |
| "Empty SOAP Body means no HTTP response" | An Envelope can exist with an empty Body | Inspect both message and HTTP layers |
| "`<AckResponse/>` means no payload" | It carries a response element QName | Validate XSD and handle per contract |
| "One-way never returns a Fault" | Transport/SOAP faults can still occur per binding | Classify errors and test the full stack |
| "HTTP 202 proves the transaction finished" | 202 is not the final business outcome | Query progress or receipt |
| "On timeout, resend with a different event ID" | Risks creating duplicate records | Stable idempotency key and reconciliation |
| "Mock SOAP tests pass so TLS/proxies work" | Mocks cannot replace wire transport | Run HTTP(S) integration tests |
| "Select services solely by `SOAPAction`" | Action, payload QName, and URL are distinct | Align WSDL, binding, and dispatcher |
| "Log full messages for debugging" | Exposes tokens, PII, and large attachments | Log metadata with masking |
| "JAXB errors are SOAP Faults too" | XML binding failures differ from server Faults | Classify errors by layer |

## 20. Pre-production checklist for one-way SOAP calls

1. **WSDL:** is the operation truly input-only, or does it return an empty output element?
2. **Binding:** SOAP 1.1 or 1.2, action, `Content-Type`, and endpoint URL?
3. **XSD:** root QNames, `minOccurs`/`nillable`, XML date/time, enums, and numeric types agreed?
4. **Client API:** do you need JAXB objects, XML payload `Source`, or full SOAP message inspection?
5. **Return semantics:** how are `null`, boolean, and extractor results interpreted in your actual API?
6. **HTTP behavior:** verified exact status codes and SOAP body presence via tests?
7. **Acceptance:** does 200/202 mean "received", "durably persisted", or "fully processed"?
8. **Faults:** SOAP Fault codes/details separated from non-SOAP HTTP errors?
9. **Timeouts:** connect/read timeouts, backoff, and retry policies aligned with business rules?
10. **Idempotency:** when retrying with the same event ID, does the server deduplicate cleanly?
11. **Reconciliation:** is there a status operation or callback to verify async outcomes?
12. **Security:** TLS/mTLS, WS-Security tokens/signatures, certificates, and logging policies verified?
13. **Parsers:** XML external entities/DTDs blocked and input limits enforced?
14. **Testing:** tested 202/no body, empty SOAP Body, nil, empty elements, Faults, and timeouts?
15. **Compatibility:** verified against real partner WSDL/XSD, JAXB runtime, and partner implementation?

## 21. Key takeaways

- **WSDL one-way** means an operation declares input without normal output; it does **not** guarantee "no HTTP waiting" or completed business work.
- **No SOAP response**, **SOAP Envelope with empty Body**, **empty response element**, and **`xsi:nil`** are **distinct states**.
- **`marshalSendAndReceive`** returns the JAXB unmarshalled value when a matching response exists; `null` is not a business `accepted`/`delivered` status code.
- **`sendSourceAndReceiveToResult`** uses `Source`/`Result` and returns a boolean reflecting API response handling—not business success.
- **`sendSourceAndReceive`** uses `SourceExtractor` on payloads; **`sendAndReceive(callback, extractor)`** exposes `WebServiceMessage` for message-level observation.
- **Callbacks/extractors do not guarantee transaction completion.** Confirming completion requires receipts, status contracts, event IDs, and reconciliation.
- **SOAP Faults** must be separated from normal JAXB replies, HTML HTTP errors, TLS failures, and timeouts.
- **`SOAPAction`, root payload QName, and endpoint URL** are three separate concerns that must all align with XSD/WSDL and bindings.
- **Retrying side-effecting operations** requires idempotency; read timeouts can leave outcomes uncertain.
- In contract-first Spring-WS integration, test **XML/schemas, SOAP versions, WS-Security, certificates, HTTP transport, and business acknowledgments** together for reliable enterprise operations.
