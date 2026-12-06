# Configuring the Default URI and Selecting Per-Call Destinations

In **contract-first** SOAP integration applications, a Java client often works against a stable XSD/WSDL contract while needing to call multiple environments: development, testing, production, disaster-recovery sites, or different partners. With **Spring Web Services (Spring-WS)**, `WebServiceTemplate` supports two ways to choose a destination: configuring a **default URI** for most calls and passing a **specific URI** on individual calls. Choosing the right mechanism keeps code simple and testable, though you need to understand its impact on security, routing, timeouts, and SOAP compatibility.

This lesson belongs to the **Spring-WS Client** chapter in the `SPRING_WEB_SERVICES` module. It moves from the role of `defaultUri` and `marshalSendAndReceive` overloads to building a JAXB-based client, designing an allowlisted endpoint catalog, avoiding shared-bean state mutation, coordinating `SOAPAction`/WS-Addressing, handling SOAP Faults, testing real URIs, and operating behind reverse proxies, TLS, certificates, and WS-Security.

> **Remember:** The URI on `WebServiceTemplate` is **the address where SOAP messages are sent**, typically via HTTP POST. It is **not** the URL to GET the WSDL document, not the payload QName, and it does not determine the operation by itself.

## 1. What must a SOAP client decide before sending?

When a client sends a `GetOrderRequest`, at least four independent decisions are required:

1. **Where to send?** Target URI, e.g., `https://orders.partner.example/ws`.
2. **What to send?** A SOAP Body whose input element has the right QName and XSD structure, e.g., `{https://example.com/orders/v1}GetOrderRequest`.
3. **Which operation to call?** SOAP 1.1 SOAPAction, SOAP 1.2 action, or `wsa:Action` if specified by the profile/WSDL; never guess these values from the URI.
4. **How to send safely?** Transport/message sender, TLS, certificates, authentication, WS-Security, timeouts, and retry policy.

```mermaid
flowchart TD
    A["Application service needs to call SOAP"] --> B["Create JAXB request from XSD"]
    A --> C{"Destination choice"}
    C -->|"No URI specified"| D["WebServiceTemplate.defaultUri"]
    C -->|"Explicit URI"| E["URI for the current call"]
    D --> F["WebServiceMessageSender / HTTPS"]
    E --> F
    B --> G["SOAP Body / SOAPAction / Header"]
    G --> F
    F --> H["Partner SOAP endpoint"]
    H --> I{"Response"}
    I -->|"Normal SOAP Body"| J["JAXB unmarshal response"]
    I -->|"SOAP Fault"| K["Fault handling / business error code"]
    I -->|"Transport error"| L["Timeout/TLS/HTTP exception"]
```

**Choosing an endpoint does not choose the contract.** Two URIs may expose the same operation and namespace; however, two endpoints with different WSDL versions, SOAPActions, or WS-Security requirements cannot be swapped just by changing a URL.

## 2. Distinguishing SOAP endpoint URI, WSDL URL, and XSD URL

Suppose a partner publishes:

| Resource | Illustrative URI | Usage |
| --- | --- | --- |
| **SOAP endpoint** | `https://api.partner.example/orders/ws` | Client sends SOAP Envelopes via POST |
| **WSDL document** | `https://api.partner.example/orders/ws/orders.wsdl` | GET to read operation contracts, bindings, and `soap:address` |
| **XSD document** | `https://api.partner.example/orders/ws/orders.xsd` | Schema for code generation, XML validation, and resolving imports |
| **SOAPAction** | `urn:partner:orders:v1:GetOrder` | Operation action value, **not** a URL to POST to |
| **Payload QName** | `{https://example.com/orders/v1}GetOrderRequest` | XML element name inside the SOAP Body |

In WSDL 1.1, the service call address can appear in `soap:address`:

```xml
<wsdl:service name="OrdersService"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:tns="https://example.com/ws/orders/v1">
    <wsdl:port name="OrdersPort" binding="tns:OrdersSoapBinding">
        <soap:address
            location="https://api.partner.example/orders/ws"/>
    </wsdl:port>
</wsdl:service>
```

This is only an **illustrative WSDL fragment**; bindings and other sections must be declared in a complete WSDL. In client configuration, `defaultUri` is typically set to the **actually reachable `soap:address/@location`**, not the URL used to download `orders.wsdl`.

### Should the URI in the WSDL always be used verbatim?

No. A staging WSDL may advertise an internal hostname or generic endpoint while the client must call through a public gateway. Some systems allow overriding the endpoint URI via deployment configuration. When overriding, verify that:

- The new host and path actually accept the same SOAP operation.
- The XSD, namespace, SOAP binding, and action match the version.
- HTTPS, mTLS, and WS-Security policies meet the partner's requirements.
- It does not accidentally point to another tenant's or partner's endpoint.

**`WebServiceTemplate` does not fetch the WSDL, pick `soap:address`, or generate a JAXB model per send.** It is a SOAP message template; client code and configuration must already know the contract and appropriate target.

## 3. What is `WebServiceTemplate#setDefaultUri`?

`WebServiceTemplate` belongs to `org.springframework.ws.client.core` and is a core component of Spring-WS clients. When a default URI is configured, send operations that **do not pass an explicit URI** use the configured default destination.

```java
import org.springframework.ws.client.core.WebServiceTemplate;

WebServiceTemplate template = new WebServiceTemplate();
template.setDefaultUri("https://api.partner.example/orders/ws");

// Once marshaller/unmarshaller are properly configured:
// Object response = template.marshalSendAndReceive(jaxbRequest);
```

This snippet only illustrates URI selection; to actually call `marshalSendAndReceive`, you must configure the marshaller/unmarshaller and prepare a JAXB request whose root mapping matches the contract.

Call forms to distinguish:

| API used | URI used | Notes |
| --- | --- | --- |
| `marshalSendAndReceive(request)` | Default URI or equivalent destination provider | A usable destination must be configured |
| `marshalSendAndReceive(request, callback)` | Default URI | Callback is often used to add SOAPAction/Headers |
| `marshalSendAndReceive(uri, request)` | **URI passed to this call** | Does not change the default configuration |
| `marshalSendAndReceive(uri, request, callback)` | **URI for this call** | Combines destination override and SOAP metadata |

Overloads that send `Source` or use `WebServiceMessageCallback` follow the same principle of separating the **default destination** from a **per-operation destination** where the specific API supports it. Check the method signatures for your Spring-WS version if your project uses other overload groups.

### Precedence order

With the overloads in the table above, if an explicit URI is passed, **that call does not use `defaultUri` to choose its destination**. Other calls without a URI continue using the default. The override **does not mutate the shared configuration value**.

```text
Client template:
  defaultUri = https://orders-primary.example/ws

Call A: marshalSendAndReceive(request)
        -> https://orders-primary.example/ws

Call B: marshalSendAndReceive(
            "https://orders-secondary.example/ws", request)
        -> https://orders-secondary.example/ws

Call C: marshalSendAndReceive(request)
        -> https://orders-primary.example/ws
```

If the template has no default URI and a call supplies no destination through an equivalent mechanism, the client has nowhere to send. Avoid relying on a specific exception type to catch that at runtime; validate input configuration at application startup.

## 4. Sample XSD contract for a SOAP client

Suppose a partner publishes an order-lookup service in namespace `https://example.com/orders/v1`. Abbreviated XSD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

The request SOAP Body must contain QName `{https://example.com/orders/v1}GetOrderRequest`. A complete SOAP 1.1 message:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

From the XSD, XJC can generate the Java model in package `com.acme.orders.soap.v1`. The following examples **assume** `GetOrderRequest` and `GetOrderResponse` exist with their getters/setters and root mappings as commonly produced when an XSD defines global elements with anonymous complex types.

If XJC generates a named complex type **without `@XmlRootElement`**, the request may need wrapping in `JAXBElement<T>` via `ObjectFactory`. That depends on the JAXB binding, **not on the target URI**.

## 5. Configuring `Jaxb2Marshaller` and the default URI in Spring

A Spring Boot/Spring-WS configuration can expose the marshaller and template as singleton beans:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersClientConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.acme.orders.soap.v1");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersMarshaller,
            @Value("${integration.orders.default-uri}") String defaultUri) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setDefaultUri(defaultUri);
        return template;
    }
}
```

External configuration example:

```yaml
integration:
  orders:
    default-uri: https://orders-test.partner.example/ws
