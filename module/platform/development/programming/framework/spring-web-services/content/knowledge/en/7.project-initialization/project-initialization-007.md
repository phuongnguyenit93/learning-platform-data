# Separating Configuration by Environment and Managing Service URLs

## 1. The Challenge of Initializing a SOAP Project Across Multiple Environments

A **contract-first** **Spring Web Services (Spring-WS)** service runs across developer machines (*local*), integration (*development*), acceptance testing (*staging/UAT*), and *production*. XML message structures, business namespaces, SOAP operations, and XSD/WSDL constraints usually stay locked per contract version. However, many operational details vary by environment: HTTP ports, partner system addresses, published service URLs, TLS certificates, timeouts, and security policies.

Hardcoding those values in Java code quickly causes failures such as:

- A production build accidentally calls a staging URL.
- Clients fetch the WSDL and try connecting to `localhost` or an internal hostname.
- A reverse proxy serves HTTPS while the WSDL advertises `http://`.
- Switching environments alters `targetNamespace` or `SOAPAction`, breaking contract-generated clients.
- A keystore password or token leaks into the repository, sample configs, or logs.
- Production starts cleanly yet fails on TLS handshakes or partner endpoint connections.

The goal of this lesson is to build **one Spring-WS application, one controlled SOAP contract, and environment-specific configuration**. The running example includes:

- **Provided service (SOAP provider):** `OrdersService`, handling `GetOrderRequest` and returning `GetOrderResponse`.
- **Called service (SOAP consumer/client):** `PartnerOrdersClient` calling a partner system.
- **Business contract:** namespace `https://example.org/orders/v1`, operation `GetOrder`, action `urn:example:orders:GetOrder`.
- **Published external endpoint:** differs across local, staging, and production depending on infrastructure config.

The `example.org` addresses below are illustrative only and **are not live callable endpoints**.

### Expected Outcomes

After this lesson, you should be able to:

1. Distinguish SOAP-related URLs: client target endpoint, server SOAP endpoint, WSDL download URL, `soap:address`, XSD import URL, and namespace/SOAPAction URIs.
2. Use **Spring Boot externalized configuration** and **Spring profiles** to separate shared defaults from local, staging, and production settings.
3. Bind and validate configuration with `@ConfigurationProperties` instead of scattering URL strings across endpoints/clients.
4. Configure `WebServiceTemplate`, `MessageDispatcherServlet`, and policy-compliant WSDL publication.
5. Handle reverse proxies, TLS, WS-Security, certificates, timeouts, logging, and common errors when switching environments.
6. Design tests catching wrong URLs and contract drift before release.

## 2. Distinguishing Commonly Confused "URLs" in a Spring-WS Project

The term "service URL" gets overloaded for very different things. Before configuring, clarify **the role and authoritative source of each value**.

| Value | Example | What Is It For? | Usually Varies by Environment? |
|---|---|---|---|
| **Client target URL** | `https://partner-stg.example.org/soap/orders` | `WebServiceTemplate` sends SOAP POST to partner system | Yes |
| **Public SOAP endpoint** | `https://soap.example.org/ws` | External systems send SOAP POST to our service | Possibly |
| **WSDL document URL** | `https://soap.example.org/ws/orders.wsdl` | Clients fetch WSDL metadata via HTTP GET | Possibly |
| **WSDL `soap:address location`** | `https://soap.example.org/ws` | Address advertised by the contract for a `port` | Depends on publication policy |
| **XSD import URL** | `https://soap.example.org/ws/orders.xsd` | Client tools fetch referenced schemas from WSDL/XSD | Depends on packaging/publication |
| **Namespace URI** | `https://example.org/orders/v1` | Identifies XML element/type QNames and WSDL definitions | Typically **constant across environments** |
| **SOAPAction / action URI** | `urn:example:orders:GetOrder` | Identifies SOAP request intent per binding | Does not vary by environment |
| **WS-Addressing `wsa:To`** | `https://soap.example.org/ws` | Logical target address in SOAP Header when using WS-Addressing | Possibly, per routing/policy |

**Core principle:** `https://example.org/orders/v1` is an **XML namespace URI**, not a URL for `WebServiceTemplate` to call. Similarly, `urn:example:orders:GetOrder` is an operation **action**, not an HTTP endpoint. Never change namespaces or SOAPAction when moving from staging to production just to "match" the domain.

### One Flow, Two Different URL Sides

```mermaid
flowchart LR
  subgraph Inbound["Our SOAP Provider"]
    Ext["Enterprise client"] -->|"POST https://soap.example.org/ws"| RP["Reverse proxy"]
    RP -->|"Internal HTTP /ws"| APP["Spring-WS MessageDispatcherServlet"]
    APP --> EP["@Endpoint: GetOrder"]
    Ext -.->|"GET /ws/orders.wsdl"| RP
  end
  subgraph Outbound["Our SOAP Client"]
    APP --> C["WebServiceTemplate"]
    C -->|"POST partner URL from separate config"| PARTNER["SOAP Partner"]
  end
```

An application may act purely as provider or purely as consumer. This lesson includes both roles to clarify that **published inbound URLs** and **outbound client URLs are not the same configuration**.

## 3. Configuration Split Rule: Stable Contract, Varying Infrastructure

### 3.1. Elements That Should Stay Immutable per Contract Version

For an approved WSDL/XSD, control:

