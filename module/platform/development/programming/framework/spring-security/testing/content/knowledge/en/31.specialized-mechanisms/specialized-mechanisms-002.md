# X.509 with Request Certificate Attributes and the Limits of That Simulation

An internal system often protects APIs with **mutual TLS (mTLS)**: in addition to the server proving its identity to the client, the client also presents an X.509 certificate. When a container or reverse proxy properly enforces mTLS, the application can receive the accepted client certificate information and use **Spring Security X.509 authentication** to map the certificate identity into an `Authentication`.

In Spring MVC tests, we can place an `X509Certificate[]` array directly into an `HttpServletRequest` attribute and then let the request pass through `X509AuthenticationFilter`, `AuthenticationManager`, `UserDetailsService`, and authorization rules. That technique is very useful, yet it **does not perform a TLS handshake, does not verify the certificate chain against a truststore, and does not automatically check certificate revocation**. A MockMvc `200 OK` result with a request attribute only proves that the HTTP/application security layer handled the certificate data given the assumed input; it **does not prove that production mTLS is secure**.

This lesson belongs to the **Specialized Mechanisms** chapter of the **`SPRING_SECURITY_TESTING`** module. Throughout the module, learners verify real-world authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks, with MockMvc, WebTestClient, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC scenarios. The topic here is **"X.509 with Request Certificate Attributes and the Limits of That Simulation"**, focusing primarily on **Servlet/MockMvc** while also identifying key differences when a service runs on WebFlux or behind a TLS termination proxy.

After this lesson, you will be able to:

- Explain the origin of the `jakarta.servlet.request.X509Certificate` attribute and the `X509Certificate[]` value type.
- Describe the processing path from an X.509 client certificate to `PreAuthenticatedAuthenticationToken` and Spring Security authorities.
- Create test certificates using Mockito, pass them to MockMvc via `x509(...)` or `requestAttr(...)`, and assert `200/401/403`.
- Distinguish the **principal extracted from the DN** from **system-assigned permissions**; understand why a valid CN does not automatically grant permission to view data.
- Point out what MockMvc **cannot conclude** regarding mTLS handshake, CA trust, SAN, validity, algorithms, private keys, CRL/OCSP, or proxy forwarding paths.
- Design a real mTLS integration test layer with an SSL server, truststore, and separate client certificates to verify the transport boundary.

## 1. X.509 Authentication and mTLS Are Related but Not Identical

X.509 is a certificate format standard containing a public key and identifying fields such as subject, issuer, serial number, validity, extensions, and Subject Alternative Name (SAN). A certificate can be part of a CA-signed chain, but **merely seeing a certificate object does not mean the certificate is trusted**.

In typical mTLS, the network-layer and application-layer steps are:

```mermaid
flowchart TD
    A["Client opens HTTPS connection"] --> B["TLS server requests client certificate"]
    B --> C["Client presents certificate and proves private key possession"]
    C --> D{"TLS endpoint checks chain/trust/policy"}
    D -->|Reject| E["Handshake fails / never reaches application"]
    D -->|Accept| F["Servlet container attaches client certificate to request"]
    F --> G["X509AuthenticationFilter"]
    G --> H["Extract principal from certificate"]
    H --> I["PreAuthenticatedAuthenticationProvider / UserDetailsService"]
    I --> J{"User recognized and authorized?"}
    J -->|Yes| K["Controller → 200"]
    J -->|No| L["401 / 403 per configuration"]
```

In Spring Security X.509, this is a form of **pre-authentication**: an upstream component (TLS endpoint/container) was already responsible for verifying the certificate according to transport policy. Spring Security receives an identity **presented by an upstream-processed request**, extracts the principal, and maps it to the application's user and authorities.

| Layer | Expected evidence | Typical test |
| --- | --- | --- |
| TLS endpoint / reverse proxy | Client proves possession of private key and a certificate chain matching trust policy | Real HTTPS, mTLS client and SSL server |
| Servlet container / forwarding boundary | Accepted certificate is placed on the request over a trusted channel | Embedded container or integration test at the proxy |
| `X509AuthenticationFilter` | Reads the expected request attribute, recognizes the principal | MockMvc with certificate attribute |
| Authentication provider / user lookup | Name is mapped to the right account and authorities | MockMvc + real `UserDetailsService` / policy bean |
| HTTP/method authorization | Target endpoints are allowed or denied properly | MockMvc status/response assertions |

**Never infer backwards that `X509AuthenticationFilter` validated the CA, private key, or TLS.** It processes input already delivered to the application. Cryptographic verification depends on where TLS terminates and the deployment configuration.

## 2. What Is the Certificate Attribute on a Servlet Request?

In modern **Spring Boot 3 / Jakarta Servlet** applications, the client's certificate chain information typically has the form:

```java
Object value = request.getAttribute(
        "jakarta.servlet.request.X509Certificate");

if (value instanceof X509Certificate[] certificates
        && certificates.length > 0) {
    X509Certificate clientLeafCertificate = certificates[0];
}
```

The historical Java EE/`javax.servlet` attribute name is `javax.servlet.request.X509Certificate`. When using Spring Boot 3+, Spring Framework 6+, and Jakarta Servlet, use the Jakarta Servlet attribute name. Do not mix the two namespaces just to make a test green; always align with the application's API and container.

The value is an **array of certificates**, normally with the client's leaf certificate at index zero, followed by other certificates in the chain if provided by the container. Containers may differ in whether they include the full chain in the attribute; application tests should not hardcode assumptions about chain length if business logic only uses the leaf.

