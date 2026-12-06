# `WebServiceGatewaySupport` and Encapsulating Business-Focused Clients

Applications frequently call partner SOAP services to place orders, verify payments, or sync enterprise records. You could write `getWebServiceTemplate().marshalSendAndReceive(...)` directly inside every business service, yet as the system grows, URLs, SOAPActions, JAXB types, SOAP Headers, timeouts, and SOAP Fault handling end up duplicated everywhere. Whenever a partner changes an endpoint or WSDL version, dozens of services break. Worse still, business code might accidentally retry an order-creation call and generate duplicate transactions.

**`WebServiceGatewaySupport`** in Spring Web Services (Spring-WS) is a convenient base class for building a **dedicated SOAP gateway** that encapsulates protocol mechanics and exposes a business-oriented API such as `ordersPort.placeOrder(command)`. The gateway knows the WSDL/XSD, JAXB bindings, endpoint URL, message factory, and error mapping; the business layer knows only operations, domain results, and business-meaningful errors.

This lesson belongs to the **Spring-WS Client** chapter in the **SPRING_WEB_SERVICES** module. Its content sits within **contract-first** SOAP development: XSD/WSDL design, JAXB mapping, server endpoints and SOAP clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. The focus is on **the role of `WebServiceGatewaySupport`, organizing business-facing gateways, and keeping architectural boundaries sharp**.

Examples target Spring Boot 3, Spring Framework 6, Jakarta-era Spring-WS, Java 17+, and SOAP 1.1 document/literal. The JAXB classes, URIs, SOAPActions, and properties below are illustrative; always verify against the **real WSDL/XSD** before connecting to a partner.

## 1. From scattered SOAP calls to an accountable integration gateway

A design prone to technical debt:

```java
// Anti-pattern: business service directly depends on SOAP transport.
public class CheckoutService {
    private final WebServiceTemplate template;

    public CheckoutService(WebServiceTemplate template) {
        this.template = template;
    }

    public void checkout(CheckoutCommand command) {
        PlaceOrderRequest xml = new PlaceOrderRequest();
        // XML mapping, SOAPAction, URL, Fault handling... all live here.
        Object response = template.marshalSendAndReceive(
                "https://partner.example.org/services/orders", xml);
    }
}
```

In this snippet, `CheckoutCommand` is an illustrative business type and `PlaceOrderRequest` is a JAXB request; the code is not a complete implementation. The flaw lies in **inverted dependencies**: checkout logic must know SOAP details, and transport failures leak out as Spring-WS exceptions.

Design with a gateway:

```mermaid
flowchart LR
    A["Application: CheckoutService"] --> B["OrdersPort: business interface"]
    B --> C["OrdersSoapGateway extends WebServiceGatewaySupport"]
    C --> D["WebServiceTemplate + JAXB/OXM"]
    D --> E["SOAP Envelope + Header + HTTP/TLS"]
    E --> F["Partner SOAP endpoint"]
    G["WSDL/XSD: contract"] -.-> C
    H["Endpoint/timeout/security config"] -.-> D
    F -->|SOAP Response/Fault| E
```

Benefits:

- `CheckoutService` calls `OrdersPort` using **application commands/results**, with zero knowledge of `WebServiceTemplate`.
- Only the gateway maps business DTOs ↔ JAXB objects and knows QNames, SOAPAction, and endpoints.
- Only the adapter/translator layer sees `SoapFaultClientException` and transport errors, translating them into business-meaningful errors.
- URLs, timeouts, TLS, and policies are configured at the integration boundary rather than hardcoded inside services.
- Business tests mock `OrdersPort`; gateway XML/SOAP tests use `MockWebServiceServer`; certificate/gateway tests use integration tests.

This applies **ports and adapters** (hexagonal architecture) pragmatically. A project does not have to adopt full hexagonal architecture to benefit from `WebServiceGatewaySupport`.

## 2. How do `WebServiceGatewaySupport` and `WebServiceTemplate` differ?

`WebServiceTemplate` is the component that **executes client SOAP/XML calls**: creating request messages, marshalling payloads, invoking callbacks/interceptors, sending over transport, receiving responses, detecting Faults, and unmarshalling replies.

`WebServiceGatewaySupport` is a **base support class** for an application-written gateway. It provides and configures a `WebServiceTemplate` for subclasses to use; it does **not** magically know the `PlaceOrder` operation, JAXB classes, or how to translate SOAP Faults into business outcomes.

| Criterion | `WebServiceTemplate` | `WebServiceGatewaySupport` |
| --- | --- | --- |
| Purpose | Executes request/response and handles client messages | Provides scaffolding for a business-focused client gateway |
| API style | Methods like `marshalSendAndReceive`, `sendAndReceive` | `getWebServiceTemplate()` getter and configuration setters |
| Auto-generates Java operations from WSDL? | No | No |
| Knows order-placement/lookup logic? | No | No; defined by the subclass |
| JAXB handling | Uses configured marshaller/unmarshaller | Allows configuring and accessing via the template |
| Testable with `MockWebServiceServer`? | Yes | Yes, via the gateway's template |
| Inheritance mandatory? | No | No; composition with a template is also valid |

When subclassing:

```java
import org.springframework.ws.client.core.support.WebServiceGatewaySupport;

public class OrdersSoapGateway extends WebServiceGatewaySupport {

    public void ping() {
        // Real SOAP interaction goes through the configured template.
        var template = getWebServiceTemplate();
    }
}
```

This snippet illustrates accessing the template and **sends no network request**. A subclass needs concrete business methods plus configured message factory, marshaller, and URI before marshalling/sending SOAP.

### 2.1. What the support class does NOT do automatically

Extending `WebServiceGatewaySupport` does not:

- Download the WSDL at startup to generate a Java client.
- Automatically determine `soap:address` or `SOAPAction` for operations.
- Automatically generate JAXB models or validate XSDs if unconfigured.
- Automatically add WS-Security tokens, signatures, or client certificates.
- Automatically enforce timeouts, circuit breakers, retries, or idempotency.
- Automatically translate `wsdl:fault` into `OrderNotFoundException`.
- Automatically synchronize state across requests or guarantee cross-system transactions.

Those capabilities must be supplied through **configuration, client interceptors, generated models, and contract-driven gateway logic**.

