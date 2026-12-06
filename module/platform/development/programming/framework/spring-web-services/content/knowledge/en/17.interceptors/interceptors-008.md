# PayloadTransformingInterceptor and Contract Transformation with XSLT

## 1. Context: Keeping a New SOAP Service While Serving Legacy Contract Partners

An enterprise upgrades its order service from SOAP contract v1 to v2. V1 clients send `PlaceOrderRequest`, whereas v2 uses `SubmitOrderRequest` with different element names and namespaces. The implementation team wants to:

- Continue serving v1 clients during the migration period.
- Execute business logic in a single shared application service.
- Avoid duplicating all order-processing code into two hard-to-maintain branches.
- Publish accurate XSD/WSDL contracts for both legacy and new clients.
- Preserve SOAP Faults, XML security, WS-Security, and interoperability testing.

One solution is **Spring Web Services (Spring-WS)** **`PayloadTransformingInterceptor`**. This interceptor applies **XSLT** to the **SOAP payload**: v1 requests are transformed into v2 XML **before the endpoint method processes them**, and v2 responses are transformed back into v1 **after the endpoint method returns**.

For example, a legacy client sends:

```xml
<legacy:PlaceOrderRequest
    xmlns:legacy="urn:example:orders:legacy:v1">
  <legacy:externalRef>EXT-1001</legacy:externalRef>
  <legacy:items>
    <legacy:item>
      <legacy:sku>SKU-01</legacy:sku>
      <legacy:qty>2</legacy:qty>
    </legacy:item>
  </legacy:items>
</legacy:PlaceOrderRequest>
```

The modern business endpoint expects to read:

```xml
<ord:SubmitOrderRequest
    xmlns:ord="urn:example:orders:canonical:v2">
  <ord:clientReference>EXT-1001</ord:clientReference>
  <ord:lines>
    <ord:line>
      <ord:productCode>SKU-01</ord:productCode>
      <ord:quantity>2</ord:quantity>
    </ord:line>
  </ord:lines>
</ord:SubmitOrderRequest>
```

**Direct goal:** understand `PayloadTransformingInterceptor`, configure stylesheets at the right point in the Spring-WS pipeline, and recognize **its limitations**. In particular, transforming XML does not automatically alter the WSDL, SOAP version, authentication credentials, or Fault contracts.

In the **SPRING_WEB_SERVICES** module, this belongs to the **Interceptors** chapter and connects with contract-first SOAP development, JAXB code generation, endpoints and SOAP clients, XSD/WSDL, SOAP Faults, interceptors, XML/WS-Security, certificates, and interoperability testing.

**Lesson outcomes:** you will be able to design request/response transformation mappings, write XSLT 1.0 stylesheets, scope the interceptor to legacy operations, control validation/security order, verify with `MockWebServiceClient`, and recognize when a compatibility gateway or Java mapper is needed instead.

## 2. What Does `PayloadTransformingInterceptor` Actually Do?

`PayloadTransformingInterceptor` resides in package:

```java
org.springframework.ws.server.endpoint.interceptor
        .PayloadTransformingInterceptor
```

It implements `org.springframework.ws.server.EndpointInterceptor` using XSLT-based XML transformation. It has two main properties:

| Java/Bean Property | Role | Timing |
|---|---|---|
| `requestXslt` / `setRequestXslt(Resource)` | Transforms the request XML payload | `handleRequest(...)` before the endpoint is invoked |
| `responseXslt` / `setResponseXslt(Resource)` | Transforms the normal response XML payload | `handleResponse(...)` after the endpoint completes |

You may configure only one direction (request or response); the unconfigured direction passes through unchanged. However, **at least one of the two must be set** for the interceptor to be meaningful and initialize properly.

Interceptor hooks:

| Hook | `PayloadTransformingInterceptor` Behavior |
|---|---|
| `handleRequest(MessageContext, Object)` | Applies request XSLT if configured; normally returns `true` to continue chain |
| `handleResponse(MessageContext, Object)` | Applies response XSLT if configured; normally returns `true` |
| `handleFault(MessageContext, Object)` | **Does not transform SOAP Faults** by default |
| `afterCompletion(MessageContext, Object, Exception)` | Performs no special cleanup by default |
| `afterPropertiesSet()` | Prepares stylesheets during bean initialization |

This yields three critical truths:

1. The interceptor transforms **XML payloads**, not published WSDL contracts.
2. The interceptor runs only after Spring-WS has located an **eligible endpoint**.
3. Transforming normal responses does not equate to transforming **Faults**.

Therefore, if legacy consumers require a distinct v1 fault detail, **design and handle Faults with another mechanism** rather than expecting `responseXslt` to handle them automatically.

### 2.1. Do Not Confuse with `PayloadValidatingInterceptor`

| Component | Question It Answers |
|---|---|
| `PayloadTransformingInterceptor` | "What shape must this XML be transformed into before/after the endpoint?" |
| `PayloadValidatingInterceptor` | "Is the current payload valid against the configured schema?" |
| `Wss4jSecurityInterceptor` | "Do SOAP security tokens/signatures/timestamps satisfy policy?" |
| `PayloadLoggingInterceptor` | "How should payloads be observed?" (requires redaction if sensitive) |
| `SoapFaultMappingExceptionResolver` | "How are exceptions represented as SOAP Faults?" |

Transformation **does not implicitly validate** either input or output. XML produced by XSLT may be well-formed yet violate `xs:sequence`, omit required elements, or carry values outside an XSD enum.

## 3. Pipeline Position: Endpoint Mapping Runs Before XSLT

This detail determines architectural correctness.

```mermaid
flowchart TD
    C["Legacy client sends PlaceOrderRequest v1"] --> M["MessageDispatcherServlet / SOAP message factory"]
    M --> E["EndpointMapping checks original v1 root QName"]
    E --> I["Interceptor.handleRequest: XSLT v1 → v2"]
    I --> A["EndpointAdapter / JAXB unmarshalling v2 payload"]
    A --> P["Endpoint method / application service"]
    P --> R["JAXB marshals canonical v2 response"]
    R --> O["Interceptor.handleResponse: XSLT v2 → v1"]
    O --> F["SOAP response with v1 payload"]
```

**Conceptually exact sequence:**

