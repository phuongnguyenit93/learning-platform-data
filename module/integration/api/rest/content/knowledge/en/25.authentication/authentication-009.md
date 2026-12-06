# mTLS and Service-to-Service Identity in REST APIs

## 1. When Two Services Call Each Other, What Is Standard HTTPS Missing?

An `Orders Service` calls `Payments Service` to request reconciliation. With **standard HTTPS**, the client checks the server certificate to ensure it is talking to a trusted endpoint; the server does not necessarily know **which service** is calling. If an internal application obtains an internal URL, simply "being inside the same VPC/Kubernetes cluster" must not automatically grant permission to call sensitive APIs.

**Mutual TLS (mTLS)** adds two-way authentication: **the server presents a certificate for the client to verify; the client also presents a certificate for the server to verify**. After a successful handshake, both sides establish an encrypted channel and the server holds cryptographic proof that the peer possesses the private key matching a trusted client certificate.

```mermaid
sequenceDiagram
    participant O as Orders Service (TLS client)
    participant P as Payments Service (TLS server)
    O->>P: ClientHello, TLS parameters
    P-->>O: Server certificate + client certificate request
    Note over O: Verify CA, SAN/hostname, validity, policy
    O->>P: Client certificate + proof of private-key possession
    Note over P: Verify chain, validity, purpose, trust policy
    P-->>O: TLS handshake completes (if valid)
    O->>P: POST /api/internal/reconciliations over TLS
    Note over P: Map SAN -> service identity, then authorize operation
    P-->>O: HTTP 202 or 403 per policy
```

This diagram illustrates the **meaning** of the handshake (exact message flows differ between TLS 1.2 and TLS 1.3) and does not depict every `CertificateVerify`/`Finished` message.

This lesson belongs to the **Authentication** chapter of module **INTEGRATION_API_REST**: learning REST design by resource/URI, HTTP methods and statuses, data contracts, pagination, caching, idempotency, OpenAPI, authentication/authorization, error handling, and testing with Java/Spring. The focus here is **verifying workload identity in service-to-service calls**, not end-user sign-in.

**Objectives:** explain mTLS, PKI, and identity; identify trust boundaries with ingress/meshes; configure Java/Spring and clients safely; combine mTLS with authorization/tokens; design rotation, observability, and negative tests; and avoid mistaking handshake failures for HTTP `401`.

### 1.1. HTTPS, mTLS, OAuth Tokens, and API Keys Do Not Fully Replace Each Other

| Mechanism | Primary Question | Limitation |
| --- | --- | --- |
| HTTPS/TLS server authentication | Am I talking to the **right server** over an encrypted channel? | Server does not necessarily authenticate the client via certificate |
| mTLS client authentication | Does the peer hold a **valid client certificate** and matching private key? | A valid certificate does not guarantee **permission** to call this operation |
| OAuth 2.0 access token | Which **scopes/audience** were granted to the subject/client for this API? | Stolen bearer tokens can be replayed unless constrained |
| API key | Does the caller hold an issued system credential? | Does not prove private-key possession like mTLS |
| Business authorization | Does the service/user have permission on this **specific tenant/order/payment**? | Requires authoritative business data, not just TLS |

A REST API may require **mTLS AND OAuth scope** for a high-risk internal endpoint. mTLS does not force an API to change `POST` to `GET`, does not decide between `201` and `202`, and does not generate idempotency keys.

## 2. X.509, Certificates, and Service Identity

### 2.1. Components Inside a Certificate

A workload's X.509 certificate typically includes:

- **Subject/Public key**: public key and certificate metadata; the private key stays on the workload or in a protected keystore and is **never sent** during the handshake.
- **Issuer/chain**: issuing CA and intermediate chain; the verifier builds a trust path to a configured trust anchor.
- **Validity**: `notBefore`, `notAfter`; expired or not-yet-valid certificates must be rejected.
- **Subject Alternative Name (SAN)**: DNS name or URI name representing identity, e.g., `spiffe://prod.example/ns/orders/sa/worker`.
- **Extended Key Usage (EKU)**: key purpose, such as `clientAuth` and `serverAuth` when required by profile.
- **Serial / key identifiers**: used for investigation, revocation, and PKI rotation.

