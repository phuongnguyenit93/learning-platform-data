# @Address and Recipient Address Constraints

## 1. The Problem: HTTP URL Is Right, Yet No Endpoint Is Selected

A **Spring Web Services (Spring-WS)** application receives a SOAP request at `https://gateway.example.test/ws/orders`. The client sends XSD-valid XML and sets WS-Addressing `wsa:Action` to the `GetOrder` operation, yet the server fails to find a matching endpoint.

On inspection, the development team sees the endpoint class has:

~~~java
@Endpoint
@Address("https://services.example.test/soap/orders/v1")
public class OrderEndpoint {
    @Action("urn:example:orders:v1:GetOrder")
    // ...
}
~~~

Meanwhile, the client's SOAP Header says:

~~~xml
<wsa:To xmlns:wsa="http://www.w3.org/2005/08/addressing">
    https://gateway.example.test/ws/orders
</wsa:To>
~~~

The issue is not necessarily in XSD, JAXB, or HTTP routing. When Spring-WS uses **`AnnotationActionEndpointMapping`**, the class-level **`@Address`** annotation is an additional condition: its value is compared against the request's **destination** (typically read from `wsa:To`). `@Action` may match, but if `To` does not match `@Address`, this mapping will not select that method.

This is the difference between **physical connection address** and **message-level recipient address**.

Within the **WS-Addressing** chapter, this lesson focuses on:

- Properly understanding `@Address`: where it is declared, what it means, and how it matches `wsa:To`.
- Distinguishing `@Address` from `@Action`, `@PayloadRoot`, HTTP endpoint URL, WSDL `soap:address`, and `wsa:ReplyTo`.
- Configuring Spring-WS servers/clients **contract-first** with XSD/WSDL and real endpoints.
- Handling proxies, gateways, multi-tenancy, WS-Addressing versions, and endpoint mapping conflicts.
- Enforcing WS-Security, SOAP Faults, endpoint references, asynchronous callbacks, and interoperability testing.

**Core takeaway:** `@Address` does not create an HTTP route; it **constrains the destination address in the SOAP Header** when a WS-Addressing endpoint mapping participates in endpoint selection.

## 2. WS-Addressing Decouples Message Routing from Transport

WS-Addressing defines a set of **Message Addressing Properties (MAPs)** typically represented as SOAP Header elements. Rather than relying solely on the transport URL, a message can explicitly specify its **logical destination**, **operation intent**, and **reply destination**.

An illustrative SOAP request using WS-Addressing 1.0:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">

    <env:Header>
        <wsa:To env:mustUnderstand="true">https://services.example.test/soap/orders/v1</wsa:To>
        <wsa:Action env:mustUnderstand="true">urn:example:orders:v1:GetOrder</wsa:Action>
        <wsa:MessageID>urn:uuid:3a19d520-8196-4bd7-9301-4a7ac3340b12</wsa:MessageID>
        <wsa:ReplyTo>
            <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
        </wsa:ReplyTo>
    </env:Header>

    <env:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1001</ord:orderId>
        </ord:GetOrderRequest>
    </env:Body>
</env:Envelope>
~~~

Here:

- The SOAP **Envelope** uses SOAP 1.2.
- WS-Addressing **Headers** use the `http://www.w3.org/2005/08/addressing` namespace.
- `wsa:To` identifies the **message's** destination address, which may differ from the reverse proxy connection URL.
- `wsa:Action` indicates the intent/operation the message requests.
- `wsa:MessageID` enables message correlation and supports observability/reconciliation in integrations.
- `wsa:ReplyTo` indicates where replies should go; `anonymous` typically binds replies to the current request channel.
- `ord:GetOrderRequest` sits in the SOAP Body per **business XSD**, independent of the WS-Addressing namespace.

This sample XML does not imply every partner must send those exact headers in that exact way. Required properties and default semantics depend on the agreed **WS-Addressing version, message exchange pattern, binding, and policy**.

### 2.1. Important MAP Table

| Property | Typical SOAP Header element | Meaning | Directly drives `@Address`? |
| --- | --- | --- | --- |
| Destination | `wsa:To` | Destination address of the message | **Yes**, when annotation is present and Action mapping is used |
| Action | `wsa:Action` | Intent/operation of the message | No; ties to `@Action` on the method |
| Reply endpoint | `wsa:ReplyTo/wsa:Address` | Target for normal replies | **No** |
| Fault endpoint | `wsa:FaultTo/wsa:Address` | Target for Faults | **No** |
| Message ID | `wsa:MessageID` | Message identifier | No |
| Relationship | `wsa:RelatesTo` | Relates a response to another message | No |
| From endpoint | `wsa:From/wsa:Address` | Message source info | No |

`@Address` does **not** inspect `ReplyTo`, `FaultTo`, or `MessageID`. Those properties have separate security and response-delivery responsibilities.

### 2.2. Two Addressing Layers in Flow

~~~mermaid
flowchart LR
    C["SOAP client"] -->|"HTTPS POST: gateway URL"| G["API Gateway"]
    G -->|"forward /ws/orders"| S["MessageDispatcherServlet"]
    S --> M["AnnotationActionEndpointMapping"]
    H["SOAP Header: To + Action"] --> M
    M -->|"Action and To match"| E["@Endpoint method"]
    M -->|"To mismatches @Address"| N["Mapping does not select this method"]
~~~

The two layers—**HTTP forwarding** and **WS-Addressing matching**—do not synchronize each other automatically. The gateway successfully forwarding a request to the servlet does not prove `wsa:To` is right; a valid `wsa:To` does not automatically open a network connection to that URL.

## 3. What Is `@Address` Actually?

Fully qualified name:

~~~java
org.springframework.ws.soap.addressing.server.annotation.Address
~~~

Characteristics of this annotation:

- Applies at the **class level** (`@Target(TYPE)`), not on parameters or methods.
- Has one mandatory string value (`String value()`) representing the WS-Addressing destination handled by the endpoint class.
- When `AnnotationActionEndpointMapping` runs, the `@Address` value is matched against the incoming message's **destination**.
- If `@Address` is omitted, `@Action` mapping can **skip the destination check** for that endpoint method.

Template:

~~~java
@Endpoint
@Address("https://services.example.test/soap/orders/v1")
public class OrderEndpoint {
    // @Action methods in this class are subject to the address constraint.
}
~~~

Do not assume placing `@Address` on a class creates a servlet at that URL or updates `soap:address` in the WSDL.

### 3.1. Combining with `@Action` on Methods

Fully qualified name:

~~~java
org.springframework.ws.soap.addressing.server.annotation.Action
~~~

`@Action` applies at the **method level** and maps the WS-Addressing `Action` value to a handler.

~~~java
@Endpoint
@Address("https://services.example.test/soap/orders/v1")
public class OrderEndpoint {

    @Action("urn:example:orders:v1:GetOrder")
    public Source getOrder(/* ... */) {
        // ...
    }

    @Action("urn:example:orders:v1:CancelOrder")
    public Source cancelOrder(/* ... */) {
        // ...
    }
}
~~~

