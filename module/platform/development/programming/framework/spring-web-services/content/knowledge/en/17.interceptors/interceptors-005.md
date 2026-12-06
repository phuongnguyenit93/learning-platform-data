# SmartEndpointInterceptor and Scoping by Endpoint

## 1. Problem Statement: Why Should Not Every Interceptor Apply to Every SOAP Operation?

In **Spring Web Services (Spring-WS)** integrations, a SOAP application may expose multiple operations, yet not every operation needs the same pre/post execution logic. For example:

- `GetOrder` only reads order status.
- `CancelOrder` modifies state and must record a more detailed **audit trail**.
- Another operation may require correlation ID logging or checking a specialized header format.
- Schema validation typically applies broadly to messages within a contract, whereas a business audit interceptor may fit only a specific group of operations.

If you register a regular `EndpointInterceptor`, you often have to place conditional checks inside `handleRequest(...)`, `handleResponse(...)`, and `handleFault(...)`, or accept the interceptor running on unrelated endpoints. When an API spans multiple WSDLs or versions, this creates redundant auditing, noisy logs, extra overhead, and blurred boundaries of responsibility.

Spring-WS's **`SmartEndpointInterceptor`** solves the problem of **selectively applying an interceptor based on the routed endpoint**. It extends `EndpointInterceptor` with `shouldIntercept(MessageContext, Object endpoint)`, deciding whether the interceptor is attached to the processing chain for the **current request**.

This fits **contract-first** SOAP architectures especially well: operation names and XML elements are defined in XSD/WSDL; the server uses endpoint mapping to select the matching Java method, and only then decides which interceptors apply.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `EndpointInterceptor` from `SmartEndpointInterceptor` and understand `shouldIntercept(...)`.
2. Identify the `endpoint` object passed by Spring-WS to interceptors, especially `MethodEndpoint` when using `@Endpoint`/`@PayloadRoot`.
3. Scope auditing, telemetry, or custom checks to **a single SOAP operation, group of methods, or endpoint bean** without re-reading the entire SOAP Body.
4. Register smart interceptors in `WsConfigurerAdapter` and avoid confusing *registration scope* with *conditional execution*.
5. Understand the `handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion` lifecycle, including fault handling and stopping the chain.
6. Avoid using selective filtering as the sole security control where a **fail-closed** policy is required.
7. Test using `MockWebServiceClient`, HTTP integration, XSD validation, and negative test suites.

Running example: an `OrdersService` SOAP service with `GetOrder` and `CancelOrder` under namespace `https://example.org/orders/v1`. `CancelOrder` is marked for auditing; `GetOrder` is not. Addresses and order IDs in this lesson are illustrative.

## 2. Understanding the Interceptor's Position in the Spring-WS Pipeline

A SOAP request typically flows through these conceptual layers:

```mermaid
flowchart TD
    A["SOAP HTTP POST"] --> B["MessageDispatcherServlet"]
    B --> C["MessageDispatcher"]
    C --> D{"Did EndpointMapping find an endpoint?"}
    D -->|No| E["No endpoint mapping"]
    D -->|Yes| F["Endpoint, e.g., MethodEndpoint"]
    F --> G["Set of registered EndpointInterceptors"]
    G --> H{"SmartEndpointInterceptor.shouldIntercept?"}
    H -->|false| I["Skip this smart interceptor"]
    H -->|true| J["Add smart interceptor to current chain"]
    I --> K["Process remaining eligible interceptors"]
    J --> K
    K --> L["EndpointAdapter invokes endpoint method"]
    L --> M["SOAP response / SOAP Fault"]
    M --> N["Process response/fault/completion interceptors"]
```

This diagram explains **responsibilities**. Actual mechanics depend on the endpoint mapping, Spring-WS version, interceptor chain, and early-termination scenarios. Do not infer from the diagram that every callback runs in every case.

### 2.1. Distinguishing Three Decisions

| Question | Responsible Component | Outcome |
|---|---|---|
| Which handler matches the SOAP Body/Action? | `EndpointMapping` | Selects endpoint or finds none |
| Does this selective interceptor apply to that endpoint? | `SmartEndpointInterceptor.shouldIntercept(...)` | Includes or excludes interceptor from chain |
| Does the endpoint method have a framework-supported Java signature? | `EndpointAdapter` and resolvers/handlers | Invokes method or reports adapter error |

**`SmartEndpointInterceptor` does not replace `EndpointMapping` or `EndpointAdapter`.** It does not create SOAP operations, teach JAXB about missing classes, fix `@PayloadRoot` namespace mismatches, or route a request sent to the wrong servlet.

### 2.2. Difference Between `EndpointInterceptor` and `SmartEndpointInterceptor`

`EndpointInterceptor` provides the standard callbacks:

```java
boolean handleRequest(MessageContext context, Object endpoint)
        throws Exception;

boolean handleResponse(MessageContext context, Object endpoint)
        throws Exception;

boolean handleFault(MessageContext context, Object endpoint)
        throws Exception;

void afterCompletion(MessageContext context, Object endpoint,
                     Exception exception) throws Exception;
```

The signatures above are **API descriptions**, not a complete Java interface definition. The actual callbacks belong to `org.springframework.ws.server.EndpointInterceptor`.

`SmartEndpointInterceptor` extends that interface and adds:

```java
boolean shouldIntercept(MessageContext context, Object endpoint);
```

If `shouldIntercept(...)` returns `false`, that interceptor is not selected for the current endpoint by smart-interceptor-aware endpoint mappings. If it returns `true`, it can participate in request/response/fault/completion callbacks per the normal lifecycle.

**Both conditions are required:** the interceptor must be **registered** in the endpoint mapping's chain and `shouldIntercept(...)` must evaluate to **true** for the request. Declaring a smart interceptor bean in the ApplicationContext without registering it on a mapping **does not guarantee** it will run.

### 2.3. Scoping and Execution Order Are Two Distinct Concepts

- **Scope:** whether an interceptor is selected for the current endpoint.
- **Order:** among selected interceptors, which executes earlier or later.
- **Short-circuit condition:** a `handleRequest(...)` returning `false` can stop calling the endpoint or downstream interceptors; the response must then conform to the contract/policy.

Never use `shouldIntercept(false)` as a substitute for `handleRequest(false)`: one means **skip the interceptor itself**, whereas the other means **halt normal progression after the interceptor was selected**, per the dispatcher lifecycle.

## 3. Contract-First: Two Operations for Testing Scoping

Suppose our WSDL 1.1 defines two operations:

| WSDL Operation | Global Input Element | Global Output Element | Special Audit Required |
|---|---|---|---|
| `GetOrder` | `{https://example.org/orders/v1}GetOrderRequest` | `GetOrderResponse` | No |
| `CancelOrder` | `{https://example.org/orders/v1}CancelOrderRequest` | `CancelOrderResponse` | **Yes** |