**A certificate issued by a trusted CA does not mean every SAN in that trust domain may call every API.** The CA attests identity under issuance policy; **service authorization** decides whether a specific endpoint accepts that identity.

### 2.2. SAN, DNS Identity, and SPIFFE ID

**DNS SAN** identity suits authenticating a server hostname, such as `payments.internal.example`. For workload identity, a **URI SAN** under the SPIFFE model decouples logical identity from ephemeral pod IPs, ports, and hostnames:

```text
spiffe://prod.example/ns/orders/sa/worker
spiffe://prod.example/ns/orders/sa/reconciler
```

These are only examples. SPIFFE/SPIRE can issue **X.509-SVIDs** and trust bundles; mTLS **does not require** SPIFFE. A `spiffe://...` string in an HTTP header is not proof of identity without cryptographic verification.

Avoid **CN-only** workload identities by default. Modern server/hostname verification relies on SANs; for machine-to-machine authorization, use **verified URI/DNS SANs with explicit mappings**. Especially avoid treating identical strings like `CN=orders` across two different CAs/trust domains as the same service.

### 2.3. Trust Domains and Least-Privilege Authorization

Example policy:

| Verified Identity | TLS Scope | REST Permission |
| --- | --- | --- |
| `spiffe://prod.example/ns/orders/sa/worker` | Valid cert chain from production trust bundle | `POST /api/internal/reservations` |
| `spiffe://prod.example/ns/orders/sa/reconciler` | Valid cert chain from production trust bundle | `POST /api/internal/reconciliations` |
| `spiffe://dev.example/ns/orders/sa/reconciler` | Dev trust domain | **No** production access |
| No client certificate | Fails mTLS requirement on listener | Handshake rejected |

Policies require **exact identities**, trust domain, method/path, and business permissions; a prefix like `spiffe://prod.example/` is far too broad. Also control which identities a workload is permitted to request certificates for.

## 3. From TLS Connection to HTTP: Which Layer Authenticates?

### 3.1. Failed Handshakes Usually Produce No HTTP Response

When the server **requires** a client certificate and the caller has no cert, an expired cert, an untrusted issuer, or invalid proof-of-possession, the TLS connection can be rejected **before** the server ever receives an HTTP request. The client sees `SSLHandshakeException`, a TLS alert, or a transport error. **Never write unit tests expecting `401 Unauthorized` for an incomplete TLS handshake.**

After a successful handshake, HTTP still needs clear distinctions:

```http
POST /api/internal/reconciliations HTTP/1.1
Host: payments.internal.example
Content-Type: application/json
Idempotency-Key: reconcile-2026-11-18
Authorization: Bearer <synthetic-access-token>

{"batchId":"batch-41"}
```

```http
HTTP/1.1 202 Accepted
Location: /api/internal/reconciliation-operations/op-41
Content-Type: application/json

{"id":"op-41","status":"PENDING"}
```

This is a **business scenario**: HTTP `202` means the reconciliation operation was **accepted** but not yet finished—not because mTLS was used. The idempotency key needs durable storage so retries do not create duplicate jobs. Client certificate identity must be verified **before accepting** the operation.

If the TLS cert is valid yet the service is **not permitted** on the resource or lacks an OAuth scope, the server may return `403 Forbidden` per policy. If a required access token is missing/invalid, it may return `401` with `WWW-Authenticate` **after** TLS. Combining mTLS and bearer tokens requires defining both layers cleanly so error codes remain unambiguous.

### 3.2. Direct Connections vs. TLS Termination

```text
Direct:
Orders Client == mTLS ==> Payments Application

Via proxy:
Orders Client == mTLS ==> Gateway/Sidecar --(internal channel)--> Payments App
```

In the second case, the gateway/sidecar **directly** verifies the certificate. The backend does not automatically see the original TLS client certificate. If the proxy forwards identity via an HTTP header, that header is **only trustworthy** when:

1. The backend accepts requests exclusively from the trusted proxy over a protected channel with proper network policy/identity.
2. The proxy **strips and overwrites** any identity headers sent by external clients.
3. The proxy extracts identity from the verified handshake, enforces route/operation allowlists, and logs the verification source.
4. No bypass path allows clients to call the backend directly and inject headers.

**Never trust** `X-Forwarded-Client-Cert`, `X-Client-Cert`, or `X-Service-Identity` merely because they exist; without proxy enforcement, they are trivial to spoof. Internet-facing ingress TLS may require partner certs, while a sidecar mesh can provide separate mTLS **between workloads**. Clearly define what each hop verifies and where authorization happens.

### 3.3. SNI, ALPN, Proxies, and HTTP/2

Clients must still verify the **TLS server's hostname/SAN**. SNI selects the server certificate, and ALPN negotiates HTTP/2 or HTTP/1.1; proxies/meshes can change the actual TLS peer, so never confuse the HTTP `Host` header with verified identity.

## 4. Designing PKI and Safe Certificate Lifecycles

### 4.1. Who Issues, Who Stores Keys, and Who Decides Trust?

An mTLS system needs at least:

1. **Identity authority** verifying workloads before issuing certs; bootstrap workflows must prevent one service from requesting another service's SAN.
2. **CA and trust bundles** clearly scoped across production/staging, tenants, and regions; avoid dumping unrelated CAs into one shared trust store.
3. **Private key storage** with least-privilege access (secret mounts/keystores/HSMs where appropriate); never commit `.p12`, `.key`, passwords, or private keys into repositories or Docker images.
4. **Issuance/rotation/revocation**: finite cert lifetimes, renewal before expiration, and overlapping trust-bundle rotation.
5. **Authorization policy** based on verified identity rather than solely on whether a cert was signed by a trusted CA.

Example setup:

```text
Payments listener:
  server identity   = payments.internal.example
  server key + cert = Payments' dedicated secret
  trusted client CA = production workload bundle
  clientAuth        = REQUIRED
  allowed caller    = spiffe://prod.example/ns/orders/sa/reconciler
  allowed action    = POST /api/internal/reconciliations
```

**A trust store is not an ACL.** If a CA issues certs to hundreds of services, checking only the CA lets all hundreds pass the handshake. Verify service identity after TLS and authorize by method/resource.

### 4.2. Zero-Downtime Rotation

- Issue new certs before old ones expire; workloads update keystores or sidecar cert sources and open new connections with the new cert.
- When **rotating CAs**, distribute a trust bundle accepting both old and new CAs during the transition window, update verifiers first, then rotate client issuers/certs, and finally remove the old CA after verification.
- Monitor `notAfter` per workload/issuer; alert early enough to avoid all replicas expiring simultaneously.
- Test **new** connections, not just requests reusing existing keep-alive handshakes; cert rotation does not automatically force open connections to re-authenticate immediately.
- Plan for **private-key compromise**: revoke where supported, narrow trust, rotate secrets, and sever sessions per policy.

CRL/OCSP and fail-open/fail-closed behavior depend on your TLS stack/PKI. Short-lived certs and frequent rotation **do not replace** a private-key compromise response plan.

### 4.3. Do Not Check Only the Certificate Chain

TLS must validate expiration, issuer, **EKU**, SAN/peer identity, and private-key possession; authorization checks workload permissions. REST code reads the **verified** result and never replaces PKIX validation with regexes on CN.

## 5. Spring Boot: Direct mTLS at the Application

This example uses **Java 17, Spring Boot 3.x / Spring Security 6, Spring MVC** with the embedded server terminating TLS directly. When an ingress or service mesh terminates TLS, the servlet certificate attribute example below **cannot be applied verbatim**; use the trusted identity propagation patterns from section 3.2.

### 5.1. Configuring HTTPS Requiring Client Certificates

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/payments-server.p12
    key-store-type: PKCS12
    key-store-password: ${MTLS_SERVER_KEYSTORE_PASSWORD}
    trust-store: file:/run/secrets/workload-client-ca.p12
    trust-store-type: PKCS12
    trust-store-password: ${MTLS_CLIENT_TRUSTSTORE_PASSWORD}
    client-auth: need
