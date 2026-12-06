# Custom `MethodArgumentResolver` and `MethodReturnValueHandler`

## 1. When Does a SOAP Endpoint Need Custom Parameter and Return Handling?

In Spring Web Services (Spring-WS), a **contract-first** endpoint typically has a very simple signature:

```java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    // Execute business logic and build JAXB response.
}
```

`GetOrderRequest` and `GetOrderResponse` are JAXB classes generated from the XSD. Spring-WS knows how to locate the XML element in the SOAP Body, unmarshal it into a request object, and marshal the response object. Enterprise systems, however, often have needs beyond this basic signature:

- An endpoint wants an **authenticated** `PartnerIdentity` parameter without every method manually inspecting certificates or WS-Security Headers.
- Multiple operations need an object holding correlation, tenant, or request-processing context.
- An endpoint wants to return an application result type like `OrderOutcome`, leaving the SOAP boundary to assemble the JAXB response.
- A specialized response category requires uniform payload or metadata writing rules across many endpoints.

For such cases, Spring-WS exposes two extension points at the **endpoint method invocation layer**:

1. **`MethodArgumentResolver`:** decides whether it supports a method's Java parameter and resolves that parameter's value from `MessageContext`.
2. **`MethodReturnValueHandler`:** decides whether it supports a method's return type and processes the returned value into the response content.

They **do not replace XSD/WSDL**, do not alter SOAP versions, do not verify XML signatures themselves, and should not carry business logic. Within the **SPRING_WEB_SERVICES** module, this belongs to **Endpoint Construction**: extending Spring-WS cleanly while preserving contract-first architecture, JAXB interoperability, SOAP Faults, interceptors, XML security, WS-Security, and conformance testing.

**Goals after this lesson:** distinguish resolvers/handlers from endpoint mappings and interceptors; write extensions with tight support predicates; register them on `DefaultMethodEndpointAdapter`; handle errors safely; and test from unit tests to real SOAP requests.

## 2. Where Do Resolvers and Handlers Sit?

```mermaid
flowchart TD
    C["SOAP client"] --> T["HTTP transport / MessageDispatcherServlet"]
    T --> M["SoapMessageFactory: SOAP Envelope"]
    M --> I["EndpointInterceptor: security, validation, audit"]
    I --> P["EndpointMapping: find method by QName"]
    P --> A["DefaultMethodEndpointAdapter"]
    A --> AR["MethodArgumentResolver for each parameter"]
    AR --> E["Invoke @Endpoint method"]
    E --> RH["MethodReturnValueHandler for return value"]
    RH --> O["SOAP response payload or Fault"]
```

Example method:

```java
public OrderOutcome getOrder(
        @CurrentPartner PartnerIdentity partner,
        @RequestPayload GetOrderRequest request)
```

Conceptually:

1. Endpoint mapping selects the method via the `GetOrderRequest` QName in the SOAP Body.
2. The custom argument resolver supplies `PartnerIdentity` for the `@CurrentPartner` parameter.
3. A built-in argument resolver handles `@RequestPayload GetOrderRequest` via the configured mechanism, such as JAXB.
4. Spring-WS invokes the method and receives `OrderOutcome`.
5. The custom return-value handler converts `OrderOutcome` into an XSD-valid `GetOrderResponse` and writes it to the SOAP Body.

A misconfigured extension can break invocation altogether: mapping finds the method, yet `DefaultMethodEndpointAdapter` fails to support the parameter or return type—producing an adapter error rather than a `@PayloadRoot` error.

### 2.1. Comparing with Similar Components

| Component | What Does It Decide? | What Should It Not Do? |
|---|---|---|
| `EndpointMapping` / `@PayloadRoot` | Which method handles a request QName | Parse certificates or build domain DTOs |
| `MethodArgumentResolver` | Value for one endpoint method parameter | Write SOAP responses or alter schemas |
| `MethodReturnValueHandler` | How the method's returned object is handled | Coordinate transactions or call multiple services |
| `EndpointInterceptor` | Cross-cutting pre/post-endpoint logic: validation, security, logging | Embed per-operation business rules |
| JAXB / `Jaxb2Marshaller` | XML ↔ Java per contract | Authenticate or authorize users |
| Domain mapper | Generated DTO ↔ application/domain model | Alter Envelopes or HTTP headers |
| `SoapFaultMappingExceptionResolver` | Maps exceptions to SOAP Faults | Replace authorization or XML parser security |

**Common pitfall:** **Spring-WS's** `MethodArgumentResolver` is not **Spring MVC's** `HandlerMethodArgumentResolver`. Spring MVC operates on HTTP/controllers via `NativeWebRequest` and `ModelAndViewContainer`; Spring-WS operates on `MessageContext` and SOAP endpoints. Never copy MVC interfaces or configs expecting them to apply to `@Endpoint`.

## 3. Two Spring-WS Interfaces to Know

In modern Spring-WS versions, endpoint method extension points have these shapes:

```java
import org.springframework.core.MethodParameter;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver;
import org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler;

// API shapes shown for illustration only; do not redeclare these interfaces.
interface ArgumentResolverShape {
    boolean supportsParameter(MethodParameter parameter);
    Object resolveArgument(MessageContext context,
                           MethodParameter parameter) throws Exception;
}

interface ReturnHandlerShape {
    boolean supportsReturnType(MethodParameter returnType);
    void handleReturnValue(MessageContext context,
                           MethodParameter returnType,
                           Object value) throws Exception;
}
```