With `AnnotationActionEndpointMapping`, the two methods have distinct `Action` values while sharing the **same destination constraint** from the class-level annotation. Within the same system, another endpoint can declare a different `@Address` representing a different logical target.

### 3.2. Reading the Mapping Condition Accurately

When this WS-Addressing-based mapping is consulted:

~~~text
Does incoming message Action have a matching @Action method?
    |
    +-- No  -> mapping does not select a method
    |
    +-- Yes -> does the endpoint class have @Address?
                  |
                  +-- No  -> no To constraint applied from @Address
                  |
                  +-- Yes -> does incoming destination (To) match the address?
                                   |
                                   +-- Yes -> method is a valid candidate
                                   |
                                   +-- No  -> mapping does not select this method
~~~

This covers **handler selection logic**, not every other WS-Addressing validation/protocol check. Furthermore, Spring-WS may have **multiple `EndpointMapping` beans**; this mapping declining a handler **does not prevent** another mapping or a default endpoint from being tried afterward.

### 3.3. Do Not Mistake It for a Security Annotation

`@Address` does not verify whether:

- The caller authenticated via certificates, HTTP auth, or WS-Security.
- The SOAP Header is signed and tamper-protected.
- The user/tenant has permission to invoke `CancelOrder`.
- The XML Body is XSD-valid and covered by a valid signature.
- `ReplyTo`/`FaultTo` point to a safe host.

A client can supply any `wsa:To` absent proper authentication and integrity checks. Therefore, **never use `@Address` alone as a multi-tenant authorization barrier or security boundary**.

## 4. Core Rule: Matches `wsa:To`, Not HTTP URL

Consider this topology:

~~~text
Client calls HTTPS:
  https://api.example.test/partner/orders

Gateway rewrites to:
  http://orders-service:8080/ws/orders

Logical WS-Addressing To:
  https://services.example.test/soap/orders/v1

@Address on endpoint:
  https://services.example.test/soap/orders/v1
~~~

This can be a **valid configuration** if the gateway, SOAP stack, and partner policy allow separating transport address from message destination. In that case, HTTP POST still hits the gateway, while `@Address` compares against the logical destination.

| Component | Example | Role |
| --- | --- | --- |
| Client connection URL | `https://api.example.test/partner/orders` | Physical network/HTTP address |
| Internal container URL | `http://orders-service:8080/ws/orders` | Address after proxy rewrite |
| `soap:address location` in WSDL | May be the public URL clients connect to | Describes transport endpoint |
| `wsa:To` | `https://services.example.test/soap/orders/v1` | Destination inside the message |
| `@Address` | `https://services.example.test/soap/orders/v1` | Constraint on destination |
| `wsa:Action` | `urn:example:orders:v1:GetOrder` | Selects method via `@Action` |

There is no rule that “`@Address` must always equal `soap:address`.” **However, unless you have a reason to separate logical destinations, keeping them aligned is simpler and less error-prone.** When intentionally different, document it clearly in integration specs and test both the HTTP URL and WS-Addressing `To`.

### 4.1. URI Differences That Easily Cause Mismatches

In our example:

~~~text
Valid:   https://services.example.test/soap/orders/v1
Wrong:   https://services.example.test/soap/orders/v1/
Wrong:   http://services.example.test/soap/orders/v1
Wrong:   https://services.example.test/soap/orders/v2
Wrong:   https://api.example.test/partner/orders
~~~

Differences in `http`/`https`, path, version, or a trailing `/` can cause the URI not to match `@Address`. **Do not rely on proxies or endpoint mappings normalizing equivalent URIs automatically.** Spring-WS works with `URI` values and compares them per implementation logic; in practice, agree on a canonical URI and test the exact wire value.

Other details to watch: explicit `:443` ports, query strings, percent-encoding, host aliases, context paths, and proxy-rewritten hostnames. Never apply ad-hoc “normalization” that alters contractual URIs.

### 4.2. What If `wsa:To` Is Missing?

No single outcome applies to every profile. WS-Addressing versions and SOAP stacks have their own rules for message addressing properties, defaults, and Faults.

At the `@Address` comparison step, if the incoming destination **does not supply a matching value**, a method carrying the address constraint will typically not be selected by this mapping. Prior to that, however:

- The message may fail WS-Addressing processing for missing a mandatory MAP per policy.
- An implementation-specific mechanism might derive a destination from transport.
- Another mapping that does not require `To` might be tried.

Hence, **testing requests missing `To`** must inspect the actual endpoint invoked, SOAP Fault, and HTTP status under your exact version. Never treat “right URL path” as a guaranteed substitute for `To`.

### 4.3. What If the Class Has No `@Address`?

By the semantics of `AnnotationActionEndpointMapping`, when the annotation is absent, the class-level address constraint is **omitted** for that endpoint: `@Action` mapping can still succeed even when `wsa:To` varies.

This is an intentional design choice, not behavior to abuse to bypass WS-Addressing policy. If the contract mandates a fixed destination, declare `@Address`, test it, and also verify security and mapping precedence.

## 5. Contract-First Example with an Orders XSD

A contract-first service defines its payload in XSD; WS-Addressing headers live **outside** the business schema.