### 3.1. Self-Contained Sample XSD

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.org/orders/v1"
           targetNamespace="https://example.org/orders/v1"
           elementFormDefault="qualified">

  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:string">
      <xs:pattern value="ORD-[0-9]{6}"/>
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
        <xs:element name="orderId" type="tns:OrderIdType"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CancelOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="tns:OrderIdType"/>
        <xs:element name="reason" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CancelOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="tns:OrderIdType"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

This example focuses on XML payloads. In an actual WSDL, each input/output element is referenced via `message/part`, `portType/operation`, and `binding`. SOAPAction (SOAP 1.1) or the action parameter (SOAP 1.2) is declared in the binding, not derived automatically from Java method names.

The example omits typed SOAP Faults; if an approved enterprise contract includes `wsdl:fault`, preserve it and test the corresponding detail XML.

### 3.2. Sample Request XML

```xml
<ord:GetOrderRequest xmlns:ord="https://example.org/orders/v1">
  <ord:orderId>ORD-000123</ord:orderId>
</ord:GetOrderRequest>
```

```xml
<ord:CancelOrderRequest xmlns:ord="https://example.org/orders/v1">
  <ord:orderId>ORD-000123</ord:orderId>
  <ord:reason>CUSTOMER_REQUEST</ord:reason>
</ord:CancelOrderRequest>
```

These two snippets are **SOAP Body payloads**, not full Envelopes. For SOAP 1.1 HTTP POST, wrap them in `soap:Envelope` with media type `text/xml` matching the WSDL binding.

When the server uses `@PayloadRoot`, a request is selected by the **QName of the XML root inside the SOAP Body**. Selecting the interceptor by **Java method annotation** avoids re-parsing the payload just to decide whether auditing is needed.

## 4. Scoping by Endpoint Java Method

Annotation-based Spring-WS endpoints use an object like `MethodEndpoint` to represent the routed method. The object passed to `shouldIntercept(MessageContext, Object endpoint)` can be a `MethodEndpoint` when using `@Endpoint` and `@PayloadRoot`.

Because `endpoint` has type **`Object`**, never cast it directly without checking. Systems using other endpoint styles or custom adapters may pass a different endpoint object type.

### 4.1. Selecting by Method Annotation

A maintainable choice is marking **only the method requiring audit** with a dedicated annotation:

```java
package org.example.orders.soap.audit;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface AuditedSoapOperation {
}
```

`@Retention(RUNTIME)` is essential: the interceptor uses Java reflection at request time. If the annotation were retained only at source/class level, `method.isAnnotationPresent(...)` would not see it.

### 4.2. SOAP Endpoint with Two Methods in the Same Bean

Assume the JAXB classes generated from the XSD in section 3 are `GetOrderRequest`, `GetOrderResponse`, `CancelOrderRequest`, and `CancelOrderResponse`. If your generator produces `JAXBElement` instead of root classes, adjust method signatures to match actual JAXB bindings.

```java
package org.example.orders.soap.endpoint;

import org.example.orders.soap.audit.AuditedSoapOperation;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS =
        "https://example.org/orders/v1";

    private final OrdersService service;

    public OrdersEndpoint(OrdersService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(service.statusOf(request.getOrderId()));
        return response;
    }

    @AuditedSoapOperation
    @PayloadRoot(namespace = NS, localPart = "CancelOrderRequest")
    @ResponsePayload
    public CancelOrderResponse cancelOrder(
            @RequestPayload CancelOrderRequest request) {

        service.cancel(request.getOrderId(), request.getReason());

        CancelOrderResponse response = new CancelOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus("CANCELLED");
        return response;
    }
}
```

This example shows only the SOAP endpoint/Java method boundary. `OrdersService` is a separate business service that must handle concurrency, authorization, idempotency, and business rules before cancelling an order. Never treat an audit annotation as proof that the sender is **authorized** to cancel the order.

Here, both operations live in **the same Java endpoint bean**, yet only `cancelOrder(...)` carries `@AuditedSoapOperation`. If the filter checked only the **class** `OrdersEndpoint`, it would apply to **both** operations. Therefore, to target individual operations accurately, inspect the **method**, not just the bean.

### 4.3. Distinguishing "Endpoint Bean," "Endpoint Method," and "Payload QName"

| Scope | Filtering Basis | When Appropriate |
|---|---|---|
| Entire endpoint bean | Class/bean type | Every operation in the bean requires the same policy |
| Specific method | `MethodEndpoint.getMethod()` + annotation/method identity | Specific operations need distinct audit/metrics |
| Tagged group of operations | Custom annotation with metadata | Managing business groups under reviewed policies |
| Specific payload QName | `@PayloadRoot(namespace, localPart)` or mapping check | Tying policy to the XML contract rather than Java method names |
| Entire SOAP API | Unfiltered interceptor or security/gateway policy | Mandatory validation/protection across every operation |

**Caution:** Java method names like `cancelOrder` are implementation details and need not match `wsdl:operation` names. When applying QName-based rules, use the exact namespace and local name from the XSD/WSDL rather than guessing operations from method names.

## 5. Writing a `SmartEndpointInterceptor` Selecting by Method Annotation

Below is a complete example of a **selective audit interceptor**. It logs permitted metadata events without logging SOAP request/response bodies and without checking permissions. In real applications, an audit sink must persist events according to retention and reliability policies rather than relying solely on plain logs.

### 5.1. Implementation

```java
package org.example.orders.soap.audit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.SmartEndpointInterceptor;
import org.springframework.ws.server.endpoint.MethodEndpoint;

public final class OperationAuditInterceptor
        implements SmartEndpointInterceptor {

    private static final Logger LOG =
        LoggerFactory.getLogger(OperationAuditInterceptor.class);

    @Override
    public boolean shouldIntercept(
            MessageContext messageContext, Object endpoint) {

        if (!(endpoint instanceof MethodEndpoint methodEndpoint)) {
            return false;
        }

        return methodEndpoint.getMethod()
            .isAnnotationPresent(AuditedSoapOperation.class);
    }

    @Override
    public boolean handleRequest(
            MessageContext messageContext, Object endpoint) {

        record("REQUEST", endpoint);
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext messageContext, Object endpoint) {

        record("RESPONSE", endpoint);
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext messageContext, Object endpoint) {

        record("SOAP_FAULT", endpoint);
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext messageContext,
            Object endpoint,
            Exception exception) {

        if (exception != null) {
            LOG.warn("soap_audit stage=COMPLETION_ERROR "
                    + "endpoint={} exceptionType={}",
                endpointName(endpoint),
                exception.getClass().getSimpleName());
        }
    }

    private void record(String stage, Object endpoint) {
        LOG.info("soap_audit stage={} endpoint={}",
            stage, endpointName(endpoint));
    }

    private String endpointName(Object endpoint) {
        if (endpoint instanceof MethodEndpoint methodEndpoint) {
            var method = methodEndpoint.getMethod();
            return method.getDeclaringClass().getSimpleName()
                + "#" + method.getName();
        }
        return endpoint.getClass().getSimpleName();
    }
}
```