- `targetNamespace`, request/response/fault QNames, and XML element ordering.
- Operation names, `wsdl:message`, SOAP binding, SOAP version, and published SOAPAction.
- XSD constraints such as `minOccurs`, `nillable`, enums, and business code formats.
- Security/WS-Security policies forming part of the integration contract, if any.

Changing these usually requires contract review and compatibility testing. **Profiles** are not a mechanism to publish different operation definitions under the same version behind consumers' backs.

### 3.2. Elements That Typically Belong in Environment Config

| Group | Examples to Externalize |
|---|---|
| HTTP runtime | `server.port`, context path, TLS termination, forwarding |
| Outbound client | Partner URL, connect/read timeouts, network proxy |
| Inbound publication | Whether rewriting `soap:address` per request/proxy is permitted |
| Security deployment | Truststore, keystore, aliases, certificate paths, secrets from secret managers |
| Diagnostics | Log levels, correlation IDs, telemetry endpoints, sensitive-content masking |
| Integration toggles | Enabling/disabling local stubs, controlled mock endpoints |

Note: `soap:address` is **sometimes** permitted to differ per environment, yet some contracts require the address inside the WSDL to remain fixed. Let contract policy decide; never alter an approved WSDL on a whim.

### 3.3. Configuration Sources and Precedence

Spring Boot supports multiple externalized sources such as `application.yml`, `application-<profile>.yml` files, environment variables, system properties, and command-line arguments. Sources follow Spring Boot's **externalized configuration** precedence rules; higher-precedence values override lower-precedence ones.

Good practices:

1. Keep **property structure, non-sensitive defaults, and property names** in the base file.
2. Put local mock/service addresses in the `local` profile.
3. Supply staging and production endpoints from the deployment environment or config server without rebuilding the JAR.
4. Load secrets and passwords from a secret manager/Kubernetes Secret/vault or equivalent mechanism.
5. Validate required settings **at startup** so errors never wait until the first live SOAP call.

Never combine overlapping profiles haphazardly. Activating `local,prod` simultaneously can cause ordering overrides that point production at the wrong target. Every deployment should define a **valid profile set** and reject conflicting combinations in CI or bootstrap if needed.

## 4. Recommended Spring-WS Project Structure

A clean starter structure for the example:

```text
orders-soap/
  pom.xml                         (or build.gradle)
  src/
    main/
      java/org/example/orders/
        OrdersSoapApplication.java
        config/
          SoapProperties.java
          SoapServerConfig.java
          SoapClientConfig.java
        endpoint/
          OrdersEndpoint.java
        client/
          PartnerOrdersClient.java
        service/
          OrdersService.java
        contract/
          ...                    (JAXB generated from XSD)
      resources/
        application.yml
        application-local.yml
        application-staging.yml
        application-prod.yml
        wsdl/
          orders.wsdl
        xsd/
          orders.xsd
    test/
      java/
        ...                      (config and contract tests)
```

This is an **illustrative layout**, not a requirement to create extra files during this lesson. `contract/` may live in the build's generated-sources directory depending on your JAXB/XJC plugin. Avoid editing generated JAXB classes directly: to change wire format, update the XSD/contract via change control and regenerate.

With Spring Boot 3.x and Spring-WS 4.x, dependencies typically include the **Spring Web Services starter**, `jakarta.xml.bind`-compatible JAXB runtime/tooling, the **validation starter** if using `jakarta.validation`, plus test starters/Spring-WS test. Never mix legacy `javax.xml.bind` with modern `jakarta.xml.bind`. Pin specific versions via the Spring Boot BOM and project policy rather than picking random per-dependency versions.

## 5. Splitting Configuration with `application.yml` and Profiles

The examples below illustrate **one unified property schema** read consistently by both provider and client:

- `app.soap.publisher.transform-wsdl-locations` controls whether `soap:address` is rewritten per request when serving WSDL.
- `app.soap.partner.endpoint` is the **outbound** HTTP URL called by the SOAP client.
- `app.soap.partner.connect-timeout` and `read-timeout` are HTTP transport timeouts.

### 5.1. Base File: `application.yml`

```yaml
spring:
  application:
    name: orders-soap

server:
  port: ${SERVER_PORT:8080}

app:
  soap:
    publisher:
      transform-wsdl-locations: false
    partner:
      endpoint: ${PARTNER_SOAP_URL}
      connect-timeout: ${PARTNER_CONNECT_TIMEOUT:3s}
      read-timeout: ${PARTNER_READ_TIMEOUT:10s}
```

In this config, `${PARTNER_SOAP_URL}` is a **mandatory placeholder** whenever no active profile overrides the property. If omitted, the app fails configuration binding at startup. This catches unprovisioned deployments immediately instead of silently falling back to staging.

Never set `PARTNER_SOAP_URL` in the shared base file to default to a fixed production or staging URL: missing config must fail loudly rather than routing traffic to an unintended environment.

### 5.2. Development Profile: `application-local.yml`

```yaml
app:
  soap:
    partner:
      endpoint: http://localhost:9090/ws
      connect-timeout: 1s
      read-timeout: 3s
    publisher:
      transform-wsdl-locations: false

logging:
  level:
    org.springframework.ws: DEBUG
```

