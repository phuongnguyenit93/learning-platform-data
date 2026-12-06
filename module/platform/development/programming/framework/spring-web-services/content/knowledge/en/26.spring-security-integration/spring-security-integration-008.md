# Protecting SOAP URLs, WSDL, XSD, and Administrative Resources by Purpose

## Learning Objectives

This lesson belongs to the **Spring Security Integration** chapter of the **SPRING_WEB_SERVICES** module. In a contract-first SOAP service, the **SOAP endpoint**, **contract WSDL**, **schema XSDs**, and **admin pages/APIs** can all be exposed over HTTP, yet **they do not share the same intended audience or sensitivity level**. Proper security design must answer: *Who may invoke business operations? Who may download contracts? Who may observe operations? Who may change configuration?* and *could a forgotten URL be left exposed?*

This lesson explains how to coordinate **Spring Security Servlet `FilterChain`** with **Spring Web Services** (`MessageDispatcherServlet`, `@Endpoint`, `DefaultWsdl11Definition`, `XsdSchema`, SOAP clients) in a Java 17+ application, favoring **Spring Security 6.5+** APIs. If your project uses another version, consult its Javadoc/BOM instead of changing imports from memory. Examples do not supply real secrets or assume any specific login/SSO setup.

After this lesson, you will be able to:

1. Distinguish HTTP authorization, SOAP WS-Security message validation, TLS/mTLS, and business authorization.
2. Identify exact URLs for SOAP `POST`, WSDL `GET`, XSD `GET`, and admin/Actuator across servlet paths, context paths, reverse proxies, and deployment profiles.
3. Deliberately choose among **public contract**, **partner-only contract**, and **private/offline contract**; never assume publishing WSDL is automatically safe or automatically secret.
4. Use `SecurityFilterChain`, `authorizeHttpRequests`, `requestMatchers`, `securityMatcher`, `PathPatternRequestMatcher`, and `EndpointRequest` within their exact scopes.
5. Configure **default deny**, enforce methods, roles/authorities, OAuth2 JWT bearer or mTLS identities, and prevent bypasses caused by filter-chain ordering.
6. Apply CSRF policies fit for machine-to-machine SOAP without disabling CSRF for cookie-based admin UIs.
7. Keep WSDL/XSD imports aligned under the same publication policy; never leak internal addresses via `soap:address` or manipulated URL rewriting.
8. Protect Actuator, metrics, logs, heapdump, config, admin endpoints, debug consoles, and unknown paths using least privilege.
9. Understand why URL authorization **does not replace** verifying `SOAPAction`, QNames, operations, principals, tenants/resources, and SOAP Body signatures.
10. Test HTTP `401/403/404/405`, public/private WSDLs, transitively imported XSDs, SOAP POSTs, CSRF, and post-proxy bypass paths.
11. Diagnose overly broad `permitAll`, servlet-path matcher mismatches, Actuator opening up after adding a custom `SecurityFilterChain`, missing tokens, and WSS4J errors.

## 1. Real-World Scenario: One Application, Four HTTP Surfaces

Suppose an order-processing system exposes these illustrative endpoints:

| URL (Without Context Path) | Method | Content | Intended Audience |
| --- | --- | --- | --- |
| `/ws/orders` | `POST` | SOAP `GetOrder`, `SubmitOrder`, `CancelOrder` | Authenticated and business-authorized partners. |
| `/ws/orders.wsdl` | `GET` | WSDL 1.1 contract | Onboarding partners only, or per approved public policy. |
| `/ws/orders-schema.xsd` | `GET` | XSD schema for WSDL/application | Same group permitted to download the contract. |
| `/actuator/health` | `GET` | Liveness/health | Load balancers/probes with restricted details. |
| `/actuator/prometheus` | `GET` | Metrics | Authorized monitoring system or isolated network segment. |
| `/actuator/env` | `GET` | Sensitive environment/config | Never exposed publicly; ops break-glass only if truly needed. |
| `/internal/admin/reprocess` | `POST` | Re-run business job | Strongly authorized operators with auditing. |
| `/admin/**` | Various | Admin UI, login/sessions | Authorized staff with dedicated CSRF/MFA/authorization. |

The goal is **not** simply slapping `.authenticated()` onto `/ws/**` and calling it done. SOAP POST needs business scopes and caller verification; WSDL/XSD may follow a separate policy; Actuator/admin are far more sensitive. A forgotten URL or another servlet mapping can sit outside the matcher an author thought was protecting everything.

### 1.1. Write an Explicit Threat Model

Who can connect to the application?

- Public Internet or partners via a gateway.
- Internal clients in the same VPC/cluster—never automatically trusted.
- CI pipelines fetching WSDL to generate JAXB/JAX-WS clients.
- Health probes and Prometheus scrapers.
- Operations staff using the UI/admin API.
- Reverse proxies or service meshes performing TLS termination.
- Unauthenticated scanners probing URLs/metadata for reconnaissance.

Each actor carries distinct permissions. Design around **the data and actions required**, not intuitively by folder names like "ws" or "admin."

## 2. Three Complementary Protection Layers That Do Not Replace One Another

```mermaid
flowchart TD
    C["SOAP Client / Operator"] --> Edge["TLS / mTLS / API Gateway / WAF"]
    Edge --> Filter["Spring Security FilterChainProxy"]
    Filter -->|HTTP authn + URL authz pass| Servlet["MessageDispatcherServlet or MVC/Actuator servlet"]
    Filter -->|Failed| Http["HTTP 401 / 403 (usually no SOAP Fault)"]
    Servlet -->|POST SOAP| WS["Spring-WS MessageDispatcher"]
    WS --> Sec["Wss4jSecurityInterceptor / SOAP headers"]
    Sec -->|Message security valid| EP["@Endpoint"]
    Sec -->|Invalid| Fault["SOAP Fault if pipeline can construct one"]
    EP --> Policy["Method/business authorization: tenant/resource/operation"]
    Policy --> Service["Application service / repository"]
    Servlet -->|GET WSDL / XSD| Contract["WsdlDefinition / XsdSchema"]
    Servlet -->|Actuator/admin route| Admin["Ops authentication + least privilege"]
```

**Layer 1 — HTTP/transport:** Spring Security in the servlet filter chain checks bearer tokens, HTTP Basic/mTLS principals if configured, URLs, methods, and authorities. The gateway may enforce IP allowlists, mTLS, and request limits. Errors here are typically HTTP `401 Unauthorized`, `403 Forbidden`, or network/TLS failures **before SOAP parsing**.

**Layer 2 — SOAP/message:** Spring-WS dispatching and WSS4J verify `wsse:Security`, XML Signatures, Timestamps, encryption, and signed XML parts. A valid HTTP bearer token **does not make a SOAP signature valid** when the contract mandates both.

**Layer 3 — business:** `GetOrder` may only read orders within the caller's tenant, `CancelOrder` requires a cancellation role, and `SubmitDocument` enforces quotas and file checks. URL authorization cannot guess `orderId`/tenant or operation when multiple operations share one endpoint.

### 2.1. HTTP Identity vs. WS-Security Identity

A request may carry:

```http
POST /ws/orders HTTP/1.1
Host: soap.example.test
Authorization: Bearer eyJ...
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
```

alongside `wsse:Security` in the SOAP Header. Define explicitly:

- Who issues and verifies the bearer token (issuer, audience, expiry, signature)?
- Who issues the WS-Security token/signature, and which trust policy accepts it?
- When two identities exist, must they map to the **same partner/tenant**?
- Which principal is used at the service layer?
- Can one mechanism substitute for another under an **agreed profile**, or are both mandatory?

**Never** grab a self-declared raw SOAP Header and set `SecurityContextHolder` to an authenticated principal before WSS4J verifies it. Likewise, never treat a client-sent `X-User` header as mTLS proof.

## 3. How Does `MessageDispatcherServlet` Expose SOAP, WSDL, and XSD?

In Spring-WS, `MessageDispatcherServlet` is the HTTP-facing servlet. It handles SOAP requests and publishes contract definitions:

- A `WsdlDefinition` bean named `orders` is exposed by default at `orders.wsdl` under the servlet mapping.
- An `XsdSchema` bean named `orders-schema` can be served by the servlet at `orders-schema.xsd` when exposed in the context.
- `DefaultWsdl11Definition` can generate WSDL from an `XsdSchema` using properties such as `portTypeName`, `locationUri`, and `targetNamespace`.
- `SimpleWsdl11Definition` can publish a static WSDL file.
- `WsdlDefinitionHandlerAdapter` and `XsdSchemaHandlerAdapter` serve resources when the servlet finds matching definitions.

The `MessageDispatcherServlet` 4.1.4 documentation describes `GET` handling for `.wsdl`/`.xsd` resources. This is **how the Servlet publishes resources**, not an automatic security policy.

### 3.1. Contract-First Servlet Mapping Example

```java
package com.example.orders.configuration;

import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
public class SoapServletConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(
                    ApplicationContext applicationContext) {

        MessageDispatcherServlet servlet =
                new MessageDispatcherServlet();

        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(true);

        return new ServletRegistrationBean<>(
                servlet, "/ws/*");
    }
}
```

With mapping `/ws/*`, a WSDL bean named `orders` gets a URL like `/ws/orders.wsdl` relative to the context path; the actual SOAP endpoint URL may be `/ws/orders` per the contract's `locationUri`. A Spring-WS `@Endpoint` is selected via `@PayloadRoot`/`@SoapAction`, **not** because a Java method maps to an HTTP path like Spring MVC `@PostMapping`.

**Boot/version note:** if Spring Boot Web Services auto-configuration already registers the servlet, do not register a duplicate servlet without verifying routes. Check `spring.webservices.path`/custom servlet registrations in your project and test the live URLs.

### 3.2. WSDL Bean and XSD Bean

```java
package com.example.orders.configuration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.XsdSchema;
import org.springframework.xml.xsd.SimpleXsdSchema;

@Configuration
public class OrdersContractConfiguration {

    @Bean(name = "orders-schema")
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders-v1.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersDefinition(
            XsdSchema ordersSchema) {

        DefaultWsdl11Definition definition =
                new DefaultWsdl11Definition();

        definition.setPortTypeName("OrdersPort");
        definition.setLocationUri("/ws/orders");
        definition.setTargetNamespace("urn:example:orders:v1");
        definition.setSchema(ordersSchema);

        return definition;
    }
}
```

This example assumes `xsd/orders-v1.xsd` exists and defines the contract-first request/response elements. How `orders-schema.xsd` behaves in WSDL/XSD imports must be tested against the real generated WSDL: URLs and how schemas are embedded or referenced vary by generator, schema collection, and transformation settings.

### 3.3. External Paths Need Not Match Internal Servlet Paths

Suppose a reverse proxy exposes `https://partner.example.test/api/soap/orders` while upstream receives `http://orders-service:8080/ws/orders`. Security matchers running inside the servlet container typically see the **internal path** after proxy rewriting. A rule matching only the external prefix `/api/soap/**` will miss `/ws/**`.

Map out **external URL → ingress rewrite → context path → servlet mapping → Spring Security matcher → Spring-WS operation** and test the actual path. Never guess from API docs alone without inspecting real request attributes.

## 4. Classifying Resources by Publication Purpose

A sound security profile defines explicit policies for each group.