```

In production, `integration.orders.default-uri` can come from environment variables, secret/config management, or deployment profiles per project conventions. **Do not hardcode production hostnames in business logic**, and do not reuse a single property for both the SOAP destination and the WSDL download URL.

For this configuration to actually work:

1. The Spring application must load the `OrdersClientConfiguration` bean.
2. The JAXB package must exist and contain the metadata needed for `JAXBContext`.
3. The JAXB API/runtime must match the Spring version in use: `jakarta.xml.bind` on modern branches, `javax.xml.bind` on legacy branches.
4. The configured URI must be an allowed destination with a supporting transport/message sender.
5. The client must invoke the **configured `ordersWebServiceTemplate` bean**, rather than creating another `new WebServiceTemplate()` that misses the configuration.

`setDefaultUri` only selects the address. It does not configure timeouts, TLS certificates, HTTP authentication, SOAPAction, WS-Security, or schema validation; those must be configured separately.

## 6. Using the default URI with `marshalSendAndReceive`

Example Spring service sending a SOAP request with the configured template:

```java
import java.math.BigInteger;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersClient {
    private static final String GET_ORDER_ACTION =
            "urn:example:orders:v1:GetOrder";

    private final WebServiceTemplate template;

    public OrdersClient(WebServiceTemplate template) {
        this.template = template;
    }

    public GetOrderResponse getOrder(long orderId) {
        if (orderId <= 0) {
            throw new IllegalArgumentException("orderId must be positive");
        }

        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(BigInteger.valueOf(orderId));

        Object result = template.marshalSendAndReceive(
                request,
                new SoapActionCallback(GET_ORDER_ACTION));

        return (GetOrderResponse) result;
    }
}
```

This code assumes `orderId` is generated by XJC as `BigInteger` (a common mapping for `xs:positiveInteger`) and that the response root unmarshals directly to `GetOrderResponse`. If the binding differs, use the actual generated type or unwrap `JAXBElement` properly; never cast blindly in real applications.

**The call above omits a URI**, so it uses the template's default destination. `SoapActionCallback` sets the action per the SOAP 1.1 contract; it **does not change the URI**. The `GetOrderRequest` element and SOAPAction value must match the endpoint's WSDL/XSD.

When the client needs to send SOAP 1.2 or WS-Addressing, setting the action depends on the binding/profile and message factory; you cannot simply switch the URI on the same host and assume a SOAP 1.1 callback covers every mechanism.

## 7. Selecting an explicit destination for a single call

If only certain calls must route to another endpoint sharing **the same contract**, use the URI overload:

```java
public GetOrderResponse getOrderAt(
        String endpointUri, long orderId) {

    GetOrderRequest request = new GetOrderRequest();
    request.setOrderId(BigInteger.valueOf(orderId));

    Object result = template.marshalSendAndReceive(
            endpointUri,
            request,
            new SoapActionCallback("urn:example:orders:v1:GetOrder"));

    return (GetOrderResponse) result;
}
```

This snippet illustrates the **API overload**, not permission to accept `endpointUri` directly from users or a SOAP Header. In production code, the URI must come from an **approved destination list** or trusted configuration. The method must also validate `orderId > 0` as in the previous example and handle errors/casts matching the binding.

### Why not mutate `defaultUri` before each send?

Anti-pattern:

```java
// DO NOT do this when WebServiceTemplate is a shared bean.
template.setDefaultUri(uriForRequestA);
template.marshalSendAndReceive(requestA);

// Another thread can overwrite defaultUri between these two lines.
template.setDefaultUri(uriForRequestB);
template.marshalSendAndReceive(requestB);
```

When `WebServiceTemplate` is shared, mutating its configuration while processing concurrent requests can send call A to target B. This is a **shared-state race condition**, especially dangerous in systems with multiple tenants, data regions, or partners.

**Solution:** configure the default **once** at initialization and use the `marshalSendAndReceive(uri, ...)` overload to pick destinations **per call**, or create separate immutably configured templates/clients for each fixed endpoint.

## 8. `WebServiceGatewaySupport` is a utility base class, not an HTTP route

Spring-WS provides `WebServiceGatewaySupport` for implementing a client gateway wrapping `WebServiceTemplate`. It groups marshaller/unmarshaller configuration, the template, and business-facing methods.

Example:

```java
import org.springframework.ws.client.core.support.WebServiceGatewaySupport;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public class OrdersGateway extends WebServiceGatewaySupport {

    public Object getOrder(GetOrderRequest request) {
        return getWebServiceTemplate().marshalSendAndReceive(
                request,
                new SoapActionCallback("urn:example:orders:v1:GetOrder"));
    }

    public Object getOrderAt(
            String destination, GetOrderRequest request) {
        return getWebServiceTemplate().marshalSendAndReceive(
                destination,
                request,
                new SoapActionCallback("urn:example:orders:v1:GetOrder"));
    }
}
```

Common gateway configuration pattern:

```java
@Bean
public OrdersGateway ordersGateway(Jaxb2Marshaller marshaller) {
    OrdersGateway gateway = new OrdersGateway();
    gateway.setDefaultUri("https://orders-test.partner.example/ws");
    gateway.setMarshaller(marshaller);
    gateway.setUnmarshaller(marshaller);
    return gateway;
}
```

This `@Bean` method belongs in an appropriate `@Configuration` class. Choose **one consistent client organization style**—either gateway inheritance or direct template injection—to avoid accidentally spawning multiple templates with differing security configurations. `WebServiceGatewaySupport` **is not a server endpoint** and does not expose a URI for external systems to call.

## 9. Designing an allowlisted destination catalog instead of accepting arbitrary URLs

A common business requirement is: "If the primary site is down, send to the disaster-recovery site," or "Tenants in the EU region must call the EU endpoint." Never let a UI or API accept an arbitrary URL string and pass it directly into `marshalSendAndReceive(uri, ...)`, as that introduces **Server-Side Request Forgery (SSRF)** risks.

Instead, let the application select from a managed set of destinations:

```java
import java.net.URI;
import java.util.Map;
import java.util.Objects;