Local targets a SOAP stub/test server on port 9090. This endpoint is **illustrative** and must be started or replaced with a real mock during practice. `DEBUG` suits local development, yet never turn on full SOAP body/WS-Security header logging against real data.

### 5.3. Integration Profile: `application-staging.yml`

```yaml
app:
  soap:
    publisher:
      transform-wsdl-locations: true

server:
  forward-headers-strategy: framework
```

Here, staging **permits** WSDL address rewriting and runs behind a trusted reverse proxy. Outbound `app.soap.partner.endpoint` still comes from the deployment's `PARTNER_SOAP_URL` variable. `forward-headers-strategy` is safe only when the proxy is controlled, strips/overwrites client-supplied headers, and sends accurate `Forwarded` or `X-Forwarded-*` headers. Without a trusted proxy, never enable forwarded header processing just to "fix" URLs.

### 5.4. Production Profile: `application-prod.yml`

```yaml
app:
  soap:
    publisher:
      transform-wsdl-locations: false

logging:
  level:
    org.springframework.ws: INFO
```

Here, production uses a **WSDL containing the approved public address**, so rewriting is off. If production architecture requires rewriting, align the policy with the contract and test through the public URL before release. `PARTNER_SOAP_URL` in production is injected by the deployment environment/secret store; never commit credential-bearing URLs to source control.

### 5.5. Cross-Environment Value Matrix

| Property | Local | Staging | Production |
|---|---|---|---|
| `SPRING_PROFILES_ACTIVE` | `local` | `staging` | `prod` |
| `server.port` | `8080` | Internal container port | Internal container port |
| `PARTNER_SOAP_URL` | Local mock `http://localhost:9090/ws` | Provisioned staging partner URL | Provisioned production partner URL |
| `transform-wsdl-locations` | `false` | `true` if contract allows | `false` per fixed-contract example |
| Auth / TLS | Safe mock/stub permitted | Staging certs/CA | Production certs/CA |
| Payload logging | Local only with masked synthetic data | Restricted | Strictly restricted |

Note: `localhost` **inside a container** refers to that container itself, not the host machine or a partner container. Under Docker Compose/Kubernetes, use service names, DNS, or infrastructure-provided endpoints instead of copying local URLs into deployments.

## 6. Type-Safe Configuration Binding and Startup Validation

Scattering `@Value("${...}")` strings may work for a couple of properties, yet makes consistency checks brittle as URLs and timeouts grow. Spring Boot provides `@ConfigurationProperties` to bind related settings into a typed object.

### 6.1. Defining `SoapProperties`

Example using a Java record, Spring Boot 3.x, and Bean Validation:

```java
package org.example.orders.config;

import java.time.Duration;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.soap")
public record SoapProperties(
        @Valid @NotNull Publisher publisher,
        @Valid @NotNull Partner partner) {

    public record Publisher(
            boolean transformWsdlLocations) {
    }

    public record Partner(
            @NotBlank String endpoint,
            @NotNull Duration connectTimeout,
            @NotNull Duration readTimeout) {
    }
}
```

Enable binding using one of Spring Boot's supported mechanisms, for example:

```java
package org.example.orders;

import org.example.orders.config.SoapProperties;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(SoapProperties.class)
public class OrdersSoapApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersSoapApplication.class, args);
    }
}
```

Do not enable both `@ConfigurationPropertiesScan` and `@EnableConfigurationProperties` for the same record. Binding uses **relaxed property naming**, mapping YAML `transform-wsdl-locations` to Java field `transformWsdlLocations`.

**Condition for validation to run:** a compatible Bean Validation provider is required (e.g., `spring-boot-starter-validation` in Boot 3). `@NotBlank`/`@NotNull` catch missing values, yet **do not prove an endpoint URL is valid**. Validate scheme, host, userinfo, and security constraints separately.

### 6.2. Validating URLs and Timeouts Before Creating the Client

Example helper accepting only HTTP(S) endpoints with a host:

```java
import java.net.URI;
import java.time.Duration;
import java.util.Locale;
import java.util.Set;

public final class EndpointChecks {
    private EndpointChecks() {}

    public static URI parseHttpEndpoint(String raw) {
        URI uri = URI.create(raw);
        String scheme = uri.getScheme();
        if (scheme == null
                || !Set.of("http", "https")
                       .contains(scheme.toLowerCase(Locale.ROOT))
                || uri.getHost() == null
                || uri.getUserInfo() != null
                || uri.getFragment() != null) {
            throw new IllegalArgumentException(
                "SOAP endpoint must be an HTTP(S) URL with a host");
        }
        return uri;
    }

    public static Duration positive(Duration value, String propertyName) {
        if (value == null || value.isZero() || value.isNegative()) {
            throw new IllegalArgumentException(
                propertyName + " must be positive");
        }
        return value;
    }
}
```

Call this helper in the client's constructor or bean factory to **fail fast**. In production, you will often also enforce `https`, allowlisted hostnames/domains, and trusted certificates. Those rules belong to deployment policy; do not block `http://localhost` for local stubs if the local environment strictly uses synthetic data.

**Never embed username/password in URLs** such as `https://user:password@host/ws`. URI parsers may accept userinfo, yet credentials leak via exceptions, monitoring, and logs, and are no substitute for proper SOAP/TLS authentication.

## 7. Configuring an Outbound SOAP Client with `WebServiceTemplate`