```

`client-auth: need` requires a client certificate during the handshake on **this listener**; `want` makes it optional and is insufficient when an endpoint mandates mTLS. The server certificate in the keystore must carry a valid SAN for the hostname clients connect to; the server's trust store holds the CA verifying client certs.

Do not leave another internal port/listener bypassing mTLS; isolate health endpoints with separate security boundaries rather than downgrading `client-auth`. Spring SSL bundles can replace keystore properties where supported by your version.

### 5.2. Mapping URI SAN to a Verified Service Identity

In this **direct TLS termination model**, the Servlet container exposes the handshake-verified client certificate chain in request attribute `jakarta.servlet.request.X509Certificate`. Application code only **reads** that chain; the container/TLS stack handled CA/chain/key-proof verification. Never let callers inject spoofed headers to replace this attribute.

```java
package example.payments.security;

import jakarta.servlet.http.HttpServletRequest;
import java.security.cert.CertificateParsingException;
import java.security.cert.X509Certificate;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;

final class VerifiedClientIdentity {
    private VerifiedClientIdentity() {}

    static Optional<String> uriSan(HttpServletRequest request) {
        Object raw = request.getAttribute(
            "jakarta.servlet.request.X509Certificate");
        if (!(raw instanceof X509Certificate[] chain)
                || chain.length == 0) {
            return Optional.empty();
        }
        try {
            Collection<List<?>> sans =
                chain[0].getSubjectAlternativeNames();
            if (sans == null) return Optional.empty();

            Set<String> uriNames = new HashSet<>();
            for (List<?> san : sans) {
                // X.509 GeneralName type 6 = uniformResourceIdentifier.
                if (san.size() >= 2 && Integer.valueOf(6).equals(san.get(0))
                        && san.get(1) instanceof String value) {
                    uriNames.add(value);
                }
            }
            // Fail closed when missing or multiple URI identities exist.
            return uriNames.size() == 1
                ? Optional.of(uriNames.iterator().next())
                : Optional.empty();
        } catch (CertificateParsingException malformed) {
            return Optional.empty();
        }
    }
}
```

`uriSan(...)` **does not verify** chain/expiry/EKU or private key; it is trustworthy only after mTLS enforced by the container with `client-auth: need`. Mocking the attribute or reading unprotected proxy headers cannot substitute for a real handshake.

The example rejects multiple URI SANs to avoid identity ambiguity. If using DNS SANs, validate the proper SAN type and policy—never silently fall back to CN.

### 5.3. Spring Security: mTLS Identity AND OAuth Scope

Suppose `POST /api/internal/reconciliations` requires **both** the right mTLS identity **and** a bearer access token with `SCOPE_payments:reconcile`. Spring Security validates the JWT via OAuth2 Resource Server, while TLS client authentication is performed by the embedded server.

```java
package example.payments.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class PaymentsSecurityConfiguration {

    private static final String ALLOWED_SERVICE =
        "spiffe://prod.example/ns/orders/sa/reconciler";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST,
                    "/api/internal/reconciliations")
                .access((authentication, context) -> {
                    Authentication caller = authentication.get();
                    boolean hasScope = caller != null &&
                        caller.getAuthorities().stream().anyMatch(a ->
                            "SCOPE_payments:reconcile"
                                .equals(a.getAuthority()));
                    boolean allowedIdentity = ALLOWED_SERVICE.equals(
                        VerifiedClientIdentity
                            .uriSan(context.getRequest()).orElse(null));
                    return new AuthorizationDecision(
                        hasScope && allowedIdentity);
                })
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

This is a **minimal pattern for an app exposing only the authorized endpoint above**: `anyRequest().denyAll()` blocks all remaining routes. Multi-route APIs require explicit matchers/policies rather than removing `denyAll` and accidentally leaving routes open. `SCOPE_` is Spring Security's standard JWT converter prefix, though you must confirm the issuer's claim (`scope`/`scp`) and configure a converter if needed.