public final class OrdersDestinationRegistry {
    public enum Site { PRIMARY, DISASTER_RECOVERY }

    private final Map<Site, URI> endpoints = Map.of(
            Site.PRIMARY,
            URI.create("https://orders-primary.partner.example/ws"),
            Site.DISASTER_RECOVERY,
            URI.create("https://orders-dr.partner.example/ws")
    );

    public String resolve(Site site) {
        URI uri = Objects.requireNonNull(
                endpoints.get(site), "Unsupported SOAP destination");

        if (!uri.isAbsolute()
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getUserInfo() != null
                || uri.getFragment() != null) {
            throw new IllegalStateException("Invalid configured SOAP URI");
        }
        return uri.toASCIIString();
    }
}
```

This code illustrates a **static, application-managed** registry. In production, the catalog usually comes from deployment configuration and must be **validated on load**; checking the scheme in code is **insufficient** if arbitrary hostnames can be supplied. You must also restrict host/port/path, DNS/egress policies, redirects, and security policies accordingly.

When invoking:

```java
String destination = registry.resolve(
        OrdersDestinationRegistry.Site.PRIMARY);

Object response = template.marshalSendAndReceive(
        destination,
        request,
        new SoapActionCallback("urn:example:orders:v1:GetOrder"));
```

**Trust boundary:** external input should only pick an approved **business destination key**, never provide a raw URI. If a caller can choose a region or tenant, enforce **principal–tenant–operation–region** authorization before resolving. Sharing the same SOAP contract does not mean every caller is authorized to send data to another region.

## 10. Selecting across environments, regions, and tenants

These three routing scenarios are not identical:

| Scenario | Where should the decision come from? | What to verify |
| --- | --- | --- |
| **dev/test/prod** | Deployment configuration, profiles/secret management | Prevent production from accidentally calling test, or vice versa |
| **Region/site** | Authoritative registry, monitored operational routing | Data residency, certificates, and contract version at the site |
| **Tenant/partner** | Server-side tenant registry and verified entitlements | Never trust `X-Tenant-ID`/SOAP Headers as raw URL directives |
| **Disaster recovery (DR)** | Approved failover policy | Idempotency and transaction state after timeouts |
| **Migration from v1 to v2** | Controlled versioning | XSD namespaces, SOAPAction, WSDL, and JAXB models may change |

### Multi-tenant scenario

Suppose an integration account has access to tenants A and B, where tenant A must call a Vietnam endpoint and tenant B must call an EU endpoint. One design approach:

1. Authenticate the principal and retrieve authorized tenants.
2. Read the target tenant in business context and check authorization.
3. Look up tenant → SOAP destination in a **trusted registry**; never take a URL straight from the request.
4. Verify the operation is supported in that region under the same contract/policy.
5. Call `marshalSendAndReceive(uri, request, callback)`.
6. Log internal destination/region codes and correlation IDs; **never log tokens** or sensitive payloads.

Even a simple destination-selection bug can cause **cross-tenant data leaks** even when the SOAP Body is completely valid per the XSD. Destination selection must therefore be part of **security and data-residency policy**, not just a convenience helper.

## 11. Default URI is not SOAPAction, QName, or WS-Addressing `To`

Four independent values can appear in a single SOAP call:

```text
Destination URI: https://orders-primary.partner.example/ws
SOAP 1.1 Action: urn:example:orders:v1:GetOrder
Request QName : {https://example.com/orders/v1}GetOrderRequest
WS-A wsa:To   : WS-Addressing routing URI if required by profile
```

Key properties to remember:

- `defaultUri` or the overload URI determines the **transport destination**.
- `@SoapAction` on the server routes by the action in the SOAP 1.1 binding; `SoapActionCallback` on the client sets that value.
- `@PayloadRoot` on the server routes by the QName of the request inside the SOAP Body.
- `wsa:To` and `wsa:Action` are **WS-Addressing SOAP Headers**, separate from HTTP SOAPAction. When switching endpoints, if the profile requires WS-Addressing, `wsa:To` may need to be updated separately.
- HTTP `Host`, SNI, and the TLS certificate identify/verify the transport connection; they do not replace the business QName.

**Changing the URI does not automatically update WS-Addressing SOAP Headers, SOAPAction, or JAXB namespaces.** When those values must align with a partner's policy, the client must configure each piece consistently.

### Why shouldn't you “infer SOAPAction from the URL”?

One SOAP endpoint URL can serve multiple operations such as `GetOrder`, `CancelOrder`, and `UpdateOrder`. They go to the same URL yet have different request QNames and SOAPActions. Choosing a route URI does not determine the operation.

Conversely, the same `GetOrder` operation may be hosted on two independent hosts. If they implement **the same contract**, SOAPAction and payload QName stay unchanged even though the transport URI changes.

## 12. HTTPS, certificates, and message senders tied to destination selection

`WebServiceTemplate` uses a `WebServiceMessageSender` to send SOAP messages over supported transports. With HTTPS, destination choice affects:

- **TLS hostname verification:** the server certificate must match the actual connected hostname.
- **Truststore:** the destination's certificate chain must be trusted per policy.
- **mTLS:** if client certificates are required, credentials used per destination must be controlled; never share the same private key across partners unless policy permits.
- **HTTP authentication:** Basic auth, bearer tokens, proxy credentials, or similar mechanisms must be scoped to the right destination.
- **WS-Security:** XML Signatures, encryption, tokens, and SOAP Header truststores can differ per partner.
- **Proxy/firewall/egress:** an endpoint reachable from a developer laptop may be blocked inside a container or production network.

A **shared** template shares transport/security configuration. If destinations require **different certificates or credentials**, do not just pass different URIs into one template while ignoring the security context. You may need **separate templates/gateways configured per partner or policy**, or a properly designed and tested message sender/credential selector.

Never work around hostname mismatches by "disabling certificate validation" or "trusting all HTTPS". That prevents the client from proving it is talking to the right server.

### Proxies, forwarded headers, and public URLs

A WSDL downloaded from `https://partner.example/ws/orders.wsdl` sometimes advertises an internal `soap:address` like `http://orders-internal:8080/ws` if a reverse proxy is misconfigured. Clients must use the **public URL confirmed by the partner**, never attempting to call internal hostnames or disable TLS just because the WSDL says HTTP.

Report WSDL publication issues to the partner, verify against the contract, and configure the URI in deployment settings. Never assume an arbitrary address outside the WSDL can substitute for the official endpoint.

## 13. Timeouts are not SOAP Faults; retries require idempotency

A `marshalSendAndReceive` call can fail at several points:

```mermaid
flowchart TD
    A["WebServiceTemplate sends request"] --> B{"Connection opened?"}
    B -->|"No"| C["DNS / TCP / TLS / connect timeout"]
    B -->|"Yes"| D["Send SOAP request"]
    D --> E{"Response received?"}
    E -->|"No / timeout"| F["Server outcome may be uncertain"]
    E -->|"SOAP Fault"| G["Analyze fault code/detail"]
    E -->|"Normal SOAP Body"| H["JAXB unmarshal response"]
    F --> I{"Is operation safely repeatable?"}
    I -->|"Yes / policy permits"| J["Retry with backoff and limits"]
    I -->|"Uncertain"| K["Check status or idempotency key"]
```

| Error | Where it occurs | How to handle |
| --- | --- | --- |
| Connect timeout | Before TCP/SSL connection completes | Check DNS/network; retry per policy if safe |
| Read timeout | After sending / while awaiting response | Uncertain whether server executed the operation |
| TLS handshake failure | Trust/cert/protocol | Fix certificate/trust configuration; do not retry blindly |
| HTTP 401/403 | Gateway/transport authentication | Verify credentials/permissions |
| SOAP Fault `Sender/Client` | SOAP message was rejected or invalid | Usually requires fixing the request/policy |
| SOAP Fault `Receiver/Server` | Receiver-side failure | Distinguish transient errors from configuration errors before retrying |
| JAXB marshal failure | Client could not produce valid XML | Fix model/binding; never switch URIs to mask it |
| JAXB unmarshal failure | Client could not read response | Check WSDL/XSD/client version; do not assume a network error |

**Do not automatically fail over to a DR site on every timeout.** For state-changing operations (placing an order, payment, cancellation), the primary site may have processed the request before the connection dropped. Resending to another site without idempotency/distributed coordination can cause duplicate transactions or conflicting state.

Connect/read timeouts are configured on the **message sender/HTTP client** compatible with your Spring-WS version, not via `setDefaultUri`. Setter names and parameter types (milliseconds, `Duration`, dedicated HTTP client objects) vary by sender and version; check the API of the implementation you use.

## 14. Missing or invalid default URIs

Four common configuration errors:

**1. URI completely missing.** The client calls an overload without a URI while no default destination is set. Catch this at startup via configuration validation; do not wait for the first production request to fail.

**2. URI points to the WSDL URL by mistake.** For example, `.../orders.wsdl` may return WSDL XML on GET, but POSTing SOAP there does not mean the dispatcher will handle it.

**3. URI uses a scheme unsupported by the sender.** A template using an HTTP sender cannot arbitrarily send to `jms:`, `file:`, or other schemes without a corresponding transport sender/adapter. For HTTP, use an absolute `https://...` URI.

**4. Syntactically valid URI pointing to the wrong target.** A host/proxy may return HTTP 200 with an HTML login page, HTTP 404/405, or a SOAP Fault from a different service. Distinguish **response parsing** from **misrouting**.

### What to verify at startup?

- Every active route has a non-empty destination.
- Scheme, host, port, and path conform to allowlists/policies.
- No user-info or fragments; avoid secrets in query strings.
- Templates for different partners have their corresponding credentials/certificates.
- Production URIs do not mix in dev/test hostnames.
- On multi-version routes, WSDL/XSD and JAXB models match the chosen target.

**Do not extract a URI from a SOAP Header like `ReplyTo` and fire a new outbound request to it without strict controls**; using unvalidated header values for outbound requests can lead to SSRF. Asynchronous callbacks require dedicated destination and egress policies.

## 15. How to test the default URI and URI overrides

Tests must prove that **the actual transport destination is selected**, not merely that a business method returns expected data. With Spring-WS Test, `MockWebServiceServer` attaches to `WebServiceTemplate` to verify outgoing requests and return mock payloads.

Illustrative concept example (matchers/APIs may need adjustment for your Spring-WS Test version):

```java
import static org.springframework.ws.test.client.RequestMatchers.connectionTo;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.springframework.xml.transform.StringSource;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;

// template already configured with JAXB and defaultUri
MockWebServiceServer server =
        MockWebServiceServer.createServer(template);

String requestXml = """
    <ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
        <ord:orderId>42</ord:orderId>
    </ord:GetOrderRequest>
    """;
String responseXml = """
    <ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
        <ord:orderId>42</ord:orderId>
        <ord:status>PAID</ord:status>
    </ord:GetOrderResponse>
    """;

server.expect(connectionTo("https://orders-test.partner.example/ws"))
      .andExpect(payload(new StringSource(requestXml)))
      .andRespond(withPayload(new StringSource(responseXml)));

// Call without URI: uses defaultUri.
template.marshalSendAndReceive(validJaxbRequest);

server.verify();
```

`validJaxbRequest` is a JAXB object prepared from the XSD, not defined in this fragment. This is a **test pattern**, not standalone runnable code. Check `connectionTo` matchers and overloads in your Spring-WS Test version, as well as the root QName of your generated JAXB class.

For the explicit URI overload, expect the new destination:

```java
server.expect(connectionTo("https://orders-dr.partner.example/ws"))
      .andExpect(payload(new StringSource(requestXml)))
      .andRespond(withPayload(new StringSource(responseXml)));

template.marshalSendAndReceive(
        "https://orders-dr.partner.example/ws",
        anotherValidJaxbRequest);

server.verify();
```

Run this as an **independent test case** or create a fresh mock server / configure expectations in order if within the same test; do not reuse an already verified server from the previous example without managing expectations. Another important test is verifying that **after an override call**, the next call without a URI still goes to the default destination.

### Mock clients are not enough to prove TLS and proxies

`MockWebServiceServer` verifies request URI/payload/action at the client template level, but does not run a real TLS handshake or production DNS/proxies. Therefore, add **HTTP integration tests** against a controlled staging or mock HTTP server to verify:

- Actual wire request URL, POST method, and HTTP headers.
- HTTP authentication and credential scoping.
- TLS/mTLS certificates, hostname verification, and truststores.
- SOAPAction and WS-Addressing `To` if applicable.
- SOAP Fault responses, HTTP statuses, and unmarshalling.
- Timeouts, redirects, and idempotent failover.

Ensure automated tests never accidentally send state-changing commands to production endpoints; use isolated test environments and controlled test data.

## 16. Destination-selection testing matrix

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| U01 | Valid `defaultUri`, call without URI | Request goes to exact default URI |
| U02 | `defaultUri` set, call overload with another URI | Request goes only to explicit URI |
| U03 | After U02, call again without URI | Reverts cleanly to default URI, no mutation |
| U04 | Two concurrent requests to two different URIs | No cross-routing from shared `setDefaultUri` |
| U05 | No default destination, overload without URI called | Fails cleanly at config/send stage, no arbitrary target |
| U06 | Default URI is a `.wsdl` URL | Test catches invalid SOAP POST address |
| U07 | Malformed URI or missing scheme/host | Rejected prior to sending per validation policy |
| U08 | URI uses scheme unsupported by sender | Never attempts wrong transport |
| U09 | Registry has no destination for route | Fails closed, never falls back to another tenant |
| U10 | Raw URL from client passed without allowlist | Security test detects and blocks it |
| U11 | Same contract on primary and DR endpoints | Same JAXB QName, SOAPAction, WSDL binding understood |
| U12 | DR site runs older schema | Contract test rejects before enabling failover |
| U13 | Correct URI but wrong operation SOAPAction | Server rejects or refuses to process as valid |
| U14 | URI overridden but WS-Addressing `wsa:To` points to old site | Test catches mismatch when profile requires consistency |
| U15 | HTTPS hostname mismatches certificate | TLS validation fails securely |
| U16 | Switching to another partner requiring different client cert | Client uses correct credential config per destination |
| U17 | HTTP 401 from gateway | Classified as transport/auth, not SOAP Fault |
| U18 | SOAP Fault `Sender/Client` at override URI | Client extracts fault code/detail properly |
| U19 | SOAP Fault `Receiver/Server` due to upstream unavailable | Retries per policy, never unbounded |
| U20 | Read timeout on state-creating operation | No blind retry/failover; uses idempotency/status lookup |
| U21 | Response QName/schema mismatches JAXB | Unmarshal/validation fails; never switch URI to hide it |
| U22 | SOAP 1.1/1.2 Content-Type/Envelope difference | Message factory matches contract version |
| U23 | Reverse proxy returns WSDL with internal hostname | Uses/publishes partner-verified public URI |
| U24 | API gateway redirects to non-allowlisted host | Does not forward tokens/credentials outside policy |
| U25 | Tenant A attempts to pick Tenant B's URI | Authorization/registry blocks before sending |
| U26 | Target URI contains user-info or secret in query | Startup validation rejects per policy |
| U27 | Java and .NET clients call the same WSDL | Payloads, actions, and endpoints are interoperable |
| U28 | Production config accidentally points to staging | Deployment check warns/blocks prior to publish |
| U29 | Concurrent load across multiple routes | Monitors latency, pool, timeouts without credential leaks |
| U30 | Mock tests PASS, staging hits TLS failure | Integration test separates real transport from template logic |

**At a minimum**, an API test should assert the outgoing URI, action/QName, and message outcome—not merely that `marshalSendAndReceive` returned an object. For multi-tenant clients, assert **destination authorization**, not just URL presence in an allowlist.

## 17. Diagnosing "URI is configured yet calls still fail"

| Symptom | Possible cause | Troubleshooting step |
| --- | --- | --- |
| Client reports no destination | `setDefaultUri` never called, wrong bean/template | Check wiring and actual overload invoked |
| Sends to wrong host despite default set | Call passes explicit different URI | Inspect effective URI at transport/test layer |
| Requests randomly hit wrong environment | Mutating `setDefaultUri` on singleton | Switch to URI overload or per-target templates |
| HTTP 404/405 | Wrong context path/servlet URL or POSTing to WSDL URL | Compare `soap:address` and HTTP method |
| HTTP 200 yet JAXB unmarshal breaks | Received HTML login page or another service's XML | Check Content-Type, Envelope, and response QName |
| `SSLHandshakeException` | Certificate/truststore/TLS version | Fix trust chain/mTLS; never disable certificate checks |
| Hostname mismatch | Target URI doesn't match certificate SAN | Use matching endpoint/certificate |
| Connect timeout | DNS/port/network/proxy | Test connectivity from actual runtime environment |
| Read timeout | Slow upstream or processed without reply | Check idempotency/status before retrying |
| SOAP Fault `Client/Sender` | Invalid request/schema/action/security | Fix contract/policy, not just URL |
| SOAP Fault `Server/Receiver` | Partner upstream/application error | Correlate via ID; bounded retry if safe |
| Missing/wrong SOAPAction | Callback omitted or wrong action | Compare WSDL binding and sent headers |
| Wrong response QName after site switch | Site runs different contract version | Do not fail over to incompatible site |
| Fails only through gateway | Path rewrite/proxy auth/redirect | Check public URL and full HTTP hop chain |
| Fails only under concurrency | Shared mutable config/credential context | Use immutable routing and per-target security |

### Suggested investigation order

1. Check **which overload** the caller actually invokes: does it pass a URI or not?
2. Verify `defaultUri` is set on the **exact `WebServiceTemplate` instance** and never mutated at runtime.
3. Log the **effective destination** as sanitized metadata; never log URLs containing credentials or full SOAP Bodies.
4. Compare the URI against `soap:address` in the published WSDL and gateway routes.
5. Check transport: DNS, TLS, certificates, proxy, and HTTP status.
6. Check SOAP specifics: Content-Type/Envelope, SOAPAction, QName, WS-Security, and Faults.
7. Check generated JAXB classes, XSD version, and response unmarshaller once connectivity succeeds.
8. Add regression tests: default, override, concurrent, and failover cases.

## 18. Exercise: misrouting caused by mutating `defaultUri` across threads

**Context:** A Spring Boot application has a singleton `WebServiceTemplate` bean with `defaultUri=https://orders-a.example/ws`. Each incoming HTTP request specifies a tenant; the code calls `template.setDefaultUri(...)` for that tenant and then `marshalSendAndReceive(request)`. Under concurrent load, some commands for tenant A get sent to tenant B's endpoint.

**Task:** Identify the root cause, design the fix, and define a minimal test suite.

**Analysis:**

1. `setDefaultUri` mutates **shared state** on the template. Two threads can interleave and overwrite the URI between configuration and sending.
2. The fundamental fix is to **never mutate the template per request**. Resolve the URI from a trusted registry and call `marshalSendAndReceive(uri, request, callback)`.
3. If tenants require different truststores/certificates or WS-Security, create dedicated gateways/templates **per partner or policy** rather than just overriding the URI on a single shared template.
4. Authorize that the principal is allowed to act on the requested tenant, and ensure the registry never lets callers specify arbitrary hostnames.
5. Test concurrent A/B requests and assert target URIs; test that override calls do not alter the default; test that SOAPAction/QName and credentials never mix.
6. For state-changing operations, verify idempotency and transaction status before retrying an alternate route.

**Key takeaway:** Misrouting is not always a SOAP protocol bug. It can be a **race condition in the client configuration layer**, causing severe security consequences in multi-tenant systems.

## 19. Checklist for implementing a Spring-WS client with URI selection

1. **Distinguish SOAP POST endpoints from WSDL/XSD GET URLs**, using the address published/confirmed by the partner.
2. **Understand `setDefaultUri`** as the template's default destination—not a QName, action, or WSDL resolver.
3. **Know which overloads take an explicit URI** and when calls fall back to the default URI.
4. **Never call `setDefaultUri` per request on a shared bean**; use the `marshalSendAndReceive(uri, ...)` overload.
5. **Align the JAXB marshaller/unmarshaller with XSD/WSDL**, handling `JAXBElement` when the generated model requires it.
6. **Select URIs from a trusted registry**, never from raw URLs, SOAP Headers, or unvalidated user input.
7. **Enforce tenant/region/operation authorization**; the mere existence of a route does not grant permission to send data.
8. **Keep SOAPAction/QName/WS-Addressing synchronized** with the selected endpoint; changing the URI does not update them automatically.
9. **Align TLS, mTLS, truststores, credentials, and WS-Security** with each real partner and destination.
10. **Separate transport errors, SOAP Faults, JAXB/OXM errors, and contract mismatches** in exception handling.
11. **Configure timeouts and retries on the message sender/client policy**, never inferring them from URIs or fault codes.
12. **Never blindly fail over state-changing operations**; require idempotency and status reconciliation.
13. **Test both default and explicit URIs**, including post-override calls, concurrency, unauthorized routes, and version mismatches.
14. **Include integration tests through gateways/proxies/TLS**, not just template mocks.
15. **Never log secrets, tokens, sensitive SOAP Bodies, or URLs with credentials**; protect correlation metadata.
16. **Re-verify when upgrading Spring-WS/JAXB or changing endpoints**, especially message senders, HTTP clients, and SOAP binding versions.

**Conclusion:** `WebServiceTemplate#setDefaultUri` fits well when most SOAP requests target one stable destination, while the URI-parameterized overload lets you pick **a per-call destination without mutating shared configuration**. Yet destination selection only answers *where to send*; contract-first integration still requires matching JAXB/XSD/WSDL, SOAPAction, WS-Addressing, certificates, WS-Security, and Fault handling. For systems spanning multiple environments, regions, or tenants, combine a **controlled destination registry, endpoint-specific security configuration, default/override tests, and idempotent retry policies** to prevent misrouted data and ensure reliable enterprise integration.