Input cases to distinguish:

- **Attribute absent**: the request does not carry a certificate via the Servlet channel that Spring Security X.509 expects.
- **Attribute has an empty array or wrong value type**: invalid input for the standard client certificate retrieval mechanism; must be treated as no authenticated certificate.
- **Attribute contains a valid Java certificate object**: the filter can extract a principal, but this **does not verify** that the certificate went through a TLS handshake.
- **Attribute is intentionally populated by test code**: this is a necessary simulation to test the application layer, not evidence of PKI success.

Web servers may also attach additional SSL details such as cipher suite, session ID, and key size to request attributes. Those attributes must likewise be interpreted according to the container and configuration. A `MockHttpServletRequest` configured with `secure(true)` only simulates `request.isSecure() == true`; that flag alone **does not attach a client certificate**.

### How Does Spring Security Locate the Certificate?

On Servlet, `X509AuthenticationFilter` is the authentication filter based on the client certificate. An `X509PrincipalExtractor` extracts principal information from the certificate. The default configuration typically uses the **subject distinguished name (DN)** and its `CN` component to build the username, for example:

```text
Subject DN: CN=alice, OU=Engineering, O=Example Corp, C=VN
                         │
                         ▼
Extracted principal: alice
                         │
                         ▼
UserDetailsService.loadUserByUsername("alice")
                         │
                         ▼
Authentication principal + GrantedAuthority
```

In Spring Security configurations using `subjectPrincipalRegex`, a common pattern is `CN=(.*?)(?:,|$)`. That is a DN string extraction rule—**not** a complete PKI verification policy—nor does it mean every SAN/URI/UID in the certificate is automatically mapped to a username by the framework.

**Be careful with identifiers:** DNs involve escaping, encoding, attribute ordering, and multiple fields. For systems using `subjectAltName` (email, DNS, URI, or otherName) as the primary identity, custom principal mapping and corresponding real tests are required; never assume CN is a permanent or globally unique ID across CAs or tenants.

## 3. The X.509 Processing Path in Spring Security

To avoid confusing X.509 with Basic Authentication or JWT, observe the objects created:

```mermaid
sequenceDiagram
    participant T as MockMvc / Servlet request
    participant F as X509AuthenticationFilter
    participant M as AuthenticationManager
    participant U as UserDetailsService
    participant Z as AuthorizationFilter
    participant C as Controller

    T->>F: X509Certificate[] request attribute
    F->>F: Extract principal from certificate
    F->>M: PreAuthenticatedAuthenticationToken
    M->>U: loadUserByUsername(principal)
    alt Account recognized
        U-->>M: UserDetails + authorities
        M-->>F: Authenticated Authentication
        F->>Z: SecurityContext holding Authentication
        Z->>C: Allow if rule matches
        C-->>T: HTTP 200 and response
    else Unrecognized/unauthorized
        M-->>F: Authentication failure or no Authentication
        Z-->>T: 401 / 403 per entry point and rules
    end
```

The typical component is `PreAuthenticatedAuthenticationProvider` backed by a service that loads `UserDetails` from the extracted principal; the resulting authentication is normally a `PreAuthenticatedAuthenticationToken`. With a custom implementation, the token type, certificate inspection logic, or authority lookup mechanism may differ.

**Three separate decision layers:**

1. **Does TLS accept the certificate?** → must be tested on a real SSL/TLS endpoint.
2. **Which account does the application recognize for that principal?** → test filter + principal extractor + user lookup.
3. **Does that account have the authority required by the endpoint?** → test `hasAuthority`/`hasRole` with 200/403.

If a client holds a certificate signed by a trusted CA, but the user has not been onboarded in `UserDetailsService`, the application may reject the request. If CN Alice exists and has `CERT_READ`, yet the route requires `CERT_ADMIN`, that is **authorization denied**, not a TLS failure.

## 4. Sample Spring Boot Servlet Application Using X.509

This example targets **Java 17+, Spring Boot 3.x, Spring Security 6.x**, with these dependencies:

```text
implementation:
  spring-boot-starter-web
  spring-boot-starter-security

testImplementation:
  spring-boot-starter-test
  spring-security-test
```

Keep the classes below in a package scanned by Spring Boot. In actual Java files, place each public class in a file of the same name. The configuration only handles **the application path after receiving the certificate attribute**; it does not yet enable an HTTPS connector or configure a server-side truststore.

### 4.1. Spring Boot Application

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class X509DemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(X509DemoApplication.class, args);
    }
}
```

### 4.2. Accounts Allowed to Authenticate with Certificates

We define Alice with read permission, and Bob with both read and certificate admin permissions. Usernames match the principal that the X.509 filter extracts from the certificate subject:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;

@Configuration
class X509UsersConfig {

    @Bean
    UserDetailsService certificateUsers() {
        return new InMemoryUserDetailsManager(
                User.withUsername("alice")
                        .password("{noop}unused-in-x509")
                        .authorities("CERT_READ")
                        .build(),
                User.withUsername("bob")
                        .password("{noop}unused-in-x509")
                        .authorities("CERT_READ", "CERT_ADMIN")
                        .build()
        );
    }
}
```

In pre-authentication, the application does not use a password to verify that Alice owns the private key; credential proof must already be handled by the TLS endpoint. The dummy password in the example only satisfies the `UserDetails` type for testing. **Never use `{noop}` or placeholder passwords in production**, and never use a static user store in place of real account onboarding and revocation.