In real code, **implement Spring-WS's built-in interfaces** rather than creating these illustrative interfaces in your project. Verify exact method signatures and configuration hooks against your pinned Spring-WS version.

### 3.1. What Is `MethodParameter`?

Spring Core's `MethodParameter` describes metadata about a Java method parameter or return type:

- Parameter/return type: `getParameterType()`.
- Parameter annotations: `hasParameterAnnotation(...)`, `getParameterAnnotation(...)`.
- Method metadata and parameter index.

This lets a resolver match narrowly—for example, supporting only parameters of **type `PartnerIdentity` annotated with `@CurrentPartner`**—without interfering with every `String` or JAXB parameter.

### 3.2. Why Must `supports...` Be Narrow?

Suppose a resolver declares:

```java
// ANTI-PATTERN: claims every String parameter.
return String.class.equals(parameter.getParameterType());
```

It could intercept a `String` that an endpoint meant to extract from payload, SOAP Header, or XPath. A single overly broad extension can silently alter behavior across many operations.

Good design:

- Use a dedicated annotation or a dedicated wrapper type.
- Match both Java type and annotation together.
- Apply only to intended endpoint methods.
- Return `false` when unsupported so other resolvers can handle the parameter.
- Never silently return default values when mandatory security info is missing.

Similarly, a return handler should support only a specific application-defined result type—never `Object` or every class annotated with `@ResponsePayload`.

## 4. Contract-First Example: Partner Order Lookup

To write extensions without breaking the protocol, define the XML contract first. Suppose `GetOrder` is a SOAP 1.1 or 1.2 operation published via WSDL with XSD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="state" type="xs:string"/>
        <xs:element name="updatedAt" type="xs:dateTime"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

SOAP 1.1 request:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:o="urn:example:orders:v1">
  <soap:Body>
    <o:GetOrderRequest>
      <o:orderId>ORD-1001</o:orderId>
    </o:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

Contract-compliant response:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:o="urn:example:orders:v1">
  <soap:Body>
    <o:GetOrderResponse>
      <o:orderId>ORD-1001</o:orderId>
      <o:state>CONFIRMED</o:state>
      <o:updatedAt>2026-11-27T09:30:00+07:00</o:updatedAt>
    </o:GetOrderResponse>
  </soap:Body>
</soap:Envelope>
```

`PartnerIdentity` **does not come from the SOAP Body**: it must derive from server-verified authentication such as mTLS or WS-Security integrated with an identity provider. Likewise, `OrderOutcome` is an **internal return type** and never appears in the WSDL.

In the complete pipeline, `SaajSoapMessageFactory`/the message factory parses SOAP, interceptors validate headers and security, resolvers supply parameters, the endpoint calls the application service, and the handler writes XSD-compliant XML. XSD/WSDL remains the client's source of truth.

## 5. Creating the `@CurrentPartner` Annotation

A focused annotation makes intent clear on endpoint signatures:

```java
package com.example.orders.soap.argument;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
public @interface CurrentPartner {
}
```

The data type passed into the endpoint:

```java
package com.example.orders.application.identity;

public record PartnerIdentity(String partnerId) {
    public PartnerIdentity {
        if (partnerId == null || partnerId.isBlank()) {
            throw new IllegalArgumentException("partnerId is required");
        }
    }
}
```

Benefits:

- Method signatures clearly show `@CurrentPartner PartnerIdentity` as the server-verified caller.
- Operations reuse the resolver without duplicating SOAP Header parsing logic.
- Risk of "partner declares `partnerId` in XML and gets trusted" drops when the identity source is engineered properly.

**An annotation does not perform authentication.** Its semantics hold only when the resolver retrieves `PartnerIdentity` from a verified source. Never turn an annotation into a mechanism that trusts client-supplied strings.

## 6. Writing a Custom `MethodArgumentResolver`

To avoid coupling certificate or WS-Security provider details directly into the resolver, define a port returning verified partner identity.

### 6.1. Trusted Identity Source

```java
package com.example.orders.soap.security;

import com.example.orders.application.identity.PartnerIdentity;
import org.springframework.ws.context.MessageContext;

public interface VerifiedPartnerSource {
    /**
     * Returns identity after TLS/mTLS or WS-Security has been
     * verified and mapped per application policy.
     * Must reject if no trusted identity is available.
     */
    PartnerIdentity requireVerifiedPartner(MessageContext messageContext);
}
```

This is a **security port**, not an authentication implementation. A production implementation must read from the verified security context or identity claims populated by validated security components. Never implement `requireVerifiedPartner` by reading `<partnerId>` from the Body, unverified SOAP Headers, or client-controlled HTTP headers.

### 6.2. Resolver with Strict Support Predicate

```java
package com.example.orders.soap.argument;

import com.example.orders.application.identity.PartnerIdentity;
import com.example.orders.soap.security.VerifiedPartnerSource;
import org.springframework.core.MethodParameter;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver;