For JWTs, configuring issuer/JWK validation in Spring Resource Server **is not enough** unless the API also verifies `aud` per contract: check signature, issuer, expiry, not-before, **audience**, and allowed algorithms. Spring Security determines `401`/`403` through the active authentication/authorization flow; test both. For endpoints needing no bearer token, use an **mTLS-only** policy and dedicated principal extraction; do not enable OAuth merely to make mTLS "look more secure."

**CSRF protection:** disable CSRF as shown only for **stateless** machine-to-machine endpoints using bearer headers and client certs, with no browser cookies/sessions. If the same app serves browser credentials, enforce appropriate CSRF policies. Authorization in TLS/security filters still does not replace checking **per-batch, tenant, quota, and state permissions** in the business service.

### 5.4. HTTP Status Codes After Authentication

| Condition | Typical Behavior |
| --- | --- |
| Client lacks cert or untrusted cert under `client-auth: need` | TLS handshake fails, **no HTTP status** |
| Valid cert, missing required bearer token | `401 Unauthorized` and `WWW-Authenticate: Bearer` per config |
| Valid cert, JWT wrong issuer/audience/expired | Typically `401`, access denied |
| Valid cert, disallowed URI SAN or missing scope | `403` when authenticated with insufficient permissions; test actual entry point |
| Valid mTLS + scope, unauthorized for specific batch | `403` or `404` per resource-hiding policy |
| Valid mTLS + scope + business permission, request accepted | `202`/`200`/`201` per operation semantics |

Never return raw certificate chains, private keys, tokens, stack traces, or internal issuer/trust config in HTTP error bodies. Use `application/problem+json` with stable error codes for **post-handshake errors** when appropriate, while recognizing pre-HTTP TLS errors cannot become controller Problem Details.

## 6. Java HTTP Client: Presenting a Client Certificate and Verifying the Server

An application calling Payments needs **two distinct trust stores by role**: key material holding the **caller's cert and private key** to present in the handshake, and trust material to verify the **server's** certificate. Never swap them or use a trust-all manager just to make tests pass.

Java 17 example using `java.net.http.HttpClient` with PKCS#12 for client identity and server CA:

```java
package example.orders.integration;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.time.Duration;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class PaymentsMtlsClient {
    private static final ObjectMapper JSON = new ObjectMapper();
    private final HttpClient http;
    private final URI endpoint;

    public PaymentsMtlsClient(
            Path clientP12, char[] keyPassword,
            Path serverCaP12, char[] trustPassword,
            URI endpoint) throws Exception {
        KeyStore identity = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(clientP12)) {
            identity.load(input, keyPassword);
        }
        KeyManagerFactory keys = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
        keys.init(identity, keyPassword);

        KeyStore trustedServers = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(serverCaP12)) {
            trustedServers.load(input, trustPassword);
        }
        TrustManagerFactory trust = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
        trust.init(trustedServers);

        SSLContext ssl = SSLContext.getInstance("TLS");
        ssl.init(keys.getKeyManagers(), trust.getTrustManagers(),
            new SecureRandom());

        this.http = HttpClient.newBuilder()
            .sslContext(ssl)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
        this.endpoint = endpoint;
    }

    public int requestReconciliation(String bearerToken, String batchId,
            String idempotencyKey) throws Exception {
        String json = JSON.writeValueAsString(
            java.util.Map.of("batchId", batchId));
        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofSeconds(8))
            .header("Content-Type", "application/json")
            .header("Authorization", "Bearer " + bearerToken)
            .header("Idempotency-Key", idempotencyKey)
            .POST(HttpRequest.BodyPublishers.ofString(json))
            .build();
        HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString());
        return response.statusCode();
    }
}
```

**Scope of the example:** uses Jackson to serialize data instead of manual JSON string concatenation; validation of `batchId` and `idempotencyKey` still belongs to the service. The key must remain stable across retries of the **same intent**, with entropy matching API policy. `endpoint` must be a trusted configured HTTPS URI, never caller-supplied, to prevent SSRF. Real apps parse/validate the body and status; returning `int` only illustrates transport.