File `src/main/resources/xsd/orders.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{4,12}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="tns:OrderIdType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

The global element `GetOrderRequest` has QName `{urn:example:orders:v1}GetOrderRequest`. It is **neither** `wsa:Action` nor `wsa:To`. Three values are defined in three places:

~~~text
XSD:
  {urn:example:orders:v1}GetOrderRequest

WS-Addressing header:
  To     = https://services.example.test/soap/orders/v1
  Action = urn:example:orders:v1:GetOrder

HTTP:
  POST https://api.example.test/partner/orders
~~~

### 5.1. WSDL: Publishing Transport and Operations

WSDL 1.1 describes operations, messages, and SOAP bindings. A `wsdl:service` fragment:

~~~xml
<wsdl:service name="OrderService">
    <wsdl:port name="OrdersSoapPort"
               binding="tns:OrdersSoapBinding">
        <soap:address
            location="https://api.example.test/partner/orders"/>
    </wsdl:port>
</wsdl:service>
~~~

This is a **WSDL excerpt**, assuming `wsdl:definitions` declares `wsdl`, `tns`, and `soap` along with complete port/binding/message definitions.

**`soap:address` here is the published transport endpoint**. It is not the Java `@Address` annotation. If a partner requires a logical `wsa:To` distinct from the HTTP URL, publish that requirement explicitly via WS-Addressing-compatible documentation/metadata/policy rather than making clients guess.

`DefaultWsdl11Definition` can help generate a WSDL from XSD by convention, yet **do not assume** it automatically emits all WS-Addressing metadata/policies or aligns `@Address` with `soap:address`. For strict integrations, inspect the actual static/dynamic WSDL served.

### 5.2. Payload QName Is Not Changed by `To`

A SOAP Body:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
~~~

does not turn into a `CancelOrder` operation merely by changing `wsa:To`. When `AnnotationActionEndpointMapping` selects methods by `@Action`, switching operations properly requires the right Action and a contract-valid Body. Never use `To` as an “implicit business parameter” to replace the schema.

## 6. Spring-WS Server: `@EnableWs`, `@Endpoint`, `@Action`, and `@Address`

Across modern Spring-WS versions supporting Java configuration, `@EnableWs` loads annotation endpoint infrastructure via `WsConfigurationSupport`. Commonly registered mappings:

| EndpointMapping | Condition to select method | Typical default order |
| --- | --- | --- |
| `PayloadRootAnnotationMethodEndpointMapping` | `@PayloadRoot` and root QName | 0 |
| `SoapActionAnnotationMethodEndpointMapping` | `@SoapAction` and HTTP SOAPAction | 1 |
| **`AnnotationActionEndpointMapping`** | **`@Action`, plus optional `@Address`/destination** | **2** |

This ordering is documented in Spring-WS Java configuration; if your application **replaces/customizes mappings or runs another generation**, inspect the runtime beans and `order` values. Mappings with lower order values are evaluated first.

### 6.1. Entry Point and Configuration

~~~java
package example.orders.ws;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderSoapApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderSoapApplication.class, args);
    }
}
~~~

~~~java
package example.orders.ws;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;

@Configuration
@EnableWs
public class SpringWsConfig {
    // Spring-WS annotation endpoint infrastructure.
}
~~~

When Boot manages SOAP servlet registration and the version supports the property, you can use:

~~~properties
server.port=8080
spring.webservices.path=/ws
~~~

If the application declares `ServletRegistrationBean<MessageDispatcherServlet>` manually, verify the active mapping and Boot's back-off behavior; never register two overlapping SOAP servlets just to configure WS-Addressing.

### 6.2. Endpoint Using Only the WS-Addressing Strategy in This Example

~~~java
package example.orders.ws;

import javax.xml.transform.Source;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.addressing.server.annotation.Action;
import org.springframework.ws.soap.addressing.server.annotation.Address;
import org.springframework.xml.transform.StringSource;

@Endpoint
@Address("https://services.example.test/soap/orders/v1")
public class OrderAddressingEndpoint {

    @Action(
        value = "urn:example:orders:v1:GetOrder",
        output = "urn:example:orders:v1:GetOrderResponse",
        fault = "urn:example:orders:v1:GetOrderFault"
    )
    @ResponsePayload
    public Source getOrder(@RequestPayload Source request) {
        // Routing demo; does not parse/query data in the request yet.
        return new StringSource(
                "<o:GetOrderResponse " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:status>FOUND</o:status>" +
                "</o:GetOrderResponse>");
    }
}
~~~

Explanation:

1. `@Endpoint` marks the class as a Spring-WS endpoint.
2. **`@Address` on the class** restricts the logical destination address the class accepts.
3. **`@Action.value` on the method** identifies the WS-Addressing request Action.
4. `@Action.output` declares the WS-Addressing Action for the response.
5. `@Action.fault` declares the WS-Addressing Action for fault responses under the framework mechanism.
6. `@RequestPayload`/`@ResponsePayload` map XML payloads to Java arguments/return values.

`output` and `fault` are optional attributes of `@Action`. They govern the **WS-Addressing header of outgoing messages**, not automatic response XSD generation or typed SOAP Fault details. The response/fault contract must still be designed and tested independently.

This is a **routing test endpoint**, not full business logic: the method returns fixed XML. Production systems must parse/validate XML, use JAXB where appropriate, and enforce authentication, authorization, validation, and SOAP Fault mapping per contract.

**Intentional in this example:** neither `@PayloadRoot` nor `@SoapAction` is placed on the same method, preventing another mapping from selecting the method before `AnnotationActionEndpointMapping` can evaluate `@Address`.

### 6.3. What If Both `@PayloadRoot` and `@Action` Are Present?

Confusing example:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest")
@Action("urn:example:orders:v1:GetOrder")
public Source getOrder(/* ... */) {
    // ...
}
~~~

When `@EnableWs` creates endpoint mappings in default order, **`PayloadRootAnnotationMethodEndpointMapping` has higher precedence than `AnnotationActionEndpointMapping`**. If the root QName matches and the first mapping selects the method, the addressing mapping's `@Address` constraint may **never be consulted when deciding handler selection**.

This is risky if the team relies on `@Address` to enforce `To`. To guarantee a strict policy:

- Choose **one primary routing strategy** for critical operations.
- If Action, `To`, and QName must all be valid together, **enforce the extra checks via a proper policy/interceptor** and tests instead of expecting annotation order to behave like a logical AND.
- Inspect the live `EndpointMapping` beans and their `order` values in the context.
- Never treat `@Address` as authorization; validate signed headers and caller permissions independently.

### 6.4. Avoid Registering Redundant Duplicate Addressing Mappings

With `@EnableWs`, Java configuration normally registers `AnnotationActionEndpointMapping` already. Do not declare an extra duplicate `@Bean AnnotationActionEndpointMapping` simply because an endpoint uses `@Address`: doing so can create multiple mappings with mismatched interceptors or versions.

If deploying via XML/WAR or custom infrastructure, verify whether the mapping is already active in your version before declaring one manually. **Bean existence** and **bean participation in the dispatcher** must be verified separately.

## 7. Client Side: `ActionCallback` and Explicit `To` Address

Spring-WS provides a callback for **WS-Addressing**:

~~~java
org.springframework.ws.soap.addressing.client.ActionCallback
~~~

Do not confuse it with the SOAP Action callback:

~~~java
org.springframework.ws.soap.client.core.SoapActionCallback
~~~

| Callback | What it sets | Role |
| --- | --- | --- |
| `ActionCallback` | WS-Addressing `wsa:Action`, `wsa:To`, and related MAPs | Controls addressing headers inside the SOAP Envelope |
| `SoapActionCallback` | Binding/transport SOAP action | SOAP binding header/action; does not create full WS-Addressing MAPs |

When the server uses `@Action` + `@Address`, **`ActionCallback`** is the right starting point for clients to declare the proper message destination.

### 7.1. Callback Taking Only Action: `To` Usually Comes from Connection URI

~~~java
import org.springframework.ws.soap.addressing.client.ActionCallback;

ActionCallback callback = new ActionCallback(
        "urn:example:orders:v1:GetOrder");
~~~

Per the Spring-WS API, this single-argument constructor uses **WS-Addressing 1.0** and initializes `To` from the **connection URI** by default.

If the client calls:

~~~text
https://api.example.test/partner/orders
~~~

then the default `To` can become that very URI. If the server declares:

~~~java
@Address("https://services.example.test/soap/orders/v1")
~~~

the request has the right Action but a **different `To`**; `AnnotationActionEndpointMapping` may fail to select the method.

This is a frequent issue behind reverse proxies: developers change the HTTP URL without noticing the WS-Addressing Header changed too.

### 7.2. Callback with Explicit `Action`, Version, and `To`

`ActionCallback` provides a constructor accepting **Action**, **AddressingVersion**, and **To** explicitly:

~~~java
package example.orders.client;

import java.net.URI;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.version.Addressing10;

public final class OrderSoapGateway {

    private final WebServiceTemplate template;

    public OrderSoapGateway(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(Object jaxbRequest) {
        URI action = URI.create(
                "urn:example:orders:v1:GetOrder");
        URI logicalTo = URI.create(
                "https://services.example.test/soap/orders/v1");
        String transportUri =
                "https://api.example.test/partner/orders";

        ActionCallback callback =
                new ActionCallback(
                        action,
                        new Addressing10(),
                        logicalTo);

        return template.marshalSendAndReceive(
                transportUri,
                jaxbRequest,
                callback);
    }
}
~~~

Example assumptions:

- `WebServiceTemplate` has JAXB `Marshaller`/`Unmarshaller` and SOAP binding configured.
- `jaxbRequest` is a JAXB object or `JAXBElement` carrying the XSD-valid root QName `GetOrderRequest`.
- The gateway routes `transportUri` to the SOAP service.
- The partner accepts `logicalTo` and `Addressing10`.
- TLS/WS-Security, timeouts, retries, and Fault handling are configured separately.

The **transport URI** opens the network connection, whereas **logicalTo** is the destination written into the SOAP Header. Never use `logicalTo` as the connection URL if the network does not route to that address.

### 7.3. Other MAPs on the Client

`ActionCallback` also exposes APIs for `ReplyTo`, `FaultTo`, `From`, and the `MessageID` generation strategy depending on version.

However:

- `ReplyTo` is **not** `To` and is not compared by `@Address`.
- `FaultTo` is an error-routing destination, not a Java exception mapping mechanism.
- `MessageID` aids correlation, **not idempotency** unless the server implements deduplication logic.
- Client-supplied addresses can cause the server to open outbound connections, requiring SSRF and authorization controls.

Never append headers after a SOAP message has been signed if doing so invalidates the WS-Security signature.

### 7.4. Disabling Default `To` Requires Careful Testing

Some `ActionCallback` versions provide `setShouldInitializeTo(false)`. If you disable `To` initialization, do not assume an `@Address`-annotated endpoint will accept the request: a missing or mismatched destination can still cause mapping failure or a WS-Addressing Fault.

Use this option only when another **explicitly controlled** component sets `To` or the profile allows it, and inspect the final SOAP Header after all callbacks and interceptors have run.

## 8. Three Kinds of “Address” in a Single SOAP Request

A request may be posted to:

~~~http
POST /partner/orders HTTP/1.1
Host: api.example.test
Content-Type: application/soap+xml; charset=utf-8
~~~

With a SOAP Header:

~~~xml
<env:Header
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:To>https://services.example.test/soap/orders/v1</wsa:To>
    <wsa:Action>urn:example:orders:v1:GetOrder</wsa:Action>
    <wsa:ReplyTo>
        <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
    </wsa:ReplyTo>
</env:Header>
~~~

This snippet illustrates only the SOAP Header, not a complete Envelope.

| Name | Example | Question it answers |
| --- | --- | --- |
| HTTP destination | `api.example.test/partner/orders` | Which host/path does the request connect to? |
| WS-Addressing `To` | `services.example.test/soap/orders/v1` | Which logical target is the message for? |
| WS-Addressing `ReplyTo` | `anonymous` URI | Where are normal responses sent? |

`@Address` compares against the **second row**, not the HTTP URL or `ReplyTo`. Routing responses/faults via `ReplyTo`/`FaultTo` is a separate responsibility of the addressing stack and transport.

### 8.1. `To` Differs from `ReplyTo`

~~~xml
<wsa:To>https://services.example.test/soap/orders/v1</wsa:To>
<wsa:ReplyTo>
    <wsa:Address>https://client.example.test/callback</wsa:Address>
</wsa:ReplyTo>
~~~

- `To` remains the value checked against the server's `@Address`.
- `ReplyTo` requests sending the response to a callback if the profile supports it.
- The server may need a **new outbound connection** instead of replying on the current HTTP response.
- The server must validate client-supplied URIs before connecting.

Never change `@Address` to the client's callback URL: those are opposite communication directions.

### 8.2. `FaultTo` Differs from `To`

`wsa:FaultTo` specifies where error messages are routed in certain exchange styles. It does not change `@Address`'s inbound acceptance criteria and does not guarantee network delivery of the Fault.

When using `SoapFaultMappingExceptionResolver` to produce business Faults, verify **Fault Action**, `RelatesTo`, and `FaultTo` destination separately. Mapping a Java exception to Fault XML and routing the Fault outbound are **two separate steps**.

## 9. WS-Addressing Version Differs from SOAP Version

Spring-WS supports common WS-Addressing versions, though namespaces and header semantics differ:

| Version | Typical header namespace | Spring-WS abstraction |
| --- | --- | --- |
| WS-Addressing 1.0 (W3C, 2005/08) | `http://www.w3.org/2005/08/addressing` | `Addressing10` |
| 2004/08 Submission | `http://schemas.xmlsoap.org/ws/2004/08/addressing` | `Addressing200408` |