public final class CurrentPartnerArgumentResolver
        implements MethodArgumentResolver {

    private final VerifiedPartnerSource verifiedPartnerSource;

    public CurrentPartnerArgumentResolver(
            VerifiedPartnerSource verifiedPartnerSource) {
        this.verifiedPartnerSource = verifiedPartnerSource;
    }

    @Override
    public boolean supportsParameter(MethodParameter parameter) {
        return parameter.hasParameterAnnotation(CurrentPartner.class)
                && PartnerIdentity.class.equals(parameter.getParameterType());
    }

    @Override
    public Object resolveArgument(
            MessageContext messageContext,
            MethodParameter parameter) {

        if (!supportsParameter(parameter)) {
            throw new IllegalArgumentException(
                    "Unsupported @CurrentPartner parameter");
        }

        // Never read identity from unverified XML.
        return verifiedPartnerSource.requireVerifiedPartner(messageContext);
    }
}
```

Observations:

1. `supportsParameter(...)` returns `true` only when both `@CurrentPartner` is present and the parameter type is `PartnerIdentity`.
2. `resolveArgument(...)` never parses the SOAP Body itself; it delegates to a controlled identity source.
3. If partner authentication fails, it must **fail closed** with an exception mapped to an appropriate security error—never return `PartnerIdentity("anonymous")` and let the application read data.
4. In real deployments, ensure authentication runs **before endpoint invocation** and never leaks a prior request's identity to the next request.

Endpoint example:

```java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(
        @CurrentPartner PartnerIdentity partner,
        @RequestPayload GetOrderRequest request) {

    OrderSnapshot order = queryService.findForPartner(
            partner.partnerId(), request.getOrderId());
    return mapper.toResponse(order);
}
```

`OrderSnapshot`, `queryService`, and `mapper` are project-defined application components. `findForPartner` should still authorize data access for `partner`, rather than relying solely on transport authentication.

### 6.3. When Should You Use Another Resolver?

Not every non-JAXB parameter warrants a custom resolver:

- `MessageContext` or context types supported natively by the adapter: use built-in support first.
- XPath parameters or SOAP header parameters already handled by built-in resolvers: prefer built-ins combined with schema validation.
- Converting generated JAXB DTOs to domain commands: normally belongs in a **mapper/application boundary**, not a new resolver.
- A cross-cutting value drawn from a trusted source with a dedicated type like `PartnerIdentity`: a custom resolver brings clear value.

Avoid writing resolvers for individual JAXB payload fields like `orderId`, `status`, or `amount`. That scatters parsing logic and XSD structure across extensions, making contract-first governance harder.

## 7. When Is a Custom Return Handler Appropriate?

Suppose an endpoint wants to return an application type:

```java
package com.example.orders.application;

import java.time.OffsetDateTime;

public record OrderOutcome(
        String orderId,
        String state,
        OffsetDateTime updatedAt) {
}
```

The SOAP contract still requires `GetOrderResponse` in the Body, generated by JAXB from the XSD. A return handler can convert `OrderOutcome` into the generated response and marshal it into the payload.

### 7.1. Why Use a Handler When You Already Have a Mapper?

**You do not always need one.** The traditional signature:

```java
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    OrderOutcome outcome = service.load(request.getOrderId());
    return mapper.toResponse(outcome);
}
```

is usually sufficient, explicit, and low-configuration. A custom return handler fits when **many endpoints return the same family of result types**, share uniform serialization rules you want centralized, or an internal framework standardizes application-level return types.

Do not create a custom return handler just to save one mapper call. It hides endpoint behavior inside adapter plumbing that is harder to trace and requires extra testing.

### 7.2. Distinguishing Return Handlers from SOAP Faults

Return handlers process **normal method return values**. If application code throws an exception, Spring-WS's exception resolver pipeline builds the SOAP Fault. Never stuff error flags into `OrderOutcome` so a return handler can manually assemble `<soap:Fault>` XML strings.

SOAP 1.1 and 1.2 have different Fault structures; Spring-WS provides abstractions and exception resolvers to map errors according to the message's SOAP version. Design typed fault details in separate XSD/WSDLs if consumers require them.

## 8. Writing a `MethodReturnValueHandler` for `OrderOutcome`

The example below illustrates a return handler using a **Spring OXM marshaller** to emit the generated JAXB response. It never modifies the SOAP Envelope directly, sets HTTP `Content-Type`, or re-invokes business services.

### 8.1. Contract Mapper

Suppose the mapper converts three business fields, including `xs:dateTime`:

```java
package com.example.orders.soap.mapper;

import com.example.orders.application.OrderOutcome;
import com.example.orders.soap.generated.v1.GetOrderResponse;
import javax.xml.datatype.DatatypeConfigurationException;
import javax.xml.datatype.DatatypeFactory;

public final class OrderOutcomeMapper {

    public GetOrderResponse toSoapPayload(OrderOutcome outcome) {
        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(outcome.orderId());
        response.setState(outcome.state());
        try {
            response.setUpdatedAt(
                    DatatypeFactory.newInstance().newXMLGregorianCalendar(
                            outcome.updatedAt().toString()));
        } catch (DatatypeConfigurationException ex) {
            throw new IllegalStateException(
                    "Cannot create XML date-time", ex);
        }
        return response;
    }
}
```

This assumes `GetOrderResponse` is a generated class with matching setters and JAXB root element metadata. `XMLGregorianCalendar` resides in `javax.xml.datatype` even on Jakarta JAXB stacks; keep JAXB/Spring-WS aligned with your JDK.

`OffsetDateTime` preserves offsets without carrying an IANA zone ID. If the domain only compares absolute instants, `Instant` may fit better. Precision and timezone rules must be agreed upon in the XSD/WSDL contract.

### 8.2. Handler Matching Only the Exact Return Type

```java
package com.example.orders.soap.returnvalue;

import com.example.orders.application.OrderOutcome;
import com.example.orders.soap.mapper.OrderOutcomeMapper;
import org.springframework.core.MethodParameter;
import org.springframework.oxm.Marshaller;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler;

