# SecurityFilterChain at the HTTP Layer and Interceptor at the SOAP Layer

## 1. Why Might a SOAP Service Need Two Security Layers?

In the **SPRING_WEB_SERVICES** module, we build SOAP services using a **contract-first** approach: XSD/WSDL defines the contract, JAXB/OXM maps XML, and Spring-WS uses `MessageDispatcherServlet` and `@Endpoint` to handle business logic; enterprise integrations also require SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing. When putting the service onto HTTPS, a question arises:

> Once Spring Security `SecurityFilterChain` is configured to require HTTP authentication, is `Wss4jSecurityInterceptor` still needed? Conversely, if SOAP already has UsernameToken, can HTTP security filters be skipped?

**There is no universal "always need both" or "one layer completely replaces the other" answer.** The two components protect **two different boundaries**:

- **Spring Security `SecurityFilterChain` at the HTTP/Servlet layer:** selects URLs, HTTP methods, authentication such as HTTP Basic/Bearer, TLS/channel policy, CSRF, request/session security, response security headers, and decides whether the request is allowed to proceed to the servlet.
- **Spring-WS `EndpointInterceptor` at the SOAP layer:** accesses `MessageContext`, processes the SOAP Header/Body in the dispatcher flow; `Wss4jSecurityInterceptor` can inspect WS-Security UsernameToken, signature, encryption, timestamp, nonce/replay, and SOAP security policy requirements.

A request can **pass HTTP Basic** yet **be rejected by WS-Security** because a signature is missing. Or a request can have a **valid SOAP UsernameToken** yet receive a **401 from Spring Security** before the SOAP parser sees a single byte. These two layers do not automatically share identity or authorization policy unless explicitly designed to do so.

### Learning Objectives

After this lesson in the **Spring Security Integration** chapter, you will be able to:

1. Explain the flow `HTTP request → DelegatingFilterProxy/FilterChainProxy → SecurityFilterChain → MessageDispatcherServlet → EndpointMapping → EndpointInterceptor → @Endpoint`.
2. Distinguish between `Filter`, Spring Security filters, Spring MVC `HandlerInterceptor`, Spring-WS `EndpointInterceptor`, and `Wss4jSecurityInterceptor`.
3. Configure a `SecurityFilterChain` **scoped to `/ws/**`**, handling WSDL GET, SOAP POST, authentication, and CSRF thoughtfully.
4. Register `Wss4jSecurityInterceptor` in Spring-WS; understand verification callbacks, WS-Security Header, signature, timestamp, and replay.
5. Decide when to use **HTTP authentication**, **WS-Security**, or **both** without accidentally letting requests slip through.
6. Design how to propagate `Authentication`/principal between HTTP and SOAP layers, authorize operations/resources, and avoid confusing identities from the two sources.
7. Classify HTTP 401/403, SOAP Security Fault, SOAP business Fault, and parser/gateway/TLS errors at the **correct layer**.
8. Write unit/integration/wire tests to prove that both the HTTP chain and SOAP interceptor execute in actual deployments.

**Core principle:** `authenticated()` at HTTP only confirms the **HTTP chain** condition. A valid `UsernameToken` in SOAP only proves the **WS-Security policy** condition. Neither **automatically proves** permission to access a specific order, nor do they replace XSD validation.

## 2. Path of a SOAP Request Through Spring Security and Spring-WS

### 2.1. Boundary Diagram

```mermaid
flowchart TD
    A["SOAP client → HTTPS POST /ws"] --> B["Reverse proxy / ingress / TLS / quota"]
    B --> C["Servlet container Filter chain"]
    C --> D["DelegatingFilterProxy"]
    D --> E["Spring Security FilterChainProxy"]
    E --> F{"Does a SecurityFilterChain first matcher match?"}
    F -->|Matches but blocked| G["HTTP security outcome / 401 / 403 / deny"]
    F -->|No chain matches| X["Risk: request bypasses Spring Security"]
    X --> H["MessageDispatcherServlet"]
    F -->|Matches and allowed| H
    H --> I["WebServiceMessageFactory: SOAP Envelope, MIME"]
    I --> J["EndpointMapping: QName/SOAPAction"]
    J --> K["Spring-WS EndpointInterceptor chain"]
    K --> L{"Is WS-Security validation valid?"}
    L -->|No| M["SOAP Security Fault or processing error"]
    L -->|Yes| N["@Endpoint + JAXB/XSD"]
    N --> O["Application authorization by principal & resource"]
    O --> P["SOAP success or business Fault"]
    M --> Q["HTTP response + SOAP Envelope if constructible"]
    P --> Q
```

The diagram depicts the **logical flow**. `EndpointMapping` often occurs before `EndpointInterceptor.handleRequest(...)` is invoked; a mapping by `@PayloadRoot` may need to inspect the start of the Body to find the QName. Therefore, **do not claim that WSS4J always validates before any XML parsing or reading occurs**. Size limits, XML parser protection, and HTTP controls at the edge must operate **before** or independently of SOAP-level validation.

### 2.2. Who Calls Whom?

| Component | Where Is It Invoked? | What Data Does It Work With? |
| --- | --- | --- |
| **Servlet Filter** | Before/after the servlet according to the container's filter chain. | HTTP request/response; URL, method, headers, transport metadata. |
| **DelegatingFilterProxy** | Bridge from the container filter to the Spring Security bean. | Delegates the request to the `springSecurityFilterChain` bean. |
| **FilterChainProxy** | Selector for Spring Security's list of filters. | Selects the **first matching SecurityFilterChain** and runs its security filters. |
| **SecurityFilterChain** | An HTTP protection chain configured with `HttpSecurity`. | HTTP authentication, authorization, CSRF, session, HTTP error handling. |
| **MessageDispatcherServlet** | Servlet receiving SOAP requests at `/ws/*` or an equivalent path. | Converts the HTTP entity into a SOAP message and dispatches it to an endpoint. |
| **WebServiceMessageFactory** | Inside the Spring-WS transport. | SOAP 1.1/1.2, Envelope, and possibly MIME attachments. |
| **EndpointMapping** | Before endpoint invocation. | QName `@PayloadRoot`, `@SoapAction`, or configured strategy. |
| **EndpointInterceptor** | In Spring-WS's endpoint processing chain. | `MessageContext`/SOAP Header, Body, Fault; can halt endpoint invocation. |
| **Wss4jSecurityInterceptor** | An implementation of a Spring-WS interceptor. | WS-Security elements: UsernameToken, Timestamp, XML Signature/Encryption. |
| **@Endpoint + service** | After the appropriate steps in the dispatcher/adapter. | JAXB payload, authenticated principal, and business authorization. |

**Common point of confusion:** `Spring MVC HandlerInterceptor` on `DispatcherServlet` handles MVC controllers, **not by default** `MessageDispatcherServlet` interceptors. When an application has both REST/MVC and SOAP, each dispatcher system must be configured properly.

### 2.3. HTTP Header vs. SOAP Header

A SOAP 1.1 request might look like:

```http
POST /ws HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "https://example.com/orders/GetOrder"
Authorization: Basic <base64-of-test-credentials>
```

Inside the HTTP entity body:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ord="https://example.com/orders/v1">
  <soap:Header>
    <wsse:Security soap:mustUnderstand="1">
      <wsse:UsernameToken>
        <wsse:Username>partner-demo</wsse:Username>
        <wsse:Password
          Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">DEMO-ONLY-NOT-SECRET</wsse:Password>
      </wsse:UsernameToken>
    </wsse:Security>
  </soap:Header>
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-000123</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

**Structural example only:** `Authorization` shows a placeholder, and the SOAP password is dummy data, never to be used in production. The request may fail before the endpoint if either layer requires valid credentials. In practice, a **Nonce/Created/replay policy** and proper TLS are required; the example intentionally omits a UsernameToken usable as real authentication credentials.

| Data | Where Is It Primarily Checked? | Do Not Draw the Wrong Conclusion |
| --- | --- | --- |
| `Authorization: Basic ...` | Spring Security/HTTP security. | Not `wsse:Password`. |
| `Content-Type` and HTTP `SOAPAction` | HTTP/SOAP binding, sender/message factory/gateway. | Not proof that the user is authorized. |
| `wsse:UsernameToken` | WSS4J/WS-Security interceptor. | Does not automatically create an `Authentication` in every Spring Security context. |
| `ds:Signature` on Body/Headers | WSS4J XML Signature validation. | Not verified merely because a `Signature` element is present. |
| `ord:orderId` | JAXB/XSD, application authorization. | Must not be trusted solely because the token or HTTP Basic is valid. |

## 3. Two Different Filters—Do Not Register Them in the Wrong Place

### 3.1. SecurityFilterChain Is Not an EndpointInterceptor

A Spring Security `SecurityFilterChain` is built from `HttpSecurity`:

```java
@Bean
SecurityFilterChain soapHttpChain(HttpSecurity http) throws Exception {
    // Selects HTTP paths, methods, and authentication policy.
    // Does not directly read SOAP WS-Security XML.
    return http.build();
}
```

A Spring-WS `EndpointInterceptor` has the conceptual form:

```java
public interface EndpointInterceptor {
    boolean handleRequest(MessageContext context, Object endpoint)
        throws Exception;
    boolean handleResponse(MessageContext context, Object endpoint)
        throws Exception;
    boolean handleFault(MessageContext context, Object endpoint)
        throws Exception;
    void afterCompletion(MessageContext context, Object endpoint,
                         Exception exception) throws Exception;
}
```

The second snippet is a **condensed API form for learning the role**, not an instruction to recreate this interface in source code; applications use `org.springframework.ws.server.EndpointInterceptor` or built-in implementations/adapters.

### 3.2. Why Can't You Use Only a Servlet Filter to Validate WS-Security XML?

`HttpServletRequest` gives you access to read HTTP headers/body stream, but reading the SOAP Body in a filter can:

- Consume `ServletInputStream`, leaving Spring-WS with no bytes to parse.
- Force you to build error-prone custom XML parsing/namespace handling, especially for MTOM/attachments.
- Cause **XML Signature wrapping** if you extract a different UsernameToken/Signature node than the one WSS4J validates.
- Bypass SOAP role/actor, `mustUnderstand`, signed references, and WS-SecurityPolicy.
- Accidentally write raw tokens into logs or error responses.

**Let the HTTP Filter handle HTTP security; let Spring-WS/WSS4J handle WS-Security.** If custom SOAP token validation is needed, use the proper WSS4J/interceptor extension points and do not build cryptographic verification via string matching.

### 3.3. Why Can't You Use Only EndpointInterceptor for All HTTP Protection?

A request with an invalid TLS/client certificate, HTTP URL, body size, or `Authorization` can be blocked **before** Spring-WS creates a SOAP message. `EndpointInterceptor` does not process every HTTP call hitting the servlet, especially malformed requests, WSDL GETs, or requests where no endpoint mapping is found.

Therefore, you typically need:

- **HTTPS/mTLS, network segmentation, proxy limits** at transport/edge.
- **SecurityFilterChain** for HTTP auth, URL/method policy, and CSRF when appropriate.
- **Wss4jSecurityInterceptor** when the contract requires a WS-Security Header.
- **XSD validation + application authorization** for business data.

### 3.4. FilterChainProxy Selects the First Matching Chain

If Spring Security has multiple `SecurityFilterChain` beans, `FilterChainProxy` **does not merge all chains together**. It selects the **first chain whose `RequestMatcher` matches** according to `@Order`/established order, and runs the filters of that chain.

For example:

```text
@Order(1): /ws/**    → SOAP HTTP policy
@Order(2): /api/**   → REST OAuth2/Bearer policy
@Order(3): catch-all → application policy / deny by default
```

If a catch-all chain `/**` has higher precedence than `/ws/**`, SOAP requests may never pass through the intended policy. If no chain matches, the request can **go unprotected by Spring Security**; do not assume that an automatic HTTP 403 error is generated.

**Always define an explicit fallback policy** and run real HTTP integration tests for every URL/HTTP method.

## 4. Design the HTTP Policy Before Writing Configuration