1. `MessageDispatcherServlet` receives the SOAP request; the message factory parses the Envelope and exposes the payload.
2. Spring-WS **selects the endpoint using the original message**, e.g., QName `{urn:example:orders:legacy:v1}PlaceOrderRequest`.
3. After endpoint selection, the `EndpointInterceptor` chain executes `handleRequest`. `PayloadTransformingInterceptor` converts the v1 payload into v2.
4. `DefaultMethodEndpointAdapter` together with argument resolvers/JAXB reads the **transformed payload** and invokes the Java method.
5. The method builds a v2 response.
6. `handleResponse` converts the v2 response payload back to v1, and Spring-WS writes the message back to the client.

**Consequence:** never write only `@PayloadRoot(namespace = V2, localPart = "SubmitOrderRequest")` and expect v1 `PlaceOrderRequest` to be transformed into v2 so the mapper recognizes it. The v1 request **never reaches the interceptor** without a matching endpoint mapping.

The starting point must be a **mapping for the legacy QName**, or a dedicated compatibility mapping/gateway for v1.

### 3.1. Sequence Diagram and Responsibility Boundaries

```mermaid
sequenceDiagram
    participant CL as SOAP client v1
    participant D as Dispatcher & endpoint mapping
    participant X as PayloadTransformingInterceptor
    participant J as JAXB endpoint adapter
    participant B as Application service
    CL->>D: SOAP Body with PlaceOrderRequest (v1 QName)
    D->>D: Select method mapped to v1 QName
    D->>X: handleRequest()
    X-->>D: Payload SubmitOrderRequest (v2 QName)
    D->>J: Invoke endpoint with v2 payload
    J->>B: SubmitOrderCommand
    B-->>J: OrderReceipt
    J-->>D: Payload SubmitOrderResponse v2
    D->>X: handleResponse()
    X-->>D: Payload PlaceOrderResponse v1
    D-->>CL: SOAP Body with v1 response
```

Not every box is an independent Java bean: the diagram clarifies ordering and where XML changes. SOAP Headers and transport still follow active policies and are not automatically converted between v1 and v2 just because the Body transformed.

## 4. Designing Both Contracts Before Writing Stylesheets

In **contract-first**, lock down v1/v2 structures and operation semantics first. We use a minimal example:

| Concept | Legacy v1 | Canonical v2 |
|---|---|---|
| Request root QName | `{urn:example:orders:legacy:v1}PlaceOrderRequest` | `{urn:example:orders:canonical:v2}SubmitOrderRequest` |
| External order ID | `externalRef` | `clientReference` |
| Item list | `items/item` | `lines/line` |
| Product code | `sku` | `productCode` |
| Quantity | `qty` | `quantity` |
| Response root QName | `PlaceOrderResponse` | `SubmitOrderResponse` |
| Confirmation ID | `receiptNo` | `orderId` |
| Status | `status` | `state` |

### 4.1. Sketching the v1 Request XSD

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:legacy:v1"
           xmlns:l="urn:example:orders:legacy:v1"
           elementFormDefault="qualified">
  <xs:element name="PlaceOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="externalRef" type="xs:string"/>
        <xs:element name="items">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="item" maxOccurs="unbounded">
                <xs:complexType>
                  <xs:sequence>
                    <xs:element name="sku" type="xs:string"/>
                    <xs:element name="qty" type="xs:positiveInteger"/>
                  </xs:sequence>
                </xs:complexType>
              </xs:element>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
  <xs:element name="PlaceOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="receiptNo" type="xs:string"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

### 4.2. Sketching the v2 Request XSD

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:canonical:v2"
           xmlns:o="urn:example:orders:canonical:v2"
           elementFormDefault="qualified">
  <xs:element name="SubmitOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="clientReference" type="xs:string"/>
        <xs:element name="lines">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="line" maxOccurs="unbounded">
                <xs:complexType>
                  <xs:sequence>
                    <xs:element name="productCode" type="xs:string"/>
                    <xs:element name="quantity" type="xs:positiveInteger"/>
                  </xs:sequence>
                </xs:complexType>
              </xs:element>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
  <xs:element name="SubmitOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="state" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

These two schemas illustrate **payload structure**; complete WSDLs also need messages, portTypes, bindings, service addresses, actions, and agreed Faults. In real systems, schemas should define code constraints, status enums, and business idempotency.

**A problem XSLT cannot solve:** if v2 requires a mandatory field such as `currency` that v1 omits and no trusted default policy exists, you cannot invent values arbitrarily. Negotiate the contract, derive from an authenticated source, or design an adapter that fails explicitly.

## 5. Stylesheet Transforming v1 Requests to v2

Store stylesheets in version-controlled source directories, e.g.:

```text
src/main/resources/
  contracts/
    orders/v1/legacy-orders.xsd
    orders/v2/canonical-orders.xsd
  xslt/
    orders/
      legacy-request-to-v2.xsl
      canonical-response-to-v1.xsl
```

Treat XSLT as an **artifact bound to a specific pair of contract versions**, avoiding vague names like `convert.xsl`. When v3 arrives, teams can add v1→v3 or v2→v3 mappings and manage compatibility separately.

### 5.1. XSLT 1.0 for Requests

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:l="urn:example:orders:legacy:v1"
    xmlns:o="urn:example:orders:canonical:v2"
    exclude-result-prefixes="l">

  <xsl:output method="xml"
              encoding="UTF-8"
              omit-xml-declaration="yes"
              indent="yes"/>

  <xsl:template match="/">
    <xsl:choose>
      <xsl:when test="l:PlaceOrderRequest">
        <o:SubmitOrderRequest>
          <o:clientReference>
            <xsl:value-of
                select="l:PlaceOrderRequest/l:externalRef"/>
          </o:clientReference>
          <o:lines>
            <xsl:for-each
                select="l:PlaceOrderRequest/l:items/l:item">
              <o:line>
                <o:productCode>
                  <xsl:value-of select="l:sku"/>
                </o:productCode>
                <o:quantity>
                  <xsl:value-of select="l:qty"/>
                </o:quantity>
              </o:line>
            </xsl:for-each>
          </o:lines>
        </o:SubmitOrderRequest>
      </xsl:when>
      <xsl:otherwise>
        <xsl:message terminate="yes">
          Unsupported legacy payload QName
        </xsl:message>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>
</xsl:stylesheet>
```

Output:

```xml
<o:SubmitOrderRequest xmlns:o="urn:example:orders:canonical:v2">
  <o:clientReference>EXT-1001</o:clientReference>
  <o:lines>
    <o:line>
      <o:productCode>SKU-01</o:productCode>
      <o:quantity>2</o:quantity>
    </o:line>
  </o:lines>