### 2.2. Composition is also a valid option

You can write:

```java
public final class ComposedOrdersSoapClient {
    private final WebServiceTemplate template;

    public ComposedOrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    // Business methods using template go here.
}
```

If subclass convenience with `setDefaultUri`, `setMarshaller`, and `getWebServiceTemplate` suits your codebase, `WebServiceGatewaySupport` works nicely. If your project prefers constructor injection into pure `final` classes backed by a Spring-managed template, **composition** achieves the exact same layering goal. Pick one clear style and avoid mixing both configuration styles inconsistently.

## 3. Starting from the partner's XSD/WSDL contract

Suppose the partner exposes `PlaceOrder`. Illustrative XSD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/ordering/v1"
           xmlns:o="https://example.org/ordering/v1"
           elementFormDefault="qualified">
    <xs:element name="PlaceOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="clientRequestId" type="xs:string"/>
                <xs:element name="customerId" type="xs:string"/>
                <xs:element name="sku" type="xs:string"/>
                <xs:element name="quantity" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="PlaceOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="serverOrderId" type="xs:string"/>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

`clientRequestId` is used in this example as a **correlation/idempotency key agreed upon with the partner**. Simply adding a field to an XSD **does not make an operation idempotent**. The partner server must implement duplicate detection, validity windows, and consistent replay semantics.

Document/literal WSDL 1.1 defines the corresponding binding and `SOAPAction` (fragment):

```xml
<!-- Lives inside a complete WSDL with valid wsdl:definitions, namespaces,
     messages, portType, binding, types, and service. -->
<wsdl:binding name="OrderingSoap11Binding"
              type="tns:OrderingPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="PlaceOrder">
        <soap:operation
            soapAction="urn:example:ordering:PlaceOrder"/>
        <wsdl:input>
            <soap:body use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
    </wsdl:operation>
</wsdl:binding>

<wsdl:service name="OrderingService">
    <wsdl:port name="OrderingPort"
               binding="tns:OrderingSoap11Binding">
        <soap:address
            location="https://partner.example.org/services/orders"/>
    </wsdl:port>
</wsdl:service>
```

Prefixes `wsdl`, `soap`, and `tns` must be declared in the enclosing WSDL document. This fragment merely illustrates where to read `SOAPAction` and the endpoint.

**Distinguish three items:**

- `targetNamespace`/QName: **XML contract identifier**; not necessarily a reachable URL.
- `soap:operation soapAction`: `SOAPAction` value per the SOAP 1.1 HTTP binding.
- `soap:address location`: **transport address of the SOAP service**, distinct from the GET URL used to fetch the `.wsdl` file.

The gateway should never guess operation names, SOAPActions, or QNames from Java method names when an approved partner WSDL exists.

## 4. Separating the business interface from JAXB DTOs

The business layer does not need to know the partner maps `xs:positiveInteger` to `BigInteger` or wraps root XML with `JAXBElement`. Define a clean **port**:

```java
package com.example.orders.application;

public interface OrdersPort {
    OrderReceipt placeOrder(PlaceOrderCommand command);
}
```

Application command:

```java
package com.example.orders.application;

public record PlaceOrderCommand(
        String clientRequestId,
        String customerId,
        String sku,
        int quantity) {

    public PlaceOrderCommand {
        if (clientRequestId == null || clientRequestId.isBlank()
                || customerId == null || customerId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Invalid order command");
        }
    }
}
```

Result:

```java
package com.example.orders.application;

public record OrderReceipt(
        String serverOrderId,
        boolean accepted) {
}
```

These three Java types belong in **three separate files**. They have no `@XmlRootElement` or Spring-WS dependencies; callers of the port never deal with SOAP Faults, HTTP statuses, or `Source`.

### 4.1. Why not return JAXB-generated `PlaceOrderResponse` directly?

If business services accept JAXB types:

```java
// Unnecessary coupling to an external contract DTO:
PlaceOrderResponse placeOrder(PlaceOrderRequest request);
```

then XSD edits, codegen quirks, or JAXB version upgrades bleed straight into business code. Separating DTOs:

- Shields the application from XML representation changes that preserve business semantics.
- Expresses input/output rules clearly with idiomatic Java types.
- Lets business tests run without a JAXB context or SOAP connection.
- Allows swapping the SOAP adapter for a mock, a new partner version, or a different protocol.

**You do not always need duplicate DTOs in small apps with stable boundaries.** It is an architectural trade-off. In enterprise systems with many operations or long-lived evolving contracts, separation pays off handsomely.

## 5. Suggested source structure

One clean layout:

```text
com.example.orders
├── application/
│   ├── OrdersPort.java
│   ├── PlaceOrderCommand.java
│   ├── OrderReceipt.java
│   └── CheckoutService.java
└── infrastructure/soap/
    ├── OrdersSoapGateway.java
    ├── OrdersSoapConfiguration.java
    ├── OrdersPartnerProperties.java
    ├── OrdersFaultMapper.java
    └── generated/
        ├── PlaceOrderRequest.java
        ├── PlaceOrderResponse.java
        └── ObjectFactory.java

src/main/resources/
└── contracts/ordering-v1/
    ├── ordering.wsdl
    └── ordering.xsd
```

`generated` holds contract-generated JAXB classes; never hand-edit them only to have the next build overwrite your changes. Depending on codegen settings, `package-info.java`, `ObjectFactory`, `JAXBElement<?>`, and other classes may appear.

**Never read or patch a WSDL at runtime just to swap environment URLs.** Keep approved contracts in source control or an artifact registry; configure endpoint URLs separately per local, staging, and production environments.

## 6. Implementing a gateway extending `WebServiceGatewaySupport`

Assume JAXB codegen from section 3's XSD produces root classes `PlaceOrderRequest` and `PlaceOrderResponse` with `@XmlRootElement`. In other contracts, generated bindings require `ObjectFactory` to build `JAXBElement`; section 6.3 covers that case.

First, define internal error types:

```java
package com.example.orders.infrastructure.soap;

public class OrdersPartnerException extends RuntimeException {
    public OrdersPartnerException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
package com.example.orders.infrastructure.soap;

public final class OrdersPartnerProtocolException
        extends OrdersPartnerException {
    public OrdersPartnerProtocolException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
package com.example.orders.infrastructure.soap;

public final class OrdersPartnerCommunicationException
        extends OrdersPartnerException {
    public OrdersPartnerCommunicationException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

These classes belong in separate files. They let the application classify failures without **forcing the application layer to import Spring-WS exceptions**. Some architectures place the base port exceptions alongside `OrdersPort` rather than infrastructure to keep the port completely pure; follow your project's convention consistently.

### 6.1. Gateway scoped to one group of operations

```java
package com.example.orders.infrastructure.soap;

import java.math.BigInteger;
import com.example.orders.application.OrdersPort;
import com.example.orders.application.PlaceOrderCommand;
import com.example.orders.application.OrderReceipt;
import com.example.orders.infrastructure.soap.generated.PlaceOrderRequest;
import com.example.orders.infrastructure.soap.generated.PlaceOrderResponse;
import org.springframework.ws.client.WebServiceClientException;
import org.springframework.ws.client.core.support.WebServiceGatewaySupport;
import org.springframework.ws.soap.client.SoapFaultClientException;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersSoapGateway
        extends WebServiceGatewaySupport implements OrdersPort {

    private static final String PLACE_ORDER_ACTION =
            "urn:example:ordering:PlaceOrder";

    private final OrdersFaultMapper faultMapper;

    public OrdersSoapGateway(OrdersFaultMapper faultMapper) {
        this.faultMapper = faultMapper;
    }

    @Override
    public OrderReceipt placeOrder(PlaceOrderCommand command) {
        PlaceOrderRequest request = new PlaceOrderRequest();
        request.setClientRequestId(command.clientRequestId());
        request.setCustomerId(command.customerId());
        request.setSku(command.sku());
        request.setQuantity(
                BigInteger.valueOf(command.quantity()));

        Object result;
        try {
            result = getWebServiceTemplate().marshalSendAndReceive(
                    request,
                    new SoapActionCallback(PLACE_ORDER_ACTION));
        } catch (SoapFaultClientException fault) {
            throw faultMapper.map(fault);
        } catch (WebServiceClientException transportOrMappingError) {
            throw new OrdersPartnerCommunicationException(
                    "Could not complete orders partner call",
                    transportOrMappingError);
        }

        if (!(result instanceof PlaceOrderResponse response)) {
            throw new OrdersPartnerProtocolException(
                    "Unexpected partner response payload", null);
        }

        return new OrderReceipt(
                response.getServerOrderId(),
                response.isAccepted());
    }
}
```

**Execution step by step:**

1. Accepts `PlaceOrderCommand` from the application layer, never raw SOAP XML.
2. Maps to the JAXB request per XSD: `quantity` becomes `BigInteger` for `xs:positiveInteger`.
3. Uses the preconfigured base-class `getWebServiceTemplate()`.
4. `marshalSendAndReceive` serializes the **SOAP Body payload** and dispatches the request.
5. `SoapActionCallback` sets the action per SOAP 1.1 WSDL rather than inserting a `<SOAPAction>` element inside the SOAP Header.
6. Server Faults route through `OrdersFaultMapper`; other client/transport failures wrap into integration-layer exceptions.
7. The JAXB response maps to `OrderReceipt` without leaking generated DTOs to the application.

This example assumes `@XmlRootElement` on `PlaceOrderRequest` for direct marshalling and direct unmarshalling of `PlaceOrderResponse`. When codegen uses `JAXBElement`, adjust wrapping/unwrapping per section 6.3. Also, `response.isAccepted()` assumes a boolean primitive getter from binding; specific bindings may emit `Boolean` or a different getter name requiring adjustment.

**The gateway never builds SOAP Envelopes** via XML string concatenation. `WebServiceTemplate`, the message factory, and the marshaller own that layer. If the application needs SOAP Headers, add callbacks/interceptors instead of assembling Envelope strings in business services.

### 6.2. Minimal SOAP Fault translator

A temporary yet **API-boundary-safe** implementation:

```java
package com.example.orders.infrastructure.soap;

import org.springframework.ws.soap.client.SoapFaultClientException;

public final class OrdersFaultMapper {

    public RuntimeException map(SoapFaultClientException fault) {
        // Never leak SOAP faultstring or raw detail to UI/application.
        // Once typed fault contracts are wired, map by structured code.
        return new OrdersPartnerException(
                "Orders partner rejected the SOAP request", fault);
    }
}
```

This is a **conservative fallback** that does not yet distinguish `ORDER_NOT_FOUND`, `INVALID_REQUEST`, or `TEMPORARILY_UNAVAILABLE`. When the WSDL publishes `ServiceError`, the mapper should extract the Fault detail via SOAP API / schema-backed JAXB, verify its QName, and translate approved error codes into internal exceptions or outcomes. **Never regex-parse `faultstring`** for business decisions, since wording and language can change.

### 6.3. When JAXB uses `JAXBElement<?>`

Some schemas lead JAXB to generate `ObjectFactory` wrapper methods:

```java
// Example when generated ObjectFactory exposes a matching factory method:
ObjectFactory factory = new ObjectFactory();
JAXBElement<PlaceOrderRequest> wrappedRequest =
        factory.createPlaceOrderRequest(request);

Object result = getWebServiceTemplate()
        .marshalSendAndReceive(wrappedRequest,
                new SoapActionCallback(PLACE_ORDER_ACTION));
```

For the response:

```java
PlaceOrderResponse response;
if (result instanceof JAXBElement<?> wrapper
        && wrapper.getValue() instanceof PlaceOrderResponse decoded) {
    response = decoded;
} else if (result instanceof PlaceOrderResponse decoded) {
    response = decoded;
} else {
    throw new OrdersPartnerProtocolException(
            "Unexpected partner response root", null);
}
```

These snippets illustrate drop-in gateway changes; `ObjectFactory`, `JAXBElement`, and `getWebServiceTemplate()` require placement inside the class with proper imports and bindings. **Never assume every `ObjectFactory` returns `JAXBElement<PlaceOrderRequest>`**: global elements with anonymous complex types typically generate root classes whose factory methods return the class directly. Inspect generated classes and match their marshalling/unmarshalling pattern.

## 7. Centralized gateway configuration in Spring

Do not let the gateway look up URLs from a WSDL on every call or hardcode endpoints inside methods. Use externalized configuration and a shared bean:

```yaml
# application.yml — illustrative; use a secret manager for sensitive settings.
partners:
  orders:
    soap:
      endpoint: https://partner.example.org/services/orders