Never mix namespaces from both versions in the same message and expect the framework to treat them as a single valid MAP set.

### 9.1. Configuring Versions on Both Sides

On the client:

~~~java
new ActionCallback(
        URI.create("urn:example:orders:v1:GetOrder"),
        new Addressing10(),
        URI.create("https://services.example.test/soap/orders/v1"));
~~~

On the server, `AnnotationActionEndpointMapping` has a `versions` property to configure supported WS-Addressing versions. In many Spring-WS versions, both `Addressing10` and `Addressing200408` are enabled by default. If your project requires a single version, confirm from policy and test at runtime.

Do not swap custom mapping beans into an `@EnableWs` context mechanically; avoid creating duplicate mappings or an unexpected interceptor list.

### 9.2. SOAP Envelope Namespace Is Not the Addressing Namespace

SOAP 1.1:

~~~xml
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"/>
~~~

SOAP 1.2:

~~~xml
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"/>
~~~

These are **SOAP Envelope namespaces**; WS-Addressing uses its own namespace for Headers. Do not assume `Addressing10` works only with a single SOAP version.

SOAP 1.1's HTTP `SOAPAction`, SOAP 1.2's `application/soap+xml` `action` parameter, and `wsa:Action` live in different places. When the contract requires consistency, verify all of them.

## 10. Cases Where `@Address` Does Not Apply as Expected

### 10.1. Another Mapping Selects the Method First

If a method carries both:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest")
@Action("urn:example:orders:v1:GetOrder")
public Source getOrder(/* ... */) {
    // ...
}
~~~

then under default Java configuration, `PayloadRootAnnotationMethodEndpointMapping` has higher priority than `AnnotationActionEndpointMapping`. If the root QName matches and the first mapping picks the method, **`@Address` may not be checked during that mapping step**.

Hence, claiming “simply adding `@Address` guarantees any request with a wrong `To` cannot reach the method” is false for every application. If business rules require verifying `To`, Action, root QName, and caller permissions together:

- Choose a primary routing strategy intentionally.
- Enforce additional constraints in an appropriate security/validation mechanism.
- Test the case “valid Body + right WS-Addressing Action + wrong `To`.”
- Inspect live `EndpointMapping` beans and their runtime `order` values.

### 10.2. Declaring `@Address` Without `@Action`