</o:SubmitOrderRequest>
```

### 5.2. Analyzing Common Pitfalls

- `l:PlaceOrderRequest` matches by **namespace URI**, not requiring real clients to use prefix `l`. Clients using `legacy` or `ns1` work whenever the URI matches.
- XPath 1.0 paths like `l:items/l:item` **must use prefixes** when input XML has a namespace. Unprefixed `item` selects no-namespace elements and will not match.
- `xsl:value-of` creates text nodes with XML escaping rather than raw markup concatenation; it does not validate field values.
- `xsl:for-each` preserves document order unless `xsl:sort` is used; this can matter for `xs:sequence` and line ordering.
- `xsl:message terminate="yes"` catches unexpected roots instead of silently emitting empty XML.
- If input contains `items` with zero `item` elements, the stylesheet produces `<o:lines/>`, yet our sample v2 XSD requires at least one line. **Pre/post schema validation remains mandatory** on untrusted data.

### 5.3. Never Let XSLT Rewrite Money Amounts or Timezones

Renaming `qty` → `quantity` is mechanical. However, `xs:decimal` arithmetic on money in XSLT 1.0 can use floating-point numbers unsuitable for financial precision. With datetimes, string-replacing `+07:00` with `Z` changes the **instant in time**, not merely its format.

If you must add taxes, convert currencies, round numbers, shift timezones, or decide business states, place that logic in application/domain services or typed numeric/date mappers with edge-case tests. Interceptors should not turn into hard-to-audit business engines.

## 6. Stylesheet Transforming v2 Responses to v1

The business endpoint returns v2 XML:

```xml
<o:SubmitOrderResponse xmlns:o="urn:example:orders:canonical:v2">
  <o:orderId>ORD-9001</o:orderId>
  <o:state>RECEIVED</o:state>
</o:SubmitOrderResponse>
```

Legacy clients expect v1 XML:

```xml
<l:PlaceOrderResponse xmlns:l="urn:example:orders:legacy:v1">
  <l:receiptNo>ORD-9001</l:receiptNo>
  <l:status>RECEIVED</l:status>
</l:PlaceOrderResponse>
```

Stylesheet `canonical-response-to-v1.xsl`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:l="urn:example:orders:legacy:v1"
    xmlns:o="urn:example:orders:canonical:v2"
    exclude-result-prefixes="o">

  <xsl:output method="xml" encoding="UTF-8"
              omit-xml-declaration="yes"/>

  <xsl:template match="/">
    <xsl:choose>
      <xsl:when test="o:SubmitOrderResponse">
        <l:PlaceOrderResponse>
          <l:receiptNo>
            <xsl:value-of
                select="o:SubmitOrderResponse/o:orderId"/>
          </l:receiptNo>
          <l:status>
            <xsl:value-of
                select="o:SubmitOrderResponse/o:state"/>
          </l:status>
        </l:PlaceOrderResponse>
      </xsl:when>
      <xsl:otherwise>
        <xsl:message terminate="yes">
          Unexpected canonical response payload
        </xsl:message>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>
</xsl:stylesheet>
```

**Essential requirement:** `state` and `status` must share the same semantics or follow an approved translation table. If canonical v2 adds `PAYMENT_PENDING` which legacy v1 does not understand, never silently return `RECEIVED` just so the client parses cleanly.

The request and response stylesheets **are not general inverses of one another**. When either side merges or drops fields, reverse transformations lose data. Evaluate compatibility by **semantics and data**, not XML syntax alone.

## 7. Configuring `PayloadTransformingInterceptor` Beans in Spring-WS

### 7.1. Simple Java Configuration

```java
package com.example.orders.soap.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.server.endpoint.interceptor.PayloadTransformingInterceptor;

@Configuration
public class LegacyTransformBeanConfiguration {

    @Bean(name = "legacyOrderTransformer")
    public PayloadTransformingInterceptor legacyOrderTransformer() {
        PayloadTransformingInterceptor interceptor =
                new PayloadTransformingInterceptor();

        interceptor.setRequestXslt(new ClassPathResource(
                "xslt/orders/legacy-request-to-v2.xsl"));
        interceptor.setResponseXslt(new ClassPathResource(
                "xslt/orders/canonical-response-to-v1.xsl"));

        return interceptor;
    }
}
```

This defines the bean; **declaring a bean does not automatically add it to every endpoint chain**. Attach the interceptor to the appropriate endpoint mapping or `WsConfigurer` per your deployment architecture. When Spring initializes the bean, `afterPropertiesSet()` prepares the stylesheets in the Spring lifecycle.

### 7.2. Equivalent Spring XML Bean Definition

If a legacy project uses Spring XML configuration:

```xml
<bean id="legacyOrderTransformer"
      class="org.springframework.ws.server.endpoint.interceptor.PayloadTransformingInterceptor">
  <property name="requestXslt"
            value="classpath:xslt/orders/legacy-request-to-v2.xsl"/>
  <property name="responseXslt"
            value="classpath:xslt/orders/canonical-response-to-v1.xsl"/>
</bean>
```

The exact property names are `requestXslt` and `responseXslt`. Avoid writing `requestXsl`/`responseXsl` or guessing names from other XSLT frameworks.

### 7.3. One-Way Transformation Only

In some cases you only want to reshape responses for legacy clients—for example, when the endpoint accepts the input directly yet legacy clients expect a different output shape:

```java
PayloadTransformingInterceptor interceptor =
        new PayloadTransformingInterceptor();
interceptor.setResponseXslt(new ClassPathResource(
        "xslt/orders/canonical-response-to-v1.xsl"));
```

Here the request stays untouched. Conversely, setting only `requestXslt` leaves the response untouched. Base this choice on **published contracts**: a legacy request QName differing from v2 typically requires both directions or a dedicated mapping design.

## 8. Applying the Interceptor Only to Legacy Operations

Registering `PayloadTransformingInterceptor` globally causes valid v2 `SubmitOrderRequest` messages to fail the v1→v2 stylesheet due to an unexpected root element, breaking new clients.

The solution is attaching the interceptor to **mappings serving v1 messages**. Spring-WS provides **smart interceptors** that filter by payload QName.

### 8.1. Conditional Configuration Example by QName