public final class OrderOutcomeReturnValueHandler
        implements MethodReturnValueHandler {

    private final OrderOutcomeMapper mapper;
    private final Marshaller marshaller;

    public OrderOutcomeReturnValueHandler(
            OrderOutcomeMapper mapper, Marshaller marshaller) {
        this.mapper = mapper;
        this.marshaller = marshaller;
    }

    @Override
    public boolean supportsReturnType(MethodParameter returnType) {
        return OrderOutcome.class.equals(returnType.getParameterType());
    }

    @Override
    public void handleReturnValue(
            MessageContext messageContext,
            MethodParameter returnType,
            Object returnValue) throws Exception {

        if (!(returnValue instanceof OrderOutcome outcome)) {
            throw new IllegalStateException(
                    "Expected non-null OrderOutcome");
        }

        var soapPayload = mapper.toSoapPayload(outcome);
        marshaller.marshal(
                soapPayload,
                messageContext.getResponse().getPayloadResult());
    }
}
```

Key details:

- `supportsReturnType` matches **exclusively `OrderOutcome`**—never `String`, `Source`, JAXB classes, or other return types.
- `handleReturnValue` does not return a new Java object: it **writes the XML payload** into the response managed by `MessageContext`.
- `Marshaller` can be a `Jaxb2Marshaller` configured for the v1 XSD generated package.
- If the generated class lacks `@XmlRootElement`, the mapper or handler must call `ObjectFactory#createGetOrderResponse(...)` to wrap it in a `JAXBElement` with the right QName before marshalling.
- When the method returns `null` despite a contract requiring output, reject with an explicit error rather than silently emitting an empty Body on a request-response operation.

**This is a Spring-WS extension point, not a raw HTTP response writer.** Never inject `<soap:Envelope>` by marshalling raw XML strings; `getPayloadResult()` targets the Body payload area while the message factory owns the Envelope and transport.

### 8.3. Endpoint Using the Return Handler

```java
package com.example.orders.soap.endpoint;

import com.example.orders.application.OrderOutcome;
import com.example.orders.application.OrderQueryService;
import com.example.orders.application.identity.PartnerIdentity;
import com.example.orders.soap.argument.CurrentPartner;
import com.example.orders.soap.generated.v1.GetOrderRequest;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    private final OrderQueryService queryService;

    public OrderEndpoint(OrderQueryService queryService) {
        this.queryService = queryService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    public OrderOutcome getOrder(
            @CurrentPartner PartnerIdentity partner,
            @RequestPayload GetOrderRequest request) {

        return queryService.findForPartner(
                partner.partnerId(), request.getOrderId());
    }
}
```

This assumes `findForPartner` returns `OrderOutcome` and enforces authorization. The method **does not return a JAXB response directly** because the registered custom handler writes the payload. If Spring-WS does not pick up the custom handler, the method will be rejected by the adapter—making registration and integration tests mandatory.

## 9. Registering Custom Resolvers and Return Handlers in Spring-WS

Spring-WS uses `DefaultMethodEndpointAdapter` to invoke compatible endpoint methods. That adapter ships with built-in resolvers and return handlers, and exposes registration points for **custom method argument resolvers** and **custom method return value handlers**.

### 9.1. Configuration Pattern

Configure the actual `DefaultMethodEndpointAdapter` instance used by the dispatcher with your extensions:

```java
// Illustrative configuration executed when initializing the adapter:
// "adapter" is Spring-WS's ACTUAL DefaultMethodEndpointAdapter.
// "partnerResolver" and "outcomeHandler" are custom beans.

adapter.setCustomMethodArgumentResolvers(
        java.util.List.of(partnerResolver));
adapter.setCustomMethodReturnValueHandlers(
        java.util.List.of(outcomeHandler));
```

Depending on your Spring-WS version and `@EnableWs` / Spring Boot auto-configuration setup, the adapter may already be created by the framework. Use the **customization hook supported by your version** or define one authoritative adapter in the application context. **Never simply instantiate `new DefaultMethodEndpointAdapter()` after startup assuming the dispatcher will pick it up automatically.**

An application-owned factory configuration might look like:

```java
// Conceptual illustration in a configuration where you are responsible for
// creating DefaultMethodEndpointAdapter; servlet/WSDL config omitted.
@Bean
public DefaultMethodEndpointAdapter soapMethodEndpointAdapter(
        CurrentPartnerArgumentResolver partnerResolver,
        OrderOutcomeReturnValueHandler outcomeHandler) {

    DefaultMethodEndpointAdapter adapter =
            new DefaultMethodEndpointAdapter();
    adapter.setCustomMethodArgumentResolvers(
            java.util.List.of(partnerResolver));
    adapter.setCustomMethodReturnValueHandlers(
            java.util.List.of(outcomeHandler));
    return adapter;
}
```

To use this, import `org.springframework.ws.server.endpoint.adapter.DefaultMethodEndpointAdapter` and verify **you do not create a duplicate adapter bean alongside one registered by `@EnableWs`**. If Spring-WS auto-configuration already provides the adapter in your project, **customize the existing bean via the appropriate hook** instead of blindly adding a second adapter. Framework versions may differ in bean naming or adapter ordering, so verify via integration tests that your extensions are actually invoked.

### 9.2. Do Not Overwrite All Default Resolvers

`DefaultMethodEndpointAdapter` includes built-in resolvers/handlers for `@RequestPayload`, `@ResponsePayload`, JAXB, `Source`, and context types. Replacing **the entire default list** with just your two custom extensions can break standard JAXB endpoints.

When the framework provides setters specifically for **custom** resolvers/handlers, prefer those additive hooks instead of replacing built-ins. Check ordering rules:

- A custom resolver must never accidentally claim standard JAXB or context parameters.
- A custom return handler must never hijack all `@ResponsePayload` methods.
- If two extensions ever match the same type, behavior depends on order; keep `supports...` predicates disjoint or establish clear precedence.
- Configure all extensions at bean initialization time—never mutate adapter lists concurrently during live requests.

### 9.3. Supporting Beans Configuration

The example classes require application-supplied dependencies:

| Bean / Component | Origin | Notes |
|---|---|---|
| `VerifiedPartnerSource` | Project security adapter | Returns identity only after trusted verification |
| `CurrentPartnerArgumentResolver` | Application bean | Receives `VerifiedPartnerSource` |
| `OrderOutcomeMapper` | Application mapper bean | Keeps domain models out of schemas |
| `Jaxb2Marshaller` | Spring OXM | `contextPath` or `classesToBeBound` matching generated JAXB v1 |
| `OrderOutcomeReturnValueHandler` | Application bean | Receives mapper and marshaller |
| `DefaultMethodEndpointAdapter` | Spring-WS infrastructure | Must be the active adapter used by the dispatcher |

Recommended package layout:

```text
src/main/java/com/example/orders/
  soap/
    endpoint/OrderEndpoint.java
    argument/CurrentPartner.java
    argument/CurrentPartnerArgumentResolver.java
    returnvalue/OrderOutcomeReturnValueHandler.java
    mapper/OrderOutcomeMapper.java
    security/VerifiedPartnerSource.java
    config/SoapEndpointAdapterConfiguration.java
  application/
    OrderQueryService.java
    OrderOutcome.java
    identity/PartnerIdentity.java
  domain/
    ...
src/main/resources/contracts/orders/v1/orders.xsd
target/generated-sources/jaxb/
  .../GetOrderRequest.java
  .../GetOrderResponse.java
```

Never hand-edit generated JAXB classes to attach custom argument or return annotations. Adapters bridge the SOAP contract and application model while XSD remains versioned under `resources/contracts`.

## 10. Resolution Mechanics and Errors When an Adapter Does Not Support a Method

Spring-WS must resolve **every parameter** and the **return type** of an endpoint method. A method matched by `@PayloadRoot` can still be rejected if the adapter lacks a suitable resolver or handler.

### 10.1. Common Failure Scenarios

| Symptom | Likely Cause | How to Verify |
|---|---|---|
| `@PayloadRoot` matches yet method fails to invoke | Adapter lacks support for parameter/return types | Unit-test `supportsParameter` and `supportsReturnType` |
| `@CurrentPartner` is never injected | Custom resolver unregistered or attached to wrong adapter | Check bean wiring and endpoint integration test |
| JAXB requests stop unmarshalling after adding extension | Overwrote built-in resolvers or broke JAXB config | Preserve default resolvers and check schema/binding |
| Return handler never runs even though method returns `OrderOutcome` | Handler unregistered or type mismatch | Check exact type, ordering, and adapter logs in tests |
| SOAP Body response is empty | Handler wrote no payload or method returned `null` | Inspect `handleReturnValue` and `messageContext.getResponse()` |
| SOAP Body contains nested `Envelope` | Handler wrote a full SOAP Envelope into `PayloadResult` | Marshal only the global response element into payload |
| Client reports wrong namespace or schema error | Mapper/marshaller emitted wrong QName or order | Validate response against XSD and golden XML tests |
| One endpoint works, another breaks | Overly broad `supports...` or resolver order conflict | Restrict predicates to exact annotation + type |
| Security errors turn into success responses | Resolver fabricates identity or swallows exceptions | Fail closed and map to proper Fault/transport error |

### 10.2. Return Handlers Should Receive Immutable Values

`OrderOutcome` is an immutable record—easy to test and safe across layers. Avoid building a generic return handler accepting an arbitrary `Map<String, Object>` and emitting XML keys absent from the XSD; that breaks contracts and hampers validation.

If multiple response types share structure, consider a sealed interface or marker types where `supportsReturnType` resolves the exact runtime type to the right operation's global element. Never let Java type names dictate SOAP local names directly.

## 11. Errors, SOAP Faults, and Security Boundaries

Custom resolvers/handlers operating at the **adapter layer** should follow strict safety principles:

1. Never read and trust caller identity from unverified SOAP payloads.
2. Never return `null` when the contract requires an identity or mandatory response.
3. Never swallow exceptions and fabricate "success" substitutes.
4. Never log stack traces, tokens, certificate secrets, or sensitive SOAP content.
5. Never build Fault codes via XML string concatenation; use Spring-WS SOAP Fault mechanisms.

### 11.1. Error Classification

| Error | Detection Layer | External Representation |
|---|---|---|
| Wrong SOAP Envelope version | Message factory/transport | SOAP `VersionMismatch` or HTTP error per stack |
| XML payload violates XSD | Schema validation | Client/Sender SOAP Fault for invalid request per contract |
| Invalid WS-Security signature/timestamp | Security interceptor | Rejected before business execution |
| No verified identity | `VerifiedPartnerSource` / resolver | Security fault or transport error per policy |
| Partner unauthorized for order | Application service | Unauthorized or privacy-preserving not-found Fault |
| `orderId` does not exist | Business layer | Business SOAP Fault `ORDER_NOT_FOUND` per XSD/WSDL |
| Mapper fails to produce valid XML | Return handler/Marshaller | Server fault, sanitized logs, no internal class leakage |

`SoapFaultMappingExceptionResolver` maps predefined exception classes; typed fault details require custom resolver logic and publication in WSDL/XSD if clients generate code from them.