**Where do authorities come from?** In this example, `CERT_READ` and `CERT_ADMIN` are granted by `UserDetailsService` to the recognized username. They **do not appear automatically just because the certificate has a matching CN**. If the application maps a certificate policy OID, issuer, OU, or SAN to authorities, that must be an explicit mapping/policy tested against specific rules.

### 4.3. SecurityFilterChain Dedicated to X.509 for the API

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;

@Configuration
class X509ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http, UserDetailsService certificateUsers)
            throws Exception {

        return http
                .securityMatcher("/api/cert/**")
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/api/cert/admin")
                        .hasAuthority("CERT_ADMIN")
                        .anyRequest().authenticated())
                .sessionManagement(session -> session
                        .sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                .x509(x509 -> x509
                        .userDetailsService(certificateUsers))
                .exceptionHandling(ex -> ex
                        .authenticationEntryPoint(
                                new HttpStatusEntryPoint(
                                        HttpStatus.UNAUTHORIZED)))
                .build();
    }
}
```

So that tests have stable expectations, the example **intentionally defines** an entry point returning `401 Unauthorized` when a request is unauthenticated. When using X.509 with the default pre-auth configuration alone, some setups may use an entry point returning `403`. Therefore, the HTTP status code for "missing certificate" **must match the actual security chain configuration**, rather than assuming all X.509 apps return 401.

For an authenticated request missing `CERT_ADMIN`, authorization typically returns **403 Forbidden**. In the configuration above, `SessionCreationPolicy.STATELESS` ensures each request must prove its identity via the configured mechanism; tests will not accidentally pass by reusing an authenticated session from a previous request.

**Regarding CSRF:** The example only uses GET and performs no state-changing operations, so `csrf()` is not needed here. If the API exposes POST/PUT/DELETE with sessions/cookies, test CSRF explicitly according to your configuration; X.509 does not make CSRF disappear. For a stateless API without cookies, the application may consider an appropriate CSRF policy based on its threat model.

### 4.4. Controller for Observing Identity

```java
import java.util.Map;
import java.util.List;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class X509IdentityController {

    @GetMapping("/api/cert/me")
    Map<String, Object> me(
            Authentication authentication, HttpServletRequest request) {

        Object raw = request.getAttribute(
                "jakarta.servlet.request.X509Certificate");
        boolean hasCertificate =
                raw instanceof java.security.cert.X509Certificate[] certs
                        && certs.length > 0;

        List<String> authorityNames =
                authentication.getAuthorities().stream()
                        .map(GrantedAuthority::getAuthority)
                        .sorted()
                        .toList();

        return Map.of(
                "username", authentication.getName(),
                "authenticationType",
                    authentication.getClass().getSimpleName(),
                "authorityNames", authorityNames,
                "certificatePresent", hasCertificate
        );
    }

    @GetMapping("/api/cert/admin")
    String admin(Authentication authentication) {
        return "admin:" + authentication.getName();
    }
}
```

The controller returns the name, authentication type, authorities, and a **boolean** indicating whether the certificate attribute is present. It **does not expose raw certificate contents, credentials, PEM data, or private keys in the response**. This is an observability endpoint for the lesson; production should not expose certificate metadata without a business need and corresponding access controls.

Expected result when Alice authenticates with a certificate and accesses `/api/cert/me`: `authentication.getName()` is `alice`, `authenticationType` is typically `PreAuthenticatedAuthenticationToken`, authorities contain `CERT_READ`, and `certificatePresent` is `true`.

## 5. Creating a Mock X.509 Certificate with Mockito

Tests at the Spring Security Servlet layer often only need the certificate's principal for the filter to process. We can mock the abstract `X509Certificate` class and stub `getSubjectX500Principal()`:

```java
import java.security.cert.X509Certificate;
import javax.security.auth.x500.X500Principal;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

final class CertificateFixtures {
    private CertificateFixtures() {}

    static X509Certificate withCommonName(String name) {
        X509Certificate cert = mock(X509Certificate.class);
        when(cert.getSubjectX500Principal())
                .thenReturn(new X500Principal(
                        "CN=" + name + ", O=Training PKI"));
        return cert;
    }
}
```

When `withCommonName("alice")` is called, the mock certificate returns a subject DN containing `CN=alice`. This mock **has no private key**, is not signed by any CA, has no real chain, and has no meaningful validity period. It only supplies the attribute that `X509PrincipalExtractor` needs to test principal reading and mapping.

Why is using a mock reasonable here? Because the question we need to answer is:

> "If the Servlet layer already supplies a certificate with a specific subject, what name does the Spring Security filter extract, how is the Authentication constructed, and does the endpoint reject unauthorized callers?"

It **does not answer** the question:

> "Is the client's certificate trusted by the TLS server, unexpired, unrevoked, and genuinely bound to the sender's private key?"

If you need to test a custom principal extractor that reads SAN or serial numbers, create a real certificate fixture containing those extensions, or stub all methods the extractor calls. Do not assume that mocking only `getSubjectX500Principal()` suffices for every extractor.

## 6. Testing MockMvc with `x509(...)` from spring-security-test

Spring Security Test provides the `SecurityMockMvcRequestPostProcessors.x509(...)` request post-processor. It attaches the certificate chain to the request in the way expected for X.509 testing. Combining `@SpringBootTest` and `@AutoConfigureMockMvc` keeps the real security filters active in the test context.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
        .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.hasItem;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.x509;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest(classes = X509DemoApplication.class)
@AutoConfigureMockMvc
class X509MockMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void aliceCertificate_yieldsPreAuthenticatedIdentity()
            throws Exception {
        mvc.perform(get("/api/cert/me")
                    .with(x509(
                            CertificateFixtures.withCommonName("alice"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("alice"))
                .andExpect(jsonPath("$.authenticationType")
                        .value("PreAuthenticatedAuthenticationToken"))
                .andExpect(jsonPath("$.authorityNames",
                        hasItem("CERT_READ")))
                .andExpect(jsonPath("$.certificatePresent").value(true));
    }

    @Test
    void bobCertificate_withAdminAuthority_isAllowed()
            throws Exception {
        mvc.perform(get("/api/cert/admin")
                    .with(x509(
                            CertificateFixtures.withCommonName("bob"))))
                .andExpect(status().isOk())
                .andExpect(content().string("admin:bob"));
    }

    @Test
    void aliceCertificate_withoutAdminAuthority_isForbidden()
            throws Exception {
        mvc.perform(get("/api/cert/admin")
                    .with(x509(
                            CertificateFixtures.withCommonName("alice"))))
                .andExpect(status().isForbidden());
    }

    @Test
    void missingCertificate_isUnauthenticated()
            throws Exception {
        mvc.perform(get("/api/cert/me"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void unknownCertificateSubject_isNotMappedToLocalUser()
            throws Exception {
        mvc.perform(get("/api/cert/me")
                    .with(x509(
                            CertificateFixtures.withCommonName("mallory"))))
                .andExpect(status().isUnauthorized());
    }
}
```