```java
package com.example.orders.soap.config;

import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.interceptor.PayloadTransformingInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadRootSmartSoapEndpointInterceptor;

@EnableWs
@Configuration
public class LegacyWsConfigurer implements WsConfigurer {

    private static final String LEGACY_NS =
            "urn:example:orders:legacy:v1";

    private final PayloadTransformingInterceptor legacyTransformer;

    public LegacyWsConfigurer(
            @Qualifier("legacyOrderTransformer")
            PayloadTransformingInterceptor legacyTransformer) {
        this.legacyTransformer = legacyTransformer;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(new PayloadRootSmartSoapEndpointInterceptor(
                legacyTransformer, LEGACY_NS, "PlaceOrderRequest"));
    }
}
```

In Spring-WS versions providing both APIs, `PayloadRootSmartSoapEndpointInterceptor` delegates to the transformer only when the **request payload has the declared namespace URI and local name**, leaving canonical v2 endpoints untouched.

**Important configuration details:**

- Bean `legacyOrderTransformer` lives in a **separate `LegacyTransformBeanConfiguration`**, avoiding circular dependencies with the config registering it.
- Keep **one controlled activation of `@EnableWs`/SOAP servlet** in the application; avoid duplicate registration alongside Spring Boot auto-configuration.
- If multiple v1 operations exist (`CancelOrderRequest`, `GetOrderRequest`), define appropriate match scopes or dedicated transformers/mappings per operation.
- You can also scope interceptors on a v1-only endpoint mapping instead of a global smart interceptor; choose based on how your project registers mappings.
- After wiring, verify with `MockWebServiceClient` that v1 requests transform, v2 requests do not, and the right endpoint runs.

### 8.2. Do Not Accidentally Filter by QName After the QName Changed

A chain with multiple smart interceptors can hit a subtle bug:

1. Interceptor A matches v1 `PlaceOrderRequest` and transforms it into v2 `SubmitOrderRequest`.
2. Interceptor B sits after A and also filters by v1 QName; when B inspects the request, the payload **may already be v2**, causing B to skip.

Thus, when combining multiple validation/transform steps, never assume "legacy-only" filters can be arranged arbitrarily around transformers. Verify when each filter inspects the QName, or attach the entire chain to a **mapping selected by the original QName** and test exact ordering. This is another reason to avoid overly complex interceptor chains just to preserve a legacy contract.

## 9. `@Endpoint` Signature When Mapping Is v1 but Payload Became v2

This is the easiest spot to get confused in practice.

### 9.1. V1-Mapped Endpoint Receiving v2 JAXB DTOs

Assume `SubmitOrderRequest` and `SubmitOrderResponse` are generated by JAXB/XJC from the v2 XSD. An endpoint can route by **v1 QName** while handling **post-XSLT v2 objects**:

```java
package com.example.orders.soap.endpoint;

import com.example.orders.application.OrderApplicationService;
import com.example.orders.soap.generated.v2.SubmitOrderRequest;
import com.example.orders.soap.generated.v2.SubmitOrderResponse;
import com.example.orders.soap.mapper.OrderContractMapper;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class LegacyOrderEndpoint {
    private static final String LEGACY_NS =
            "urn:example:orders:legacy:v1";

    private final OrderApplicationService service;
    private final OrderContractMapper mapper;

    public LegacyOrderEndpoint(
            OrderApplicationService service,
            OrderContractMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = LEGACY_NS, localPart = "PlaceOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse placeLegacyOrder(
            @RequestPayload SubmitOrderRequest request) {
        var command = mapper.toCommand(request);
        var receipt = service.submit(command);
        return mapper.toResponse(receipt);
    }
}
```

**Read each layer accurately:**

- `@PayloadRoot` identifies the **initial request QName** so Spring-WS locates the method.
- `@RequestPayload SubmitOrderRequest` is the **post-transform** type; JAXB unmarshals the new payload produced by `handleRequest`.
- The returned `SubmitOrderResponse` is marshalled into **v2 XML**.
- `handleResponse` transforms that response XML into **v1 `PlaceOrderResponse`** before sending it back to the legacy client.

If JAXB generated classes lack `@XmlRootElement` or use `JAXBElement<T>`, adapt the endpoint/marshaller to match actual XJC output. Never edit generated classes directly to "trick" endpoint mapping.

### 9.2. Canonical v2 Endpoint Bypasses Legacy XSLT

```java
@Endpoint
public class CanonicalOrderEndpoint {
    private static final String NS =
            "urn:example:orders:canonical:v2";

    private final OrderApplicationService service;
    private final OrderContractMapper mapper;

    public CanonicalOrderEndpoint(
            OrderApplicationService service,
            OrderContractMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submitOrder(
            @RequestPayload SubmitOrderRequest request) {
        var command = mapper.toCommand(request);
        var receipt = service.submit(command);
        return mapper.toResponse(receipt);
    }
}
```

This illustrates how two different request QNames can coexist and share a SOAP-independent application service. `OrderApplicationService` and `OrderContractMapper` are project-authored classes that must be implemented, enforce business validation/authorization, and return XSD-valid XML. These snippets are not a standalone runnable project.

### 9.3. Relationship to WSDL

Java signatures do not replace published WSDLs:

| Client | Published WSDL/XSD | Request QName on Wire | Response QName on Wire |
|---|---|---|---|
| V1 client | `LegacyOrders.wsdl` + v1 XSD | `PlaceOrderRequest` | `PlaceOrderResponse` |
| V2 client | `CanonicalOrders.wsdl` + v2 XSD | `SubmitOrderRequest` | `SubmitOrderResponse` |

V2 JAXB DTOs are a server-internal detail. A v1 client **must never need to know** that `SubmitOrderRequest` or the v2 namespace exists internally. If the v1 WSDL publishes v1-typed SOAP Fault details, the server must continue honoring that error contract too.

## 10. Interceptor Ordering: Validation, Transform, and Security

`EndpointInterceptor` hooks follow lifecycle rules:

- `handleRequest` runs in configured order on the **inbound** path.
- `handleResponse`/`handleFault` run in **reverse order** on the outbound path for interceptors that participated successfully.
- `afterCompletion` runs cleanup after endpoint processing per API lifecycle rules.

Accordingly, ordering must consider **both directions**, not just inbound requests.

### 10.1. Desired Chain with Two Schemas

```mermaid
flowchart LR
    A["v1 Request"] --> V1["Validate v1 XSD"]
    V1 --> T["XSLT v1 → v2"]
    T --> V2["Validate v2 XSD"]
    V2 --> E["Endpoint"]
    E --> R2["v2 Response"]
    R2 --> VR2["Validate v2 XSD"]
    VR2 --> TR["XSLT v2 → v1"]
    TR --> VR1["Validate v1 XSD"]
    VR1 --> OUT["v1 Response"]
```