**Not every exception thrown inside a resolver automatically becomes a typed SOAP Fault.** Test exception paths in your exact Spring-WS version, since adapter-stage errors can diverge from exceptions thrown inside endpoint bodies.

### 11.2. WS-Security Does Not Automatically Produce `PartnerIdentity`

Adding `Wss4jSecurityInterceptor` enforces configured WS-Security rules, yet does not automatically yield an application-meaningful `PartnerIdentity`. You must map verified security credentials to a partner/tenant and authorize access to `orderId`.

With TLS/mTLS client authentication, certificate/truststore configuration sits at transport. With XML Signature/X.509 in WS-Security, verifying signatures, validity periods, and certificate chains belongs to the security layer. `MethodArgumentResolver` consumes only **trusted verification outcomes**.

## 12. Unit-Testing `MethodArgumentResolver`

Test both support predicates and behavior with/without verified identity. Example using JUnit 5 and Mockito (configure test dependencies in your project):

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import com.example.orders.application.identity.PartnerIdentity;
import com.example.orders.soap.argument.CurrentPartner;
import com.example.orders.soap.argument.CurrentPartnerArgumentResolver;
import com.example.orders.soap.security.VerifiedPartnerSource;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;
import org.springframework.core.MethodParameter;
import org.springframework.ws.context.MessageContext;

class CurrentPartnerResolverTest {

    static class SampleEndpoint {
        public void handle(
                @CurrentPartner PartnerIdentity partner,
                String unrelated) {
        }
    }

    private MethodParameter parameter(int index) throws Exception {
        Method method = SampleEndpoint.class.getMethod(
                "handle", PartnerIdentity.class, String.class);
        return new MethodParameter(method, index);
    }

    @Test
    void supportsOnlyAnnotatedPartnerIdentity() throws Exception {
        VerifiedPartnerSource source = mock(VerifiedPartnerSource.class);
        CurrentPartnerArgumentResolver resolver =
                new CurrentPartnerArgumentResolver(source);

        assertTrue(resolver.supportsParameter(parameter(0)));
        assertFalse(resolver.supportsParameter(parameter(1)));
    }

    @Test
    void injectsVerifiedPartner() throws Exception {
        MessageContext context = mock(MessageContext.class);
        VerifiedPartnerSource source = mock(VerifiedPartnerSource.class);
        PartnerIdentity expected = new PartnerIdentity("partner-42");
        when(source.requireVerifiedPartner(context)).thenReturn(expected);

        CurrentPartnerArgumentResolver resolver =
                new CurrentPartnerArgumentResolver(source);

        assertEquals(expected,
                resolver.resolveArgument(context, parameter(0)));
        verify(source).requireVerifiedPartner(context);
    }
}
```

This unit test **does not prove security is enforced**, because `VerifiedPartnerSource` is mocked. Add integration tests against the real authentication source:

- Valid certificate/token → produces expected identity.
- Invalid certificate/token → request rejected; application service never called.
- Forged `partnerId` header while signature belongs to another partner → unverified field is ignored.
- Subsequent request on the same thread never inherits the prior request's identity.

## 13. Unit-Testing `MethodReturnValueHandler`

Do not assert only `supportsReturnType`. Prove that it **marshals a valid XML payload**.

Test plan:

1. Construct `OrderOutcome("ORD-1001", "CONFIRMED", ...)`.
2. Instantiate `OrderOutcomeMapper` and `Jaxb2Marshaller` for the v1 XSD generated package.
3. Initialize a `MessageContext` with an appropriate message factory ensuring a response exists.
4. Invoke `handleReturnValue(...)` with the `MethodParameter` of an `OrderOutcome`-returning method.
5. Serialize the response and assert `{urn:example:orders:v1}GetOrderResponse` along with `orderId`, `state`, and `updatedAt`.
6. Validate the payload against `orders.xsd` and test an invalid outcome case.

Also test returning `null`: in our example, the handler fails explicitly because the contract requires a response. For one-way operations or WSDL-allowed empty responses, design a distinct handler matching those semantics.

Simple test for return-type matching:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;
import org.springframework.core.MethodParameter;

class OrderOutcomeHandlerSupportTest {

    static class SampleEndpoint {
        public OrderOutcome order() { return null; }
        public String text() { return ""; }
    }

    @Test
    void matchesOnlyOrderOutcome() throws Exception {
        Method orderMethod = SampleEndpoint.class.getMethod("order");
        Method textMethod = SampleEndpoint.class.getMethod("text");
        MethodParameter orderType = new MethodParameter(orderMethod, -1);
        MethodParameter textType = new MethodParameter(textMethod, -1);

        // mapper and marshaller are created as test fixtures.
        OrderOutcomeReturnValueHandler handler =
                new OrderOutcomeReturnValueHandler(mapper, marshaller);

        assertTrue(handler.supportsReturnType(orderType));
        assertFalse(handler.supportsReturnType(textType));
    }
}
```

`mapper` and `marshaller` in this snippet are test fixtures (omitted from the snippet); use real implementations/beans when implementing. This test checks **type selection**; actual XML marshalling must be verified separately following the steps above.

## 14. Integration Testing Through the Real Spring-WS Pipeline

Because extensions must register on the **actual adapter used by the dispatcher**, resolver/handler unit tests alone are insufficient. Use `spring-ws-test` with `MockWebServiceClient` to dispatch payloads through the Spring context.

### 14.1. Essential Test Matrix