These are integration tests for **application-side X.509 authentication**. Every case passes through the HTTP filter chain instead of pre-populating an Authentication via `@WithMockUser`. Because the test uses `@AutoConfigureMockMvc` with security filters loaded, `x509(...)` provides the certificate input to `X509AuthenticationFilter`; the filter and provider execute principal extraction/lookup/authorization per the sample configuration.

### Interpreting 200, 401, and 403

| Test | Certificate attached to request | Account/authority | Expected result |
| --- | --- | --- | --- |
| Alice → `/api/cert/me` | Subject has `CN=alice` | Alice has `CERT_READ` | `200`; matching name/type/authorities |
| Bob → `/api/cert/admin` | Subject has `CN=bob` | Bob has `CERT_ADMIN` | `200` |
| Alice → `/api/cert/admin` | Subject has `CN=alice` | Lacks `CERT_ADMIN` | `403` |
| No certificate → `/api/cert/me` | No attribute | No Authentication | `401` **per configured entry point** |
| Unrecognized CN → `/api/cert/me` | Subject has `CN=mallory` | UserDetails not found | `401` per sample configuration |

An HTTP 403 status in this lesson normally means **identity was recognized, but permissions are lacking**, whereas 401 means **unauthenticated according to the configured security chain**. Note that an application using default X.509 pre-auth may return 403 even when no certificate is present; always write assertions matching your actual entry point rather than treating this table as a universal rule.

**What to verify if a test fails:** if Mallory's test throws an exception or returns a different status, check whether `X509AuthenticationFilter` continues the filter chain after an authentication error, which `AuthenticationEntryPoint` is used, and whether another security chain matches the URL. Never "fix" a test by disabling filters or adding `@WithMockUser`, as you would no longer be testing X.509.

## 7. Setting `requestAttr(...)` Manually and Understanding Its Limits

Aside from `x509(...)`, you can set the Servlet request attribute directly. This closely mirrors what the MockMvc post-processor creates for the Jakarta Servlet stack:

```java
import java.security.cert.X509Certificate;

X509Certificate alice =
        CertificateFixtures.withCommonName("alice");

mvc.perform(get("/api/cert/me")
            .requestAttr(
                    "jakarta.servlet.request.X509Certificate",
                    new X509Certificate[] {alice}))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"))
        .andExpect(jsonPath("$.certificatePresent").value(true));
```

**Comparing the techniques:**

| Technique | What is prepared | TLS handshake performed? |
| --- | --- | --- |
| `.with(x509(certificate))` | Certificate attribute via Spring Security Test | No |
| `.requestAttr("jakarta.servlet.request.X509Certificate", X509Certificate[])` | Manually set Servlet attribute | No |
| `.secure(true)` | `HttpServletRequest.isSecure()` flag | No |
| `.with(user("alice"))` or `@WithMockUser` | Mocked `SecurityContext`/Authentication | No, and may skip cert principal extraction |
| HTTP client using client key/cert against a TLS server with client-auth | Real transport handshake | Yes |

Setting the attribute manually is appropriate when you want to verify the **exact attribute name**, simulate a specific chain, or test a custom Servlet filter that reads the attribute. However, the very fact that test code can set it directly proves this is **not transport security evidence**.

### Setting `secure(true)` Alone Does Not Create a Client Identity

```java
mvc.perform(get("/api/cert/me").secure(true))
        .andExpect(status().isUnauthorized());
```

In the sample configuration, this request still lacks the certificate attribute, so no Authentication is created and the entry point returns 401. `secure(true)` creates no private key, verifies no certificate, and attaches no principal. This is a useful **negative control**: the system must never rely solely on an "HTTPS" flag to treat a client as authenticated.

### Using `@WithMockUser` Tests Something Different

```java
@Test
@WithMockUser(username = "alice", authorities = "CERT_READ")
void businessEndpointWorksForPreauthenticatedUser() throws Exception {
    mvc.perform(get("/api/cert/me"))
            .andExpect(status().isOk());
}
```