Conceptually, an interceptor list **[v1 validator, transformer, v2 validator]** aligns with:

```text
handleRequest:  validate-v1 -> transform-v1-to-v2 -> validate-v2
endpoint:       process v2 payload
handleResponse: validate-v2 -> transform-v2-to-v1 -> validate-v1
```

However, configure **actual scoping** (legacy mapping) carefully and verify how smart interceptors evaluate QNames before/after transformation. Never copy this list globally so that the v1 validator inspects v2 requests. When needed, place input/output validation inside a compatibility adapter with explicit checks.

### 10.2. Ordering with WS-Security

When using WS-Security to verify signatures on the v1 SOAP Body, you must **verify the original message before altering the Body via XSLT**. Outbound, if the server signs responses, you must **transform to v1 response before signing**, otherwise the signature will break.

A common target ordering:

```text
Inbound:
  TLS/mTLS -> safe XML parse -> verify WS-Security
  -> validate v1 XML -> transform -> validate v2 XML -> endpoint

Outbound (normal response):
  endpoint -> validate v2 XML -> transform -> validate v1 XML
  -> WS-Security sign -> HTTP response
```

Because response interceptors run in reverse order of requests, a **security interceptor handling inbound verification and outbound signing** placed before the transformer inbound yields the right sequence in both directions. Exact behavior still depends on policies and configured interceptors/providers—test with actually signed requests/responses rather than relying on diagrams.

**Do not forget SOAP Headers:** `PayloadTransformingInterceptor` targets the **Body payload** and does not automatically update namespaces, policies, or versions of `wsse:Security`, `wsa:Action`, `mustUnderstand`, SOAP Envelope, or HTTP `SOAPAction`. If v1 and v2 differ in security or WS-Addressing as well, add a dedicated protocol adapter.

## 11. SOAP Faults Are Not Transformed by `PayloadTransformingInterceptor`

This is a critical limitation when implementing a compatibility layer.

`PayloadTransformingInterceptor` applies `responseXslt` to **normal responses** via `handleResponse`. Its `handleFault` **does not transform Faults** by default.

Thus, if a v2 endpoint throws an exception and Spring-WS generates a SOAP Fault with v2 details, a v1 client may:

- Fail to recognize the fault detail QName.
- Fail to map the fault code in its client stub.
- Misunderstand new error enums or field names.
- Fail during SOAP unmarshalling, even though normal requests transformed fine.

### 11.1. Designing Faults for Legacy Clients

| Error Type | Approach |
|---|---|
| V1 XML violates XSD | Return invalid-request error per v1 fault policy/WSDL |
| Transformer fails to map v1 input | Distinguish caller errors from internal config bugs; return safe Fault |
| Business returns `ORDER_DUPLICATE` | Map to published v1 error code/detail if an equivalent concept exists |
| Business returns a new state unrepresentable in v1 | Agree on a meaningful fallback or explicit v1 Fault |
| Database/internal error | Appropriate SOAP Server/Receiver Fault without leaking SQL/stack traces |
| Invalid WS-Security signature/token | Reject at security layer per SOAP/HTTP policy |

When contracts need distinct typed SOAP Faults, use a **custom exception resolver**, a dedicated v1 facade, or a gateway responsible for explicit error translation. Never stuff raw `soap:Fault` XML into `responseXslt` expecting the interceptor to invoke it on Faults.

### 11.2. SOAP 1.1 and SOAP 1.2 Have Different Fault Structures

SOAP 1.1 uses `faultcode`, `faultstring`, and `detail`; SOAP 1.2 uses `Code`, `Reason`, and `Detail`. Changing `PlaceOrderRequest` to `SubmitOrderRequest` inside the payload **does not convert SOAP 1.1 to SOAP 1.2**. If the two WSDLs use different SOAP binding versions, handle that at the message factory, transport, or compatibility gateway—not via payload XSLT alone.

## 12. XML Security: Stylesheets Must Also Be Controlled

XSLT is an XML transformation language, yet stylesheets can introduce external resource fetches:

- `document('https://...')` fetching XML from URLs.
- `xsl:include` or `xsl:import` loading other stylesheets.
- DTD/external entities in XML or stylesheets.
- Processor extension functions accessing Java, filesystem, or network depending on provider.
- Expensive XPath and huge outputs consuming CPU/heap.

If clients or partners could supply arbitrary stylesheets, the application faces **SSRF, local file disclosure, secret leakage, and denial of service**. Even developer-written stylesheets must control imports and XSLT processor versions.

### 12.1. Baseline Rules

1. **Bundle reviewed XSLTs on the classpath**; never accept stylesheets from SOAP requests, query strings, or client-supplied URLs.
2. **Control the `TransformerFactory` provider** and enable secure processing; verify features actually take effect.
3. **Disable external DTD and stylesheet resolution** when mappings need no external lookups.
4. If legitimate `xsl:include/import` is needed, use a resolver/catalog with an allowlist of reviewed resources; forbid arbitrary URLs.
5. **Block XXE at the parser/SOAP message factory**, and bound payload sizes before transformation and validation; never assume XSLT neutralizes malicious XML.
6. Enforce CPU, time, output-size, and concurrency limits aligned with SLOs.
7. **Fail closed** if the provider lacks required security settings; run negative tests with DTDs, external entities, and `document()`.

### 12.2. JAXP Compiler Example with External Access Policy

The following is an **option when writing a custom transform service/interceptor** or validating processors outside `PayloadTransformingInterceptor`:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.Templates;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamSource;
import java.io.InputStream;

public final class SafeXsltCompiler {