**`WebServiceTemplate`** marshals JAXB requests, sends SOAP requests over HTTP, and unmarshals responses. The key to environment management is that **target addresses must come from configuration**, never hardcoded in service code.

### 7.1. Configuring Marshaller and Template

Assuming contract JAXB classes live in package `org.example.orders.contract`:

```java
package org.example.orders.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class SoapClientConfig {

    @Bean
    public Jaxb2Marshaller partnerMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.orders.contract");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate partnerWebServiceTemplate(
            Jaxb2Marshaller partnerMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(partnerMarshaller);
        template.setUnmarshaller(partnerMarshaller);
        return template;
    }
}
```

This minimal setup illustrates **XML mapping**. For `connectTimeout`/`readTimeout` to actually take effect, configure an **HTTP message sender** on `WebServiceTemplate` matching your Spring-WS/HTTP client APIs. Declaring two timeouts in YAML **does not automatically affect** SOAP transport. Likewise, configure TLS truststores, mTLS, HTTP proxies, and authentication at the appropriate transport layer.

If a project calls multiple SOAP partners, name each `WebServiceTemplate` distinctly or use `@Qualifier` to avoid injecting the wrong template.

### 7.2. Using the URL from Properties at Call Time

```java
package org.example.orders.client;

import org.example.orders.config.SoapProperties;
import org.example.orders.config.EndpointChecks;
import org.springframework.stereotype.Service;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;
import org.example.orders.contract.GetOrderRequest;
import org.example.orders.contract.GetOrderResponse;

@Service
public class PartnerOrdersClient {
    private static final String ACTION =
        "urn:example:orders:GetOrder";

    private final WebServiceTemplate template;
    private final String endpoint;

    public PartnerOrdersClient(
            WebServiceTemplate partnerWebServiceTemplate,
            SoapProperties properties) {
        this.template = partnerWebServiceTemplate;
        this.endpoint = EndpointChecks
            .parseHttpEndpoint(properties.partner().endpoint())
            .toString();

        EndpointChecks.positive(
            properties.partner().connectTimeout(), "connectTimeout");
        EndpointChecks.positive(
            properties.partner().readTimeout(), "readTimeout");
    }

    public GetOrderResponse getOrder(String orderId) {
        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(orderId);

        Object result = template.marshalSendAndReceive(
            endpoint,
            request,
            new SoapActionCallback(ACTION));

        return (GetOrderResponse) result;
    }
}
```

This snippet assumes the generator produces root JAXB classes that marshal/unmarshal directly with a configured marshaller mapping. If root elements use `JAXBElement`/`ObjectFactory`, wrap requests and unwrap responses per the generated model rather than casting directly.

**`ACTION`** comes from the WSDL binding and belongs with the contract, not environment URLs. For SOAP 1.1, `SoapActionCallback` sets the matching `SOAPAction`; for SOAP 1.2, verify the message factory/binding and action mechanism separately via HTTP capture. The callback does not switch SOAP versions by itself.

**Intentional gap in this minimal example:** the helper validates timeouts, yet the template has no HTTP sender wired to enforce them. Wiring the HTTP sender is mandatory before production use. Never consider configuration complete just because properties bind and validation helpers run.

### 7.3. Can You Configure a Default URI on the Template?

Yes. For example:

```java
template.setDefaultUri(properties.partner().endpoint());
```

The client can then call the `marshalSendAndReceive(request, callback)` overload without passing the URI on every call. Pick the pattern fitting your model:

- **One fixed partner per client:** set `defaultUri` from properties and invoke via template.
- **Partner/environment chosen dynamically per business rule:** pass the URI per call, drawing strictly from an **allowlisted endpoint set**—never accept arbitrary URLs from end users to prevent server-side request forgery (SSRF).

Changing the target URL does not require editing JAXB classes if the XSD/WSDL contract stays intact. However, the new URL may enforce different TLS, certificates, WS-Security, or SOAP bindings, so re-test against the target environment.

## 8. Configuring the SOAP Provider and Exposed WSDL URL

Acting as a provider, Spring-WS uses `MessageDispatcherServlet` to accept SOAP POSTs and serve WSDL/XSD metadata. Distinguish two URLs:

- **WSDL URL:** fetched by browsers/clients via HTTP GET, e.g. `/ws/orders.wsdl`.
- **SOAP endpoint:** where clients send SOAP POSTs, e.g. `/ws` if WSDL has `soap:address location="/ws"` or the corresponding public address.

### 8.1. Exposing an Approved Static WSDL

If partners require the exact approved `orders.wsdl`, use `SimpleWsdl11Definition`:

```java
package org.example.orders.config;

import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@EnableWs
@Configuration
public class SoapServerConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(
                    ApplicationContext applicationContext,
                    SoapProperties properties) {
        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(
            properties.publisher().transformWsdlLocations());

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean(name = "orders")
    public SimpleWsdl11Definition ordersWsdl() {
        SimpleWsdl11Definition definition =
            new SimpleWsdl11Definition();
        definition.setWsdl(
            new ClassPathResource("wsdl/orders.wsdl"));
        return definition;
    }
}
```

With this configuration and default context path:

- Bean `orders` is typically served at `GET /ws/orders.wsdl`.
- SOAP POSTs route through `/ws/*`, with actual external URLs governed by `soap:address`/reverse proxies.
- When `transformWsdlLocations=false`, addresses inside the static WSDL remain as authored.
- When `transformWsdlLocations=true`, Spring-WS can rewrite WSDL locations based on incoming requests. Enable this only when allowed by contract, and inspect the actual returned URL.