```

Properties:

```java
package com.example.orders.infrastructure.soap;

import java.net.URI;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "partners.orders.soap")
public record OrdersPartnerProperties(URI endpoint) {
    public OrdersPartnerProperties {
        if (endpoint == null || !"https".equalsIgnoreCase(
                endpoint.getScheme())) {
            throw new IllegalArgumentException(
                    "Orders SOAP endpoint must use HTTPS");
        }
    }
}
```

Bean configuration:

```java
package com.example.orders.infrastructure.soap;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
@EnableConfigurationProperties(OrdersPartnerProperties.class)
public class OrdersSoapConfiguration {

    @Bean
    public Jaxb2Marshaller ordersJaxbMarshaller() {
        Jaxb2Marshaller oxm = new Jaxb2Marshaller();
        // Package of JAXB classes generated from XSD/WSDL.
        oxm.setContextPath(
                "com.example.orders.infrastructure.soap.generated");
        oxm.setSupportDtd(false);
        oxm.setProcessExternalEntities(false);
        return oxm;
    }

    @Bean
    public OrdersFaultMapper ordersFaultMapper() {
        return new OrdersFaultMapper();
    }

    @Bean
    public OrdersSoapGateway ordersSoapGateway(
            OrdersPartnerProperties config,
            Jaxb2Marshaller ordersJaxbMarshaller,
            OrdersFaultMapper ordersFaultMapper) {

        OrdersSoapGateway gateway =
                new OrdersSoapGateway(ordersFaultMapper);
        gateway.setDefaultUri(config.endpoint().toString());
        gateway.setMarshaller(ordersJaxbMarshaller);
        gateway.setUnmarshaller(ordersJaxbMarshaller);
        return gateway;
    }
}
```

Here `setContextPath` requires the generated package to contain proper JAXB context metadata (usually `ObjectFactory` or `jaxb.index`). If bindings rely on classes outside that context path, use `setClassesToBeBound(...)` or `setPackagesToScan(...)` consistently—avoid mixing untested configurations.

### 7.1. Separating endpoint URLs from the WSDL contract

Example of the same gateway deployed across environments:

| Environment | `partners.orders.soap.endpoint` |
| --- | --- |
| Local mock | `https://mock.example.org/services/orders` |
| Staging | `https://staging-partner.example.org/services/orders` |
| Production | `https://partner.example.org/services/orders` |

These addresses are **illustrative**. Select endpoints via configuration profiles, secrets, or config servers. QNames, schemas, and operations of a contract version remain identical unless the partner publishes a new version.

**Never accept an endpoint URL straight from user input** to call arbitrary hosts: doing so risks SSRF, sending credentialed SOAP Headers to unintended destinations, or bypassing allowlists and TLS policies. Endpoints must come from trusted, validated configuration.

### 7.2. Can one gateway expose multiple operations?

Yes. If operations share the same SOAP service, binding, and security rules, a gateway can expose `placeOrder`, `getOrder`, and `cancelOrder`. However, if:

- Operations use different XSD versions;
- Endpoints, bindings, or TLS identities differ;
- Timeout, retry, and security policies diverge;
- Business domains are unrelated;

then **split gateways or templates/configs accordingly**. A monolithic "MegaSoapClient" holding every partner operation quickly becomes brittle and hard to test.

### 7.3. Never mutate the template per request

`WebServiceGatewaySupport` and `WebServiceTemplate` are typically configured once as beans and reused across many calls. Never change `setDefaultUri`, `setMarshaller`, interceptors, message senders, or authentication state on a shared bean **while requests are executing**. Concurrent threads will observe inconsistent state.

When you genuinely need to target multiple approved endpoints, use the `marshalSendAndReceive(uri, request, callback)` overload with URIs resolved from a trusted registry, or define dedicated gateways/templates per partner. Never let business methods pass arbitrary raw URLs.

## 8. Related classes in a Spring-WS client

```mermaid
flowchart TD
    B["OrdersSoapGateway"] --> T["WebServiceTemplate"]
    T --> M["Marshaller / Unmarshaller: JAXB"]
    T --> F["WebServiceMessageFactory: SOAP 1.1/1.2"]
    T --> I["ClientInterceptor: WS-Security, tracing..."]
    T --> S["WebServiceMessageSender: HTTP transport"]
    S --> H["TLS, proxy, timeout, connection pool"]
    T --> R["Fault resolver / error translation"]
```

| Component | Primary responsibility | Notes |
| --- | --- | --- |
| `WebServiceGatewaySupport` | Base scaffolding for organizing gateways and template setup | Not WSDL codegen |
| `WebServiceTemplate` | Executes send/receive and callbacks | Does not define a domain API |
| `Jaxb2Marshaller` | XML payload ↔ JAXB object | Supports schema validation; needs right JAXB context |
| `WebServiceMessageFactory` | Creates/reads SOAP messages | Must match SOAP version and implementation |
| `WebServiceMessageCallback` | Customizes outbound message | Ideal for `SOAPAction` and SOAP Headers |
| `ClientInterceptor` | Cross-cutting logic in client pipeline | Do not confuse with server `EndpointInterceptor` |
| `WebServiceMessageSender` | HTTP or other transport communication | Timeouts, proxies, TLS depend on sender |
| `SoapFaultClientException` | Default client representation of a SOAP Fault | Do not expose directly to application past adapter boundary |

When SOAP 1.2 is required, the message factory, HTTP `Content-Type`, action, and WSDL binding must align. A gateway setting the right `SOAPAction` will still fail if the Envelope version or media type mismatches.

## 9. SOAP Headers and WS-Security inside the gateway

A partner may require a `RequestContext` SOAP Header carrying `correlationId` and `clientId`. The contract should specify its QName and, if part of WSDL 1.1, the matching `soap:header` binding.

Desired message example:

```xml
<s:Envelope
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="https://example.org/ordering/v1"
    xmlns:m="https://example.org/ordering/meta/v1">
    <s:Header>
        <m:RequestContext>
            <m:correlationId>req-2026-601</m:correlationId>
            <m:clientId>checkout-app</m:clientId>
        </m:RequestContext>
    </s:Header>
    <s:Body>
        <o:PlaceOrderRequest>
            <o:clientRequestId>REQ-1001</o:clientRequestId>
            <o:customerId>C-100</o:customerId>
            <o:sku>BOOK-01</o:sku>
            <o:quantity>2</o:quantity>
        </o:PlaceOrderRequest>
    </s:Body>
</s:Envelope>
```

### 9.1. Adding a SOAP Header via callback

If a `RequestContext` JAXB class carries `@XmlRootElement`:

```java
// Inside a gateway method; headerMarshaller is already configured.
Object result = getWebServiceTemplate().marshalSendAndReceive(
        request,
        message -> {
            SoapMessage soap = (SoapMessage) message;
            soap.setSoapAction("urn:example:ordering:PlaceOrder");
            headerMarshaller.marshal(
                    new RequestContext("req-2026-601", "checkout-app"),
                    soap.getSoapHeader().getResult());
        });
```

`RequestContext` and `headerMarshaller` are illustrative components requiring matching imports and beans. An element marshalled into `SoapHeader#getResult()` is a **SOAP Header block**, not an HTTP Header. Never guess QNames from prefixes; check actual wire XML and the WSDL. If metadata is optional or uses `mustUnderstand`, client and server must agree on handling per SOAP 1.1/1.2.

### 9.2. Plain metadata does not replace WS-Security

A client-declared `clientId` inside a SOAP Header **does not authenticate** the caller. When the partner requires WS-Security (UsernameToken, XML Signature, Encryption, Timestamp), use a proper security interceptor/stack—commonly WSS4J in Spring-WS—rather than building tokens or signatures via XML string concatenation.

**Keep two protection layers distinct:**

- **TLS/mTLS:** authenticates hosts/transport links and verifies certificates/trust chains at transport level.
- **WS-Security:** protects SOAP message elements (tokens, signatures, timestamps, encryption) per policy.

Successful mTLS **does not satisfy** an XML Signature requirement; likewise, a valid XML Signature **does not make an untrusted TLS certificate valid**.

If a callback-added Header must be signed, verify **client interceptor/callback ordering** on your version to ensure the element is genuinely signed. Never alter signed elements after the security interceptor computes the signature. Test signed parts against real tools/partners rather than assuming safety merely because `<wsse:Security>` appears.

## 10. SOAP Faults: translating protocol errors into meaningful errors

When the server returns a SOAP Fault, `WebServiceTemplate`'s default fault resolver throws `SoapFaultClientException`. Yet a **SOAP Fault is not the same as a connection failure**:

| Scenario | Signal | How the gateway should handle it |
| --- | --- | --- |
| SOAP Fault `Client/Sender` with typed detail `INVALID_REQUEST` | Server processed SOAP request and rejected content | Map to input/contract error; never retry blindly |
| Business SOAP Fault `ORDER_STATE_CONFLICT` | Contract fault defines a public error code | Map to a clear business error |
| SOAP Fault `Server/Receiver` | SOAP server-side failure | Classify per error code and retry policy |
| HTTP timeout / connection reset | Uncertain whether server executed request | Outcome unknown; never auto-retry side-effecting calls |
| TLS certificate/hostname error | Handshake/transport fails prior to SOAP | Report config/trust error; never bypass certificate checks |
| Response XML has wrong QName/XSD | Contract or JAXB binding mismatch | Protocol/compatibility error |
| HTTP 502 from gateway | May not contain a SOAP message | Handle as transport/gateway error; do not force Fault parsing |

### 10.1. Structured fault details

Suppose the WSDL defines:

```xml
<e:ServiceError xmlns:e="https://example.org/ordering/errors/v1">
    <e:code>ORDER_STATE_CONFLICT</e:code>
    <e:message>Operation not allowed</e:message>
    <e:correlationId>req-2026-601</e:correlationId>
</e:ServiceError>
```

The gateway should obtain `SoapFault` from the exception, inspect `faultDetail`, extract the element matching the expected QName, **unmarshal against the error XSD** if defined by contract, and map `code` to an application error. **Never** treat `faultstring` as a stable API, because wording can vary by locale or be redacted to avoid exposing internals.

A translator can define a policy table:

| Partner error code | Meaning to application | Retry? |
| --- | --- | --- |
| `INVALID_REQUEST` | Request violates contract | No; fix request |
| `ORDER_STATE_CONFLICT` | Operation invalid in current state | No verbatim retry |
| `ORDER_NOT_FOUND` | Target entity absent (if caller is allowed to know) | Per business policy |
| `TEMPORARILY_UNAVAILABLE` | Partner temporarily unavailable | Only per retry/idempotency policy |
| Unrecognized code / missing detail | Cannot classify reliably | Safe fallback; never infer from `faultstring` |

**Never map every `SoapFaultClientException` to "partner unreachable"**: the server returned a valid SOAP Fault reply, which is fundamentally different from a timeout. Conversely, never turn every connection error into "request rejected", because the operation may already have executed.

### 10.2. Adapter exception design

One classification scheme at the application boundary:

```text
OrdersPort.placeOrder(command)
├── OrderReceipt                   (decoded success response)
├── PartnerRejectedException       (SOAP Fault matching contract code)
├── PartnerProtocolException       (unexpected message, XSD/QName mismatch)
├── PartnerCommunicationException  (connection, timeout, TLS...)
└── UncertainOrderOutcomeException (unknown whether partner committed)
```

You do not need these exact class names if your domain already defines a hierarchy, yet you must distinguish **rejected**, **protocol failure**, and **uncertain outcome**. Especially for order-creation commands, a network timeout must never be treated as proof the server did **not** process the request.

## 11. Timeouts, TLS, and connection management

The `WebServiceGatewaySupport` base class does not enforce timeouts on its own. The HTTP client/message sender and runtime environment govern connect timeouts, read timeouts, and more.

### 11.1. Configuring timeouts at the right layer

| Limit | Meaning | Example behavior |
| --- | --- | --- |
| Connect timeout | Time limit to establish connection to server | TCP connection fails to open |
| Read/response timeout | Time limit waiting for data after request sent | Slow server; outcome may be uncertain |
| Connection pool acquire timeout | Waiting for a pooled connection (when pooling) | Pool busy/exhausted |
| Total business deadline | Application-level end-to-end budget | Prevents checkout from hanging indefinitely |

