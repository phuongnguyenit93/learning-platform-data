# HTTP Basic Authentication, Client-Side TLS, and WS-Security UsernameToken

In SOAP systems built with **Spring Web Services (Spring-WS)**, the three concepts **HTTP Basic**, **client-side TLS**, and **WS-Security UsernameToken** frequently appear side by side in partner integration requirements. All three deal with identity or passwords, yet they are enforced at **different layers**. Consequently, enabling one mechanism does not automatically activate the other two, and a requirement to "authenticate" is not enough to determine where configuration belongs.

- **HTTP Basic Authentication:** the HTTP client sends `Authorization: Basic …`; the Spring Security filter chain or gateway validates the credentials **before the SOAP endpoint executes**.
- **Client-side TLS:** the SOAP client verifies the **TLS server's** identity via certificate, hostname, and truststore. When **mutual TLS (mTLS)** is used, the client also presents its own certificate so the TLS server/gateway authenticates the **client-side TLS peer**.
- **WS-Security UsernameToken:** the SOAP message carries `wsse:UsernameToken` inside `soap:Header`; a WS-Security processor such as Apache WSS4J integrated with Spring-WS validates the token **under message-level policy**, independent of HTTP Basic.

This lesson belongs to the **Spring Security Integration** chapter of the `SPRING_WEB_SERVICES` module. We will build a **contract-first** mindset grounded in XSD/WSDL/JAXB, separating the responsibilities of HTTP filters, HTTPS clients, `Wss4jSecurityInterceptor`, and application authorization; we will also examine PasswordText/PasswordDigest, nonce/Created, certificates, SOAP Faults, proxies, timeouts, interoperability testing, and dangerous misconfigurations.

> **Principle:** "HTTP 401", "TLS handshake failure", and "SOAP security Fault" are **three distinct error classes**. Authentication at any layer **does not automatically grant authorization** for an operation, tenant, or order. Always verify **where identity was authenticated**, **across which boundary it was propagated**, and **from which source the business service obtains its principal**.

## 1. Map of the Three Authentication Layers in a SOAP Call

A partner request may pass through all three layers before reaching the business endpoint:

```mermaid
flowchart TD
    A["Spring-WS SOAP Client"] --> B{"TLS handshake"}
    B -->|"Client verifies server cert/hostname"| C["HTTPS channel"]
    B -->|"Trust/hostname fail"| X["TLS failure: no SOAP Fault yet"]
    C --> D{"HTTP Basic / SecurityFilterChain"}
    D -->|"Invalid/missing Authorization"| Y["HTTP 401 + WWW-Authenticate"]
    D -->|"Passed"| E["MessageDispatcherServlet + SOAP parser"]
    E --> F{"WSS4J UsernameToken validation"}
    F -->|"Invalid token/policy"| Z["SOAP security Fault or profile error"]
    F -->|"Valid token"| G["Verified actor / Spring Security bridge"]
    G --> H{"Operation–tenant–resource authorization"}
    H -->|"Unauthorized"| Q["Access-denied Fault"]
    H -->|"Authorized"| I["JAXB endpoint + application service"]
```

The diagram illustrates a **system using all three layers**; not every SOAP API requires HTTP Basic, mTLS, and UsernameToken simultaneously. Some systems use HTTPS + HTTP Basic; some use HTTPS + UsernameToken; others require mTLS + SOAP signatures. The choice must follow the **threat model, partner contract, and organizational policy**.

In architectures with an API gateway, **HTTP Basic and mTLS may be checked at the gateway** rather than in the Spring-WS application. In that case, you must define how the gateway conveys the authentication result to the backend over a **trusted channel**, avoiding trusting any HTTP header asserted directly by a public client.

## 2. Comparing Protection Scope and Processing Location

| Criterion | HTTP Basic | Client-Side TLS; mTLS When Required | WS-Security UsernameToken |
| --- | --- | --- | --- |
| Credential location | HTTP `Authorization` header | TLS handshake, certificate, and proof-of-possession | `wsse:Security/wsse:UsernameToken` in SOAP Header |
| Verifying component | HTTP gateway, `SecurityFilterChain`, authentication provider | TLS server/client, SSL context, trust/key managers | WS-Security processor, WSS4J callback/validator |
| Which identity is verified | HTTP account/credential | TLS peer/server; plus client peer via mTLS | Username in SOAP token per credential/policy |
| Password confidentiality | **No**, since Base64 is only encoding | TLS protects bytes **across the TLS hop** | Depends on PasswordText/Digest and channel/message protection |
| Protects SOAP Body from modification across hops | No | Byte integrity only across the TLS hop | UsernameToken **alone does not sign the Body** |
| Needs XSD/WSDL to verify? | No | No | Not necessarily; WS-Security contract/profile must be clear |
| Typical error outcome | HTTP 401/403 | TLS handshake/connection exception | SOAP Fault if SOAP could be created/parsed |
| Populates `SecurityContextHolder` automatically? | Possible via Spring Security filter | Not by default if terminated at gateway | **Must not be assumed**; requires integration/bridge |
| Grants `CancelOrder` permission automatically? | No | No | No |
| Prevents XXE/DTD and XML bombs? | No | No | No; the first parser must still be hardened |
| Prevents retries from creating duplicate transactions? | No | No | No; requires business idempotency |

### Three Questions to Ask When Onboarding Partner Requirements

1. Does the partner require **HTTP Basic** or **SOAP UsernameToken**? Having a username/password **does not imply the same protocol**.
2. Does "client-side TLS" mean **the client must trust the server certificate** (always required for properly secured HTTPS) or **the client must present a certificate for mTLS**? Those are two different responsibilities.
3. Who verifies identity: **the gateway**, **the Spring Security HTTP filter**, **the WS-Security interceptor**, or a combination? Who enforces **authorization** in the application service?

If a specification only says "SOAP security: username/password", verify **whether it refers to the HTTP header or the WS-Security SOAP Header** in the integration contract; never guess one or the other.

## 3. What Does HTTP Basic Actually Send?

HTTP Basic is an **HTTP** authentication mechanism, typically formatted as:

```http
POST /services/orders HTTP/1.1
Host: api.partner.example
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
Authorization: Basic <base64-encoded-credentials>
```

The value after `Basic` is the Base64 encoding of `username:password` per HTTP Basic rules. **Base64 is not encryption**; any party able to read the header can decode the credentials. Therefore, use Basic only over **fully verified HTTPS**, never over plaintext HTTP.