Suppose a project uses these paths:

```text
GET  /ws/orders.wsdl   → WSDL for partners
GET  /ws/orders.xsd    → XSD import/include if published
POST /ws               → SOAP operation
POST /ws/              → May hit the same servlet depending on mapping/container
POST /ws/anything      → Depends on servlet/proxy URL rules
GET  /api/orders/...   → REST if the app also has MVC controllers
GET  /actuator/health  → Monitoring with a separate policy
```

Choose the policy explicitly:

| Path/Method | Example Choice | Why Must It Be Decided? |
| --- | --- | --- |
| `GET /ws/orders.wsdl` | Public **or** protected per contract. | Client codegen needs to download WSDL and XSD imports; may expose endpoint metadata. |
| `GET /ws/*.xsd` | Public/protected consistently with WSDL. | Partners may fetch standalone XSDs to validate/generate code. |
| `POST /ws` and actual SOAP URLs | Require HTTP auth, **or** pass through HTTP if WS-Security is designed as mandatory auth. | Avoid inadvertently creating a bypass path to the endpoint. |
| `GET /ws/*` other than WSDL/XSD | Deny if not published. | Avoid unnecessary service discovery/debug endpoints. |
| `OPTIONS /ws` | Reject or apply a specific CORS policy. | M2M SOAP usually does not need CORS; browser clients are a different case. |
| `/api/**` | Independent REST policy. | Do not apply SOAP CSRF/auth settings application-wide. |
| `/actuator/**` | Separate monitoring/admin policy. | Do not accidentally expose diagnostics or credential data. |

**Common configuration pitfall:** `MessageDispatcherServlet` is typically registered with servlet mapping `"/ws/*"`. That is a **Servlet rule**, whereas `securityMatcher("/ws/**")` is a Spring Security request matcher, which has version-specific context path, servlet path, and pattern rules. **You must test `/ws`, `/ws/`, `/ws/orders.wsdl`, and every URL that the proxy actually forwards.** Do not conclude they behave identically from the pattern string alone.

### 4.1. WSDL Can Be Protected as a Separate Resource

With a public WSDL, partner clients can easily generate code and resolve XSD links; with a private WSDL, you must prepare HTTP authentication/credential provisioning for **GET WSDL and XSD**. Do not make the WSDL public while a required XSD import returns `401` and clients have no way to retrieve it.

Some services use a **versioned static WSDL**, while others use `DefaultWsdl11Definition` and location transformation. If a reverse proxy terminates TLS, check the public `soap:address` and trusted forwarded headers so it does not advertise `http://internal-host:8080/ws`.

Neither treat a public WSDL as an automatic vulnerability nor treat it as non-sensitive in every system: API metadata publication policy is determined by business/partner agreements.

## 5. Example SecurityFilterChain for SOAP HTTP Endpoints

### 5.1. HTTP Basic for Machine-to-Machine Partners Over TLS

The following example targets a **Spring Boot 3 / Spring Security 6 lambda-style API** application on the servlet HTTP stack, with clear assumptions:

- The `/ws` SOAP endpoint is called only by controlled **machine-to-machine clients**.
- HTTP Basic credentials are supplied via an identity provider or `UserDetailsService`/password store outside this snippet; **never hard-code passwords**.
- TLS is configured at the server/ingress and hops per policy.
- WSDL/XSD downloads are permitted publicly to simplify the example; production may opt for authenticated GET.
- CSRF is exempted **only for the SOAP scope** after verifying that no cookies/sessions/browser ambient credentials are used for sensitive operations.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class SoapHttpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain soapHttpChain(HttpSecurity http)
            throws Exception {

        http
            .securityMatcher("/ws/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/ws/orders.wsdl"
                ).permitAll()
                .requestMatchers(
                    HttpMethod.GET, "/ws/orders.xsd"
                ).permitAll()
                .requestMatchers(
                    HttpMethod.POST, "/ws/**"
                ).authenticated()
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf
                .ignoringRequestMatchers("/ws/**"))
            .requestCache(cache -> cache.disable());

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackHttpChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
```

**These are two beans in one configuration**, not a complete project. To test it for real, you still need `MessageDispatcherServlet`, `@EnableWs`, a SOAP factory, a JAXB endpoint, an account/password verification provider, and HTTPS.

**Point-by-point explanation:**

1. `@Order(1)` places the SOAP chain before the fallback. `securityMatcher("/ws/**")` scopes the **entire chain**; the inner `requestMatchers(...)` only select authorization rules for requests **already matched by the chain**.
2. Allowing `GET /ws/orders.wsdl` and `GET /ws/orders.xsd` **does not mean SOAP POST is allowed anonymously**.
3. `POST /ws/**` requires an authenticated HTTP principal. If the matchers miss the actual servlet path, `anyRequest().denyAll()` should block; tests should catch any alternate route early.
4. `.httpBasic(...)` only enables HTTP Basic processing; it does not provision usernames/passwords. Use a password encoder and a securely managed credential store, not `withDefaultPasswordEncoder()` in production.
5. `SessionCreationPolicy.STATELESS` is a choice for M2M HTTP auth that needs no session; it does not mean the app or another layer **can never create a session** if custom code does so.
6. `.csrf(...ignoringRequestMatchers("/ws/**"))` is a **scoped exemption**, not a default requirement for every SOAP service. See the warnings in section 6.
7. The `denyAll()` fallback enforces the principle of **not letting requests outside `/ws/**` enter the application unprotected**. If the project has REST/UI/Actuator, replace the fallback with chains matching their policies before deployment.

**Matcher warning:** Across Spring Security versions and configurations with **multiple servlets** (Spring MVC and Spring-WS), string-matcher overloads may require specific servlet mapping information or an explicit matcher. Do not assume `"/ws/**"` always matches every container and context path; verify the matcher version, servlet path, and forward/proxy rules, and run integration tests against the real URLs. In multi-servlet apps, pick a `RequestMatcher` appropriate for the Servlet path rather than blindly copying controller patterns.

### 5.2. If You Have REST, Do Not Make the Fallback Public

A real-world application might need:

```text
@Order(1) SOAP: /ws/**   → HTTP Basic or Bearer
@Order(2) REST: /api/**  → OAuth2 Resource Server/JWT
@Order(3) Web UI: /**    → form login + CSRF
```

Each chain has its own authentication mechanism, matcher, and session/CSRF/error handling. Do not use a global `http.csrf(csrf -> csrf.disable())` just to fix a SOAP client not sending a CSRF token, because that can break protection for a **web UI using cookies/sessions**.

### 5.3. If Using Bearer/JWT Instead of HTTP Basic

For partners with OAuth2 access tokens, the HTTP chain can use:

```java
// Fragment replacing .httpBasic(...) only; do not place
// side-by-side unless multiple mechanisms are intentional.
http.oauth2ResourceServer(oauth2 -> oauth2
    .jwt(Customizer.withDefaults()));
```

This requires the **Spring Security OAuth2 Resource Server/JWT** dependency and configuration of issuer/JWK/trust, audience, expiry, signing algorithms, scopes, and principal mapping. `.authenticated()` alone only requires a token accepted by Spring Security; if an operation requires `SCOPE_order.read` or a dedicated authority, design **meaningful business authorization rules** and enforce them in the service.

HTTP Bearer/JWT does not automatically provide **WS-Security Signature** on the SOAP Body. If the contract requires both Bearer and a signed SOAP Body, both layers must be configured explicitly.

### 5.4. Registering MessageDispatcherServlet

Spring Boot servlet example:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@EnableWs
@Configuration
public class OrderSoapServletConfiguration {

    @Bean
    ServletRegistrationBean<MessageDispatcherServlet> soapServlet(
            ApplicationContext context) {

        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

This is **code solely for servlet registration**; it does not generate WSDL/XSD or an authentication provider. `@EnableWs` enables Spring-WS infrastructure; it does not automatically create an HTTP `SecurityFilterChain`, configure TLS, or enable WSS4J by default.

In projects using auto-configuration to register the SOAP servlet, **do not register a second servlet on a duplicate URL**. What matters is knowing which servlet a real request reaches, and whether the security matcher covers that path.

## 6. Spring Security CSRF in SOAP HTTP POST

### 6.1. CSRF Is a Browser Credentials Issue, Not REST-Specific

**Cross-Site Request Forgery (CSRF)** occurs when a victim's browser automatically attaches credentials stored per origin/cookie/browser state to an unintended request. SOAP over HTTP POST **is not automatically immune** just because it sends XML instead of an HTML form.

Two cases differ:

| SOAP Call Model | CSRF Assessment |
| --- | --- |
| **M2M**: partner backend calls with dedicated mTLS/Bearer, no browser, not relying on cookies/ambient browser credentials | A **properly scoped CSRF exemption** may be considered when authentication/authorization, TLS, quotas, and source controls are in place. |
| **Browser** calls SOAP with a session cookie or HTTP Basic credentials auto-sent by the browser | **Vulnerable to CSRF**; do not disable checks just because the URL contains `/ws`. Design proper CSRF token/origin/same-site policies. |
| Browser calls via a JavaScript proxy with an explicitly attached Bearer token | Carefully evaluate token storage/CORS/cookies; do not claim safety merely because Bearer is used. |
| SOAP service accepts both browser UI and M2M on the same URL | Consider **separating endpoints/hosts/policies** rather than applying one broad exemption to both. |

**HTTP Basic in a browser can act as an ambient credential** after the browser has authenticated. Therefore `SessionCreationPolicy.STATELESS` **does not automatically eliminate CSRF risk**. If clients are purely M2M, the configuration in section 5 must be accompanied by a deployment boundary proving no browser flows/cookie auth are abusing the same endpoint.

### 6.2. Why Not Call csrf.disable() System-Wide?

Anti-pattern:

```java
// ANTI-PATTERN if the same app has MVC/UI using cookies:
http.csrf(csrf -> csrf.disable());
```

A Spring Boot application may simultaneously serve:

```text
/ws/**          SOAP machine-to-machine
/api/**         REST with bearer or cookie
/admin/**       Web UI with session cookie
```

Disabling CSRF on a chain covering the whole app can leave `/admin/**` exposed to forged requests. **A better approach** is to use scoped `SecurityFilterChain` beans or `CsrfConfigurer.ignoringRequestMatchers(...)` strictly for evaluated M2M traffic. Never substitute a CSRF token for HTTP authentication: the two controls address different risks.

### 6.3. CORS Is Not "Sufficient CSRF Protection"

**CORS** governs whether a browser allows JavaScript from another origin to read responses or send certain cross-origin requests. It is **not** an identity authentication mechanism and does not replace CSRF controls in all cases. Certain requests can cause side effects even if the browser cannot read the response.

M2M SOAP normally does not need CORS enabled, especially with credentials. If a genuine browser SOAP client exists, configure **allowlisted origins, methods, headers, and credentials policy** alongside proper CSRF and token storage instead of `allowedOrigins("*")` with credentials.

### 6.4. `permitAll` vs. `web.ignoring`

For public WSDL GET:

```java
.requestMatchers(HttpMethod.GET, "/ws/orders.wsdl").permitAll()
```

still sends the request through the appropriate **Spring Security filter chain** (e.g., security headers, firewall, correlation handling in the chain). Conversely, a `WebSecurityCustomizer` using `web.ignoring()` can bypass Spring Security filters for that URL. **Do not use `ignoring` just to publish a WSDL**, unless there is a specific reason and the bypassed security protections have been accounted for.

## 7. Spring-WS EndpointInterceptor Handles the SOAP Layer

### 7.1. Pre/Post-Endpoint Interceptor

A Spring-WS `EndpointInterceptor` can:

- Check SOAP Headers that must be understood, correlation IDs, and WS-Addressing/WS-Security per the API.
- Validate message-processing preconditions before `@Endpoint`.
- Inspect the SOAP response or Fault to apply appropriate policy.
- Add safe metrics/tracing without arbitrarily logging payloads/secrets.

`handleRequest(...)` returns `true` to continue or `false` when the interceptor has handled the request and stopped the chain. `handleResponse(...)`/`handleFault(...)` are called during the response/Fault flow; if they return `false`, the response might not continue being sent per dispatcher rules. **Do not return `false` to "pretend success" after an authentication failure**—handle the Fault/HTTP outcome explicitly.

### 7.2. Wss4jSecurityInterceptor for UsernameToken

A service whose contract requires **UsernameToken PasswordDigest** can use:

```java
import javax.security.auth.callback.CallbackHandler;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class SoapMessageSecurityConfiguration {

    @Bean
    Wss4jSecurityInterceptor soapInboundSecurity(
            @Qualifier("partnerSecretCallback")
            CallbackHandler callback) {

        Wss4jSecurityInterceptor security =
            new Wss4jSecurityInterceptor();

        security.setValidationActions("UsernameToken");
        security.setValidationCallbackHandler(callback);
        security.setValidateRequest(true);
        security.setSkipValidationIfNoHeaderPresent(false);
        security.setBspCompliant(true);
        return security;
    }
}
```

Explanation:

- `validationActions("UsernameToken")` instructs WSS4J to process a UsernameToken action; it **does not automatically require Signature/Encryption**.
- `partnerSecretCallback` must be a **real bean** that supplies credentials or performs verification via the proper WSS4J/credential provider mechanism; never load passwords from hard-coded source files.
- `setValidateRequest(true)` enables validation for inbound requests.
- `setSkipValidationIfNoHeaderPresent(false)` prevents skipping validation when the Security Header is missing, **though you must test the actual behavior of both the chain and endpoint mapping**.
- `setBspCompliant(true)` enforces WS-I Basic Security Profile requirements; do not relax the profile just to accept a non-compliant client.

**Important:** merely declaring a `Wss4jSecurityInterceptor` bean **is not enough**. You must attach it to the Spring-WS endpoint interceptor chain, have a suitable SOAP message factory, and test real requests.

### 7.3. A Callback Handler Is Not a Simple PasswordEncoder

Example `CallbackHandler` supplying a shared secret to WSS4J:

```java
import java.io.IOException;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;
import org.apache.wss4j.common.ext.WSPasswordCallback;

public final class PartnerSecretCallback implements CallbackHandler {
    private final PartnerSecretStore secrets;

    public PartnerSecretCallback(PartnerSecretStore secrets) {
        this.secrets = secrets;
    }

    @Override
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {
        for (Callback item : callbacks) {
            if (!(item instanceof WSPasswordCallback pwd)
                    || pwd.getUsage() !=
                        WSPasswordCallback.USERNAME_TOKEN) {
                throw new UnsupportedCallbackException(item);
            }

            String sharedSecret =
                secrets.forPartner(pwd.getIdentifier());
            if (sharedSecret == null) {
                throw new IOException("Invalid UsernameToken");
            }
            pwd.setPassword(sharedSecret);
        }
    }
}
```

`PartnerSecretStore` is an **application-defined abstraction**, not a built-in Spring interface. In real source code, it needs an implementation backed by a secret manager/credential store, distinguishing realms/tenants and managing rotation, expiry, and rate limits. The callback must not treat `wsse:Username` directly as proof of authorization; WSS4J must verify the **password/digest** and nonce, timestamp, and replay rules.

**Design trade-off:** OASIS UsernameToken `PasswordDigest` uses a shared secret for verification; a backend storing only salted BCrypt/Argon2id hashes **cannot directly recompute the digest** from the original password. Do not "fix" this by giving the stored password hash to the client to use as a shared secret. Choose PasswordText over TLS with an appropriate verifier, an equivalent protected credential, or X.509/mTLS/signature based on the threat model and contract.

### 7.4. Replay Cache and Time

If the policy requires UsernameToken Nonce/Created:

- Nonce must be freshly generated by the client with high entropy;
- Created must fall within the freshness/future-skew window;
- The server must not accept the same nonce again within the window;
- **Multi-node** deployments must use an appropriate shared cache and handle races/failures; a local map on node A does not know nonces already accepted by node B;
- When the cache is unavailable, avoid **fail-open** behavior that lets requests bypass replay detection;
- The application still needs **idempotency** for operations with side effects such as `CancelOrder` or `ChargePayment`.

Spring-WS versions that expose `setValidationReplayCache(ReplayCache)` can be configured as:

```java
import org.apache.wss4j.common.cache.ReplayCache;

// Inside the soapInboundSecurity bean, if supported by the version:
security.setValidationReplayCache(distributedReplayCache);
```

`distributedReplayCache` is a WSS4J `ReplayCache` bean tested with the deployment's real backend/configuration; **no adapter turns a local cache into a distributed one just by bean name**. `setValidationReplayCache` exists in Spring-WS **4.1.4** and should be checked against your current version before copying configuration.

**Do not confuse `wsu:Created` inside UsernameToken with a separate `wsu:Timestamp` action.** If both `UsernameToken` and `Timestamp` are required, the validation policy must configure/check **both** per WSDL/WS-SecurityPolicy; one action does not substitute for validating the other.

### 7.5. Registering the Interceptor Properly in Spring-WS

```java
import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class SoapInterceptorsConfiguration implements WsConfigurer {
    private final Wss4jSecurityInterceptor security;

    public SoapInterceptorsConfiguration(
            @Qualifier("soapInboundSecurity")
            Wss4jSecurityInterceptor security) {
        this.security = security;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(security);
    }
}
```

The application needs **one `@EnableWs` Spring-WS configuration** (e.g., section 5.4) for `WsConfigurer` to be used. Do not confuse `addInterceptors(...)` here with `HttpSecurity.addFilterBefore(...)`; those are two extension points of **two different systems**.

When combining authentication, XSD validation, logging, and tracing interceptors, design the **processing order** so sensitive payloads are not logged before checks; parser protection and quotas at the HTTP/MIME parser belong at an earlier layer. When multiple `WsConfigurer` beans contribute interceptors, check the actual order. Simply relying on `interceptors.add(security)` does not prove another validator won't run before it.

### 7.6. Signature, Encryption, and Attachment Security

If the contract requires a signed SOAP Body, `validationActions` may need `Signature` and a configured truststore/`Crypto`:

```java
// Illustrates a more complete/alternative policy;
// lacks validationSignatureCrypto/WS-SecurityPolicy, so this is
// NOT a complete production configuration.
security.setValidationActions("UsernameToken Timestamp Signature");
```

This is **not** just adding three nice words: it requires certificate trust, a signed-parts policy, replay/timestamp checks, KeyInfo/reference checks, XML canonicalization, and proper WSS4J configuration.

**UsernameToken PasswordDigest does not sign the Body.** TLS protects data on **each TLS hop**, but if SOAP intermediaries terminate TLS and can alter XML, you need XML Signature verifying the **exact nodes used**; for MTOM/SwA attachments, you must also determine **whether the file bytes are covered by the signature**. Never assume any arbitrary `ds:Signature` protects the entire message.

## 8. Three SOAP Protection Models to Distinguish

A service may choose **HTTP-only authentication**, **WS-Security-only authentication over HTTPS**, or **a combination**. The decision must be agreed upon in the contract/policy and tested end-to-end.

### 8.1. Model A — HTTP Authentication Without Requiring UsernameToken

```text
HTTPS / mTLS per policy
    ↓
SecurityFilterChain /ws/**:
    HTTP Basic or OAuth2 Bearer token → authenticated
    ↓
MessageDispatcherServlet / EndpointInterceptor
    (safe logging, validation, SOAPAction policy ...)
    ↓
@Endpoint / application authorization
```

This model makes sense when both parties agree on **HTTPS + HTTP authentication** and there is no WS-Security Message Security requirement in the contract. **Do not add UsernameToken just to "have two layers"**, as it can complicate credential lifecycles without mitigating a concrete risk.

**However, HTTP authentication does not sign the SOAP Body end-to-end** when requests traverse an intermediary capable of modifying XML outside a TLS hop. If multi-hop message integrity is required, add appropriate signatures/policies or change the trust boundary architecture.

### 8.2. Model B — HTTP permitAll for POST With Mandatory WS-Security

A legacy system may stipulate that partners only send `wsse:UsernameToken` or a SOAP Signature, without HTTP Basic/Bearer. In that case, the HTTP layer **does not require an HTTP principal**, though it can still retain Spring Security filters for protection headers/firewall and scope/method restrictions. Perform authentication in WSS4J:

```java
// ALTERNATIVE to the HTTP Basic configuration in section 5.
// Do not register two @Order(1) chains for /ws/** simultaneously.
@Bean
@Order(1)
SecurityFilterChain soapWsSecurityOnlyHttpChain(HttpSecurity http)
        throws Exception {
    http.securityMatcher("/ws/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/ws/orders.wsdl")
                .permitAll()
            .requestMatchers(HttpMethod.POST, "/ws/**")
                .permitAll() // HTTP entry only; SOAP auth remains mandatory.
            .anyRequest().denyAll())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(csrf -> csrf.ignoringRequestMatchers("/ws/**"));
    return http.build();
}
```

This is an **alternative configuration snippet**, using the imports/annotations from section 5, not an additional bean in the same app. Allowing SOAP POST through the HTTP `SecurityFilterChain` **does not make the endpoint public** as long as the **WSS4J interceptor is mandatorily applied to every protected operation**.

The biggest risks of this model are:

- Forgetting an `@Endpoint`/operation that lacks the interceptor;
- `skipValidationIfNoHeaderPresent=true` or invalid headers still being processed;
- Another URL/servlet path reaching the same business service while bypassing WS-Security;
- An unmapped endpoint or malformed XML occurring before SOAP security, consuming resources;
- The WSS4J principal not being propagated properly into application authorization;
- Replay cache/clock policy failing to operate across multiple nodes.

**Separate public and protected SOAP endpoints into distinct servlets/bindings or use verified interceptor mappings.** Never use `permitAll` for convenience and then let the application service blindly "trust" `wsse:Username`.

### 8.3. Model C — Requiring Both HTTP and WS-Security

```text
HTTPS / mTLS
    ↓
HTTP Basic or Bearer
  → HTTP principal = partner-gateway-A
    ↓
WSS4J UsernameToken/Signature
  → SOAP security identity = partner-business-A
    ↓
Identity binding policy:
  Are HTTP partner A ↔ SOAP partner A allowed together?
    ↓
Application authorization
    ↓
SOAP response / Fault
```

This model may fit when:

- The gateway requires OAuth2/Bearer/mTLS for access to the private API;
- The partner's SOAP contract **still mandates WS-Security UsernameToken/Signature**;
- There is a need to authenticate the **transport client** and **business sender** separately;
- End-to-end integrity across intermediaries is required.

However, **two credentials do not automatically produce "double security"** if they share the same secret, are logged together, share a bypass path, or their principals are never reconciled. If the HTTP principal is partner A while the SOAP Header claims partner B, the system needs an **explicit identity binding policy** (allow, map, or reject), rather than silently taking whichever token is processed last.

### 8.4. Architecture Selection Matrix

| Requirement | Model to Consider | Additional Protections Needed |
| --- | --- | --- |
| Internal M2M, client has OAuth2 access token, hop-by-hop TLS suffices | HTTP-only may suffice. | Rate limit, authorization, XSD, proxy trust, TLS, observability. |
| Legacy partner mandates UsernameToken and cannot send HTTP credentials | WS-Security-only at SOAP + HTTPS. | Mandatory SOAP interceptor, replay cache, XML parser/quotas, principal mapping. |
| Gateway requires mTLS/Bearer, SOAP contract requires Signature | Combined HTTP/transport + WS-Security. | Truststore, signature signed-part checks, identity binding, authorization. |
| Multiple nodes accepting UsernameToken PasswordDigest | Model with WS-Security + distributed replay cache. | Created/future-skew validation, cache failure mode, idempotency. |
| Web UI using cookies calls SOAP | Do not exempt CSRF just because it is SOAP; consider separating APIs. | CSRF token, browser cookie/session/CORS policy, origin testing. |
| Sensitive data traversing SOAP intermediaries | Appropriate WS-Security Signature/Encryption, potentially with HTTPS. | Node trust, key/certificate lifecycle, signed-attachment coverage. |

**Do not force one protection model onto every service simply because the stack supports it.** Choose based on the network trust model, partners, WSDL/WS-SecurityPolicy, data sensitivity, side-effect impact, and operational capability.

## 9. Who Is the Principal? Do Not Mix HTTP Authentication and SOAP UsernameToken

### 9.1. Spring SecurityContextHolder Reflects the Authentication Set by the HTTP Chain

When HTTP Basic/Bearer validation succeeds, Spring Security can store the verified `Authentication` in the request's `SecurityContext`. Application services can typically read it via:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication == null || !authentication.isAuthenticated()) {
    throw new SecurityException("HTTP principal is not authenticated");
}
```

This is only an **API fragment**, not complete authorization. Some contexts may hold an `AnonymousAuthenticationToken` where `isAuthenticated()` can return true; to require a real identity, use Spring Security authorization rules or check the type/principal/authorities properly, **never relying on a lone boolean**.

**Critical warning:** If the HTTP chain is configured with `permitAll` and the server **only** authenticates via a simple WSS4J callback, `SecurityContextHolder` **does not automatically** contain the principal from SOAP UsernameToken. A callback that merely supplies a password to WSS4J can verify the token without creating a Spring Security `Authentication`.

### 9.2. When Using Spring Security Integration for WSS4J

Spring-WS provides `SpringSecurityPasswordValidationCallbackHandler` (depending on version), helping integrate credential validation with Spring Security `UserDetailsService` and principal details. However:

- Verify the **actual authentication behavior** and `PasswordEncoder`/`UserDetailsService` setup.
- PasswordDigest has different shared-secret/equivalent requirements from a one-way salted password hash; do not assume every user store can verify Digests.
- Check **roles/authorities/tenant context** and security context lifecycle across callbacks.
- If the application has **two authentication sources**, define identity priority/binding so a SOAP callback does not inadvertently overwrite the HTTP principal of a different caller without reconciliation.

Some architectures **keep the two identities separate** and construct a policy-verified `EffectivePartnerIdentity` before entering the domain service, rather than overwriting `SecurityContextHolder` mid-flight.

### 9.3. Identity Binding Pattern With Two Sources

Suppose:

```text
HTTP JWT principal = gateway-client-17
SOAP UsernameToken principal = supplier-A
Allowed binding table:
  gateway-client-17  → supplier-A
  gateway-client-18  → supplier-B
```

The application must prove **both identities were verified by authoritative sources**, then check `(httpPrincipal, soapPrincipal)` against the allowlist mapping. Matching raw string names from the request is insufficient:

```java
// Pseudocode with application-specific typed abstractions:
public EffectivePartnerIdentity resolve(
        VerifiedHttpIdentity httpIdentity,
        VerifiedSoapIdentity soapIdentity) {
    if (!bindingPolicy.isAllowed(
            httpIdentity.clientId(), soapIdentity.partnerId())) {
        throw new PartnerIdentityMismatchException();
    }
    return new EffectivePartnerIdentity(
        soapIdentity.partnerId(),
        httpIdentity.clientId());
}
```

`VerifiedHttpIdentity`/`VerifiedSoapIdentity`/`bindingPolicy` are **application-defined types**, not pre-built Spring beans. Inputs must originate from **validation results**, not by parsing raw `Authorization` or `wsse:Username` and labeling them "Verified".

When WS-Security authentication is not in the contract, do not fabricate a dummy `VerifiedSoapIdentity` just to reuse this logic. Only enforce binding between sources that genuinely exist and have been verified.

### 9.4. Operation-Level and Resource-Level Authorization

Suppose partner A holds `ORDER_READ` permission but may only view their own orders. Spring Method Security can be used at the **application service layer**:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final PartnerAuthorizationPolicy policy;

    public OrderApplicationService(
            OrderRepository orders,
            PartnerAuthorizationPolicy policy) {
        this.orders = orders;
        this.policy = policy;
    }

    @PreAuthorize("hasAuthority('ORDER_READ')")
    public OrderSummary findVisibleOrder(
            String orderId, AuthenticatedPartner partner) {
        if (!policy.mayRead(partner.partnerId(), orderId)) {
            throw new AccessDeniedOrderException();
        }
        return orders.findVisibleForPartner(orderId, partner.partnerId());
    }
}
```

This is an **illustrative example separated into distinct Java classes**; `OrderRepository`, `PartnerAuthorizationPolicy`, `AuthenticatedPartner`, `OrderSummary`, and `AccessDeniedOrderException` are application abstractions. For `@PreAuthorize` to take effect, **`@EnableMethodSecurity`** must be enabled and calls must go through the proper Spring-managed proxy; do not assume the annotation works on internal `this.method(...)` self-invocations.

This pattern enforces **two independent constraints**:

1. Broad `ORDER_READ` authority from the authenticated security context.
2. **Resource-level** permission based on the validly mapped partner.

In a **WS-Security-only** model, if the principal/authorities are not bridged into Spring Method Security, `@PreAuthorize` may see an anonymous user or no authorities. In that case, implement the integration accurately or enforce authorization in the application service using the verified `AuthenticatedPartner`—never turn off method security for SOAP requests.

### 9.5. Principal Context and Async Execution

`SecurityContextHolder` uses a thread-bound context strategy in many Servlet configurations. When an endpoint delegates to `@Async`, an executor, a reactive pipeline, or a background job, **never assume the context automatically propagates**. Use Spring Security-supported context delegation mechanisms or pass a **compact/verified partner identity** as a business parameter; ensure context cleanup and avoid leaking principals between requests.

**Never store per-request identity in a singleton field `currentPartner`** inside an interceptor. Concurrent requests on the server will cause race conditions and cross-tenant data leaks.

## 10. An HTTP Security Rule Does Not Replace a SOAP Security Policy

### 10.1. HTTP Path/Method Alone Is Not Enough for Operation Authorization

Many SOAP services share **a single `POST /ws`** across dozens of operations:

```text
POST /ws: GetOrder
POST /ws: CancelOrder
POST /ws: ChargePayment
POST /ws: UploadDocument
```

Because the URL is identical, `requestMatchers(HttpMethod.POST, "/ws/**").authenticated()` only knows the user **has an HTTP identity**, not which operations they may invoke. Do not try to invent four artificial URL patterns just because there are four Java methods. Authorize operations at the **application/endpoint layer**, based on the QName/WSDL operation and verified identity, then verify data-level access.

### 10.2. SOAPAction Is Not Authorization

`SOAPAction` is metadata of the SOAP 1.1 HTTP binding; SOAP 1.2 typically uses the `action` parameter of `Content-Type`. Clients can set these values arbitrarily, and they do not prove an operation is authorized.

If the system routes via `@SoapAction` or a gateway filters by action, verify that the action/Body QName/WS-Addressing action are **consistent with the contract**, and still enforce authorization. **Do not assume a valid SOAPAction means the payload was signed or authenticated.**

### 10.3. XSD Validation Remains an Independent Step

A request carrying both a valid HTTP Bearer token and a valid UsernameToken can still omit required fields, have the wrong QName, violate `xs:sequence`, or contain oversized XML. `PayloadValidatingInterceptor` or the validation layer must check data against the XSD, while the application service enforces domain invariants.

**Do not infer that passing WSS4J validation also validates the XSD payload.** Conversely, valid XSD does not prove the caller is authenticated.

### 10.4. Why Must the Scope of a SOAP Interceptor Be Checked?

`WsConfigurer.addInterceptors(...)` typically adds interceptors to endpoint mappings managed by `@EnableWs`. If a project has:

- Both public and protected SOAP operations;
- Multiple servlets/contexts with different policies;
- Custom endpoint mappings or a raw `WebServiceMessageReceiver`;
- SOAP messages passing through a proxy before the dispatcher;

then you must not assume one WSS4J bean automatically protects **every path into business code**. It is best to **separate protected endpoint groups/servlets** or configure tested endpoint-specific interceptor mappings; avoid setting `setSkipValidationIfNoHeaderPresent(true)` globally and hoping sensitive operations will reject missing headers on their own.

### 10.5. Do Not Register the Same Security Layer in Two Places Because Names Sound Similar

`EndpointInterceptor` is not `jakarta.servlet.Filter`. Attempting to call:

```java
// Architecturally/type-wise wrong: Wss4jSecurityInterceptor
// cannot be placed directly into Servlet FilterChainProxy.
http.addFilterBefore(wss4jSecurityInterceptor, SomeServletFilter.class);
```

will not create a working WS-Security pipeline. Use `WsConfigurer.addInterceptors` or **Spring-WS** endpoint mapping configuration for WSS4J; use Spring Security filters for HTTP.

## 11. HTTP 401/403 vs. SOAP Security Fault vs. Business SOAP Fault

### 11.1. The HTTP Layer Can Block Before Any SOAP Envelope Exists

When a request lacks HTTP Basic credentials and the chain requires `authenticated()`, Spring Security can return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="..."
Content-Length: 0
```

**This is an illustrative response**, not a guarantee that every Spring Security entry point returns `Content-Length: 0`; some deployments return HTML/JSON error bodies or other headers. The key takeaway: **HTTP 401 does not have to contain a SOAP Envelope**. Clients must not attempt to parse a non-SOAP `401` as a `GetOrderResponse` or a SOAP Fault.

If the HTTP principal is authenticated but lacks sufficient authority under the HTTP rule, or is rejected by the CSRF filter, the response may be **HTTP 403 Forbidden**, also not necessarily SOAP.

### 11.2. WS-Security Errors Occur Once a SOAP Message Exists

If the HTTP chain lets the request through, but `Wss4jSecurityInterceptor` detects a missing/invalid UsernameToken or Signature, Spring-WS can generate an appropriate **SOAP Security Fault**:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Security validation failed</faultstring>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

This is a **safe illustrative form**, not a fixed XML template emitted by every WSS4J version. The fault code may be a specific WS-Security QName (such as `FailedAuthentication`/`InvalidSecurity`), and SOAP 1.2 uses `Code`/`Reason`/`Detail` instead of the SOAP 1.1 structure. The HTTP status for a SOAP Fault also depends on the SOAP version/binding/message receiver and the specific error; **do not force every WSS4J fault to return HTTP 401**.

Clients must distinguish:

- Unable to connect / TLS certificate failure → **transport error**.
- HTTP 401/403/413/415 from filter/ingress → **HTTP boundary error**, possibly without SOAP.
- Invalid SOAP Header/Signature/UsernameToken → **WS-Security SOAP Fault** if infrastructure could construct a SOAP message.
- XSD or business policy violation → **SOAP validation/business Fault** per contract.
- Successful SOAP response → process JAXB/XSD payload normally.

### 11.3. ExceptionTranslationFilter Does Not Automatically Understand the Business SOAP Fault Contract

Spring Security's `ExceptionTranslationFilter` handles `AuthenticationException`/`AccessDeniedException` passing through the HTTP security filter chain to produce HTTP authentication/authorization responses. It is **not** `SoapFaultMappingExceptionResolver` and will not automatically generate an XML `OrderFaultDetail` inside the SOAP Body.

For a SOAP application service using `@PreAuthorize` or throwing `AccessDeniedException`, the outcome depends on:

1. Does an appropriate Spring-WS exception resolver **translate the exception into a SOAP Fault**?
2. Or does it escape Spring-WS and get handled by HTTP/Spring Security error handling?
3. Have the message headers/Body already been committed?

**Never promise that every `@PreAuthorize` denial in a SOAP endpoint automatically becomes a SOAP Fault with the published code.** If the contract specifies a typed `AccessDeniedFault` or `OrderFaultDetail`, configure and test exception mapping in Spring-WS while ensuring raw exception messages, role lists, account existence, or stack traces are not leaked.

### 11.4. Layer-by-Layer Error Matrix

| Scenario | Layer Usually Handling It | Possible Output | Does Business Endpoint Run? |
| --- | --- | --- | --- |
| Missing HTTP Basic header | SecurityFilterChain | HTTP `401` + challenge, no SOAP. | No. |
| Invalid/expired HTTP bearer token | HTTP authentication | HTTP `401`/token error per resource server. | No. |
| HTTP principal lacks URL authority | HTTP authorization | HTTP `403`. | No. |
| Missing CSRF token on browser endpoint requiring CSRF | `CsrfFilter` | HTTP `403`. | No. |
| Invalid TLS/mTLS certificate | TLS/ingress | Connection rejected; no HTTP/SOAP yet. | No. |
| Passes HTTP but missing required `wsse:Security` | WSS4J interceptor | SOAP Security Fault if message can be parsed/mapped. | No. |
| Wrong UsernameToken password/digest | WSS4J interceptor | SOAP Security Fault. | No. |
| Replayed nonce or stale Created | WSS4J/policy | SOAP Security Fault. | No. |
| Malformed SOAP XML or dangerous XML entities | XML parser/message factory | HTTP/protocol error or Fault depending on layer. | No. |
| SOAP Body violates XSD | `PayloadValidatingInterceptor` or validation layer | SOAP validation Fault. | Should not. |
| Valid token, but requests unauthorized order | Application authorization | Business/security Fault per contract, or HTTP error if exception mapping differs. | May enter service, but must **cause zero unauthorized side effects**. |
| Unexpected JDBC error | Application/exception resolver | Server/Receiver Fault with generic public message. | May have entered service; rollback required. |
| Valid SOAPAction, wrong Body QName | EndpointMapping | No endpoint mapping/protocol error; not automatically authorized. | Wrong/no operation. |
| Gateway `413/415/502/504` | Proxy/transport | HTTP status, possibly HTML/JSON/empty body. | Might not reach server; timeout can occur after server processed it. |

### 11.5. Blocking Requests Should Not Leak Resource State

Suppose partner A attempts to query an `orderId` belonging to partner B. A SOAP Fault such as:

```xml
<err:code>ORDER_OWNED_BY_ANOTHER_PARTNER</err:code>
```

can reveal that the resource **exists and belongs to someone else**. For sensitive workflows, the contract may return an existence-hiding error like `ORDER_NOT_FOUND` or a generic access error. The choice depends on the threat model/product policy; **never return internal IDs, SQL, role names, or raw UsernameTokens** just to make debugging easier for the client.

## 12. Combining Properly With TLS, Proxies, Certificates, and XML Security

### 12.1. TLS and Channel Requirements

Spring Security can enforce HTTPS policies at the HTTP layer, such as `requiresChannel(...requiresSecure())` per the corresponding API. However, if a proxy **terminates TLS**, the backend Servlet may see an internal HTTP connection; requiring a secure channel on the backend without trusted-forwarded-header handling can cause a **redirect loop** or reject valid requests.

Choose a clear design:

- TLS/mTLS at the gateway/ingress and protect backend hops by network policy, or
- TLS directly at the container, or
- Both according to organizational security standards.

If using `Forwarded`/`X-Forwarded-Proto`, trust headers only from **designated proxies**—never accept them as proof of a secure channel supplied by external clients. Verify `Host`, SNI, certificate hostname, and the WSDL `soap:address` from the public URL.

### 12.2. mTLS Does Not Automatically Create an Authenticated Spring Security Principal

A gateway verifying client certificates knows that a caller is "partner A." However, Spring Security on the backend **does not by default** receive the same certificate chain or a verified `Authentication`. To use X.509 authentication at the Servlet layer, configure HTTP X.509/mTLS mapping matching the transport. If identity is passed via a proxy-added header, **the backend must trust it only when the connection arrives from a trusted proxy and any client-supplied header was stripped/overwritten**.

**Never treat a public `X-Client-Cert` or `X-Forwarded-User` header as credentials.** An arbitrary header without a clear trust boundary can be spoofed.

### 12.3. The XML Parser Must Be Hardened Before/Independently of WSS4J

Before WSS4J verifies a signature or token, the SOAP factory may need to parse the Envelope and endpoint mapping may inspect the Body QName. Therefore, you must:

- Cap HTTP body/header bytes, receive rate, timeouts, concurrency, and XML depth/nodes.
- Disable or restrict DTD/external entity resolution and `SchemaFactory`/`TransformerFactory` access to external resources.
- Guard against entity expansion, oversized Base64, overly long `Nonce`/`Username`, and namespace abuse.
- Limit MIME parts/MTOM attachment bytes and decompression ratios.
- Check for duplicate `wsu:Id`, signed references, XML Signature wrapping, and canonicalization issues.
- Never mutate SOAP XML after signature validation in a way that causes the application to consume a different unverified node.

A filter **should not read the entire SOAP Body just for logging**, because that can consume `ServletInputStream`, retain secrets/PII on the heap, and break subsequent parsing in `MessageDispatcherServlet`.

### 12.4. Independent SOAP WS-SecurityPolicy and HTTP Contracts

| HTTP/Transport Contract | SOAP/Message Contract |
| --- | --- |
| HTTPS, mTLS, HTTP Basic/Bearer | UsernameToken, Timestamp, XML Signature/Encryption |
| URL/method, `Content-Type`, `SOAPAction` | SOAP Header role, `mustUnderstand`, signed parts |
| Proxy, ingress auth, HTTP 401/403/413/415 | SOAP Fault, QName, typed detail |
| Request size/rate-limit, TLS certificate trust | XSD/WSDL, JAXB, token replay, signature trust |

**Do not assume `DefaultWsdl11Definition` automatically publishes the full HTTP SecurityFilterChain policy or WS-SecurityPolicy.** Document the contract/WS-Policy and provide a clear partner test environment: WSDL describes the SOAP binding, while HTTP gateway security and WS-Security assertions must be managed explicitly.

### 12.5. Credential Lifecycle and HTTP/SOAP Hardening

In production:

- HTTP Basic secrets, JWT issuer/JWK config, WS-Security shared secrets, and private keys have **different lifecycles and rotation schedules**.
- Never put passwords/keys into Java literals, Git, Markdown fixtures, or logs.
- Avoid sharing the same shared secret across multiple partners whenever possible.
- Enable monitoring for authentication failures, replay detections, certificate expiry, authorization denials, unavailable caches, and rate limits.
- Never allow authentication to succeed when the secret manager or replay cache fails.
- Distinguish the HTTP `WWW-Authenticate` header from SOAP Fault details containing diagnostic support codes.
- Audit using normalized correlation IDs; avoid turning arbitrary usernames, tokens, or `SOAPAction` values into high-cardinality metric labels.

## 13. Layer-by-Layer Testing: Avoid a False Sense of Security

### 13.1. Boundary-Based Test Pyramid

| Test Type | What It Verifies | What It Does Not Verify |
| --- | --- | --- |
| **Spring Security filter tests** | HTTP chain matcher, 401/403, auth provider/CSRF, role rules. | WSS4J tokens, XML Signature, JAXB endpoint. |
| **MockWebServiceClient** | Spring-WS endpoint mapping, `EndpointInterceptor`, SOAP Header/Fault, JAXB. | Servlet `SecurityFilterChain` and real HTTP TLS/proxy. |
| **MockWebServiceServer** | `WebServiceTemplate` SOAP request, client callbacks/interceptors, SOAP Header. | Wire HTTP headers, certificate trust, and gateway routing. |
| **Servlet HTTP integration test** | Request traversing filter chain + servlet + SOAP stack, status, MIME, SOAP response. | May not test TLS/mTLS if running on localhost HTTP. |
| **Full HTTPS/proxy/mTLS integration** | Certificates/hostnames, real routes, forwarded headers, WS-Security, and SOAP outcomes. | Security/load of large files if using only small fixtures. |
| **Security/load test** | Clustered replay cache, XML abuse quotas, identity mismatch, resource pressure. | Does not automatically prove legacy WSDL/XSD client compatibility. |

**Do not run `MockMvc` against Spring MVC `DispatcherServlet` and conclude it exercised `MessageDispatcherServlet`.** To test Servlet HTTP + real SOAP together, run the app on a random port/embedded container or use a test harness that accurately represents the SOAP servlet registration.

### 13.2. HTTP × SOAP Matrix

| HTTP Credentials | SOAP Security | Body/Authorization | Expected Outcome |
| --- | --- | --- | --- |
| Missing | Any | Valid or not | HTTP chain **must block entry to the SOAP servlet** in models requiring HTTP auth. |
| Wrong HTTP Basic | Valid SOAP token | Valid | HTTP 401; do not accept the SOAP token to bypass HTTP policy. |
| Valid HTTP Basic | Missing WSSE Header | Valid | SOAP security rejects if WSS4J is mandatory. |
| Valid HTTP Basic | Wrong Digest | Valid | SOAP security rejects; business logic is not invoked. |
| Valid HTTP Basic | Duplicate Nonce | Valid | SOAP security rejects replay. |
| Valid HTTP Basic | Valid WSSE | Wrong Body QName | Must not dispatch to the wrong operation. |
| Valid HTTP Basic | Valid WSSE | Invalid XSD | Schema/business validation rejects. |
| Valid HTTP Basic | Valid WSSE | Unauthorized for order | Application authorization rejects. |
| Valid HTTP Basic | Valid WSSE | HTTP A / WSSE B fails binding policy | Identity mismatch rejects. |
| Valid HTTP Basic | Valid WSSE | Authorized, valid XSD | Success response per WSDL. |
| No HTTP auth (SOAP-only model) | Valid WSSE | Authorized | Success after WSS4J + app authorization. |
| No HTTP auth (SOAP-only model) | Missing WSSE | Any | Reject before business logic, even with HTTP `permitAll`. |

**Warning:** Do not test using a single static token and expect repeated requests to succeed when a replay cache is enabled. For a new valid request, the WSS4J client must generate a **fresh Nonce/Created**; to test replay, resend the **exact envelope/token already used** rather than invoking the client interceptor a second time to generate a new token.

### 13.3. HTTP Integration Test for the Chain

Example Java 17+ and Spring Boot **3.x** test running a Servlet container on a random port. The test only illustrates **HTTP 401** under the section 5 configuration; it does not verify HTTPS because the local test uses HTTP:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class SoapHttpBoundaryIT {
    @LocalServerPort
    int port;

    @Test
    void unauthenticatedSoapPostIsChallenged() throws Exception {
        String xml = """
            <soap:Envelope
              xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
              <soap:Body/>
            </soap:Envelope>
            """;

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:" + port + "/ws/"))
            .header("Content-Type", "text/xml; charset=utf-8")
            .POST(HttpRequest.BodyPublishers.ofString(
                xml, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response =
            HttpClient.newHttpClient().send(
                request, HttpResponse.BodyHandlers.ofString());

        assertEquals(401, response.statusCode());
        assertTrue(
            response.headers().firstValue("WWW-Authenticate").isPresent());
    }
}
```

This is an **illustrative integration test**: the test context must include the HTTP Basic security chain, servlet mapping, and a suitable authentication provider. If the test returns 403 or 404, check **whether the `/ws/**` matcher matches `/ws/`**, the fallback chain, method, and servlet—never rewrite the assertion to 403/404 to mask a bug.

**Additional precondition:** if the app enforces HTTPS on the local container, replace the HTTP call with an HTTPS test client/valid truststore. This tests **chain logic** where local HTTP is permitted, not a recommendation to deploy SOAP Basic over plaintext in production.

### 13.4. Testing the SOAP Security Interceptor Without the HTTP FilterChain

`MockWebServiceClient` dispatches requests directly to the Spring-WS dispatcher in the test context. Example sending a SOAP 1.1 Envelope **missing the WS-Security Header**:

```java
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.test.server.MockWebServiceClient;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.server.RequestCreators.withSoapEnvelope;

MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

StringSource message = new StringSource("""
    <soap:Envelope
      xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
      xmlns:ord="https://example.com/orders/v1">
      <soap:Body>
        <ord:GetOrderRequest>
          <ord:orderId>ORD-000123</ord:orderId>
        </ord:GetOrderRequest>
      </soap:Body>
    </soap:Envelope>
    """);

client.sendRequest(withSoapEnvelope(message))
    .andExpect((request, response) -> {
        assertInstanceOf(SoapMessage.class, response);
        assertNotNull(
            ((SoapMessage) response).getSoapBody().getFault());
    });
```

**This is a test body**, assuming `applicationContext` has `@EnableWs`, the mandatory WSS4J validation interceptor, SOAP factory, and matching endpoint. This snippet **does not** prove `SecurityFilterChain` ran, because the mock does not send an HTTP request through servlet filters. A thorough test should spy/mock the business service to confirm it **was not invoked** when WSSE is missing.

The exact SOAP Fault code emitted by WSS4J/exception resolvers must be verified against your deployment/contract; do not assume it is always `soap:Client` just because the Header is missing.

### 13.5. Testing SOAP Client Securement Before Sending HTTP

`MockWebServiceServer` can verify that a `WebServiceTemplate` client ran its securement interceptor and generated the SOAP Header:

```java
import javax.xml.namespace.QName;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.client.MockWebServiceServer;

import static org.springframework.ws.test.client.RequestMatchers.soapHeader;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

MockWebServiceServer server =
    MockWebServiceServer.createServer(securedTemplate);

QName wsse = new QName(
    "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd",
    "Security");

server.expect(soapHeader(wsse))
    .andRespond(withPayload(new StringSource("""
        <ord:GetOrderResponse
          xmlns:ord="https://example.com/orders/v1">
          <ord:orderId>ORD-000123</ord:orderId>
          <ord:status>CONFIRMED</ord:status>
        </ord:GetOrderResponse>
        """)));

GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-000123");
securedTemplate.marshalSendAndReceive(
    "https://api.example.com/ws", request);
server.verify();
```

This is an **illustrative test body**: `securedTemplate` is configured with JAXB and a client-side WSS4J `securementActions` interceptor; request/response classes are generated from XSD. `soapHeader(...)` only proves **the Header exists**; it does not prove the password/digest is valid, the nonce is fresh, the signature covers the Body, TLS works, or the server accepts the principal.

### 13.6. Testing Both Layers Within the Same HTTP Request

This is the most important test in the lesson:

1. Call **POST /ws/** with no HTTP credentials but a valid SOAP Header. If HTTP auth is mandatory, it must be blocked **at HTTP**.
2. Call with valid HTTP credentials but no `wsse:Security`. If WSSE is mandatory, it must be blocked **at SOAP**.
3. Call with valid HTTP credentials and WSSE belonging to different partner identities; if an identity binding policy exists, it must be rejected.
4. Call with both identities valid and an XSD-valid Body, but lacking access to `orderId`; application authorization must reject without leaking resource existence.
5. Call with everything valid; verify the endpoint returns the expected JAXB success response, headers, and SOAP version.
6. Resend the **exact same nonce token** already used; it must be rejected by the replay policy even though HTTP credentials are unchanged.
7. Disable or break one filter/interceptor **only inside an isolated test**; the test suite must detect the bypass, proving your assertions actually fail when protection is turned off.

**Never declare a system secure merely because two separate mock tests pass.** You must have at least one **integration test through the real HTTP servlet** proving that both filters and SOAP interceptors take effect together, including when a reverse proxy rewrites routes.

### 13.7. Additional Negative Tests for CSRF and Matchers

| Test | Risk Caught |
| --- | --- |
| `GET /ws/orders.wsdl`, `GET /ws/orders.xsd` per access policy | WSDL/XSD imports unintentionally return 401 or become public. |
| `POST /ws`, `/ws/`, `/ws/anything` per real URLs | A URL alias goes unprotected because matcher differs from servlet. |
| `POST /api/**` when SOAP CSRF is exempted | CSRF exemption accidentally applies to REST/UI. |
| Browser cookie sent to side-effecting SOAP endpoint | Re-evaluates CSRF threat model rather than relying on STATELESS. |
| `GET /ws/**` other than WSDL/XSD | `anyRequest().denyAll()` actually blocks. |
| Request to unknown path | Fallback SecurityFilterChain leaves no gap. |
| HTTP OPTIONS/preflight outside policy | CORS/HTTP methods do not widen SOAP access. |
| Two servlet contexts or non-root context path | Does the matcher truly cover the path to MessageDispatcherServlet? |
| HTTP Basic user A + WSSE partner B | Binding policy detects the mismatch. |
| Proxy adds fake `X-Forwarded-User` | Backend rejects it as an authenticated principal. |
| Valid HTTP auth, malformed SOAP payload | XML parser rejects safely without calling business logic. |

## 14. Diagnose by Layer Instead of Fixing the Wrong Config

### 14.1. Root-Cause Flow

```mermaid
flowchart TD
    A["SOAP call fails"] --> B{"Are TLS, proxy, and URL to app correct?"}
    B -->|No| C["Certificate, hostname, mTLS, routing, 413/415/502/504"]
    B -->|Yes| D{"Does an HTTP SecurityFilterChain match?"}
    D -->|No| E["securityMatcher, @Order, servlet path/context path"]
    D -->|Yes| F{"Does HTTP authentication/authorization pass?"}
    F -->|No| G["401/403, Basic/Bearer/CSRF, request matcher"]
    F -->|Yes| H{"Can SOAP Envelope/message factory parse?"}
    H -->|No| I["SOAP version, Content-Type, XML/MIME, XXE/limits"]
    H -->|Yes| J{"Do Endpoint mapping & WSS4J chain run properly?"}
    J -->|No| K["@EnableWs, WsConfigurer, QName, SOAPAction, interceptor order"]
    J -->|Yes| L{"Is WS-Security token/signature valid?"}
    L -->|No| M["Callback, secret, nonce/replay, clock, truststore"]
    L -->|Yes| N{"Are identity binding, XSD, and resource access valid?"}
    N -->|No| O["Principal mismatch, schema, app policy, SOAP Fault"]
    N -->|Yes| P["Business/response/transport, timeout, and idempotency"]
```

**Note on the "No SecurityFilterChain matches" branch:** an HTTP request can still reach the servlet when no chain matches. That can be a **security bypass**, not an automatic 404/403. Keep a fallback deny chain and test alias paths.

### 14.2. Common Troubleshooting Table

| Symptom | Likely Cause | Check First |
| --- | --- | --- |
| `POST /ws` returns `401` despite valid UsernameToken | HTTP Basic/Bearer policy requires its own credential. | `/ws/**` `SecurityFilterChain`, HTTP Authorization, authentication entry point. |
| SOAP security missing yet endpoint runs | WSS4J interceptor not attached, route bypass, wrong `skipValidation`. | `WsConfigurer.addInterceptors`, missing-header negative test, application spy. |
| `GET /ws/orders.wsdl` returns 401 | WSDL not `permitAll` or contract requires auth; wrong pattern/URL. | GET path, `@Order`, XSD imports, and publication policy. |
| `GET /ws/orders.wsdl` returns 404 | Wrong WSDL bean/servlet registration/proxy path. | `MessageDispatcherServlet` and `DefaultWsdl11Definition`; don't touch SOAP Header. |
| `POST /ws` returns 403 despite valid Basic | CSRF active, URL/method authority, or fallback deny. | Security decision logs, matcher, and CSRF policy. |
| `POST /ws/` allowed while `POST /ws` differs | Servlet mapping vs. URL matcher mismatch. | Wire path and context/servlet mapping. |
| REST UI loses CSRF after SOAP fix | `csrf.disable()` or overly broad exemption. | Separate chains and keep CSRF on browser policies. |
| SOAP Fault `InvalidSecurity` despite valid HTTP Basic | WSS4J validation is independent of HTTP. | WS-Security Header/action/profile/credential. |
| Valid WSS4J token yet `@PreAuthorize` sees anonymous | WSSE callback does not bridge principal to SecurityContext. | Authentication source and context lifecycle. |
| HTTP identity A and SOAP identity B both processed | No cross-layer identity binding. | Authenticated principal-pair mapping / tenant policy. |
| Business data leaks across tenants | Only checked `authenticated()`, missed resource access check. | Application authorization, repository filtering, principal mapping. |
| SOAP 1.2 reports VersionMismatch | Wrong message factory/binding/Content-Type. | SOAP version, Envelope namespace, MIME action parameter. |
| XML Signature valid yet app sees different Body | Signed reference/wrapping or node mutation flaw. | WSS4J signed-parts policy and ID uniqueness. |
| Malformed SOAP request never enters interceptor | Parser/endpoint mapping error occurs before interceptor. | Harden SOAP factory/parser; don't treat WSS4J as a request-size gate. |
| Large MTOM file causes OOM before auth | Proxy/SAAJ buffering, multipart parse, missing quotas. | Gateway max bytes, MIME caps, AXIOM caching, memory profile. |
| Public WSDL returns `http://internal-host` | Incorrect proxy forwarding/URL transformation. | Trusted forwarded headers, `soap:address`, public scheme. |
| Expired HTTP JWT accepted on SOAP-only route | HTTP chain `permitAll` per policy; JWT is unused. | Confirm intended model; never rely on unverified bearer headers. |
| Replayed request hitting node B still succeeds | Local replay cache or cache not wired into WSS4J. | Distributed cache, TTL, concurrency, WSS4J config. |
| `AccessDeniedException` becomes HTTP 403 instead of SOAP Fault | Spring-WS resolver doesn't catch exception before HTTP translation. | Exception mapping/handler chain and expected contract. |
| HTTP 500 returns HTML instead of SOAP Fault | Container/proxy generated error response, not SOAP message. | Response Content-Type, status, servlet logs, parser/error path. |
| Tokens/passwords appear in debug logs | SOAP payload logging/filter reading Header. | Redaction, trace config, access control. |

### 14.3. Enabling Diagnostics Without Leaking Secrets

To determine which chain applies, Spring Security offers useful logging around `DefaultSecurityFilterChain`/`FilterChainProxy`, request matchers, and filters. Spring-WS provides diagnostic logging for the dispatcher/mapping/interceptors. Enable verbose logging only in **controlled environments**.

Example metadata worth retaining:

```text
request_method=POST
request_path=/ws/
http_security_policy=soap-http-basic
http_auth_outcome=accepted
soap_operation=GetOrder
ws_security_outcome=rejected
public_reason=INVALID_SECURITY
correlation_id=req-20261127-001
duration_ms=31
```

These are **recommended log fields**, not auto-generated Spring output. Never log `Authorization`, Cookies, `wsse:Password`/Nonce/Digest, raw XML Signatures, private keys, full SOAP Headers, or stack traces containing secrets. Avoid using `orderId`, username, or correlation ID as high-cardinality metric labels.

### 14.4. Separating HTTP Filter Metrics From SOAP Business Metrics

Because the HTTP filter runs **before the SOAP dispatcher**, an HTTP 401 request has no actual `operation`. Do not parse the SOAP Body in a filter just to populate a metric label; record `http_path`/`http_outcome` at the HTTP layer, and record `soap_operation` at the SOAP layer once the dispatcher has resolved the QName.

Example counters:

```text
http_security_requests_total{policy, method, outcome}
soap_ws_security_total{operation, outcome, public_code}
soap_business_authorization_total{operation, outcome}
soap_fault_total{operation, category}
```

These are **illustrative metric names**. Use only label values from a controlled set; never use raw client-supplied URIs as labels.

## 15. Case Study: "I Already Have a JWT, Why Does SOAP Still Fail WS-Security?"

### 15.1. System Context

A company has a gateway supporting OAuth2 access tokens and a legacy partner system sending SOAP 1.1 with UsernameToken:

```text
Partner Java client
  Authorization: Bearer <test-token>
  SOAP Header: wsse:UsernameToken partner-A
  SOAP Body: GetOrderRequest
      ↓
HTTPS / company gateway
      ↓
SecurityFilterChain (JWT)
      ↓
MessageDispatcherServlet / Wss4jSecurityInterceptor
      ↓
@Endpoint / OrderApplicationService
```

The backend team configures:

```java
http.securityMatcher("/ws/**")
    .authorizeHttpRequests(a -> a.anyRequest().authenticated())
    .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()));
```

When tested, the partner sends a valid JWT, but the SOAP Header lacks a UsernameToken, resulting in a SOAP Security Fault. A developer proposes fixing it with:

```java
// ANTI-PATTERN: Skip auth when WS-Security Header is missing
security.setSkipValidationIfNoHeaderPresent(true);
```

This breaks the **contract requiring both identities/signatures** if Model C was agreed upon.

### 15.2. Analysis

1. Valid JWT → proves only that the **HTTP security rule** passed, not the WS-Security policy.
2. Missing SOAP Header → WSS4J rightly rejects when the contract mandates the token.
3. If the business **truly wants JWT only**, it must agree on **Model A**, update integration policy/WSDL/WS-Policy, and remove mandatory WS-Security validation in a controlled manner.
4. If the business wants **both**, the client must send a proper UsernameToken/Signature, manage both credentials, and the server must **map HTTP principal ↔ SOAP principal**.
5. Even when both are valid, a request accessing another tenant's order must still be rejected by the application.

**The fix is never a knee-jerk "let it pass" on whichever layer is raising an error.** First confirm the security policy, then choose a consistent architecture.

### 15.3. Migration Path From Legacy to JWT

```mermaid
flowchart TD
    A["Legacy: HTTPS + UsernameToken"] --> B["Identify current consumers/WS-Policy"]
    B --> C["Design new HTTP JWT/Identity policy"]
    C --> D["Run parallel versioned bindings/endpoints in controlled fashion if needed"]
    D --> E["Test un-regenerated old clients and new JWT clients"]
    E --> F["Test replay/signature/authorization/CSRF/proxy"]
    F --> G{"Are compatibility and security satisfied?"}
    G -->|Yes| H["Roll out, revoke old credentials, monitor"]
    G -->|No| I["Keep legacy contract, adjust migration"]
```

A clean solution can be **two versioned endpoints**: legacy `/ws/legacy` requires WS-Security, while new `/ws/v2` uses JWT + mTLS plus WS-Security Signature if needed. However, **that is a new contract/architecture decision**, not something Spring-WS grants automatically by tweaking `securityMatcher`.

### 15.4. Risk When a Fallback Inadvertently Exposes a Policy

Suppose the `@Order(1)` chain only matches `/ws/legacy/**`, while requests to `/ws/new` land on a `permitAll()` fallback because the team assumed the SOAP interceptor always authenticates. If the new interceptor has not been registered yet, a code path can end up with **neither HTTP auth nor WS-Security validation**.

Testing must cover:

- Every public and internal URL path through the reverse proxy;
- Both HTTP `GET` WSDL and `POST` SOAP;
- Missing/invalid versions of every required credential;
- Valid SOAP Body QName paired with wrong action/header;
- Requests carrying JWT A and WSSE B;
- Endpoints relocated across folders/paths/servlet mappings;
- Nonce replay across multiple nodes and unavailable-cache failure mode.

**Architectures with multiple chains have an even stronger need for a deny-by-default fallback and tests across all routes.**

## 16. Common Misconceptions and Anti-Patterns to Avoid

| Misconception / Wrong Practice | Why Is It Wrong? | Right Practice |
| --- | --- | --- |
| "`SecurityFilterChain` and `EndpointInterceptor` are the same thing." | One operates at Servlet HTTP, the other in the Spring-WS dispatcher. | Configure separately and test both. |
| "Having `@EnableWs` means HTTP is already protected by Spring Security." | `@EnableWs` configures Spring-WS; it does not create HTTP auth by default. | Define/enable the proper `SecurityFilterChain` or edge protection per architecture. |
| "Declaring a `Wss4jSecurityInterceptor` bean is enough." | The bean might not be registered in `EndpointMapping`. | Use `WsConfigurer.addInterceptors`/proper mapping and test missing headers. |
| "Spring Security filters run after JAXB." | HTTP filters run before the SOAP Servlet; JAXB happens during SOAP processing. | Classify requests by layer. |
| "Valid HTTP Basic means valid SOAP UsernameToken." | Two distinct credential types, formats, and validations. | Choose policy A/B/C explicitly. |
| "Valid SOAP UsernameToken means the HTTP chain must pass it through." | HTTP security can require Basic/Bearer independently. | Supply all required credentials or intentionally change contract/policy. |
| "UsernameToken automatically creates a Spring Security `Authentication`." | A simple WSS4J callback may only verify a shared secret. | Bridge identity explicitly and test Spring Security context. |
| "Having HTTP auth removes the need for resource authorization." | One partner may attempt to act on resources they do not own. | Authorize operations and tenant/resource access in the service. |
| "`@PreAuthorize` on any method will always run." | Requires `@EnableMethodSecurity`, proper Spring proxy, and no self-invocation. | Test denials on Spring-managed services. |
| "`authenticated()` on `/ws/**` distinguishes `GetOrder` and `CancelOrder`." | Multiple SOAP operations share a single POST URL. | Enforce operation/business authorization at SOAP/service layer. |
| "Valid `SOAPAction` means the operation is authorized." | Action is client-supplied, not a credential. | Validate action/QName binding along with real authz. |
| "Disabling CSRF is always right for SOAP." | Browsers with cookies or Basic credentials still carry CSRF risk. | Assess clients and scope exemptions strictly to M2M. |
| "`STATELESS` means CSRF is impossible." | Stateless HTTP Basic can still be browser ambient authentication. | Consider browser behavior and CSRF threat model. |
| "CORS replaces CSRF tokens." | CORS does not block all cross-origin side effects. | Use proper CORS/CSRF/session policies. |
| "`web.ignoring()` and `permitAll()` are identical." | `ignoring` bypasses Security filters; `permitAll` stays inside the chain. | Prefer `permitAll` for WSDL when appropriate. |
| "`securityMatcher` with `/**` and `requestMatchers` are the same." | `securityMatcher` selects the whole chain; `requestMatchers` authorizes within it. | Set clear `@Order`/scopes and fallbacks. |
| "Getting a fallback 403 proves the SOAP chain ran." | The fallback might catch a SOAP URL that missed the chain, hiding a matcher bug. | Assert exact 401/403/headers and chain logs, and test routes. |
| "`MockWebServiceClient` tests HTTP 401." | The mock runs the Spring-WS dispatcher, bypassing servlet security filters. | Run HTTP random-port/HTTPS integration tests. |
| "`MockMvc` MVC tests prove the SOAP servlet is protected." | It may only hit MVC `DispatcherServlet`, skipping `MessageDispatcherServlet`. | Run E2E tests through the real SOAP servlet. |
| "A SOAP Security Fault must always return HTTP 401." | It can be a binding-compliant SOAP Fault with a different status. | Classify SOAP vs. HTTP properly and test deployment behavior. |
| "`AccessDeniedException` automatically becomes a typed SOAP Fault." | Depends on Spring-WS resolver/exception translation. | Configure public fault mapping and test both HTTP/SOAP outcomes. |
| "UsernameToken PasswordDigest signs the SOAP Body." | Digest only covers Nonce/Created/shared secret. | Use WS-Security Signature when integrity is needed. |
| "A local replay cache is enough for a cluster." | Other nodes do not know which nonces were used. | Use a shared replay cache or verified distributed design. |
| "mTLS at the proxy means the backend already has an `Authentication`." | Identity propagation requires a trust boundary and mapping. | Configure X.509/binding policy, proxy header stripping, and tests. |
| "`SecurityInterceptor` blocks every XML bomb." | SOAP XML may be parsed before the interceptor runs. | Apply quotas/XXE hardening at ingress/parser. |
| "The `X-Forwarded-User` header is always trustworthy." | External clients can spoof it if proxies do not sanitize it. | Trust only from trusted proxies, sanitize/overwrite. |
| "A static partner field on the interceptor works fine." | A singleton serves multiple concurrent requests. | Use per-request context/verified identity abstractions. |
| "Increasing SOAP Header logging is safe for debugging." | Headers carry passwords, digests, tokens/signatures, and PII. | Redact and log only safe metadata. |

## 17. SecurityFilterChain and SOAP Interceptor Implementation Checklist

### HTTP / Servlet Boundary

- [ ] Identified **all actual SOAP URLs and HTTP methods**, including aliases, context paths, and reverse-proxy rewrites.
- [ ] Configured a `SecurityFilterChain` matching `/ws/**` or an explicit matcher suited to the servlet mapping/version.
- [ ] Correct `@Order`; `FilterChainProxy` selects the intended chain for each URL.
- [ ] Included a **deny-by-default fallback** or separate explicit policies for REST/UI/Actuator; unmatched requests cannot bypass.
- [ ] `GET WSDL/XSD` public/protected policy decided per contract, with import links verified.
- [ ] `POST SOAP` has a clear HTTP auth policy: Basic/Bearer/mTLS, or `permitAll` **only when** WS-Security is mandatory auth by design.
- [ ] HTTP Basic secrets/JWT/certificates managed securely; no hard-coded test credentials in production.
- [ ] TLS/hostname verification/mTLS, trusted proxies, and forwarded headers configured properly; never trust raw `X-Forwarded-User`.
- [ ] CSRF exemption scoped strictly to M2M after a threat assessment; browser endpoints remain protected.
- [ ] HTTP `401/403` and `WWW-Authenticate` verified; never assume a SOAP Envelope is present.
- [ ] HTTP request/header quotas, timeouts, rate limits, and parser hardening applied before SOAP processing.

### SOAP / Spring-WS Boundary

- [ ] `MessageDispatcherServlet` registered **once** and mapped to the expected URLs.
- [ ] `@EnableWs`, `WebServiceMessageFactory`, `EndpointMapping`, and `@Endpoint` follow the WSDL/XSD contract.
- [ ] `Wss4jSecurityInterceptor` is not merely a bean; it is attached to the Spring-WS interceptor chain for protected operations.
- [ ] Tested that **missing `wsse:Security` is rejected** when the operation mandates WSSE.
- [ ] `validationActions` matches WS-SecurityPolicy rather than merely checking for a `Signature`/`UsernameToken` tag.
- [ ] Callback/truststore properly verifies passwords/keys without leaking secrets.
- [ ] Nonce/Created/replay cache works; multi-node uses a distributed design and fails closed on cache errors.
- [ ] SOAP 1.1/1.2 Envelope/Header/Fault tested against the proper factory/binding.
- [ ] XML Signature protects the **exact Body/Headers/attachments** used by the application when required by contract.
- [ ] XSD validation and parser/MTOM limits operate **independently** of authentication.
- [ ] Public SOAP Faults never expose stack traces, tokens, certificate private keys, secret store paths, or SQL.

### Identity, Authorization, Integration, and Testing

- [ ] Clearly selected HTTP-only, WS-Security-only, or combined model and documented the rationale for partners.
- [ ] When two identities exist, implemented a **binding/mapping policy** and tested mismatches.
- [ ] Only **verified principals** are used; never trust raw HTTP headers/SOAP UsernameToken/Body fields.
- [ ] Spring Method Security enabled/verified if `@PreAuthorize` is used.
- [ ] Operation authority and resource/tenant authorization enforced separately.
- [ ] Identity context cannot leak across thread pools, singleton state, or async work.
- [ ] Clients properly classify HTTP errors separately from SOAP Security Faults and business Faults.
- [ ] Both `MockWebServiceClient` for SOAP interceptors and **HTTP random-port/HTTPS E2E** for filter chains are in place.
- [ ] Tested HTTP 401, valid Basic/Bearer, missing/invalid SOAP Header, invalid XSD, wrong tenant, replay, and cache failure.
- [ ] Tested `GET WSDL`/XSD imports, path aliases, fallback chain, CSRF scope, and reverse proxy.
- [ ] Tested clients **not regenerated from old WSDL** after authentication/binding changes.
- [ ] Monitoring of auth failures/replays/matcher denials and logging are redacted without exploding metric cardinality.
- [ ] When upgrading Spring-WS/Spring Security, Javadoc, Jakarta packages, HTTP matchers, callbacks, and WSS4J APIs are checked against the exact version.

## 18. Self-Check Questions

1. What are the roles of `DelegatingFilterProxy`, `FilterChainProxy`, and `SecurityFilterChain` in a SOAP HTTP request?
2. Why is a Spring-WS `EndpointInterceptor` not a Servlet `Filter`?
3. How does `MessageDispatcherServlet` differ from Spring MVC `DispatcherServlet`?
4. Why might `@PayloadRoot` mapping read XML before `Wss4jSecurityInterceptor.handleRequest` runs?
5. How do `http.securityMatcher("/ws/**")` and `authorizeHttpRequests(...requestMatchers(...))` differ?
6. If no `SecurityFilterChain` matches a request, does Spring Security automatically return HTTP 403?
7. Why must a catch-all chain come after the chain dedicated to `/ws/**`?
8. For public WSDL GET, how do the consequences of `permitAll` and `web.ignoring` differ?
9. Why does `SessionCreationPolicy.STATELESS` not automatically prove SOAP POST is safe from CSRF when browsers use HTTP Basic?
10. Why shouldn't CSRF be disabled across all MVC/REST endpoints just to accommodate one M2M SOAP endpoint?
11. When is HTTP Basic/Bearer sufficient, when is UsernameToken/Signature needed, and when are both needed?
12. If HTTP Basic is valid but the SOAP Header is missing, should the request execute the endpoint when WS-Security is required by the contract?
13. Does `setValidationActions("UsernameToken")` automatically verify an XML Signature on the SOAP Body?
14. Does a WSS4J Spring bean that has been created but not added to `WsConfigurer` protect endpoints?
15. Why does a SOAP UsernameToken verified by WSS4J not necessarily become a Spring Security `Authentication`?
16. If the HTTP principal is partner A but the SOAP username is partner B, what must the server decide?
17. Why might `@PreAuthorize` fail to trigger during self-invocation on a bean?
18. With `GetOrder` and `CancelOrder` sharing `POST /ws`, is HTTP route-based authorization enough to distinguish permissions?
19. Can HTTP `SOAPAction` be treated as a credential or authorization token?
20. How does an HTTP 401 for missing Basic credentials differ from a SOAP Security Fault produced by WSS4J?
21. Is an `AccessDeniedException` thrown by a SOAP service guaranteed to become a WSDL-compliant SOAP Fault? Why?
22. When TLS terminates at a reverse proxy, under what conditions should the backend trust `X-Forwarded-Proto` and `X-Client-Cert`?
23. Why are XXE/oversized XML protections still needed before WS-Security validation?
24. Can `MockWebServiceClient` test an HTTP `SecurityFilterChain`?
25. Why is sending a request twice using a WSS4J client that generates a new nonce each time not a valid replay test?
26. How do you prove that a URL alias does not bypass either the HTTP chain or the SOAP interceptor?

## 19. Hands-On Exercise: Protecting GetOrder and CancelOrder Across Two Layers

### Context

You are building a SOAP service with **Spring Web Services**, using contract-first WSDL/XSD and two operations:

```text
GetOrderRequest(orderId)
    → GetOrderResponse(orderId, status)

CancelOrderRequest(orderId, reason)
    → CancelOrderResponse(orderId, cancellationStatus)
```

Both operations are sent via **SOAP 1.1 HTTP POST /ws**. Each partner may only view/cancel orders they are authorized for. Suppose the enterprise integration contract mandates **HTTPS + HTTP Basic at the gateway/backend and WS-Security UsernameToken PasswordDigest** in the SOAP Header. This is **Model C** with two identities; do not drop one mechanism simply because the other works.

### Part A — Contract and HTTP Chain

1. Design `orders-v1.xsd` for requests/responses and the public Fault model `ORDER_NOT_FOUND`/`ORDER_CONFLICT`/`ACCESS_DENIED`; publish SOAP 1.1 WSDL and appropriate `soapAction`.
2. Register `MessageDispatcherServlet` at `/ws/*`, configuring a SOAP 1.1 message factory, JAXB marshaller, and `@Endpoint` using `@PayloadRoot`.
3. Configure a `SecurityFilterChain` `@Order(1)` for `/ws/**`. Only `GET orders.wsdl` and published XSD imports are `permitAll`; `POST` requires HTTP Basic authentication.
4. Create a **denyAll** fallback chain for unknown routes; if `/api/**` or a web UI exists, write separate chains with proper auth/CSRF policies.
5. Configure test HTTP credentials via a mock/trusted test secret provider; **never** commit passwords to Git or project docs.
6. Test over real HTTP: `POST /ws/` without Basic → HTTP 401 with challenge; GET WSDL per policy → 200; unknown GET/POST paths denied.
7. Test `/ws`, `/ws/`, `/ws/orders`, and URLs through the reverse proxy; record which `SecurityFilterChain` is selected.

### Part B — WS-Security and SOAP Interceptor

8. Create an inbound `Wss4jSecurityInterceptor` with `validationActions="UsernameToken"` and a callback verifying partner credentials, requiring the Security Header.
9. Register via `WsConfigurer.addInterceptors`; send a request with valid HTTP Basic but missing SOAP Header → must be rejected by SOAP security without executing the endpoint.
10. Add a WS-Security securement interceptor on the `WebServiceTemplate` client to generate a fresh UsernameToken PasswordDigest/Nonce/Created per message.
11. Test wrong password, wrong digest, missing nonce/Created, stale token, future timestamp, and wrong profile/namespace.
12. Configure a shared replay cache if the server runs multiple instances; send the **exact same token** twice and confirm the duplicate is rejected.
13. If the policy also requires Signature, configure the truststore and signed parts, and verify that modifying a single byte in the Body breaks the signature; do not treat PasswordDigest as a signature.

### Part C — Identity and Resource Authorization

14. Construct `VerifiedHttpIdentity` and `VerifiedSoapIdentity` from **authentication results**, not raw headers; map the two identities using an allowlist.
15. HTTP principal A + SOAP principal A → proceed; HTTP A + SOAP B → rejected before business execution.
16. Enable `@EnableMethodSecurity` if using `@PreAuthorize` and ensure the Spring-managed service proxy is actually invoked; test missing roles.
17. Verify partner A cannot view/cancel partner B's orders, even when both A's HTTP credentials and UsernameToken are valid.
18. `CancelOrder` must enforce idempotency/transaction semantics and must not execute twice due to retries/timeouts/replays.
19. Route `AccessDeniedException` and business errors through an exception resolver adhering to the safe Fault contract without leaking forbidden resources.

### Part D — End-to-End Testing and Reporting

20. Use `MockWebServiceClient` to test the SOAP interceptor and `MockWebServiceServer` to test WSS4J client securement; explicitly note that these two mocks **do not replace HTTP filter tests**.
21. Use an embedded HTTP container and a production-like HTTPS/proxy test to verify both filters **and** the SOAP interceptor in the same request.
22. Test CSRF scope: the M2M SOAP exemption must not affect CSRF on web UI/cookie endpoints.
23. Test malformed/oversized bodies, invalid MIME attachments, SOAP 1.2 sent to a 1.1-only endpoint, invalid TLS certificates, and unavailable security replay cache.
24. Run a legacy Java/.NET client generated from the **old WSDL** without regenerating it, verifying SOAP Header/HTTP auth/WS-Policy compatibility.
25. Produce a results table with columns: `HTTP path`, `HTTP auth`, `WS-Security state`, `SOAP Body/XSD`, `effective principal`, `authorization`, `HTTP/SOAP outcome`, `business call count`, and `replay result`.

### Sample Acceptance Matrix

| ID | HTTP | WSSE | Data Access | Expected Outcome | Business Effect |
| --- | --- | --- | --- | --- | --- |
| `TC-01` | Missing Basic | Valid token | Valid | HTTP 401; no SOAP success. | None. |
| `TC-02` | Valid Basic | Missing token | Valid | SOAP Security Fault or policy-compliant security processing error. | None. |
| `TC-03` | Valid Basic | Wrong digest | Valid | SOAP Security Fault. | None. |
| `TC-04` | Valid Basic | Reused nonce | Valid | Replay rejected. | None. |
| `TC-05` | HTTP A | WSSE B | Both valid individually | Identity binding reject. | None. |
| `TC-06` | HTTP A | WSSE A | B's order | Authorization reject. | None. |
| `TC-07` | HTTP A | WSSE A | A's order | SOAP success. | Valid effect only. |
| `TC-08` | Valid Basic | WSSE A | Invalid XSD Body | SOAP validation failure. | None. |
| `TC-09` | Valid HTTP auth | Missing WSSE | URL alias bypassing intended path | **Test fails if request enters business logic.** | Must be 0. |
| `TC-10` | Valid Basic | WSSE A | CancelOrder timeout after commit | No blind retry without idempotency; query transaction state. | No duplicates. |

**Completion criteria:** Able to prove **the HTTP layer applied the right chain to every path, the SOAP layer ran the security interceptor for the right operations**, and application authorization cannot be bypassed even when one or both authentication methods succeed. No tokens/secrets leaked in SOAP Faults or logs.

## 20. Official Documentation for Version Verification

The following sources help verify architecture and specific APIs during implementation:

- [Spring Security — Java Configuration, Multiple HttpSecurity, securityMatcher vs requestMatchers](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `SecurityFilterChain` scope, `@Order`, request matchers, and fallbacks.
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `DelegatingFilterProxy`, `FilterChainProxy`, filter ordering, and lifecycle.
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF for unsafe HTTP methods and browser credential considerations.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): HTTP request authorization and security decision flow.
- [Spring Web Services — Reference Documentation 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): `MessageDispatcherServlet`, `EndpointInterceptor`, WSS4J security, and `WebServiceTemplate`.
- [Spring-WS — WsConfigurer 4.1.4 API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/config/annotation/WsConfigurer.html): `addInterceptors(List<EndpointInterceptor>)`.
- [Spring-WS — EnableWs API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/config/annotation/EnableWs.html): enabling Spring-WS infrastructure and `@EnableWs` configuration scope.
- [Spring-WS — Wss4jSecurityInterceptor 4.1.4 API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html): `validationActions`, `securementActions`, callback/replay/signature options.
- [Spring-WS — MockWebServiceClient API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/MockWebServiceClient.html): testing dispatcher/endpoints and SOAP Header/Fault.
- [Spring-WS — MockWebServiceServer API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/client/MockWebServiceServer.html): testing SOAP clients and securement callbacks.
- [OASIS WS-Security UsernameToken Profile 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-UsernameTokenProfile-v1.1.1-os.html): PasswordText/PasswordDigest, Nonce/Created, and replay security considerations.

**Version note:** the 4.1.4 links are examples of **Javadoc verified for a specific release**, not proof that your project runs Spring-WS 4.1.4. Spring Boot 3/Spring Security 6, Boot 4/Spring Security 7, different Spring-WS releases, and Jakarta/SAAJ/WSS4J versions may differ in dependencies, packages, setters, and matcher behaviors. Check the exact APIs used by your build, and **verify with integration tests over real Servlet/HTTP**. Do not upgrade versions or bulk-edit imports merely because an example snippet does not compile.

## 21. Summary

**`SecurityFilterChain` and Spring-WS `EndpointInterceptor` are complementary mechanisms, not identical ones.** Spring Security at the Servlet layer **selects which HTTP requests pass**, applying authentication/authorization, session/CSRF, and security responses; Spring-WS at the SOAP layer **reads and processes an already-received SOAP message**, including WS-Security UsernameToken, Timestamp, XML Signature/Encryption, SOAP Header policies, and SOAP Faults.

In a **contract-first** SOAP service, a sound security model requires explicitly choosing **HTTP-only, WS-Security-only, or combined security**; registering the filter chain and interceptor correctly; distinguishing HTTP 401/403 from SOAP Faults; mapping verified identities without trusting raw headers; enforcing per-operation/per-resource authorization; hardening parsers/transport/TLS/certificates; and running both **HTTP E2E tests and SOAP dispatcher tests**.

**Remember:** a request passing `authenticated()` is not necessarily permitted to invoke business logic; a verified `UsernameToken` does not automatically protect the SOAP Body or grant access to an order. **Security is complete only when every boundary is checked against the right data, in the right order, under the right contract, and in the real deployment environment.**