**Never assume** servlet mapping `/ws/*` alone dictates every address inside a static WSDL: the WSDL file can advertise a separate `soap:address`. When testing locally with a production WSDL, clients must override the endpoint URL or use an environment-specific contract artifact per approval policy.

### 8.2. Generating WSDL from XSD

When the contract is authored as XSD and the team allows Spring-WS to generate the WSDL, use `DefaultWsdl11Definition`:

```java
@Bean(name = "orders")
public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
    DefaultWsdl11Definition definition =
        new DefaultWsdl11Definition();
    definition.setPortTypeName("OrdersPort");
    definition.setLocationUri("/ws");
    definition.setTargetNamespace("https://example.org/orders/v1");
    definition.setSchema(ordersSchema);
    return definition;
}
```

This is an **alternative** to the `SimpleWsdl11Definition` bean in section 8.1—never register both beans under the same name `orders`. When generating WSDLs, verify the exposed snapshot, SOAPAction, request/response naming conventions, and compatibility. Never let Java method names or environment config alter the contract unexpectedly.

## 9. Reverse Proxies, Public Hostnames, and `soap:address`

In production, SOAP providers typically sit behind a load balancer or API gateway:

```text
Partner client
  -> https://soap.example.org/ws/orders.wsdl
  -> HTTPS reverse proxy / gateway
  -> http://orders-service:8080/ws/orders.wsdl

Partner client
  -> https://soap.example.org/ws         (SOAP POST)
  -> HTTPS reverse proxy / gateway
  -> http://orders-service:8080/ws
```

Problems occur when the app constructs `soap:address` from the internal URL `http://orders-service:8080/ws` instead of the external URL. Clients download the WSDL, generate code, and attempt to connect to an internal hostname unreachable from the partner network.

### 9.1. Two Address Management Policies

**Policy A — Fixed address in approved WSDL**

- `orders.wsdl` declares `soap:address location="https://soap.example.org/ws"`.
- Keep `transformWsdlLocations=false`.
- Proxy routes traffic to the internal endpoint.
- Tests confirm GET WSDL returns the exact approved address.

**Policy B — Controlled environment-specific address**

- Contract permits changing hostname/scheme/port/path of `soap:address` while preserving operations and XML contract.
- Enable `transformWsdlLocations=true` on `MessageDispatcherServlet`.
- Proxy sends standardized forwarded headers, and the app processes them per configuration.
- External network tests confirm WSDL advertises the exact public URL of **each** environment.

If the WSDL is checksum-verified or byte-signed, any rewrite changes bytes; respect signature/approval policies and never silently mutate content. Even changing `soap:address` alone can affect clients via TLS, firewalls, or network policies.

### 9.2. Forwarded Headers Must Come from Trusted Proxies

Reverse proxies may send:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: soap.example.org
X-Forwarded-Port: 443
```

or the standard HTTP `Forwarded` header. Spring Boot can enable:

```yaml
server:
  forward-headers-strategy: framework
```

However, forwarded headers can be **spoofed** if a proxy forwards client-supplied headers verbatim. Trust these headers only when:

1. The proxy/gateway strips or overwrites untrusted client headers before forwarding.
2. Backend instances accept requests strictly from trusted ingress points.
3. Public hostname, scheme, and path prefix are verified in staging/integration tests.
4. The system prevents generating WSDLs pointing to attacker-chosen hosts.

When a gateway rewrites path prefixes (e.g. public `/api/soap` to internal `/ws`), verify both path and context path. Enabling `forward-headers-strategy` does not guarantee arbitrary path rewrites align automatically; fetch the WSDL **through the public URL** and check `soap:address`, never test only on localhost.

### 9.3. When WSDL Imports External XSDs

Example:

```xml
<xs:import
    namespace="https://example.org/orders/v1"
    schemaLocation="orders.xsd"/>
```

If WSDL is fetched from `https://soap.example.org/ws/orders.wsdl`, clients normally resolve the relative location to `https://soap.example.org/ws/orders.xsd`. Therefore, the service must **expose the schema URL properly** or provide offline bundles/catalogs; never assume `src/main/resources/xsd/orders.xsd` is automatically fetchable over the network.

Spring-WS can serve `XsdSchema` beans via the servlet and rewrite certain schema locations depending on config. Always test the entire `xs:include`/`xs:import` and `wsdl:import` tree plus location rewriting rather than inspecting only the root WSDL file.

## 10. TLS, WS-Security, and Certificates by Environment

Security settings usually have a **contract-stable part** and an **environment-varying part**:

| Aspect | Closer to Contract | Closer to Deployment |
|---|---|---|
| HTTPS/mTLS requirement | Auth and transport security policy | Host, port, CA, client cert, truststore |
| WS-Security signing/encryption | Elements to sign/encrypt, accepted algorithms/profiles | Key alias, certificate chain, keystore, secrets |
| Timestamp/replay | Acceptance rules, policy tolerance | Clock sync, retention/cache, and monitoring |
| Authorization | Operation/role authorization rules | Client identity mapping, tenant/environment permissions |
| Endpoint URL | Logical contract port/service identity | Environment-specific DNS and routes |