This test can return 200 because the SecurityContext already contains the Authentication supplied by `@WithMockUser`, **even when the request has no client certificate**. It is valuable for testing business authorization and controllers once an identity exists, but it does not prove that the X.509 filter read a certificate or that user lookup ran. If your goal is X.509 principal extraction, **never pre-populate an Authentication** and treat HTTP 200 as X.509 success.

To reduce false positives, dedicated X.509 tests should assert `authenticationType` or verify that the right provider/user-lookup was invoked. Keep in mind that `authenticated()` does not distinguish between authentication mechanisms; an enabled Basic/JWT/session Authentication could also satisfy the rule. Verifying X.509 requires keeping the input and authentication mechanism unambiguous.

## 8. Testing Custom Principal Extraction and Authority Mapping

In large systems, certificate subjects may carry fields like `UID`, `O`, or `OU`; many modern systems use SAN (URI or DNS) as a durable identity. A simple CN extraction rule is not enough for every PKI infrastructure.

### Changing the Regex Used to Extract Principal from Subject DN

Spring Security Servlet supports configuring a regex to extract the principal from the distinguished name:

```java
.x509(x509 -> x509
        .subjectPrincipalRegex("UID=(.*?)(?:,|$)")
        .userDetailsService(certificateUsers))
```

This snippet **replaces the `.x509(...)` block** in `SecurityFilterChain` from section 4. When choosing `UID` as the principal, the certificate fixture must also provide a subject containing a `UID` field, for example:

```java
X509Certificate cert = mock(X509Certificate.class);
when(cert.getSubjectX500Principal())
        .thenReturn(new X500Principal(
                "UID=alice, CN=Alice Example, O=Training PKI"));
```

In practice, RFC 2253 DN ordering and escaping may differ from how humans read certificates. A regex operating on a flat DN string can mishandle escaped commas or multi-valued attributes. Test parsing rules against real representative certificates from your system's CA/tenants; if identity lives in a SAN or custom extension, consider a custom principal extractor rather than forcing everything into a regex.

### Permissions Must Not Be Granted Just Because a Certificate Has an OU

A certificate with `OU=Finance` **does not automatically grant** `ROLE_FINANCE_ADMIN`. In the example, authorities come from `UserDetailsService`. If business policy maps issuer + SAN + extension to permissions, you need a **policy that validates the trusted certificate source** and dedicated tests for that mapping logic. Avoid patterns like:

```java
// ANTI-PATTERN example: never grant admin just because text contains "Admin".
if (subjectDn.contains("Admin")) {
    grant("CERT_ADMIN");
}
```

A Subject DN can contain data issued by a CA with a different policy, contain escaping, and is not guaranteed globally unique. Granting permissions must bind to the trusted source (CA/issuer/policy), a well-defined principal mapping, and account status inside the application.

### Checklist for Principal Extractor Tests

1. Alice's certificate yields principal `alice` and authority `CERT_READ`.
2. A well-formed DN whose username has not been provisioned → authentication is rejected.
3. A certificate missing the expected regex field → not permitted by default; test confirms fail-closed behavior.
4. A certificate with commas/escaping/Unicode and multiple DN attributes → principal extraction matches the contract.
5. Two certificates from **different issuers** sharing the same CN → never automatically merged into one account if policy forbids it.
6. If custom mapping uses SAN/serial number → fixture must contain those fields; do not mock only `getSubjectX500Principal()`.

Do not use the MockMvc tests above to claim that your CA trust policy has been verified. That remains a TLS-layer responsibility, even when the principal extractor inspects the certificate's issuer or subject.

## 9. What MockMvc Does Not Verify About X.509

This is **the most important part of the lesson**. An `X509Certificate` object in `MockHttpServletRequest` can be unsigned, lack a private key, or be expired, and the filter will still accept the principal as long as the test stubs the subject.

| Property/mechanism | Does MockMvc with `x509(...)` really check it? | What is needed to verify it? |
| --- | --- | --- |
| Client proves private key possession | **No** | mTLS handshake with real client key/cert |
| Certificate chain to a trusted CA | **No** | Truststore, path validation at TLS endpoint |
| Expired / not-yet-valid certificate | **Not automatically** | TLS/PKI policy and tests with expired/not-yet-valid certs |
| Revoked certificate (CRL/OCSP) | **No** | Real revocation policy and TLS/CA-side tests |
| Key usage / extended key usage valid for clientAuth | **Not automatically** | Certificate profile and endpoint validation |
| Signature, algorithm, key size/policy | **No** | TLS/JCA/PKIX config and real mTLS tests |
| SAN/issuer/domain policy constraints | Checked only if custom application code inspects them | Policy tests + real certificates and transport |
| TLS version/cipher suites, server hostname | **No** | HTTPS client/server SSL configuration |
| Spring Security extracts principal from request attribute | **Yes** | MockMvc with security filter chain and `x509(...)` |
| UserDetails lookup and authorities | **Yes** | MockMvc with real provider/mapping |
| 200/401/403 rules based on provided identity | **Yes** | MockMvc status, Authentication, response assertions |

**Watch out for `checkValidity()`:** `X509Certificate` has an API to check a certificate object's validity dates, but mocking `getSubjectX500Principal()` in a test does not guarantee that `X509AuthenticationFilter` calls `checkValidity()` or validates the chain. In a pre-auth architecture, the container/TLS endpoint must enforce its policy checks. Never build production defenses on the assumption that "MockMvc accepted the CN, so the certificate must be unexpired."