This example uses Java 17+ `instanceof` pattern matching and local `var`. `SmartEndpointInterceptor` and `MethodEndpoint` are imported from Spring-WS, not Spring MVC.

### 5.2. Analyzing `shouldIntercept(...)`

```java
if (!(endpoint instanceof MethodEndpoint methodEndpoint)) {
    return false;
}
return methodEndpoint.getMethod()
    .isAnnotationPresent(AuditedSoapOperation.class);
```

This code states: **audit only annotation-method endpoints annotated with `@AuditedSoapOperation`**. Expected results:

| Request | Method Selected by Mapping | Annotation? | `shouldIntercept` |
|---|---|---|---|
| `GetOrderRequest` | `getOrder(...)` | No | `false` |
| `CancelOrderRequest` | `cancelOrder(...)` | Yes | `true` |
| Endpoint object not a `MethodEndpoint` | Another type | Unknown | `false` |

Returning `false` for unrecognized endpoint objects is a **convenience policy for selective auditing**, not a fail-closed policy for protecting transactions. If new operations or endpoint styles must undergo mandatory security checks, a filter that skips unknown types creates a **bypass vulnerability**. Section 11 analyzes this further.

### 5.3. Why Not Read XML Inside `shouldIntercept`?

When the goal is operation selection, Spring-WS has **already selected the endpoint**. Inspecting `MethodEndpoint` is superior to running XPath over `MessageContext.getRequest().getPayloadSource()`:

- Avoids re-parsing SOAP data just to identify an operation already resolved by mapping.
- Does not depend on XML prefixes, `SOAPAction`, or mutable input fields.
- Does not consume streaming XML sources in ways that hinder the endpoint from reading them.
- Easily unit-tested by annotation/Java method.
- Keeps audit scoping decoupled from business rules.

If decisions require **user, tenant, request values, or SOAP Headers**, read them from verified sources under a separate policy. `shouldIntercept` only handles **endpoint-level scoping**, not full authorization policy.

### 5.4. What Happens If Audit Logging Fails?

The example uses a logger and returns `true`. In systems requiring **mandatory, zero-loss auditing**, plain logging may be insufficient: design a persistent audit sink, correlation IDs, transactions/outbox, or reliable event recording with error handling and an approved fail-closed/fail-open policy.

Do not simply add a `try/catch` that swallows every error if auditing is a compliance requirement. Conversely, do not take down the entire SOAP service because a non-critical telemetry sink is slow if policy allows skipping it.

## 6. Registering a Smart Interceptor in Spring-WS

A `SmartEndpointInterceptor` must be wired into the actual endpoint mapping/interceptor chain. In annotation-driven Spring-WS Java configuration, `WsConfigurerAdapter` can be used:

```java
package org.example.orders.soap.config;

import java.util.List;
import org.example.orders.soap.audit.OperationAuditInterceptor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurerAdapter;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapInterceptorConfiguration
        extends WsConfigurerAdapter {

    @Bean
    public OperationAuditInterceptor operationAuditInterceptor() {
        return new OperationAuditInterceptor();
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(operationAuditInterceptor());
    }
}
```

In this model:

1. `@EnableWs` provides Spring-WS annotation-driven infrastructure.
2. `@Bean` creates the interceptor instance.
3. `addInterceptors(...)` appends the interceptor to the list that Spring-WS attaches to managed endpoint mappings.
4. Once an endpoint is resolved, the smart filter is consulted to scope execution for the **current request**.

**Note:** Different Spring-WS versions have varying configuration APIs or prefer the `WsConfigurer` interface and specific bean setups. This example suits Java config using `WsConfigurerAdapter`; check your project's API version. In a WAR with root and servlet child contexts, interceptor configuration must live in the **SOAP context used by the servlet**. Placing the bean in a sibling MVC context has no effect.

### 6.1. Servlet and Endpoint Configuration