If credentials are wrong or missing, the server/gateway usually returns a challenge before processing SOAP:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="soap-partner"
Cache-Control: no-store
```

An HTTP 401 response **need not contain a SOAP Envelope**; a Spring-WS client may encounter an HTTP/transport/authentication error rather than a `SoapFaultClientException`.

### Important Considerations With Basic

- Basic resends credentials on matching HTTP requests; secrets must be managed as **long-lived passwords or scoped credentials**, never logged.
- HTTP clients may use **challenge–response** or **preemptive Basic** depending on configuration. Not every HTTP sender transmits the Authorization header on the first request.
- Proxy routing or HTTP redirects can leak credentials to the wrong hostname if the HTTP client is configured unsafely.
- When Basic is verified at the gateway, the downstream SOAP application needs a **trusted way to receive the authenticated identity** instead of blindly trusting an external `X-User` header.
- HTTP Basic distinguishes "unauthenticated" from "authenticated but unauthorized"; **401** and **403** carry distinct HTTP semantics, though the endpoint may define its own Fault policy.

**Do not place Basic credentials inside the SOAP Body or SOAPAction.** The HTTP client/message sender generates HTTP Authorization, while the JAXB marshaller handles the SOAP payload.

## 4. Spring Security `SecurityFilterChain` for HTTP Basic

In modern Spring Security, HTTP Basic is typically enforced using a `SecurityFilterChain`. The following Java snippet is a **servlet configuration example**, applying to SOAP POST under `/services/**` and assuming `MessageDispatcherServlet` is registered on that path:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SoapHttpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain soapHttpSecurity(HttpSecurity http)
            throws Exception {

        http.securityMatcher("/services/**");

        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.POST, "/services/**")
                .authenticated()
                .anyRequest().denyAll());

        http.httpBasic(Customizer.withDefaults());

        http.sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS));

        // Consider CSRF configuration only for stateless SOAP APIs that do
        // not rely on browser cookies/sessions as automatic credentials.
        // See the dedicated explanation below.

        return http.build();
    }
}
```

**This example does not define a user store.** You must configure an `AuthenticationProvider`, `UserDetailsService`/password encoder, or matching provider so Spring Security validates real accounts. Never hard-code users/passwords in source code. In an application with multiple `SecurityFilterChain` beans, ensure no higher-priority chain lets requests reach the SOAP servlet unauthenticated.

### Filter Chain Scope and Servlet Mapping Must Align

Suppose the SOAP servlet has two entry paths: `/services/orders` and `/legacy/ws/orders`. The chain above only protects `/services/**`; if the legacy path still routes to the same endpoint, it can create an **HTTP Basic bypass**.

Verify in practice:

1. Public URLs behind the gateway/reverse proxy.
2. `contextPath` and `servletPath` of Spring MVC/Servlet container.
3. Actual `MessageDispatcherServlet` mapping.
4. Matchers and ordering of all `SecurityFilterChain` beans.
5. How paths not matching this chain traverse other chains.
6. Whether clients can POST directly to the backend bypassing the gateway.

**Paths failing to match a security matcher are not automatically denied**; the outcome depends on the remaining security chains. When designing a private SOAP API, enforce a default **deny/authenticated** policy across all active entrypoints.

### CSRF When Using HTTP Basic

In some cases, a SOAP API uses Basic with **non-browser service accounts**, without relying on browser cookies/sessions, so a team configures a CSRF exemption for that endpoint. However, **HTTP Basic can also be auto-sent by a browser after a user logs in**, creating CSRF risk for state-changing requests.

Therefore, **do not disable CSRF by default merely because "this is SOAP"**. If opting for an exemption, verify that the endpoint does not accept ambient browser credentials or has equivalent CSRF controls, restrict the exemption strictly to the exact path/method, and test state-changing routes. Combine with HTTPS, authorization, and proper CORS/browser policies.

## 5. HTTP Basic at the Gateway vs. HTTP Basic in Spring Security

Two common architectures appear:

```mermaid
flowchart LR
    A["SOAP client"] --> B["Public gateway"]
    B --> C["Spring Security filters"]
    C --> D["Spring-WS dispatcher"]
    D --> E["Application service"]
```

| Model | What Does the Gateway Do? | What Must the Backend Do? |
| --- | --- | --- |
| Basic checked at backend | Forwards HTTPS requests/headers per policy | `SecurityFilterChain` authenticates Basic and enforces authorization |
| Basic checked at gateway | Blocks invalid credentials, maps service account | Accepts verified identity only via trusted channel; still enforces authorization |
| Both gateway and backend authenticate | Both validate per contract | Avoid leaking secrets, keep policy clear; avoid confusing double challenges |
| Gateway exchanges Basic for internal credential | Exchanges/propagates managed identity | Never trusts forged external headers; verifies backend permissions |

**Never blindly treat `X-Authenticated-User: partner-a` as a trusted identity.** Public clients can inject a header with the same name. The gateway must **strip/overwrite client-supplied headers**, authenticate the backend link, and pass identity via a trusted mechanism such as mTLS/service tokens or a protected pre-auth scheme.

Spring Security's `SecurityContextHolder` inside a servlet request typically holds the principal after the Basic Authentication Filter succeeds. However, if Basic is checked solely at the gateway, the backend will **not automatically hold the same `Authentication`** without proper pre-auth/identity propagation setup.

## 6. Spring-WS Client Sending Basic: Put It on the HTTP Sender, Not the SOAP Header

In a Spring-WS client, `WebServiceTemplate` prepares the SOAP message and uses a `WebServiceMessageSender` for transport. **HTTP Basic belongs in the HTTP sender/client credentials configuration.**

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersSoapClient {
    private final WebServiceTemplate template;

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(GetOrderRequest request) {
        return template.marshalSendAndReceive(
                request,
                new SoapActionCallback(
                        "urn:example:orders:v1:GetOrder"));
    }
}
```

`GetOrderRequest` is assumed to be an XSD-generated JAXB class; the `template` bean must be configured with a marshaller/unmarshaller, default URI, HTTP sender, and credential policy. This snippet **does not attach Basic itself**, as that is the HTTP transport's responsibility.

### Choosing the Right HTTP Sender for Your Version

Some Spring-WS versions use an `HttpURLConnection`-based sender; other versions/dependency combinations support Apache HttpClient 4 or 5 with credentials providers, TLS, proxies, and connection pools. **Class names and credential setters vary by Spring-WS/HTTP client version.**

Rather than assuming one Java class compiles across every release, follow this model:

```text
WebServiceTemplate
  └── HTTP WebServiceMessageSender
        └── HTTP client / credentials provider
              ├── approved endpoint host + realm/scope
              ├── HTTP Basic username / secret from secret manager
              ├── TLS trust / optional client certificate
              ├── redirect and proxy policy
              └── connect/read/pool timeouts
```

**Do not share an unscoped credentials provider** across different partners. When a single template can switch URIs per call, ensure credentials are never sent automatically to an overridden host outside the allowlist. When partners use **different mTLS/Basic/WS-Security settings**, a safer choice is usually **one HTTP client/template per security profile**.

### Is Preemptive Basic Necessary?

Some partners only accept Basic sent immediately on the first request; other clients wait for `401 WWW-Authenticate` and resend. For SOAP POST calls with business side effects, how an HTTP client **replays after a challenge** must be clearly understood:

- How far the server processes a request before returning 401 depends on the system; a proper authentication filter rejects before business logic.
- Do not enable blanket HTTP POST retries, because a response timeout after server commit differs from a 401 challenge.
- Disallow redirects from forwarding Basic credentials to another hostname or plaintext HTTP scheme.
- Use integration tests to verify the actual number of POSTs, the Authorization header, and business side effects.

## 7. Client-Side TLS: Authenticating the **Server** Comes First

When a client connects to `https://orders.partner.example/ws`, it must authenticate the TLS server:

1. DNS/endpoint URI points to an allowed host.
2. The server certificate chain is validated against authorized **trust anchors**.
3. **Hostname verification** compares the URI host against the certificate's Subject Alternative Name.
4. TLS protocol/ciphers conform to policy.
5. Revocation/certificate pinning, if mandated by the organization, aligns with rotation procedures.
6. Disallow redirects to plaintext HTTP or non-allowlisted hosts that would still carry Basic/UsernameToken.

An `SSLHandshakeException` occurs **before the SOAP message reaches the server**, so there is usually **no SOAP Fault**. Never work around it by disabling hostname verification or using "trust all"—doing so allows credentials and SOAP Bodies to be sent to an imposter server.

### Truststore Is Not the Client Identity Keystore

| Component | Typical Role |
| --- | --- |
| **Truststore** | Holds trust anchors/certificates used to verify the peer (server certificate and chain per policy) |
| **Client identity keystore** | Holds the private key and certificate chain presented by the client when the server requires **mTLS** |
| **Hostname verifier** | Verifies that the server certificate matches the URI hostname |
| **TLS server key material** | Held by the server/gateway to prove the endpoint's identity |
| **WS-Security signing/encryption key** | Used at the SOAP message layer; may differ from TLS keys |

Putting the client's private key into a **truststore** does not configure mTLS; likewise, having only a server certificate truststore **does not** cause the client to present a certificate. You must configure both `KeyManager` and `TrustManager` properly in the HTTP client's SSL context.

## 8. mTLS: Client Presents a Certificate, Server Authenticates the TLS Peer

**mTLS (mutual TLS)** extends standard HTTPS: the server also requests and verifies a client certificate during the handshake. Success proves that the client TLS peer possesses the private key corresponding to a policy-accepted certificate.

```mermaid
sequenceDiagram
    participant C as Spring-WS client/HTTP sender
    participant S as Partner TLS server
    C->>S: ClientHello
    S-->>C: ServerHello, server certificate, CertificateRequest
    Note over C: Verify server cert/hostname
    C->>S: Client certificate + proof of private key
    Note over S: Verify trust, key usage, client identity
    S-->>C: TLS handshake succeeds
    C->>S: HTTP POST + SOAP Envelope (protected TLS records)
    S-->>C: HTTP/SOAP response
```

The diagram is a **conceptual model**, not a literal wire transcript for every TLS 1.2/1.3 variant.

Operational conditions:

- The server/gateway must **actively require and validate client certificates**, not merely log a certificate if offered.
- Trust policy must bind certificates to **specific partners/service accounts**, rather than accepting any certificate issued by an overly broad CA without mapping.
- Certificates must carry proper key usage/EKU and remain valid; rotation needs an overlap window per policy.
- Private keys stay solely in authorized clients/secret stores/HSMs; never in source repositories or inside SOAP Headers.
- If TLS terminates at the gateway, the SOAP backend **does not automatically see the TLS client certificate** and needs trusted identity propagation.

**mTLS differs from WS-Security X.509 signatures**: mTLS authenticates the **connection** peer, whereas SOAP XML Signature can verify the signer of **referenced SOAP parts** across multiple hops when trust/policy is enforced. Neither automatically replaces the other.

## 9. Standard Java Example: Building an SSLContext From Key/Trust Material

To understand the underlying primitives, examine **standard Java code** constructing an `SSLContext`. The HTTP sender/framework connector must be configured to **use this SSLContext**; merely creating a bean without wiring it into the HTTP client does not alter TLS.

```java
import java.io.InputStream;
import java.security.KeyStore;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class SoapClientTls {
    private SoapClientTls() {}

    public static SSLContext createContext(
            InputStream trustStoreStream,
            char[] trustStorePassword,
            InputStream clientKeyStoreStream,
            char[] clientKeyStorePassword) throws Exception {

        KeyStore trust = KeyStore.getInstance("PKCS12");
        trust.load(trustStoreStream, trustStorePassword);

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);

        KeyStore identity = KeyStore.getInstance("PKCS12");
        identity.load(clientKeyStoreStream, clientKeyStorePassword);

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(identity, clientKeyStorePassword);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(kmf.getKeyManagers(), tmf.getTrustManagers(), null);
        return context;
    }
}
```

This **example includes both stores for mTLS**, not a full `WebServiceTemplate` configuration. If the server only requires standard HTTPS, the client does not necessarily need an identity keystore; the SSL context can be initialized with trust managers alone.

**Mandatory practices when applying this:**

1. Input streams and `char[]` values must come from a managed secret provider and be closed/cleared per lifecycle; **never hard-code passwords/private keys**.
2. The HTTP client must be wired with **both this context and a safe hostname verifier**. An `SSLContext` alone does not guarantee hostname checks if the caller disables host verification.
3. When multiple partners require separate trust/identities, use **per-partner HTTP clients/senders**, avoiding mutating global `javax.net.ssl.*` system properties on a shared JVM whenever possible.
4. Selecting a specific certificate alias and verifying client key usage may be necessary when a keystore holds multiple identities.
5. Test against a controlled TLS server: valid cert, wrong host, expired, untrusted, mTLS missing identity, and rotation.

**Never use a "trust-all" `TrustManager`** in real implementations to "fix" sandbox/staging errors.

## 10. UsernameToken Lives in the SOAP Header, Not HTTP Basic

**WS-Security UsernameToken** carries credentials inside `wsse:Security` of a SOAP message. A SOAP 1.1 request can contain:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ord="https://example.com/orders/v1">
  <soap:Header>
    <wsse:Security>
      <wsse:UsernameToken wsu:Id="ut-001">
        <wsse:Username>partner-a</wsse:Username>
        <wsse:Password
          Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText"
        >example-secret-not-real</wsse:Password>
      </wsse:UsernameToken>
    </wsse:Security>
  </soap:Header>
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>42</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

This is an **illustrative XML structure**. The secret is a dummy string—**never use this message against real systems**. PasswordText carries a plaintext password at the SOAP token level; with HTTPS alone, any proxy/endpoint terminating TLS can read the token. Therefore:

- Never log `wsse:Security` or entire SOAP Envelopes.
- Always use HTTPS with server validation; when traversing gateways/brokers, clarify who is authorized to read the token.
- If policy requires proving integrity of the Body and Headers, **UsernameToken alone does not replace XML Signature**.
- If the token establishes a principal, a **WS-Security processor must verify it** before business execution.
- Never accept `<wsse:Username>admin</wsse:Username>` as a principal simply because the XML parser read that name.

### Can You Try the Same Username/Password in HTTP Basic?

Organizations may use **two distinct accounts or the same principal per policy**, but technically **they are two separate mechanisms**. An HTTP sender transmitting valid Basic does not create a UsernameToken. A SOAP client adding a valid UsernameToken does not create HTTP Authorization.

Reusing the same secret across both layers can widen the blast radius if one leaks; evaluate credential separation, rotation, and scope. An endpoint requiring UsernameToken **must not accidentally accept a Basic-only request** unless explicitly designed into policy.

## 11. UsernameToken PasswordText and PasswordDigest

The WS-Security UsernameToken Profile defines common password representations:

| Type | What Is Typically Sent | Notes |
| --- | --- | --- |
| **PasswordText** | Plaintext password value inside the token | Unsafe if the message is unprotected; suitable when policy/transport protects the channel and the verifier controls secrets |
| **PasswordDigest** | Digest computed from **nonce + created + secret** per profile | No plaintext secret in the token, yet **does not replace TLS/signatures or protect weak passwords from brute force** |

Formula representation of the standard UsernameToken PasswordDigest:

```text
Password_Digest =
    Base64( SHA-1( NonceBytes || UTF8(Created) || UTF8(Password) ) )
```

`NonceBytes` are the **bytes after Base64-decoding the nonce**, not the Base64 text string. `Created` must be interpreted in the exact representation both parties use under the profile; changing formatting/whitespace yields a different digest.

Example token fragment with **illustrative values unusable for authentication**:

```xml
<wsse:UsernameToken
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
  <wsse:Username>partner-a</wsse:Username>
  <wsse:Password
      Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest"
  >DIGEST_PLACEHOLDER</wsse:Password>
  <wsse:Nonce EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary"
  >NONCE_PLACEHOLDER</wsse:Nonce>
  <wsu:Created>2026-01-01T10:00:00Z</wsu:Created>
</wsse:UsernameToken>
```

The date and digest in the example are invalid for a current message. In real implementations, let WSS4J generate the digest/nonce/timestamp and verify them per policy; **do not hand-roll this for production** when a supported library already implements it.

### Is PasswordDigest Absolutely Secure?

**No.** UsernameToken digest in this profile uses SHA-1 as part of a legacy wire format, **not a slow password-storage hash**. With weak passwords, an attacker capturing a token may attempt offline guessing depending on the threat model. Therefore you still need:

- High-entropy random credentials and proper secret management.
- HTTPS with trust/hostname validation.
- Nonce, Created, timestamp skew, replay protection, and rate limiting.
- Profile-compliant authentication/WS-Security policies; add XML Signature when message integrity is required.
- Never assume "PasswordDigest = encrypted password" or "PasswordDigest = non-repudiation".

**Key operational detail:** A digest verifier needs access to the underlying secret (or a profile-supported verification mechanism). You cannot assume a one-way **BCrypt hash alone** can recompute a standard UsernameToken PasswordDigest. This is why architectures distinguish **PasswordText + one-way password verifier** from **PasswordDigest + protected shared secret**.

## 12. Nonce, Created, and Replay Protection

A Nonce is a freshly generated value, and `Created` marks the timestamp per profile. Together they allow the recipient to detect replayed credentials/tokens when backed by a **server-side replay cache** and an appropriate time window.

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant W as WSS4J / server
    participant R as Replay cache
    C->>W: UsernameToken (Username, Nonce N1, Created T1, Digest)
    W->>R: Check (principal, nonce, created) unused?
    R-->>W: Unused; reserve per policy
    W-->>C: SOAP response
    C->>W: Replay exact token N1/T1
    W->>R: Check replay key N1/T1
    R-->>W: Already used
    W-->>C: Security fault / reject
```

This is a **conceptual model**. Exact replay cache keys, TTLs, entry counts, algorithms, and multi-node clustering details depend on implementation/configuration.

If multiple pods accept SOAP requests while each pod keeps a replay cache only in local memory, a duplicate token hitting a different pod can evade cluster-wide replay protection. Verify **state sharing or an equivalent policy** when cluster-wide guarantees are required.

### Token Replay vs. Business Retry

If a client times out after the server already created an order, resending the **identical SOAP Envelope with the old Nonce/Created** may be rejected by the security processor as a replay. A valid retry generates a **new SOAP message** with a fresh token/nonce/timestamp while preserving the original **business idempotency key** so two orders are not created.

**UsernameToken replay protection does not stop two valid requests with different nonces from repeating the same business intent.** Operations like CreateOrder/ChargePayment require business-layer idempotency/reconciliation.

## 13. Inbound Spring-WS: `Wss4jSecurityInterceptor` Verifies UsernameToken

Spring-WS integrates WSS4J to process WS-Security SOAP Headers. Example for branches using package `org.springframework.ws.soap.security.wss4j2`:

```java
import javax.security.auth.callback.CallbackHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class UsernameTokenSecurityConfiguration {

    @Bean
    public Wss4jSecurityInterceptor usernameTokenInterceptor(
            CallbackHandler tokenPasswordCallbackHandler) {

        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();

        interceptor.setValidationActions("UsernameToken Timestamp");
        interceptor.setValidationCallbackHandler(
                tokenPasswordCallbackHandler);

        return interceptor;
    }
}
```

**Meaning:**

- `setValidationActions("UsernameToken Timestamp")` instructs the WSS4J processor to execute the corresponding actions per configuration/profile.
- `setValidationCallbackHandler(...)` supplies the secret-lookup or callback logic used by WSS4J according to token type/version.
- `CallbackHandler` requires a **secure implementation** following WSS4J callback semantics; not just any handler returning a string is a proper validator.
- **Not yet guaranteed** to be registered on the endpoint chain. You still need `WsConfigurer#addInterceptors` or equivalent.
- Production configuration also needs control over UsernameToken password type, replay cache, timestamp TTL/clock skew, credential storage, whether UsernameToken alone suffices or signature/encryption is required, and Fault mapping.
- If your project uses another package, Spring-WS version, or WSS4J generation, check the actual API. This snippet does not replace integration tests with real generated SOAP messages.

### Warning About `setValidationActions`

A policy merely listing actions **does not automatically guarantee**:

1. UsernameToken has been mapped into **Spring SecurityContext**.
2. The credential belongs to an authorized partner/tenant.
3. The SOAP Body or `wsa:Action` was signed.
4. The partner's certificates/keys are trusted per policy.
5. Messages cannot be replayed across the cluster.
6. Every endpoint/servlet routes through the security interceptor.

Likewise, the security interceptor cannot protect an **XML parser that already ran before it** from XXE. Parser/transport limits must be configured independently.

## 14. UsernameToken Callback: Looking Up the Password for WSS4J Verification

A WSS4J callback handler can retrieve a shared secret from a **managed secret store** and return it to WSS4J so the library verifies the token per its type. Below is a **conceptual pattern for UsernameToken password callbacks**; verify exact `WSPasswordCallback.Usage` values in your WSS4J version and enforce policies that avoid disclosing username existence.

```java
import java.io.IOException;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;
import org.apache.wss4j.common.ext.WSPasswordCallback;

public final class PartnerTokenPasswordCallback
        implements CallbackHandler {

    private final PartnerSecretStore secrets;

    public PartnerTokenPasswordCallback(
            PartnerSecretStore secrets) {
        this.secrets = secrets;
    }

    @Override
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {

        for (Callback callback : callbacks) {
            if (!(callback instanceof WSPasswordCallback password)) {
                throw new UnsupportedCallbackException(callback);
            }

            // getIdentifier() is the username supplied in the callback
            // by WSS4J. Return the secret only for WSS4J to verify
            // PasswordText/PasswordDigest per policy.
            String secret = secrets.findSharedSecret(
                    password.getIdentifier());

            if (secret == null) {
                throw new IOException(
                        "UsernameToken verification unavailable");
            }
            password.setPassword(secret);
        }
    }
}
```

`PartnerSecretStore` is an **application-defined interface** retrieving shared secrets from a secret manager/vault or equivalent secure mechanism. The example **never lets the client pick the secret store**, never treats raw Username as tenant authorization, and never logs secrets.

**Critical limitations of this example:**

- WSS4J defines multiple `WSPasswordCallback` usages for **signing, decryption, UsernameToken, secret lookup, etc.**. A production handler must classify/handle callback types strictly and **never expose private-key passwords/secrets out of scope**. This example is intended solely for an interceptor bean **handling only UsernameToken**.
- With **PasswordText** and a user store holding only BCrypt/Argon2 hashes, a dedicated verification architecture is preferable to returning plaintext secrets. Do not treat the handler above as a general-purpose password authentication solution.
- With **PasswordDigest**, WSS4J generally needs the corresponding secret to compute/verify the digest; use a vault, strict access controls, and rotation.
- Once the callback verifies username/password, **authorization comes next**. A self-declared username grants no permission until verification succeeds.
- When bridging a WSS4J/custom validator's verified identity into Spring Security, base the mapping on the **verified result**, never on the raw `wsse:Username` prior to verification.

## 15. Registering the Security Interceptor on the Right Endpoint Mappings

A WSS4J bean in the Spring context **does not automatically protect every SOAP endpoint**. With Spring-WS annotation configuration using `@EnableWs` and `WsConfigurer`:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class OrdersWsConfiguration implements WsConfigurer {
    private final Wss4jSecurityInterceptor usernameTokenSecurity;

    public OrdersWsConfiguration(
            Wss4jSecurityInterceptor usernameTokenSecurity) {
        this.usernameTokenSecurity = usernameTokenSecurity;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(usernameTokenSecurity);
    }
}
```

Ensure that **every actual routing path** traverses this interceptor chain:

- `@PayloadRoot` routes.
- `@SoapAction` routes.
- WS-Addressing `@Action` routes, if present.
- Custom `EndpointMapping`, fallback/legacy endpoints.
- Other SOAP servlets or transport adapters if the system exposes multiple entrypoints.

**Never allow a sensitive operation to enter the same application service through a route lacking UsernameToken validation or equivalent HTTP/mTLS policy.** When supporting multiple security policies, profile selection must depend on **server-controlled routes/operations**, never on a client-supplied header like `SecurityLevel=NONE`.

## 16. Outbound Spring-WS: Generating UsernameToken on the SOAP Client

On the client side, you can attach `Wss4jSecurityInterceptor` to add a UsernameToken via configured securement actions:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Bean
public Wss4jSecurityInterceptor partnerUsernameTokenSender(
        PartnerCredentialSettings credential) {

    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();

    interceptor.setSecurementActions("UsernameToken Timestamp");
    interceptor.setSecurementUsername(credential.username());
    interceptor.setSecurementPassword(credential.password());

    return interceptor;
}
```

`PartnerCredentialSettings` is an **application-defined configuration type**; the password comes from an appropriate secret manager, never hard-coded or logged. This snippet leaves the password type unset because choosing **PasswordText vs. PasswordDigest** must match the WSDL/WS-Policy/partner docs and your WSS4J/Spring-WS API version. If the policy mandates Digest, configure the appropriate password type for your version and test the real generated token; do not post-process XML strings after signing.

Wire it into `WebServiceTemplate`:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;

@Bean
public WebServiceTemplate partnerSoapTemplate(
        Jaxb2Marshaller partnerMarshaller,
        Wss4jSecurityInterceptor partnerUsernameTokenSender) {

    WebServiceTemplate template = new WebServiceTemplate();
    template.setDefaultUri("https://orders.partner.example/ws");
    template.setMarshaller(partnerMarshaller);
    template.setUnmarshaller(partnerMarshaller);
    template.setInterceptors(new ClientInterceptor[] {
            partnerUsernameTokenSender
    });

    // TLS, HTTP sender/Basic (if needed), timeouts, action, and
    // request/response policies will be configured additionally.
    return template;
}
```

This is a **configuration fragment**: import `Jaxb2Marshaller` and `Wss4jSecurityInterceptor` from the appropriate packages, declare the marshaller bean, externalize the URI, and configure the HTTP sender/TLS per profile.

**An outbound WSS4J interceptor does not automatically send HTTP Basic or a client certificate.** Those belong to separate layers and must be configured on the HTTP sender/SSL context.

### Does UsernameToken Sign the SOAP Body?

**Not automatically.** `setSecurementActions("UsernameToken Timestamp")` performs only those actions; if the partner requires an XML Signature over the SOAP Body, you must add the **Signature action, signing key, signed parts, and trust policy** for your exact version. Never send UsernameToken and claim the Body is message-level protected.
## 17. Spring SecurityContext: UsernameToken Is Not Automatically the HTTP Basic Principal

A dangerous misconception is assuming that once **WSS4J has verified UsernameToken**, `SecurityContextHolder.getContext().getAuthentication()` always holds that principal. That **depends on integration configuration**.

With **HTTP Basic in a servlet filter**, Spring Security typically populates `Authentication` after the `AuthenticationManager`/provider authenticates. That Authentication is stored in the request's security context, where authorization filters and method security can read it.

With **UsernameToken in a SOAP interceptor**, the security processor may verify the token and identify the username, yet **not automatically place** a matching `Authentication` in Spring `SecurityContext`. An application using `@PreAuthorize` can suffer two kinds of bugs:

- Valid UsernameToken, but method security sees no principal → denied.
- Custom code reads raw `wsse:Username` and builds a fake Authentication **without tying it to verified token results** → identity spoofing.

### Safe Mapping Rules

A bridge should follow a flow equivalent to:

```text
WSS4J validates UsernameToken and policy
  -> trusted validation result identifies partner/user
  -> server-side account mapping and account-state checks
  -> AuthenticationManager / verified Authentication
  -> Spring SecurityContext for THIS request
  -> operation/resource authorization
  -> finally: cleanup/restore context by correct lifecycle
```

**Never** build a bridge like:

```java
// ANTI-PATTERN — DO NOT DO THIS:
String name = readUnverifiedSoapHeader("Username");
SecurityContextHolder.getContext().setAuthentication(
        authenticatedAs(name));
```

A Header claiming `admin` is merely a client-supplied string. Creating an `Authentication` from it without verifying password/digest/signature per policy is a critical vulnerability.

### The Bridge Must Manage Request Lifecycle

In synchronous servlets, Spring `SecurityContext` is typically thread/request-bound. However, SOAP interceptors, custom senders, task executors, async callbacks, and reactive stacks have different lifecycles. If custom code sets `SecurityContextHolder`, it must:

1. Set the context **only after** WSS4J validation and required policies succeed.
2. Never overwrite an existing Basic/mTLS identity with a lower-trust token unless policy explicitly permits it.
3. Prevent leaking `Authentication` to subsequent requests via thread reuse.
4. Clean up/restore the context in `finally` or framework-managed lifecycles, even when a SOAP Fault is raised.
5. When both mechanisms coexist, verify whether the Basic and UsernameToken principals represent the same partner or an authorized delegation contract.

**Never implement a "blindly trust message username" bridge** just to silence `@PreAuthorize` failures. The gap between HTTP and SOAP authentication is a **trust boundary**, not a missing `setContext` one-liner.

## 18. Combining HTTP Basic and UsernameToken: Two Proofs or Two Identities?

A partner may require **both HTTP Basic and UsernameToken**:

```text
HTTP Authorization:
    Basic account = client-service-A

WS-Security UsernameToken:
    Username = operator-42

Request Body:
    GetOrderRequest(orderId = 739)
```

Determine how to interpret them according to the **security contract**:

| Policy | Principle |
| --- | --- |
| Both authenticate the **same service account** | Enforce consistent principal/partner mapping |
| Basic authenticates the **calling system**, UsernameToken authenticates the **acting user** | Requires delegation/impersonation policy and proof of authority |
| Gateway Basic grants network access; UsernameToken authenticates the SOAP actor | Clear gateway→service trust boundary; never skip backend authorization |
| Accept **either one** | Only when explicitly published in policy; never implicitly "OR" them when an operation requires both |
| Basic protects route A, UsernameToken protects route B | Isolate routes/operations and test that no weak entrypoint reaches the same business effect |

**Never pick the "strongest" or let "last authentication wins" choose the principal.** If the two credentials point to incompatible subjects, reject the request or follow a designed delegation flow—never merge them into an over-privileged union identity.

### Pre-Authentication and mTLS at the Gateway

If a gateway verifies an mTLS client certificate and forwards `X-Verified-Partner=partner-A` to the Spring-WS backend, the backend may trust that header only if:

- The gateway controls the path and **strips forged headers from public clients**.
- The backend accepts traffic exclusively from the authenticated gateway, e.g., via internal mTLS.
- Assertions are protected if traversing multiple hops.
- Partner identity mapping and authorization execute **server-side**.
- Direct requests bypassing the gateway are blocked by network policy/authentication.

Simply naming a header `Verified` does not make it trustworthy.

## 19. Method Security and Authorization in Spring-WS

After authentication, **authorization** must decide whether the caller may invoke a **specific operation and resource**. Spring Security offers method security, but it only works when the application enables it and calls pass through the proper proxy/aspect.

Architectural example:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("@orderAccess.canRead(authentication, #orderId)")
    public OrderView findOrder(long orderId) {
        return repository.findVisibleToAuthorizedCaller(orderId);
    }
}
```

Configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

`OrderRepository`, `OrderView`, and the `orderAccess` bean are **application components**. They must enforce tenant, principal, ownership, and query-scope checks properly.

**Limitations:**

- `@PreAuthorize` **does not authenticate UsernameToken itself**. It reads the current `Authentication`.
- Self-invocation within the same bean can **bypass the method-security proxy**, depending on AOP mode.
- An authorization check separated from the DB query risks **TOCTOU** if permissions/ownership change; scope the query itself.
- Never treat `orderId`/`tenantId` inside the JAXB request as proof of ownership.
- An application service called from REST/JMS/SOAP still needs permission checks across **every entrypoint**.

### The Endpoint Only Passes Validated Data to the Service

```java
import java.math.BigInteger;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS =
            "https://example.com/orders/v1";

    private final OrderQueryService queries;

    public OrdersEndpoint(OrderQueryService queries) {
        this.queries = queries;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        BigInteger id = request.getOrderId();
        long orderId = id.longValueExact();
        OrderView order = queries.findOrder(orderId);

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(BigInteger.valueOf(order.id()));
        response.setStatus(order.status());
        return response;
    }
}
```

This assumes XJC maps `xs:positiveInteger` to `BigInteger` and DTOs conform to XSD. The endpoint performs a range-checked conversion and never sets `Authentication` from raw UsernameToken; method security expects a **verified principal**. Production code also needs XSD validation, missing/nil handling, fault mapping, and response validation.

## 20. XSD/WSDL and Security Policy: Contract-First Does Not Mean Auto-Auth

A contract-first SOAP service may define:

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

WSDL 1.1 `soap:address` specifies the SOAP POST URL; `soap:operation/@soapAction` may declare the SOAP 1.1 action. **WSDL does not automatically enable HTTP Basic**, TLS client certificates, or UsernameToken validation.

When **WS-SecurityPolicy/WS-Policy** is used, the contract can describe tokens, algorithm suites, signed parts, and transport bindings. Even so:

- Policy XML **is not enough**: Spring Security/WSS4J/HTTP senders must **enforce it at runtime**.
- SOAP stacks generated from WSDL can interpret assertions differently; test interoperability.
- HTTP Basic/mTLS may still be specified outside the WSDL in gateway configs/partner docs.
- XSD checks only structure: a schema-valid `orderId=42` **does not prove read permission**.
- UsernameToken does not automatically sign the Body; a separate Signature action/signed-parts policy is required if mandated.

### SOAPAction Is Not Proof of Authorization

```http
SOAPAction: "urn:example:orders:v1:CancelOrder"
```

This value does not prove the caller presented valid Basic/mTLS/UsernameToken credentials or is permitted to cancel the order. `@SoapAction`, `@PayloadRoot`, and `@Action` merely aid routing. Every route must enforce security/authorization **before business side effects**.

## 21. Interceptor Scope and Bypass Paths From Legacy/Custom Mappings

A common pitfall:

1. Spring Security Basic protects `/services/**`.
2. Spring-WS `Wss4jSecurityInterceptor` is registered for the `/services/**` dispatcher.
3. An old `/legacy/ws/*` servlet still exposes the same operation.
4. The legacy endpoint invokes the same service **without Basic, UsernameToken, or equivalent authorization**.

| Route / Entrypoint | HTTP/TLS Auth | WS-Security | Business Authorization |
| --- | --- | --- | --- |
| `/services/orders` POST | Basic per policy; TLS trust | UsernameToken if operation requires | Per order/tenant |
| `/services/orders` with SOAPAction alias | **Same policy** | **Same policy** | **Same policy** |
| WS-Addressing Action route | Per contract | Per contract | Per actual operation |
| `/legacy/ws/orders` | Must not be left open for the same business operation | Must not bypass WS-Security requirements | Mandatory |
| JMS/REST adapter calling application service | Equivalent identity mechanism | WSS N/A if not SOAP | Equivalent authorization |

**The `@Endpoint` annotation is not a security mechanism.** `EndpointInterceptor` may run only after mapping; `SecurityFilterChain` may fail to match a servlet path. Test every layer with the ultimate question: **can a policy-violating request cause a business effect?**

## 22. SOAP Fault, HTTP Error, and TLS Error Must Be Classified Separately

| Scenario | Detecting Layer | Typical Client-Visible Outcome |
| --- | --- | --- |
| Untrusted server certificate | TLS client handshake | `SSLHandshakeException`/transport exception, **no SOAP Fault** |
| Client missing mTLS certificate | TLS server/gateway | TLS alert/connection error or gateway policy error |
| Missing HTTP Basic credentials | Security filter/gateway | **HTTP 401** with `WWW-Authenticate`, not necessarily SOAP |
| Valid HTTP Basic, insufficient URL permissions | HTTP authorization | **HTTP 403** or appropriate rejection |
| Malformed XML/blocked DTD | SOAP parser | Parser/protocol rejection; may not produce a Fault |
| Missing/invalid UsernameToken | WSS4J/WS-Security interceptor | Security SOAP Fault if dispatcher can construct one |
| Invalid UsernameToken digest/nonce/timestamp | WS-Security | Security Fault; endpoint does not execute |
| Valid UsernameToken but empty context principal | Integration/method security | Authentication/access-denied failure if enforced |
| Valid principal, unauthorized to read order | Business authorization | Access-denied Fault per contract |
| Invalid XSD request | Payload validation | `Client/Sender` or corresponding fault policy |
| Invalid XSD response | JAXB/response validation | Server fault or transport error depending on stage |
| Server commits, then client times out | Transport/response path | Client may **receive neither success nor Fault** |

**Do not catch every `WebServiceClientException` and relabel it as "UsernameToken invalid".** An HTTP 401 from the gateway can happen before the SOAP parser runs; a SOAP security Fault arrives only after a SOAP message is parsed.

SOAP 1.1 uses fault codes `Client/Server`; SOAP 1.2 uses `Sender/Receiver`. WS-Security profiles may define `FailedAuthentication` or `InvalidSecurity`. Never leak stack traces, key aliases, token contents, or account-existence details inside `faultstring`/`Reason`.
## 23. Choosing Mechanisms by Deployment Scenario

| Scenario | Suitable Configuration | Special Checks |
| --- | --- | --- |
| Partner only supports Basic over HTTPS | TLS server verification + HTTP Basic on sender/filter | Avoid accidentally requiring UsernameToken |
| Partner mandates UsernameToken | HTTPS + WSS4J validation/securement | PasswordText/Digest, nonce/Created/replay |
| Partner requires **both Basic and UsernameToken** | Two independent mechanisms; validate both | Identity binding/delegation and credential scope |
| Partner requires mTLS + UsernameToken | TLS client identity + message token | Does certificate principal match SOAP identity? |
| Gateway verifies mTLS; backend needs principal | Trusted identity propagation + authorization | Prevent header spoofing / gateway bypass |
| Multi-hop / store-and-forward SOAP | Hop-by-hop TLS + message signature/encryption if needed | UsernameToken alone does not protect Body end-to-end |
| Multiple partners with distinct credentials | Per-profile template/HTTP client | Never leak Basic/private key/token when switching URIs |
| Browser and SOAP share the same host | Separate security chains and CSRF policies | Browser auto-sent Basic credentials, sessions/cookies |
| Order-creating operation with retries | Security layers + business idempotency | Do not confuse nonce replay protection with duplicate-order prevention |

### When Should Shared Passwords Be Avoided?

Newer architectures prefer OAuth2 access tokens, client certificates, or XML Signatures over shared passwords. The choice depends on **contracts and client capabilities**—never unilaterally swap an agreed UsernameToken for OAuth2. For greenfield designs, weigh shared-secret management, rotation, replay, auditing, and SOAP client interoperability.

## 24. Testing Client and Server Across Each Boundary

Testing should separate **SOAP-level** from **HTTP/TLS-level**. Never rely on a single mock tool to claim all three mechanisms work.

| Level | Tool / Approach | What It Proves |
| --- | --- | --- |
| Spring Security HTTP filter | `MockMvc`, `SecurityFilterChain` integration | 401 challenge, valid/invalid Basic, path/method matching |
| Spring-WS endpoint | `MockWebServiceClient` with interceptor chain | Valid/invalid UsernameToken, Faults, business skipped on rejection |
| Spring-WS client | `MockWebServiceServer` | Outbound SOAP Header/Body, SOAPAction, Fault handling |
| TLS/mTLS integration | HTTPS test server, test PKI/keystores | Server cert/hostname verification, client certificates |
| Gateway integration | Controlled reverse proxy / TLS termination | Basic/mTLS identity propagation, header stripping |
| WSS4J tests | Library-generated WS-Security test fixtures | PasswordText/Digest, nonce, Timestamp, replay, policy |
| Authorization/DB | Verified principals and multi-tenant fixtures | No unauthorized reads/writes outside scope |
| Resilience | Post-commit fault injection | Safe retries without duplicate side effects |

**`MockWebServiceClient` does not perform a TLS handshake**, and unit tests assembling UsernameToken XML via string concatenation do not prove WSS4J validates digests properly. Use library-generated tokens, test certificates, and isolated environments.

### Criteria Beyond HTTP Status Codes

In negative tests, assert that:

- The endpoint/application service **is never invoked** when Basic/UsernameToken/TLS policies fail.
- No transaction or side effect is committed before returning an error.
- Raw credentials, UsernameTokens, private keys, or sensitive data are never logged.
- Principals are mapped from **validation results**, not unverified headers.
- Legacy/custom mappings cannot downgrade security requirements.
- Clients distinguish HTTP 401 from SOAP Faults.

## 25. 48-Case Test Matrix for HTTP Basic, TLS, and UsernameToken

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| H01 | Basic missing HTTP `Authorization` | HTTP 401 challenge before endpoint |
| H02 | Basic wrong password | HTTP 401, SOAP business logic not called |
| H03 | Valid Basic over HTTPS | Spring Security authenticates via provider |
| H04 | Basic sent over disallowed plaintext HTTP | Blocked, credentials not leaked |
| H05 | Valid Base64, locked account | Authentication rejected |
| H06 | Valid Basic, missing URL permission | HTTP 403 or policy rejection |
| H07 | HTTP redirect to another host | Basic credentials not forwarded outside allowlist |
| H08 | SOAP POST to `/legacy/ws` outside security matcher | Test detects/blocks bypass path |
| H09 | Two `SecurityFilterChain` beans overlapping path/order | Intended chain selected, no bypass |
| H10 | SOAP POST with browser auto-sent Basic credentials | CSRF policy evaluated for state-changing operations |
| H11 | Gateway Basic succeeds, backend lacks identity | Trusted propagation works or backend rejects |
| H12 | Client spoofs `X-Authenticated-User` | Backend refuses to treat forged header as principal |
| T01 | HTTPS cert valid trust/hostname | TLS handshake succeeds |
| T02 | Server certificate from untrusted CA | Client rejects handshake |
| T03 | Trusted chain but SAN mismatches host | Hostname verification rejects |
| T04 | Expired server certificate | Client rejects per policy |
| T05 | TLS version/cipher below policy | Connection fails securely |
| T06 | mTLS client omits certificate | Gateway/server rejects |
| T07 | mTLS client sends another partner's cert | Identity mapping/policy rejects |
| T08 | Truststore present without client private key | Server verification is not mistaken for mTLS |
| T09 | Client certificate rotation | Overlap trust/alias works without key leakage |
| T10 | Gateway terminates TLS, disallowed HTTP to backend | Integration test flags weak boundary |
| T11 | Two partners share HTTP client credentials | Wrong Basic/client cert never sent when URI changes |
| T12 | HTTPS handshake fails | Client does not attempt to parse a SOAP Fault |
| U01 | Missing UsernameToken on mandatory operation | WS-Security rejects before business logic |
| U02 | Valid UsernameToken PasswordText | WSS4J verifies per policy |
| U03 | Invalid UsernameToken PasswordText | Security Fault; endpoint does not run |
| U04 | Valid UsernameToken PasswordDigest nonce/Created | WSS4J verifies per profile |
| U05 | PasswordDigest mismatch due to altered nonce bytes | Security rejects |
| U06 | Token missing Created when required by profile | Security rejects |
| U07 | Created outside allowed clock-skew/TTL | Security rejects |
| U08 | Replay of identical UsernameToken within cache window | Replay policy catches it |
| U09 | Retry builds new nonce/timestamp, keeps business key | Security passes if valid; business avoids duplicate |
| U10 | Token asserts `Username=admin` without proof | Does not produce authenticated admin principal |
| U11 | Callback returns secret for wrong username/usage | Does not expose out-of-scope credentials |
| U12 | PasswordDigest with BCrypt-only store | Design recognizes one-way hash cannot satisfy standard digest verifier |
| U13 | Valid token but SOAP Body fails XSD | Contract validation still rejects |
| U14 | Valid token but Body unsigned when policy mandates | Signed-parts policy rejects |
| U15 | Valid token but unauthorized tenant/order | Application authorization rejects |
| U16 | WSS4J verifies yet `SecurityContext` is empty | Bridge/method security fails closed |
| U17 | Raw UsernameToken used to populate Authentication | Security test detects/blocks |
| U18 | Basic principal differs from UsernameToken principal | Identity-binding/delegation policy enforced |
| U19 | WSS4J attached to only one EndpointMapping | Detects SOAPAction/WS-A route bypass |
| U20 | UsernameToken password appears in logs/Faults | Sensitive-data test fails/blocks |
| U21 | Multiple pods fail to share replay state per cluster policy | Cluster replay test detects gap |
| U22 | SOAP 1.1/1.2 Content-Type and Envelope variants | Correct binding/security processing |
| U23 | Callback/ReplyTo points to internal host | Egress/SSRF policy blocks |
| U24 | Java and .NET clients share same WSDL/security profile | Password type, Faults, and QName/action interoperate |

Total cases: **12 HTTP Basic + 12 TLS/mTLS + 24 UsernameToken/integration = 48**. Cases H08–H09, T07–T11, U14–U19, U21, and U24 are especially important because they test **boundaries between layers** rather than merely valid/invalid passwords.

Tests involving invalid tokens, replays, or dummy certificates must run in **isolated environments** using test credentials and non-production data. Never use production secrets or intentionally retry real payment charges to test safety.

## 26. Symptom-Based Troubleshooting

| Symptom | Suspect | Investigation Direction |
| --- | --- | --- |
| HTTP 401 with `WWW-Authenticate` | Basic/gateway auth | Header, realm, provider, filter matching |
| HTTP 403 before SOAP parser | HTTP authorization | SecurityFilterChain/roles/path |
| `SSLHandshakeException` | TLS/mTLS | Truststore, SAN hostname, key alias, chain |
| TLS works in dev, fails in staging | Trust/proxy/certificate rotation | Actual TLS termination point |
| SOAP Fault `FailedAuthentication` | WSS4J UsernameToken | Password type, secret, nonce, Created, callback |
| Valid UsernameToken yet `@PreAuthorize` sees anonymous | SecurityContext integration | Verified principal bridge/lifecycle |
| Valid UsernameToken reads another tenant | Missing authorization | Principal–tenant–resource policy/DB query |
| SOAPAction route skips UsernameToken | EndpointMapping/interceptor coverage | Audit mappings/chains/legacy routes |
| Server rejects PasswordDigest | Wrong profile/secret | Nonce bytes, Created, callback, password type |
| Resent token rejected | Replay prevention | Generate new token while keeping business key |
| HTTP client omits Basic on first call | Challenge vs. preemptive | Credentials provider/auth cache/partner expectations |
| Valid SOAP XML gets HTTP 404/405 | Wrong URI/context path | Distinguish WSDL URL from SOAP POST URL |
| mTLS client cert passes gateway, backend lacks principal | Identity propagation | Protected assertions; reject forged headers |
| SOAP response is an HTML login page | Gateway auth/redirect | Check HTTP status/Content-Type before unmarshaling |
| Client switches URI but sends old partner's token | Credential scoping | Per-partner template/HTTP client/WSS profile |
| Signed Body creates duplicate transaction | Missing idempotency | Business key, unique constraint, reconciliation |

### Investigation Sequence

1. Record the **effective HTTPS endpoint URI** (credentials redacted) and gateway/servlet path.
2. Verify server certificate/hostname and actual mTLS handshake.
3. On HTTP 401, check Basic/`SecurityFilterChain`; **do not assume the SOAP parser ran**.
4. Once past HTTP auth, inspect SOAP Envelope version/Content-Type/Body QName.
5. Verify whether `Wss4jSecurityInterceptor` applies to the selected route.
6. Check UsernameToken password type, nonce, Created, callback, and replay state.
7. Distinguish verified Username from `Authentication` inside Spring `SecurityContext`.
8. Check principal/tenant/order authorization before the application service.
9. Classify SOAP Faults separately from TLS/HTTP/JAXB/XSD errors.
10. Add a boundary-specific regression test; never just bump timeouts or enable trust-all.

## 27. Exercise: Valid Basic but Missing UsernameToken

**Context:** A partner calls `CancelOrder` over HTTPS. The gateway uses Basic to authenticate the service account. The contract mandates **UsernameToken PasswordDigest with Nonce/Created**, and the backend also verifies order cancellation permission. When a request lacks UsernameToken, the backend still processes it because the team assumed "gateway Basic already covers it."

**Task:** Identify the architectural flaw, the fix, and the test suite.

**Guided solution:**

1. HTTP Basic verifies only the **HTTP credential**; it neither generates nor validates `wsse:UsernameToken`.
2. The backend must enforce a WSS4J interceptor across **every CancelOrder route**, including PayloadRoot/SOAPAction/WS-A mappings.
3. PasswordDigest must be verified per profile; the secret callback must never blindly trust a raw Username.
4. Nonce/Created/replay policies must enforce clock skew and multi-pod coordination if clustered.
5. The gateway must secure the internal hop and propagate verified Basic identity only over a trusted channel.
6. If Basic and UsernameToken denote two distinct principals, enforce an **identity binding/delegation policy**.
7. The application must enforce `principal–operation–tenant–orderId` authorization rather than relying on a valid SOAP Header alone.
8. Execute CancelOrder only after mandatory HTTP, SOAP security, XSD, and authorization checks pass.
9. Distinguish failures: invalid Basic → 401; invalid UsernameToken → SOAP security Fault when constructible; unauthorized → access-denied.
10. Test valid Basic with missing/invalid UsernameToken, valid UsernameToken with invalid Basic, conflicting identities, wrong tenant, SOAPAction/legacy routes, and post-commit response timeouts.

**Acceptance criteria:** Requests with valid Basic but missing UsernameToken are rejected **before the order is canceled**. Requests with a valid UsernameToken lacking order permission are also rejected; legacy routes cannot bypass checks.

## 28. Checklist for HTTP Basic, Client TLS, and UsernameToken Integration

1. **Confirm exact requirements:** HTTP Basic, TLS server verification/mTLS client cert, and/or SOAP Header UsernameToken.
2. **Use HTTPS with hostname/certificate verification**, never trust-all.
3. **Separate the server-verifying truststore from the mTLS identity keystore**; select the right alias.
4. **Configure Basic on the HTTP sender/client or HTTP filter**, never inside the JAXB Body.
5. **Scope Basic credentials by host/realm/partner**, preventing redirects/downgrades from leaking secrets.
6. **Ensure `SecurityFilterChain` matches every SOAP servlet/legacy entrypoint** for sensitive operations.
7. **Assess CSRF for Basic browser-facing endpoints**, never disabling it globally just because it is SOAP.
8. **If Basic/mTLS terminates at a gateway, secure identity propagation** and strip forged headers.
9. **Configure WSS4J validation/securement actions** and register the interceptor chain properly.
10. **Align on PasswordText/PasswordDigest profile**, secret provisioning, and rotation.
11. **Do not treat PasswordDigest as TLS or a password-storage hash**.
12. **Enforce nonce/Created, clock skew, and replay cache** per profile; verify multi-node clustering.
13. **Never build a principal from raw UsernameToken prior to verification**; bridge verified results into Spring Security.
14. **Never overwrite a Basic principal with another SOAP username** without an identity binding/delegation policy.
15. **Enable method/resource authorization** and verify tenant/order ownership.
16. **Keep XSD/WSDL/SOAPAction/WS-Policy synchronized**, testing SOAP 1.1/1.2.
17. **Do not confuse UsernameToken with XML Signature**; signed/encrypted parts need explicit policies.
18. **Harden the XML parser before the interceptor**, blocking XXE/DTD and capping payload/attachments.
19. **Separate SOAP Faults, HTTP 401s, and TLS errors**, avoiding lumping everything under "auth failed".
20. **Never log Basic headers, UsernameToken secrets, private keys, or sensitive raw SOAP Bodies**.
21. **Isolate client templates per partner/security profile** when trust/certs/secrets differ.
22. **Design timeouts/retries/idempotency separately**, never using a replay cache in place of duplicate-charge prevention.
23. **Test real TLS/mTLS**, not only `MockWebServiceClient`/`MockWebServiceServer`.
24. **Test all routes and negative cases**, asserting business logic does not run when policy fails.
25. **Maintain certificate/secret rotation, revocation, and audit processes**, preserving partner interoperability.

**Conclusion:** **HTTP Basic** authenticates HTTP credentials at filters/gateways; **client-side TLS** protects the transport connection, verifies the server certificate, and optionally presents a client certificate for mTLS; **WS-Security UsernameToken** is processed inside the SOAP Header per WSS4J policy. These three mechanisms can complement each other, yet **none automatically converts into another**. Spring `SecurityContext` and method authorization must receive only **truly verified identities**, and application services still enforce tenant/resource authorization. For contract-first Spring-WS, stable integration requires aligning **HTTP/TLS security, SOAP message policy, XSD/WSDL, credential lifecycles, fault classification, and per-boundary testing**.