Exact timeout APIs depend on the `WebServiceMessageSender` and Spring-WS version (such as JDK `HttpURLConnection`-based senders or Apache HttpClient senders). Never copy a timeout setter from an older version to a newer one without checking parameter types and timeout semantics. **Connect timeout differs from read timeout**, and neither proves a remote command was never executed.

### 11.2. TLS and certificates

For production:

- Validate certificate chains against an approved CA/truststore.
- Enforce hostname/SAN matching against the public SOAP endpoint.
- If the partner requires mTLS, configure dedicated **client key material**/certificates and certificate rotation policies.
- Never install a trust-all `TrustManager` or disable hostname verification as a "quick fix".
- Never store keystore passwords, private keys, or tokens in YAML source files; use secret management with least privilege.
- Route through controlled proxies/tunnels so credentialed SOAP Headers are never forwarded to the wrong host.

A valid HTTP response from a WSDL GET URL does not prove the SOAP POST endpoint uses the right certificate, path, or trust policy. Test the **exact runtime address called by the gateway**.

### 11.3. Connection pool and resource management

If the sender uses a connection pool, that pool belongs to the **application lifecycle**, never closed after each `placeOrder` call. With a singleton template/gateway, initialize the sender once and let Spring/container shutdown close it. When a request fails, let the transport implementation release the connection; never retain `InputStream` or `SoapMessage` past the call.

Never store SOAP responses or mutable JAXB `Unmarshaller` instances in singleton gateway fields. Beans like `Jaxb2Marshaller` manage JAXB contexts safely for concurrent reuse; never share a single mutable `jakarta.xml.bind.Unmarshaller` across threads.

## 12. Retries, idempotency, and uncertain outcomes

Suppose a client sends:

```text
PlaceOrder(clientRequestId=REQ-1001)
  → server receives, creates ORD-9001, commits DB
  → network drops before SOAP Response reaches client
  → client hits timeout
```

If the client automatically retries with a **new `clientRequestId`**, the partner may create a **second order**. `WebServiceGatewaySupport` knows nothing about business semantics and cannot pick safe retry rules automatically.

### 12.1. Conditions for controlled retries

Retry only when **protocol/contract evidence permits**, for example:

1. The operation is read-only or idempotent by contract.
2. The server enforces idempotency keys with defined TTLs, uniqueness, and deterministic replay results.
3. The business layer can query status by `clientRequestId` to confirm whether commit occurred.
4. Retry policies distinguish transient error codes from input/authorization failures.
5. Exponential backoff/jitter, attempt caps, and an overall deadline are enforced.

On timeouts or connection resets after sending a side-effecting request, prefer an **uncertain outcome** state and reconciliation.

### 12.2. Never retry unconditionally on every exception

A retry interceptor can help, yet it must understand the **operation**. Retrying `INVALID_REQUEST` only adds load without fixing the payload; retrying `ACCESS_DENIED` masks configuration errors; retrying `PlaceOrder` without idempotency creates duplicate records.

The gateway layer can classify error categories while the application service or dedicated policy decides retry and reconciliation. That preserves a clean boundary between **SOAP transport mechanics** and **business semantics**.

## 13. Client interceptors: tracing, security, and observability

Spring-WS clients use `org.springframework.ws.client.support.interceptor.ClientInterceptor`, not server-side `EndpointInterceptor`. Client callbacks differ in signature and run within the client request–response lifecycle.

Example attaching preconfigured interceptors:

```java
import org.springframework.ws.client.support.interceptor.ClientInterceptor;

// 'gateway' is already initialized and configured via Spring.
gateway.getWebServiceTemplate().setInterceptors(
        new ClientInterceptor[] { tracingInterceptor, securityInterceptor });
```

This is an illustrative fragment; `tracingInterceptor` and `securityInterceptor` must implement `ClientInterceptor` and be configured properly. Set this **once during bean initialization**—never mutate the interceptor array on a shared template per request.

Interceptors can handle:

- Standardized correlation IDs and trace contexts.
- Adding/reading contract-defined SOAP Headers.
- WS-Security UsernameToken, timestamps, signatures, or encryption.
- Metrics tagged by operation/error code, avoiding high-cardinality labels like correlation IDs.
- Redacted logging; never dump raw SOAP Bodies or `wsse:Security` in production.

**Do not use interceptors to hide all business error translation.** Translating `ORDER_STATE_CONFLICT` into a checkout-meaningful outcome/exception belongs in the fault translator or gateway, which understands the operation and contract.

### 13.1. SOAP Faults, transport errors, and logs

Useful logging discipline:

| Should log | Should not log by default |
| --- | --- |
| Operation/QName and endpoint alias | Full URLs with credentials or sensitive query params |
| Normalized correlation ID | Raw SOAP Header/Body with PII and tokens |
| Latency, error category, public error code | Passwords, private keys, certificate secrets |
| Distinct timeout / HTTP / `SoapFault` status | Unredacted internal `faultstring` |

For tracing, scope correlation context per request rather than storing it in a mutable singleton gateway field. When using MDC/ThreadLocal, clean up properly across thread lifetimes, especially across executors or async boundaries.

## 14. Testing the gateway with `MockWebServiceServer`

Spring-WS Test provides `MockWebServiceServer` to replace the network in tests of `WebServiceTemplate`. It is ideal for verifying the **exact SOAP payload**, callbacks, and how the gateway decodes responses.

### 14.1. Successful request/response test example

Assuming `OrdersSoapGateway` and its JAXB marshaller follow the setup above:

```java
package com.example.orders.infrastructure.soap;

import com.example.orders.application.OrderReceipt;
import com.example.orders.application.PlaceOrderCommand;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.client.RequestMatchers.*;
import static org.springframework.ws.test.client.ResponseCreators.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

class OrdersSoapGatewayTest {
    private OrdersSoapGateway gateway;

    @BeforeEach
    void setUp() throws Exception {
        Jaxb2Marshaller oxm = new Jaxb2Marshaller();
        oxm.setContextPath(
                "com.example.orders.infrastructure.soap.generated");
        oxm.setSupportDtd(false);
        oxm.setProcessExternalEntities(false);
        oxm.afterPropertiesSet();

        gateway = new OrdersSoapGateway(new OrdersFaultMapper());
        gateway.setDefaultUri(
                "https://mock.example.org/services/orders");
        gateway.setMarshaller(oxm);
        gateway.setUnmarshaller(oxm);
        gateway.afterPropertiesSet();
    }

    @Test
    void placeOrderMapsSoapPayloadToDomainResult() {
        MockWebServiceServer server =
                MockWebServiceServer.createServer(
                        gateway.getWebServiceTemplate());

        String requestXml = """
                <o:PlaceOrderRequest
                    xmlns:o="https://example.org/ordering/v1">
                    <o:clientRequestId>REQ-1001</o:clientRequestId>
                    <o:customerId>C-100</o:customerId>
                    <o:sku>BOOK-01</o:sku>
                    <o:quantity>2</o:quantity>
                </o:PlaceOrderRequest>
                """;

        String responseXml = """
                <o:PlaceOrderResponse
                    xmlns:o="https://example.org/ordering/v1">
                    <o:serverOrderId>ORD-9001</o:serverOrderId>
                    <o:accepted>true</o:accepted>
                </o:PlaceOrderResponse>
                """;

        server.expect(payload(new StringSource(requestXml)))
              .andRespond(withPayload(new StringSource(responseXml)));

        OrderReceipt result = gateway.placeOrder(
                new PlaceOrderCommand(
                        "REQ-1001", "C-100", "BOOK-01", 2));

        assertEquals("ORD-9001", result.serverOrderId());
        assertTrue(result.accepted());
        server.verify();
    }

}
```

This test initializes the gateway and JAXB marshaller identically to main configuration, then attaches `MockWebServiceServer` to the **gateway's own template**. It requires generated JAXB classes in that package plus Spring-WS Test and JUnit in test dependencies. If JAXB codegen returns `JAXBElement<?>` instead of an `@XmlRootElement` root class, adapt the gateway/test per section 6.3 before running.

The `payload(...)` matcher validates the SOAP XML request payload; XML namespaces/prefixes are compared semantically by the framework. To verify `SOAPAction` or Headers, add matchers/callbacks supported by your Spring-WS Test version, and **inspect actual serialized SOAP messages** when security policies matter.

### 14.2. Testing SOAP Fault mapping

For a partner-described typed fault, tests should verify:

1. The mock server returns a `Client/Sender` SOAP Fault with a `ServiceError` typed detail carrying the right QName.
2. The gateway catches `SoapFaultClientException` and the translator decodes the error code.
3. `OrdersPort` throws the exact domain exception/outcome matching `ORDER_STATE_CONFLICT`.
4. The application never sees `SoapFaultClientException`, raw XML, or sensitive exception messages when guarded by the boundary.
5. Missing or schema-invalid details map to a safe fallback—**never silently treated as success**.

Tests using only `withClientOrSenderFault(...)` verify basic Faults; typed details require an additional response creator or a properly structured mock SOAP Fault message. Never assert only the exception class while ignoring Fault codes/QNames and sensitive-data leaks.

### 14.3. Network/timeout tests require a real environment

`MockWebServiceServer` does not prove:

- DNS, certificate chains, hostname verification, and mTLS.
- Proxies, gateway rewrites, or real HTTP/read timeouts.
- Connection pooling, retries after server commit, or replay protection.
- WS-Security signatures/timestamps/truststores against a real provider.
- Codegen or WSDL/XSD import resolution from the client environment.

These require integration/contract tests against an HTTP/TLS test server or a controlled integration environment.

## 15. Test matrix for a production-ready gateway

| Scenario | What to prove |
| --- | --- |
| Valid command | XML Body matches QName, XSD sequence, values |
| Missing `customerId` or `quantity <= 0` | Fails at business boundary without sending SOAP |
| WSDL-compliant `SOAPAction` | Transport metadata matches SOAP 1.1 binding |
| Different XML prefix with same namespace | SOAP server/client resolve identical QName |
| JAXB generated code uses `JAXBElement` | Wrapper/unwrapper handles it accurately |
| SOAP response `accepted=true` | Returns accurate `OrderReceipt` |
| Wrong response root QName or missing field | Raises protocol/contract error |
| SOAP Fault `INVALID_REQUEST` | No retry; returns meaningful input error |
| SOAP Fault `ORDER_STATE_CONFLICT` | Accurate business classification |
| Unrecognized SOAP Fault detail | Safe fallback; never regex-parses `faultstring` |
| Connect timeout | Classified as transport error; never leaks Spring-WS exception if encapsulated |
| Read timeout on side-effecting request | Outcome uncertain; reconciliation policy triggers |
| Retry with identical idempotency key | No duplicates if **partner guarantees** semantics |
| Staging vs. production | URI loaded from config, never hardcoded |
| TLS cert hostname mismatch | Connection rejected; never trust-all |
| Invalid WS-Security signature/token | Security never bypassed |
| SOAP 1.2 against SOAP 1.1 partner | Version/binding mismatch caught |
| Concurrent requests | No mixing of SOAP Headers, correlation IDs, or mutable JAXB state |
| Partner introduces new error code | Client has clear fallback/contract versioning |
| Partner schema/WSDL changes | Contract tests catch breaking changes |
| Fault logging | Never leaks XML/tokens/certs/PII |

## 16. Troubleshooting common errors