Never put real keystore passwords, private keys, or tokens into `application-prod.yml`. Property keys may live in YAML while values are injected by the runtime environment:

```yaml
app:
  soap:
    security:
      key-store-location: ${SOAP_KEYSTORE_LOCATION}
      key-store-password: ${SOAP_KEYSTORE_PASSWORD}
      trust-store-location: ${SOAP_TRUSTSTORE_LOCATION}
      trust-store-password: ${SOAP_TRUSTSTORE_PASSWORD}
```

This shows **example security properties you can add**; the `SoapProperties` record in section 6 modeled only `publisher` and `partner`. To make these settings take effect, extend typed properties, wire TLS transport/mTLS or `Wss4jSecurityInterceptor`, and write corresponding tests. Placing properties in YAML **does not automatically enable TLS client authentication or WS-Security**.

Operational rules:

- Staging and production use **separate certificates/keys**; trust only approved CAs.
- Monitor certificate expiration, hostname verification, certificate chains, and key rotation procedures.
- Never disable hostname verification or certificate validation to "work around" environment errors.
- Never log strings containing passwords, private keys, WS-Security tokens, or raw sensitive SOAP Headers.
- When a URL switches from `https://partner.example.org` to another hostname, re-verify certificates and trust policies even when the XML contract is unchanged.
- SOAP Fault handlers should hide internal details while keeping a correlation ID for tracing.

## 11. Starting with a Profile and Verifying Loaded Settings

### 11.1. Selecting the Right Environment Profile

In a POSIX shell, e.g. local:

```bash
SPRING_PROFILES_ACTIVE=local ./mvnw spring-boot:run
```

In Windows PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = 'local'
.\mvnw.cmd spring-boot:run
```

In staging deployment:

```text
SPRING_PROFILES_ACTIVE=staging
PARTNER_SOAP_URL=https://partner-stg.example.org/soap/orders
```

In production deployment:

```text
SPRING_PROFILES_ACTIVE=prod
PARTNER_SOAP_URL=https://partner.example.org/soap/orders
```

These are **illustrative values**, supplied via deployment manifests/orchestration rather than copied into source code. Avoid passing production credentials on command lines where they can appear in shell history or process listings.

### 11.2. Verify Effective Values Instead of Guessing

A configuration file existing in the repository does not prove it was loaded. Before allowing the app to serve traffic, confirm:

1. Active profile matches the environment (local/staging/prod) with no conflicting profile combinations.
2. Client endpoint URL has the expected scheme, host, port, and path.
3. Timeouts are bound **and wired into the HTTP message sender**.
4. TLS/truststore/keystore and WS-Security configs are wired with valid certificates.
5. `MessageDispatcherServlet` has the right mapping, WSDL/XSD GET succeeds, and advertised addresses are correct.
6. No fallback config allows production to accidentally call mocks or staging.

When logging startup verification, record only the profile name, approved hostnames, and check status. Never dump the full Spring `Environment`, secret-bearing query strings, passwords, or raw SOAP security headers. If exposing health/readiness endpoints, restrict detail to authorized viewers.

## 12. Layered Testing of Configuration and URLs

Configuration management is trustworthy only with **tests at both property-binding and network-integration layers**.

### 12.1. Startup and Profile Resolution Tests

| Test Case | How to Execute | Expectation |
|---|---|---|
| Local profile | Activate `local` with mock SOAP server | Endpoint targets mock, short timeouts |
| Staging profile | Activate `staging`, set staging `PARTNER_SOAP_URL` | Does not use local/prod URL; config binds cleanly |
| Prod profile missing URL | Activate `prod` without `PARTNER_SOAP_URL` | **Fail fast**, refuses to start misconfigured |
| Invalid URL | Supply `ftp://...` or hostless URI | Validation rejects before any SOAP call |
| URL with userinfo | Supply `https://user:pass@host/ws` | Validation rejects |
| Zero/negative timeout | Supply `PARTNER_READ_TIMEOUT=0s` | Validation rejects |
| Mixed profiles | Supply `local,prod` | Pipeline/bootstrap detects and blocks per policy |

`@ConfigurationProperties` classes are straightforward to test with `ApplicationContextRunner` or Spring Boot startup tests using specific property sets. When testing the production profile, avoid opening live partner connections: config resolution testing is one step, while network integration testing is a separate step in an authorized environment.

### 12.2. Outbound SOAP Client Tests

Use Spring-WS `MockWebServiceServer` for SOAP client logic:

1. Mock `GetOrderRequest` assertions verify exact QName and namespace.
2. Verify `SOAPAction` per WSDL when required by a SOAP 1.1 binding.
3. Return valid responses and assert proper JAXB unmarshalling.
4. Return SOAP Faults to verify exception mapping.
5. Simulate connection/timeout failures at the appropriate layer to test error handling.

Mock HTTP/SOAP only confirms application logic under simulated protocol behavior. To verify **actual target hosts, DNS, proxies, timeouts, and TLS**, run a dedicated network integration test in the target environment.

### 12.3. Inbound WSDL Publication Tests

If running locally on port 8080:

```bash
curl -i "http://localhost:8080/ws/orders.wsdl"
```

In staging:

```bash
curl -i "https://soap-stg.example.org/ws/orders.wsdl"
```

Verify:

- HTTP GET downloads a valid WSDL 1.1 document.
- `targetNamespace`, `wsdl:operation`, `soap:operation@soapAction`, and SOAP binding match the contract.
- `soap:address@location` advertises the **exact approved public URL** for that environment.
- All `xs:import` and `wsdl:import` links resolve with client permissions.
- When static WSDLs must stay byte-identical, compare checksums or snapshots per approval rules.

If `soap:address` intentionally varies by environment, CI diffs must be scoped: **only** permitted differences pass. Unexpected changes to operations, XSD QNames, or SOAPAction must fail the build.

### 12.4. Full End-to-End Tests Through Reverse Proxy

An end-to-end test must traverse the exact path real clients take:

```mermaid
flowchart LR
  T["Test client outside backend network"] --> P["Public HTTPS + DNS"]
  P --> R["Gateway / reverse proxy"]
  R --> S["MessageDispatcherServlet"]
  S --> E["SOAP endpoint"]
  E --> V["Validation + service"]
  V --> E
  E --> T
```

Checks to verify:

1. DNS resolution and TLS handshake succeed with a matching certificate hostname.
2. WSDL loads from the public URL; `soap:address` leaks no internal IPs or hostnames.
3. SOAP POST traverses the exact proxy path without context-path mismatches.
4. SOAPAction, content type, SOAP version, and payload QName match the WSDL.
5. Schema validation, SOAP Faults, and WS-Security work with an independent client.
6. Requests failing authentication, signatures, or XSD are rejected without leaking secrets.

## 13. Common Environment Transition Error Matrix

| Symptom | Likely Cause | Check and Fix |
|---|---|---|
| Works locally, fails to connect in staging | Wrong `PARTNER_SOAP_URL` DNS/port/path, firewall block | Test host, routing, and connectivity from the **app runtime network** |
| Production accidentally calls staging | Fallback URL or overridden profile | Log masked active profile/URL; block prod→staging via policy |
| WSDL returns `http://orders-service:8080/ws` | Proxy headers/rewriting misconfigured | Inspect `soap:address` when fetching WSDL via public URL |
| WSDL GET works but SOAP POST gets 404 | Document URL differs from SOAP endpoint; gateway route mismatch | Align `soap:address`, servlet mapping, and proxy path |
| Client downloads WSDL but fails codegen | XSD import URL returns 404, wrong `schemaLocation` | Test all imports and bundle schemas/catalogs properly |
| TLS handshake failure | Untrusted CA/cert, expired cert, mTLS missing client cert | Inspect chain, truststore, key alias, and hostname |
| Security SOAP Fault only in staging | WS-Security/timestamp profile or clock skew mismatch | Align policies, NTP clock sync, environment certificates |
| HTTP 415 or VersionMismatch | SOAP version or media type mismatches binding | Check `text/xml`/`application/soap+xml` and Envelope namespace |
| `No endpoint mapping found` | Request QName differs from contract; namespace changed per profile | Keep namespaces stable; inspect `@PayloadRoot` |
| Timeout configured yet client hangs | Timeout not wired to HTTP sender, unbounded retries | Inspect message sender, retries, proxy/network timeouts |
| Endpoint works inside container yet `localhost` fails externally | Network namespace confusion | Use service DNS/port mappings |
| Prod profile boots despite missing URL variable | Silent YAML fallback default or missing validation | Remove unsafe fallbacks; enforce fail-fast checks |
| Logs leak internal info | Logging full SOAP Envelopes or credential-bearing URLs in exceptions | Mask/redact logs and restrict telemetry access |

### Fast, Reproducible Diagnostic Workflow

When encountering an environment error, follow this sequence:

1. Identify the active profile, bound config values, and primary override source.
2. Distinguish **inbound SOAP provider** errors from **outbound SOAP client** errors.
3. For outbound, verify client URL, DNS, TCP/TLS, certificates, and HTTP request before inspecting SOAP payloads.
4. For inbound, fetch the WSDL via public URL, verify `soap:address` and imports, then test SOAP POST.
5. Compare SOAP version, media type, SOAPAction, and QName against the locked WSDL/XSD.
6. Inspect SOAP Faults, correlation IDs, and permitted metrics without printing secrets or full sensitive payloads.
7. Add a regression test so the issue does not recur on future environment promotions.

## 14. Practices to Avoid

### 14.1. Do Not Vary Namespaces by Hostname

**Wrong design:**

```xml
<!-- Local -->
<xs:schema targetNamespace="http://localhost:8080/orders"/>
<!-- Production -->
<xs:schema targetNamespace="https://soap.example.org/orders"/>
```

Namespaces identify XML types. Changing namespaces per hostname alters QNames and breaks JAXB/WSDL/client compatibility. Namespace changes belong strictly to **contract versions**, never environment shifts.

### 14.2. Do Not Hardcode Outbound URLs in Java Source

**Error-prone:**

```java
private static final String SOAP_URL =
    "https://partner-stg.example.org/soap/orders";
```

**Better:** inject validated `SoapProperties.partner.endpoint` from configuration. One artifact deploys across environments and supports emergency endpoint updates via operational config without recompiling Java.

### 14.3. Do Not Arbitrarily Disable TLS Verification

An invalid staging certificate is never a reason to turn off hostname verification or trust all certificates. Fix the truststore, CA, cert chain, hostname, or mTLS setup; test with valid test certificates.