Class-level `@Address` is a **destination constraint**; it does not create a method mapping on its own. For example:

~~~java
@Endpoint
@Address("https://services.example.test/soap/orders/v1")
public class OrderEndpoint {
    public Source getOrder(/* ... */) {
        // No @Action or other mapping strategy.
    }
}
~~~

is not enough for `AnnotationActionEndpointMapping` to select the method by WS-Addressing Action. You need a method annotation or another dispatcher-supported mapping strategy.

### 10.3. Wrong Servlet, Component Scan, or Context

If a request never reaches `MessageDispatcherServlet`, **no `@Address` check ever runs**. Do not tweak `To` when the gateway returns HTTP 404 before reaching the server. Likewise, if the `@Endpoint` lies outside component scan or the mapping bean is missing from the active application context, even a matching `To` will not fix routing.

### 10.4. Two Endpoints Using the Same `@Action` with Different `@Address`

Suppose two tenants:

~~~java
@Endpoint
@Address("https://tenant-a.example.test/ws/orders")
class TenantAEndpoint {
    @Action("urn:example:orders:GetOrder")
    // ...
}
~~~

and:

~~~java
@Endpoint
@Address("https://tenant-b.example.test/ws/orders")
class TenantBEndpoint {
    @Action("urn:example:orders:GetOrder")
    // ...
}
~~~

Do not assume `AnnotationActionEndpointMapping` keys by the compound pair **(Action, To)** and dispatches cleanly between two handlers sharing an Action. `AbstractActionEndpointMapping` primarily **looks up by Action URI** and then checks the selected endpoint's destination; duplicate Actions can cause registration conflicts or unintended dispatch.

Practical alternatives:

1. Use distinct Action URIs if they are genuinely separate operations/contracts.
2. Separate SOAP servlets or application contexts when strict isolation is needed.
3. Use a single endpoint for the Action, authenticate the tenant, and route business logic by verified identity.
4. Build a custom Action+To compound mapping only when truly required, contracted, and thoroughly tested.

**`@Address` is not an automatic multi-tenant router for multiple classes sharing one Action.**

### 10.5. WSDL Published, Yet Clients Do Not Send WS-Addressing

If the WSDL publishes only `soap:address` and SOAP 1.1 `soapAction`, generated clients may send SOAP requests with **HTTP `SOAPAction`** and no `wsa:To`/`wsa:Action`. If the server registers only `@Action` handlers, requests may find no method.

This is a **contract/interoperability** mismatch, not just a wrong annotation. Clients must be instructed to enable WS-Addressing per WSDL metadata/policy or integration agreement. `SoapActionCallback` and `ActionCallback` do not substitute for one another.

## 11. WSDL, Endpoint References, and Partner Policies

In WSDL 1.1:

- `wsdl:portType` describes abstract operations.
- `wsdl:binding` describes SOAP transport/binding.
- `wsdl:service/wsdl:port/soap:address` specifies the transport endpoint.
- WS-Addressing can be expressed via **metadata, policies, or an Endpoint Reference (EPR)** per the applicable standard/profile.

A WS-Addressing 1.0 EPR:

~~~xml
<wsa:EndpointReference
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>https://services.example.test/soap/orders/v1</wsa:Address>
</wsa:EndpointReference>
~~~

The `wsa:Address` inside an EPR describes an endpoint address; it is not the Java `@Address` annotation, even though the two values may be designed to correspond.

**Do not confuse** `EndpointReference/wsa:Address` with `ReplyTo/wsa:Address`: they use the same element name in different contexts and communication directions.

### 11.1. What Integration Policies Must Lock Down

An enterprise partner may require:

- Mandatory WS-Addressing 1.0.
- Fixed URI values for `wsa:Action` and `wsa:To`.
- Responses carrying `wsa:RelatesTo` referencing the request's `MessageID`.
- `ReplyTo` restricted to `anonymous` or approved callback hosts.
- WS-Security protecting headers and Body per a signed-parts policy.
- SOAP Faults with contractual WS-Addressing Action and QName/detail.

A business-payload XSD does not express these Header requirements; `@Address` does not automatically publish them into the WSDL either. If using dynamic WSDLs like `DefaultWsdl11Definition`, inspect the **actual generated WSDL** rather than assuming WS-Addressing metadata was emitted automatically.

### 11.2. Logical URIs Across Local, Staging, and Production

A system might have:

~~~text
local:       http://localhost:8080/ws/orders
staging:     https://staging-api.example.test/ws/orders
production:  https://api.example.test/ws/orders
~~~

while the logical `To` stays fixed or varies by environment. Choose an explicit strategy:

1. **Stable logical To:** all environments use one contractual logical URI even though transport URLs differ.
2. **Environment-specific To:** staging/prod endpoints/mappings are configured and tested individually.
3. **To matching public URL:** simple and convenient when no separate logical destination is needed.

The `@Address` value is a **compile-time annotation literal**. Do not assume Spring resolves property placeholders inside that annotation at startup. If dynamic URI configuration is required, choose an appropriate configuration/mapping solution or manage a stable logical address properly.

### 11.3. XSD Version vs. Logical Address Version

When upgrading `urn:example:orders:v1` to v2:

- Root QNames and JAXB schemas may change.
- WS-Addressing Action URIs may change per contract.
- `@Address` may also point to a v2 logical path if required by design.
- Gateway/WSDL public URLs may change or stay fixed with clear routing rules.

Do not change every URI simultaneously just because each contains `v1`: every URI plays a distinct role. Changing any contractual value requires regression testing against existing clients.

## 12. `ReplyTo` and `FaultTo`: Risks When the Server Calls Outbound

For **non-anonymous** `wsa:ReplyTo` or `wsa:FaultTo`, the server may need to open a separate connection to send the response or SOAP Fault to a client-declared endpoint:

~~~mermaid
sequenceDiagram
    participant C as SOAP Client
    participant S as Spring-WS Server
    participant R as Reply Endpoint
    C->>S: SOAP request (To, Action, ReplyTo=R)
    Note over S: @Address checks To when action mapping selects
    S-->>C: HTTP acknowledgment per binding
    S->>R: Out-of-band SOAP response
~~~

This diagram **illustrates the out-of-band model**, not a guarantee that every Spring-WS application sends callbacks automatically. You must configure `messageSenders` on the addressing endpoint mapping, transport, and security policies; without suitable senders and contracts, out-of-band replies will fail to send.

### 12.1. SSRF and Replying to Partner-Supplied Addresses

An attacker could send:

~~~xml
<wsa:FaultTo>
    <wsa:Address>
        http://127.0.0.1:8080/internal-admin
    </wsa:Address>
</wsa:FaultTo>
~~~

If the server opens a connection to this address unchecked, it creates a **Server-Side Request Forgery (SSRF)** vulnerability. A valid `@Address` on the inbound request **does not make `FaultTo` safe**.

Required defenses:

- Enable out-of-band replies only when explicitly required by contract.
- Enforce a **destination policy/allowlist** for allowed callback hosts/URIs, checking DNS/IP/port and scheme.
- Block loopback, link-local, sensitive internal networks, and metadata endpoints unless explicitly designed and strictly guarded.
- Restrict redirects and re-validate destinations after DNS resolution in transport design.
- Ensure **requests are authenticated before executing outbound callbacks/faults**.
- Bound callback timeouts, message sizes, concurrency, and retry counts.
- Never include server credentials or tokens when contacting client-supplied endpoints unless permitted by policy.

Recent Spring-WS releases provide a `DestinationPolicy` mechanism on message senders used for out-of-band replies. **Verify default behavior and configuration APIs for your deployed version**; never assume an arbitrary message sender is safe against partner-controlled URIs.

### 12.2. WS-Security, SOAP Faults, and Callback Order

If a server sends a Fault to a client-supplied `FaultTo` address for an unauthenticated request, the system can be abused to generate outbound traffic. Thus **the ordering of security and addressing interceptors matters**. Verify that your version's WS-Security layer runs before out-of-band dispatch and write negative tests for it.

A WS-Security interceptor validates tokens, signatures, and timestamps, yet **does not replace a callback destination allowlist**. Even an authenticated caller could supply a disallowed callback URI.

## 13. SOAP Faults When the Address Mismatches

When `wsa:Action` matches while `wsa:To` differs from `@Address`, distinguish:

1. **Mapping selects no endpoint** because the destination constraint did not match.
2. **WS-Addressing processor raises a protocol error** for missing/invalid headers, depending on version/profile.
3. **Another mapping gets selected** (if permitted by configuration).
4. **Earlier HTTP or transport failure** (before addressing mapping runs).

You cannot assume every `To` mismatch produces the same Fault code such as `wsa:DestinationUnreachable`. Exact responses depend on the Spring-WS version, mapping chain, SOAP version, and Fault resolvers.

### 13.1. Classifying Failures During Diagnosis

| Symptom | Where to look | Likely related to `@Address`? |
| --- | --- | --- |
| HTTP 404 from gateway | Host/path/route | Usually before WS-Addressing mapping |
| HTTP 415 | Content-Type or SOAP binding | Not directly the `To` constraint |
| SOAP `VersionMismatch` | SOAP Envelope namespace | Not `To` |
| WS-Addressing header error | MAP version/`mustUnderstand`/format | May involve `To`/Action, not just `@Address` |
| “No endpoint mapping found” | Action, `To`, mapping order, endpoint scan | **Yes** |
| Business SOAP Fault | Endpoint/Fault resolver | Mapping likely succeeded already |
| Callback delivery failure | `ReplyTo`/`FaultTo`, message sender, destination policy | Not the inbound `@Address` check |
| TLS handshake failure | Certificates/transport | Not `To` |

### 13.2. Fault Action and `RelatesTo`

For requests carrying `wsa:MessageID`, responses or Faults can use `wsa:RelatesTo` to reference the original message. `@Action(fault="...")` declares the WS-Addressing Fault Action provided by the method through the corresponding infrastructure.

However, **Fault Action is not the SOAP Fault code**:

- SOAP Fault Code: `Client`/`Server` (SOAP 1.1) or `Sender`/`Receiver` (SOAP 1.2), etc.
- Fault Action: URI inside the WS-Addressing Header.
- Fault detail: business XML with QName/structure per XSD/WSDL.

Do not change `@Action.fault` alone and expect `SoapFaultMappingExceptionResolver` to generate typed Fault details automatically. All three pieces must be configured and tested separately.

### 13.3. Do Not Leak Internal Topology via Faults

If `To` is wrong, public Faults must never echo:

~~~text
Internal target is http://orders-db:8080/admin
~~~

or stack traces, Java class paths, or firewall details. Return contractual error codes and a correlation ID, keeping topology details inside protected internal logs.

## 14. Testing `@Address` with One HTTP URL and Two `To` Values

This is the highest-signal isolation test:

- **Keep constant** the HTTP URL, HTTP method, SOAP version, Action, and Body.
- **Change only** `wsa:To`.
- Observe which endpoint mapping selects the method, whether a SOAP Fault occurs, and whether business logic executes.

### 14.1. File `valid-to.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:o="urn:example:orders:v1">
    <env:Header>
        <wsa:To env:mustUnderstand="true">https://services.example.test/soap/orders/v1</wsa:To>
        <wsa:Action env:mustUnderstand="true">urn:example:orders:v1:GetOrder</wsa:Action>
        <wsa:MessageID>urn:uuid:127b08a6-34bb-4e3f-a9e8-9c7f6d2005b9</wsa:MessageID>
        <wsa:ReplyTo>
            <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
        </wsa:ReplyTo>
    </env:Header>
    <env:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </env:Body>
</env:Envelope>
~~~

With endpoint `@Action("urn:example:orders:v1:GetOrder")` and `@Address("https://services.example.test/soap/orders/v1")`, the message has **matching Action and `To`**. When application context, servlet, security, and SOAP version are valid, addressing mapping has what it needs to select the method.

### 14.2. File `wrong-to.xml`

Change only:

~~~xml
<wsa:To env:mustUnderstand="true">https://api.example.test/partner/orders</wsa:To>
~~~

Keep Action and Body identical. With `AnnotationActionEndpointMapping`, `To` fails the `@Address` constraint; if no fallback mapping exists, the request will not be routed to the intended handler.

**Do not** assume the HTTP response is always 404 or a fixed SOAP Fault code. Observe exact behavior at runtime; the mandatory invariant is that the method is not invoked **through a mismatched addressing mapping**.

### 14.3. Posting to the Same SOAP Servlet via `curl`

~~~bash
curl -i -X POST "http://localhost:8080/ws/orders" \
  -H 'Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1:GetOrder"' \
  --data-binary @valid-to.xml
~~~

~~~bash
curl -i -X POST "http://localhost:8080/ws/orders" \
  -H 'Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1:GetOrder"' \
  --data-binary @wrong-to.xml
~~~

These are **hands-on guide commands**, not executed test output. They assume a server listening on `localhost:8080` with servlet path `/ws/*` and a `SoapMessageFactory` configured for SOAP 1.2. If the server supports only SOAP 1.1, switch the Envelope, `Content-Type`, and `SOAPAction` to match the real binding first. On Windows PowerShell, use `curl.exe` if `curl` is aliased.

Why can local HTTP and a public logical `To` work in the test? Because `To` is an **address inside the SOAP Header**, while the HTTP URL delivers the request to the test server. However, servers may enforce extra rules binding transport URL to `To`; include any such rules in expected test behavior.

### 14.4. Field-by-Field Routing Matrix

| HTTP URL | `wsa:Action` | `wsa:To` | Payload QName | Expected when using only Action+Address mapping |
| --- | --- | --- | --- | --- |
| Right servlet | Right | Right | Right | Endpoint selected, then payload processed/validated |
| Right servlet | Right | Wrong | Right | Not selected by addressing mapping |
| Right servlet | Wrong | Right | Right | Not selected by addressing mapping |
| Right servlet | Right | Missing | Right | Never assume match; verify protocol/mapping behavior |
| Right servlet | Missing | Right | Right | Insufficient Action to map method via `@Action` |
| Wrong servlet | Right | Right | Right | Typically fails at HTTP/servlet before addressing mapping |
| Right servlet | Right | Right | Wrong | May select method by Action, then payload validation/JAXB fails |
| Right servlet | Right | Right | Right, bad child field | Endpoint mapping may succeed; XSD validation must block invalid structure |
| Right servlet | Right | Right | Right, bad WS-Security | Security policy must reject independently of routing |