| Scenario | Expectation |
|---|---|
| Valid `GetOrderRequest`, verified identity | Resolver injects `PartnerIdentity`; handler emits XSD-valid `GetOrderResponse` |
| Same payload, different partner's identity | Application checks ownership; blocks unauthorized data |
| Request missing trusted identity | Rejected before use-case execution |
| `@CurrentPartner` placed on `String` | Custom resolver returns `false`; misconfiguration caught |
| Method returns `OrderOutcome` | Custom handler selected |
| Method returns standard JAXB `GetOrderResponse` | Built-in return handler still works |
| XML missing `orderId` | Rejected by schema validation/interceptor |
| Wrong payload QName | Never misroutes to wrong method |
| `OrderOutcome` carries out-of-contract timestamp | Mapper/validation fails rather than silently emitting bad XML |
| Business exception `ORDER_NOT_FOUND` | Stable SOAP Fault code/detail |
| SOAP 1.1 and 1.2 per published binding | Matching Envelope, media type, and Fault |
| Invalid WS-Security signature/timestamp | Zero side effects; no spoofed identity injected |

### 14.2. Why Calling the Endpoint Method Directly Is Insufficient

If a unit test invokes:

```java
endpoint.getOrder(new PartnerIdentity("partner-42"), request);
```

the test **supplies the argument manually** and bypasses `MethodArgumentResolver`, interceptors, the message factory, and SOAP dispatch entirely. It tests only business forwarding.

Integration tests must send XML through Spring-WS's dispatcher to prove extensions are wired properly. For outbound SOAP clients, `MockWebServiceServer` tests `WebServiceTemplate` requests/responses; it **does not replace `MockWebServiceClient` for inbound endpoints**.

### 14.3. Golden XML and Interoperability Testing

Maintain golden XML samples:

```text
soap/get-order-request.xml
soap/get-order-response.xml
soap/get-order-invalid-schema.xml
soap/get-order-unauthorized-fault.xml
soap/get-order-not-found-fault.xml
```

When asserting XML, check namespace URIs, local names, XSD ordering, and values; prefixes like `o` or `ns2` do not change QNames. External Java/.NET clients know only the WSDL/XSD: internal types like `PartnerIdentity` and `OrderOutcome` must never leak as client-side requirements.

## 15. Performance and Operations

Custom resolvers/handlers carry low overhead when reading a context or converting a DTO, yet still present risks:

| Risk | Example | Mitigation |
|---|---|---|
| Expensive work inside resolver | HTTP call to IdP on every argument | Authenticate once per pipeline, cache under policy, consume verified identity |
| Parsing SOAP Body multiple times | Custom resolver parses DOM then JAXB unmarshals again | Leverage built-in payload resolvers; avoid redundant parsing |
| Holding state in singletons | Resolver stores `currentPartner` in a bean field | Use strictly per-request data; zero mutable per-request fields |
| Overly broad `supports...` | Accepting all `Object` or `String` | Require specific annotation + type; test alongside other endpoints |
| Return handler builds XML via string concatenation | Unescaped chars, wrong namespaces | Use JAXB/DOM/Source APIs properly and validate against XSD |
| Oversized SOAP responses | Handler allocates many DTO/XML copies | Cap payloads, consider pagination, profile heap |
| Sensitive data in logs | Logging full SOAP Headers, certificates, tokens | Redact and audit sanitized metadata |

For large SOAP payloads, `SaajSoapMessageFactory` may buffer the XML tree in memory. A return handler alone does not guarantee end-to-end streaming; measure end-to-end when combining schema validation, JAXB, WS-Security signing, and logging.

### 15.1. Metrics Worth Observing

- Adapter failures unable to find a resolver/handler, broken down by operation and deployment version.
- Breakdown of argument resolution time, application service execution time, and response marshalling time.
- Rate of security, validation, business, and server SOAP Faults.
- Peak heap, allocation rate, and p95/p99 latency under concurrent load.
- Contract regressions with external clients after upgrading Spring-WS/JAXB.

Never log personal data or private certificate details. A length- and character-validated correlation ID supports tracing without persisting full SOAP Envelopes.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Implementing Spring MVC's `HandlerMethodArgumentResolver` | Does not plug into `DefaultMethodEndpointAdapter` | Use Spring-WS interface from the right package |
| Resolver accepts every `String` | Clashes with other resolvers; alters unintended methods | Require exact annotation + type |
| Extracting identity from unverified XML field | Risks reading another partner's data | Read verified security context and enforce authorization |
| Putting business logic inside resolver | Hard to test, measure, and reuse | Resolver builds arguments only; application service owns business logic |
| Return handler builds XML via string concatenation | Escaping/namespace bugs and injection risks | Marshal via JAXB into `PayloadResult` |
| Return handler writes nested `Envelope` inside Body | Malformed SOAP response XML | Marshal only the global payload element; let message factory handle Envelope |
| Registering duplicate adapter alongside `@EnableWs` unchecked | Extensions ignored or ambiguous wiring | Customize the active adapter and verify via integration tests |
| Overwriting all default resolvers | Breaks standard `@RequestPayload`/`@ResponsePayload` | Use additive custom resolver/handler setters |
| Returning `null` on missing identity | Masks security failures | Fail closed and map to SOAP Fault |
| Direct-call unit tests assumed to prove extension wiring | Bypasses dispatcher/argument resolution | Verify with `MockWebServiceClient` |
| Using generated JAXB types throughout domain | XSD upgrades force domain rewrites | Isolate via mapper/return handler at SOAP boundary |
| Upgrading XSD while keeping v1 handler unchecked for v2 | Emits wrong response QNames or values | Version mappers/handlers with contract and test legacy clients |