Example of manually registering `MessageDispatcherServlet` in Spring Boot:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
public class SoapServletConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            soapServlet(ApplicationContext applicationContext) {

        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(false);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

This snippet illustrates the case **without SOAP servlet auto-registration**. A Spring Boot starter may already auto-register `MessageDispatcherServlet`, so avoid creating a second servlet with an overlapping URL mapping. `OrdersEndpoint`, `@EnableWs` config, and interceptors must load in the same pipeline; in multi-context WARs, verify parent/child visibility.

### 6.2. WSDL and XSD Are Separate Pieces

Static WSDLs can be published via `SimpleWsdl11Definition`; XSD-derived WSDLs can use `DefaultWsdl11Definition` per your contract workflow.

```java
@Bean(name = "orders")
public SimpleWsdl11Definition ordersWsdl() {
    SimpleWsdl11Definition definition =
        new SimpleWsdl11Definition();
    definition.setWsdl(
        new ClassPathResource("wsdl/orders.wsdl"));
    return definition;
}
```

This bean needs appropriate imports for `SimpleWsdl11Definition` and `ClassPathResource`. It represents an approved WSDL, **not registration of the audit interceptor**. With `/ws/*` mapping, metadata is typically fetched at `GET /ws/orders.wsdl`, while SOAP POSTs target the service address published in the WSDL.

### 6.3. Do Not Confuse Bean Existence with Interceptor Attachment

A common mistake:

```java
@Bean
public OperationAuditInterceptor operationAuditInterceptor() {
    return new OperationAuditInterceptor();
}
```

This only creates the bean. Without `addInterceptors(...)` or equivalent endpoint mapping configuration, the interceptor is **not guaranteed** to join the processing chain.

The best verification is **testing concrete requests**: observe audit events for `CancelOrder` while proving `GetOrder` produces none.

## 7. Scoping by Exact Payload QName or Operation Group

Method annotations work well when the development team owns endpoint code. In some systems, however, audit policies must align directly with the **XML contract** or a partner-approved operation list.

### 7.1. Filtering by `@PayloadRoot` Declared on the Method

The following logic can be used inside `shouldIntercept(...)` if the application uses only `@PayloadRoot` mappings:

```java
@Override
public boolean shouldIntercept(
        MessageContext messageContext, Object endpoint) {

    if (!(endpoint instanceof MethodEndpoint methodEndpoint)) {
        return false;
    }

    PayloadRoot root = methodEndpoint.getMethod()
        .getAnnotation(PayloadRoot.class);

    return root != null
        && "https://example.org/orders/v1".equals(root.namespace())
        && "CancelOrderRequest".equals(root.localPart());
}
```

This example requires importing `PayloadRoot` and `MethodEndpoint`. Rather than re-reading the SOAP Body, it inspects the mapping annotation declared on the Java method.

**Condition:** an operation mapped via SOAPAction or another `EndpointMapping` mechanism might not carry `@PayloadRoot`. In that case, the filter above returns `false` even though the operation is `CancelOrder`. Do not apply this pattern to every mapping style without testing.

### 7.2. Use Exact QNames, Not Arbitrary String Comparisons

If multiple contracts share the local name `CancelOrderRequest`, comparing only `localPart` will mis-select:

```text
{https://example.org/orders/v1}CancelOrderRequest
{https://example.org/legacy/v1}CancelOrderRequest
```

These two XML elements are **distinct** because their namespace URIs differ. When tying policies to an XML contract, check **both namespace URI and local name**, and version rules alongside WSDL/XSD updates.

### 7.3. Using Annotations with Metadata

Custom annotations can carry metadata:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface AuditedSoapOperation {
    String eventType();
    String policyVersion() default "v1";
}
```

Endpoint:

```java
@AuditedSoapOperation(
    eventType = "ORDER_CANCEL_REQUESTED",
    policyVersion = "v1")
@PayloadRoot(namespace = NS, localPart = "CancelOrderRequest")
@ResponsePayload
public CancelOrderResponse cancelOrder(
        @RequestPayload CancelOrderRequest request) {
    // ...
}
```

This is an **alternative variant** to the marker annotation in section 4—do not declare both definitions of the same annotation in one project. The interceptor can call `getAnnotation(AuditedSoapOperation.class)` to read metadata and emit policy-aligned events.

Never put sensitive data inside annotations. Event type/policy version are static metadata; customer IDs, credentials, and request data must be handled under separate policies.

### 7.4. Class-Level vs. Method-Level Scope?

If every method in `OrdersEndpoint` needs auditing, you can place the annotation on the **class** and inspect the declaring/bean class. However, with AOP proxies or interfaces, the runtime Java class may be a proxy rather than the source class. When using `MethodEndpoint`, inspect metadata on `getMethod()` and/or the target bean class via Spring's `AnnotatedElementUtils`/merged annotation utilities and test with runtime proxies.

If only `CancelOrder` requires auditing, **method-level** filtering is clearer. If overloaded methods carry different annotations, inspect `MethodEndpoint.getMethod()` explicitly instead of matching only the name `cancelOrder`.

## 8. Lifecycle: Request, Response, Fault, and Completion

A **selected** `SmartEndpointInterceptor` participates in the standard `EndpointInterceptor` callbacks. Conceptual sequence on success:

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant D as Spring-WS dispatcher/mapping
    participant S as SmartEndpointInterceptor
    participant E as Endpoint method
    C->>D: SOAP Request
    D->>D: Select MethodEndpoint
    D->>S: shouldIntercept(context, endpoint)
    alt Applicable
        S-->>D: true
        D->>S: handleRequest(...)
        S-->>D: true
        D->>E: Invoke Java method
        E-->>D: SOAP response payload
        D->>S: handleResponse(...)
        S-->>D: true
        D->>S: afterCompletion(...), when eligible
    else Not applicable
        S-->>D: false
        D->>E: Process via remaining chain
    end
    D-->>C: SOAP response
```

This sequence illustrates the happy path. On a fault, selected interceptors may receive `handleFault(...)` instead of `handleResponse(...)`. `afterCompletion(...)` handles cleanup and post-processing observation per the dispatcher lifecycle; **do not build critical business guarantees on the assumption that this callback always runs in every situation**, including transport failures occurring before endpoint selection.

### 8.1. Meaning of Boolean Return Values

| Method | `true` Usually Means | `false` Can Lead To |
|---|---|---|
| `shouldIntercept` | Include interceptor for endpoint | Skip this interceptor |
| `handleRequest` | Continue request chain/endpoint processing | Stop normal request progression |
| `handleResponse` | Continue response processing | Halt subsequent response chain steps |
| `handleFault` | Continue fault processing | Halt subsequent fault chain steps |

**Returning `false` in `handleRequest` does not automatically create a valid SOAP Fault.** If an interceptor acts as a policy gate and intends to block a request, it must prepare a SOAP Fault response or rejection mechanism in a Spring-WS-supported way. Blocking by returning `false` without a defined response can cause client timeouts, empty responses, or unexpected behavior.

### 8.2. Ordering Multiple Interceptors

Suppose you have:

1. Authentication/WS-Security interceptor.
2. `PayloadValidatingInterceptor` for XSD checking.
3. Smart audit interceptor scoped to `CancelOrder`.
4. Telemetry/correlation interceptor.

In `addInterceptors(...)`, registration order governs request and response/fault hooks. In typical interceptor pipelines, requests run in registration order and responses/faults run in reverse; verify on your **actual framework version and pipeline**.

If the security interceptor rejects a request before auditing, the audit interceptor may not record rejected attempts. If auditing runs before security, avoid logging rejected calls as **successful cancellations**. Distinguish events clearly:

- `CANCEL_REQUEST_RECEIVED`: server received and selected the endpoint.
- `CANCEL_AUTHORIZED`: identity/authorization passed.
- `CANCEL_COMPLETED`: business logic executed and committed.
- `CANCEL_REJECTED`: request rejected.
- `CANCEL_FAILED`: processing error.

An interceptor observing only request/fault callbacks should never emit a *business committed* event before the transaction finishes. Critical business auditing generally belongs with domain services or a transactional outbox.

### 8.3. Errors Occurring Before Endpoint Selection

If XML fails to parse or the servlet finds no endpoint mapping, `shouldIntercept(...)` may **never be called**. Therefore, auditing or security that must cover **unmapped requests** belongs at a broader layer: gateway, HTTP filter, SOAP transport/global observability, or pre-mapping security mechanisms.

## 9. Combining Smart Interceptors with XSD Validation

Spring-WS provides `PayloadValidatingInterceptor` to check SOAP Bodies against XSD. Scoping validators must follow **contract boundaries** without leaving operations unprotected.

For example, with separate XSDs for Orders and Payments, you may need:

- One validator for the Orders operation group.
- Another validator for the Payments operation group.
- A smart audit interceptor scoped only to `CancelOrder`.

However, never use the **audit** `shouldIntercept(...)` filter to decide whether the validator runs. Avoid logic like:

```java
if (!shouldAudit(endpoint)) {
    return true; // Skips schema validation too
}
```

That would let unaudited operations accept invalid XML. Schema validation and auditing are independent requirements.

### 9.1. Separate Validator Bean Configuration Example

```java
@Bean
public PayloadValidatingInterceptor ordersPayloadValidator(
        XsdSchema ordersSchema) {

    PayloadValidatingInterceptor validator =
        new PayloadValidatingInterceptor();
    validator.setXsdSchema(ordersSchema);
    validator.setValidateRequest(true);
    validator.setValidateResponse(true);
    return validator;
}
```

Declaring the bean alone **does not register** the validator on endpoint mappings. Add it via Spring-WS/`WsConfigurerAdapter` or mapping config. If the server hosts multiple schema groups with different global elements, configure appropriate validation scopes and test every root element.

### 9.2. Illustrative Configuration Order

```java
@Override
public void addInterceptors(
        List<EndpointInterceptor> interceptors) {

    interceptors.add(securityInterceptor);
    interceptors.add(ordersPayloadValidator);
    interceptors.add(operationAuditInterceptor);
}
```

This is an **illustrative fragment**: `securityInterceptor`, `ordersPayloadValidator`, and `operationAuditInterceptor` are assumed to be properly configured beans, not a standalone compilable class. Note especially:

- `securityInterceptor` typically requires WS-Security crypto, policies, truststore, and timestamp config.
- `ordersPayloadValidator` must apply to Orders schema requests/responses, **not blindly** to Payments if the app serves both.
- `operationAuditInterceptor` selects only certain methods, without widening or narrowing the scope of the other two interceptors.
- Whether security failures should be audited by `operationAuditInterceptor` must be decided deliberately and tested with negative cases.

## 10. When Is `SmartEndpointInterceptor` Not Appropriate?

`SmartEndpointInterceptor` is not a universal solution for every per-operation policy.

| Requirement | Use `SmartEndpointInterceptor`? | Reason |
|---|---|---|
| Selective auditing for `CancelOrder` | **Yes** | Resolved endpoint method is a clear criterion |
| Per-endpoint/operation metrics | Yes | Can filter or label from `MethodEndpoint` |
| Business SOAP header relevant to only a few operations | Yes, if handled after mapping | Method scoping avoids unnecessary checks |
| Mandatory security across the entire SOAP API | **Do not use opt-in smart filter alone** | New/unmapped operations can bypass |
| Blocking oversized XML before parsing | No | Needs transport/gateway/body-size limits |
| Blocking unauthenticated requests before endpoint mapping | Insufficient | Filter only runs after endpoint selection |
| Detecting malformed SOAP Envelopes | No | Fails before endpoint selection |
| Choosing endpoint by SOAP Action/payload | No | Job of `EndpointMapping` |
| JAXB and XML Schema binding | No | Job of OXM/validator |
| Checking cancel permissions by user and DB state | Do not rely solely on smart filter | Requires security/domain policy and atomic state checks |
| Recording "cancellation committed" event | Do not emit solely in `handleRequest` | Domain transaction/outbox fits better |

### 10.1. Fail-Closed Principle for Security

Suppose `CancelOrder` requires X.509/WS-Security authentication and authorization. If you write only:

```java
return endpoint instanceof MethodEndpoint m
    && m.getMethod().isAnnotationPresent(ProtectedOperation.class);
```

and only apply the **security interceptor** when it returns true, a developer forgetting the annotation on a new operation leaves that endpoint **unprotected**. That is a dangerous fail-open design.

A safer policy:

1. Protect the **entire SOAP surface** by default at the transport/WS-Security layer per contract/security profile.
2. Any public endpoint exception must be explicitly declared, reviewed, and tested for allow/deny.
3. For state-changing operations, enforce **authorization** inside the domain/application service based on verified identity.
4. Test a new/unannotated operation to prove it **cannot bypass** security.
5. Never treat client-supplied SOAPAction or QName as proof of authorization.

Smart interceptors work well for **auxiliary scoping**, not as a replacement for core authentication/authorization systems.

### 10.2. Using Annotations as Policy Metadata

If an enterprise requires explicit policy per operation, require policy annotations alongside a **startup test** verifying every operation is classified. For instance, require every `@PayloadRoot` method to bear either `@PublicSoapOperation` or `@ProtectedSoapOperation`, never neither; startup/tests reject unclassified operations from becoming public.

This governance policy spans beyond `SmartEndpointInterceptor` itself; use reflection/static checks to catch missing annotations and integration tests to verify runtime enforcement.

## 11. Scope by Endpoint Class, Method, or SOAPAction: How to Choose?

### 11.1. By Class

If every method in `InventoryEndpoint` needs timing while `OrdersEndpoint` does not, filtering by class/bean identity works. However, with AOP proxies, the runtime Java class may be a proxy rather than the target class. With `MethodEndpoint`, inspect metadata from `getMethod()` and/or the target bean class and verify at runtime.

Never match strings like `getClass().getSimpleName().contains("Inventory")` as a security check. Renaming a class or compiler proxies can break the rule.

### 11.2. By Method Annotation

Ideal when distinguishing `GetOrder` and `CancelOrder` inside the same `OrdersEndpoint`. Section 5's code illustrates this option. If annotations live on interfaces, source methods, meta-annotations, or proxies, verify whether `getMethod().isAnnotationPresent(...)` finds them; use Spring's merged-annotation utilities when needed.

### 11.3. By `@PayloadRoot`

Suitable when tying policies directly to XML root QNames published in XSD/WSDL. Drawback: if an operation maps by `@SoapAction` instead of `@PayloadRoot`, filtering by the payload-root annotation will miss it.

### 11.4. By SOAPAction

SOAPAction in SOAP 1.1 or `action` in SOAP 1.2 serves routing/intent purposes, not trustworthy identity assertions. Mapping via `SoapActionEndpointMapping` or equivalent is an **endpoint selection** choice, distinct from `SmartEndpointInterceptor` scoping.

To scope auditing to a resolved operation, checking method/mapping metadata is more reliable than reading a raw client-supplied HTTP header. Signatures, authentication, and authorization must still be enforced independently.

### 11.5. By Package or Contract Version

When WSDL v1 and v2 coexist:

```text
org.example.orders.soap.v1.OrdersV1Endpoint
org.example.orders.soap.v2.OrdersV2Endpoint
```

A smart interceptor can filter by version annotation/metadata rather than fragile package-name string matching. Separating scope by version avoids applying v1 auditing to v2 or vice versa. Splitting v1/v2 must also stay consistent across XSD, QNames, JAXB contexts, endpoint mappings, and security policies.

## 12. Thread-Safety and State in Singleton Smart Interceptors

Spring interceptors are normally singleton beans. Multiple SOAP requests can share **the same interceptor instance** concurrently.

### 12.1. What Not to Do

```java
public class BadInterceptor implements SmartEndpointInterceptor {
    private String currentOperation; // Wrong: shared mutable state

    @Override
    public boolean shouldIntercept(
            MessageContext context, Object endpoint) {
        currentOperation = endpoint.toString();
        return true;
    }

    // Other callbacks read currentOperation...
}
```

This **intentionally incomplete snippet** illustrates an anti-pattern. Under concurrent requests, request B can overwrite `currentOperation` before request A reaches `handleResponse`, tagging the audit log with the wrong operation.

### 12.2. Safer Design

- Derive the operation from the `endpoint` parameter passed to **each callback**, never saving it in a mutable singleton field.
- For correlation IDs or request-only state, use **request-scoped context**/message properties matching the API and lifecycle.
- If using MDC, clear MDC in `finally` at request completion to avoid leaking context across thread pools.
- If using an asynchronous audit sink, attach full operation/correlation metadata directly to each event rather than reading a mutable global field.
- Never share a stateful XML parser/XPath evaluator or stateful JAXB Marshaller arbitrarily across threads.

Section 5's `OperationAuditInterceptor` does not store `endpoint` in a field, avoiding that bug. Verify logger/sink thread-safety for your chosen implementation.

## 13. SOAP Faults and When Callbacks May Not Execute

A smart interceptor selected for `CancelOrder` can encounter these situations:

| Scenario | `shouldIntercept` | `handleRequest` | `handleResponse`/`handleFault` |
|---|---|---|---|
| `CancelOrder` succeeds | Usually true | Runs | Response callback per lifecycle |
| `CancelOrder` causes business SOAP Fault | Usually true | Runs | Fault callback per lifecycle |
| `GetOrder` is unaudited | false | Does not run on this interceptor | Does not run on this interceptor |
| Malformed XML before mapping | May not be called | No | No |
| SOAP Body QName has no endpoint | May not be called | No | No |
| Preceding security interceptor blocks | Depends on mapping/chain | May not run | Depends on policy and response |
| Transport/connection failure cuts off request | May not complete | Depends on timing | Never assume it always runs |

**Do not equate `handleResponse` alone with "transaction succeeded" if a response was built yet the domain transaction failed or rolled back afterward.** Audit outcomes must coordinate with domain transactions and event persistence.

### 13.1. Should Audit Rejection Create a SOAP Fault?

The smart interceptor in our example **does not block**; it only records events. If you build an interceptor acting as a policy *gate*, you must:

1. Determine whether the policy is mandatory.
2. Ensure scope covers every protected endpoint.
3. Verify identity/signature/timestamp before trusting inputs.
4. On rejection, construct a SOAP Fault matching the SOAP version and contract rather than only returning `false`.
5. Test both rejected and valid requests; domain services must not run when unauthorized.
6. Monitor unmapped requests or pre-interceptor blocks at another layer.

In SOAP 1.1, client-side errors typically use Fault codes like `Client`; SOAP 1.2 uses `Sender` and a different Fault structure. Never hand-build Fault XML strings when the framework provides fault resolvers or SOAP message APIs.

## 14. Testing Scope with `MockWebServiceClient`

The key behavioral assertions to prove are:

- Request to `CancelOrder` → smart interceptor **is selected and runs**.
- Request to `GetOrder` → smart interceptor **is not selected**.
- Both SOAP requests still route properly to their respective endpoints.
- SOAP Faults from `CancelOrder` flow through the fault path without logging secrets.
- Schema-invalid or security-invalid requests are handled by their respective layers rather than accidentally slipping past smart audit rules.

### 14.1. Creating a Testable Audit Sink to Count Events

Production examples use a Logger; for testing, route event recording through an interface replaceable by a fake/spy bean:

```java
public interface SoapAuditSink {
    void record(String stage, String operation);
}
```

A test-only implementation:

```java
import java.util.concurrent.ConcurrentLinkedQueue;

public final class RecordingSoapAuditSink
        implements SoapAuditSink {

    private final ConcurrentLinkedQueue<String> events =
        new ConcurrentLinkedQueue<>();

    @Override
    public void record(String stage, String operation) {
        events.add(stage + "|" + operation);
    }

    public long countStage(String stage) {
        return events.stream()
            .filter(e -> e.startsWith(stage + "|"))
            .count();
    }

    public void clear() {
        events.clear();
    }
}
```

To use this sink, inject `SoapAuditSink` into the production interceptor constructor instead of calling the Logger directly; `shouldIntercept(...)` stays unchanged. This is a **design upgrade** over section 5's class—do not assume adding a sink bean automatically changes the earlier class.

### 14.2. Testing Both SOAP Operations

```java
@SpringBootTest
class ScopedAuditInterceptorTest {

    @Autowired
    ApplicationContext context;

    @Autowired
    RecordingSoapAuditSink auditSink;

    @BeforeEach
    void reset() {
        auditSink.clear();
    }

    @Test
    void getOrderDoesNotRunCancellationAudit() {
        var client = MockWebServiceClient.createClient(context);

        String request = """
            <ord:GetOrderRequest xmlns:ord="https://example.org/orders/v1">
              <ord:orderId>ORD-000123</ord:orderId>
            </ord:GetOrderRequest>
            """;

        client.sendRequest(withPayload(new StringSource(request)))
            .andExpect(noFault());

        assertEquals(0, auditSink.countStage("REQUEST"));
    }

    @Test
    void cancelOrderRunsAuditOnce() {
        var client = MockWebServiceClient.createClient(context);

        String request = """
            <ord:CancelOrderRequest xmlns:ord="https://example.org/orders/v1">
              <ord:orderId>ORD-000123</ord:orderId>
              <ord:reason>CUSTOMER_REQUEST</ord:reason>
            </ord:CancelOrderRequest>
            """;

        client.sendRequest(withPayload(new StringSource(request)))
            .andExpect(noFault());

        assertEquals(1, auditSink.countStage("REQUEST"));
    }
}
```

This test uses JUnit 5, `spring-ws-test`, and Java 17+, requiring imports:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
```

**Test prerequisites:** `RecordingSoapAuditSink` must be registered as a bean and injected into the active interceptor; JAXB classes, an `OrdersService` test fixture, `@EnableWs`, endpoint mappings, and a servlet-compatible Spring context must also exist. This is a **test skeleton illustrating scope assertions**, not copy-pasteable standalone code without fixtures/injection.

For instance, `@TestConfiguration` can provide a `@Primary` fake sink replacing the production sink. When running tests in parallel, isolate event storage per test/request rather than calling `clear()` on a shared singleton.

### 14.3. Directly Testing `shouldIntercept`

To test the filter without starting a SOAP servlet, construct `MethodEndpoint` instances for both methods using your Spring-WS version's API and call `shouldIntercept(...)`:

| Endpoint Method | Expectation |
|---|---|
| `OrdersEndpoint#getOrder(...)` | `false` |
| `OrdersEndpoint#cancelOrder(...)` | `true` |
| Non-`MethodEndpoint` endpoint object | `false` per example |
| New method missing audit annotation | `false`; security tests must check if fail-closed is needed |

Still, **filter unit tests do not replace integration tests**: prove `addInterceptors(...)` is used by Spring-WS, endpoint mapping produces `MethodEndpoint`s properly, and callbacks run on real requests.

### 14.4. Negative Tests for Early Failures

Send XML with the wrong namespace or malformed XML. If no endpoint is resolved, the smart audit interceptor may not run; this **matches the designed scope**. To audit unmapped attempts too, place telemetry at the HTTP transport/global pipeline layer.

Send `CancelOrderRequest` with an `orderId` violating the XSD pattern. If the XSD validator rejects before auditing, no audit event may be recorded; if auditing runs before validation, the event means *request received*, not *cancellation succeeded*. Define expectations from your interceptor order and audit policy before writing tests.

## 15. Testing Real HTTP, WSDL, and SOAP Interoperability

`MockWebServiceClient` tests Spring-WS dispatch inside the context, but omits these layers:

- Servlet URL mapping and context path.
- HTTP SOAP 1.1 `Content-Type: text/xml` / SOAPAction.
- SOAP 1.2 `application/soap+xml` and action.
- Reverse proxies, TLS/mTLS, forwarded headers.
- WSDL/XSD publication and import URLs.
- WS-Security header/signature/certificate validation.
- Clients from other platforms.

For real HTTP testing, save a SOAP 1.1 Envelope:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <soap:Body>
    <ord:CancelOrderRequest>
      <ord:orderId>ORD-000123</ord:orderId>
      <ord:reason>CUSTOMER_REQUEST</ord:reason>
    </ord:CancelOrderRequest>
  </soap:Body>
</soap:Envelope>
```

Send with a POSIX shell, assuming `cancel-order-soap11.xml` holds the Envelope above and the WSDL declares this illustrative action:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: "urn:example:orders:CancelOrder"' \
  --data-binary @cancel-order-soap11.xml
```

**Note:** the action is illustrative; use the exact `soap:operation@soapAction` from your approved WSDL. Never guess actions from Java method names. If a gateway requires HTTPS/mTLS/WS-Security, a bare curl command without those headers/signatures will be rejected, which does not mean the smart interceptor is broken.

### 15.1. What to Verify on the Wire

| Observation | Purpose |
|---|---|
| HTTP request reaches the right `MessageDispatcherServlet` | Rule out routing errors |
| SOAP Body QName is `CancelOrderRequest` | Mapping selects the right method |
| Audit `shouldIntercept` returns true | Scoping works |
| Audit `handleRequest` runs exactly once | No duplicate registration |
| SOAP response/fault conforms to schema and binding | Contract preserved |
| `GetOrder` produces no cancellation audit | No overmatching |
| Invalid WS-Security is rejected | Audit filter does not disable security |
| WSDL/XSD URLs are valid and importable | External clients can generate code |
| Cross-stack clients succeed | Interoperability |

## 16. Common Errors and Troubleshooting

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `shouldIntercept` never runs | Interceptor bean not registered on mapping | `addInterceptors(...)`, Spring context, endpoint mapping |
| Bean exists but `handleRequest` never runs | `shouldIntercept=false` or chain blocked early | Actual endpoint object, annotations, interceptor order |
| Audit runs for both `GetOrder` and `CancelOrder` | Registered plain interceptor or filtered by class instead of method | `implements SmartEndpointInterceptor` and method logic |
| Audit does not run for `CancelOrder` | Missing/wrong-retention annotation; mapping picked another method | Runtime `MethodEndpoint.getMethod()`, test fixture |
| `ClassCastException` | Casting every `endpoint` blindly to `MethodEndpoint` | Use `instanceof` and policy for other endpoint styles |
| Audit duplicated | Bean/interceptor registered multiple times or multiple servlets/mappings | Context, `addInterceptors`, auto-configuration |
| Interceptor runs only in tests | Test context differs from runtime servlet child context | Parent/child context hierarchy and HTTP integration |
| Malformed XML produces no audit | Failure occurred prior to endpoint mapping | Add transport/gateway telemetry if logging needed |
| Business SOAP Fault missing completion event | Fault path/chain differs from response path | `handleFault`, `afterCompletion`, order, exception handling |
| Enabling validator makes audit vanish | Validator rejected request before audit | Interceptor order and meaning of audit events |
| All operations unexpectedly public | Security applied only via opt-in annotation; new endpoint untagged | Fail-closed policy, negative authorization tests |
| `No endpoint mapping found` error | Wrong QName or endpoint not scanned | Payload root QName, `@PayloadRoot`, component scanning |
| `No adapter for endpoint` error | Method signature unsupported by adapter | JAXB types, `@RequestPayload`, `@ResponsePayload` |
| Valid WSDL yet external clients fail | SOAP address, TLS, SOAPAction, schema imports | HTTP/integration tests against public endpoint |
| Response XML violates XSD | Serializer/JAXB mapping drifted from contract | Response schema validation |
| Audit leaks PII | Logging raw SOAP Body/WS-Security Header | Log minimal metadata, mask/redact, restrict access |

### Practical Diagnostic Sequence

1. Confirm the request reached the right SOAP servlet; check URL, context path, SOAP version, and payload QName.
2. Confirm `EndpointMapping` selected a method.
3. Check whether `endpoint` in `shouldIntercept(...)` is a `MethodEndpoint`.
4. Inspect annotation metadata on the **actual selected method**.
5. Verify the interceptor was passed to `addInterceptors(...)` of the right SOAP ApplicationContext.
6. Check ordering against other interceptors and possible short-circuiting.
7. Identify whether the failure occurred in request, response, SOAP Fault, or pre-mapping.
8. Add regression tests for 1 selected operation, 1 excluded operation, 1 fault, and 1 early-failure case.
9. Run independent security checks to prevent accidental scope holes.

## 17. Operational Control Design

### 17.1. Metrics and Audits Should Carry Correlation IDs

An audit event can include:

```text
eventType: CANCEL_REQUEST_RECEIVED
operation: CancelOrder
contractVersion: orders-v1
correlationId: 4d0e... (example, not real data)
stage: REQUEST
result: RECEIVED
timestamp: ISO-8601 UTC
```

Never write raw SOAP Bodies, private keys, tokens, passwords, WS-Security signatures, or payment data into ordinary logs. If a correlation ID comes from the client, validate its format and length before logging/tracing.

### 17.2. Request Auditing Differs from Business Transaction Auditing

Seeing a successful SOAP response in an interceptor **does not necessarily** confirm the database transaction committed or an external integration event was delivered. For compliance-grade records, use domain events/outbox/transaction hooks and define **completed** explicitly. Smart interceptors are suited for **protocol ingress/egress** trails linked via trace IDs to domain events.

### 17.3. Compatibility and Versioning

When adding a new WSDL operation:

- Define audit/security/validation scope for that operation **before deployment**.
- Verify annotations/allowlists and test filter results.
- Never alter SOAPAction, QName, or WSDL binding just to accommodate an interceptor.
- Add regression tests for the new operation.
- Confirm existing clients still work on current operations.

If filtering relies on Java method annotations, refactoring a method can accidentally drop an annotation; reviews and tests must catch that. If filtering relies on QNames, changing namespaces/versions requires updating policies once the contract is approved.

## 18. Guided Hands-On Exercise

Assume a Spring-WS server supporting `GetOrder` and `CancelOrder`:

1. **Prepare the contract:** create the XSD from section 3; publish the WSDL or use an approved WSDL with both operations.
2. **Generate JAXB:** run XJC compatible with your Spring Boot/JAXB runtime; check `@XmlRootElement` root classes or `JAXBElement`/`ObjectFactory`.
3. **Create the endpoint:** implement `OrdersEndpoint` with both methods as in section 4 and a stub service.
4. **Create the annotation:** `@AuditedSoapOperation` with runtime retention applied only to `cancelOrder(...)`.
5. **Implement the interceptor:** implement `SmartEndpointInterceptor`, filtering via `MethodEndpoint` and the annotation.
6. **Register:** add the interceptor in `WsConfigurerAdapter.addInterceptors(...)` in the SOAP ApplicationContext.
7. **Test happy path:** `GetOrder` returns a response with no cancellation event; `CancelOrder` emits REQUEST and response events.
8. **Test fault:** `CancelOrder` triggers a business SOAP Fault; verify exactly which events are recorded.
9. **Test invalid schema:** `CancelOrderRequest` with a bad `orderId` pattern; validator rejects and audit semantics match the chosen order.
10. **Test another endpoint style:** add a non-`MethodEndpoint` endpoint (if used in your project) and verify the default policy.
11. **Test security:** even without the audit annotation, send an unauthorized state-changing request; verify authorization still rejects it.
12. **Test concurrency:** send concurrent requests and confirm audits never mix operation names or correlation IDs.
13. **Test HTTP:** send SOAP 1.1/1.2 conforming to bindings through servlet and proxy; verify WSDL/XSD and SOAP Faults.
14. **Add to CI:** retain scope tests, annotation metadata checks, and deny-by-default security tests to catch bad refactors.

### Self-Check Questions

1. What method distinguishes `SmartEndpointInterceptor` from `EndpointInterceptor`, and for what purpose?
2. If `shouldIntercept(...)` returns false, does that prevent the endpoint from executing?
3. If `handleRequest(...)` returns false, what must be prepared so the client does not receive an ambiguous error?
4. Why does filtering by Java class `OrdersEndpoint` affect both `GetOrder` and `CancelOrder`?
5. What advantages does `MethodEndpoint.getMethod()` have over reading the SOAP Body manually to identify an operation?
6. When can filtering by `@PayloadRoot` miss an operation mapped via SOAPAction?
7. Why should a selective smart interceptor not serve as the sole authorization mechanism?
8. If `CancelOrder` is mapped yet no adapter supports its Java signature, can a smart interceptor fix it?
9. In what situations might `afterCompletion(...)` not execute as expected?
10. How do you prove an interceptor bean exists yet was never registered on a mapping?
11. Why does audit `CANCEL_REQUEST_RECEIVED` differ from `CANCEL_COMPLETED`?
12. Why do scope tests need both an included operation **and** an excluded operation?
13. In an environment with multiple SOAP servlet child contexts, where must `@EnableWs` and `WsConfigurer` be placed?
14. When adding a new WSDL operation, what test prevents security bypasses caused by a missing annotation?
15. Should SOAP Headers containing digital signatures and tokens be logged to make auditing easier?

## 19. Definition of Done

Endpoint-scoped interceptor filtering is integration-ready when:

- [ ] **Interceptor purpose** is clearly defined: audit, telemetry, header inspection, or other policy.
- [ ] Included and **excluded** operations/endpoints are listed and tied to WSDL/XSD versions.
- [ ] `SmartEndpointInterceptor.shouldIntercept(...)` operates on the selected endpoint object and safely handles non-`MethodEndpoint` objects.
- [ ] Filtering by method annotation/QName/class uses explicit rules without relying on log strings or untrusted client data.
- [ ] The interceptor is registered through the right `WsConfigurerAdapter` or real SOAP servlet endpoint mapping.
- [ ] Tests prove `CancelOrder` is intercepted, `GetOrder` is excluded, and no duplicate auditing occurs.
- [ ] `handleRequest`, `handleResponse`, `handleFault`, and completion are tested per required lifecycle.
- [ ] The interceptor manages per-request state safely without mutable singleton fields.
- [ ] Selective audit filtering is not the sole security layer; authorization/WS-Security remain **fail-closed**.
- [ ] XSD validation and SOAP Faults are tested independently; schema/security-invalid requests never reach business logic.
- [ ] Logging/auditing never leaks credentials, private keys, WS-Security headers, or sensitive data.
- [ ] `MockWebServiceClient` tests, HTTP integration, client interoperability, and contract-change tests are in place.
- [ ] Audit records carry correlation IDs, retention policies, and clear definitions of request/commit/fault events.

**Takeaway:** `SmartEndpointInterceptor` is the mechanism for **filtering interceptors by the routed endpoint**, enabling selective behavior without applying it to every SOAP operation. Choosing the right scope requires knowing endpoint methods/QNames; implementing it reliably also requires registering the bean on the mapping, testing the full lifecycle, never weakening validation or authorization, and preserving the XSD/WSDL contract.

## 20. References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): contract-first SOAP, endpoint mapping, interceptors, and annotation-driven configuration.
- [Spring Web Services — SmartEndpointInterceptor API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/server/SmartEndpointInterceptor.html): `shouldIntercept(...)` and selective interceptor interface.
- [Spring Web Services — EndpointInterceptor API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/server/EndpointInterceptor.html): request/response/fault/completion callbacks.
- [Spring Web Services — MethodEndpoint API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/server/endpoint/MethodEndpoint.html): method handler and Java endpoint metadata.
- [Spring Web Services — WsConfigurerAdapter API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/config/annotation/WsConfigurerAdapter.html): registering interceptors/resolvers in Spring-WS Java config.
- [Spring Web Services — MockWebServiceClient API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/test/server/MockWebServiceClient.html): testing endpoint dispatch and SOAP pipelines in Spring contexts.
- [Spring Web Services — PayloadValidatingInterceptor API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/server/endpoint/interceptor/PayloadValidatingInterceptor.html): request/response schema validation.
- [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl.html) and [W3C — XML Schema Part 1](https://www.w3.org/TR/xmlschema-1/): SOAP operation contracts, XML namespaces/QNames, and schema validation.
- [OWASP — Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html): SOAP/web service protection principles and authentication/authorization boundaries.