| Group | Example | Recommended Default Policy |
| --- | --- | --- |
| SOAP production operation | `POST /ws/orders` | Authenticated partner + `soap.invoke` scope + WSS4J/business authz per contract. |
| Approved public WSDL | `GET /ws/orders.wsdl` | Public **only after** reviewing content/URIs, adding rate limits, and accepting disclosure. |
| Partner-only WSDL | `GET /ws/orders.wsdl` | `contract.read` scope or private network/mTLS; avoid reusing the invoke scope by default. |
| WSDL-imported XSD | `GET /ws/orders-schema.xsd` | Same policy as WSDL; verify the full dependency closure. |
| Private contract artifact | WSDL/XSD files distributed via CI/artifact repository | Do not publish over runtime HTTP unless needed. |
| Health probe | `GET /actuator/health` or health groups | Expose minimal status only, limit details; network probes may require anonymous access. |
| Metrics | `GET /actuator/prometheus` | Internal network + monitoring credentials/authority. |
| Diagnostics | `/actuator/heapdump`, `/actuator/env`, `/actuator/loggers` | Disabled by default, or break-glass ops-only. |
| Admin operation | `POST /internal/admin/reprocess` | Auth + dedicated role/authority, CSRF if browser session, audit + MFA per policy. |
| Any non-contract URL | `/**` | **Deny by default** or 404 at ingress; no "public fallback." |

### 4.1. WSDL Is Not Always Secret, Yet It Still Discloses Information

WSDL and XSD are used to generate clients, so some organizations publish them publicly. Still, contracts can reveal:

- Sensitive operation lists like `CancelOrder` or `ExportCustomers`.
- Business structures, field names, and legacy supported versions.
- Internal host URLs inside `soap:address location` or `schemaLocation`.
- Namespaces or naming revealing products, tenants, or environments.
- WS-Policy/security assertions showing attackers exact token formats and algorithms.

**Making WSDL public is an intentional reviewed decision**, not an accidental side effect of `permitAll("/ws/**")`.

### 4.2. Three Contract Publication Models

**A. Public contract:** WSDL/XSD scrubbed of internal details, stable, rate-limited, suitable for public APIs. SOAP POST still requires authentication and authorization.

**B. Partner-only contract:** `GET` WSDL/XSD requires OAuth2 client credentials, mTLS, or allowed networks. Onboarding tools must send credentials when fetching the WSDL **and every XSD import**.

**C. Offline/private contract:** WSDL/XSD distributed via a controlled artifact repository or CI portal; nothing exposed over runtime HTTP. If the servlet auto-exposes `WsdlDefinition` beans, block them at the filter/gateway or avoid registering unnecessary publication beans/servlets. Classpath files are not automatically public, yet endpoint publication can make them reachable.

### 4.3. Practical Rules for XSDs

A WSDL may contain:

```xml
<xs:import
    namespace="urn:example:orders:common"
    schemaLocation="common.xsd"/>
```

If a partner can fetch the WSDL but `GET /ws/common.xsd` returns 403, code generation fails. Conversely, opening wildcard `GET /ws/**` as a "fix" can expose unintended URLs.

Enumerate the full **dependency closure**—the WSDL, imported WSDLs, XSD imports/includes/redefines, and required resource aliases—and apply a consistent policy to those **verified paths**. When schemas reside externally, restrict outbound resolvers to approved sources to prevent SSRF.

## 5. Spring Security Filter Chains Run Before the SOAP Dispatcher

`SecurityFilterChain` is a set of servlet filters applied to a subset of HTTP requests. `FilterChainProxy` picks the **first matching chain** in configured order. Two concepts are often confused:

- `http.securityMatcher(...)`: decides **whether a request enters this `SecurityFilterChain`**.
- `authorizeHttpRequests(...).requestMatchers(...)`: decides **authorization rules inside the selected chain**.

If you define only one chain with `securityMatcher("/ws/**")` and no chains covering `/admin/**` or `/actuator/**`, other requests may **bypass Spring Security altogether**. Always define a catch-all chain or a default chain covering all paths.

### 5.1. Example Multi-Chain Ordering

```text
@Order(1) Actuator-specific chain
    matches only Actuator HTTP endpoints

@Order(2) SOAP/contract chain
    matches /ws/**

@Order(99) Catch-all chain
    anyRequest().denyAll()
```

This structure fits when each surface uses a different authentication mechanism. When all routes share identical OAuth2 JWT and session policies, **one chain** with distinct `requestMatchers` and `anyRequest().denyAll()` is often easier to maintain.

### 5.2. Trap: "`requestMatchers` Never Applies Because the Chain Didn't Match"

Misintended snippet:

```java
http.securityMatcher("/ws/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/admin/**").hasRole("OPS")
        .anyRequest().authenticated());
```

The `/admin/**` rule inside this chain **never executes for admin**, because `/admin/**` requests do not match `securityMatcher("/ws/**")`. Without another chain, admin traffic goes unprotected by Spring Security.

### 5.3. Do Not Use `web.ignoring()` Carelessly

`web.ignoring().requestMatchers("/ws/*.wsdl")` bypasses the **entire Security `FilterChain`** for that request: not just authorization, but also security context setup and defensive filters. To expose WSDL intentionally, prefer `permitAll()` **inside the chain** scoped to the exact URL and method; never open `/ws/**` or bypass security filters altogether.

## 6. Matchers Must Account for Context Path, Servlet Path, and Multiple Servlets

This is a frequent integration pitfall when Spring-WS's `MessageDispatcherServlet` runs alongside Spring MVC's `DispatcherServlet`:

- `contextPath`: WAR deployment prefix or `server.servlet.context-path`, e.g., `/erp`.
- `servletPath`: servlet mount path, e.g., `/ws` for mapping `/ws/*`.
- `pathInfo`: segment after the servlet mapping, e.g., `/orders.wsdl`.
- `requestURI`: may be `/erp/ws/orders.wsdl`.
- `external URL`: may include an extra reverse proxy prefix, host, and HTTPS.

### 6.1. Illustrative Table

| Component | Value |
| --- | --- |
| External URL | `https://api.example.test/integrations/soap/orders.wsdl` |
| Gateway rewrite | `/integrations/soap/*` → `/erp/ws/*` or matching internal prefix |
| Servlet context path | `/erp` |
| Servlet mapping | `/ws/*` |
| `servletPath`/`pathInfo` (per container mapping) | `/ws` + `/orders.wsdl` |
| Matching security pattern after context path | `/ws/orders.wsdl` |
| Spring-WS WSDL bean | `orders` |

This table is illustrative; **inspect real request attributes** rather than assuming gateway rewrites behave identically across servlet containers.

### 6.2. `PathPatternRequestMatcher` in Spring Security 6.5+

Recent Spring Security documentation favors `PathPatternRequestMatcher` over `MvcRequestMatcher`/`AntPathRequestMatcher`, which were deprecated in recent releases. The matcher evaluates paths **excluding the context path**; `Builder.basePath("/ws")` separates the servlet prefix from subpaths.

```java
import static org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher.withDefaults;

import org.springframework.http.HttpMethod;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;

PathPatternRequestMatcher.Builder ws = withDefaults()
        .basePath("/ws");

var wsdl = ws.matcher(HttpMethod.GET, "/orders.wsdl");
var xsd = ws.matcher(HttpMethod.GET, "/orders-schema.xsd");
var soap = ws.matcher(HttpMethod.POST, "/orders");
```

**This snippet illustrates syntax**, not a standalone Java file: imports are shown on single lines for easy copying. The full security chain configuration appears in section 7.

With Spring Security 6.5+ and `PathPatternRequestMatcher`, ensure `basePath` aligns with the path after context path; never set `basePath("/ws")` and also prefix sub-matchers with `/ws/orders`, which duplicates the segment.

### 6.3. Older Versions and MVC Matchers

On Spring Security 6.0–6.4, `MvcRequestMatcher`/`AntPathRequestMatcher` may be appropriate depending on mappings—never copy 6.5 code into releases lacking those classes. `MvcRequestMatcher` relies on Spring MVC's `HandlerMappingIntrospector` and requires distinguishing multiple servlets and setting the servlet path accurately. If auto-detection is ambiguous, **pick an explicit `RequestMatcher` for your exact version**, inspect `servletPath`/`pathInfo`, and test real requests.

Do not rely blindly on `requestMatchers(String...)` in complex multi-servlet apps without knowing which matcher Spring Security picks at runtime.
## 7. Configuring Three Resource-Scoped `SecurityFilterChain` Beans

The following example assumes **Spring Boot 3.x + Spring Security 6.5+ + Spring-WS 4.x**, `MessageDispatcherServlet` at `/ws/*`, an OAuth2 JWT resource server for machine-to-machine APIs, and Actuator in the same servlet application context. All rules are **illustrative profiles**, providing no real issuer, JWT decoder, or client credentials.

Chosen policy:

- SOAP and WSDL/XSD: one chain on `/ws/**`, stateless JWT, authorized by `SCOPE_...`.
- Actuator: chain matching Actuator HTTP endpoints, exposing minimal health info, restricting metrics to monitoring, and denying all other Actuator endpoints.
- Catch-all: admin **machine API** requires its own authority; all other URLs denied.
- CSRF ignored **only for cookie-free M2M endpoints** in their respective chains. If admin is a cookie-based UI, keep a separate config preserving CSRF (section 11).

### 7.1. `SecurityConfiguration.java`

```java
package com.example.orders.configuration;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;

@Configuration
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorChain(HttpSecurity http)
            throws Exception {

        http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(auth -> auth
                // Health information/health groups must be restricted separately.
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .requestMatchers(EndpointRequest.to("prometheus"))
                    .hasAuthority("SCOPE_metrics.read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain soapAndContractChain(HttpSecurity http)
            throws Exception {

        PathPatternRequestMatcher.Builder paths =
                PathPatternRequestMatcher.withDefaults();

        PathPatternRequestMatcher.Builder ws =
                PathPatternRequestMatcher.withDefaults()
                    .basePath("/ws");

        var soapSurface = paths.matcher("/ws/**");
        var callSoap = ws.matcher(HttpMethod.POST, "/orders");
        var ordersWsdl = ws.matcher(HttpMethod.GET, "/orders.wsdl");
        var ordersSchema =
                ws.matcher(HttpMethod.GET, "/orders-schema.xsd");
        var sharedSchema =
                ws.matcher(HttpMethod.GET, "/common.xsd");

        http
            .securityMatcher(soapSurface)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(ordersWsdl, ordersSchema, sharedSchema)
                    .hasAuthority("SCOPE_contract.read")
                .requestMatchers(callSoap)
                    .hasAuthority("SCOPE_soap.invoke")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Strictly for cookie-free M2M SOAP using Bearer tokens.
            // Requests not matching POST /ws/orders are already denied.
            .csrf(csrf -> csrf.ignoringRequestMatchers(callSoap));

        return http.build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain adminAndDefaultChain(HttpSecurity http)
            throws Exception {

        var paths = PathPatternRequestMatcher.withDefaults();
        var adminApi = paths.matcher("/internal/admin/**");

        http
            // No securityMatcher: final chain covers all remaining URLs.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(adminApi)
                    .hasAuthority("SCOPE_platform.admin")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // ONLY for cookie-free JWT admin machine APIs.
            .csrf(csrf -> csrf.ignoringRequestMatchers(adminApi));

        return http.build();
    }
}
```

### 7.2. Security Rationale

**SOAP chain** uses `securityMatcher("/ws/**")`, so any `GET`, `POST`, or unknown URL under `/ws` enters **one protected chain**. Inside, only four approved request types (`POST /ws/orders` and three contract read paths) receive matching authorities; everything else is denied. **Never use `permitAll("/ws/**")`**.