## 17. Workflow for Implementing Custom Extensions in a Project

```mermaid
flowchart TD
    A["New endpoint need"] --> B{"Supported by built-in resolver/handler?"}
    B -->|Yes| C["Use JAXB, @RequestPayload, @ResponsePayload, or built-in contexts"]
    B -->|No| D{"Only need JAXB ↔ domain mapping?"}
    D -->|Yes| E["Use a mapper at endpoint/application boundary"]
    D -->|No| F["Design narrow annotation/type"]
    F --> G["Implement MethodArgumentResolver / MethodReturnValueHandler"]
    G --> H["Register on the active DefaultMethodEndpointAdapter"]
    H --> I["Unit-test supports/resolve/handle"]
    I --> J["MockWebServiceClient + XSD/WS-Security/Fault"]
    J --> K["Partner client interop and monitoring"]
    E --> J
    C --> J
```

Pragmatic workflow:

1. Identify the **real requirement**: what missing argument or custom return type is needed?
2. Check built-in APIs first; avoid reinventing the JAXB payload resolver.
3. Design a narrow annotation and type, confirming whether its source is trusted.
4. Keep resolvers/handlers strictly at the SOAP boundary; business semantics stay in the application service.
5. Register on the right adapter, preserving built-ins and checking ordering conflicts.
6. Write unit tests for `supports...`, conversions, and negative cases.
7. Run integration tests through the SOAP dispatcher; verify response XML against XSD/WSDL.
8. Verify security, Faults, and interoperability with partner SOAP clients.
9. Monitor runtime behavior post-deploy, especially after Spring-WS/JAXB upgrades or new operations.

### Pre-Merge Checklist

- [ ] Published XSD/WSDL has no unintended changes.
- [ ] Custom resolver matches only the exact required annotation/type.
- [ ] Identity originates from a trusted source, never self-declared client data.
- [ ] Application service still enforces authorization and business validation.
- [ ] Custom return handler handles only its dedicated return type and marshals the exact QName.
- [ ] No manual SOAP Envelope is written to `getPayloadResult()`.
- [ ] Built-in resolvers/handlers are not unintentionally overwritten.
- [ ] Extensions are registered on the active `DefaultMethodEndpointAdapter`.
- [ ] Exceptions map safely to SOAP Faults matching SOAP 1.1/1.2 and contract.
- [ ] Tests cover `MockWebServiceClient`, golden XML, negative security cases, and interoperability.

## 18. Practice Exercises

### Exercise 1 — Writing the `@CurrentPartner` Resolver

Create the annotation and resolver from the example, then:

1. Write two sample methods: one with `@CurrentPartner PartnerIdentity` and one with an unannotated `PartnerIdentity` parameter.
2. Verify `supportsParameter` returns `true` only for the first method.
3. Mock `VerifiedPartnerSource` returning `partner-42` and verify the resolver supplies that object.
4. Simulate a missing or unverified identity source; assert it fails with an error rather than returning a fake identity.
5. Explain why the resolver must never derive identity solely from `<partnerId>` inside the SOAP Body.

### Exercise 2 — Writing a Handler for `OrderOutcome`

Create the `GetOrderResponse` XSD from section 4, generated JAXB class, mapper, and return handler:

1. `supportsReturnType` accepts only `OrderOutcome`.
2. `handleReturnValue` marshals `GetOrderResponse` into the SOAP Body.
3. Use sample XML to verify QName, `state`, and timestamp.
4. Test `null` output and mapper exceptions.
5. Compared to returning `GetOrderResponse` directly with `@ResponsePayload`, identify scenarios where a custom handler genuinely helps.

### Exercise 3 — Testing Spring-WS's Active Adapter

Boot a Spring Boot app using `@EnableWs` and JAXB, and wire your custom resolver/handler using your version's API. With `MockWebServiceClient`, verify:

- A standard JAXB-only operation still works.
- The operation using `@CurrentPartner` and returning `OrderOutcome` succeeds.
- Unsupported argument/return types fail clearly without falling through to another resolver.
- Wrong-namespace requests are rejected.
- Requests lacking verified identity never execute the application service.

### Exercise 4 — Security and SOAP Faults

Model two partners A/B with separate orders. An XSD-valid SOAP request for B's `orderId` authenticated as A must be rejected. Configure Fault mapping so errors emit stable SOAP Faults without leaking certificates, tokens, or stack traces.

Send concurrent requests across distinct identities and explain why singleton resolvers/handlers must never store `currentPartner` in a shared field.

### Exercise 5 — Deciding Whether to Extend

For these three needs, choose **built-in JAXB**, **mapper**, or **custom resolver/handler** and explain why:

- Converting `BigDecimal` from `GetInvoiceResponse` to a domain `Money` value object.
- Every endpoint needing a verified `PartnerIdentity` parameter derived from mTLS.
- One specific operation building `GetOrderResponse` from a domain result with just a few lines of mapping.

The goal is not writing as many extensions as possible, but **picking the smallest testable, operable extension point**.

---

**Key takeaway:** `MethodArgumentResolver` and `MethodReturnValueHandler` extend **`@Endpoint` method invocation** in Spring-WS—they do not replace the SOAP contract. Resolvers supply parameters from trusted context; handlers serialize return values into XSD-compliant payloads. When narrowed by explicit annotations/types, registered on the active `DefaultMethodEndpointAdapter`, and tested alongside JAXB, SOAP Faults, interceptors, XML/WS-Security, and independent clients, they keep endpoints concise while preserving a solid contract-first architecture.