These expectations apply **when no other mapping strategy intervenes earlier** and no fallback configuration exists. Build an explicit matrix for your partner's WS-Addressing/WS-Security profile and SOAP version.

## 15. Testing Spring-WS at the Application Context Level

`MockWebServiceClient` tests endpoint mappings and interceptors inside the Spring context without starting an HTTP listener. For `@Address`, tests must send **real SOAP Headers containing `wsa:To`/`wsa:Action`**, not merely `withPayload(...)`.

A test plan:

~~~text
Given:
  - Context has @EnableWs, @Endpoint, @Address, and @Action.
  - No secondary mapping selects GetOrderRequest earlier.

When:
  - Send SOAP Envelope with right To + right Action.
Then:
  - GetOrder handler is called exactly once.

When:
  - Send Envelope with wrong To, keeping Action and Body.
Then:
  - GetOrder handler is not called via addressing mapping.

When:
  - Send right To + wrong Action.
Then:
  - GetOrder handler is not selected via Action mapping.
~~~

Use `MockWebServiceClient` with a custom `RequestCreator` constructing a SOAP message with Headers, or an HTTP integration test sending complete Envelopes. **A test checking only that the `OrderAddressingEndpoint` bean exists does not prove `@Address` is enforced.**

### 15.1. Client-Side Mock Is Not Equivalent to Server-Side Mock

- `MockWebServiceClient`: tests endpoints, mappings, and interceptors on the **server** side.
- `MockWebServiceServer`: tests requests built by `WebServiceTemplate` on the **client** side with mocked responses.

With `ActionCallback`, client tests should verify the outbound message contains:

~~~text
WS-Addressing namespace = 2005/08
To     = https://services.example.test/soap/orders/v1
Action = urn:example:orders:v1:GetOrder
Body   = {urn:example:orders:v1}GetOrderRequest
~~~

When calling `new ActionCallback(action)` alone, test that default `To` **equals the transport URI**; then switch to the explicit-`To` constructor to verify the difference.

### 15.2. Testing Over Real HTTP(S)

Mocks generally do not cover:

- Public host/path and proxy rewrites.
- TLS/mTLS, truststores, and hostname verification.
- HTTP status codes, content types, and gateway behavior.
- Outbound connections to `ReplyTo`/`FaultTo`.
- Outbound destination limits and SSRF protections.

Run **at least one integration test through the public staging endpoint** when onboarding a partner. Fetch the public WSDL, record `soap:address`, send a policy-compliant request with Headers, and verify the handler and response.

## 16. Security: Verifying `To` Does Not Grant Authorization

An attacker can send:

~~~xml
<wsa:To>https://services.example.test/soap/orders/v1</wsa:To>
<wsa:Action>urn:example:orders:v1:CancelOrder</wsa:Action>
~~~

When these match, `@Address`/`@Action` select the operation, yet **do not identify the attacker**. Never infer from `To` that the client belongs to a valid tenant or is authorized to cancel an order.

Protective layers to enforce:

1. **Authentication**: verify HTTP credentials, mTLS, or WS-Security identity as required.
2. **Message integrity**: when required by policy, verify signatures covering routing- and business-critical Headers/Body.
3. **Authorization**: verify the authenticated identity may invoke the operation and access that specific `orderId`.
4. **XSD validation**: validate XML Body against contract; never a substitute for authentication.
5. **Replay/idempotency**: enforce MessageID/timestamp checks and transaction keys to prevent duplicate execution.
6. **Transport policy**: validate URL/host/path, certificates, and outbound callback destinations.

**An unsigned `To` in a SOAP Header can be spoofed.** Even when `To` is validly signed, the application must still check the signed identity's **permissions** for the operation and resource.

### 16.1. Tenant Authorization

Suppose tenants A and B post to the same HTTP endpoint using different `To` values:

~~~text
Tenant A To = urn:example:orders:tenant:A
Tenant B To = urn:example:orders:tenant:B
~~~

`@Address` can express a logical destination, yet **cannot replace verifying tenant ID against the authenticated principal**. If tenant A guesses tenant B's URI, putting B's `To` must never grant access to B's data.

If implementing custom tenant routing using WS-Addressing, verify:

- Who is the actual principal from certificate/token?
- Which `To`/Action values is that principal allowed to use?
- Does the Body reference an order/tenant matching those permissions?
- Is the `To` header protected against tampering per policy?
- When no mapping matches, is information about other tenants withheld?

### 16.2. XXE, XML Security, and Header Processing

WS-Addressing lives inside the SOAP Header; the framework still parses XML. Using `@Address` does not protect against:

- XML External Entities / DTDs.
- Oversized payloads or deeply nested XML structures.
- Schema validation failures.
- Unhandled SOAP `mustUnderstand` headers.
- Mismatched SOAP versions or addressing namespaces.

Harden parsers/message factories, configure resource limits, and test malicious inputs **before** relying on endpoint mapping.

## 17. Diagnosing “To Is Right, Yet Still Does Not Map”

Work from outside in:

1. **HTTP:** did the request reach the right SOAP servlet, or did a gateway/servlet container return 404?
2. **SOAP:** is the Envelope SOAP 1.1 or 1.2, and does `Content-Type` match?
3. **WS-Addressing version:** does the `wsa` namespace match a server-supported version?
4. **Action:** does the actual value match `@Action.value` on the method?
5. **To:** does the destination match `@Address.value` on the class?
6. **Mapping order:** did `@PayloadRoot` or `@SoapAction` select a handler earlier?
7. **Component scan:** are `@Endpoint` and `@EnableWs` in the right Spring context?
8. **Security:** were SOAP Headers verified, and did an interceptor block before method invocation?
9. **Payload:** do QName and data pass XSD/JAXB?
10. **Response:** did the failure occur during business execution, Fault creation, or `ReplyTo`/`FaultTo` delivery?

### 17.1. What to Log

In observability-enabled environments, log:

~~~text
correlationId
messageId (validated/bounded)
httpHostAndPath (sanitized)
soapVersion
addressingVersion
wsaTo (filtered/bounded)
wsaAction
payloadQName
endpointMappingName
operationName
faultCode / errorCategory
elapsedMillis
~~~

Do not log full SOAP Headers/Bodies by default: they may contain `UsernameToken`, signatures, PII, and payment data. Client-supplied `wsa:ReplyTo` or `FaultTo` must also be sanitized as untrusted input before logging or emitting as metric labels.

### 17.2. A Decisive Isolation Test

If keeping the HTTP URL and SOAP Body identical while **changing only `To`** toggles whether the handler runs—and other mappings have been ruled out—that is strong evidence `@Address` is participating in routing.

If both valid `To` and invalid `To` succeed, **do not hastily remove `@Address`**. Check `EndpointMapping` precedence to see whether `@PayloadRoot` or a fallback endpoint is matching first.