**Actuator chain** matches Actuator endpoints with `EndpointRequest` rather than hard-coding `/actuator/**`, which breaks if the base path changes. `health permitAll` fits load-balancer probes, yet responses must still minimize details and ingress exposure; never expose `env`/`heapdump` publicly. When management runs on a **separate port/context**, verify how `SecurityFilterChain` is built in the management context and configure appropriate protection for that port.

**Catch-all chain** omits `securityMatcher`, capturing every URL unmatched by the preceding two chains. Here, only the admin **machine-to-machine API** is authorized via JWT authority; everything else is denied—including any newly added unmapped SOAP URL or accidentally added admin UI.

### 7.3. If Your Project Does Not Use Spring Boot Actuator

`EndpointRequest` belongs to Spring Boot Actuator. If your project lacks the Actuator dependency, **do not copy these Actuator imports/chains**; keep policies for API/SOAP and a catch-all with appropriate matchers. Never add Actuator solely to satisfy a matcher.

### 7.4. Role of `jwt` and `SCOPE_...`

The example requires an OAuth2 JWT resource server configured with a valid issuer/JWK/trust setup:

```properties
# Illustrative only, not a real issuer:
spring.security.oauth2.resourceserver.jwt.issuer-uri=https://idp.example.test/realms/partners
```

Spring Security maps OAuth2 scopes into `SCOPE_<scope>` authorities by default via `JwtGrantedAuthoritiesConverter`. If your organization uses a `roles` claim or a custom converter, verify the actual generated authorities.

Checking signature validity alone is **not enough**; SOAP integrations also require:

- Token issuer and audience matching this API.
- Expiry/`nbf` and clock skew policies.
- Scopes aligned to operations/tenants.
- IdP key rotation/revocation handling.
- Identity binding with mTLS client certificates or WS-Security principals if combined.
- Rate limits and business authorization at the service layer.

### 7.5. If the WSDL Is Published Publicly

Update only the three approved contract matchers:

```java
.requestMatchers(ordersWsdl, ordersSchema, sharedSchema)
    .permitAll()
```

Keep `POST` SOAP requiring `SCOPE_soap.invoke`, keep `anyRequest().denyAll()`, and verify WSDL/XSD leak no internal details before publishing. Making contracts public is a product/security review decision, not a "fix" for an onboarding tool that lacks Bearer support.

### 7.6. Blocking Wrong HTTP Methods and HEAD

The `RequestMatcher` definitions above permit only `GET` for contracts and `POST` for SOAP. That means:

- `POST /ws/orders.wsdl` is denied.
- `GET /ws/orders` is denied.
- `PUT /ws/orders`, `TRACE`, `DELETE`, and `PATCH` are denied.
- `HEAD /ws/orders.wsdl` is not allowed unless explicitly declared.

If tooling needs `HEAD` for contracts, add `ws.matcher(HttpMethod.HEAD, "/orders.wsdl")` with the **same contract policy** and test the servlet/response behavior. Never open all HTTP methods on `/ws/**` just to appease a tool.

### 7.7. Limitations of This Example

These snippets assume `/ws/orders.wsdl`/`orders-schema.xsd`/`common.xsd` exist; they only resolve when beans/routing are configured and XSD imports match. JWT issuance/issuers, WSS4J security, admin controllers, auditing, and gateway policies are omitted. This is a **learning security-routing skeleton**, not a full production setup. Test against real HTTP runtime and your exact Spring Security version.

## 8. Spring Security and Spring-WS Enforce Authorization at Different Layers