`SSLContext` governs key/trust managers. JDK `HttpClient` must still enforce **TLS server hostname verification**: never disable endpoint identification or hostname verification. `followRedirects(NEVER)` prevents forwarding tokens to unexpected destinations. A shared HTTP client can reuse service connections, while attaching **bearer tokens and idempotency keys per request**—never store end-user credentials as mutable singleton state.

In JDK 17, `HttpClient` has no `close()` lifecycle as in newer JDKs; if you supply a custom `ExecutorService`, the application manages it. With `HttpResponse.BodyHandlers.ofInputStream()`, close the stream on error paths too so sockets/pool slots are not leaked. When rotating private keys/CAs, an already-built `SSLContext` and client **do not automatically reload keystores**; rebuild clients and retire old resources cleanly.

### 6.1. Can Spring `RestClient` and `WebClient` Use mTLS?

**Yes**, by configuring mTLS on **each client's transport**:

- `RestClient` on the JDK HTTP transport can use `JdkClientHttpRequestFactory` backed by an `HttpClient` configured with `SSLContext`.
- `WebClient` on Reactor Netty uses `ReactorClientHttpConnector` and `HttpClient.secure(...)` with trust/key managers per your project's Reactor Netty/Netty API.
- With Apache HttpComponents, configure the TLS strategy/connection manager—never assume server keystore properties automatically apply to outbound HTTP clients.

Example `RestClient` bean on Java 17/Spring Framework 6.1+ (using an `HttpClient` configured as above, or a factory built from the same identity/trust policy):

```java
@Bean
RestClient paymentsRestClient(
        RestClient.Builder builder,
        HttpClient configuredPaymentsTransport) {
    return builder
        .baseUrl("https://payments.internal.example")
        .requestFactory(
            new JdkClientHttpRequestFactory(configuredPaymentsTransport))
        .build();
}
```

`configuredPaymentsTransport` **must be** the client created with the proper `SSLContext` above, not a default bean without client certs. When different upstreams have different trust domains/certs, select **transports and pools per policy** rather than sharing identities across unrelated connections.

## 7. OpenAPI, OAuth Tokens, and Business Permissions

### 7.1. Declaring mTLS and OAuth in the Same Security Requirement Object

OpenAPI 3.1 defines the `mutualTLS` type:

```yaml
openapi: 3.1.0
info:
  title: Payments Internal API
  version: 1.0.0
components:
  securitySchemes:
    internalMtls:
      type: mutualTLS
      description: Client certificate belonging to the production trust domain.
    machineOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            payments:reconcile: Allowed to request reconciliation within granted scope.
paths:
  /api/internal/reconciliations:
    post:
      security:
        - internalMtls: []
          machineOAuth: [payments:reconcile]
      responses:
        '202': { description: Accepted for processing }
        '401': { description: Invalid access token after TLS }
        '403': { description: Client identity or scope not authorized }
```

Inside the **same object**, both `internalMtls` **AND** `machineOAuth` must be satisfied. Splitting them into two list items:

```yaml
security:
  - internalMtls: []
  - machineOAuth: [payments:reconcile]
```

means **OR**, accidentally documenting that *either* suffices. Never use `http: bearer` and attach `[payments:reconcile]` as if it were an OAuth requirement; use an OAuth2/OIDC scheme matching the scope model.

OpenAPI **documents the contract**; it does not configure mTLS listeners, issue certs, validate JWTs, or check permissions. If the TLS handshake fails, do not expect the server to return the `'401'` body from the spec; that is a pre-HTTP transport condition.

### 7.2. Combining mTLS with Tokens: AND Differs from Certificate-Bound Tokens

Requiring **mTLS AND bearer token** enforces two separate checks: the cert belongs to an allowed workload, and the token is valid with the required scope. If the token is an independent bearer token, it could still be replayed by another service that also holds an allowed cert unless identity/token policies are tightly linked.