## 18. Case Study: Gateway Host Migration After Deployment

The system initially runs with:

~~~text
Public URL:
  https://service.example.test/soap/orders

@Address:
  https://service.example.test/soap/orders

Client:
  ActionCallback("urn:example:orders:v1:GetOrder")
~~~

After deploying a new gateway:

~~~text
New public URL:
  https://api.example.test/partners/orders

New upstream:
  http://orders:8080/ws/orders

@Address on server:
  still https://service.example.test/soap/orders
~~~

The client updates its HTTP URI to `https://api.example.test/partners/orders` without changing the callback. The server begins reporting no endpoint found for some requests.

**Questions:**

1. Where does the client's `ActionCallback(action)` get `To` by default?
2. Is `@Address` comparing against the internal upstream URI or the new public HTTP URL?
3. Is it mandatory to change `@Address` to the new gateway URL?
4. If the old logical `To` is kept, what must the client do?
5. Why can a request without `wsa:Action` fail selection even with an XSD-valid Body?
6. If the endpoint has both `@PayloadRoot` and `@Action`, why might some requests still succeed when `To` is wrong?
7. Can `@Address` replace tenant authorization?

**Suggested answers:**

1. By default, it takes `To` from the connection URI when using the Action-only constructor.
2. `@Address` compares against the destination inside the WS-Addressing message, typically `wsa:To`, not directly the upstream URL.
3. **Not mandatory.** You can keep a stable logical address if agreed in contract/policy.
4. Use `ActionCallback(action, Addressing10, explicitTo)` with the published `To` while still connecting to the new public HTTP URL.
5. `AnnotationActionEndpointMapping` requires `Action` to map methods; without another mapping, root QName alone will not select `@Action`.
6. `PayloadRootAnnotationMethodEndpointMapping` can select the handler first due to default mapping order.
7. **No.** `To` can be spoofed unless authenticated and integrity-verified; authentication, authorization, and signed-part protection are still required.

### 18.1. Hands-On Exercise

Create an `@Endpoint`/`@Address`/`@Action` endpoint with the `GetOrderRequest` XSD. Write two client calls to the same HTTP URI:

- Callback 1 uses the constructor taking only `Action`.
- Callback 2 uses the constructor taking `Action`, `Addressing10`, and explicit `To`.

First set `@Address` to match the HTTP URI, then change it to a different logical URI and record:

1. The actual `wsa:To` emitted by the client.
2. Which mapping selected the handler.
3. SOAP Fault / HTTP status when `To` mismatches.
4. The effect of adding `@PayloadRoot` to the method.
5. Whether the XML Body satisfies XSD and SOAP version.
6. What happens when the client sends a `To` URI differing by a single trailing `/`.

**Success criteria:** explain why a right HTTP URL does not guarantee a right `To`, select the right client callback to fix the proper layer, and avoid treating `@Address` as an authorization mechanism.

## 19. Production Checklist for WS-Addressing `@Address`

1. **Contract:** confirm the officially published logical `To` and Action URIs.
2. **WSDL/XSD:** verify transport `soap:address` and payload QNames; do not conflate the three URI roles.
3. **Server:** `@Address` on class, `@Action` on method, `@EnableWs` loaded in the right context.
4. **EndpointMappings:** inspect `PayloadRoot`, `SoapAction`, and `AnnotationAction` ordering; prevent another mapping from accidentally bypassing `To`.
5. **Client:** use `ActionCallback` with the right `AddressingVersion` and explicit `To` whenever the public transport URI differs from the logical destination.
6. **WS-Addressing version:** verify 2005/08 or 2004/08 namespace matches the contract.
7. **SOAP version:** align SOAP Envelope, `Content-Type`, and action bindings.
8. **Security:** verify signed `To`/Action per policy, authentication, and per-operation authorization.
9. **Outbound callbacks:** restrict `ReplyTo`/`FaultTo` with a destination policy; prevent SSRF.
10. **Faults:** distinguish WS-Addressing protocol errors, endpoint mapping errors, and business errors; check Fault Action and `RelatesTo`.
11. **Gateway:** test host/path rewrites and confirm public WSDLs load at partner-facing addresses.
12. **Multi-tenancy:** never treat `To` as identity; never assume duplicate Actions dispatch automatically by `To`.
13. **Logging:** sanitize correlation IDs and MAP metadata; never log tokens or sensitive SOAP Bodies.
14. **Tests:** cover right/wrong `To`, right/wrong Action, competing mappings, SOAP versions, and WS-Security.
15. **Interoperability:** test with the partner's real client implementation, not just Java unit tests.

## 20. Summary

- **`@Address`** belongs to `org.springframework.ws.soap.addressing.server.annotation`, sits on the **endpoint class**, and constrains the **destination (`wsa:To`)** when `AnnotationActionEndpointMapping` handles the request.
- **`@Action`** sits on **methods**, selects operations by WS-Addressing Action, and can also declare Actions for responses and faults.
- **`@Address` does not create HTTP routes, edit WSDL `soap:address`, or check `ReplyTo`/`FaultTo`.**
- Client `ActionCallback` may default `To` to the connection URI; when a gateway's transport URL differs from `@Address`'s logical target, **specify `To` explicitly** and inspect actual wire Headers.
- **Mapping precedence matters**: if `@PayloadRoot` or `@SoapAction` selects a handler earlier, the WS-Addressing mapping's `@Address` constraint may not run.
- **Never use `@Address` as authorization**: `To` is SOAP Header data requiring authentication, signature/integrity verification, and business permission checks.
- **Never confuse `To` with `ReplyTo`/`FaultTo`**: asynchronous callbacks require message senders, safe destination policies, and SSRF controls.
- **SOAP 1.1/1.2, WS-Addressing versions, XSD/WSDL, JAXB, SOAP Faults, and WS-Security** must all be configured and tested consistently.
- When diagnosing, keeping HTTP URL and Body constant while varying only `wsa:To` is an effective way to prove the destination constraint is active.

## 21. Technical References

- [Spring Web Services Reference — WS-Addressing and AnnotationActionEndpointMapping](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): how Action/`To` participate in endpoint mapping, out-of-band reply handling, and testing.
- [Javadoc `@Address`](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/addressing/server/annotation/Address.html): class-level annotation matching against incoming destination.
- [Javadoc `@Action`](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/addressing/server/annotation/Action.html): Actions for request, output, and fault.
- [Javadoc `AnnotationActionEndpointMapping`](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/addressing/server/AnnotationActionEndpointMapping.html): Action mapping and Address constraint.
- [Javadoc `ActionCallback`](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/addressing/client/ActionCallback.html): Action/`AddressingVersion`/`To` constructors, `ReplyTo`, `FaultTo`, and `MessageID`.
- [Javadoc `WsConfigurationSupport`](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/config/annotation/WsConfigurationSupport.html): default EndpointMappings in Java configuration and their precedence.

These links serve as API/design references; **verify against your project's exact Spring-WS/Spring Boot version** when implementing, as configuration options, callback protections, and message sender behavior can evolve across releases.