    public static Templates compile(InputStream trustedXslt) throws Exception {
        TransformerFactory factory = TransformerFactory.newInstance();
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        return factory.newTemplates(new StreamSource(trustedXslt));
    }
}
```

In production, callers must close `InputStream` with `try-with-resources`, load approved XSLTs, choose an appropriate provider, and never swallow exceptions if security configuration fails.

**Common pitfall:** this JAXP snippet **does not automatically configure** the `TransformerFactory` used internally by Spring-WS's `PayloadTransformingInterceptor`. That class inherits Spring-XML's own transformer management; when mandatory security policies apply, inspect how providers/factories initialize in your active version, consider a controlled custom factory/transform adapter, and prove it with tests. Never add a `SafeXsltCompiler` bean and assume the built-in interceptor is hardened.

### 12.3. XSLT 1.0, 2.0, 3.0, and Processors

Stylesheet examples in this lesson use **XSLT 1.0** for compatibility with standard JAXP processors. Instructions like `xsl:for-each-group` or XPath 2.0/3.x functions are not guaranteed to work merely by changing `version="3.0"`. If choosing Saxon or another processor, pin its version, verify licensing/features, security settings, and interoperability on your production JVM.

## 13. Stateless Interceptors and Concurrency

`PayloadTransformingInterceptor` is a Spring bean typically shared concurrently by many SOAP requests. Avoid "enhancing" it with mutable fields holding invocation state:

```java
// ANTI-PATTERN: singleton field turned into current request state.
private String currentPartnerId;
private String currentOrderId;
```

Partner A's request can be overwritten by Partner B concurrently. For XSLT, JAXP's general rules are:

- Compiled `Templates` are thread-safe and reusable across threads.
- `Transformer` instances are stateful and should be **created per transformation**.
- Parameters, URI resolvers, or error listeners can hold request data; never share mutable instances arbitrarily.

The built-in interceptor manages stylesheets and transformers internally; when extending or wrapping it, preserve this rule and test concurrency. Never pass one partner's identity/secret as a shared XSLT parameter and forget to clear it; pass per-request metadata explicitly through context or commands.

### 13.1. Memory Costs

A SOAP message using SAAJ may already sit in memory as an XML tree. XSLT can allocate intermediate trees/buffers; JAXB unmarshalling and marshalling create object graphs as well:

| Stage | Potential Cost |
|---|---|
| SAAJ/message factory | XML nodes, attributes, namespaces, SOAP Header/Body |
| Request XSLT | Reading DOM/Source and generating v2 payload representation |
| JAXB | Generated DTOs and domain objects |
| Response XSLT | v2 payload to v1 payload, buffers/outputs |
| Schema validation/WS-Security | Extra XML passes, canonicalization/signing |

Do not assume XSLT streams merely because `Source` is a `StreamSource`. Processors often build an in-memory tree to evaluate XPath; Spring-WS/interceptor versions may also buffer messages to swap payloads.

For large payloads, measure heap/GC and p95/p99 latency under load; apply size/concurrency limits, pagination, batching, or a better-suited protocol when contracts permit.

## 14. Testing Stylesheets Independently Before Wiring into Spring-WS

Before booting the server, test both stylesheets as **pure XML transformation functions**. This isolates XPath/namespace bugs from mapping/endpoint issues.

### 14.1. JUnit 5 Example for the Request Stylesheet

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMResult;
import javax.xml.transform.stream.StreamSource;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

class LegacyOrderXsltTest {

    @Test
    void legacyPayloadBecomesCanonicalQName() throws Exception {
        String xml = """
            <l:PlaceOrderRequest xmlns:l="urn:example:orders:legacy:v1">
              <l:externalRef>EXT-1001</l:externalRef>
              <l:items>
                <l:item>
                  <l:sku>SKU-01</l:sku>
                  <l:qty>2</l:qty>
                </l:item>
              </l:items>
            </l:PlaceOrderRequest>
            """;

        TransformerFactory factory = TransformerFactory.newInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        try (var stylesheet = getClass().getResourceAsStream(
                "/xslt/orders/legacy-request-to-v2.xsl")) {

            assertNotNull(stylesheet);
            var transformer = factory.newTransformer(
                    new StreamSource(stylesheet));
            DOMResult result = new DOMResult();
            transformer.transform(
                    new StreamSource(new StringReader(xml)), result);

            Document output = (Document) result.getNode();
            Element root = output.getDocumentElement();

            assertEquals("SubmitOrderRequest", root.getLocalName());
            assertEquals("urn:example:orders:canonical:v2",
                    root.getNamespaceURI());
            assertEquals("EXT-1001",
                    root.getElementsByTagNameNS(
                            "urn:example:orders:canonical:v2",
                            "clientReference").item(0).getTextContent().trim());
        }
    }
}
```

This test uses Java text blocks (Java 15+); modern Spring Boot on Java 17+ supports them directly. **Security note:** the XML input here is a trusted fixture string. On untrusted XML, passing a `StreamSource` over a string without controlling the underlying parser **is not sufficient proof against XXE**. Test your parser/message factory and block external access across the entire ingress pipeline.

### 14.2. Negative Cases for XSLT

| Input | Expected Behavior |
|---|---|
| Valid v1 `PlaceOrderRequest` | Outputs v2 `SubmitOrderRequest` with exact namespace |
| Same v1 URI with different prefix | Equivalent output, independent of prefix |
| Right local name, wrong namespace | Does not emit valid output; fails per policy |
| `CancelOrderRequest` root passed to order stylesheet | `xsl:message terminate="yes"` or explicit failure |
| `qty=0` | Rejected by XSD/validation, never silently coerced to 1 |
| `sku` containing XML characters needing escaping | Output XML stays well-formed without injection |
| Empty `items` | Output rejected by v2 validation if `line` is required |
| XSLT attempts `document()` external URL | External resource blocked in security tests |
| Missing or syntactically invalid XSLT | Fails at startup/initialization rather than failing live traffic |

Unit-testing standalone transformations only proves part of correctness; add schema validation, SOAP message-level tests, and security tests.

## 15. Testing Spring-WS with `MockWebServiceClient`

`spring-ws-test`'s `MockWebServiceClient` sends XML payloads through the dispatcher/application context, testing **legacy mapping, interceptors, JAXB argument resolvers, and responses**.

Sample test structure:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

@SpringBootTest
class LegacyOrderEndpointIntegrationTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void legacyClientSeesLegacyResponse() throws Exception {
        String request = """
            <l:PlaceOrderRequest xmlns:l="urn:example:orders:legacy:v1">
              <l:externalRef>EXT-1001</l:externalRef>
              <l:items><l:item>
                <l:sku>SKU-01</l:sku><l:qty>2</l:qty>
              </l:item></l:items>
            </l:PlaceOrderRequest>
            """;

        String expected = """
            <l:PlaceOrderResponse xmlns:l="urn:example:orders:legacy:v1">
              <l:receiptNo>ORD-9001</l:receiptNo>
              <l:status>RECEIVED</l:status>
            </l:PlaceOrderResponse>
            """;