OAuth 2.0 Mutual-TLS Client Authentication and **certificate-bound access tokens** (RFC 8705) bind tokens directly to the client certificate, typically via the confirmation claim (`cnf`, `x5t#S256`) checked against the current connection's certificate thumbprint. **Merely requiring both credentials to be present does not verify this binding.** If using certificate-bound tokens, the Resource Server must verify the binding along with token audience/scope, rather than relying only on default `.oauth2ResourceServer(...jwt())`.

### 7.3. Service Identity Is Not End-User Identity

`Orders Service`'s cert authenticates the **workload**, not that Alice requested a payment. When a system acts on user data, establish a clear delegation model: service principal, trusted delegation/on-behalf-of token, verified tenant context, caller identity auditing, and business permissions. Never allow an internal service to read every account merely because it uses mTLS.

## 8. Testing mTLS and Policies at the Right Layers

### 8.1. Unit Testing SAN Extraction Is Not a TLS Integration Test

`VerifiedClientIdentity` can be unit-tested with Mockito/JUnit 5 to check type-6 URI SAN extraction and fail-closed behavior. Example test placed in the same package `example.payments.security`:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import jakarta.servlet.http.HttpServletRequest;
import java.security.cert.X509Certificate;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class VerifiedClientIdentityTest {
    @Test
    void extractsSingleUriSan() throws Exception {
        HttpServletRequest request = mock(HttpServletRequest.class);
        X509Certificate cert = mock(X509Certificate.class);
        when(cert.getSubjectAlternativeNames()).thenReturn(
            List.of(List.of(6,
                "spiffe://prod.example/ns/orders/sa/reconciler")));
        when(request.getAttribute(
            "jakarta.servlet.request.X509Certificate"))
            .thenReturn(new X509Certificate[]{cert});

        assertEquals(Optional.of(
            "spiffe://prod.example/ns/orders/sa/reconciler"),
            VerifiedClientIdentity.uriSan(request));
    }

    @Test
    void rejectsMissingCertificateAttribute() {
        HttpServletRequest request = mock(HttpServletRequest.class);
        assertTrue(
            VerifiedClientIdentity.uriSan(request).isEmpty());
    }
}
```

This test verifies the **SAN-extraction logic**, not that a cert was signed by a trusted CA or that key proof succeeded: Mockito can stub arbitrary fake certs. Likewise, `MockMvc` with `.requestAttr("jakarta.servlet.request.X509Certificate", ...)` tests only MVC/Spring Security policy, **without performing a TLS handshake**.

### 8.2. TLS Integration Test on Loopback/Ephemeral Listener

To prove real mTLS, boot an embedded Spring Boot server with `client-auth: need` and a test PKI featuring a **dedicated server CA, production-test client CA, caller cert with valid SAN, and caller cert with wrong identity**. Use JUnit/Spring Boot random port, Testcontainers, or a local TLS server; **never** store production private keys in test fixtures or the repository.

Example `curl` request with **test** certificates when the TLS server listens on loopback port 8443:

```bash
curl --resolve payments.internal.example:8443:127.0.0.1 \
  --cacert test-pki/server-ca.pem \
  --cert test-pki/reconciler.crt \
  --key test-pki/reconciler.key \
  -H "Authorization: Bearer ${TEST_ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: test-reconcile-41" \
  --data '{"batchId":"batch-41"}' \
  https://payments.internal.example:8443/api/internal/reconciliations
