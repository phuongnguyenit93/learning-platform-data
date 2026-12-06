# Distinguishing HTTP 401, HTTP 403, and Security SOAP Faults

## 1. Context: All Mean "Not Allowed," Yet Errors Occur at Different Layers

In the **SPRING_WEB_SERVICES** project, a team develops a contract-first SOAP service to synchronize orders between an enterprise and partners. **XSD/WSDL** defines `SubmitOrderRequest`, `SubmitOrderResponse`, and SOAP Faults. **JAXB** converts XML to Java objects. **Spring Web Services (Spring-WS)** uses `MessageDispatcherServlet` to receive SOAP, `@Endpoint` to invoke the application, `WebServiceTemplate` to call other SOAP services, and interceptors for headers, schema checks, and **WS-Security**. Connections may be secured via HTTPS/mTLS and certificates.

One test run produces three outcomes:

1. The client sends no HTTP credentials. The server returns **HTTP 401 Unauthorized**, sometimes with `WWW-Authenticate` and **no SOAP Envelope**.
2. The client authenticates with HTTP Basic/Bearer yet lacks permission for `/ws/orders`. The server returns **HTTP 403 Forbidden** with **no SOAP Fault**.
3. The client clears the HTTP layer, yet the `wsse:Security` SOAP Header carries an invalid signature or lacks a required token. The server returns a **security SOAP Fault** inside a SOAP Envelope; the HTTP status may be 500 or another code depending on SOAP version, binding, and implementation.

The third outcome may carry HTTP status 500, yet **you must never conclude "500 means a system bug."** It can be a Fault caused by the sender lacking a trusted certificate or sending a bad SOAP Signature. Conversely, **HTTP 403** does not automatically prove the request was parsed as SOAP or passed WSS4J.

This is **"Distinguishing HTTP 401, HTTP 403, and Security SOAP Faults,"** in the **Spring Security Integration** chapter. It ties directly to the module goals: contract-first SOAP design, endpoints/clients, WSDL/XSD, JAXB, interceptors, SOAP Faults, XML security, WS-Security, certificates, authentication, and enterprise interoperability testing.

**Objectives after this lesson:**

- Pinpoint which layer normally emits HTTP 401, HTTP 403, and SOAP Faults.
- Understand the differences among **authentication**, **authorization**, **XML signature verification**, and **business authorization**.
- Configure `SecurityFilterChain` for SOAP endpoints without weakening other URLs.
- Understand that `Wss4jSecurityInterceptor` and WS-Security failures are not automatically HTTP Basic/Bearer failures.
- Write clients that handle HTTP errors, SOAP Faults, TLS errors, and connection failures properly.
- Build a test suite covering statuses, headers, `Content-Type`, SOAP Faults, business side effects, and information leakage.

## 2. Two Protocol Layers: HTTP Transport and SOAP Message

### 2.1. SOAP Over HTTP Does Not Mean Every Error Is a SOAP Fault

```mermaid
flowchart TD
    A["SOAP client sends HTTP request"] --> B["TLS / Servlet container"]
    B --> C["Spring Security FilterChain"]
    C -->|Unauthenticated| D["HTTP 401 + challenge if applicable"]
    C -->|Authenticated, insufficient permissions| E["HTTP 403"]
    C -->|Allowed past HTTP| F["MessageDispatcherServlet"]
    F --> G["SOAP MessageFactory / XML parsing"]
    G --> H["Spring-WS endpoint interceptors"]
    H --> I["WS-Security validation"]
    I -->|Invalid| J["SOAP security Fault or ingress error"]
    I -->|Valid| K["JAXB / XSD validation"]
    K --> L["Endpoint + application authorization"]
    L --> M["SOAP response or SOAP Fault"]
```

This diagram shows a **typical servlet architecture**, not a rigid absolute ordering for every interceptor/validator across all Spring-WS versions. Depending on servlet, interceptor, and message-factory registrations, parsing errors can occur before a SOAP Fault resolver runs.

### 2.2. Quick Identification Table

| Outcome | Layer Typically Producing It | Typical Meaning | Must a SOAP Body Exist? |
|---|---|---|---|
| **HTTP 401** | Spring Security `AuthenticationEntryPoint` or HTTP gateway | Missing or invalid credentials required for the HTTP resource | **No** |
| **HTTP 403** | Spring Security `AccessDeniedHandler` or gateway | Caller was identified but denied access to the HTTP resource; sometimes CSRF or another policy | **No** |
| **Security SOAP Fault** | Spring-WS/WSS4J or SOAP-aware peer | SOAP message missing/invalid token, timestamp, signature, encryption, trust, or policy | **Yes, once a SOAP Fault was built** |
| **TLS handshake failure** | TLS stack before HTTP | Secure connection could not be established | No guaranteed HTTP response or SOAP Fault |
| **HTTP 413/415** | Proxy/container/message handling | Oversized request or wrong media type | No |
| **Business SOAP Fault** | Endpoint/service/fault resolver | Violates business rules or contract definitions | Yes |

**Key point:** **HTTP status** reports the result at the **transport/protocol binding**; a **SOAP Fault** is an error structure inside the **SOAP Envelope**. Both can appear in one response, yet they are not two notations for the same concept.

### 2.3. The Word "Security" Means Different Things at Each Layer

An HTTP security filter may inspect only:

```text
Authorization: Basic ...
Authorization: Bearer ...
TLS client identity (if mapped to Authentication)
Spring Security roles/authorities
```

Whereas WS-Security inspects:

```text
SOAP Header: wsse:Security
  wsse:UsernameToken
  wsu:Timestamp
  ds:Signature
  xenc:EncryptedData / EncryptedKey
  BinarySecurityToken / X.509 certificate
```

TLS certificates, HTTP Bearer tokens, and X.509 certificates inside the SOAP Header may belong to **different identities**. Never treat them as one single principal without a trustworthy binding and mapping mechanism.

## 3. HTTP 401 Unauthorized: Missing or Invalid HTTP Authentication

Despite the name **Unauthorized**, `401` in HTTP normally means **authentication required** (*unauthenticated* or rejected credentials).

### 3.1. HTTP Basic Example

Request missing HTTP credentials:

```http
POST /ws/orders HTTP/1.1
Host: soap.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:SubmitOrder"

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>...</soap:Body>
</soap:Envelope>
```

If `/ws/orders` mandates HTTP Basic, the server may respond:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="soap-partners"
Content-Type: text/plain; charset=UTF-8