| Symptom | Common cause | Check first |
| --- | --- | --- |
| `getWebServiceTemplate().marshalSendAndReceive` reports missing marshaller | Gateway never called `setMarshaller`/`setUnmarshaller` or wrong bean injected | Check configuration and active beans |
| `MarshalException` or "missing `@XmlRootElement`" | Generated class needs `JAXBElement`/`ObjectFactory` | Inspect XSD-generated JAXB bindings |
| JAXB reports unexpected element | Wrong QName namespace/local name or schema version skew | Compare response SOAP Body with real XSD |
| HTTP 404 | Wrong SOAP endpoint URI or proxy path | Never confuse WSDL GET URL with SOAP POST URL |
| HTTP 415 / `VersionMismatch` | Wrong SOAP 1.1/1.2 media type or Envelope | Check message factory and WSDL binding |
| Remote SOAP Fault `MustUnderstand` | Server rejected a mandatory SOAP Header | Check QName, `actor/role`, policy |
| Partner SOAP Fault treated as connection error | Overbroad `catch` or wrong `catch` ordering | Catch `SoapFaultClientException` first; map typed detail |
| `SOAPAction` rejected | Action in callback mismatches WSDL | Check `soap:operation soapAction` |
| Connection hangs indefinitely | Timeouts unconfigured or not applied to sender | Inspect actual `WebServiceMessageSender` |
| TLS handshake fails | Wrong hostname, cert chain, client cert, or truststore | Test TLS from runtime to real endpoint |
| Duplicate orders created | Retries lack idempotency semantics | Verify `clientRequestId` and server policy |
| Tests pass, production lacks WS-Security | Mock server does not run security stack | Integration test with real policy/signatures/certs |
| URL flips between requests | Mutating singleton template/URI from input | Immutable config and host allowlist |
| Race condition in SOAP Headers | Request state stored in singleton gateway field | Use per-request callbacks/objects |
| WSDL changed yet gateway still runs stale code | Generated JAXB code/version out of sync | Regenerate from contract and run compatibility tests |

## 17. Design principles for durable gateways

1. **Keep interfaces business-focused:** `placeOrder`, `getOrder`, `cancelOrder`; never expose `marshalSendAndReceive` to application services.
2. **Separate internal DTOs from JAXB DTOs** when partner contracts evolve independently from the domain.
3. **Centralize URIs, timeouts, message senders, marshallers, and WS-Security in one configuration**, never scattered across business methods.
4. **Read `SOAPAction`, QNames, Faults, and bindings from the WSDL**, never guessing from method names.
5. **Map SOAP Faults via typed details/error codes**; never drive decisions off raw `faultstring` or exception messages.
6. **Separate rejected, unavailable, protocol error, and uncertain outcome**, especially for side-effecting operations.
7. **Never retry blindly.** Idempotency is a shared client–server contract, not an automatic gateway feature.
8. **Keep gateway/template configuration immutable under concurrency**; never let requests mutate global `defaultUri` or auth state.
9. **Enforce TLS/WS-Security per policy**; never disable verification or log sensitive payloads.
10. **Layer tests cleanly:** unit-test the business port, `MockWebServiceServer`-test the XML/SOAP gateway, integration-test transport/security, and run partner compatibility tests.

## 18. Self-check exercises

**Q1.** Does `WebServiceGatewaySupport` automatically generate `placeOrder(...)` by reading a WSDL?

**A:** No. It is a support class holding/configuring `WebServiceTemplate`; business operations are defined by your subclass or composed class. JAXB classes are generated separately via codegen tools when needed.

**Q2.** Why should an application service depend on `OrdersPort` rather than `WebServiceTemplate`?

**A:** To isolate business rules from SOAP transport, JAXB DTOs, `SOAPAction`/endpoint URIs, and SOAP Faults; the service becomes easier to test and resilient to contract or transport changes.

**Q3.** The WSDL downloads from `https://partner.example.org/ws/ordering.wsdl`, yet `soap:address` points to `https://partner.example.org/services/orders`. Where should the gateway POST SOAP requests?

**A:** To the actual published/configured SOAP endpoint, such as `/services/orders`, never to the WSDL GET URL. Consider both gateway/public routing and the WSDL binding.

**Q4.** The JAXB request lacks `@XmlRootElement`, yet `ObjectFactory` has a method returning `JAXBElement`. How do you fix it?

**A:** Marshal the `JAXBElement` wrapper carrying the right QName from generated bindings rather than inventing XML wrappers; unwrap `JAXBElement<?>` on the response as well if the provider returns it.

**Q5.** A `ORDER_STATE_CONFLICT` SOAP Fault has an English `faultstring` today and Vietnamese tomorrow. Should the client parse the text to decide?

**A:** No. Rely on structured error codes/typed details per contract, with a safe fallback on unknown codes; text is for display/support only.

**Q6.** The partner times out after receiving `PlaceOrder`. Can we assume the server has not created the order?

**A:** No. A timeout does not prove a commit failed to happen. Use `clientRequestId` with partner-guaranteed idempotency semantics or reconcile/query status before retrying.

**Q7.** Why never call `gateway.setDefaultUri(...)` per request from user HTTP input?

**A:** Gateways are typically concurrent singletons, causing race conditions plus SSRF risks and leaking credentials to arbitrary hosts. Use trusted configuration or a controlled endpoint allowlist/registry.

**Q8.** Can `MockWebServiceServer` verify that an mTLS client certificate is valid?

**A:** No. Mocks bypass real TLS handshakes. Write HTTPS/mTLS integration tests with real trust/key material against a compatible endpoint.

**Q9.** A SOAP Header contains `clientId=checkout-app`; can we trust it as authenticated?

**A:** No. That is self-asserted sender metadata. Authentication relies on security tokens/signatures/mTLS and proper authorization policies; the mere presence of a SOAP Header proves no identity.

**Q10.** Why test WSDL/XSD compliance when the gateway only exposes one Java method?

**A:** A SOAP contract covers payload QNames, element ordering, bindings, `SOAPAction`, typed Faults, and namespaces. Compiling one Java method does not prove wire compatibility with the partner.

## Key takeaways

- **`WebServiceGatewaySupport` is the base scaffolding for a SOAP gateway; `WebServiceTemplate` executes the calls**. Neither replaces WSDL/XSD contracts or business logic.
- **A gateway implements a business-oriented port**, converting application commands/results ↔ JAXB DTOs, centralizing `SOAPAction`/endpoints, and hiding Spring-WS details from business services.
- **Configure once, reuse across requests**—never mutate a shared `WebServiceTemplate` from user input; protect endpoint URIs, TLS, and credentials.
- **SOAP Faults and transport errors are distinct outcomes**. Typed faults map by error code; timeouts on side-effecting operations mean uncertain outcomes.
- **Retries require idempotency/reconciliation and partner policies**, never guessed automatically by `WebServiceGatewaySupport`.
- **Test across layers**: mock `OrdersPort` for business logic, `MockWebServiceServer` for XML/SOAP gateways, real HTTP/TLS/WS-Security for integration, and compatibility tests whenever contracts change.