### 14.4. Do Not Trust Forwarded Headers from Arbitrary Clients

If a proxy lets external callers set `X-Forwarded-Host`, the app may generate WSDLs advertising attacker-controlled addresses. Restrict trusted proxies and sanitize edge headers.

### 14.5. Do Not Mistake HTTP 200 on WSDL for Integration Success

HTTP 200 on WSDL GET proves only that metadata downloads. Still verify SOAP POST, JAXB mapping, schema validation, SOAP Faults, TLS/WS-Security, timeouts, and real client interoperability.

## 15. Milestone-Based Practice Exercise

Suppose you are building an **Orders SOAP Provider** app that also calls a partner SOAP service.

**Milestone A — Separate Configuration**

1. Create `application.yml` for shared config, plus `application-local.yml`, `application-staging.yml`, and `application-prod.yml`.
2. Map the outbound target URL to `app.soap.partner.endpoint` fed by an environment variable in staging/prod.
3. Build `SoapProperties` with `@ConfigurationProperties` and validation.
4. Prove the application refuses to start if the URL is missing in production.

**Milestone B — Expose WSDL**

1. Bundle a static WSDL or XSD for WSDL generation per contract policy.
2. Register `MessageDispatcherServlet` and the `orders` bean.
3. Test GET `/ws/orders.wsdl`; verify SOAPAction, QNames, namespaces, and `soap:address`.
4. Test both location-rewriting modes in a test environment and explain the difference; deploy only the contract-approved mode.

**Milestone C — SOAP Client**

1. Generate JAXB from XSD, configure `WebServiceTemplate` and `Jaxb2Marshaller`.
2. Call the SOAP operation using the endpoint from `SoapProperties`, with zero hardcoded URLs in client code.
3. Configure an HTTP message sender so `connect-timeout` and `read-timeout` take real effect.
4. Test request/response, SOAP Faults, and timeouts against mocks/stubs before calling a real partner.

**Milestone D — Operational Integration**

1. Configure HTTPS, truststores, mTLS, or WS-Security per environment and contract.
2. Test through a public proxy; verify WSDL, imported XSDs, SOAP POST, certificate hostnames, and safe logging.
3. Produce a local/staging/prod matrix covering endpoints, profiles, certs, timeouts, and WSDL rewrite policy.
4. Add CI regression checks catching contract drift and wrong-environment URLs.

### Self-Check Questions

1. Why should `targetNamespace` stay constant between local and production while the client target URL usually changes?
2. What is the difference between `https://soap.example.org/ws/orders.wsdl` and `https://soap.example.org/ws`?
3. When `setTransformWsdlLocations(true)` is enabled, what conditions can cause the returned WSDL to be wrong or untrustworthy?
4. Why are `@ConfigurationProperties` and `@NotBlank` insufficient to prove a client calls only valid HTTPS endpoints?
5. Why does declaring timeouts in YAML not guarantee `WebServiceTemplate` actually times out on schedule?
6. When switching a client to a partner's production URL, what must you verify regarding TLS, WS-Security, and SOAP bindings?
7. If staging and production use two WSDLs with different SOAPActions or namespaces, is that still "just an environment config change"?

## 16. Definition of Done: Environment-Based URL and Config Management

A Spring-WS application is ready for stable integration when it meets these criteria:

- [ ] **Separated config:** Java/Spring artifacts deploy across target environments without source edits; no hardcoded endpoints.
- [ ] **Contract:** QNames, SOAPAction, XSD/WSDL, and SOAP bindings remain locked to the approved version.
- [ ] **Fail-fast:** active profiles, URLs, schemes, hosts, timeouts, and required settings validate at startup.
- [ ] **SOAP client:** `WebServiceTemplate` gets URLs from properties; message sender enforces timeouts, proxy/TLS, and sound retry policies.
- [ ] **SOAP provider:** WSDL download URL and `soap:address` adhere to each environment's policy; schema imports resolve.
- [ ] **Proxy and TLS:** public hostnames, forwarded headers, certificates, and gateway routing are verified.
- [ ] **Security:** credentials, private keys, tokens, and passwords never appear in repositories/logs; certificates are managed per environment.
- [ ] **Interoperability:** at least one non-Spring-WS client calls successfully and receives contract-compliant responses/faults.
- [ ] **Regression:** pipeline includes config tests, WSDL snapshots/diffs, negative tests, and HTTP(S) smoke tests.

Once these criteria are met, you can adjust deployment environments freely while preserving **stable SOAP contract boundaries**: the client knows where to connect, the server advertises the right address, and both honor the agreed XSD/WSDL.

## 17. References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, precedence order, environment variables, and binding.
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): profile-specific configuration and activation.
- [Spring Boot — Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties): typed binding and validation.
- [Spring Boot — Embedded Web Servers](https://docs.spring.io/spring-boot/reference/web/servlet.html): servlet runtimes and related web server settings.
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): SOAP client/server, contract-first, JAXB, WSDL publication, and security.
- [Spring Web Services — MessageDispatcherServlet API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/transport/http/MessageDispatcherServlet.html): servlet handling SOAP requests and exposing WSDL/XSD metadata.
- [Spring Web Services — WebServiceTemplate API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/client/core/WebServiceTemplate.html): invoking SOAP and configuring transport/message factories.
- [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl.html): `soap:address`, bindings, namespaces, and SOAP operations.