        MockWebServiceClient client =
                MockWebServiceClient.createClient(applicationContext);
        client.sendRequest(withPayload(new StringSource(request)))
                .andExpect(payload(new StringSource(expected)));
    }
}
```

This test assumes XSDs, generated classes, endpoints, mappers, a stubbed application service returning `ORD-9001`, and properly wired interceptor beans already exist. You cannot copy this snippet alone and run it without those fixtures/dependencies.

### 15.1. Also Verify Canonical v2 Is Untouched

A passing v1 test **is not enough**. Send a direct v2 `SubmitOrderRequest` and verify:

- The request maps to the canonical v2 endpoint.
- Legacy XSLT neither rejects its root nor alters its structure.
- The response returns v2 `SubmitOrderResponse` per v2 WSDL.
- Both consumer versions execute shared application logic without mixing schemas.

This confirms `PayloadRootSmartSoapEndpointInterceptor` or a dedicated endpoint mapping truly confines transformation to legacy traffic.

### 15.2. Testing Faults Separately

`PayloadTransformingInterceptor` does not transform Faults on its own. Test an `ORDER_NOT_FOUND` or duplicate scenario:

1. Send a valid v1 request.
2. Have the business service throw a business error.
3. Verify Fault code, reason, detail QName, and structure conform to the **v1 WSDL/Fault contract**.
4. Verify no raw Java exceptions, SQL queries, certificates, or secrets leak.

If v2 fault details appear, fix your exception resolver or compatibility adapter—**do not** edit `responseXslt` expecting `handleFault` to call it.

### 15.3. Real HTTP/Interoperability Testing

`MockWebServiceClient` does not prove transport, TLS, SOAPAction, or published WSDL URLs. An interoperability pass should cover:

- Java/.NET clients generated from **v1 WSDL** sending requests and reading v1 responses/Faults.
- V2 clients using v2 WSDL without passing through XSLT.
- SOAP 1.1/1.2 media types (`text/xml`/`application/soap+xml`) and binding-compliant SOAPActions/actions.
- WS-Security signed requests and responses with real test certificates/truststores.
- Fetching WSDL behind reverse proxies/API gateways and verifying public endpoint URIs.
- Negative tests for DTD/XXE, wrong namespaces, oversized payloads, and lossy mappings.

## 16. Common Real-World Errors

| Symptom | Cause | Fix |
|---|---|---|
| V1 requests never reach interceptor | Only v2 `@PayloadRoot` QName declared | Map v1 QName before transform |
| V2 requests fail with "unexpected legacy root" | Transformer registered globally | Scope by legacy QName/mapping |
| XSLT fails to read fields | XPath missing namespace prefixes | Use `l:PlaceOrderRequest/l:items/l:item` |
| Output has text yet wrong QName | Literal result elements lack v2 namespace | Declare `o:` with exact URI and validate XSD |
| Interceptor bean exists yet has no effect | Not attached to endpoint mapping/`WsConfigurer` | Verify interceptor chain in integration tests |
| V1 client receives v2 `SubmitOrderResponse` | Missing `responseXslt` or pipeline skipped | Check `handleResponse` and expected legacy payload |
| V1 client cannot parse SOAP Fault | Default `handleFault` does not transform | Use v1 fault resolver/compatibility mapping |
| Legacy validator fails after XSLT | Wrong validator order or scope | Align v1/v2 input/output and reverse response direction |
| Second smart interceptor skipped | Request QName changed before filter ran | Attach chain to original mapping or build explicit adapter |
| XSLT calls `document()` on internal URLs | External access not disabled | Harden provider/stylesheets and run SSRF tests |
| SOAP signature invalid after transform | Signed Body altered or signed at wrong stage | Verify inbound before transform; sign outbound after transform |
| SOAP Headers/action stay v1 | Interceptor transforms Body payload only | Add WS-Addressing/action mapping per WSDL/policy |
| Wrong timezone/decimal semantics | Uncontrolled text/number transforms | Use domain mappers and contract tests for precision/timezones |
| Interceptor slow on large batches | DOM/SAAJ + XSLT + JAXB allocate buffers/trees | Cap sizes, benchmark, paginate, or redesign |
| V2 XSD upgrade breaks v1 | Versioned stylesheets not updated | CI v1↔v2 tests, schema reviews, and migration plans |

## 17. When to Use an Interceptor vs. a Separate Endpoint/Gateway?

`PayloadTransformingInterceptor` is not the only option. Choose by how far contracts diverge:

| Situation | Typically Appropriate Approach |
|---|---|
| Both contracts share semantics, mostly renaming/regrouping XML | `PayloadTransformingInterceptor` + XSLT |
| Only one field needs `XMLGregorianCalendar` to `LocalDate` | JAXB adapter or Java mapper |
| Legacy and canonical SOAP differ in operation semantics, auth, or fault policy | Dedicated compatibility endpoint/facade |
| V1 uses SOAP 1.1, v2 uses SOAP 1.2, differing SOAP Headers/WSDL bindings | Protocol adapter or message-level gateway |
| Mapping needs DB lookups, pricing rules, transactions, or authorization | Application service/mapper, never XSLT |
| Huge payloads requiring streaming or per-record processing | Evaluate SAX/StAX, batching/pagination, or revised contract |
| Many clients with independent versions and long lifecycles | Separate adapters/gateways and versioned contract artifacts |

The interceptor's advantage is being **transparent to the business endpoint** once mappings are configured cleanly. Its downside is that having one QName for method routing and a different QName post-transform can confuse maintainers. Maintain clear architecture docs, tests, and ownership so nobody accidentally rewrites `@PayloadRoot` from v1 to v2.

## 18. Project Adoption Workflow

```mermaid
flowchart TD
    A["Two SOAP contracts v1/v2 exist"] --> B["Compare XSD/WSDL and semantics"]
    B --> C{"Does mapping preserve meaning?"}
    C -->|No| D["Negotiate contract or build facade with business logic"]
    C -->|Yes| E["Write request/response stylesheets"]
    E --> F["Create interceptor: requestXslt + responseXslt"]
    F --> G["Map v1 QName; scope interceptor to legacy"]
    G --> H["Design bidirectional validation/security"]
    H --> I["JAXB endpoint + application service"]
    I --> J["Unit XSLT + XSD + MockWebServiceClient"]
    J --> K["Interop WSDL, Faults, WS-Security, concurrency"]
    K --> L["Versioning, CI, monitoring, and deprecation policy"]