**You cannot conclude CA security from the subject alone.** Even a real certificate with the right DN could be signed by a different CA, lie outside trusted roots, be revoked, or lack authorization for client authentication.

### What Is the Value of Testing a "Fake but Accepted" Certificate?

It is an example of **controlled input**: feeding Spring Security an output that the TLS layer is assumed to have already verified, and testing that application code handles it properly. This mirrors how many JWT tests use `mockJwt()` or a mock decoder, and OAuth2 Login tests use `oauth2Login()`: mocking a trusted boundary without **re-verifying cryptographic proof** at that layer.

When you need to prove the real boundary, add a test at another layer rather than trying to force MockMvc to act as an mTLS client.

## 10. Designing a Real mTLS Integration Test

To verify HTTPS client certificate authentication, run the test application over a **real SSL connector** on the embedded server or behind a test reverse proxy. A minimal integration plan:

1. Create a **dedicated test CA**, a server certificate, and a client certificate for Alice; also create a client certificate for Mallory signed by another CA, plus an expired certificate. Never use production private keys.
2. Configure the HTTPS server connector with a keystore/server private key, a truststore trusting only the test CA, and **mandatory client authentication** (`need`), rather than relying on HTTP request attributes.
3. Run the application on a test HTTPS port, such as `@SpringBootTest(webEnvironment = RANDOM_PORT)` or a dedicated container. Use an HTTPS client configured with the appropriate client key/certificate and truststore.
4. Send a real request to `/api/cert/me` over an SSL socket. Alice's certificate must complete the handshake and the application must map the right username/authorities.
5. Send a request **without a client certificate**: the TLS handshake is rejected under `need` mode; do not expect an HTTP 401 from the controller because the request may never reach the HTTP layer.
6. Send a certificate signed by an untrusted CA or an expired certificate: the TLS handshake/policy rejects it per configuration; no application controller is invoked.
7. Send a certificate accepted by TLS whose CN is absent from the user registry: the handshake may succeed, while **Spring Security authentication/authorization** denies it at the HTTP layer. This outcome differs from a handshake failure.
8. If CRL/OCSP is used, explicitly test that revocation checking is actually enabled. Many TLS configurations **do not enable revocation checking automatically** just because a truststore is configured.

The outcome matrix should clearly distinguish:

| Scenario | TLS-layer outcome | Spring Security-layer outcome |
| --- | --- | --- |
| Alice: trusted chain, valid dates, account has `CERT_READ` | Handshake succeeds | `/api/cert/me` returns 200 |
| No client cert, server `client-auth=need` | Handshake fails | No HTTP response from controller |
| Untrusted CA | Handshake rejected | Never reaches `X509AuthenticationFilter` |
| Expired certificate rejected by policy | Handshake or validation fails | Never reaches controller |
| CN Mallory, valid chain, no user account | Handshake may succeed | Authentication denied per entry point |
| CN Alice, lacks `CERT_ADMIN` | Handshake succeeds | `/api/cert/admin` returns 403 |

**Do not use `MockMvc` as an HTTPS client in this matrix.** MockMvc does not open TLS sockets, so handshake failures cannot be observed accurately. Use an HTTP client that supports client certificates (Java `HttpClient` or an equivalent tool), a TLS test container/proxy, and assertions covering handshake failures and HTTP-layer responses. With multiple connectors or a termination proxy, test at the exact boundary where production places trust.

### SSL Server Configuration Hints

In a Spring Boot Servlet application with an embedded server, you can use `server.ssl.*` properties according to your Boot version, for example conceptually:

```properties
# ILLUSTRATIVE configuration only; paths/secrets must be managed by tests.
server.port=0
server.ssl.enabled=true
server.ssl.key-store=classpath:tls/server-test.p12
server.ssl.key-store-type=PKCS12
server.ssl.key-store-password=TEST_ONLY_PASSWORD
server.ssl.trust-store=classpath:tls/client-ca-test.p12
server.ssl.trust-store-type=PKCS12
server.ssl.trust-store-password=TEST_ONLY_PASSWORD
server.ssl.client-auth=need
```

The `.p12` files illustrated above are **fixtures that the integration test must prepare separately**, not files created by this Markdown lesson. Never commit sensitive secrets or private keys from real environments. When tests use a self-signed test CA, distinguish the server's truststore (used to trust client certificates) from the client's truststore (used to trust the server certificate).

Some containers or Boot versions support SSL bundles or custom configuration. Choose the approach matching your version; the test must confirm the server **genuinely requires a client cert**, not merely `server.ssl.enabled=true`. If `client-auth` is set to `want`, a client can omit its certificate and still complete the handshake; Spring Security will then decide on a certificate-less request. HTTP and TLS expectations therefore differ from `need`.

## 11. Trust Boundary When mTLS Terminates at a Reverse Proxy

Many systems terminate mTLS at Ingress/Nginx/Envoy/load balancers rather than embedded Tomcat. In that topology:

```mermaid
flowchart LR
    C["Client + certificate/private key"] -->|mTLS| P["Trusted edge proxy"]
    P -->|Internal secured hop| A["Application server"]
    P -.->|Certificate metadata via trusted forwarding| A
    A --> S["Spring Security X.509 / custom pre-auth"]
```

The proxy may forward certificate information via headers or a custom forwarding mechanism. **An HTTP header named something like `X-Client-Cert` is not inherently trustworthy**, because a client can send that header directly if the proxy does not strip or overwrite it. Distinguish two cases:

- **Container terminates mTLS directly:** the certificate attribute usually originates from the TLS stack/container according to SSL configuration.
- **Proxy terminates mTLS:** the application does not directly see the original client's peer certificate over the internal TLS hop; metadata is trustworthy only if the proxy validates the certificate, strips untrusted input, and forwards over a protected/trusted connection. Reconstructing the Servlet certificate attribute requires a tested integration mechanism.

Required design and testing safeguards:

1. At the edge, enforce mTLS/chain validation and appropriate policy, or explicitly document when it is optional.
2. The proxy **strips/overwrites** any client-spoofable headers carrying identity/certificate data before forwarding.
3. The app accepts forwarding only from trusted proxies over a secured network/transport, without directly exposing internal endpoints.
4. Check encoding/escaping/size limits when passing PEM certificates via HTTP headers; never blindly parse arbitrary headers as verified certificates.
5. In tests, send a request **directly to the app** with a forged header and prove the app does not grant access from that header alone.
6. Send requests through a test proxy with valid and invalid client certs to verify the entire trust boundary.

**Never create a filter that reads `X-Client-Cert` from the request and copies it straight into `jakarta.servlet.request.X509Certificate`** unless the system already enforces header origin verification and forwarding protection. MockMvc with `requestAttr(...)` will not catch deployment bugs of this kind because it explicitly sets the attribute as if already trusted.

## 12. Comparing with Reactive/WebFlux and Other Mechanisms

`MockMvc` and `HttpServletRequest` are **Servlet** tools. In WebFlux, requests pass through `ServerWebExchange`, `ServerHttpRequest`, and the Reactor Context. Do not copy:

```java
request.getAttribute("jakarta.servlet.request.X509Certificate");
```

verbatim into a reactive handler. SSL information on a Reactive request may be exposed via `ServerHttpRequest.getSslInfo()` (if supplied by the connector), and X.509 authentication must be configured properly with **Spring Security Reactive** and the active server stack. Not every in-memory WebTestClient binding performs a TLS handshake or carries peer certificates.

In Reactive tests, `mockUser()`, `mockAuthentication()`, `mockJwt()`, or login helpers from `spring-security-test` supply test identities to verify handlers and authorization, yet they **do not prove** a peer certificate was validated at transport. When end-to-end mTLS is needed on WebFlux, run a real SSL server and send HTTPS requests with a client certificate using a TLS-capable client.

| Mechanism | Common simulation point | What goes untested if using simulation alone |
| --- | --- | --- |
| X.509 / mTLS Servlet | `x509(cert)`, `requestAttr(X509Certificate[])` | TLS handshake, CA trust, private key, revocation |
| JWT Resource Server | `jwt()` or `mockJwt()` | JWT signature, issuer/expiration if no real decoder is used |
| Opaque token | `opaqueToken()` or `mockOpaqueToken()` | HTTP introspection and real active/expiry checks |
| OAuth2 Login | `oauth2Login()` | Authorization redirect, callback state, and token exchange |
| OIDC Login | `oidcLogin()` | ID token signature, nonce, issuer/audience validation |

In every case, test helpers are valuable as long as the test author **accurately names the boundary being replaced**. Claiming "tested 200/403" is not the same as "tested real cryptography/transport/authentication."

## 13. Common Mistakes When Testing X.509

**1. Confusing "MockMvc accepted a certificate" with "mTLS worked."** MockMvc performs no handshake. An integration test over SSL sockets is needed to prove the server enforces client certs.

**2. Using only `@WithMockUser`.** Endpoints can return 200 without a certificate because authentication is pre-populated. Use `x509(...)` and assert `PreAuthenticatedAuthenticationToken`/principal extraction in X.509 tests.

**3. Asserting only `status().isOk()`.** Also assert username, Authentication type, and authorities so tests cannot pass via an unrelated authentication mechanism.

**4. Using attribute `javax.servlet.request.X509Certificate` on a Jakarta Servlet stack.** Use the attribute name compatible with your container and Spring Security version; on Boot 3+ this is typically `jakarta.servlet.request.X509Certificate`.

**5. Attaching a single `X509Certificate` instead of `X509Certificate[]`.** Many Servlet/X.509 filter mechanisms expect a certificate chain array; the wrong type can behave as "no cert."

**6. Creating a mock certificate stubbing one method and assuming all PKI checks passed.** It has no chain validation and proves nothing about real subject, SAN, or expiration.

**7. Assuming trusted CA → application permissions.** TLS trust validates certificate acceptance; authorization still depends on user mapping and business rules.

**8. Assuming CN is always a unique identifier.** Two issuers can issue identical CNs. If the system relies on SAN/issuer/tenant, enforce policies and tests for those dimensions.

**9. Expecting 401 for every missing-certificate error regardless of configuration.** Default pre-auth entry points may return 403. In the lesson example, 401 is **explicitly configured** for stable assertions.

**10. Failing to separate missing-certificate tests from missing-authority tests.** An unauthenticated request differs from Alice being recognized yet lacking `CERT_ADMIN`.

**11. Disabling security filters with `@AutoConfigureMockMvc(addFilters = false)`.** Then `X509AuthenticationFilter` does not run; the test no longer verifies the authentication path.

**12. Reusing a session with a stale Authentication when testing a new certificate.** In stateful apps, a session can allow requests even after the client certificate changes or is removed. Use separate sessions or a stateless security chain by design, and verify certificate re-authentication.