Suppose `POST /ws/orders` is a single HTTP endpoint serving multiple SOAP operations:

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-42</ord:orderId>
</ord:GetOrderRequest>
```

```xml
<ord:CancelOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-42</ord:orderId>
</ord:CancelOrderRequest>
```

Both hit the **exact same HTTP path**, yet require different permissions: `order:read` vs. `order:cancel`.

### 8.1. Why Not Rely Solely on `hasAuthority("SCOPE_soap.invoke")`?

HTTP filters see URL, method, and identity, yet cannot automatically inspect the SOAP Body, signed XML parts, WS-Security principals, or order tenant. `SOAPAction` is a client-supplied string; `@PayloadRoot` identifies the operation, yet **never authorizes the caller**.

Therefore you need:

1. HTTP authentication + coarse URL permission `SCOPE_soap.invoke`.
2. WSS4J request signature/token validation when required by profile.
3. Operation resolution by QName and `SOAPAction`/WS-Addressing consistency checks per contract.
4. Business authorization by operation, authenticated principal, tenant, and resource.
5. Blocking the application service from running until validation and authorization pass.

### 8.2. `@PreAuthorize` at the Application Service

Enable method security via `@EnableMethodSecurity` for Spring-managed services. Example service taking a trusted principal/domain authorization:

```java
package com.example.orders.service;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {

    private final OrderRepository repository;

    public OrderCommandService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    @PreAuthorize("hasAuthority('SCOPE_order.cancel')")
    public void cancel(String orderId, String tenantId) {
        // Must explicitly verify permission on this tenant/order
        // using the authenticated principal or AuthorizationService.
        repository.cancelIfOwnedByTenant(orderId, tenantId);
    }
}
```

`OrderRepository` and business methods here are application abstractions. `@PreAuthorize` executes only when method security is enabled and calls go through the Spring proxy (avoiding self-invocation). `tenantId` must come from the authenticated and verified caller context, **never blindly trusted** from the SOAP Body. This snippet omits full tenant/resource authorization—add real business policies.

### 8.3. Enabling Method Security Explicitly

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

If WSS4J—not HTTP OAuth2 JWT—provides identity, design how to **populate the verified identity into `SecurityContext`** or pass an immutable `VerifiedCaller` into services. Spring-WS/WSS4J does not automatically guarantee every `wsse:UsernameToken` becomes the `Authentication` type expected by `@PreAuthorize`.

**Never** construct `UsernamePasswordAuthenticationToken.authenticated(...)` from a raw, unvalidated UsernameToken.

### 8.4. When Two Identities Coexist

A strict B2B design might enforce:

```text
JWT client_id == authenticated WS-Security partner alias
JWT tenant scope contains requested tenant
WSS4J signed SOAP Body contains same tenant identifier
Method-level check verifies order belongs to tenant
```

This is an application constraint; neither Spring Security nor WSS4J performs this reconciliation automatically. On mismatch, **reject** per security policy rather than picking one arbitrarily.

## 9. CSRF: M2M SOAP vs. Cookie-Based Admin UIs

Spring Security enables CSRF protection by default for state-changing requests. For machine-to-machine SOAP clients authenticating via Bearer tokens in `Authorization` headers without browser cookies/HTTP sessions as ambient credentials, many systems **exempt the exact SOAP POST URL from CSRF**.

### 9.1. Scoping CSRF Exemptions Precisely

In the SOAP chain from section 7:

```java
.csrf(csrf -> csrf.ignoringRequestMatchers(callSoap))
```

This **does not disable CSRF application-wide**. If an `/admin/**` UI uses `formLogin`/session cookies, that UI must preserve CSRF protection on `POST`, `PUT`, `DELETE`, etc., per Spring Security.

### 9.2. Conditions for Applying Exemption

Exempt SOAP M2M from CSRF only when:

- Clients never rely on cookies/ambient browser auth to authenticate POSTs.
- JWT, mTLS, HMAC, or WS-Security identities are strictly enforced per policy.
- No fallback to form login/session cookies exists on that route.
- `permitAll()` is never used in place of token validation.
- Cross-origin browser calls lacking a bearer token receive `401/403`.

If browsers call the SOAP endpoint using session cookies, **do not mechanically copy CSRF exemption**. Require CSRF tokens or use non-ambient authentication.

### 9.3. Admin Machine APIs and Admin UIs Are Different

In section 7, `/internal/admin/**` is a **stateless bearer-only API**, making a targeted CSRF exemption acceptable under policy. If it is a human-operated browser UI, split the URL/chain and use session/OIDC login with `csrf` enabled. Pair with MFA, auditing, rate limits, clickjacking headers, cookie flags, `SameSite`, and session-fixation protections.

**Never share one "admin URL" rule assuming browsers and machine clients face the same threat model.**
## 10. Authorizing WSDL and XSD Across the Contract Lifecycle

Allowing `GET /ws/orders.wsdl` is insufficient if client generators need to fetch imported files.

### 10.1. Capturing the Dependency Closure

A WSDL 1.1 document may contain:

```xml
<wsdl:types>
  <xs:schema
      xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:import
        namespace="urn:example:orders:common"
        schemaLocation="common.xsd"/>
  </xs:schema>
</wsdl:types>
```

When tooling reads `/ws/orders.wsdl`, it may subsequently request `/ws/common.xsd`. If it sends a Bearer token for the WSDL fetch yet omits it on XSD imports, codegen fails with `401/403`. Solutions:

- Enumerate every import/include and **test** from the external base URL.
- Configure client tooling to send properly scoped credentials to trusted URLs.
- Never forward Bearer tokens to arbitrary **third-party external schema URLs**.
- For public contracts, publish the **entire approved closure**, without opening all of `/ws/**`.
- Version WSDLs/XSDs and prevent `schemaLocation` from pointing to `localhost` or internal DNS.

### 10.2. Rules for Contract Updates Without Opening Wildcards

When adding `orders-v2.wsdl`, `orders-v2.xsd`, or `common-v2.xsd`:

1. Review contract/PII changes and schemas.
2. Add explicit URL policy rules with exact methods and authorities.
3. Run client code-generation tests against the published environment.
4. Verify authorized GETs succeed while anonymous/under-privileged callers are blocked.
5. Retain or retire older contract versions per partner compatibility plans.
6. Update gateway allowlists and audit logs.

Never add `GET /ws/** permitAll` merely because listing schema URLs takes effort.

### 10.3. `GET ?wsdl` Is Not Automatically Identical to `GET orders.wsdl`

Some SOAP stacks serve contracts via `?wsdl`, `?xsd=1`, or dynamically generated URLs. Spring-WS `MessageDispatcherServlet` usually exposes bean definitions as `orders.wsdl`; never assume query variants work or share identical security rules.

**Important:** HTTP path matchers usually **ignore query strings**. If your application mounts a custom servlet/controller handling `?wsdl`, write an exact path/controller rule or a conditional `RequestMatcher` rather than loosening rules based on easily bypassed query parameters.

## 11. Protecting Admin Pages With Separate Sessions/SSO

Human-facing admin UIs require different controls from M2M SOAP:

- OIDC/OAuth2 login or enterprise SSO.
- MFA, session inactivity timeouts, secure cookies, and logout.
- CSRF protection on state-changing HTTP operations.
- Granular authorities: `ROLE_SUPPORT_READ`, `ROLE_OPERATIONS`, `ROLE_SECURITY_ADMIN`.
- Approvals/audits for actions affecting documents, transactions, keys, or client credentials.
- Never expose `Actuator/env`/`heapdump` to read-only support roles.
- Response security headers and cache disabling for admin views.

### 11.1. Splitting Security Chains by Surface

A clean layout might use:

```text
@Order(1) /actuator/...: monitoring/service-mesh auth
@Order(2) /ws/...: bearer JWT, SOAP role, CSRF ignore only for M2M
@Order(3) /admin/...: OIDC/session login, CSRF enabled
@Order(99) catch-all: denyAll
```

For logins to work, the admin chain must also cover **OAuth2 authorization callbacks**, login pages, logout, CSS assets, and related URLs per actual paths. Putting `securityMatcher("/admin/**")` with `oauth2Login()` while the catch-all blocks `/login/oauth2/code/**` breaks login. Design complete chains/callbacks per SSO provider; section 7 intentionally treats `/internal/admin/**` as a **JWT-only machine API**, not a UI.

### 11.2. High-Risk Admin Actions

`POST /internal/admin/reprocess` or `DELETE /internal/admin/jobs/{id}` must not rely solely on HTTP roles. Enforce permissions on the **job, tenant, and data**, execution caps, idempotency, principal auditing, justification fields, and rollback/reconciliation.

### 11.3. Network-Layer Blocking for Admin Is an Extra Layer

Where possible, bind admin surfaces to internal hosts/ports, private networks, VPN/ZTNA, mTLS, or bastions. Still, **private networks do not replace application authentication and authorization**. Test from the public Internet that admin endpoints remain unreachable even if someone guesses the exact URL.
## 12. Actuator, Metrics, Heapdumps, and Operational Configuration

Spring Boot Actuator provides HTTP endpoints for observability and operations. Adding `spring-boot-starter-actuator` does not make those endpoints internal-only or automatically safe in every deployment.

### 12.1. Minimal Exposure Configuration

Illustrative example:

```properties
# Never put "*" in production just for debugging convenience.
management.endpoints.web.exposure.include=health,info,prometheus
management.endpoint.health.show-details=when_authorized
management.endpoint.health.roles=OPS_HEALTH
```

With this setup:

- `/actuator/health` can serve probes, yet **must not expose sensitive details publicly**.
- `/actuator/info`, if exposed, must be reviewed: build metadata, commits, or hostnames can leak internals.
- `/actuator/prometheus` belongs to authenticated monitoring or isolated network segments, not open public access.
- Endpoints like `env`, `configprops`, `heapdump`, `threaddump`, `logfile`, `mappings`, `loggers`, and `shutdown` **should remain unexposed unless explicitly required**.

**Critical Spring Boot pitfall:** once an application defines **any custom `SecurityFilterChain` bean**, Boot **backs off its automatic Actuator security configuration**, handing full control to your rules. Always test Actuator endpoints after adding a custom SOAP security chain.

### 12.2. Exposing the Right HTTP Endpoints Alone Is Insufficient

`management.endpoints.web.exposure.include` controls which Actuator endpoints exist over HTTP; `SecurityFilterChain` controls who can call them. Align both layers:

- **Do not expose** unneeded endpoints.
- Restrict exposed endpoints to exact authorized callers.
- Add network ACLs, mTLS/service mesh, and monitoring credentials.
- Apply request/response size limits, rate limits, and auditing on mutating endpoints.
- Never enable sensitive Actuator endpoints in staging/production assuming `denyAll` is your sole defense.

### 12.3. Running Management on a Separate Port

You can configure:

```properties
management.server.port=9090
management.endpoints.web.base-path=/actuator
```

Those are **example port/path values**—port 9090 is not magically secure. When management runs in a separate management context, inspect the actual `SecurityFilterChain` active in that context, network routes, Docker/Kubernetes `Service`/`Ingress`/`NetworkPolicy`, and authentication behavior. **Another port does not equal extra security.**

If Kubernetes probes require unauthenticated health checks, expose minimal liveness/readiness probes over controlled routes/ports—never `permitAll("/actuator/**")`.

### 12.4. Why `EndpointRequest` Helps

Spring Boot provides `EndpointRequest.toAnyEndpoint()` and `EndpointRequest.to("health")` to match whichever Actuator HTTP endpoints Boot registers rather than hard-coding `/actuator/**`. This avoids drift if the base path changes, though it **does not replace** exposure limits, port/context separation, and security policies.

## 13. HTTP 401/403, SOAP Faults, and Controlling Error Disclosure

Spring Security's HTTP filter chain runs **before** the Spring-WS SOAP dispatcher. Failures occur at distinct stages:

| Scenario | Typical Status / Behavior | SOAP Fault Present? |
| --- | --- | --- |
| Missing/invalid JWT, unauthenticated | HTTP `401` from authentication entry point. | Usually no; request never entered Spring-WS. |
| Valid JWT missing `SCOPE_soap.invoke` | HTTP `403` or policy denial. | Usually no. |
| `GET /ws/orders` not allowlisted | `403` or chain denial. | Not a business SOAP error. |
| `GET /ws/unknown.wsdl` | Default deny, likely `403`; `404` if unmapped/blocked at edge. | No. |
| Invalid WSS4J signature after HTTP auth | Security SOAP Fault/rejection per interceptor/profile. | Possible, if pipeline can build a Fault. |
| Wrong SOAP payload QName | SOAP dispatch/endpoint mapping error or Fault. | Depends on SOAP pipeline. |
| XSD validation failure | SOAP Fault/validation error if interceptor/resolver handles it. | Possible. |
| `OrderNotFoundException` after authz | Typed business SOAP Fault per contract. | Yes, if resolver maps it. |
| Proxy HTTP 413 rejecting body | HTTP 413; connection may close. | Not necessarily. |
| TLS handshake failure | Network/TLS error before HTTP. | No. |

**401 vs. 403:** 401 signals missing/invalid authentication per HTTP scheme; 403 signals authorization/policy denial. Still, an anonymous request hitting `denyAll` may yield 401 or 403 depending on entry points and config. **Do not hard-code tests to a single status without checking your chain**, while always asserting the endpoint was never invoked.

### 13.1. Do Not Convert Every 401/403 Into an HTTP 200 SOAP Fault

Avoid writing a filter that does:

```text
Every HTTP 401/403
 → HTTP 200 + SOAP Fault (transport-level success)
```

Doing so breaks HTTP authentication semantics, causes bad client retries, and degrades gateway observability. SOAP clients should handle transport/authentication errors **separately** from SOAP Faults.

### 13.2. Never Leak Authentication Details in Errors

Never expose raw JWTs, private keys, Security Headers, certificate chains, truststore aliases, full exception messages, or tenant details inside HTTP errors or SOAP Faults. Log correlation IDs and normalized error categories internally; never log raw request bodies by default.

## 14. TLS/mTLS at the Gateway and Principals at the Application

B2B architectures often terminate TLS/mTLS at a load balancer, ingress controller, or service mesh. The application then sees HTTP traffic from the proxy rather than owning the original client's TLS session directly.

### 14.1. Never Trust Client-Supplied Headers

**Unsafe** example if the proxy fails to strip, sign, and control headers:

```http
X-Client-Cert: Subject=CN=TrustedPartner
X-Forwarded-User: internal-admin
X-Forwarded-Proto: https
```

Any client can send these HTTP headers unless the edge strips/overwrites them. Never turn them into an authenticated principal with a `OncePerRequestFilter` reading raw strings.

### 14.2. Two Safer Architectures

**A. End-to-end mTLS to the app:** Spring Security uses X.509 authentication/trust on a properly configured connector, checking certificate identity, issuer, key usage, revocation policies, and authorization mappings.

**B. mTLS at the gateway:** The gateway verifies certificates, connects to the backend solely over a trusted channel, **strips all client-supplied identity headers**, and forwards identity via a hop-verified mechanism (such as a short-lived signed service-to-service token with strict audience). The backend still enforces authorization and blocks direct network bypasses.

When combining JWT and mTLS, define explicit identity binding. Never treat holding any valid certificate as granting `ROLE_OPS` or `SCOPE_soap.invoke`.

### 14.3. WSDL Documents Must Advertise the Right Partner Address

`DefaultWsdl11Definition.setLocationUri("/ws/orders")` paired with `MessageDispatcherServlet.setTransformWsdlLocations(true)` rewrites URIs from the incoming request, which behind a reverse proxy relies on `Host`, forwarded headers, and servlet context.

**Risk:** trusting caller-supplied `Host`/`X-Forwarded-Host` values allows manipulating WSDL `soap:address location` (contract poisoning or internal leakage). Clients that fetch the WSDL and call the advertised address could be redirected to an unintended host.

Defenses:

- Advertise a **canonical external base URL** per profile/partner.
- Trust forwarded headers solely from **trusted proxies** that strip untrusted client headers.
- Enable `ForwardedHeaderFilter` or Boot's forwarding strategy **only when** topology demands it and network trust is established; never turn it on blindly.
- Test WSDL responses from external URLs, not just `localhost`.
- Never let `soap:address` emit `http://localhost`, private pod DNS, or plaintext HTTP in public WSDLs.
- Apply the same checks to XSD `schemaLocation` and WSDL imports.
- For multi-tenant hostnames, validate against a hostname allowlist from trusted routing rather than echoing arbitrary `Host` headers.

## 15. Blocking Shortcut Paths and URL Normalization Bugs

A sound policy prevents "matcher thought it matched, but another servlet handled the request."

### 15.1. Paths to Audit

| Category | Example | Question |
| --- | --- | --- |
| Prefix rewrite | External `/api/soap` → internal `/ws` | Which path does the chain match? |
| Context path | `/app/ws/orders` | Did the matcher duplicate `/app`? |
| Servlet mapping | `/ws/*` and `/api/*` | Does the app mount multiple servlets/`DispatcherServlet`s? |
| Encoded paths | `%2F`, `%2e`, double slashes | Do container/firewall normalize and reject properly? |
| HTTP methods | `HEAD`, `OPTIONS`, `TRACE`, `PUT` | Did rules accidentally open extra methods? |
| Trailing slash | `/ws/orders/` vs. `/ws/orders` | Does behavior match actual config? |
| Case sensitivity | `/WS/orders` vs. `/ws/orders` | Is path matching case-sensitive as intended? |
| Query variants | `/ws/orders?wsdl` | Does another handler publish WSDL via query strings? |
| Alternate connectors | Port 8080/9090, direct pod IP | Can callers bypass the gateway? |
| Forwarded headers | `X-Forwarded-Prefix`, `Host` | Who is allowed to determine external URIs? |

**Never write a second custom URL decoder to make authorization decisions.** Rely on updated servlet containers, Spring Security's HTTP firewall, and compatible request matchers; block ambiguous encodings/patterns at the edge.

### 15.2. `StrictHttpFirewall`

Spring Security uses `StrictHttpFirewall` to reject ambiguous or dangerous request targets. Never relax settings for encoded slashes, double slashes, semicolons, or arbitrary URL encodings just to make a test pass. Normalize contract URLs and test gateway, container, and security matchers together.

### 15.3. `FilterChainProxy` Leaves Gaps Without a Catch-All

A configuration having only:

```java
http.securityMatcher("/ws/**");
```

with no second chain leaves `/internal/admin/reprocess` outside Spring Security. That is why the **catch-all deny** in section 7 matters even for apps that "only do SOAP"—new paths from dependencies or frameworks can appear on upgrades.

## 16. WSDL/XSD and Developer Tool Access

A client generator, IDE, or `wsimport` may not know how to attach bearer tokens when fetching sub-resources. That is an **onboarding tooling issue**, not automatically a reason to make WSDLs public.

### 16.1. Proper Ways to Support Tooling

1. **Artifact bundle:** Publish reviewed, versioned WSDL/XSD bundles in an SSO-protected artifact repository/portal for offline codegen.
2. **Authenticated contract endpoint:** Instruct tooling to send bearer/mTLS credentials to approved contract/schema hosts.
3. **Public contract portal:** Host sanitized contract specs separately with internal addresses removed, decoupled from runtime endpoints.
4. **Development profile:** Allow anonymous GET locally/in sandboxes if appropriate, never copying that rule into production.

### 16.2. Separate Domain for Contract Distribution

Static WSDL/XSD files can live on a dedicated domain such as `contracts.example.test` while the SOAP runtime stays on `soap.example.test`. Benefits:

- Shrinks public runtime attack surface.
- Enables versioned static artifacts/caching, offloading traffic from SOAP servers.
- Separates contract review and publication pipelines.
- Keeps runtime URL/mTLS/bearer token policies independent.

Still verify `soap:address` inside distributed WSDLs points to the right environment's SOAP endpoint rather than staging, `localhost`, or an attacker-controlled host.

### 16.3. XSD Import Cycles, External URLs, and SSRF

Codegen tools can recursively fetch imports. When `schemaLocation` points to network URLs:

- Never automatically forward tokens to other hosts.
- Use XML catalogs or resolver allowlists.
- Block `file://`, internal addresses, and unauthorized external DTD/entity resolution.
- Keep WSDL/XSD versions compatible with your XJC/JAXB runtime.
- Ensure CI scripts never leak tokens or credentialed URLs into build logs/artifacts.

## 17. CORS and SOAP APIs

Enterprise SOAP calls usually originate from backends; CORS is a **browser** policy, not a SOAP client authentication mechanism. Adding `Access-Control-Allow-Origin: *` does not turn a SOAP endpoint into a "public authenticated API," yet it permits scripts on other origins to read responses when browser/cookie conditions align.

### 17.1. When Is CORS Needed?

If an SPA/browser genuinely calls the SOAP endpoint, `OPTIONS` preflights may occur due to `Authorization`/`Content-Type`. Then configure:

- Managed-domain origin allowlist.
- Minimal allowed methods/headers.
- Explicit credentials policy; never use wildcard origins with credentials.
- CSRF protection if using cookie sessions.
- Never treat the `Origin` header as an authenticated identity.
- Test real responses and preflights through the gateway and browser.

### 17.2. When It Is Not Needed

For Java `WebServiceTemplate`, Apache HttpClient, or backend callers, **do not enable CORS** trying to fix `401` or `403`. Those errors come from authentication/authorization, unrelated to Same-Origin Policy.

## 18. HTTP Methods and Content Types Are Separate Policies

SOAP 1.1 typically sends:

```http
POST /ws/orders HTTP/1.1
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
Authorization: Bearer ...
```

SOAP 1.2 typically sends:

```http
POST /ws/orders HTTP/1.1
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1/GetOrder"
Authorization: Bearer ...
```

Both use `POST` per contract, so the same `HttpMethod.POST` matcher applies in the filter chain. However, `Content-Type` differs and the SOAP `MessageFactory` must match the binding.

### 18.1. Do Not Block SOAP 1.2 With an Overly Narrow 1.1 MIME Rule

If the system supports both SOAP 1.1 and SOAP 1.2, a gateway allowlist admitting only `text/xml` will return `415 Unsupported Media Type` on `application/soap+xml` before SOAP parsing. Set media-type rules per **contract**; if only SOAP 1.1 is supported, reject SOAP 1.2 intentionally.

### 18.2. HTTP Method Matching Does Not Authorize the Operation

`POST /ws/orders` can carry `GetOrder` or `CancelOrder`. Never use client-supplied `SOAPAction` to grant `order.cancel`. Verify payload QName, WS-Addressing Action, and signed parts, then enforce business permissions.

## 19. Request Limits, XXE, WS-Security, and Rate Limiting Remain Mandatory

Even a valid caller holding `SCOPE_soap.invoke` can send malformed or oversized XML. HTTP authentication does not stop OOMs, XML external entities, signature wrapping, or ZIP bombs.

### 19.1. Recommended Control Layers

| Layer | Controls |
| --- | --- |
| Gateway/connector | Max HTTP body, header sizes, timeouts, concurrency caps, rate limits/quotas. |
| Spring-WS message factory | Inbound SOAP message size limits per version; track security advisories/updates. |
| XML/SAAJ/JAXB | Disable DTD/XXE, entity expansion, and cap XML depth/attributes/nodes. |
| MIME/MTOM | Total package bytes, part counts, per-part bytes, and temp-storage quotas. |
| WSS4J | Validate Signatures, Timestamps, replay, certificate trust, and signed parts. |
| Business layer | Tenant/resource authorization, idempotency, transactions, file quarantine/scanning. |
| Observability | Correlation IDs, rejection-type metrics, never log secrets. |

### 19.2. Early Ordering Matters

If the WSS4J interceptor runs **after** the SOAP message factory parses the envelope, it cannot rescue a server that already OOMed parsing XML/MTOM. Enforce byte caps at the gateway/transport before the parser, and keep Spring-WS patched against current advisories.

### 19.3. Rate Limiting by Partner, Operation, and Tenant

Authenticated clients can still overload the server via accidental retry loops. Rate limits should consider:

- Authenticated client ID and trusted TLS/mTLS identity.
- Operation cost (`GetOrder` is cheap; MTOM `SubmitDocument` is heavy).
- Per-tenant quotas and concurrent upload slots.
- Request size budgets and response limits.
- Retry policies, backoff, circuit breakers, and idempotency keys.

Do not rely solely on IP when partners share NAT; never trust client-supplied `X-Client-Id` headers.

## 20. Authorization by Deployment Profile and Environment

Never share one `permitAll` profile across development, staging, and production.

| Surface | Local Dev | Staging | Production |
| --- | --- | --- | --- |
| SOAP POST | Test credentials or local mocked auth. | Realistic JWT/mTLS and WSS4J test identities. | Partner auth + business authz + quotas. |
| WSDL/XSD GET | May be locally public for IDE codegen. | Partner-only or artifact bundle. | Public/partner/offline **per security review**. |
| Health | Locally public, low detail. | Probe + monitoring network. | Probe-only exposure, minimal details. |
| Prometheus | Local dev observability convenience. | Monitoring identity/ACL. | Monitoring identity / private segment. |
| Env/configprops/heapdump | Only when actively debugging. | Not exposed by default. | Not exposed by default; break-glass only if truly required. |
| Admin POST | Local mock account with limited scope. | SSO/MFA/auditing, sandbox data. | SSO/MFA, separation of duties, approvals/audits. |
| Unknown paths | Deny. | Deny. | Deny. |

**Never honor `spring.profiles.active=dev` from a request header or cookie.** Active profiles are server deployment settings, never client inputs.

### 20.1. A Common Deployment Bug

Local dev runs with `server.servlet.context-path=/app` while production's gateway forwards to root, yet a security matcher hard-codes `/app/ws/**`. The policy silently stops matching. Test against each environment's actual **external URL and internal effective path**.

### 20.2. Additional Infrastructure Policies

- Ingress routes only explicitly allowed SOAP paths.
- Isolate admin hosts/ports and monitoring segments where possible.
- `NetworkPolicy`/firewalls block direct backend access.
- Enforce TLS policies and strip/control forwarded proxy headers.
- Keep secrets in a secret manager, never in WSDLs, `env` endpoints, or source repositories.
- Audit WSDL/XSD publication changes and admin route updates.
## 21. Sample Access Control Matrix by URL and HTTP Method

The following table applies section 7's policy to an OAuth2 JWT SOAP service. Status codes assume **properly configured chains**; requests passing HTTP authorization may still fail XML/SOAP checks downstream.

| ID | Method + URL | Caller | Expected HTTP Authorization Outcome |
| --- | --- | --- | --- |
| A | `GET /ws/orders.wsdl` | Anonymous | `401`; contract unpublished in partner-only profile. |
| B | `GET /ws/orders.wsdl` | JWT with `SCOPE_contract.read` | Passes filter; returns 200 WSDL if resource exists. |
| C | `GET /ws/orders.wsdl` | JWT with only `SCOPE_soap.invoke` | `403`. |
| D | `GET /ws/orders-schema.xsd` | Contract reader | Passes filter; serves XSD if published. |
| E | `GET /ws/common.xsd` | Contract reader | Passes filter; XSD import works. |
| F | `POST /ws/orders` | Anonymous | `401`; SOAP parser never runs. |
| G | `POST /ws/orders` | JWT with only `SCOPE_contract.read` | `403`; endpoint never invoked. |
| H | `POST /ws/orders` | JWT with `SCOPE_soap.invoke` | Passes HTTP filter; still needs WSS4J/business authorization. |
| I | `GET /ws/orders` | Invoke JWT | Denied due to wrong HTTP method. |
| J | `POST /ws/orders.wsdl` | Contract JWT | Denied due to wrong HTTP method. |
| K | `GET /ws/private.wsdl` | Contract JWT | Denied; URL not allowlisted. |
| L | `GET /ws/admin/config` | Invoke JWT | Denied; not allowlisted despite `/ws` prefix. |
| M | `HEAD /ws/orders.wsdl` | Contract reader | Denied unless HEAD is explicitly permitted per contract. |
| N | `GET /actuator/health` | Anonymous probe | Passes filter; minimal health info only. |
| O | `GET /actuator/prometheus` | Anonymous | `401` under this JWT profile. |
| P | `GET /actuator/prometheus` | JWT `SCOPE_metrics.read` | Passes filter if Actuator endpoint is exposed. |
| Q | `GET /actuator/env` | Monitoring/admin JWT | Denied; example does not permit this endpoint. |
| R | `POST /internal/admin/reprocess` | Admin-machine-scope JWT | Passes filter; business service still enforces resource authz/audit. |
| S | `POST /internal/admin/reprocess` | Invoke JWT | `403`. |
| T | `GET /unknown` | Any | Catch-all deny; never exposed due to missing chain. |

To avoid wrong expectations: if an admin/Actuator endpoint is **not registered/exposed**, the outcome may be `404` instead of `403`. That still fails closed at the resource surface, yet tests should verify **whether the route exists**.

### 21.1. Impact of Switching to Public WSDL

When a public profile is approved, row A (and its public XSD imports) shifts from 401 to 200. Rows F/G/H remain **unchanged** because publishing WSDL never grants permission to call SOAP operations.

## 22. Unit-Testing `PathPatternRequestMatcher` With Context/Servlet Paths

Matcher tests catch duplicated or missing prefixes when an app uses a context path with `MessageDispatcherServlet`. Still, matcher unit tests **do not replace** HTTP integration tests: they spin up no real servlet or gateway.

**`SoapPathMatcherTest.java`**:

```java
package com.example.orders.configuration;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;

class SoapPathMatcherTest {

    @Test
    void matchesWsdlUnderApplicationContext() {
        var contract = PathPatternRequestMatcher.withDefaults()
                .basePath("/ws")
                .matcher(HttpMethod.GET, "/orders.wsdl");

        MockHttpServletRequest request =
                new MockHttpServletRequest(
                        "GET", "/erp/ws/orders.wsdl");

        request.setContextPath("/erp");
        request.setServletPath("/ws");
        request.setPathInfo("/orders.wsdl");

        assertTrue(contract.matches(request));

        request.setMethod("POST");
        assertFalse(contract.matches(request));
    }

    @Test
    void doesNotConfuseSoapOperationAndWsdlPath() {
        var soapPost = PathPatternRequestMatcher.withDefaults()
                .basePath("/ws")
                .matcher(HttpMethod.POST, "/orders");

        MockHttpServletRequest request =
                new MockHttpServletRequest(
                        "GET", "/erp/ws/orders.wsdl");
        request.setContextPath("/erp");
        request.setServletPath("/ws");
        request.setPathInfo("/orders.wsdl");

        assertFalse(soapPost.matches(request));

        request.setMethod("POST");
        request.setRequestURI("/erp/ws/orders");
        request.setPathInfo("/orders");

        assertTrue(soapPost.matches(request));
    }
}
```

**Note:** Code targets Spring Security **6.5+**, Spring Test, and JUnit 5. Having chosen `basePath("/ws")`, sub-matchers **do not repeat `/ws`**. Outcomes depend on your active Spring Security matching rules; run against your real project BOM before production, especially with servlet mappings like `/*.wsdl` or reverse proxy rewrites.

### 22.1. Testing the Security Matcher Does Not Test Servlet Publication

`contract.matches(request)` can return `true` while `/ws/orders.wsdl` still returns 404 due to a missing `WsdlDefinition` bean or unpublished URL. Verify both **actual routing** and authorization.

### 22.2. Testing Exact Paths, Trailing Slashes, and Double Encoding

Add tests for:

- `/ws/orders` vs. `/ws/orders/`.
- `/ws/orders.wsdl` vs. `/ws/orders.wsdl/`.
- `/ws/%6frders.wsdl` or `/ws/%2e%2e/...` in authorized test environments.
- Context path `/erp` and rewritten external prefixes.
- HTTP `GET`/`HEAD`/`POST`/`OPTIONS`.

Never conclude encoded variants are "safe" solely because a unit matcher returns false; verify the full chain **gateway → container firewall → Spring Security → servlet**.

## 23. Real HTTP Integration Tests With a Test JWT Decoder

To test `SecurityFilterChain` running before `MessageDispatcherServlet`, use Spring Boot's embedded server on a **random local port**, a **test-only** mock JWT decoder, and WSDL/XSD beans in the test context.

### 23.1. `@SpringBootTest` + Test-Only `JwtDecoder`

The following example uses `TestRestTemplate` in Spring Boot 3.x. It illustrates **3 core cases**; your project must provide a test config actually exposing the WSDL at `/ws/orders.wsdl`.

**`SoapAccessHttpIT.java`**:

```java
package com.example.orders.configuration;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(SoapAccessHttpIT.TestJwtDecoderConfig.class)
class SoapAccessHttpIT {

    @Autowired
    TestRestTemplate rest;

    @Test
    void anonymousCannotReadPartnerOnlyWsdl() {
        ResponseEntity<String> result = rest.getForEntity(
                "/ws/orders.wsdl", String.class);

        assertEquals(HttpStatus.UNAUTHORIZED, result.getStatusCode());
    }

    @Test
    void contractScopeCanReadWsdl() {
        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth("contract-test-token");

        ResponseEntity<String> result = rest.exchange(
                "/ws/orders.wsdl",
                HttpMethod.GET,
                new HttpEntity<Void>(headers),
                String.class);

        assertEquals(HttpStatus.OK, result.getStatusCode());
        assertTrue(result.getBody().contains("definitions"));
    }

    @Test
    void soapInvokeScopeCannotReadContract() {
        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth("invoke-test-token");

        ResponseEntity<String> result = rest.exchange(
                "/ws/orders.wsdl",
                HttpMethod.GET,
                new HttpEntity<Void>(headers),
                String.class);

        assertEquals(HttpStatus.FORBIDDEN, result.getStatusCode());
    }

    @TestConfiguration
    static class TestJwtDecoderConfig {

        @Bean
        JwtDecoder jwtDecoder() {
            return token -> {
                String scope = switch (token) {
                    case "contract-test-token" -> "contract.read";
                    case "invoke-test-token" -> "soap.invoke";
                    case "ops-test-token" -> "platform.admin";
                    default -> throw new BadJwtException(
                            "Invalid test bearer token");
                };

                return Jwt.withTokenValue(token)
                        .header("alg", "RS256")
                        .subject("integration-test-only")
                        .claim("scope", scope)
                        .issuedAt(Instant.now().minusSeconds(60))
                        .expiresAt(Instant.now().plusSeconds(300))
                        .build();
            };
        }
    }
}
```

**Critical warning:** `TestJwtDecoderConfig` **intentionally accepts dummy token strings** strictly to test HTTP authorization; it is **not** a production implementation, **must never be imported/enabled in the main application**, and performs no cryptographic JWT signature/issuer/audience checks. For production security assurance, maintain separate tests using **real signed JWTs** and a mock IdP/JWKS test server verifying issuer, signature, expiry, audience, and rotation.

Getting `200` in the second test depends on the WSDL bean existing and serializing WSDL as expected. Adjust paths if Boot's default context path differs. If the main app already defines a `JwtDecoder`, manage bean overriding explicitly rather than silently creating two beans of the same type.

### 23.2. Additional Tests Needed

Supplementary tests should verify:

- `POST /ws/orders` missing token → HTTP 401 **before the SOAP parser**.
- `contract.read` scope cannot POST SOAP → 403.
- `soap.invoke` scope enters the SOAP pipeline, where signature/WSS4J/payload checks still run.
- `GET`/`HEAD`/`PUT` on the SOAP URL denied per method policy.
- `GET` on every XSD import with the right scope → succeeds.
- `GET` on non-allowlisted XSDs → denied.
- `/actuator/env` is neither public nor exposed.
- Admin scope cannot read orders without SOAP scope (per profile).
- Catch-all `SecurityFilterChain` never exposes new paths.
- Authentication errors produce clear HTTP responses without leaking tokens.

**Never** test only status 200 on SOAP POST with a bad payload; to prove SOAP operations run properly, send a **valid SOAP Envelope** conforming to XSD/WS-Security and assert application side effects/responses.

## 24. Testing at Ingress/Gateway and Partner Interoperability

Spring Security unit tests do not simulate your full network topology. A minimum deployment verification suite running **in an authorized environment** should verify:

1. From public Internet, test WSDL retrieval per profile (public/partner/private).
2. Test all `xs:import`/`xs:include` and WSDL imports from a partner machine/codegen tool.
3. Send SOAP POST without token → 401, endpoint never called.
4. Send token lacking scope → 403.
5. Send valid token with invalid WSS4J signature → SOAP security rejection, zero business side effects.
6. Send valid token/WSS4J lacking tenant permission → business authorization rejects.
7. Inspect `soap:address` in WSDL behind the reverse proxy—valid external URL only, no internal IPs.
8. Attempt spoofing `X-Forwarded-Host`, `X-Client-Cert`, and `X-User` from the client → zero privilege escalation or identity override.
9. Probe direct backend pod/NodePort/management ports from untrusted networks → blocked.
10. Test CORS preflight only if a browser SOAP client genuinely requires it; avoid unneeded wildcards.
11. Probe `HEAD`, `TRACE`, `PUT`, `GET` on SOAP URLs and `POST` on WSDL URLs → method policy holds.
12. Verify logs/metrics contain zero raw JWTs, WS-Security Headers, or customer data.
13. Verify public Actuator health hides details; Prometheus requires monitoring authority.
14. Verify admin actions are audited and protected appropriately for M2M vs. UI/SSO sessions.
15. Re-run whenever context path, servlet mapping, Spring Boot/Security versions, or security policies change.

### 24.1. Sample Manual Verification Commands

```bash
# Run only in an authorized test environment.
# $TOKEN must be a valid test token; never paste it into issues/chats/logs.
curl -i https://soap.example.test/ws/orders.wsdl

curl -i \
  -H "Authorization: Bearer $TOKEN" \
  https://soap.example.test/ws/orders.wsdl

curl -i -X GET \
  -H "Authorization: Bearer $TOKEN" \
  https://soap.example.test/ws/orders

curl -i -X POST \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1/GetOrder"' \
  --data-binary @valid-get-order-envelope.xml \
  https://soap.example.test/ws/orders
```

`valid-get-order-envelope.xml` is a **learner-prepared test file**, not generated by this lesson. URLs/IdPs are illustrative. Tokens on command lines can persist in shell history or process listings; follow your organization's secrets/test-credential procedures and keep shell tracing off.

### 24.2. When No SOAP Fault Is Returned

When Spring Security returns 401/403 **before the servlet**, clients must not expect an XML Fault. In `WebServiceTemplate`, distinguish:

```text
HTTP 401 → inspect credentials/token/issuer
HTTP 403 → inspect authority/scope/tenant/edge rules
SOAP Fault → request reached SOAP handling and failed at SOAP layer
TLS error → handshake/trust/protocol failure; no HTTP response
WSS4J validation error → message security layer
```

Never translate a 401 into `OrderNotFound` to bypass authentication handling. Client error handling must support each layer accurately.

## 25. Security Regression Test Matrix

| Test | Scenario | Outcome to Assert |
| --- | --- | --- |
| T01 | Anonymous GET partner-only WSDL | 401/blocked; WSDL not public. |
| T02 | Contract scope GET WSDL | 200 and matches contract per profile. |
| T03 | Invoke-only scope GET WSDL | 403. |
| T04 | Contract scope GET all XSD imports | Allowed; schemas valid. |
| T05 | Contract scope GET non-allowlisted XSD | Denied by default. |
| T06 | Anonymous POST SOAP | HTTP auth fails; endpoint never runs. |
| T07 | Contract-only scope POST SOAP | Denied; SOAP not processed. |
| T08 | Invoke scope POST SOAP valid XML/WS-Security | HTTP passes and SOAP executes per contract. |
| T09 | Invoke scope POST SOAP invalid WS-Security | Security rejection/Fault; zero domain side effects. |
| T10 | Invoke scope POST SOAP valid signature, wrong tenant | Business authorization rejects. |
| T11 | GET SOAP endpoint | Denied for wrong method. |
| T12 | POST WSDL/XSD | Denied for wrong method. |
| T13 | HEAD WSDL | Denied unless explicitly agreed. |
| T14 | Path traversal / encoded paths | Firewall/matcher blocks bypasses. |
| T15 | Changed context path / servlet path | Security rules still match actual URIs. |
| T16 | Reverse proxy prefix rewrite | External routes and internal matchers align. |
| T17 | Spoofed Host / `X-Forwarded-Host` | WSDL immune to host poisoning. |
| T18 | Spoofed `X-Client-Cert` / `X-User` | Never creates an authenticated principal. |
| T19 | Anonymous health probe | Sees minimal details per policy only. |
| T20 | Anonymous Prometheus | 401/blocked. |
| T21 | Monitoring credential Prometheus | Allowed per exposure/authority. |
| T22 | Actuator `env`/`configprops`/`heapdump` | Unexposed or denied even for standard ops scopes. |
| T23 | Admin machine call lacking admin scope | Denied; zero side effects. |
| T24 | Admin UI POST missing CSRF token | Denied in session-cookie profile. |
| T25 | M2M SOAP POST without CSRF, valid bearer | Not 403 **merely for missing CSRF**; still enforces authn/authz. |
| T26 | Unknown URL matching neither SOAP nor Actuator | Catch-all denies; never bypasses filters. |
| T27 | Direct backend management port from untrusted network | Blocked by network/connector controls. |
| T28 | Expired JWT / wrong issuer/audience | Auth fails before SOAP; test with real signed JWTs in security suite. |
| T29 | Public WSDL profile | Only contract URLs public; SOAP POST stays protected. |
| T30 | Private/offline WSDL profile | Runtime unexposed or blocked at HTTP even if beans exist. |
| T31 | Oversized SOAP / XXE / MTOM bomb | Transport/parser caps block before business logic. |
| T32 | Error responses | Leak zero keystores, JWTs, stack traces, or tenant details. |

## 26. Symptom-Based Troubleshooting

| Symptom | Likely Cause | Check First |
| --- | --- | --- |
| WSDL `/ws/orders.wsdl` returns 401 | Partner-only policy; codegen client didn't send token. | Verify publication policy and auth headers. |
| WSDL loads, XSD returns 403 | `common.xsd` missing from allowlist or import shifts host/path. | Inspect WSDL/XSD import graph and per-URL matchers. |
| SOAP POST always 403 despite token | Missing scope, CSRF not exempted on route, wrong servlet-path matcher. | Check `AccessDeniedException`, CSRF logs, and authorities. |
| SOAP POST returns 401 | Missing/invalid JWT, issuer/JWK trust failure. | Authentication entry point and bearer token validation. |
| WSDL GET returns 404 | `WsdlDefinition` bean unregistered or wrong servlet mapping. | Bean name, `MessageDispatcherServlet` URL, and logs. |
| XSD GET returns 404 | `XsdSchema` bean unpublished or wrong import URL. | XSD schema adapter and bean mapping. |
| `/ws/orders` unexpectedly public | `permitAll("/ws/**")` or no matching security chain. | `FilterChainProxy`, chain order, match tracing. |
| `/internal/admin/**` bypasses Spring Security | Only `securityMatcher("/ws/**")` exists, no catch-all. | Audit all `SecurityFilterChain` beans and default matching. |
| Actuator becomes public after adding SOAP chain | Boot auto-security backs off when custom chain exists. | Exposure + `EndpointRequest` chain / catch-all. |
| `/actuator/prometheus` returns 404 | Endpoint unexposed or missing registry dependency. | Actuator exposure/registration before authz. |
| Admin OIDC login loops or 404s | Chain matches only `/admin/**`, missing login callback URLs. | Check filter-chain matching for `/oauth2/**` and `/login/**`. |
| Health probe 401 causes pod restarts | Health/probe rules exclude probe callers. | Probe URL/port/management context and proxy route. |
| WSDL leaks `localhost`/internal host | Hard-coded `locationUri` or broken forwarded transformation. | Inspect live WSDL `soap:address` via external URL. |
| WSDL changes address per unknown `Host` header | Untrusted forwarded headers honored. | Host allowlist and proxy header stripping. |
| SOAP receives HTTP 415 | SOAP 1.1/1.2 `Content-Type` mismatch. | WSDL binding/message factory, not roles. |
| SOAP returns WSS4J Fault after HTTP 200/500 | HTTP auth passed, SOAP signature/policy failed. | WSS4J validation, signed parts, timestamp. |
| Client parses 401 as JAXB Fault | Client assumes every HTTP error wraps a SOAP Envelope. | Separate transport errors from SOAP Faults. |
| WSDL GET fails CORS in browser | Browser origin policy, not HTTP bearer auth. | Preflight/origins/credentials per real requirements. |
| Changing context path breaks all matchers | Context path baked into matchers or missing servlet base path. | Inspect live request attributes and matcher unit tests. |
| Valid JWT scope reads another tenant's order | Missing resource-level business authorization. | `@PreAuthorize`/AuthorizationService + tenant ownership. |
| Bearer token sent to external XSD host | Tool forwards `Authorization` across imports. | XML catalog/allowlist and credential scoping. |

### 26.1. 10-Step Diagnostic Procedure

```text
1. What are the real external URL and HTTP method?
2. Does the gateway/ingress rewrite paths or headers?
3. What are the live context path, servlet mapping, and pathInfo?
4. Which SecurityFilterChain did FilterChainProxy select?
5. Does the chain's securityMatcher cover the URL?
6. Which requestMatchers matched before anyRequest?
7. From which trusted source were JWT/mTLS/SSO principals and authorities built?
8. If HTTP auth passed, what did Spring-WS MessageDispatcherServlet receive?
9. If the SOAP operation ran, did WSS4J and business authorization pass?
10. On Fault/401/403, did the client classify errors, side effects, and retries properly?
```

## 27. Anti-Patterns to Avoid

### 27.1. `permitAll("/ws/**")` Just to Expose WSDL

Opens the entire SOAP path and sibling resources. Expose **only exact approved GET contract URLs**, keeping SOAP POST authenticated and authorized.

### 27.2. Having Only One `SecurityFilterChain` With `securityMatcher("/ws/**")`

URLs outside `/ws` may bypass Spring Security altogether. Always include a catch-all chain or default chain covering the entire application.

### 27.3. Using `web.ignoring()` Instead of `permitAll()` for WSDL

Skips the entire filter chain, not just authorization. To publish contracts, keep them inside the chain with exact method/path `permitAll`.

### 27.4. Treating WSDL as a Secret Hidden Behind 404 While Skipping SOAP Auth

Security by obscurity does not replace authentication and authorization. Attackers can guess SOAP operations or obtain the WSDL elsewhere.

### 27.5. Assuming Public WSDL Means All XSDs Should Be Public

An imported XSD may contain types or URLs never intended for public disclosure. Review the **dependency closure** and scope publication per resource.

### 27.6. Granting Only `SCOPE_soap.invoke` Without Operation/Tenant Checks

Multiple SOAP operations sharing one URL require distinct permissions. Enforce method/business authorization and verified identity binding.

### 27.7. Disabling CSRF App-Wide Because SOAP POST Hit 403

Exempt only cookie-free M2M SOAP routes while keeping CSRF active for admin UIs/sessions.

### 27.8. Accepting `X-Forwarded-User` as a Principal

Client-supplied headers are not authentication proof. Trust only proxy-verified assertions over trusted channels with header stripping/signed assertions.

### 27.9. Assuming a Separate Management Port Is Internal-Only

Another port can still be exposed via firewalls, Services, or Ingresses. Combine network controls, minimal Actuator exposure, and authentication.

### 27.10. Testing Only `MockWebServiceClient` to Claim URLs Are Safe

Mocking the Spring-WS dispatcher skips Spring Security's Servlet `FilterChain` and HTTP sockets. Write both security matcher unit tests and end-to-end HTTP tests.

### 27.11. Using Self-Declared `SOAPAction` to Elevate Permissions

`SOAPAction` is transport metadata; it never replaces Body, WS-Addressing headers, signatures, or business authorization.

### 27.12. Ignoring WSDL/XSD Caching

When a previously public contract switches to partner-only, CDNs, browsers, and proxy caches may still retain copies. Apply `Cache-Control`, invalidation/rotation policies, and content reviews; tightening JWT rules does not erase already-published content.

### 27.13. Skipping TLS/WSS4J Because OAuth2 JWT Exists

HTTP bearer tokens authenticate callers at transport; they do not replace end-to-end SOAP message integrity/encryption when mandated by contract.

### 27.14. Using One All-Powerful Admin Account

An operator reading metrics does not need heapdump access or job-reprocessing rights. Enforce separation of duties, least privilege, MFA/auditing, and approvals.
## 28. Practice Exercises With Answers

### Exercise 1 — Public WSDL, Protected SOAP

An organization wants new partners to read the WSDL without an account, while `SubmitOrder` requires a JWT with `SCOPE_soap.invoke`. Which rule fits better: `permitAll("/ws/**")` or public exact GET WSDL/XSD?

**Answer:** Expose **only approved GET WSDL/XSD URLs**. `POST /ws/orders` must still enforce authentication, authorization, and WSS4J/business checks. Opening `/ws/**` is too broad and risks exposing unreviewed resources.

### Exercise 2 — Valid WSDL but XSD Returns 403

A codegen tool fetches `orders.wsdl` yet fails on `common.xsd`. Where is the bug?

**Answer:** Check XSD `schemaLocation`, import paths, and **authorization policies across the full dependency closure**. The partner may not be sending Bearer tokens for imported schemas, or the URL is missing from the allowlist. Never open all `GET /ws/**` as a fix.

### Exercise 3 — `securityMatcher` vs. `requestMatchers`

A config defines one chain with `securityMatcher("/ws/**")`, containing `requestMatchers("/admin/**").hasRole("OPS")`. Is admin protected?

**Answer:** No—the admin rule never runs inside a chain matching only `/ws/**`. Define a dedicated chain covering admin plus a **catch-all** so no URL slips past filters.

### Exercise 4 — Context Path

The app runs under `/erp` with servlet mapping `/ws/*`. `PathPatternRequestMatcher` is configured with `basePath("/ws")`. Should sub-matchers include `/erp/ws/orders`?

**Answer:** No. Matchers evaluate paths **excluding the context path**; with `basePath("/ws")`, sub-matchers use `/orders` or `/orders.wsdl`. Verify live Servlet request attributes and HTTP tests.

### Exercise 5 — SOAP GET or POST?

A client holding an invoke scope calls `GET /ws/orders`. Should it succeed because the bearer token is valid?

**Answer:** No, when the contract/URL policy allows only `POST`. Method matchers must deny `GET` regardless of scope; invoke rights do not alter the HTTP binding.

### Exercise 6 — Multiple SOAP Operations, One HTTP Path

`GetOrder` and `CancelOrder` share `POST /ws/orders`. Is `SCOPE_soap.invoke` enough to authorize order cancellation?

**Answer:** No. URL-level permissions are coarse-grained. Enforce operation-specific `SCOPE_order.cancel`/roles and order/tenant ownership after verifying identity and SOAP Body/signed parts.

### Exercise 7 — CSRF for M2M SOAP

A Java client sends a Bearer token and SOAP POST with no CSRF token. Can we disable CSRF across the whole app so requests pass?

**Answer:** No. Ignore CSRF strictly on the cookie-free, non-browser M2M SOAP request matcher; session-based admin UIs still need CSRF protection.

### Exercise 8 — Actuator Opens Up After Adding a Chain

Previously Boot protected `/actuator/prometheus`; after the team added a SOAP `SecurityFilterChain`, metrics became accessible in tests. Why?

**Answer:** Once a custom `SecurityFilterChain` exists, Spring Boot Actuator auto-security backs off. Define an explicit Actuator policy and catch-all chain, and lock down HTTP exposure and network rules.

### Exercise 9 — Health Probes and Sensitive Information

You want to expose `/actuator/health` for load balancers. Should you set `management.endpoint.health.show-details=always`?

**Answer:** Generally no. Expose minimal status publicly per policy and restrict details to authorized operator roles, since health component details can reveal infrastructure internals.

### Exercise 10 — Separate Management Port

`management.server.port=9090` is set, and the firewall forgot to block 9090 from the Internet. Is Actuator safe because it runs on another port?

**Answer:** No. A port is not an automatic security boundary. Enforce network ACLs/Ingress/`NetworkPolicy`, minimal Actuator exposure, and authentication/authorization in the management context.

### Exercise 11 — Header Spoofing

Gateway mTLS authenticates partners, yet the backend trusts `X-Client-Cert` sent by HTTP clients if the proxy fails to strip it. What is the risk?

**Answer:** Attackers can spoof identities. The proxy must strip/overwrite client-supplied identity headers and transmit trusted claims solely over authenticated links; the backend must also block direct access and verify signed assertions if used.

### Exercise 12 — WSDL Host Poisoning

`MessageDispatcherServlet` rewrites `soap:address` from the `Host` header; someone sends `Host: attacker.example` and sees that host in the WSDL. What is the fix?

**Answer:** Use canonical external URLs or trusted forwarded headers from proxies that strip/validate headers, enforce a host allowlist, and test public WSDLs. Never reflect raw caller-supplied `Host`/`X-Forwarded-Host` values.

### Exercise 13 — HTTP 401 vs. SOAP Fault

A SOAP client missing a bearer token receives HTTP 401 with no SOAP Envelope. Should JAXB attempt to unmarshal the response as `OrderFault`?

**Answer:** No. Spring Security blocked the request before the SOAP servlet; clients must handle HTTP authentication/transport errors separately from SOAP Faults produced by the SOAP pipeline.

### Exercise 14 — Resource Ownership

A JWT holds a valid `SCOPE_order.read` claim, and the request asks for an order belonging to another tenant. May the app return the data since the JWT is valid?

**Answer:** No. Scopes grant broad operation capability; the application must still verify the order belongs to a tenant/resource the principal may access.

### Exercise 15 — Public Contract Caching

A WSDL used to be public; now the organization wants it partner-only and changes `permitAll` to `hasAuthority("SCOPE_contract.read")`. Does previously published contract data vanish?

**Answer:** No. CDN/browser/proxy caches and client-downloaded copies persist. Perform content reviews, cache invalidation, versioning/rotation, and partner communications; tightening JWT rules does not erase already-public data.

### Exercise 16 — Method Security

A `@PreAuthorize` method is called internally from another method **on the same bean**. Will the check definitely run?

**Answer:** Not by default, since Spring AOP proxies normally do not intercept self-invocations. Place boundaries across separate proxied beans, test with a real Spring context, or invoke an explicit authorization service, always verifying the authenticated principal and tenant.

### Exercise 17 — Third-Party XSD Hosts

A WSDL imports `https://untrusted.example/schema.xsd`. A codegen tool auto-forwards the SOAP contract's Bearer token to that host when fetching the schema. Is that safe?

**Answer:** No. Credentials must be strictly scoped by audience and origin. Use XML catalogs, vendored trusted schemas, or URL allowlists, never forward `Authorization` to untrusted hosts, and block XXE/SSRF.

### Exercise 18 — Testing Only With `MockWebServiceClient`

A test sends a valid SOAP payload through `MockWebServiceClient` and receives a response. Does that prove `/ws/orders` is not public or `/actuator/env` is protected?

**Answer:** No. Mocking the Spring-WS dispatcher skips HTTP Servlet `FilterChain`/Ingress. Run real HTTP tests against an embedded/real server testing matchers, JWT/mTLS, and network boundaries.

### Exercise 19 — Browser Admin vs. Machine API

`/internal/admin/reprocess` uses only JWT bearer tokens, while `/admin/ui/**` uses login cookies. Can both share a single `csrf.disable()` rule?

**Answer:** No. Machine admin APIs may exempt CSRF only if completely free of ambient cookie auth; admin UIs require CSRF alongside SSO/MFA/session/cookie protections. Split routes/chains and test login callback URLs.

### Exercise 20 — 403 When Already Authenticated

A JWT carries `contract.read`, yet POSTing to `/ws/orders` returns 403. Did Spring Security misroute the path?

**Answer:** Not necessarily: in our sample policy, POST requires `SCOPE_soap.invoke`. Inspect decoded authorities/claim converters, matchers, and CSRF policies—403 may be the exact expected behavior.

## 29. Design and Implementation Checklist

### Resource and Contract Classification

- [ ] Complete inventory of SOAP POST URLs, WSDL GET URLs, XSD import URLs, Actuator, admin UI/APIs, and static/debug endpoints.
- [ ] Every URL/method has an owner, intended audience, and publication rationale.
- [ ] WSDL/XSD explicitly classified as **public**, **partner-only**, or **offline/private** via review.
- [ ] If WSDL is public, internal endpoints, PII, and sensitive security details are scrubbed.
- [ ] All imported WSDLs/XSDs checked across the full dependency closure, URL schemes, and credential scopes.
- [ ] WSDL `soap:address`/`schemaLocation` emit canonical external URLs, never echoing untrusted `Host` headers.
- [ ] Old contract versions and CDN/caches managed per policy.

### Spring Security Filter Chain

- [ ] `SecurityFilterChain` APIs verified against the exact project version/BOM rather than copied from another branch.
- [ ] Clear separation between `securityMatcher` (chain selection) and `requestMatchers` (in-chain authorization).
- [ ] A **catch-all chain** or default chain protects all URLs; zero routes fall outside `FilterChainProxy`.
- [ ] Exact method/path rules for SOAP `POST` and WSDL/XSD `GET`.
- [ ] No broad `permitAll("/ws/**")` or `web.ignoring()` opening contracts.
- [ ] Servlet context path, `servletPath`, `pathInfo`, and gateway rewrites verified with tests.
- [ ] With multiple servlets, matchers align with real mappings; `PathPatternRequestMatcher` uses the right base path.
- [ ] Unknown paths and `TRACE`/`PUT`/`DELETE`/`HEAD` denied unless explicitly approved.
- [ ] `StrictHttpFirewall`/URL normalization not weakened arbitrarily.

### Identity, WS-Security, and Business Logic

- [ ] HTTP authentication enforces JWT/mTLS/SSO trust per policy without trusting unverified headers.
- [ ] JWT issuer/audience/expiry/scopes and certificate trust verified; tested with real signed tokens.
- [ ] When combining JWT and WS-Security, identity binding/mismatch policies are explicit.
- [ ] WSS4J Signature/Timestamp/Encryption verify signed parts and replay per contract.
- [ ] Operation-specific roles/scopes enforced when multiple SOAP operations share one URL.
- [ ] Tenant/resource ownership and authorization enforced at the application service; never trust self-declared `tenantId` in the Body.
- [ ] `@EnableMethodSecurity` and AOP proxy invocations tested if `@PreAuthorize` is used.
- [ ] Response data, SOAP Faults, and HTTP 401/403 leak zero tokens, keys, certificates, or cross-tenant data.

### CSRF, Actuator, and Administration

- [ ] CSRF exempts only stateless M2M SOAP routes free of cookies/browser sessions.
- [ ] Cookie-based Admin UIs retain CSRF, login/OIDC/MFA, and session policies.
- [ ] Admin machine APIs enforce dedicated authorities, auditing, and resource-level checks.
- [ ] Actuator exposes only necessary endpoints; never use `management.endpoints.web.exposure.include=*` by default.
- [ ] Public health probes (if needed) disclose minimal status only.
- [ ] Prometheus/metrics, `env`, `heapdump`, `loggers`, and diagnostic URLs properly allowlisted/denied.
- [ ] Once custom `SecurityFilterChain` beans exist, Actuator auto-security and management contexts are re-tested.
- [ ] Management ports and admin hosts enforce network policies preventing gateway bypasses.

### Gateway, Testing, and Operations

- [ ] Proxies strip untrusted forwarded identity headers; trust `Host`/proxy metadata solely from authorized sources.
- [ ] HTTP/2 ↔ HTTP/1.1, external prefix rewrites, and alternate paths cannot bypass authorization.
- [ ] Body/header/timeout/rate limits protect SOAP XML and MTOM before the parser, not only after WSS4J.
- [ ] Both matcher unit tests and HTTP integration tests (embedded server/real gateway) exist.
- [ ] Tests cover anonymous, missing scope, valid scope, expired/invalid JWT, failed SOAP signature, and business auth failures.
- [ ] Client handles 401/403 vs. SOAP Faults separately with accurate retry/idempotency.
- [ ] Tests cover GET WSDL/XSD, imports, 404 if unpublished, and 403 when unauthorized.
- [ ] Tests cover Actuator/health/metrics/management ports/unknown URLs.
- [ ] Tests cover admin mutations, CSRF, and auditing with zero side effects on denial.
- [ ] Negative security tests run strictly in authorized environments using test secrets/tokens.
- [ ] Logs/metrics exclude raw JWTs, WS-Security SOAP Headers, and PII; correlation and retention follow policy.
- [ ] Re-run full URL/matcher/contract tests after upgrading Spring Boot/Security/Spring-WS/JDK.

## 30. Official References

URLs in this lesson are **learning examples**, not real system endpoints. Specific APIs like `PathPatternRequestMatcher` target **Spring Security 6.5+**; older branches differ with `MvcRequestMatcher` and `requestMatchers` overloads.

1. [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html) — `authorizeHttpRequests`, exact paths/methods, multiple servlets, and request matchers.
2. [Spring Security — Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html) — `SecurityFilterChain`, `securityMatcher` vs. `requestMatchers`, chain ordering, and unmatched requests.
3. [Spring Security 6.5 — PathPatternRequestMatcher API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/servlet/util/matcher/PathPatternRequestMatcher.html) — context-path-aware matching, builder/basePath.
4. [Spring Security 6.5 — PathPatternRequestMatcher.Builder](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/servlet/util/matcher/PathPatternRequestMatcher.Builder.html) — method-specific matchers and base paths.
5. [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) — `ignoringRequestMatchers`, browser/session protection, why not to disable CSRF carelessly.
6. [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html) — JWT validation, issuer, scope-to-authority mapping.
7. [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — `@EnableMethodSecurity` and `@PreAuthorize`.
8. [Spring Security — HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html) — `StrictHttpFirewall` and URL normalization.
9. [Spring Security — Test with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html) — Spring Security `FilterChain` in web tests.
10. [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html) — HTTP exposure, `EndpointRequest`, and custom `SecurityFilterChain`.
11. [Spring Boot — OAuth2 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html) — securing application endpoints with Boot/Spring Security.
12. [Spring Web Services 4.1.4 — MessageDispatcherServlet](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/MessageDispatcherServlet.html) — SOAP processing, `.wsdl`/`.xsd` resource publishing, and URL transformation.
13. [Spring Web Services 4.1.4 — XsdSchemaHandlerAdapter](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/XsdSchemaHandlerAdapter.html) — XSD publication via Servlet.
14. [Spring Web Services 4.1.4 — Reference Documentation](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — contract-first services, WSDL/XSD, `@Endpoint`, and SOAP security.
15. [Spring Web Services 4.1.4 — DefaultWsdl11Definition](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/wsdl/wsdl11/DefaultWsdl11Definition.html) — generating WSDL from schemas.
16. [Spring Web Services 4.1.4 — Wss4jSecurityInterceptor](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html) — WS-Security request/response message protection.
17. [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl11/) — WSDL operations/bindings/services and imported contracts.
18. [W3C — XML Schema](https://www.w3.org/TR/xmlschema11-1/) — XSD types/imports and XML contract structure.
19. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny by default, least privilege, resource-level authorization.
20. [OWASP — API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x00-header/) — broken object-level authorization, broken authentication, and misconfiguration.
21. [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — safety when loading WSDL/XSD and processing XML.
22. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — HTTP methods, authentication status codes, and `Content-Type`.

**Example scope:** Examples use Java 17+, Spring-WS 4.x, Spring Boot 3.x, and Spring Security 6.5+ in newer matcher snippets. Examples were not executed with Maven/Gradle/JUnit in the STEP 4 workspace; `JwtDecoder`, IdPs, keystores, WSDL/XSD files, and admin endpoints are configurations or stubs to implement per real system. URLs, scopes, and role names illustrate architecture and are not Spring-WS defaults.

## Summary

**Protecting SOAP URLs, WSDLs, XSDs, and administrative resources must start from the purpose of each HTTP surface.** SOAP `POST` needs trusted identity and service invocation permissions; WSDL/XSD `GET` may be public, partner-only, or private per contract publication policy; Actuator and admin APIs/UIs carry different sensitivity, authentication methods, and CSRF needs. Never let `permitAll("/ws/**")` or a `securityMatcher("/ws/**")` lacking a catch-all leave other paths exposed.

With Spring-WS and Spring Security, **`FilterChainProxy` decides which callers enter the servlet**, WSS4J decides whether SOAP security headers/signatures are valid, and application services decide whether the caller holds rights for **the specific operation, tenant, and resource**. Verify exact servlet paths, context paths, and ingress rewrites; keep WSDL/XSD imports consistent; never trust forwarded identity headers; protect management ports; test over real HTTP; and deny non-contract URLs by default. That is how to ship contract-first SOAP services that **integrate cleanly with partners while preserving clear, controllable, and resilient security boundaries in operations**.