```

Steps to follow in order:

1. **Define compatibility scope:** which clients use v1, which use v2, and v1 end-of-support timeline.
2. **Lock down XSD/WSDL contracts:** operation QNames, request/response/faults, SOAPAction, security policies, and schema versions.
3. **Create a mapping table:** cover cardinality, nil/optional fields, enums, decimals, timezones, and required v2 fields absent from v1.
4. **Write namespace-explicit XSLT 1.0 stylesheets:** test roots, values, item counts, and unsupported inputs.
5. **Declare `PayloadTransformingInterceptor`:** configure `requestXslt` and `responseXslt` in the proper directions.
6. **Keep original v1 QName mapping:** scope the interceptor to legacy operations only; avoid affecting v2.
7. **Order validation and security:** validate ingress and egress XSDs; verify signatures before transform, sign after transform.
8. **Maintain v1 Faults:** test separately because the built-in transformer does not handle `handleFault`.
9. **Run three-tier tests:** stylesheet unit tests, Spring-WS dispatcher tests, and cross-stack clients over real HTTP.
10. **Monitor and evolve:** track transform failures, invalid schemas, fault categories, and performance; review mappings on every XSD change.

### Pre-Integration Checklist for Legacy Partners

- [ ] V1 and v2 XSD/WSDLs are stored, published, and versioned independently.
- [ ] Endpoint maps the **original v1 request QName**, not relying on transformation to be selected.
- [ ] `requestXslt` transforms v1 → v2 and `responseXslt` transforms v2 → v1.
- [ ] Interceptor runs only on legacy operations without disrupting canonical endpoints.
- [ ] Pre/post-XSLT request/response XML remains valid against respective schemas.
- [ ] V1 Fault details are handled separately without relying on transformer `handleFault`.
- [ ] XML parsers and XSLT processors restrict external entities/resources.
- [ ] WS-Security signatures/timestamps and TLS/mTLS verify in the right order.
- [ ] No business logic, authorization, or secrets are placed in stylesheets.
- [ ] Concurrency, heap/latency, retries, and idempotency are tested with representative payloads.
- [ ] Golden XMLs, v1/v2 clients, WSDLs/public endpoints, and SOAPActions are verified.

## 19. Practice Exercises

### Exercise 1 — Request and Response XSLT

Using the schemas and stylesheets from sections 4–6:

1. Build an XML request with three `item` elements, transform it, and verify three `line` elements appear.
2. Change the legacy prefix to `x` while preserving the namespace URI; compare output QNames and values.
3. Include a SKU containing special XML characters requiring escaping; ensure output remains well-formed.
4. Create a canonical response and transform it into a legacy response with matching `receiptNo`/`status`.
5. Pass a `CancelOrderRequest` root; the transform must fail rather than returning empty XML as success.

### Exercise 2 — Endpoint Selection Before Transformation

Create two endpoints:

- A v1 method with `@PayloadRoot(namespace = LEGACY_NS, localPart = "PlaceOrderRequest")` taking post-transform v2 JAXB `SubmitOrderRequest`.
- A v2 method with `@PayloadRoot(namespace = CANONICAL_NS, localPart = "SubmitOrderRequest")` handling v2 directly.

Register a conditional interceptor for v1. Use `MockWebServiceClient` to verify each QName selects the right method. Try declaring only the v2 method and sending v1 to explain why the transformer never gets a chance to run.

### Exercise 3 — Validation and Interceptor Ordering

Sketch both flows:

```text
request: v1 schema -> XSLT -> v2 schema -> endpoint
response: endpoint -> v2 schema -> XSLT -> v1 schema
```

Design matching interceptor/validation configuration and prove it with tests. Try registering both validators globally or misplacing the smart QName filter and document the failures. Then add WS-Security verify/sign into the diagram so Body transformation never invalidates signatures.

### Exercise 4 — SOAP Faults and Security

Have the application service throw `DuplicateOrderException`. Define how v1 clients receive `ORDER_ALREADY_EXISTS` inside a typed v1 fault detail. Verify:

1. Default response XSLT does not run in `handleFault`.
2. An exception resolver creates a Fault conforming to v1 WSDL.
3. Errors expose no Java class names, tokens, or stack traces.
4. Requests with invalid signatures are rejected before side effects.
5. XML payloads/XSLTs attempting to fetch external URLs are blocked in security tests.

### Exercise 5 — Architectural Decision

A partner requests upgrading from v1 to v3, adding `currency`, `requestedDeliveryAt`, tax codes, and multi-step statuses. Build a table covering:

- Which fields convert cleanly via XSLT without losing semantics?
- Which fields need approved business defaults?
- Which fields cannot be derived from v1 and must be rejected/negotiated?
- Should you keep adding stylesheets or build a dedicated facade?
- How will you version contracts, run contract tests, and plan v1 deprecation?

### Exercise 6 — Load and Compatibility

Run tests with 100, 1,000, and 10,000 order lines, with and without XSD validation and Body WS-Security signing. Measure CPU, heap, GC, and p95 latency under concurrent SOAP requests. Base your conclusions on metrics—payload caps, timeouts, pagination/batching, or redesign—rather than assuming XSLT always streams.

## 20. Summary

**`PayloadTransformingInterceptor` acts as an XSLT XML payload bridge at the Spring-WS endpoint boundary.** `requestXslt` transforms requests before invoking the method; `responseXslt` transforms normal responses afterward. This mechanism is especially useful for maintaining a v1 SOAP contract alongside v2 without duplicating business logic.

To implement it properly, always remember **endpoint mapping occurs before interceptors**, so legacy QName mapping is mandatory; scope the transformer narrowly; validate schemas before and after transformation; protect XML/WS-Security and sign/verify ordering; and **handle SOAP Faults separately** because the transformer does not convert Faults by default.

Keep **XSD/WSDL as the contract source**, **JAXB/mappers** translating payloads to Java, **application services** owning business logic/authorization/idempotency, and **interceptors and SOAP clients** handling protocol compatibility. A reliable enterprise integration is verified with XML fixtures, the Spring-WS dispatcher, independent clients, negative security tests, and representative load—not merely by seeing a stylesheet run without throwing an exception.

### Official API References

- [Spring-WS — PayloadTransformingInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.1/api/org/springframework/ws/server/endpoint/interceptor/PayloadTransformingInterceptor.html): `requestXslt`, `responseXslt`, and request/response/fault hooks.
- [Spring-WS — EndpointInterceptor API](https://docs.spring.io/spring-ws/docs/4.0.9/api/org/springframework/ws/server/EndpointInterceptor.html): endpoint mapping timing, lifecycle, and interceptor order.
- [Spring-WS — PayloadRootSmartSoapEndpointInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/interceptor/PayloadRootSmartSoapEndpointInterceptor.html): scoping interceptors by payload QName.