**13. Trusting `X-Client-Cert` directly in the app.** Headers can be spoofed if the proxy forwarding boundary is unprotected. Test that client-supplied headers are stripped/overwritten.

**14. Ignoring revocation/expiry policies at the TLS layer.** A mocked certificate with a valid subject can still pass the filter; MockMvc outcomes say nothing about revocation.

**15. Returning raw certificates/private keys in responses or logs.** Never expose credential materials, full certificate chains, or secrets; for auditing, log minimal verified identifiers and apply data protection policies.

## 14. Test Matrix and Acceptance Checklist

A reliable X.509 test suite should be split into **two testing layers**:

| Case | MockMvc / application layer | HTTPS / mTLS integration layer |
| --- | --- | --- |
| Alice has valid CN, user exists | Extracts username, authorities, and returns 200 | Alice client cert handshake succeeds |
| Bob has `CERT_ADMIN` | Admin endpoint returns 200 | Certificate chain complies with trust policy |
| Alice lacks `CERT_ADMIN` | Admin endpoint returns 403 | TLS may still succeed |
| No client certificate | 401/403 per entry point; no identity | Server `client-auth=need` rejects handshake |
| Unknown CN | Authentication fails | Handshake may succeed if chain is trusted |
| Expired certificate | Inconclusive when mocking attribute only | TLS/PKI policy rejects when checks are enabled |
| Untrusted CA | Not tested | TLS endpoint rejects chain |
| Revoked certificate | Not tested | Requires revocation validation enabled and tested |
| Direct request spoofing cert header | App must not trust header unless from trusted proxy | Edge/forwarding policy blocks spoofing |
| Custom SAN/issuer mapping | Test principal extractor with matching fixture | Test full chain/trust/identity policy |

### Exercise 1 — CN Extraction and Authentication

Create a mock `X509Certificate` for Alice with subject `CN=alice, O=Training PKI`. Use `.with(x509(cert))` to call `/api/cert/me`, asserting `username=alice` and `authenticationType=PreAuthenticatedAuthenticationToken`. Try changing CN to `mallory` and explain why the filter cannot find the user.

### Exercise 2 — Authority-Based Authorization

Use Bob with `CERT_ADMIN` and Alice with only `CERT_READ`. Call `/api/cert/admin`, expecting 200 for Bob and 403 for Alice. Separate "did the container accept the certificate?" from "does the app allow access to the admin endpoint?".

### Exercise 3 — Manual Attribute Inspection

Replace `x509(cert)` with `requestAttr("jakarta.servlet.request.X509Certificate", new X509Certificate[]{cert})`. Compare the responses. Then use `secure(true)` **without a cert**, verifying the client is not treated as authenticated.

### Exercise 4 — Comparing Mocked Tests vs. Real mTLS

Design an SSL server test requiring `client-auth=need`, using a test CA/server certificate and two client certificates: Alice trusted by the CA, and Mallory signed by another CA. Predict which case fails before HTTP and which reaches Spring Security, then prove it via logs/test assertions without exposing private keys.

### Exercise 5 — Identity Mapping by SAN/Issuer

If the system uses SAN URI or issuer + serial instead of CN, build certificate fixtures containing those fields along with an appropriate extractor/policy. Verify that two certificates with the same CN but different issuers are never mistakenly mapped to the same account.

### Exercise 6 — Proxy Header Spoofing

Simulate a client-sent request containing `X-Client-Cert` without a TLS client certificate. Verify the application does not create an X.509 Authentication from that header alone. Then add a test through a proxy/ingress configured to strip/overwrite untrusted headers.

### Checklist Before Concluding "X.509 Has Been Tested"

- [ ] MockMvc is configured with the **real Spring Security filter chain**, not `addFilters=false`.
- [ ] The certificate is placed properly in an **`X509Certificate[]` array** under the Servlet/Jakarta-compatible attribute.
- [ ] Tests cover a valid subject (200), insufficient permissions (403), missing cert, and non-existent user (authentication failure).
- [ ] Assertions verify principal name, Authentication type, and authorities, not merely status 200.
- [ ] MockMvc scope is clearly distinguished from TLS trust, private-key proof, expiry, revocation, and SAN/issuer policy.
- [ ] For production mTLS, SSL server integration tests require a client cert and verify both handshake success and failure.
- [ ] If terminated at a proxy, tests verify the forwarding trust boundary and block forged certificate headers.
- [ ] No private keys, bearer tokens, session secrets, or unnecessary certificate data are logged or published.
- [ ] Tests use fixtures containing no real user information or production keys.
- [ ] Documentation specifies where TLS terminates, the CA trust policy, and where the application performs principal/authority mapping.

### References

- [Spring Security — X.509 Authentication (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authentication/x509.html)
- [Spring Security — MockMvc Request Post Processors](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/request-post-processors.html)
- [Spring Security — MockMvc Test Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Servlet Pre-Authentication Scenarios](https://docs.spring.io/spring-security/reference/servlet/authentication/preauth.html)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)

**Conclusion:** When testing X.509 with MockMvc, attaching `X509Certificate[]` to `HttpServletRequest` is a controlled way to verify **principal extraction, user lookup, Authentication, and HTTP authorization** in Spring Security. Yet the request attribute only simulates the output of an upstream layer; it is not evidence of an mTLS handshake, truststore validation, possession of a private key, chain validation, or revocation. A complete test suite must combine **MockMvc for application security** with **SSL/mTLS integration tests for the transport trust boundary**, and also test proxy forwarding separately if certificates pass through an edge proxy.