```

Never use `-k`/`--insecure`: the command must verify **server hostname/SAN and CA**. `TEST_ACCESS_TOKEN` must be issued by a **test Authorization Server** with valid issuer/audience/scope, not a fake production string. `--resolve` keeps the TLS hostname intact while routing locally, exercising hostname verification even locally.

**Required test matrix:**

| Scenario | Expected |
| --- | --- |
| Valid caller cert + right URI SAN + valid JWT/scope and batch permission | HTTP `202` per contract |
| No client certificate sent | TLS handshake rejected, **do not expect HTTP 401** |
| Expired cert, wrong CA, or wrong EKU per TLS policy | Handshake rejected; HTTP operation never runs |
| Valid client cert, URI SAN belongs to another service | HTTP authorization denies; reconciliation never runs |
| Valid cert, token wrong issuer/audience/expired | HTTP `401`, response leaks no token |
| Valid cert, token missing `payments:reconcile` | HTTP `403` when authenticated; no side effects |
| Valid cert + token, batch outside tenant/permission | Consistent HTTP `403` or `404` |
| External caller sends spoofed `X-Client-Cert` to proxy | Stripped/overwritten, produces no valid identity |
| Client cert rotated while keep-alive connections remain open | **New** connections use new cert; old cert/trust rejected on schedule |

**Negative results must also verify side effects:** seeing 403 is not enough if the business service already created a reconciliation job before checking permissions. On idempotent endpoints, retries with the same key must never create duplicate DB/queue records.

### 8.3. Testing Certificate-Bound Tokens When Used

For RFC 8705 token binding, add a test: a token issued for cert A presented on a connection using cert B (both signed by trusted CAs) **is rejected**. Checking merely "allowed cert and valid scope" misses this case. Verify the resource server reads the cert thumbprint **authenticated by TLS/trusted proxy**, compares it to the token's confirmation claim, and rejects mismatches. If token binding is not implemented, documentation must state explicitly that the two mechanisms are only combined via AND.

## 9. Deployment Choices and Troubleshooting

Applications terminating mTLS directly read the verified cert; gateways/ingresses centralize TLS policy yet must propagate identity to backends **across a trusted boundary**; service meshes automate workload certs while still requiring authorization checks. When troubleshooting, never weaken TLS verification: for handshake failures, check DNS/SNI/SAN/CA/EKU/cert expiry; for `401`, check token issuer/audience; for `403`, check SAN/scope/ACL; for post-rotation errors, check trust bundles and **new connections**. Monitor handshake failures, cert expirations, and HTTP 401/403 by route template without logging sensitive keys/tokens/PEMs.

## 10. Scenario Exercise and Checklist

`Orders Service` calls `POST /api/internal/reconciliations` on `Payments Service`. Both run in Kubernetes with a service mesh. One team proposes checking only `X-Client-Cert` in the controller, setting `client-auth: want` at the gateway, and treating any certificate from the production CA as authorized for reconciliation.

**Tasks:**

1. Identify at least three flaws in the design and describe how an attacker could exploit them.
2. Design service identities via URI SAN/SPIFFE and an authorization policy for the operation.
3. State the conditions required for `X-Forwarded-Client-Cert` to be trusted by the backend; can the header be eliminated entirely?
4. Define responses/failures for four cases: missing cert, valid cert for wrong service, valid cert missing OAuth scope, and everything valid except batch outside tenant.
5. Build a test matrix covering certificate rotation and POST retries with `Idempotency-Key`.

**Solution outline:** `want` makes mTLS **optional**, and client headers can be spoofed; trusting a CA authenticates issuance rather than acting as an ACL. The mesh/gateway must verify peer certs, strip caller headers, prevent bypass routes, and pass protected identity—or use verified sidecar identities through a trusted integration mechanism. Policy allows only the specific URI SAN plus OAuth scope and batch permission. Missing certs on a `need` listener cause a **TLS failure**; wrong service cert or missing scope post-TLS yields HTTP denial per policy; cross-tenant batches return 403/404. Test old/new certs, new connections post-rotation, two distinct client certs, and retries with the same idempotency key producing zero duplicate side effects.

**Short checklist:** client and server certs mutually verified; trust bundle scoped; identity taken from verified SAN; TLS termination/bypasses controlled; route/resource authorization enforced independently; bearer tokens checked for issuer/audience/scope; private keys protected and rotated; full negative TLS/HTTP tests.

## 11. Conclusion

**mTLS authenticates the workload holding a valid private key at the TLS boundary; authorization decides what that workload may do on REST resources.** Never confuse a valid trust chain with access permission, never rely on easily spoofed identity headers, and never equate TLS handshake failures with HTTP `401`. Java/Spring can implement mTLS directly or behind a gateway/mesh, yet every option requires explicit SAN identity, consistent trust boundaries, safe certificate lifecycles, end-to-end tests, and business authorization at enforcement points.