Authentication required
```

Here, Spring Security can **reject the request before Spring-WS parses SOAP**. Whether the SOAP Body is valid is unknown and has no direct impact on the 401 decision.

`WWW-Authenticate` is the HTTP response header used for challenges; for HTTP Basic, its value looks like `Basic realm="..."`. Never emit `WWW-Authenticate: Basic` on an API requiring OAuth2 Bearer, as each authentication scheme follows its own specification.

### 3.2. When Does 401 Occur?

- Missing `Authorization` HTTP header when the resource requires authentication.
- Wrong Basic username/password.
- Missing, malformed, expired, invalid-signature, or policy-rejected Bearer token under resource-server settings.
- A gateway returning 401 because gateway credentials/authorization failed.
- A custom authentication provider failing to authenticate the caller.

**Do not assume WS-Security satisfies HTTP:** A valid `wsse:UsernameToken` or X.509 signature in the SOAP Header **does not satisfy HTTP Basic/Bearer** if the Spring Security filter still demands dedicated HTTP credentials.

### 3.3. HTTP Bearer vs. HTTP Basic

A SOAP service may receive a Bearer token in an HTTP header:

```http
POST /ws/orders HTTP/1.1
Host: soap.example.org
Authorization: Bearer <access-token-placeholder>
Content-Type: text/xml; charset=utf-8
```

`Authorization: Bearer ...` sits **outside the SOAP Envelope**. Spring Security Resource Server can verify JWTs or use opaque-token introspection and store `Authentication` in `SecurityContext`. On invalid tokens, Bearer challenges typically send `WWW-Authenticate: Bearer` with optional RFC/profile error attributes, never exposing tokens or internal system details.

**Never combine Basic and Bearer on the same request outside an explicit contract.** Pick the HTTP authentication scheme per gateway/resource-server policy.

### 3.4. 401 Means the Spring-WS Endpoint Never Ran

When a filter rejects before `MessageDispatcherServlet`, none of these execute:

```text
SaajSoapMessageFactory
PayloadRootAnnotationMethodEndpointMapping
Wss4jSecurityInterceptor
JAXB unmarshaller
@Endpoint method
Domain service
```

This is an **architectural expectation** to verify with tests rather than inferring from an HTTP response body. An upstream gateway may even reject before Spring Security.

## 4. HTTP 403 Forbidden: Identified Caller Lacking Permission

**403** typically means the server understood the request yet **refuses to let the caller perform it**. In Spring Security, `403` normally occurs when an `Authentication` exists but lacks the required authority/role.

### 4.1. Example: User Lacks the SOAP API Role

Suppose `/ws/**` requires:

```java
requestMatchers("/ws/**").hasRole("SOAP_CLIENT")
```

An authenticated user holds only `ROLE_READ_ONLY`. Sending a SOAP request yields:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/plain; charset=UTF-8

Access denied
```

The SOAP XML may be completely valid—even carrying a valid WS-Security Signature. Spring Security can still reject before the SOAP parser runs because **the HTTP principal lacks `ROLE_SOAP_CLIENT`**.

### 4.2. 403 Can Also Come From CSRF

When Spring Security protects HTTP POST with CSRF, a request missing a CSRF token can receive **403**, even if the caller authenticated by another means. This commonly happens when an app places a SOAP endpoint inside the same security filter chain as a session/cookie web application.

Therefore:

> **Never claim every 403 means the user lacks a business role.** It can come from CSRF, HTTP method restrictions, gateway rules, IP policies, or custom `AccessDeniedHandler` logic.

Proper debugging inspects **which exact security rule failed**, rather than tweaking `soapAction` or XML to fix a CSRF error.

### 4.3. Anonymous Callers and `AccessDeniedException`

In Spring Security, `ExceptionTranslationFilter` can catch an `AccessDeniedException` even when the request was unauthenticated. If the current user is anonymous/unauthenticated per filter rules, the framework typically delegates to **`AuthenticationEntryPoint` and returns 401** instead of 403.

Thus:

- **401** usually indicates authentication is required or credentials failed.
- **403** usually indicates an authenticated caller lacking permissions, or an HTTP-level denial policy like CSRF.
- Exact outcomes depend on filter ordering, authentication mechanisms, exception translation, and custom handlers.

### 4.4. 403 Is Not Equivalent to `wsse:FailedAuthentication`

`wsse:FailedAuthentication` belongs to how a WS-Security profile expresses security failures **inside SOAP**. An `HTTP 403` emitted prior to message parsing **shares neither the structure** nor the SOAP Fault contract of a WSS4J security failure.

If a partner contract mandates SOAP Faults for business authorization failures after WS-Security verification, do not collapse every `AccessDeniedException` into HTTP 403 without explicitly deciding **which layer owns authorization**.

## 5. Security SOAP Fault: Error Once Inside SOAP Processing

A SOAP Fault is the `Fault` element inside a SOAP Envelope per SOAP 1.1/1.2. It is produced when a SOAP processor cannot handle a message under SOAP/protocol rules or the business contract.

### 5.1. Common WS-Security Failures

- Missing `wsse:Security` when policy mandates a token/signature.
- Invalid `UsernameToken` or unrecognized caller.
- `wsu:Timestamp` expired, premature, or outside clock-skew policy.
- Invalid XML Signature because a signed node was altered.
- Untrusted, expired, or policy-mismatched signer certificate.
- XML Encryption used the wrong recipient public key, preventing decryption.
- SignedParts/algorithms/`KeyIdentifier` violating WS-SecurityPolicy or BSP.
- SOAP Header marked `mustUnderstand` that the receiving node does not support.

Not all failures emit **the exact same fault code**; WSS4J, Spring-WS, SOAP versions, WS-Security profiles, and custom resolvers differ.

### 5.2. SOAP 1.1 Security Fault (Illustrative)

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

This is an **illustrative Fault showing shape**, not a guaranteed output from every `Wss4jSecurityInterceptor` setup. Some WS-Security implementations emit a fault code QName in the WS-Security namespace—such as `FailedAuthentication` or `FailedCheck`—instead of `soap:Client`; exact codes and details depend on your profile.

Never return:

```text
Signature validation failed for private key in /run/secrets/...
Truststore password incorrect: <secret>
Partner certificate CN=... with internal trust path ...
Raw UsernameToken / Authorization header ...
```

These are **types of data that must never be exposed publicly**, not real system outputs.

### 5.3. SOAP 1.2 Fault Has a Different Structure

```xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope">
  <env:Body>
    <env:Fault>
      <env:Code>
        <env:Value>env:Sender</env:Value>
      </env:Code>
      <env:Reason>
        <env:Text xml:lang="en">Invalid SOAP request</env:Text>
      </env:Reason>
    </env:Fault>
  </env:Body>
</env:Envelope>
```

SOAP 1.2 uses `Code`, `Reason`, and optionally `Subcode`, `Node`, `Role`, and `Detail`. With WS-Security, exact `Subcode`/`Code` names depend on standards and fault construction. Never copy SOAP 1.1's `soap:Client`/`faultstring` into a SOAP 1.2 Envelope.

### 5.4. Why Can a SOAP Fault Carry HTTP 500?

Under the **SOAP 1.1 HTTP binding**, a SOAP Fault is normally returned with **HTTP 500 Internal Server Error** per specification. That **does not** prove the server suffered an operational crash—it may simply mean the client's message failed WS-Security or contract rules.

Under the **SOAP 1.2 HTTP binding**, Sender/Receiver fault statuses follow separate rules; some bindings/implementations use **HTTP 400 for Sender faults** and **500 for Receiver faults**. Check your binding/profile and **capture real wire responses**.

**Never invent rules like "SOAP Fault is always 500" or "security fault is always 403."** First identify the SOAP version/binding and where the error originated.

### 5.5. Errors Occurring Before a SOAP Envelope Exists

If XML breaks right inside `SaajSoapMessageFactory`, or a proxy rejects the HTTP body before the parser runs, the server may **have no SOAP Envelope to construct a standard Fault**. It may return HTTP 400/413/415/500 or drop the connection depending on the layer.

Never force the system to emit a SOAP Fault when the SOAP parser could not even build a message. Prioritize safety and avoid exposing parser/file/certificate internals.

## 6. HTTP Status and SOAP Fault Are Two Separate Dimensions to Inspect

### 6.1. Four Responses to Distinguish

**Case A — HTTP 401, no SOAP:**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="soap-partners"
Content-Type: text/plain; charset=UTF-8

Authentication required
```

**Case B — HTTP 403, no SOAP:**

```http
HTTP/1.1 403 Forbidden
Content-Type: text/plain; charset=UTF-8

Access denied
```

**Case C — HTTP 500, SOAP 1.1 security Fault:**

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=UTF-8
```

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Security validation failed</faultstring>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

**Case D — HTTP 200, successful SOAP response:**

```http
HTTP/1.1 200 OK
Content-Type: text/xml; charset=UTF-8
```

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
  <soap:Body>
    <o:SubmitOrderResponse>
      <o:orderId>ORD-1001</o:orderId>
      <o:status>ACCEPTED</o:status>
    </o:SubmitOrderResponse>
  </soap:Body>
</soap:Envelope>
```

These are **on-wire examples for learning classification**, not prescriptions for every endpoint to emit byte-for-byte identical output. Frameworks and gateways may vary in media types, charsets, Fault codes, and formatting.

### 6.2. Relying on Status Code Alone Is Never Enough

An HTTP 500 can be:

1. A SOAP security Fault from an invalid signature.
2. A SOAP business Fault.
3. A schema-validation SOAP Fault.
4. A gateway HTTP error (HTML, plain text, or JSON).
5. A real Java application crash before building a SOAP response.

Therefore, a proper client inspects **status + `Content-Type` + whether a SOAP Envelope/Fault parses + Fault code/detail**. If it receives an HTML error page, never feed it to a JAXB unmarshaller as a SOAP response.

### 6.3. Can a 403 Ever Contain a SOAP Fault?

A gateway or custom application **can** return HTTP 403 alongside a SOAP Envelope by custom convention, yet never assume that is default Spring Security or SOAP binding behavior. Many SOAP stacks treat HTTP 403 as a **transport error** and skip parsing any SOAP Fault inside it.

If both parties require such a mapping, explicitly document **HTTP-to-SOAP binding rules and client interoperability**, then test `WebServiceTemplate` with your actual sender/handler. Never convert all WSS4J Faults to 403 just because an error mentions "access denied."

## 7. Spring Security Filter Chain Runs Before Most Spring-WS Processing

In typical Servlet deployments:

```mermaid
sequenceDiagram
    participant C as External SOAP client
    participant S as Servlet container / Proxy
    participant F as Spring Security filter chain
    participant W as MessageDispatcherServlet
    participant I as Wss4jSecurityInterceptor
    participant E as @Endpoint / Business service
    C->>S: HTTP POST /ws/orders
    S->>F: HTTP request
    alt No/invalid HTTP credentials
        F-->>C: 401 + WWW-Authenticate
    else HTTP principal lacks route authority
        F-->>C: 403
    else HTTP access allowed
        F->>W: Request continues
        W->>W: Parse SOAP Envelope
        W->>I: SOAP message
        alt WS-Security failed
            I-->>C: SOAP Fault via SOAP binding
        else WS-Security valid
            I->>E: Validated request
            E-->>C: SOAP response / business Fault
        end
    end
```

### 7.1. Why Does This Order Matter?

- HTTP 401/403 from filters usually **never reaches** `@Endpoint`, JAXB, or WSS4J.
- WS-Security Faults may be detected **only after the message factory parses SOAP**.
- If the SOAP body/XML contains DTD/XXE payloads, ingress parser hardening is still mandatory; WSS4J verification cannot stop risks triggered **prior to verification**.
- If an endpoint writes to the DB before security validation, returning a Fault afterward cannot undo already-committed side effects.

### 7.2. Extra Hops That Can Alter the Path

A real system may include additional layers:

```text
API Gateway
Reverse proxy / load balancer
WAF / rate limiter
TLS termination + mTLS verifier
Servlet FilterChainProxy
MessageDispatcherServlet
EndpointInterceptor chain
Wss4jSecurityInterceptor
PayloadValidatingInterceptor
Business authorization policy
```

The gateway can return 401/403 **before the request ever reaches the Java app**. Never conclude "Spring Security returned 403" from status/headers alone if the proxy generated the response. Use correlation IDs and per-hop logs without dumping raw credentials or SOAP Headers.

### 7.3. Never Treat WS-Security and HTTP Auth as an Automatic "OR"

If the server mandates **both** HTTP authentication **and** a WS-Security Signature, callers must satisfy **both**. There is no automatic rule like:

```text
Valid wsse:Signature => skip HTTP Basic
Valid HTTP Bearer => skip WS-Security Signature
```

To combine multiple identities, explicitly design **how they are reconciled**, which trust boundaries apply, and which layer owns authorization.

## 8. Configuring a Dedicated `SecurityFilterChain` for SOAP Endpoints

With Spring Security 6 / Spring Boot on Jakarta Servlet, build a `SecurityFilterChain` tightly scoped to SOAP URLs instead of disabling security app-wide.

### 8.1. Example HTTP Basic and Role Control for `/ws/**`

```java
package com.example.orders.soap.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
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
    SecurityFilterChain soapHttpChain(HttpSecurity http) throws Exception {
        http
            // Apply this chain strictly to the SOAP servlet path.
            .securityMatcher("/ws/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasRole("SOAP_CLIENT"))
            .httpBasic(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Exempt CSRF on integration endpoint only after
            // analyzing client/credential model.
            .csrf(csrf -> csrf
                .ignoringRequestMatchers("/ws/**"));

        return http.build();
    }
}
```

This is an **example for a machine-to-machine SOAP API choosing HTTP Basic**. A user store or authentication provider must be configured separately and securely; this snippet creates no users and stores no passwords. If the app uses Bearer/mTLS instead of Basic, swap the authentication mechanism rather than turning everything on out of habit.

**Key points:**

1. `securityMatcher("/ws/**")` selects the chain for matching URLs; it is not SOAP operation mapping.
2. `hasRole("SOAP_CLIENT")` checks authority `ROLE_SOAP_CLIENT` in Spring Security's context per default conventions.
3. Unauthenticated callers are routed to the HTTP authentication entry point—typically **401** with a Basic challenge.
4. Authenticated callers lacking the role are denied—typically **403**.
5. `SessionCreationPolicy.STATELESS` suits M2M integrations, though other authentication providers/session mechanisms in the app must still be checked.
6. The CSRF exemption is scoped to `/ws/**`—**never** disable CSRF globally on web UI URLs.

### 8.2. Do Not Accidentally Expose URLs Outside `/ws/**`

The snippet above defines **only one filter chain**. Requests not matching `/ws/**` go to another configured chain; if none exists, a protection gap can appear.

In apps hosting REST UI, admin APIs, and SOAP, define a **fallback chain** with clear policies for other routes. For example, a second chain covering remaining URLs:

```java
@Bean
@Order(2)
SecurityFilterChain remainingApplicationChain(HttpSecurity http)
        throws Exception {
    return http
            .authorizeHttpRequests(auth -> auth
                    .anyRequest().authenticated())
            .httpBasic(org.springframework.security.config.Customizer
                    .withDefaults())
            .build();
}
```

This is an **outline**, not a requirement that the entire app use Basic. Choose form login, Bearer tokens, or other mechanisms for remaining URLs per business context.

### 8.3. URL Security vs. WSDL Operation Security

Rule:

```java
securityMatcher("/ws/**")
```

does not understand XML:

```xml
<o:CancelOrderRequest xmlns:o="urn:example:orders:v1">
  <o:orderId>ORD-1001</o:orderId>
</o:CancelOrderRequest>
```

If `GetOrder` and `CancelOrder` share **`/ws/orders`**, the URL rule protects only entry to the SOAP endpoint. Controlling **order cancellation rights** per operation/account must execute at the layer resolving the SOAP action/payload and in the **business service** after authentication, security validation, and contract validation.

Never invent a URL rule `/ws/orders/cancel` just because the Java method is named `cancelOrder()` if the real WSDL transport endpoint remains `/ws/orders`.

## 9. CSRF: Why Does SOAP POST Sometimes Return 403 Even With Credentials?

CSRF protects applications where browsers can **automatically** attach credentials (especially cookies/sessions and sometimes browser-cached HTTP auth).

### 9.1. Machine-to-Machine Clients Do Not Use Browser Cookies

A browser-independent SOAP integration typically:

- Sends server-to-server requests.
- Uses HTTP Basic/Bearer/mTLS or WS-Security per profile.
- Relies on zero browser sessions/cookies.

After thorough analysis, teams may configure a **CSRF exemption strictly on the SOAP endpoint** when CSRF does not apply under the threat model. However, that **never makes the SOAP endpoint automatically secure**; HTTP authentication/authorization, WS-Security when contracted, parser hardening, request limits, and business controls remain mandatory.

### 9.2. When Not to Disable CSRF Carelessly

If a browser UI uses cookie sessions to send same-origin SOAP requests, disabling CSRF on `/ws/**` opens a forgery vector. You must:

- Understand **who can issue requests from browsers**.
- Determine whether cookies/sessions auto-attach.
- Enforce CSRF tokens or an authentication model that never auto-sends credentials cross-site.
- Configure CORS/`SameSite` cookies per policy—never rely on CORS as a standalone CSRF replacement.

**Never do this:**

```java
// ANTI-PATTERN: disabling CSRF globally without threat-model review.
http.csrf(csrf -> csrf.disable());
```

### 9.3. Diagnostic Test for CSRF-Caused 403s

If HTTP 403 occurs even for **users holding the right role**, check:

1. Did `CsrfFilter` reject the request before authorization?
2. Did the URL match the SOAP chain's `/ws/**`?
3. Did a custom filter or gateway inspect `Origin`, CSRF tokens, or `Referer`?
4. Was the caller genuinely authenticated, or assumed to hold a session?
5. Did context paths or reverse proxies introduce path mismatches?

Never edit the SOAP Body, `SOAPAction`, `wsa:Action`, or JAXB DTOs before ruling out these HTTP-layer causes.

## 10. HTTP Authentication, WS-Security Identity, and Business Authorization

### 10.1. Three Distinct Questions

| Question | Example | Responsible Layer |
|---|---|---|
| **Who is connecting/calling?** | Basic user, JWT subject, mTLS client identity | HTTP / TLS / Spring Security |
| **Is the SOAP message genuinely signed per policy?** | X.509 signer, `SignedParts`, timestamp, encryption | WSS4J / WS-Security |
| **Is the caller permitted to run this action on this data?** | Partner A may cancel only Tenant A's orders | Domain / application authorization |

The first two may identify the same partner or two separate actors; formalize that via a **mapping rule**. The third must never be guessed solely from action names or certificate subjects.

### 10.2. Spring Security Context Is Not Populated Automatically From `wsse:Signature`

Spring Security HTTP filters can populate:

```java
org.springframework.security.core.Authentication authentication =
        org.springframework.security.core.context.SecurityContextHolder
                .getContext()
                .getAuthentication();
```

Yet if WSS4J merely verifies an XML Signature inside a SOAP interceptor, nothing guarantees the signer **automatically** becomes an `Authentication` in `SecurityContextHolder`. To drive authorization from signer identity, build a **trusted identity bridge** or use framework-supported integration.

**Never do this:**

```java
// Unsafe: trusting a self-declared XML element as the caller.
String partnerId = soapHeader.getTextContent();
securityContext.setAuthentication(
        makeAuthenticatedUser(partnerId));
```

Map identity solely from **verified evidence** (certificates/tokens, `SignedParts`, trust policies). When the app needs a Spring Security `Authentication`, construct it only after verification succeeds, scope/clear the context per lifecycle, and prevent leaks across threads/requests.

### 10.3. Business Authorization at the Service Layer

Example interface:

```java
public interface OrderCommandService {
    CancelOrderResult cancel(
            VerifiedPartnerIdentity caller,
            String orderId,
            String clientRequestId);
}
```

`VerifiedPartnerIdentity` is an application/domain type **instantiated solely by a trusted security adapter** post-verification. Implementation:

```java
public CancelOrderResult cancel(
        VerifiedPartnerIdentity caller,
        String orderId,
        String clientRequestId) {
    var order = orderRepository.getRequired(orderId);
    if (!order.belongsTo(caller.allowedTenantId())) {
        throw new OrderAccessDeniedException();
    }
    return cancellationService.cancelIdempotently(
            caller, order, clientRequestId);
}
```

`OrderAccessDeniedException`, `VerifiedPartnerIdentity`, `CancelOrderResult`, repositories, and cancellation services are **application-defined types**. When mapping exceptions to SOAP Faults, follow the WSDL contract and never serialize domain exception stack traces into responses.

### 10.4. When to Use `@PreAuthorize`

Spring Method Security (`@EnableMethodSecurity` and `@PreAuthorize`) protects service methods using `Authentication`/authorities in Spring Security's context. If SOAP callers authenticate **solely via WS-Security** without a trusted bridge into the context, `@PreAuthorize` expressions will not see the signer.

A safe design can:

1. Use a trusted identity adapter supplying an application principal.
2. Invoke domain authorization services with that principal.
3. Use Method Security once verified identities/authorities are reliably bridged into `SecurityContext` with clean lifecycle management.

Never copy `UsernameToken` or `wsa:MessageID` into a Spring `Authentication` and mark it authenticated.

## 11. WSS4J Security Interceptor: SOAP-Level Errors Do Not Replace HTTP Filters

On the server, `Wss4jSecurityInterceptor` can mandate WS-Security signatures/timestamps:

```java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Bean
Wss4jSecurityInterceptor inboundSoapSecurity(
        @Qualifier("trustedPartnerCrypto") Crypto verificationCrypto) {

    Wss4jSecurityInterceptor security =
            new Wss4jSecurityInterceptor();
    security.setValidationActions("Timestamp Signature");
    security.setValidationSignatureCrypto(verificationCrypto);
    return security;
}
```

This is a **bean snippet**, assuming `trustedPartnerCrypto` is a WSS4J `Crypto` backed by a keystore/truststore with proper trust policies (e.g., via `CryptoFactoryBean`). The snippet neither declares the `Crypto` bean nor registers the interceptor on SOAP endpoints.

### 11.1. Registering in Spring-WS

```java
package com.example.orders.soap.config;

import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class SoapEndpointInterceptors implements WsConfigurer {
    private final Wss4jSecurityInterceptor security;

    public SoapEndpointInterceptors(
            @Qualifier("inboundSoapSecurity")
            Wss4jSecurityInterceptor security) {
        this.security = security;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(security);
    }
}
```

Verify that `WsConfigurer` is actually invoked by your Spring-WS configuration, all intended mappings/endpoints apply the interceptor, and no alternate URL/endpoint **bypasses** the security chain. Merely having a bean does not prove security is active.

### 11.2. Validation and Securement Are Bidirectional

| Role | Inbound Validation | Outbound Securement |
|---|---|---|
| SOAP server | Validates client requests | Signs/encrypts responses per policy |
| SOAP client | Validates server responses | Signs/encrypts requests per policy |

A client-side `Wss4jSecurityInterceptor` might configure:

```java
security.setSecurementActions("Timestamp Signature");
security.setSecurementSignatureCrypto(clientSigningCrypto);
security.setSecurementUsername("client-key-alias");
security.setSecurementPassword(privateKeyPassword);
security.setValidationActions("Timestamp Signature");
security.setValidationSignatureCrypto(partnerVerificationCrypto);
```

These are **illustrative config lines**; `Crypto`, alias, password, and stores must come from trusted sources. `setSecurementPassword` fits examples, yet production needs a secret manager or password callback matching your WSS4J version and key rules.

### 11.3. Common Failure Sequence

```text
HTTP Basic/Bearer PASS
  -> HTTP authorization PASS
    -> SOAP parser PASS
      -> WSS4J signature INVALID
        -> SOAP security Fault
          -> Domain service NOT INVOKED
```

A test checking only HTTP status 500 and concluding "backend crash" misses the **security root cause**. Likewise, disabling `validationActions` just to make Faults disappear is a **security regression**.

### 11.4. Certificate Trust Is Not Authorization

`Wss4jSecurityInterceptor` verifies partner signatures against a truststore, yet you must still check whether that partner may invoke the operation/resource.

With a shared truststore holding multiple partner certificates, failing to bind the signer to a registered tenant identity lets caller B masquerade as caller A. **Cryptographic validity** and **business entitlement** are two separate checks.

## 12. Handling Errors Before and After SOAP Parsing

### 12.1. Errors Before `MessageDispatcherServlet`

Examples:

```text
API Gateway -> 401
Spring Security FilterChain -> 401/403
HTTP size filter -> 413
TLS handshake -> no HTTP response
```

Never try wrapping these into SOAP Faults before a SOAP message exists. Clients must handle transport errors independently of JAXB/SOAP Faults.

### 12.2. Errors When the Message Factory Parses SOAP

Examples:

```text
MessageDispatcherServlet
  -> SaajSoapMessageFactory
     -> Malformed XML / prohibited DTD / wrong SOAP version
```

If the parser fails before building a `WebServiceMessage`, Spring-WS may not route the error through the endpoint's normal `SoapFaultMappingExceptionResolver`. Applications and proxies must return generic error responses without leaking XML payloads, system paths, or stack traces.

**Never substitute WS-Security interceptors for XML parser hardening.** Entity expansion/XXE can strike before WSS4J ever gets to verify signatures.

### 12.3. Errors Inside the WS-Security Interceptor

Examples:

```text
SOAP message parsed
  -> wsu:Timestamp expired
  -> wsse:Signature invalid
  -> signer certificate not trusted
  -> WS-Security Fault
```

These belong to the SOAP security contract. WSS4J emits a security-specific SOAP Fault, and the HTTP response carries the status dictated by the SOAP binding/framework—not necessarily HTTP 401/403.

### 12.4. Authorization Errors After the Endpoint Resolves the Operation

Examples:

```text
HTTP Authentication PASS
WS-Security Signature PASS
XSD/JAXB payload valid
Business user lacks permission for orderId
  -> application authorization exception
  -> SOAP Fault (if designed into the contract)
```

This is a **design choice**: if authorization runs at the business/service layer and contract-first SOAP clients expect typed Faults, map the failure to a dedicated SOAP Fault with a safe code. If authorization runs in HTTP filters, clients receive HTTP 403 prior to SOAP. Each fits **its own boundary**—never blur them.

## 13. Controlled Customization of HTTP 401/403

Spring Security's defaults are often adequate. When minimal responses are needed, customize `AuthenticationEntryPoint` and `AccessDeniedHandler`.

### 13.1. Example With an Explicit HTTP Basic Challenge

```java
import org.springframework.http.HttpHeaders;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;

// Inside the SecurityFilterChain configuration using HTTP Basic:
http.exceptionHandling(errors -> errors
    .authenticationEntryPoint((request, response, failure) -> {
        response.setStatus(401);
        response.setHeader(
                HttpHeaders.WWW_AUTHENTICATE,
                "Basic realm=\"soap-partners\"");
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().write("Authentication required");
    })
    .accessDeniedHandler((request, response, denied) -> {
        response.setStatus(403);
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().write("Access denied");
    }));
```

This is an **inline addition inside the same `SecurityFilterChain`**, not a standalone filter. Match the handler to your **HTTP authentication scheme**: for Bearer resource servers, use Spring Security OAuth2 Resource Server's standard entry point/handler so `WWW-Authenticate: Bearer` and `invalid_token`/`insufficient_scope` conform to RFC/profile specs.

**Never echo `failure.getMessage()` or `denied.getMessage()` in responses.** Exceptions can expose paths, authorities, token metadata, or internal state.

### 13.2. Never Return a SOAP Fault From an HTTP `AuthenticationEntryPoint`

Anti-pattern:

```java
// Architecturally wrong if the filter lacks a SOAP parser/contract.
entryPoint = (req, res, error) -> {
    res.setStatus(200);
    res.getWriter().write("<soap:Fault>...</soap:Fault>");
};
```

This causes multiple problems:

- HTTP 200 falsely signals success while blocking the request.
- Bare `<soap:Fault>` is not a valid SOAP Envelope.
- Ignores SOAP 1.1/1.2 bindings and namespaces.
- Clients expecting HTTP auth challenges cannot tell how to authenticate.
- Disrupts logs, metrics, and reverse-proxy retries.

HTTP security errors should follow **HTTP semantics**. If a gateway contract genuinely mandates SOAP-formatted errors, design and test it as an explicit integration protocol rather than concatenating raw XML strings.

### 13.3. Never Turn 403 Into 401 Causing Infinite Client Retries

An authenticated user lacking a role for the SOAP endpoint cannot fix the failure by resending identical credentials. Returning 401 on 403 causes clients to:

- Re-authenticate endlessly in vain.
- Re-send side-effecting commands repeatedly.
- Mask authorization root causes.
- Overload gateways and identity providers.

Preserve accurate 401 and 403 semantics; **never auto-retry** authorization failures unless a **controlled credential/scope re-issuance** flow exists.

## 14. SOAP Fault Resolvers: Handling Errors at the Right Layer Without Leaks

Spring-WS provides exception handling to emit SOAP Faults once SOAP processing begins, such as `SoapFaultMappingExceptionResolver` for endpoint exceptions.

### 14.1. Business Errors Differ From HTTP Authentication Errors

Suppose a service throws:

```java
throw new OrderAccessDeniedException();
```

To return a WSDL-compliant typed SOAP Fault, customize an exception resolver and Fault detail. **Never use this resolver to replace Spring Security's `AuthenticationEntryPoint`**: the two error types occur at different layers.

### 14.2. Basic Fault Mapping Configuration

```java
import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Bean
SoapFaultMappingExceptionResolver businessFaultResolver() {
    SoapFaultMappingExceptionResolver resolver =
            new SoapFaultMappingExceptionResolver();

    Properties mappings = new Properties();
    mappings.setProperty(
            "com.example.orders.domain.OrderAccessDeniedException",
            "CLIENT,Order operation not permitted");

    resolver.setExceptionMappings(mappings);

    SoapFaultDefinition fallback = new SoapFaultDefinition();
    fallback.setFaultCode(SoapFaultDefinition.SERVER);
    fallback.setFaultStringOrReason(
            "SOAP request could not be processed");
    resolver.setDefaultFault(fallback);
    resolver.setOrder(1);
    return resolver;
}
```

**This is a pedagogical example**, not a complete WSDL typed Fault. Verify mapping strings, fault codes, and syntax against your `SoapFaultMappingExceptionResolver` version; when clients need machine-readable domain errors, add XSD/WSDL `detail` via a controlled resolver.

**Do not confuse this mapping with internal WSS4J security Faults**: many WSS4J errors are handled directly by the interceptor rather than the business endpoint's exception resolver. Nor does this resolver run if errors occur before the SOAP parser.

### 14.3. Never Disclose Sensitive Root Causes

External SOAP Faults may state:

```text
Security validation failed
Order operation not permitted
Invalid SOAP request
```

Never send:

```text
Private key password is ...
Unable to read /run/secrets/soap/partner-truststore.p12
JWT signature validation failed for token <raw token>
Certificate CN of unknown internal integration: ...
Order belongs to tenant SECRET-TENANT-...
```

**Contract-published error codes** are far safer than serializing raw exception messages. Redact sensitive data in internal logs too—never dump raw SOAP Bodies or WS-Security tokens into tracing systems merely because public responses are sanitized.

### 14.4. Authentication vs. Business Denials Can Use Different SOAP Error Codes

A SOAP contract may define:

```xml
<o:OrderFault xmlns:o="urn:example:orders:v1">
  <o:code>ORDER_OPERATION_NOT_PERMITTED</o:code>
  <o:message>Operation is not permitted</o:message>
</o:OrderFault>
```

This is an **application-defined fault detail**, not a standard WS-Security fault code. It fits business errors after identity and authorization checks better than HTTP 401 (before SOAP) or invalid XML signatures (WS-Security Fault).

## 15. Spring-WS SOAP Clients: Do Not Treat 401/403 as `SoapFaultClientException`

### 15.1. `WebServiceTemplate` Separates Transport Errors and SOAP Faults

`WebServiceTemplate` exposes distinct exceptions for HTTP/transport errors vs. SOAP Faults. Key exceptions:

| Exception | Spring-WS Package | When Typically Thrown |
|---|---|---|
| `SoapFaultClientException` | `org.springframework.ws.soap.client` | A SOAP Fault was parsed from the message |
| `WebServiceTransportException` | `org.springframework.ws.client` | Transport failed, e.g., HTTP response not recognized as a SOAP Fault |
| `WebServiceIOException` | `org.springframework.ws.client` | I/O, connect/read timeout, or socket failure |
| `WebServiceException` | `org.springframework.ws` | Base exception for many SOAP/client failures |

An HTTP 401/403 from Spring Security or a gateway carrying a plain text/HTML body is normally classified as a **transport-level failure**, not parsed into `SoapFaultClientException`. Conversely, a SOAP security Fault inside an HTTP 500 is parsed and thrown as `SoapFaultClientException`.

**Still, never hard-code that every 401/403 throws one exact Java exception class:** behavior also depends on `WebServiceMessageSender`, Spring-WS version, MIME response, `hasError`/`hasFault`, and `WebServiceTemplate` customizations.

### 15.2. Example Error Classification by Source

```java
package com.example.orders.soap.client;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.ws.client.WebServiceTransportException;
import org.springframework.ws.soap.client.SoapFaultClientException;

public final class OrdersSoapClient {
    private final WebServiceTemplate template;

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object submit(Object jaxbRequest) {
        try {
            return template.marshalSendAndReceive(jaxbRequest);
        } catch (SoapFaultClientException fault) {
            // SOAP peer returned a parseable Fault.
            throw new PartnerSoapFaultException(
                    "Partner returned a SOAP Fault");
        } catch (WebServiceTransportException transport) {
            // E.g., HTTP 401, 403, or another transport failure.
            throw new PartnerTransportException(
                    "Partner rejected the HTTP request");
        } catch (WebServiceIOException io) {
            // Connect timeout, read timeout, or socket/I/O error.
            throw new PartnerCommunicationException(
                    "Cannot communicate with SOAP partner");
        }
    }
}
```

`PartnerSoapFaultException`, `PartnerTransportException`, and `PartnerCommunicationException` are **application-defined exceptions**. This snippet provides a **classification structure**, insufficient alone if you need safe status/Fault codes for business logic or retry decisions. Never forward raw exception messages or raw SOAP responses containing tokens/PII to external HTTP API callers.

**Do not rely on `catch` blocks alone to distinguish 401 from 403:** `WebServiceTransportException` does not expose a standardized HTTP status field across every sender. When specific HTTP statuses are needed, capture them via a transport adapter/instrumentation tested with your actual sender, or build an adapter returning typed transport results.

### 15.3. When Can a SOAP Fault Arrive Inside HTTP 500?

`WebServiceTemplate` typically checks the transport response for errors, then checks for a valid SOAP Fault. With SOAP 1.1, an HTTP 500 carrying `text/xml` and a valid SOAP Fault enters Fault handling rather than being treated as a bare HTTP failure.

Here is why:

```text
HTTP 500 + SOAP Fault  -> SOAP fault handling
HTTP 500 + HTML        -> transport/error handling
HTTP 401 + text/plain  -> HTTP auth/error handling
HTTP 403 + text/plain  -> HTTP access denial/error handling
```

**Never disable `checkConnectionForError`/`checkConnectionForFault` arbitrarily** to force parsing bodies regardless of HTTP status. Changing this behavior requires interoperability tests and adherence to the partner's SOAP-over-HTTP binding.

### 15.4. Client Receives 401: What to Do

For HTTP Basic:

1. Verify endpoint URL, TLS trust, and HTTP realm/challenge.
2. Confirm the client sender attached credentials properly.
3. Verify the credential is still valid and granted the right scope/identity.
4. If refresh/rotation is supported, execute per policy.
5. **Never retry infinitely** with the same bad password.

For OAuth2 Bearer:

1. Check token acquisition/expiry and resource audience.
2. Inspect `WWW-Authenticate: Bearer` and safe error categories if present.
3. Refresh the token **only when permitted by flow**, with retry limits.
4. Check idempotency policies if the operation has side effects.

Never tweak JAXB payloads or `wsa:Action` to fix an HTTP authentication error.

### 15.5. Client Receives 403: What to Do

1. Confirm the caller identity **was accepted** at the HTTP layer.
2. Verify roles/scopes/authorities and route/gateway policies.
3. Check CSRF if requests pass through a web/session chain.
4. Never blindly retry with the same credentials without a permission change.
5. Contact the partner entitlement owner if permissions need updating.

When HTTP 403 includes `WWW-Authenticate: Bearer error="insufficient_scope"` per resource-server specs, handle it as **missing permission**, not as an expired token.

### 15.6. Client Receives WS-Security Fault: What to Do

1. Check WSDL/WS-SecurityPolicy for request and response.
2. Inspect `wsse:Security`, Timestamp, `SignedParts`, and SOAP version.
3. Inspect signer alias, key/cert chain, truststore, and certificate validity.
4. Check algorithms/`KeyIdentifier` and whether the message changed after signing.
5. Check clock skew and replay policy.
6. Confirm the request was signed with the right partner-profile identity.

**Never disable signature validation or trust verification just to test "SOAP works."**

## 16. HTTP Senders: HTTP Credentials Live Outside the SOAP Body

Spring-WS clients transmit messages via a `WebServiceMessageSender` such as `HttpUrlConnectionMessageSender` or an Apache HttpClient-based sender. Configuring HTTP Basic/Bearer credentials depends on the transport implementation.

### 16.1. Do Not Put HTTP Authorization Inside the SOAP Header

Wrong:

```xml
<soap:Header xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <Authorization>Bearer token-here</Authorization>
</soap:Header>
```

This element **never becomes** an HTTP `Authorization` header. An HTTP Basic gateway will still return 401. Conversely, a valid HTTP `Authorization: Bearer` header does not create `wsse:Security` for WSS4J.

### 16.2. SOAP Callbacks Are Not HTTP Authorization Setters

`org.springframework.ws.WebServiceMessageCallback` modifies the **SOAP message**, for example:

```java
new org.springframework.ws.soap.client.core.SoapActionCallback(
    "urn:example:orders:v1:SubmitOrder");
```

`SoapActionCallback` sets **`SOAPAction`/binding action**; it does not configure HTTP Basic passwords or OAuth2 tokens. HTTP credentials belong on the **sender/client request layer** or supported hooks of the active Spring-WS sender.

### 16.3. Never Disable TLS Trust to Fix 401

If a client hits `SSLHandshakeException`, that failure occurred **before HTTP** and is not HTTP 401. Adding a Bearer token or editing `SOAPAction` will not solve certificate trust or hostname mismatches.

If HTTP 401 happens after TLS succeeds, **disabling hostname verification** is completely wrong: it weakens channel security without fixing HTTP identity.

### 16.4. HTTP Senders and WS-Security Can Use Two Different Certificate Sets

A client may maintain:

```text
TLS client key:       mTLS with API Gateway
TLS truststore:       trusts HTTPS server
WS-Security key:      signs SOAP Body XML
WS-Security trust:    verifies SOAP response signer
```

Stores may share PKCS#12/JKS formats, yet **cannot substitute for one another automatically**. TLS uses JSSE/HTTP sender config, whereas XML Signature/Encryption uses WSS4J `Crypto` and interceptors.

## 17. Both HTTP and SOAP Layers Can Mandate Authentication Together

### 17.1. Integration Scenario Matrix

| HTTP Credentials | HTTP Route Authority | SOAP WS-Security | Business Authorization | Typical Expected Outcome |
|---|---|---|---|---|
| Missing | Not evaluated | Not evaluated | Not evaluated | HTTP 401 |
| Wrong/expired | Not evaluated | Not evaluated | Not evaluated | HTTP 401 |
| Valid | Missing role/scope | Not evaluated | Not evaluated | HTTP 403 |
| Valid | Sufficient | Missing required token/signature | Not evaluated | SOAP security Fault |
| Valid | Sufficient | Tampered signature | Not evaluated | SOAP security Fault |
| Valid | Sufficient | Untrusted signer certificate | Not evaluated | SOAP security Fault |
| Valid | Sufficient | Valid | Caller lacks order permission | Domain SOAP Fault or HTTP-level denial per architecture |
| Valid | Sufficient | Valid | Authorized | Successful SOAP response |
| Valid | Sufficient | Potentially valid | XSD-invalid payload | SOAP validation Fault if parser built message |
| Not evaluated | Not evaluated | Not evaluated | Not evaluated | TLS handshake failure if peer untrusted |

This matrix describes **recommended responsibility boundaries**. If a partner's custom gateway merges SOAP and HTTP security or maps access denied to SOAP Faults, real responses may differ. Always anchor on **contracts, policies, and integration tests**.

### 17.2. Why Clients Must Classify Errors Before Deciding Retries

| Error | Retry Immediately With Same Input? | Appropriate Action |
|---|---|---|
| HTTP 401 wrong Basic | No | Check credentials/identity; avoid rapid repeated attempts |
| HTTP 401 expired Bearer | Conditionally | Refresh via proper flow, bounded retries |
| HTTP 403 missing scope | No | Request entitlement/role update through approval |
| Invalid SOAP Signature | No | Fix keys/policy/message serialization |
| Expired SOAP Timestamp | Not blindly | Sync clocks/TTL; build a fresh message when permitted |
| Business "not permitted" SOAP Fault | No | Fix permissions or target resource |
| HTTP 503, network timeout | Conditionally | Retry policy, backoff, idempotency/reconciliation |
| Connection lost after sending command | Unknown whether server processed | Query status using idempotency key |

**Never treat a SOAP security Fault as a transient glitch and blindly resend payments/orders.** Retries may build a newly signed message, yet business logic must enforce its own deduplication.

### 17.3. `MessageID` and Idempotency

With WS-Addressing, `wsa:MessageID` correlates messages and `wsu:Timestamp` bounds message age. Neither automatically serves as a `clientRequestId` preventing duplicate orders or payments.

If HTTP 401 is resolved and the client resends a request that another gateway earlier accepted, business state can become ambiguous. Stable idempotency keys and status-query operations must be defined in the enterprise contract.

## 18. Testing HTTP 401 and 403 With Spring Security Test

`MockMvc` and `spring-security-test` test the security filter chain without external servers. These are **Servlet-layer authorization tests**, not proof that WS-Security verified SOAP.

### 18.1. Testing the Controller/Servlet Chain for SOAP URLs

```java
package com.example.orders.soap.security;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class SoapHttpAuthorizationIT {

    @Autowired
    MockMvc mockMvc;

    private static final String VALID_SOAP = """
        <soap:Envelope
            xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:o="urn:example:orders:v1">
          <soap:Body>
            <o:SubmitOrderRequest>
              <o:clientRequestId>REQ-1001</o:clientRequestId>
            </o:SubmitOrderRequest>
          </soap:Body>
        </soap:Envelope>
        """;

    @Test
    void withoutHttpIdentityReturns401() throws Exception {
        mockMvc.perform(post("/ws/orders")
                .contentType("text/xml")
                .content(VALID_SOAP))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedCallerWithoutSoapRoleReturns403()
            throws Exception {
        mockMvc.perform(post("/ws/orders")
                .with(user("readonly-test").roles("READ_ONLY"))
                .contentType("text/xml")
                .content(VALID_SOAP))
            .andExpect(status().isForbidden());
    }
}
```

**Precondition for meaningful tests:** the test application must register the `/ws/**` security chain, servlet mapping, and authentication policies. `spring-security-test`'s `user(...)` **injects a synthetic `Authentication` into the test**—it does not prove HTTP Basic/Bearer decoders work on the wire. Never cite this test as proof that clients send `Authorization` properly.

### 18.2. Positive Controls to Avoid "Everything Is Blocked" Tests

A user holding `ROLE_SOAP_CLIENT` must **clear the HTTP security filter** to proceed with SOAP processing. Afterward, the request may:

- Succeed if SOAP, XSD, and WS-Security are valid.
- Return a SOAP Fault if signature/timestamp is missing.
- Fail schema checks if the test payload is incomplete.

Thus, a good positive control need not assert HTTP 200 if the SOAP fixture lacks a mandatory signature; it must prove the request **passed the HTTP filter** and was processed properly at the SOAP layer.

Use a bean spy/test interceptor counter, or a valid signed SOAP fixture to assert end-to-end success.

### 18.3. Testing With CSRF Enabled

In a **test-only chain** applying CSRF to `/ws/**`, a POST missing a token returns 403 even when authenticated with the right role. Test using:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;

mockMvc.perform(post("/ws/orders")
        .with(user("soap-client").roles("SOAP_CLIENT"))
        .with(csrf())
        .contentType("text/xml")
        .content(VALID_SOAP));
```

This is a snippet inside a test method without assertions because outcomes depend on the SOAP parser/WS-Security. Add assertions matching the stage under test. Never assume CSRF tokens are required in every M2M SOAP contract; that depends on your security model.

### 18.4. When to Add HTTP Basic Wire Tests

`MockMvc.with(user(...))` bypasses parts of HTTP credential transmission. Supplement with HTTP integration tests covering:

- HTTP requests lacking `Authorization` → verify `401`/`WWW-Authenticate`.
- Valid/invalid Basic headers from test users → verify `401` vs. request proceeding.
- Invalid/expired/under-scoped Bearer headers when using OAuth2 resource server.
- Zero raw passwords/tokens in responses, logs, or metrics.
- TLS/mTLS trust behavior if mandated by gateway.

Complete tests traverse **a real HTTP sender and real servlet/filters** using synthetic credentials and a local test server.

## 19. HTTP Integration Test: Detecting On-Wire Status + Real SOAP Faults

### 19.1. Using Java `HttpClient` to Capture Transport Outcomes

```java
package com.example.orders.soap.security;

import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class SoapHttpWireSecurityIT {

    @LocalServerPort
    int port;

    @Test
    void unauthenticatedHttpRequestGetsBasicChallenge()
            throws Exception {
        String xml = """
            <s:Envelope
                xmlns:s="http://schemas.xmlsoap.org/soap/envelope/">
              <s:Body/>
            </s:Envelope>
            """;

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:" + port
                        + "/ws/orders"))
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "text/xml; charset=utf-8")
                .POST(HttpRequest.BodyPublishers.ofString(xml))
                .build();

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString());

        assertEquals(401, response.statusCode());
        assertTrue(response.headers().firstValue("WWW-Authenticate")
                .orElse("").startsWith("Basic"));
        assertFalse(response.body().contains("<s:Fault"));
        assertFalse(response.body().contains("java.lang."));
    }
}
```

This tests a **Spring Boot app configured with Basic security**, not proof that every server must emit `Content-Type: text/plain` or identical bodies. Goal: verify the **HTTP entry point's** response does not masquerade as a SOAP Fault. Checking `<s:Fault` is illustrative only; for thorough checks, parse XML by QName or assert the response lacks a SOAP media type.

### 19.2. Testing 403 With Real Credentials

To test 403:

1. Provision a synthetic test user `readonly-test` with a test password hash.
2. Send an HTTP Basic header built from test credentials to `/ws/orders`.
3. Assert HTTP status `403` when the user lacks `ROLE_SOAP_CLIENT`.
4. Assert the request never entered the business service.
5. Assert the response contains no secrets, XML requests, or stack traces.

**Never print `Authorization` values in test logs** and never use production passwords. For Bearer auth, use test JWTs/opaque tokens minted by a test identity provider—never copy real staging tokens.

### 19.3. Testing WS-Security Faults After HTTP Authentication Passes

A high-value test uses a **signed SOAP message built with WSS4J and test keys**. Scenario:

```text
Arrange:
  Valid HTTP identity with ROLE_SOAP_CLIENT
  Valid SOAP 1.1 Envelope and WSDL payload QName
  WSS4J policy requires Timestamp + Signature

Case A:
  Valid HTTP credentials + no wsse:Security header

Expected:
  HTTP filter allows request
  SOAP security interceptor rejects
  SOAP Fault emitted when framework can create it
  No business side effect

Case B:
  Valid HTTP credentials + signed message using untrusted cert

Expected:
  HTTP filter allows request
  Signature/trust validation fails
  SOAP security Fault
  No domain mutation

Case C:
  Valid HTTP credentials + valid trusted signature

Expected:
  XML schema and domain authorization still applied
  Success or domain Fault according to business rules
```

**Never assert HTTP 500 alone:** a 500 HTML Java error page does not prove WSS4J caught a security violation. Parse the SOAP Fault, assert a safe code/reason, and assert the domain service was never called.

### 19.4. Namespace-Aware XML Assertions

For SOAP 1.1, Fault QName:

```text
{http://schemas.xmlsoap.org/soap/envelope/}Fault
```

For SOAP 1.2:

```text
{http://www.w3.org/2003/05/soap-envelope}Fault
```

Tests must parse SOAP Envelopes using an XML parser with **DTD/external entities disabled**. Prefixes may be `soap`, `s`, `env`, or anything else; never check substring `"<soap:Fault>"` and mistakenly think no Fault occurred when a parser uses a different prefix.

### 19.5. Distinguishing Valid SOAP Faults From "Fake Faults"

An HTTP 500 with body:

```html
<h1>Internal server error</h1>
```

is not a SOAP Fault. Nor does a body containing literal `<Fault>` outside the proper SOAP Envelope namespace prove a SOAP Fault. Clients and tests must check:

1. MIME type matches the SOAP binding.
2. XML parses safely and namespace-aware.
3. Root is a SOAP Envelope of the right version.
4. SOAP Body contains `Fault` with the exact QName.
5. Contract fault code/reason/detail parse properly.

If `Content-Type` is wrong or XML is malformed, classify it as an **HTTP/transport/protocol failure** rather than pretending it is a typed SOAP Fault.

## 20. Security Testing: Zero Information Leakage and Zero Side Effects

### 20.1. Surfaces That Can Leak Information

- HTTP error pages rendered by servlet containers or proxies.
- SOAP Fault `reason`/`faultstring`/`detail`.
- Exception messages from Java, WSS4J, or XML parsers.
- Mis-customized HTTP `WWW-Authenticate` parameters.
- Spring Security `DEBUG`/`TRACE` logs.
- Spring-WS message tracing logs containing SOAP Bodies or `wsse:Security`.
- APM/trace attributes and centralized logs.
- Metric labels holding raw URLs, tokens, or certificate subjects.

Even an HTTP 401/403 with the "right status" fails security review if the response prints:

```text
unknown-user@example.org has no ROLE_PAYMENT_ADMIN
Unable to load /run/secrets/partner/private-key.p12
Presented JWT: eyJ...
Cannot decrypt payload using alias private-...
```

### 20.2. Using Safe Test Canaries

Create dummy test values:

```text
TEST_ONLY_HTTP_SECRET_42BC
TEST_ONLY_SOAP_PRIVATE_CANARY_84AF
```

On 401/403 or security Fault responses, assert:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;

void assertNoLeaks(String publicResponse, String syntheticCanary) {
    assertFalse(publicResponse.contains(syntheticCanary));
    assertFalse(publicResponse.contains("java.lang."));
    assertFalse(publicResponse.contains("org.springframework."));
    assertFalse(publicResponse.contains("/run/secrets/"));
    assertFalse(publicResponse.contains("Exception in thread"));
}
```

This is a **supplementary helper**; negative string checks are not a complete secrets filter. Better design returns **allowlisted error codes/messages**, testing both proxy error pages and SOAP Fault details.

### 20.3. Never Debug Failures by Printing Raw SOAP Messages

`Wss4jSecurityInterceptor` handles `wsse:BinarySecurityToken`, X.509, `UsernameToken`, and XML Signatures. Raw SOAP message tracing can record PII and security tokens even without private keys.

When debugging, log normalized metadata:

```text
event=soap_security_rejected
stage=ws_security
operation=submit_order
partner_profile=partner_a
category=SIGNATURE_VALIDATION_FAILED
correlation_id=synthetic-req-1001
```

Never log raw signed XML, `Authorization` headers, password callback outputs, key material, or certificate chains unless explicitly permitted by policy.

### 20.4. Testing Zero Side Effects Across Layers

| Scenario | Rejecting Layer | What Must Be Proven |
|---|---|---|
| HTTP 401 | HTTP authentication | `MessageDispatcherServlet`/domain never invoked |
| Role-based HTTP 403 | HTTP authorization | SOAP endpoint/domain never invoked |
| CSRF-based 403 | HTTP CSRF filter | Zero write side effects |
| Invalid WS-Security Signature | SOAP security interceptor | Domain service never invoked |
| Invalid XSD | SOAP validation | Business mutations never run |
| Domain authorization failure | Application service | Entities/permissions remain unchanged |
| Malformed XML/XXE | Parser ingress | Zero external file/network reads; domain never runs |

Do not assert exceptions alone. Use test spies or transactional repository checks to verify **system state did not change**.

### 20.5. Negative Tests Must Not Weaken Production Policy

Never make tests pass by:

```java
// Actions NEVER to use as fixes:
// http.authorizeHttpRequests(...permitAll())
// security.setValidationActions("")
// trustAnyCertificate()
// disable CSRF globally
// disable TLS hostname verification
```

If a test lacks a signed SOAP fixture, **generate a fixture signed with test keys** or use a WSS4J-enabled test peer rather than turning off WS-Security to get HTTP 200.

## 21. Preventing Security Bypasses Across Multiple URLs, Endpoints, and Gateways

### 21.1. `SecurityFilterChain` Ordering

With multiple `SecurityFilterChain` beans and `@Order`, the **first matching chain** handles the request. A common bug:

```text
Chain 1: /** -> permitAll
Chain 2: /ws/** -> hasRole(SOAP_CLIENT)
```

Because Chain 1 matches first, Chain 2 never sees `/ws/**`. Define ordering and matchers so the **SOAP security chain applies first**, and ensure no URL falls outside all chains.

### 21.2. Servlet Path and Context Path

Suppose the public URL is:

```text
https://api.example.org/integration/ws/orders
```

while the servlet context path is `/integration` and servlet mapping is `/ws/*`. Security matchers evaluate servlet request path segments per Spring Security/version rules. **Test actual requests behind reverse proxies/context paths** rather than pasting the entire public URL string into a matcher without checking.

An unprotected route caused by a path mismatch is far worse than a 401/403, because it lets SOAP requests walk straight into the endpoint.

### 21.3. Gateway 401/403 Means the Backend Never Saw the Request

When an API gateway returns HTTP 401, the Spring-WS backend **may never receive the request**. If the backend remains reachable directly via internal routes, enforce:

- Backend accepts traffic exclusively from the allowed trust boundary.
- Gateway authentication cannot be bypassed via internal URLs.
- mTLS/network policies between gateway and backend if needed.
- Forwarded verified identity headers carry trust/anti-spoofing controls.
- WSS4J/business authorization still enforces per contract.

**Never trust external caller-sent `X-Partner-ID` or `X-User-Name` headers** unless the gateway strips/overwrites them and the backend strongly authenticates the sender.

### 21.4. HSTS/CORS and Content Types

SOAP over HTTPS still needs TLS settings, proxy certificate checks, and `Content-Type`/body limits. CORS is a browser-origin policy and does not protect server-to-server SOAP clients from credential theft or SSRF; HSTS upgrades browser traffic to HTTPS without replacing mTLS or WS-Security.

Never interpret a CORS/preflight 403 as WSS4J rejecting a signature—they belong to completely different layers.

## 22. Diagnostic Matrix: Pinpointing the Failing Layer

| Symptom | Potential Failing Component | Verification and Fix |
|---|---|---|
| HTTP 401, `WWW-Authenticate: Basic` | HTTP Basic authentication | Check credentials, realm, authentication provider |
| HTTP 401, `WWW-Authenticate: Bearer` | OAuth2 Resource Server | Check token validity, issuer, audience, expiration |
| HTTP 401 despite SOAP containing `wsse:Signature` | Missing HTTP credentials | Never treat SOAP signatures as replacing HTTP authentication |
| HTTP 403 for authenticated user | HTTP route authority | Check `SecurityContext` roles/scopes |
| HTTP 403 after POST with session cookie | CSRF filter or access policy | Check CSRF token, session/browser flow, filter chain |
| HTTP 403 despite holding the right role | Gateway denial, wrong matcher, or CSRF | Identify which hop responded and inspect effective chain |
| HTTP 403 with Bearer `insufficient_scope` | OAuth2 authorization | Fix scopes/permissions rather than endlessly refreshing |
| HTTP 500 containing SOAP 1.1 Fault | SOAP processing | Parse Fault QName and code/reason/detail |
| HTTP 500 containing HTML | Container/gateway/server error | Do not parse with JAXB; inspect HTTP layer |
| SOAP `FailedAuthentication` | WS-Security token/profile | Check UsernameToken, certificate trust, policy |
| SOAP `FailedCheck` | XML signature/check failure | Check `SignedParts`, data tampering, algorithms |
| SOAP timestamp error | WS-Security replay/freshness | Check clock skew, TTL, timestamp signing |
| SOAP decryption error | WSS4J decryption `Crypto` | Check recipient alias, private key, algorithm |
| Business "not permitted" SOAP Fault | Domain authorization | Check caller identity/tenant/account permissions |
| SOAP Fault after fixing HTTP 401 | HTTP now passes; SOAP policy still fails | Troubleshoot WS-Security separately |
| `SSLHandshakeException` | TLS/mTLS layer | Check hostname/certificate chain/truststore |
| `WebServiceTransportException` | SOAP client HTTP sender | Inspect status/media type/captured response |
| `SoapFaultClientException` | SOAP peer returned Fault | Read Fault per binding; don't infer solely from 500 |
| `WebServiceIOException` | Network, connect/read timeout | Conditional retry, idempotency, and circuit breakers |
| SOAP parser rejects prohibited DTD | XML ingress security | Never weaken XML hardening |
| WSS4J rejects signature despite gateway HTTP 200 | SOAP-level policy | Check Body signature, trust, and actions |
| Valid HTTP Basic yet endpoint never runs | Authorization/servlet/WSS4J | Correlate across layers and verify mappings |
| `Wss4jSecurityInterceptor` never runs | Misconfigured interceptor chain | Check `WsConfigurer`/mappings and test signed messages |
| Endpoint runs even when signature missing | Security bypass | Block release, fix interceptor/mapping |
| SOAP Fault leaks keystore path | Fault resolver/logging | Return generic messages and redact diagnostics |
| 401/403 appears only behind proxy | API Gateway policy | Inspect public routes, forwarded identity, mTLS |
| 403 disappears when disabling CSRF globally | Mis-scoped CSRF policy | Model security properly; scope exemptions strictly |
| Valid cert yet caller blocked | Business authorization | Check domain permissions; never use "trust-all" |

### 22.1. Low-Risk Debugging Sequence

1. **Confirm whether an HTTP response arrived.** If TLS handshake failed or connection reset, do not start looking for SOAP Faults.
2. **Read HTTP status and `WWW-Authenticate`.** 401 usually points to authentication; 403 usually points to permissions/policies/CSRF.
3. **Identify which component responded.** Gateway, servlet filter, Spring Security, or Spring-WS? Use tracing/correlation without logging raw tokens.
4. **Check `Content-Type`.** Expect `text/xml`, `application/soap+xml`, `text/html`, or plain text.
5. **If SOAP, parse safely with namespace awareness.** Inspect `Fault`, code/subcode, reason, and contract fault detail.
6. **Verify WS-Security.** Check token/signature/timestamp/certificate/`KeyIdentifier` and signed parts.
7. **Check business authorization.** Is the caller permitted on that specific resource/tenant?
8. **Verify zero side effects and zero leaks.** Even a properly coded error fails if it mutated the DB.

### 22.2. Never Debug by Intentionally Breaking Security

Dangerous actions:

```text
Disable signature verification
Accept all X.509 certificates
Turn off HTTPS hostname validation
Remove hasRole/hasAuthority check for /ws/**
Make every SOAP operation permitAll
Disable CSRF globally without threat analysis
Log raw HTTP Authorization and wsse:Security
Retry payment commands repeatedly after 401/403
```

Instead, build a **test profile** with dedicated test keystores/certificates and identities, pinpointing the failing stage via bounded logs and signed SOAP fixtures.

## 23. Designing Monitoring, Metrics, and Operational Runbooks

### 23.1. Separating Metrics by Layer

| Metric | Meaning |
|---|---|
| `http_requests_total{status,route}` | 401/403/5xx per HTTP route |
| `soap_transport_auth_rejected_total{scheme}` | HTTP Basic/Bearer rejections, if measurable |
| `soap_http_authorization_denied_total{policy}` | Missing role/scope or HTTP denials |
| `soap_fault_total{category,operation}` | Business, schema, or security Faults |
| `soap_ws_security_rejected_total{category}` | Signature, trust, timestamp, token failures |
| `soap_parser_rejected_total{category}` | Malformed XML, DTD, size, schema |
| `soap_request_duration_seconds{operation}` | SOAP endpoint latency |
| `soap_client_transport_errors_total{partner}` | Outbound client HTTP/network errors |
| `soap_security_context_mismatch_total` | HTTP identity vs. SOAP signer policy mismatches |
| `soap_replay_rejected_total{partner}` | Messages rejected by anti-replay policy |

**Never put raw JWTs, `Authorization`, unbounded `wsa:MessageID`, SOAP Bodies, X.509 subjects, unbounded URL inputs, or exception messages into metric labels.** Those expose sensitive data or explode cardinality.

### 23.2. Example Safe Categorized Logs

```text
timestamp=2026-11-27T03:00:00Z
component=soap-http-security
event=authentication_failed
route=/ws/orders
scheme=basic
http_status=401
correlation=synthetic-1001
```

```text
timestamp=2026-11-27T03:00:01Z
component=soap-http-security
event=authorization_denied
route=/ws/orders
http_status=403
policy=SOAP_CLIENT_ROLE
correlation=synthetic-1002
```

```text
timestamp=2026-11-27T03:00:02Z
component=soap-ws-security
event=security_fault
operation=submit_order
category=SIGNATURE_FAILED
correlation=synthetic-1003
```

These timestamps and correlation values are **illustrative only**. In production, use your official observability stack with access/retention controls. An event like `SIGNATURE_FAILED` is an **aggregated code**, revealing no secret signature or certificate material.

### 23.3. Operational Alerts

Signals to watch:

- Spike in 401s after rotating HTTP Basic passwords or OAuth tokens.
- Spike in 403s after updating role/scope policies.
- Unexpected 403s on SOAP POST after a release due to CSRF matcher or filter ordering changes.
- Spike in WS-Security Faults after certificate rotation or `KeyIdentifier` updates.
- Spike in Timestamp Faults due to clock skew with a partner.
- SOAP Faults turning into HTML 500s after reverse-proxy changes.
- Unsigned requests still reaching domain services—a **critical security bypass**.
- Truststore/keystore access errors or approaching certificate expiration.

A good dashboard **separates HTTP authentication failures, SOAP security failures, and business authorization failures**. Lumping them all into HTTP 500 / `error_count` hides which layer broke.

### 23.4. Error-Code Runbooks

**Sudden spike in 401s:** check identity providers/credentials/token issuers, challenge headers, and safe gateway logs. Never dump tokens or passwords for comparison.

**Sudden spike in 403s:** check role/scope edits, CSRF, chain ordering, route matchers, and proxy policies. Never disable authorization across the board.

**Spike in security SOAP Faults:** check WSS4J `Crypto`, certificate trust/expiry, signature parts, timestamps, and recent policy updates. Test with a signed fixture before rolling back or rotating.

**Spike in HTTP 500s:** check whether a SOAP Fault is present; if so, inspect code/reason; if HTML/plain text, investigate servlet/container/gateway.

**Spike in TLS failures:** check certificate chains, SNI/hostnames, mTLS/client certificates, and the HTTP sender's truststore. Do not confuse with SOAP X.509 signers.

## 24. Decision Flow: Who Should Generate the Security Response?

```mermaid
flowchart TD
    A["SOAP client request"] --> B{"Valid TLS/HTTP connection?"}
    B -->|No| C["TLS / network error; expect no SOAP Fault"]
    B -->|Yes| D{"Valid HTTP credentials?"}
    D -->|No| E["HTTP 401 + appropriate challenge"]
    D -->|Yes| F{"HTTP route policy/CSRF pass?"}
    F -->|No| G["HTTP 403"]
    F -->|Yes| H{"Does SOAP parse?"}
    H -->|No| I["Ingress error; may lack SOAP Fault"]
    H -->|Yes| J{"Does WS-Security policy pass?"}
    J -->|No| K["SOAP security Fault per binding"]
    J -->|Yes| L{"Does XSD/JAXB contract pass?"}
    L -->|No| M["SOAP validation Fault if constructible"]
    L -->|Yes| N{"Does domain authorization pass?"}
    N -->|No| O["Domain SOAP Fault / policy denial"]
    N -->|Yes| P["Successful SOAP response"]
```

### 24.1. Example Decision Log for a Payment Request

```text
Request: SubmitPayment
Transport: HTTPS
HTTP Authorization: Bearer test token
SOAP WS-Security: X.509 Signature + Timestamp
Body QName: {urn:example:payments:v1}SubmitPaymentRequest

Check 1 TLS:
  Unknown server cert -> TLS failure, not HTTP 401.

Check 2 HTTP authentication:
  Expired JWT -> HTTP 401, SOAP not parsed.

Check 3 HTTP authorization:
  Valid JWT, missing soap.invoke scope -> HTTP 403.

Check 4 SOAP security:
  Valid JWT and scope, invalid ds:Signature -> SOAP Fault.

Check 5 XSD:
  Valid HTTP and SOAP security, wrong QName -> SOAP validation Fault.

Check 6 domain:
  Everything valid but account not owned by tenant -> domain Fault.

Check 7 success:
  Valid caller, message and domain permissions -> response.
```

Never execute payment side effects before all mandatory checks finish. For retryable operations, manage a stable `clientRequestId`/idempotency key in the domain service—never rely on HTTP status or `MessageID` to guess whether the server processed the request.

## 25. Pre-Production Checklist for SOAP Security Integration

### HTTP Transport and Spring Security

- [ ] Identified SOAP servlet URL, context path, public gateway path, and filter-chain matchers.
- [ ] `SecurityFilterChain` has proper `@Order`; no `permitAll` chain swallows `/ws/**`.
- [ ] HTTP authentication scheme defined: Basic, Bearer, mTLS, or matching policy.
- [ ] HTTP 401 returns scheme-appropriate challenges without leaking raw credentials.
- [ ] HTTP 403 accurately reflects denial policies/CSRF without impersonating a SOAP Fault.
- [ ] CSRF evaluated against browser/cookie threat models; never disabled globally carelessly.
- [ ] HTTPS/mTLS verifies peers, certificate chains, hostnames, and client identities as needed.
- [ ] Internal/direct routes cannot bypass the gateway and Spring Security.

### SOAP, WSS4J, and Domain

- [ ] `MessageDispatcherServlet`/SOAP message factory configured for the right SOAP version.
- [ ] XML parser blocks DTDs/external entities and enforces size/resource limits.
- [ ] `Wss4jSecurityInterceptor` registered for every protected SOAP operation.
- [ ] WS-Security validation mandates expected tokens, timestamps, signatures, and signed parts.
- [ ] Signer certificates verified against trust and identity policies.
- [ ] HTTP principal and SOAP signer reconciled when contract mandates matching identities.
- [ ] Partner/tenant/resource authorization enforced before business side effects.
- [ ] XSD/WSDL/QName, `SOAPAction`, and WS-Addressing verified independently per binding.
- [ ] SOAP Fault codes/reasons/details adhere to contract without echoing exceptions or secrets.
- [ ] SOAP 1.1/1.2 HTTP Fault behavior verified on the wire.

### Client, Testing, and Operations

- [ ] Clients distinguish transport errors from `SoapFaultClientException`.
- [ ] Clients never endlessly retry 401/403 or WS-Security Faults.
- [ ] Timeouts/503s/connection resets handled with proper idempotency/reconciliation.
- [ ] Tests cover 401 missing credentials, 403 missing role/scope, and 403 CSRF where applicable.
- [ ] Tests cover missing/invalid signatures, untrusted certs, and expired timestamps yielding SOAP Faults.
- [ ] Positive-control tests verify valid signed SOAP and domain authorization.
- [ ] Tests cover malformed XML / HTTP 413/415 with zero leaked stack traces.
- [ ] Zero business side effects asserted on every rejection branch.
- [ ] HTTP status, `Content-Type`, Fault QName, and `WWW-Authenticate` verified.
- [ ] Logs/metrics/traces redact tokens, SOAP security headers, and PII.
- [ ] Certificate/password rotation, expiry alerts, and incident runbooks have clear owners.
- [ ] Interoperability tests run between Spring-WS clients and partner/independent stacks.

## 26. Hands-On Exercises

### Exercise 1 — Classify 12 Scenarios

Given these scenarios:

1. Missing HTTP `Authorization`.
2. Wrong Basic password.
3. Expired Bearer token.
4. Valid Bearer token missing `soap.invoke` scope.
5. Authenticated user lacking `ROLE_SOAP_CLIENT`.
6. HTTP POST rejected by `CsrfFilter`.
7. Passes HTTP, SOAP missing mandatory `wsse:Security`.
8. Passes HTTP, SOAP Signature altered by one byte.
9. Passes HTTP, valid WS-Security, XSD-invalid `SubmitOrderRequest`.
10. Valid XML, trusted signer, user lacks order-cancellation permission.
11. Client does not trust HTTPS server certificate.
12. HTTP 500 returning a proxy HTML error page.

For each case, identify the **handling layer**, **expected response/exception**, **whether a SOAP Envelope/Fault exists**, **whether to retry**, and **one critical test assertion**. Never answer that all security errors are 403.

### Exercise 2 — Build a Spring Security Chain Protecting Only SOAP

Write an HTTP Basic configuration:

```text
Path: /ws/**
Required role: SOAP_CLIENT
Session: Stateless
CSRF: analyze and decide specifically for the SOAP endpoint
Other paths: protected by an appropriate fallback policy
```

Test:

- Missing credentials → 401.
- Valid credentials missing role → 403.
- Holding role → clears HTTP chain to reach SOAP layer.
- URLs outside `/ws/**` do not accidentally become public.

Explain how `securityMatcher` differs from `requestMatchers` and from Spring-WS `@PayloadRoot`.

### Exercise 3 — Diagnose a CSRF-Caused 403

Create a test app with CSRF enabled for a browser/session endpoint. Send a SOAP POST with a session cookie and no CSRF token; observe 403. Next:

1. Send a request with a valid CSRF token to confirm the root cause.
2. Propose a dedicated machine-to-machine SOAP path free of browser sessions.
3. Determine whether `ignoringRequestMatchers("/ws/**")` is safe under your threat model.
4. Prove CSRF was not disabled on the web UI.
5. Prove this 403 is **not** a WSS4J Fault.

### Exercise 4 — WS-Security Fault Carrying HTTP 500

Build a Spring-WS test server with mandatory `Wss4jSecurityInterceptor`:

```text
Validation actions: Timestamp Signature
Trusted signer: client-test certificate
```

Send:

1. Valid HTTP credentials, no WS-Security Header.
2. SOAP signed with an untrusted test cert.
3. Valid signed SOAP, then alter a signed Body element.
4. Valid signed SOAP with an expired Timestamp.
5. Valid signed SOAP matching the contract.

For each request, assert **zero side effects** on security failures. On rejections, verify the SOAP Fault by QName/code/reason—never assert HTTP 500 alone.

### Exercise 5 — HTTP 401 With a Valid XML Signature

Craft a SOAP request with a valid WSS4J signature while **omitting HTTP Basic/Bearer credentials**. When the filter mandates HTTP auth:

- Predict the outcome.
- Verify the request never reached `Wss4jSecurityInterceptor`.
- Supply valid HTTP credentials and observe SOAP processing.
- Explain why a SOAP signature does not automatically replace HTTP authentication.

### Exercise 6 — HTTP 403 With a Valid SOAP Payload

Using `READ_ONLY` role, send a WSDL/XSD-valid `CancelOrderRequest` with valid `wsa:Action` and signature. The HTTP chain requires `SOAP_CLIENT`.

Verify:

1. Request gets 403 at the filter.
2. `@Endpoint` is never called.
3. JAXB need not run to decide HTTP 403.
4. SOAP headers/actions cannot bypass missing HTTP permissions.
5. Even after granting `SOAP_CLIENT`, the domain must still check permission on the specific order.

### Exercise 7 — Security SOAP Fault vs. Business SOAP Fault

Build `SubmitPaymentRequest` per the sample XSD. Design:

```text
SECURITY_VALIDATION_FAILED  -> generic security fault
PAYMENT_ACCOUNT_FORBIDDEN   -> typed domain fault
INVALID_PAYMENT_PAYLOAD    -> schema/contract fault
```

Design fault codes/details for each layer without leaking partner account ownership or internal certificate paths. Write positive and negative tests proving **no catch-all handler** collapses every error into HTTP 403.

### Exercise 8 — Write a Client Handling Three Error Categories

Write a Spring-WS `OrdersSoapClient` using `WebServiceTemplate`:

1. Handle `SoapFaultClientException` as a typed SOAP failure.
2. Handle HTTP 401/403 transport errors using a sender-compatible adapter/classification.
3. Handle `WebServiceIOException` for network/timeout errors.
4. Never unmarshal HTML/JSON error pages as JAXB responses.
5. Never auto-retry 401/403/WS-Security Faults.
6. On post-command network timeouts, use idempotency/reconciliation.

Test against a local HTTP server returning 401 Basic, 403 `text/plain`, 500 SOAP Fault, and 500 HTML sequentially, comparing resulting exceptions/outcomes.

### Exercise 9 — Proxy Returns 401/403; Backend Never Sees Request

Topology:

```text
Partner -> API Gateway -> /ws/orders Spring Boot -> Spring-WS
```

Implement:

- Configure a gateway rule requiring credentials.
- Send requests without credentials; assert backend domain invocations = 0.
- Send requests with credentials lacking scope; assert gateway 403.
- Send requests accepted by the gateway with invalid WS-Security; assert backend SOAP Fault.
- Verify forwarded identities are signed/verified or allowed solely across a trust boundary.
- Prove direct backend URLs cannot bypass the policy.

### Exercise 10 — Multiple Chains and Testing Ordering

Create two chains:

```text
@Order(1) /ws/** -> hasRole(SOAP_CLIENT)
@Order(2) remaining paths -> application policy
```

Write tests proving the SOAP chain always matches. Then intentionally add a test-only `permitAll` chain with broken ordering to observe the test catching the bypass. Restore proper ordering. Never ship intentionally broken config to production.

### Exercise 11 — Protecting Error Data

Using a canary value:

```text
TEST_ONLY_SOAP_SECRET_6A29
```

Trigger 401, 403, WS-Security Fault, and domain Fault. For each:

- Assert HTTP bodies omit the canary.
- Assert SOAP Faults omit raw key paths, tokens, and certificate chains.
- Capture application logs with a test appender and assert zero raw `Authorization`/`wsse:Security`.
- Confirm proxy error pages print no stack traces.
- Never print the captured secret/canary itself into CI failure logs.

### Exercise 12 — SOAP 1.1/1.2 Interoperability Testing

For the same business service:

1. Build a SOAP 1.1 binding; inspect Faults and HTTP statuses.
2. Build a SOAP 1.2 binding; inspect `Code`/`Reason` and `application/soap+xml`.
3. Compare responses when HTTP authentication fails prior to SOAP: 401/403 need no SOAP Envelope.
4. Compare WS-Security Faults once SOAP parses: version-specific Fault structures.
5. Test with a client from another stack to verify independence from XML prefixes or single-status assumptions.

## 27. Summary

**HTTP 401, HTTP 403, and security SOAP Faults are not three labels for the same error.** HTTP **401** typically signals missing or rejected HTTP credentials and may include `WWW-Authenticate`. HTTP **403** typically signals an identified caller lacking permissions, or rejection by an HTTP policy such as CSRF. Both can occur **before Spring-WS parses SOAP** and need not include a SOAP Envelope.

A **security SOAP Fault** occurs once a request/response enters SOAP processing and violates WS-SecurityPolicy or message-level security rules: tokens, timestamps, XML Signatures, trust, encryption, or another policy. Under the SOAP 1.1 HTTP binding, Faults typically pair with **HTTP 500**; under SOAP 1.2, HTTP bindings/implementations vary. Never infer error categories from HTTP status alone—inspect **`Content-Type`, SOAP Envelope, Fault QName/code/reason/detail, and which component responded**.

In Spring-WS, **`SecurityFilterChain`** protects HTTP transport, **`Wss4jSecurityInterceptor`** verifies SOAP message security, **JAXB/XSD** enforces data structure, and **service/domain authorization** decides whether a caller may act on a specific resource. These layers complement one another without automatically replacing each other. **TLS/mTLS** secures and authenticates transport—it does not mean an XML Signature was verified.

An enterprise SOAP integration is reliable only with **security configured at the right boundaries**, **clear HTTP and SOAP Fault contracts**, **clients classifying errors before retrying**, **zero-side-effect testing**, **no secrets leaked through Faults/logs**, and **end-to-end tests with partners or independent SOAP stacks**. That is how to distinguish HTTP 401, HTTP 403, and security SOAP Faults accurately in practice—instead of editing XML when the bug sits in an HTTP filter, or disabling WS-Security when the real issue is a certificate contract.
