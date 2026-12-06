# Difference Between Token Verification and Application Password Storage

In a **Spring Web Services (Spring-WS)** application integrated with **Spring Security**, two concepts are easily conflated: **token verification** and **user password verification**. Both can produce a valid `Authentication` inside `SecurityContextHolder`, yet their **inputs, managed secrets, algorithms, lifecycles, and security goals differ**.

- **Password verification** occurs when a user proves they know a long-lived login credential. Systems typically store a *salted, one-way hash with a work factor*, such as bcrypt, Argon2, scrypt, or PBKDF2; on login, `PasswordEncoder.matches(rawPassword, storedHash)` verifies the password.
- **Access token verification** occurs when a client already obtained a short-lived credential from a valid issuer and sends it to the SOAP service. The Resource Server verifies the **JWT signature, issuer, audience, timestamps, and policy**, or uses **introspection** for opaque tokens. **You do not need—and usually must not—compare a token against a user's password hash.**

This lesson belongs to the **Spring Security Integration** chapter of the `SPRING_WEB_SERVICES` module. The context is a **contract-first** SOAP service built with XSD/WSDL, JAXB, `@Endpoint`, and `WebServiceTemplate`, alongside SOAP Faults, interceptors, XML security, WS-Security, TLS/mTLS, certificates, and interoperability testing. A system might use HTTP Bearer tokens at the Servlet layer, WS-Security to protect SOAP messages, passwords to sign in at an Identity Provider or authentication service, and authorization at the business layer. **These are complementary layers, not automatic substitutes for one another.**

Examples target **Java 17+, Spring Security 6+/7 (Servlet), compatible Spring Boot, and Spring-WS 4.x**. Some classes/properties vary across major versions; examples note the APIs used and any assumed application code. Addresses like `example.test`, issuers/audiences, and user records are illustrative only, not production configuration.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how **authentication, token verification, password hashing, and authorization** differ.
2. Distinguish a **parsed JWT** from a **verified and validated JWT**; understand `JwtDecoder`, JWKS, `iss`, `aud`, `exp`, `nbf`, `scope`, and `kid`.
3. Describe **opaque token verification via introspection** and its trade-offs when revocation is needed.
4. Design a `SecurityFilterChain` for HTTP SOAP endpoints without confusing URL authorization with SOAP operation authorization.
5. Use `PasswordEncoder`/`DelegatingPasswordEncoder`/`DaoAuthenticationProvider` properly when managing user passwords.
6. Explain why a password hash cannot decrypt a JWT, and why `WS-Security UsernameToken PasswordDigest` is not equivalent to a bcrypt hash.
7. Distinguish HTTP `Authorization: Bearer`, SOAP `wsse:UsernameToken`, XML Signature, and mTLS.
8. Pass the verified principal to use cases and enforce **per-resource authorization**, avoiding trusting self-declared `buyerId` or `username` values from SOAP callers.
9. Properly distinguish **HTTP 401/403**, SOAP Faults, TLS errors, and Identity Provider responses.
10. Design tests for forged tokens, expired tokens, JWKS rotation, password resets, SOAP authorization, concurrent context isolation, and replay.

## 1. Four Distinct Security Questions

Before configuring Spring, clarify which mechanism answers which question:

| Question | Layer | Examples |
| --- | --- | --- |
| **What are you proving?** | Authentication | Correct password; valid access token; mTLS cert belonging to partner A |
| **Is that proof still trustworthy?** | Verification/validation | JWT signature, issuer, audience, expiry; password hash match |
| **What are you permitted to do?** | Authorization | Principal holds `orders:submit` and may modify this specific order |
| **Can the message be tampered with or eavesdropped?** | Channel/message security | HTTPS, WS-Security signature/encryption |

A verified bearer token carrying `scope=orders.write` **does not prove** the caller may edit every order. A valid password **does not prove** the user may read another tenant's documents. And a SOAP Body signed with a valid X.509 certificate **does not automatically grant authorities** unless the application maps the signer identity to an authorized account/partner.

### 1.1. Two Authentications Often Live in Two Places

~~~mermaid
flowchart LR
    U["User / client"] -->|"Credentials / MFA"| I["Identity Provider / Authentication Service"]
    I -->|"Login succeeds → access token"| U
    U -->|"SOAP HTTP request + Bearer token"| R["Spring Security Resource Server"]
    R -->|"Verified principal/scopes"| E["Spring-WS @Endpoint"]
    E --> A["Application authorization"]
    A --> B["Business service"]
    I -. "Password hash DB or external IdP" .-> H["Credential storage"]
~~~

**Do not make the SOAP Resource Server query the `users.password_hash` table on every request** just to process a JWT issued by an Identity Provider. Conversely, if the application itself provides username/password sign-in, it needs `PasswordEncoder` or a trusted identity provider to verify credentials at login time.

### 1.2. From Evidence to Principal

Both `UsernamePasswordAuthenticationToken` and `JwtAuthenticationToken` implement the `Authentication` interface, yet:

- `UsernamePasswordAuthenticationToken` can begin as an **unauthenticated login attempt** carrying a raw password; an `AuthenticationProvider` verifies it and produces an authenticated result.
- `JwtAuthenticationToken` typically represents a **JWT verified by the Resource Server**, with principal from claims and authorities created by a mapper.
- `BearerTokenAuthentication` can represent an opaque token that passed introspection.
- Principals from X.509 or WS-Security may arrive through other authentication providers/handlers depending on integration.

**Never construct `UsernamePasswordAuthenticationToken.authenticated(...)` from a `username` in the SOAP Body to claim authentication.** Only the layer that **genuinely verified** credentials and trust may produce an authenticated state.

## 2. The Two Most Easily Confused Flows

### 2.1. Password Login Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Login client
    participant F as Spring Security login filter
    participant P as DaoAuthenticationProvider
    participant U as UserDetailsService
    participant DB as User DB
    C->>F: username + raw password over TLS
    F->>P: UsernamePasswordAuthenticationToken
    P->>U: loadUserByUsername(username)
    U->>DB: SELECT password_hash, status, authorities
    DB-->>U: UserDetails / {bcrypt}...
    P->>P: passwordEncoder.matches(raw, stored)
    alt Valid and account active
        P-->>F: Authenticated principal
        F-->>C: Session or token issuance per system design
    else Invalid
        P-->>F: Authentication failure
        F-->>C: Login failure response
    end
~~~

When using an external OAuth2 Authorization Server, password verification happens **at the IdP**, not inside the SOAP service itself. Passwords are generally **not sent on every SOAP operation** when the SOAP endpoint only expects a Bearer access token.

### 2.2. SOAP Call Flow With an Access Token

~~~mermaid
sequenceDiagram
    autonumber
    participant C as SOAP Client
    participant F as Spring Security Filter Chain
    participant V as JWT Decoder / Introspector
    participant E as Spring-WS Endpoint
    participant S as Application service
    C->>F: POST /ws/orders + Authorization Bearer ...
    F->>V: Verify signature/claims or introspect
    alt Token valid
        V-->>F: Principal + authorities
        F->>E: SOAP Envelope via MessageDispatcher
        E->>S: Authorize principal + order resource
        S-->>C: SOAP response
    else Token invalid/expired
        V-->>F: Authentication failure
        F-->>C: HTTP 401, possibly without a SOAP Fault
    end
~~~

In this model, the Resource Server **never receives raw passwords**, never calls `passwordEncoder.matches`, and does not issue tokens itself. It only accepts **short-lived credentials** issued by a trusted issuer and verifies them according to configuration.

## 3. What Is an Access Token and What Is It Not?

### 3.1. JWT: Three Parts, but Decoding Is Not Verifying

A compact JWS JWT typically has the form:

~~~text
base64url(header).base64url(payload).base64url(signature)
~~~

Illustrative **sample payload—NOT a valid token**:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": ["urn:example:orders:soap"],
  "exp": 1893456000,
  "nbf": 1893452400,
  "scope": "orders.read orders.submit",
  "tenant": "tenant-a"
}
~~~

`Base64URL` is **encoding, not encryption**. Anyone holding a JWT bearer token can read its header and payload unless encrypted separately. **Never put passwords, card numbers, private keys, or unnecessary PII into claims.**

All three parts can be split and decoded into JSON **without verifying the signature**. Therefore:

~~~java
// WRONG: Base64-decoding the payload and trusting "sub", "role", "tenant"
// without verifying signature, issuer, audience, or expiry.
String subject = decodeBase64JwtPayload(rawBearerToken).get("sub");
~~~

`decodeBase64JwtPayload` here is an anti-pattern pseudocode. If an attacker edits `"scope":"admin"` and re-encodes the payload, such code could allow privilege escalation. Use only output from a properly configured **verified and validated `JwtDecoder`**.

### 3.2. What Must Be Checked When Verifying a JWT

| Check | Meaning | Do Not Skip |
| --- | --- | --- |
| Signature / JWS algorithm | Token was signed by a trusted issuer/key and unaltered | Never accept `alg=none` or disallowed algorithms |
| `iss` | Exact issuer trusted by the service | Never accept tokens from arbitrary issuers |
| `aud` | Token was issued for **this service** | Never accept tokens meant for another API |
| `exp` | Token has not expired | Enforce time validation with bounded clock skew |
| `nbf` | Token is not being used too early | Same |
| `sub` / client identity | Subject of the token | Never conflate human users with machine clients |
| `scope`/`scp`/roles | Permissions granted by the issuer | Map authorities per policy; never blindly trust arbitrary claims |
| `kid`/JWKS | Select valid public key to verify | Never fetch arbitrary key URLs suggested by the token header |
| `typ`/token use | Expected token type (access token) per profile | Never accept an ID Token as an access token |
| `jti`/revocation | Token ID/state if policy requires | A valid signature does not prove the token wasn't revoked |

**Never read `jwt.header.jku` or `x5u` to fetch keys from a caller-supplied URL.** The JWKS location must come from trusted issuer configuration to prevent SSRF and key confusion. When supporting multiple issuers within an organization, use an **allowlist-backed resolver** with per-issuer signers/validation policies; never dynamically trust any issuer from an untrusted claim.

### 3.3. JWT Signatures vs. Password Hashes

A JWT signature is typically a **MAC or asymmetric signature** verified with a cryptographic key, fast enough for every request. Password hashing is a **slow salted KDF/hash with a work factor** designed for low-entropy human passwords, defending against offline guessing if the database leaks. Using bcrypt to "verify a JWT" is the wrong model; using raw SHA-256 instead of bcrypt/Argon2 to "store passwords" is also the wrong model.

### 3.4. A Stolen Token Can Still Be Reused

Bearer tokens follow a fundamental property: **whoever holds the token can use it** unless constrained further. A valid signature does not stop replay prior to `exp`. Defenses include TLS, short TTLs, minimal audiences, never logging tokens, secure storage, revocation/introspection when needed, and sender-constrained tokens (mTLS-bound/DPoP) where supported by the profile. Never assume the mere presence of `jti` means one-time use is enforced.


## 4. JWT Validation vs. Opaque Token Introspection

### 4.1. Locally Verified JWT

Spring Security Resource Server uses `JwtDecoder` (typically Nimbus) to validate signatures and claims. With properly configured issuer/JWKS settings, the service verifies tokens **locally** on each request (using fetched/cached public keys) without calling the IdP per token.

Pros: low latency and reduced runtime coupling to the IdP. Cons: an unexpired JWT may remain valid even if the account is locked or the token is revoked, unless paired with revocation checks, short TTLs, back-channel logout, or sender constraints. Public key rotation requires JWKS caching/refresh and transition policies.

### 4.2. Introspected Opaque Tokens

An opaque token is typically an unpredictable string whose content **cannot be interpreted at the Resource Server**. The Resource Server sends the token to the **IdP's introspection endpoint** over HTTPS using protected client credentials, receiving fields such as `active`, `sub`, `scope`, and `exp` per RFC 7662 and policy.

~~~text
Bearer <opaque-token>
        │
        ▼
Resource Server → HTTPS introspection → Authorization Server
                          │
                          ▼
                  active, subject, scope
~~~

Pros: the token authority can report **active/revoked** status at introspection time. Cons: latency, availability coupling, rate limits, and managing introspection client secrets; caching introspection results improves performance at the cost of a revocation propagation window. **Never** send opaque tokens to arbitrary IdP endpoints—only to the trusted configured URI.

### 4.3. Comparison Table

| Criterion | Locally Verified JWT | Opaque Token Introspection | PasswordEncoder |
| --- | --- | --- | --- |
| Input | Signed access JWT | Opaque bearer credential | User's raw password |
| Verification | Signature/claims/JWKS | Authorization Server `active` + metadata | `matches(raw, storedHash)` |
| Trust source | Issuer keys + validators | Introspection endpoint + credentials | Password hash store + account state |
| Needs user password DB? | **No** | **No** | Yes if the app manages local credentials |
| Calls IdP per request? | Normally no | Normally yes, unless cached/configured | No; may query user DB |
| Intentionally slow? | No | Network-dependent | Yes, work factor |
| Immediate token revocation? | Needs extra mechanism | Reflects introspection state/cache | Not applicable |
| Suitable for SOAP HTTP bearer? | Yes | Yes | Never used to verify bearer tokens |
| Client-side storage | Temporary access token | Temporary access token | Passwords must not be arbitrarily cached |

**Note:** Spring Security supports introspection **even for JWT-formatted tokens** when policy requires centralized status checks. How a token is *verified* is an independent design choice from whether the token happens to parse as a JWT.

## 5. Spring Security Resource Server Protecting HTTP SOAP Endpoints

Because Spring-WS on Servlet receives HTTP at `MessageDispatcherServlet`, Spring Security's `FilterChainProxy` can authenticate bearer tokens **before the request reaches the SOAP dispatcher**. `SecurityFilterChain` inspects HTTP paths/methods/headers and does not know which operation sits inside the SOAP Body.

### 5.1. Dependencies and Issuer/Audience Configuration

For Spring Boot compatible with Spring Security 6+/7, include the relevant starters/modules:

~~~text
spring-boot-starter-webservices
spring-boot-starter-security
spring-boot-starter-oauth2-resource-server
~~~

These lines are **dependency names**, not a complete Gradle/Maven build file. For JWT validation, Spring Security requires resource-server and JOSE/JWT support (the Boot starter typically pulls in the matching dependencies). Example `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test
          audiences:
            - urn:example:orders:soap
~~~

`issuer-uri` must match the `iss` claim; `audiences` restricts accepted tokens to this SOAP API. Spring Security documentation confirms `issuer-uri` configures issuer and timestamp validation, while audience validation should be configured explicitly when required. If the service cannot reach IdP metadata at startup, configure **both** an approved `issuer-uri` and `jwk-set-uri` to avoid startup discovery coupling; never drop issuer validation just because a JWKS URI is set.

**The URLs above are placeholders only**; never place issuer signing secrets or private keys into the Resource Server. With asymmetric JWTs, the Resource Server uses **public keys** from JWKS while private signing keys stay at the Authorization Server/HSM.

### 5.2. SecurityFilterChain Scoped to /ws/**

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class SoapHttpSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain soapApiChain(HttpSecurity http)
            throws Exception {

        http.securityMatcher("/ws/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable());

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
~~~

**Example assumptions:** the app exposes a **stateless bearer-only SOAP API**, without browser cookie/session authentication on `/ws/**`; under those conditions, disabling CSRF **within this chain** can be appropriate. **Never copy `csrf.disable()` across an entire application** that also serves browser logins/cookies. If public WSDL GET access is needed, create a **matcher for that exact path and HTTP method**, rather than opening all of `/ws/**`.

`http.securityMatcher("/ws/**")` must align with the **actual servlet mapping** (e.g., `/ws/*`). If the SOAP servlet is mounted at `/soap/*` or `/services/*`, adjust the chain accordingly. When multiple filter chains exist, check `@Order` precedence so requests do not slip into another chain.

### 5.3. HTTP Authorization Header vs. SOAP Header

A SOAP HTTP call may look like:

~~~http
POST /ws/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer <ACCESS_TOKEN>
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:SubmitOrder"
~~~

The token resides in the **HTTP header**; the SOAP Body contains contract-first XML and may have its own SOAP Headers. Spring Security Resource Server reads bearer tokens from the HTTP request by default; it **does not automatically extract `<wsse:BinarySecurityToken>` or `<ord:AccessToken>` from SOAP XML**. If a partner only supports WS-Security Headers, use a dedicated integration (section 10).

Never pass access tokens in URL query strings: they leak via logs, browser history, referrers, and tracing. Even over HTTPS, strip tokens from HTTP access logs, observability, exception diagnostics, and test snapshots.

### 5.4. Token Authorities Are Usually Not ROLE_

Spring Security typically maps JWT `scope`/`scp` claims into `SCOPE_`-prefixed authorities, e.g., `orders.submit` → `SCOPE_orders.submit`. **Do not blindly check `hasRole("ADMIN")`** if the real access token only carries `scope` unless a trusted converter maps roles:

~~~java
// URL-based rule; DOES NOT distinguish two SOAP operations sharing /ws/orders:
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/ws/**")
    .hasAuthority("SCOPE_orders.submit"));
~~~

This line only illustrates syntax; if both `GetOrder` and `SubmitOrder` share that URL, applying one scope rule across all operations breaks permissions. The main configuration in section 5.2 requires only a valid bearer token at HTTP, deferring per-operation authorization to the **service layer** in section 6.

### 5.5. Authentication State Once a JWT Is Accepted

Once the bearer filter completes, `SecurityContextHolder` contains an `Authentication` (such as `JwtAuthenticationToken`). `@Endpoint` can read `SecurityContextHolder.getContext().getAuthentication()`, or preferably pass identity/authorities into the application service. **Never build an `Authentication` from a `callerId` field inside the Body.** Distinguish user tokens from **client credentials tokens** representing a service/machine; `sub` and `client_id` carry different semantics depending on the issuer profile.

## 6. One SOAP URL With Multiple Operations: Authorization Must Go Deeper

A document/literal WSDL endpoint commonly handles multiple SOAP operations at a single HTTP URL:

~~~text
POST /ws/orders
  Body root {urn:example:orders:v1}GetOrderRequest

POST /ws/orders
  Body root {urn:example:orders:v1}SubmitOrderRequest

POST /ws/orders
  Body root {urn:example:orders:v1}CancelOrderRequest
~~~

`SecurityFilterChain.requestMatchers("/ws/orders")` sees **the exact same path** for all three requests. **It does not inspect the payload QName** or `wsa:Action`/SOAPAction to infer operation permissions; never mistake a filter-level authorization rule for per-method authorization inside `@Endpoint`.

### 6.1. Separating Edge Authentication From Service Authorization

~~~mermaid
flowchart TD
    A["HTTP Authorization Bearer"] --> B["Resource Server: JWT/opaque verification"]
    B --> C{"Valid principal?"}
    C -- "No" --> X["HTTP 401 / 403 by cause"]
    C -- "Yes" --> D["Spring-WS @PayloadRoot + JAXB"]
    D --> E["Application service + @PreAuthorize"]
    E --> F{"Scope and resource access?"}
    F -- "No" --> Y["AccessDenied → status/Fault per contract"]
    F -- "Yes" --> G["Order business logic"]
~~~

A clean design assigns distinct scopes:

| Operation | Required Authority | Additional Data Access Check |
| --- | --- | --- |
| `GetOrder` | `SCOPE_orders.read` | Order belongs to the principal's tenant |
| `SubmitOrder` | `SCOPE_orders.submit` | Client is permitted to place orders for this buyer |
| `CancelOrder` | `SCOPE_orders.cancel` | Order is cancelable and within caller's scope |

### 6.2. Example Method-Level Authorization

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final OrderRepository repository;
    private final OrderOwnershipPolicy ownership;

    public OrderApplicationService(
            OrderRepository repository,
            OrderOwnershipPolicy ownership) {
        this.repository = repository;
        this.ownership = ownership;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderResult getOrder(
            String orderId, CallerIdentity caller) {

        // Check authorization on the specific resource,
        // not merely on the broad scope.
        if (!ownership.canRead(caller, orderId)) {
            throw new OrderAccessDeniedException();
        }

        return repository.findVisibleOrder(orderId, caller.tenantId());
    }
}
~~~

`OrderRepository`, `OrderOwnershipPolicy`, `OrderResult`, `CallerIdentity`, and `OrderAccessDeniedException` are **assumed application types**. Enable `@EnableMethodSecurity` in configuration (and handle proxies/self-invocation properly) so `@PreAuthorize` actually enforces checks. Calls from `@Endpoint` should go through the **Spring bean proxy**; calling an annotated method on `this` inside the same class typically bypasses Spring AOP method-security advice.

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodAuthorizationConfig {}
~~~

**Never construct `CallerIdentity` from `request.getBuyerId()` without verifying against the authenticated principal.** Identity must originate from the verifier-created `Authentication` with a trusted issuer/tenant/client identity, validated by an application mapper.

### 6.3. Principal and Resource Access

A JWT claim `tenant=tenant-a` is signed by the issuer, yet trusting that claim still depends on **issuer identity and policy**. In multi-tenant environments, never let callers alter authorization by changing a tenant field in the XML Body. Authorization may also require DB checks for entity ownership, principal status, or time-varying entitlements; a valid token signature does not eliminate those checks.

### 6.4. Using @Endpoint and SOAP Faults

`@Endpoint` can catch `AccessDeniedException` or let Spring Security/WS exception handling translate it per configuration. Never assume Spring Security's Servlet `AccessDeniedHandler` automatically converts every exception thrown inside a SOAP business service into a typed SOAP Fault: `ExceptionTranslationFilter` handles only authentication/authorization exceptions passing through the Servlet filter chain within its scope; Spring-WS has its own exception resolvers/interceptors.

Define a **safe error contract**, such as `ORDER_ACCESS_DENIED` inside the SOAP Fault Detail once execution reaches the business layer. Never disclose "order exists but belongs to another tenant" if policy requires hiding existence; returning the same code for not-found and forbidden prevents resource enumeration.


## 7. Password Storage in the Application: Never Store a "Token Hash"

If the application itself **implements password-based login**, the baseline rule is **never store raw passwords** and **never store them in reversible form** merely for verification convenience. Spring Security's `PasswordEncoder` computes a **one-way** value used to check passwords during sign-in.

### 7.1. Why Must You Use a Slow, Salted Algorithm?

User-chosen passwords typically have far lower entropy than a random 256-bit key. If an attacker obtains the `users` table, they can test billions of common passwords if the app used plain `SHA-256(password)`. Thus:

- **Per-password random salt** ensures identical passwords yield different hashes and defeats rainbow tables.
- **Adaptive work factor** (cost/time/memory) makes every guess computationally expensive.
- **One-way password verification** enables `matches` without ever decrypting passwords.
- **Version/algorithm metadata** supports upgrading bcrypt → Argon2/scrypt and increasing work factors.

BCrypt, Argon2id, scrypt, and PBKDF2 have different deployment characteristics; choose based on threat model, library support, and CPU/memory benchmarks. Spring Security recommends tuning the work factor to your hardware (docs illustrate roughly a one-second verification target as a tuning benchmark, not a mandatory SLA for every login). Avoid setting cost so high that logins become a DoS vector, or leaving it permanently low.

### 7.2. What Does the Database Hash Look Like?

**Illustrative** value from `DelegatingPasswordEncoder`:

~~~text
{bcrypt}$2a$10$dXJ3SW6G7P50lGmMkkmwe.20cQQubK3.HZWzG3YB1tlRy.fqvM/BG
~~~

The `{bcrypt}` prefix tells the encoder which strategy to apply; the embedded bcrypt string encodes salt, cost, and hash. This value is not a JWT, not a session cookie, not an access token, and **must never be sent to clients**. A database table might store:

~~~sql
CREATE TABLE app_user (
    id           VARCHAR(64) PRIMARY KEY,
    login_name   VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(512) NOT NULL,
    enabled      BOOLEAN NOT NULL,
    password_updated_at TIMESTAMP NOT NULL
);
~~~

This is an **illustrative schema**; add audit/password-reset/lockout columns and proper indices/constraints for a real DB. Usernames can also be sensitive; never log plaintext passwords or full hashes in SQL error messages.

### 7.3. Using PasswordEncoder Correctly

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;

@Configuration(proxyBeanMethods = false)
public class PasswordStorageConfig {
    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }
}
~~~

When registering a user:

~~~java
// Service fragment; never hard-code raw passwords in source code.
String encoded = passwordEncoder.encode(command.rawPassword());
userRepository.saveNewAccount(
    command.loginName(),
    encoded,
    command.otherPublicData());
~~~

When verifying a password:

~~~java
boolean ok = passwordEncoder.matches(
    suppliedRawPassword,
    storedPasswordHash);
~~~

**Never** do this:

~~~java
// WRONG: bcrypt generates a fresh random salt on every encode() call.
boolean ok = passwordEncoder.encode(suppliedRawPassword)
    .equals(storedPasswordHash);
~~~

Encoding the same raw password twice produces two different hashes; `matches` reads the salt/cost from the stored hash and compares using the corresponding algorithm.

### 7.4. Hash != Encryption

| Mechanism | Reversible? | Key Retained | Purpose |
| --- | --- | --- | --- |
| bcrypt/Argon2 password hash | No, by design | No decryption key | Verifies raw password at login |
| AES encryption | Yes, given the key | Symmetric secret key | Protects data that must be recovered |
| JWT JWS signature | Verifies signature/MAC, does not "decrypt token" | Public verify key or shared MAC key | Verifies issuer and integrity |
| JWE encrypted token | Yes, with decryption key | Recipient key | Confidentiality of token payload |
| SOAP XML Encryption | Yes, with recipient key | Recipient private key / symmetric content key | Protects confidentiality of selected SOAP elements |

**Never use reversible AES encryption to store passwords** just to compare them; passwords should be one-way hashed. Conversely, never treat a bcrypt hash as a "decryption key" for a JWE JWT: the two mechanisms have completely different inputs and protocols.

### 7.5. Upgrading Work Factor / Algorithm

Upon successful login, you can check `passwordEncoder.upgradeEncoding(storedHash)` and **rehash the raw password the user just supplied** before saving via a safe update mechanism. You cannot "upgrade" an old bcrypt hash into a new Argon2 hash without the raw password: hashing is one-way.

Protect migration updates against login concurrency using account versioning or compare-and-swap when updating `password_hash`, so a concurrent login never overwrites a newer password reset. If legacy hashes lack a `{id}` prefix, design an explicit migration rather than enabling `NoOpPasswordEncoder` by default to "fix errors."

### 7.6. Password Change/Reset Does Not Automatically Revoke Tokens

When a user changes their password or their account is locked:

- The password hash store must update/disable the entry and block **future password logins**.
- **Already-issued JWT access tokens** can remain valid until `exp` if the Resource Server verifies purely locally, unless you enforce revocation/session-version/user-state checks.
- User refresh tokens/sessions require an explicit revocation policy.
- Opaque introspection can promptly report `active=false` when managed by the IdP.
- For compromise incidents, establish procedures to terminate sessions, rotate relevant credentials, audit, rate limit, and enforce MFA per risk.

**Changing a password does not make an already-signed JWT fail signature verification.** This clearly illustrates why password storage and token validation follow two distinct lifecycles.

## 8. DaoAuthenticationProvider: Verifying Passwords When an Actual Login Occurs

`DaoAuthenticationProvider` uses `UserDetailsService` to load an account and `PasswordEncoder` to check the password. It participates in username/password sign-in, **not as a replacement** for `JwtDecoder` in a resource server.

### 8.1. Reading the Account and Stored Hash

~~~java
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.stereotype.Service;

@Service
public class DatabaseUserDetailsService implements UserDetailsService {

    private final AccountRepository accounts;

    public DatabaseUserDetailsService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Override
    public UserDetails loadUserByUsername(String username) {
        Account account = accounts.findByLoginName(username)
            .orElseThrow(() ->
                new UsernameNotFoundException("Invalid credentials"));

        return User.withUsername(account.loginName())
            .password(account.passwordHash()) // Already encoded in DB
            .authorities(account.authorities())
            .disabled(!account.enabled())
            .build();
    }
}
~~~

`AccountRepository` and `Account` are assumed application types; properly map account locking/expiry/password freshness, null handling, and persistence constraints. `UserDetails.password` here is the **hash**, not a raw password; never copy it into DTOs returned to SOAP clients.

### 8.2. Registering DaoAuthenticationProvider

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.password.PasswordEncoder;

@Configuration(proxyBeanMethods = false)
public class PasswordLoginProviderConfig {

    @Bean
    DaoAuthenticationProvider daoAuthenticationProvider(
            UserDetailsService users,
            PasswordEncoder encoder) {
        DaoAuthenticationProvider provider =
            new DaoAuthenticationProvider(users);
        provider.setPasswordEncoder(encoder);
        return provider;
    }
}
~~~

The constructor taking `UserDetailsService` targets Spring Security 6+/7. Whether this bean is used by an `AuthenticationManager`/login filter depends on application wiring. **Creating this bean alone does not create a SOAP login operation or an OAuth2 Authorization Server.**

Spring Security's `DaoAuthenticationProvider` also enforces account state flags and mitigates timing side channels around username existence. If implementing a custom authentication provider, avoid leaking account existence via error messages or response timing differences.

### 8.3. Why Not Run PasswordEncoder on Every SOAP Call?

Password hashing is **intentionally slow**. If every SOAP request loaded the account and ran bcrypt/Argon2 `matches` even when the caller already holds a short-lived access token, the app would waste CPU, widen DoS exposure, expand password exposure paths, and blur responsibility boundaries.

The standard pattern is:

~~~text
User authenticates once with password + MFA
      ↓
IdP/session issuer creates short-lived credential
      ↓
SOAP calls carry bearer token over HTTPS
      ↓
Resource Server validates token + authorizes operation
      ↓
Password database is NOT queried for each SOAP call
~~~

Exception: legacy SOAP contracts that **genuinely carry per-message credentials** (e.g., WS-Security UsernameToken or HTTP Basic) may require verifying the shared secret/password per call under their profile. That is a **different protocol decision**, not how a JWT Resource Server operates.

### 8.4. Defending the Login Flow Against Attacks

- Mandate TLS; never accept credentials over plaintext HTTP.
- Enforce rate limits, backoff, and credential-stuffing protections.
- Use MFA/passwordless where appropriate for users and risk.
- Ensure password reset tokens have high entropy, short TTLs, single-use semantics, and hashed/protected server-side state.
- Never log raw passwords, password hashes, or `SecurityContext` credentials.
- Never publicly report "username exists, wrong password" when preventing account enumeration.
- Tune `PasswordEncoder` work factors for capacity; avoid measurable timing differences between existing and nonexistent accounts in custom code.
- Clear raw credentials from memory where feasible after login; never keep `String rawPassword` in singleton fields.

## 9. Direct Comparison: Token Verification vs. Password Storage

| Question | Token Verification | Password Storage / Check |
| --- | --- | --- |
| Who issues the credential? | Authorization Server / IdP issues access tokens | User picks password / IdP provisions secret |
| When does it run? | **Every API call** with a bearer token (or per cache policy) | Login / password change / reset |
| Input seen by server | Short-lived access token | Raw password at login; hash stored in DB |
| Spring components | `BearerTokenAuthenticationFilter`, `JwtDecoder`, `OpaqueTokenIntrospector` | `DaoAuthenticationProvider`, `UserDetailsService`, `PasswordEncoder` |
| Algorithm | Public-key signature/MAC or introspection | Bcrypt / Argon2 / scrypt / PBKDF2 |
| Secrets needed at SOAP service? | Public JWKS keys, trusted issuer config, or introspection client secret | None if the SOAP service is solely a Resource Server |
| Salted with a work factor? | Not like a password hash | Yes, intentionally slow |
| Expiry checks | `exp`/`nbf` or introspection state | Account lock / reset / password-age policy |
| Scope handling | Claim/introspection authorities | Authorities loaded from account DB after login |
| Revocation behavior | JWT requires extra controls; opaque introspection reflects active state | Changing hash blocks future logins, does not auto-revoke access tokens |
| Sent inside SOAP Body? | Should not be; HTTP `Authorization` per resource server | Should not be on every call; protocol exceptions follow dedicated policy |
| Stored on server | JWT usually not stored; optional denylist | Store `password_hash`, never raw password |
| Primary tests | Signature/issuer/audience/time/roles/rotation | `matches`/salt/upgrade/login abuse |

### 9.1. Three Common but Wrong Conclusions

**Mistake 1:** "The Resource Server reads a JWT and runs bcrypt to compare the token against the password hash." False; the token is an **issuer-signed credential**, not a user password.

**Mistake 2:** "A JWT with `sub=user-42` proves user-42's password was just checked." False; a JWT only proves the issuer minted claims/authorizations according to its own flow. With the client credentials grant, the token represents a machine rather than a human user, with no user password involved.

**Mistake 3:** "When a user changes their password, all JWTs immediately become invalid." Not automatically; you need a token revocation strategy or issuer session state, because changing a password cannot alter the signature of an already-issued JWT.

### 9.2. Wrong Security Boundaries Lead to Broken Architecture

A SOAP server accepting JWTs from partner A **should not** demand access to partner A's database of user password hashes. Doing so spreads credential data across systems, enlarges blast radius, and breaks the trust model. The server needs only **issuer/keys or introspection**, then maps the principal/permissions to its own domain authorization.

Conversely, an internal login service **should not** decode a JWT to verify a username/password when the user is submitting a raw password: JWT validation does not replace password hashing.


## 10. WS-Security UsernameToken: Where SOAP Differs

In enterprise SOAP integrations, some partners do not send HTTP bearer tokens, instead sending `wsse:Security` and `wsse:UsernameToken`. This is the **separate WS-Security protocol**. Carefully distinguish `PasswordText`, `PasswordDigest`, BCrypt, and JWT.

### 10.1. Two Different Credential Locations

**HTTP Bearer token:**

~~~http
POST /ws/orders HTTP/1.1
Authorization: Bearer <ACCESS_TOKEN>
Content-Type: application/soap+xml
~~~

**SOAP WS-Security UsernameToken:**

~~~xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
  <wsse:Security>
    <wsse:UsernameToken>
      <wsse:Username>partner-a</wsse:Username>
      <wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">REDACTED</wsse:Password>
    </wsse:UsernameToken>
  </wsse:Security>
</soap:Header>
~~~

This is a SOAP Header **fragment**, not a full Envelope. `REDACTED` indicates where credentials must be scrubbed in docs/logs; production requires HTTPS and appropriate security policies. `UsernameToken` does not issue an OAuth2 access token, and Spring Security `oauth2ResourceServer(jwt())` **does not read** `wsse:UsernameToken` from SOAP XML.

### 10.2. PasswordText Is Not a Password Hash

`wsse:PasswordText` can carry a **plain password** or a **password-equivalent** per the UsernameToken Profile. However, the protocol allowing a "password-equivalent" value does not mean you should hand out **database password hashes** to partners. If a hash used directly as a shared secret leaks, an attacker can authenticate directly with it without ever cracking the raw password—it becomes a **bearer-equivalent credential**.

If a service accepts raw passwords via `PasswordText`, the app can design custom validation to extract the raw credential and check `PasswordEncoder.matches(raw, storedHash)`, **provided** the WSS4J callback/`AuthenticationProvider` genuinely supports that flow. Do not assume a default callback handler integrates BCrypt automatically just because Spring Security has `PasswordEncoder`.

### 10.3. PasswordDigest per WS-Security UsernameToken Profile

WS-Security UsernameToken Profile 1.1.1 defines `PasswordDigest` as:

\[
\mathrm{PasswordDigest}=\mathrm{Base64}\Bigl(\mathrm{SHA1}(\mathrm{NonceBytes}\,\Vert\,\mathrm{CreatedUTF8}\,\Vert\,\mathrm{PasswordUTF8})\Bigr)
\]

Here `NonceBytes` are the Base64-decoded bytes of `wsse:Nonce`, `CreatedUTF8` is the UTF-8-encoded timestamp string, and `PasswordUTF8` is the agreed raw shared password **or password-equivalent secret**. `Nonce` and `Created` enable replay checks when the receiver validates timestamp freshness and maintains a nonce cache. **SHA-1 in this legacy formula is not a recommended algorithm for storing passwords in a database.**

Example digest fragment (**illustrative values only**):

~~~xml
<wsse:UsernameToken
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
  <wsse:Username>partner-a</wsse:Username>
  <wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">BASE64_DIGEST_EXAMPLE</wsse:Password>
  <wsse:Nonce>BASE64_NONCE_EXAMPLE</wsse:Nonce>
  <wsu:Created>2030-01-01T00:00:00Z</wsu:Created>
</wsse:UsernameToken>
~~~

### 10.4. Why Can't a Bcrypt Hash Verify PasswordDigest?

Suppose a client knows the **raw password** `correct-horse-...` and computes a digest from that raw secret. The server stores only:

~~~text
{bcrypt}$2a$12$...salt+hash...
~~~

Because BCrypt **cannot be reversed** back into the raw password, the server cannot recompute `SHA1(nonce+created+rawPassword)` from the bcrypt hash alone under the standard formula. The two transformations are incompatible:

~~~text
Stored DB:
  bcrypt(rawPassword, randomSalt, cost)

Incoming WS-Security:
  Base64(SHA1(nonceBytes || createdBytes || rawPassword))

No general inverse exists:
  rawPassword = inverseBcrypt(storedHash)
~~~

A protocol could **explicitly agree** to use a password-equivalent secret to compute the digest, requiring both sides to know the **same shared secret**; however, handing out a user's database login hash to the client turns that hash into a **reusable secret**, undermining user password protection. Never "fix" this by sharing `users.password_hash` with partners or storing plaintext/reversible user passwords merely to satisfy a legacy WS-Security PasswordDigest profile.

**Preferred design directions:** OAuth2 Bearer tokens over HTTPS at the HTTP layer; WS-Security X.509 signatures / mTLS identity if message-level security is needed; or **separate technical machine credentials** managed by a secret manager with rotation, never shared with human login passwords. If PasswordDigest is unavoidable, evaluate threat model/replay/cache/secret distribution and verify callback handler capabilities.

### 10.5. Wss4jSecurityInterceptor Is Not JwtDecoder

A `Wss4jSecurityInterceptor` may be configured as:

~~~java
// Illustrative fragment; callback must be implemented/configured properly.
Wss4jSecurityInterceptor wss = new Wss4jSecurityInterceptor();
wss.setValidationActions("UsernameToken");
wss.setValidationCallbackHandler(usernameTokenCallbackHandler);
~~~

`usernameTokenCallbackHandler` is an **application-chosen bean/handler matching the protocol and password type**, not a built-in API name; you still need proper imports, WSS4J version alignment, nonce/time/replay checks, and Spring-WS endpoint registration. Successfully verifying a UsernameToken **does not automatically place** an `Authentication` into `SecurityContextHolder` across all configurations. To drive Spring Security authorization, map the verified WS-Security principal into a trusted Spring `Authentication` via a verified integration—never pull an unverified username from the Header and mark it authenticated.

### 10.6. Do Not Arbitrarily Mix JWT and UsernameToken

A SOAP request may carry both an HTTP Bearer token and a WS-Security UsernameToken/X.509 token. If policy only requires bearer, do not "tack on a password" out of gut instinct for extra security. If policy **requires both**, define:

- Whether the principals from both credentials must match the same tenant/partner.
- Which credential establishes primary identity and which provides integrity/confidentiality.
- That conflicting identities must be **rejected**, never arbitrarily resolved by picking whichever grants higher privileges.
- Separate lifetimes, revocation, and rotation per mechanism.
- Error contracts that never expose raw credentials/tokens or internal verification details.

## 11. Certificate Authentication, WS-Security, and Authorization Scope

A SOAP partner might use:

| Mechanism | Input | Verifier | Best Fit |
| --- | --- | --- | --- |
| HTTP bearer JWT | HTTP Authorization header | Spring Security `JwtDecoder` | OAuth2 Resource Server |
| HTTP bearer opaque | HTTP Authorization header | Spring Security introspection | Centralized revocation/state |
| HTTP Basic | HTTP Authorization Basic | HTTP authentication provider | Legacy per-request credential; TLS mandatory |
| WS-Security UsernameToken | SOAP Header | WSS4J validator/handler | Legacy SOAP contract |
| WS-Security X.509 Signature | SOAP Security Header + signed XML | WSS4J + certificate trust | End-to-end message integrity/authentication |
| TLS client certificate | TLS handshake | TLS stack / Spring X.509 integration if configured | Transport-layer partner/device identity |
| Spring form login/session | Cookie / Servlet session | Spring Security login/session | Browser-oriented applications |

**Every verifier must produce an identity with clear provenance.** Identical username strings do not mean two mechanisms verified the same thing. An mTLS cert identity may represent an **organization** or machine, while a JWT `sub` represents an authorized user. Never map either to `ROLE_ADMIN` solely from a name declared in XML.

### 11.1. Transport Authentication Does Not Equal End-to-End Message Integrity

TLS/mTLS protects the channel between TLS termination endpoints. If SOAP messages pass through a gateway, you may need WS-Security XML Signature to protect Body/Headers across multiple hops. Conversely, an XML Signature on the Body does not protect the HTTP Authorization Header; JWT and WS-Security are **two independent credentials** that must each be verified per policy.

### 11.2. Authorization Always Belongs to the Application

Even after party B verifies partner A's X.509 signature or an IdP-issued JWT, policy checks are still needed:

~~~text
Signer/client: partner-a
SOAP operation: SubmitOrder
Body.buyerId: BUYER-42

Question: is partner-a allowed to place orders on behalf of BUYER-42?
Answer: look up policy/entitlement/contract and trusted data
~~~

Never grant permissions solely from `wsu:Id`, `wsa:MessageID`, `SOAPAction`, or `buyerId`; those fields serve SOAP protocol/correlation or business payloads, not verified credentials.

### 11.3. XSD Validation Is Not Authentication

XSD can enforce that `buyerId` matches a regex and `amount` is positive. Yet an attacker can still craft schema-valid XML. JWT verification/WS-Security authenticates the caller/message; XSD validation checks **data shape**; authorization checks **permission to act**; business rules check **domain invariants**. All required steps must run per contract.

## 12. SecurityContextHolder, Multithreading, and Asynchronous Processing

### 12.1. SecurityContext Is Per-Request, Not Singleton State

In standard Servlet flows, Spring Security binds `SecurityContext` to the request/thread via `SecurityContextHolder`, cleaning it up via filter lifecycle when the request ends. **Never** store `Authentication currentCaller` in a mutable field on a singleton `@Endpoint` or application service, because two concurrent SOAP requests will mix identities.

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

public CallerIdentity currentCaller() {
    Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();

    if (auth == null || !auth.isAuthenticated()) {
        throw new MissingCallerException();
    }

    return verifiedCallerMapper.map(auth);
}
~~~

`CallerIdentity`, `MissingCallerException`, and `verifiedCallerMapper` are assumed application types/beans. **Never** treat `auth.isAuthenticated()` alone as sufficient: an `AnonymousAuthenticationToken` can technically return `true`. Verify principal type/method, trusted issuer, authorities, and scopes per policy. If anonymous authentication is enabled, use matchers/`AuthenticationTrustResolver` or handle anonymous tokens safely in the caller mapper.

### 12.2. Async Tasks Do Not Inherit ThreadLocal Identity Automatically

~~~text
Servlet thread A:
  SecurityContext(user-A)
  ↓ invokes @Async / ExecutorService
Worker thread B:
  SecurityContext may be empty, wrong, or stale
~~~

When a SOAP call spawns a background job, persist **immutable, minimal fields** identifying the authenticated caller in the durable job record, or use a properly configured `DelegatingSecurityContextExecutor`/framework propagation. **Never push raw bearer tokens, raw passwords, or private keys into queues** just to "preserve login state." Inside the worker, re-verify authorization against the durable identity and current state, especially if execution occurs after token expiration.

### 12.3. Never Put Credentials Into MDC or Metrics

Correlation IDs, `wsa:MessageID`, and business `requestId` values assist tracing, but they are not secrets. Access tokens, compact JWT strings, passwords/hashes, UsernameTokens, WS-Security ciphertexts/signatures, and TLS private keys must never appear as metric labels or MDC entries, where dashboards and log exports expose them. When tracing SOAP requests, store only a **dedicated one-way telemetry token fingerprint** if policy permits—never a reusable credential.

### 12.4. Concurrent Requests and Trust Context

Two concurrent requests A and B hitting the same `WebServiceTemplate` or `@Endpoint` can belong to two different tenants. Every custom interceptor, callback handler, user mapper, and `SecurityContextHolderStrategy` must avoid shared mutable `currentTenant` state. Never call `SecurityContextHolder.setStrategyName(MODE_GLOBAL)` to "simplify" multithreading: a global context leaks identities across requests.


## 13. How Do HTTP 401/403, SOAP Faults, and TLS Errors Differ?

In SOAP integrations, **do not assume every error returns a `<soap:Fault>`**. When a request is rejected by a Spring Security HTTP filter **before** reaching `MessageDispatcherServlet`, the server typically responds with an HTTP status from its security entry point/handler and **builds no SOAP Envelope**.

### 13.1. Failure Matrix by Layer

| Scenario | Where Detected | What the Client Typically Sees |
| --- | --- | --- |
| Missing bearer token on protected URL | Spring Security authentication entry point | HTTP `401 Unauthorized`; likely no SOAP Fault |
| Forged JWT signature or wrong issuer | `JwtDecoder` / resource server filter | HTTP 401 |
| JWT past `exp` or before `nbf` | JWT validator | HTTP 401 |
| JWT `aud` does not match SOAP API | Audience validator | HTTP 401 |
| Valid token lacking scope for HTTP path | Web authorization filter | HTTP `403 Forbidden` |
| Opaque token `active=false` | Introspection provider | HTTP 401 |
| Introspection timeout / IdP unreachable | Authentication infrastructure | 5xx/transport error per config; **do not treat** as invalid credentials |
| HTTP mTLS handshake failure | TLS stack | Connection failure **before SOAP** |
| Invalid WS-Security UsernameToken | SOAP/WSS4J interceptor | SOAP security Fault or transport error per stack |
| Invalid X.509 XML Signature | WSS4J verifier | SOAP Fault / security error |
| Schema-valid SOAP Body, `buyerId` in wrong tenant | Business authorization | Typed SOAP Fault or policy-specific denial |
| SOAP payload violates XSD | `PayloadValidatingInterceptor` | SOAP Client/Sender Fault if parser/dispatcher reached |
| Backend DB error | Business service | Server/Receiver Fault with generic public reason |
| Server committed, SOAP response lost | Transport post-commit | Timeout; client must query idempotency state |

**401** indicates missing or invalid credentials for the HTTP resource; **403** indicates an authenticated principal denied at HTTP authorization (in typical setups). Not every HTTP 403 stems from Bearer tokens: CSRF filters, IP policies, gateways, or method-level authorization can also produce different statuses. Verify `WWW-Authenticate` headers per OAuth2 Bearer semantics without exposing tokens, keys, or internal security details.

### 13.2. Spring-WS Clients Must Distinguish Two Error Paths

`WebServiceTemplate` throws `SoapFaultClientException` when the server returns a valid SOAP Fault. However, HTTP 401/403 **without a SOAP Envelope** produces transport/client exceptions depending on sender and setup; do not force those into `SubmitOrderResponse(status="AUTH_FAILED")`.

~~~java
// Structural handling only, not a complete implementation:
try {
    Object response = webServiceTemplate.marshalSendAndReceive(
        endpointUri, requestPayload, soapActionCallback);

    return mapSuccess(response);

} catch (SoapFaultClientException ex) {
    // SOAP Fault: inspect faultCode/reason/detail per WSDL.
    throw mapSoapFault(ex);

} catch (WebServiceTransportException ex) {
    // HTTP 401/403/500, proxy, or transport failure:
    // classify safely per provider and status if available.
    throw mapTransportError(ex);

} catch (WebServiceIOException ex) {
    // Socket/timeout: unknown whether the server processed it.
    throw mapUnknownOutcome(ex);
}
~~~

`mapSuccess`/`mapSoapFault`/`mapTransportError`/`mapUnknownOutcome` are assumed application methods. `WebServiceTransportException` and `WebServiceIOException` live in `org.springframework.ws.client`; `SoapFaultClientException` lives in `org.springframework.ws.soap.client`. Check the exact exception types thrown by your message sender, and do not assume `WebServiceIOException` always means timeout—it covers many I/O failures.

### 13.3. Never Return Raw Auth Details in Faults

SOAP Faults / HTTP responses must never include:

- Compact tokens/JWTs, refresh tokens, passwords, or password hashes.
- Private signing keys, private JWKS material, client secrets, or KeyStore passwords.
- Stack traces from `JwtDecoder`/`PasswordEncoder`, JDBC schemas, or internal hostnames.
- Details revealing "account exists, wrong password" when preventing username enumeration.
- Details confirming another party's exact permissions via data existence.

A public fault may carry `UNAUTHORIZED_OPERATION` or `ACCESS_DENIED` plus a correlation ID; reason/detail conform to WSDL/XSD and **do not replace HTTP 401/403** when the error happens before SOAP parsing.

### 13.4. Failed Login vs. Expired Token

A `BadCredentialsException` from a wrong raw password belongs to the **login flow**, typically subject to login rate limits and auditing. A `JwtException` from an expired token belongs to the **Resource Server flow**, typically prompting the client to request/refresh a token from the Authorization Server per OAuth2 policy. **A SOAP server does not accept passwords to "renew" tokens** on a 401 unless a dedicated, secured identity capability was explicitly designed into the contract.

## 14. Threat Model and Real-World Vulnerabilities

### 14.1. Reading Claims Without Verifying the JWT

~~~text
Attacker crafts token:
  header: {"alg":"none"}
  payload: {"sub":"admin","scope":"orders.cancel"}
  signature: none

Application simply Base64-decodes and reads scope → grants access
~~~

The flaw is custom code **failing to verify signatures/allowed algorithms**. Use `JwtDecoder` trusting configured issuers, JWKS, and validators; never let the client pick validation keys or algorithms. Tests must prove tampered claims are rejected.

### 14.2. Accepting a JWT Intended for Another API

A JWT carries a valid signature from `identity.example.test`, yet `aud=["urn:example:billing:api"]`. If the Orders SOAP API checks `iss` and `exp` without checking `aud`, a Billing token is accepted at Orders.

This is **cross-service token substitution**. Mitigation: audience validation plus operation/resource permissions. Spring Boot offers `spring.security.oauth2.resourceserver.jwt.audiences`; never rely solely on `scope` or `sub`.

### 14.3. Updating Only the Password Hash and Forgetting Sessions

A user logs in and obtains a 15-minute JWT; moments later an admin locks the account or resets the password. If the Resource Server verifies JWTs locally without querying revocation/user state, the token remains usable until expiry. When policy demands immediate invalidation, use introspection, denylist/token-version checks, or another revocation mechanism while terminating refresh tokens/sessions. Never turn every request into a bcrypt check as a band-aid for missing revocation policy.

### 14.4. Using Password Hashes as Shared SOAP Credentials

A partner mandates `UsernameToken PasswordDigest`. A developer exports `{bcrypt}$...` from the database and gives it to the partner as a "password equivalent." That turns the stored password hash into a **reusable credential**, amplifying damage if the partner is breached and coupling human login passwords to B2B integrations.

Use dedicated machine credentials with rotation, or switch to certificates/message signatures/OAuth2 per contract; never share login `password_hash` values.

### 14.5. Trusting buyerId in the SOAP Body When the Token Belongs to Another Tenant

SOAP request:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-TENANT-B</ord:orderId>
  <ord:buyerId>TENANT-B</ord:buyerId>
</ord:GetOrderRequest>
~~~

The bearer token belongs to `tenant-a`, yet the application queries by `buyerId` in the Body without reconciling against the principal—classic **broken object-level authorization (BOLA/IDOR)**. Valid XSD and a valid JWT signature **do not fix this**; queries and use cases must filter data by the principal's tenant/entitlements.

### 14.6. Shared ThreadLocal / Field Bugs

A custom interceptor stores `currentUser` in a singleton field:

~~~text
Thread A receives user-A's token → currentUser=user-A
Thread B receives user-B's token → currentUser=user-B
Thread A resumes processing → sees user-B
~~~

This causes **cross-tenant data leaks**. Use request/thread-scoped `SecurityContextHolder` managed by Spring Security or an immutable per-call caller context; never hold per-call principals in mutable interceptor fields.

### 14.7. Shared Token Callbacks or HTTP Senders Leaking Tenants

On a SOAP client, a `WebServiceTemplate` can often be shared once configured, yet custom HTTP clients must never store `Authorization: Bearer <token-current-tenant>` in a mutable default header mutated before concurrent calls. When tokens vary per caller, attach HTTP Authorization via a **thread-safe per-request sender/request context**, or maintain separate clients per credential profile instead of mutating shared config on the hot path.

### 14.8. SSRF and JWKS Discovery

Never read `jku`/`x5u` from an unverified token and open outbound HTTP calls to fetch public keys; an attacker can point to internal services or attacker-controlled JWKS. Trusted IdP issuer/JWKS URLs must be explicitly configured/allowlisted with TLS/hostname validation and key rotation policies. Even when an IdP uses arbitrary `kid` values, the decoder must pick keys strictly from the **trusted JWK set**, never via arbitrary key injection.

### 14.9. Improper Logging and Token Replay

Bearer tokens must never appear in proxy logs, error responses, tracing tags, emails, or screenshots. Because bearer tokens are replayable until expiration, leaking a token **differs from** leaking a database password hash (a password hash requires offline cracking to recover the raw password, whereas an active token is immediately usable). Both are sensitive, yet their incident response scopes differ.

## 15. Test Matrix and Proving System Security

### 15.1. Resource Server JWT Test Cases

| Case | Expectation | What It Proves |
| --- | --- | --- |
| JWT signed by trusted signer, valid `aud`, unexpired | SOAP reaches endpoint | Happy path |
| Missing bearer token | HTTP 401 | Filter runs before SOAP |
| Unsigned token / `alg=none` | 401 | Rejects unsigned tokens |
| Tampered `scope` claim | 401 | Signature integrity |
| Wrong `iss` | 401 | Trusted issuer |
| Wrong `aud` | 401 | Cross-service substitution protection |
| Past `exp` | 401 | Expiry check |
| Future `nbf` | 401 | Not-before check |
| Unknown JWKS `kid` | Reject or refresh trusted JWKS per config | Key selection/rotation |
| Valid issuer key rotation | Passes after cache refresh per policy | Availability/rotation |
| Unmapped `admin` role claim | Does not auto-grant `ROLE_ADMIN` | Authority conversion |
| Read-only scope calls `CancelOrder` | Deny | Operation-level authorization |
| Read scope on wrong tenant | Deny | Object-level authorization |
| User JWT vs. client credentials token | Maps subject vs. client identity accurately | Principal semantics |
| Unexpired yet revoked JWT | Follows published revocation strategy | Avoids assuming local verify = real-time revoke |
| JWKS endpoint timeout | Follows cache/failure policy | Never trusts unknown keys |

### 15.2. Opaque Token and Password Login Test Cases

| Case | Expectation |
| --- | --- |
| Opaque `active=true`, matching scope | Authenticated and authorized |
| Opaque `active=false` | 401 |
| Wrong introspection secret / endpoint failure | Infrastructure failure per policy, not confused with password login |
| Introspection response omits `sub` | Principal mapping policy applied |
| Two users with identical raw passwords | Different bcrypt hashes due to salt |
| `matches` with correct raw password | `true` |
| `matches` with wrong password | `false` |
| `encode(raw).equals(storedHash)` | Never used for comparison |
| Legacy hash needing higher work factor | `upgradeEncoding`/migration after valid login |
| Disabled/locked user | Login rejected |
| Successful password change | Old password rejected; existing tokens follow separate revocation policy |
| Missing account vs. wrong password | No username enumeration via message or timing |
| Repeated login attempts | Rate-limit / credential-stuffing controls engage |

### 15.3. Java Test for PasswordEncoder

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;

class PasswordStorageTest {

    private final PasswordEncoder encoder =
        PasswordEncoderFactories.createDelegatingPasswordEncoder();

    @Test
    void hashIsSaltedAndMatchesRawPassword() {
        String raw = "temporary-test-passphrase";

        String first = encoder.encode(raw);
        String second = encoder.encode(raw);

        assertTrue(encoder.matches(raw, first));
        assertTrue(encoder.matches(raw, second));
        assertFalse(encoder.matches("different", first));
        assertNotEquals(first, second);
        assertTrue(first.startsWith("{bcrypt}"));
    }
}
~~~

This test illustrates the factory behavior documented by Spring Security (the default encoder mapping in the active version). Never hard-code real passwords or use test values as production credentials. Varying hashes do not eliminate the need to benchmark work factors and track migrations.

### 15.4. MockMvc Tests Do Not Replace Cryptographic JWT Tests

`spring-security-test` provides the `jwt()` `RequestPostProcessor` to inject a mock `JwtAuthenticationToken`, useful for testing **authorization**:

~~~java
// Pseudocode: requires spring-security-test and MockMvc/SOAP fixture.
MvcResult result = mockMvc.perform(post("/ws/orders")
        .with(jwt().jwt(jwt -> jwt
            .claim("scope", "orders.read")
            .subject("user-42")))
        .contentType("text/xml")
        .content(validGetOrderSoapEnvelope))
    .andReturn();

// Assert per the policy enforcement point of your test fixture:
// - Successful GetOrder may return HTTP 200 + SOAP response.
// - Rejection at the HTTP filter may return 403.
// - Rejection at the operation/resource service may yield a SOAP Fault.
~~~

**Be careful:** `jwt()` in security tests typically **bypasses real signature/token verification** by injecting a mock authentication. It is great for testing policies, yet **does not prove** the Resource Server validates `iss`/`aud`/`exp`/key rotation. Testing token verification requires real JWTs signed by test keys + `JwtDecoder`, or end-to-end HTTP requests through the actual security filter chain with an explicit test decoder.

In the `jwt()` snippet, `result` only shows how to submit a request with a test principal; **explicit assertions are omitted** because they depend on your `GetOrder` fixture, matchers, and enforcement point. HTTP 403 applies only if the HTTP filter rejects the request; if the filter only checks `authenticated()` and the service checks `SCOPE_orders.read`/resource permissions after SOAP parsing, denial may return a SOAP Fault. Write assertions specific to each branch rather than assuming HTTP 403 for every authorization failure.

### 15.5. Spring-WS Tests Do Not Automatically Run Servlet Security Filters

`MockWebServiceClient` tests `@Endpoint`/SOAP payloads inside the `ApplicationContext` via the Spring-WS test framework, without necessarily traversing the **HTTP Servlet `SecurityFilterChain`**. `MockWebServiceServer` tests client-side `WebServiceTemplate` and does not verify server HTTP bearer auth either. Therefore add **real HTTP integration tests** covering the Spring Security filter chain + `MessageDispatcherServlet` + issuer validation.

~~~mermaid
flowchart LR
    A["Real HTTP SOAP POST"] --> B["Spring Security Filter Chain"]
    B --> C["MessageDispatcherServlet"]
    C --> D["Spring-WS @Endpoint"]
    D --> E["@PreAuthorize + ownership policy"]
    E --> F["SOAP Response/Fault"]
~~~

Tests must verify both **HTTP status before SOAP** and **SOAP Faults inside the application**. A passing `MockWebServiceClient` happy-path test can still succeed even when `/ws/**` is accidentally left open to anonymous access in production.

### 15.6. SOAP/WS-Security and Concurrency Tests

- Send valid and invalid WS-Security UsernameToken `PasswordText`; ensure passwords are never logged.
- For PasswordDigest, test `Nonce`, `Created`, freshness, replay cache, and shared-secret policies; **never use a DB bcrypt hash as a password equivalent**.
- Tamper with a signed XML Body, omit the signature, or send an untrusted cert: verify business logic does not run.
- Valid JWT paired with a `wsse:UsernameToken` for a different user: policy must reject conflicts or enforce the designated mechanism.
- Send concurrent requests with two distinct bearer tokens/tenants: zero mixing of `SecurityContext` or HTTP headers.
- Retry a SOAP command after a lost response: keep the business idempotency key; changing passwords does not alter transaction outcomes.
- Test Java/.NET clients: tokens typically sit in HTTP headers; SOAP WS-Security Headers follow the agreed profile when required.


## 16. Overall Design and Production Checklist

### 16.1. Choosing the Right Mechanism by Credential Holder

~~~mermaid
flowchart TD
    A{"What credential does the SOAP caller present?"}
    A -- "OAuth2 Bearer JWT" --> B["Spring Security Resource Server JWT"]
    A -- "Opaque Bearer token" --> C["OAuth2 Introspection"]
    A -- "WS-Security UsernameToken" --> D["WSS4J + callback/password policy"]
    A -- "X.509 signed SOAP" --> E["WSS4J Crypto/trust + signed coverage"]
    A -- "mTLS certificate" --> F["TLS + partner identity mapping"]
    A -- "User raw login password" --> G["DaoAuthenticationProvider + PasswordEncoder"]
    B --> H["Trusted Authentication/principal"]
    C --> H
    D --> H
    E --> H
    F --> H
    G --> I["Session/token issuance per IdP/login design"]
    H --> J["Authorize operation + buyer/tenant resource"]
    J --> K["Spring-WS @Endpoint / application service"]
~~~

The diagram shows **selectable or controlled-combination paths**; it does not imply Spring Security creates a principal automatically from any arbitrary SOAP Header. `@Endpoint` should execute only after identity evidence is verified through the real pipeline.

### 16.2. Three Concrete Integration Models

**Model A — Partner SOAP API using OAuth2:** Partners obtain access tokens from an Authorization Server and send `Authorization: Bearer` over HTTPS to `/ws/**`; the Resource Server validates the JWT/opaque token and the service checks scopes/entitlements. The SOAP service **does not manage partner passwords**.

**Model B — Application managing its own user accounts:** A login service manages `users.password_hash` and `DaoAuthenticationProvider`, authenticating at sign-in (potentially with IdP/MFA), then issues a session or delegates token issuance. The SOAP API consumes access tokens and **needs no bcrypt checks per request**.

**Model C — Legacy WS-Security B2B:** Partners mandate `UsernameToken` or X.509 Signatures in the SOAP Header. WSS4J verifies per profile; the signer/username maps to a trusted principal. Never use human login password hashes as shared secrets. When requiring both bearer tokens and WS-Security signatures, document the identity consistency policy and test conflicts.

### 16.3. Refresh Token Hashes Differ From Password Hashes

Some systems **store hashes of opaque refresh tokens or API keys** in the database to avoid keeping plaintext credentials. That **does not turn a token into a password**:

- Refresh tokens / API keys should be **system-generated high-entropy random values**. You can store a cryptographic fingerprint/hash or keyed HMAC for lookup/revocation/verification; guard against leaks, use constant-time secret comparison, and enforce TTLs, rotation, and token-family/reuse detection per policy.
- Human-memorized passwords typically have **low entropy**, requiring slow salted KDFs with work factors; plain `SHA-256(password)` is insufficient.
- Signed access JWTs are typically **cryptographically verified** by Resource Servers without storing copies in a database; denylists/token-versions are an optional layer.
- If tokens are stored in a database for auditing, **never store raw bearer tokens**, and never treat password hashing as a replacement for token policies.

### 16.4. Pre-Production Security Review Checklist

1. **Role boundaries:** Is the SOAP app a Resource Server, login service, Authorization Server, or multiple? Is the Resource Server accidentally querying DB passwords?
2. **JWT issuer:** Is `iss` from a trusted IdP and is the JWKS URL configured/allowlisted rather than read from an unverified token's `jku`?
3. **JWT target:** Are `aud`, `exp`, `nbf`, and token type/use verified for this SOAP API?
4. **Claim mapping:** Are `scope`/`scp` mapped to `SCOPE_...` or policy-defined authorities without trusting free-form role claims?
5. **Opaque introspection:** Are TLS, client credentials, timeouts, caching, and revocation semantics defined?
6. **Password DB:** Are raw passwords never stored, with `DelegatingPasswordEncoder`/work factors and migration/reset designed?
7. **Login security:** Are account states, rate limits, MFA, anti-enumeration, and session/refresh-token revocation enforced?
8. **HTTP SOAP:** Do security matchers match servlet mappings without letting unauthorized WSDL GETs/POSTs slip into another chain?
9. **CSRF:** Disabled strictly on stateless bearer-only chains, never across cookie-based web apps?
10. **SOAP authorization:** Are individual operations and buyer/tenant/order IDs authorized beyond token verification?
11. **WS-Security:** Do UsernameToken/X.509/Signatures enforce callbacks, trust, signed coverage, and Timestamp/replay per contract?
12. **Identity collisions:** When HTTP bearer and WS-Security principals coexist, does policy mandate consistency and handle conflicts?
13. **TLS/mTLS:** Are hostname verification, client certs/trust, rotation, and secret management in place?
14. **Faults:** Are HTTP 401/403, SOAP Faults, and TLS failures distinguished without leaking credentials?
15. **Concurrency:** Zero mutable principal/token fields in singleton endpoints/interceptors; async jobs carry only minimal identity metadata?
16. **Testing:** Covers mock authorization, signed JWT E2E, opaque introspection, real HTTP Servlet filters, SOAP endpoint security, and Java/.NET interop?
17. **Observability:** Logs/metrics omit raw tokens/hashes/passwords; correlation IDs are never treated as auth proof?
18. **Incident response:** Procedures ready to revoke sessions/refresh tokens, rotate keys, block unexpired JWTs, and lock accounts by severity?

### 16.5. Decision Tree for Troubleshooting Authentication Failures

~~~text
Cannot call the SOAP service?
  │
  ├── TLS handshake fails
  │     └── Check cert/truststore/mTLS; no SOAP Envelope yet
  │
  ├── HTTP 401
  │     └── Check bearer, JWT signature, iss, aud, exp, introspection
  │
  ├── HTTP 403
  │     └── Check HTTP authorities, CSRF/policy, and filter chain
  │
  ├── SOAP WS-Security Fault
  │     └── Check UsernameToken/X.509, signature, trust, Timestamp
  │
  ├── SOAP business AccessDenied Fault
  │     └── Check operation/tenant/resource authorization
  │
  └── SOAP Response
        └── Check business result, idempotency, contract
~~~

Never attempt to "fix" tests by disabling CSRF app-wide, turning off JWT audience validation, or disabling WS-Security signatures. Identify **which layer** failed, then fix the exact configuration or protocol mismatch.


## 17. Practice Exercises and References

### 17.1. Self-Check Exercises

**Exercise 1.** A SOAP Resource Server receives a JWT with `sub=user-42` and `scope=orders.read`. Does it need to query `users.password_hash` to verify the token? Explain `JwtDecoder`'s role.

**Exercise 2.** A developer Base64URL-decodes a JWT payload and trusts `roles=["ADMIN"]`. What is wrong, and which fields must be checked besides the signature?

**Exercise 3.** Two users choose the exact same password. Why does `DelegatingPasswordEncoder.encode(...)` typically produce two distinct bcrypt strings? How do you check them with `matches(...)`?

**Exercise 4.** A Billing API JWT has a valid signature and issuer, but its `aud` does not include the Orders SOAP API. What must the Resource Server do?

**Exercise 5.** A user changes their password and the app updates `password_hash`. Does a JWT issued 10 minutes earlier automatically become invalid? Name at least two revocation strategies.

**Exercise 6.** An opaque token is revoked between two requests. How does introspection detect its state, and what trade-off does introspection caching introduce?

**Exercise 7.** A WSDL exposes three operations sharing `/ws/orders`. Why is `requestMatchers("/ws/orders").authenticated()` insufficient to authorize `CancelOrder`?

**Exercise 8.** A token has `SCOPE_orders.read` and the request Body contains `buyerId=tenant-b`, yet the principal belongs to `tenant-a`. What check must run before calling the repository?

**Exercise 9.** Distinguish HTTP `Authorization: Bearer` from SOAP `wsse:UsernameToken`. Does Spring Security Resource Server automatically verify UsernameToken?

**Exercise 10.** A partner sends `PasswordDigest` computed from a raw password and nonce/timestamp; the server stores only the bcrypt hash of the raw password. Why can't the digest be recomputed from the hash? Should the database hash be exported as a shared secret?

**Exercise 11.** A service uses SOAP XML Signature with a valid X.509 certificate. What is still missing to know whether the signer may access a given order?

**Exercise 12.** You receive HTTP 401 with no SOAP Envelope. Should you edit `SoapFaultMappingExceptionResolver` or inspect the security filter/issuer?

**Exercise 13.** A Servlet SOAP app serves form login for users on another URL. Why shouldn't you disable CSRF globally just to simplify calling the stateless SOAP API?

**Exercise 14.** Write unit tests for `PasswordEncoder` and an end-to-end test with real JWT signatures. Why is a `MockMvc.jwt()` test insufficient to prove signature verification?

**Exercise 15.** Concurrent requests from tenants A and B hit a custom interceptor that saves the token in a `currentToken` field. Describe the risk and the per-call design fix.

**Exercise 16.** A random 256-bit refresh token is stored as a SHA-256 fingerprint for lookup/revocation. How does this differ from storing `SHA-256(userPassword)`?

**Exercise 17.** Design an integration test traversing the **real HTTP `SecurityFilterChain` + Spring-WS dispatcher**, verifying 401 on bad tokens, a SOAP Fault when the buyer lacks access, and success when authorized.

### 17.2. Core Answer Hints

- **1–2:** JWTs are verified by key/issuer/claims; Base64URL parsing is not verification.
- **3:** BCrypt uses a random salt; verify with `matches(raw, stored)` rather than comparing two `encode` outputs.
- **4–6:** Match target audience; password changes and token revocation have separate lifecycles; introspection trades off latency vs. cache staleness.
- **7–8:** One SOAP URL can carry many operations; enforce scopes plus tenant/resource permissions from the principal.
- **9–10:** HTTP OAuth2 tokens and SOAP UsernameTokens use different parsers/verifiers; legacy UsernameToken digests need a matching shared secret and cannot invert bcrypt hashes.
- **11–13:** X.509 trust does not grant authorization; HTTP filters can reject before SOAP; CSRF policies must account for client/session types.
- **14–17:** Test real security rather than mocks alone; prevent cross-thread token leaks; high-entropy token fingerprints differ from password KDFs; assert both HTTP statuses and SOAP Faults.

## References

- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html) — `JwtDecoder`, issuer/JWKS, timestamps, audience, claims, and scope mapping.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html) — introspection, `active`, principals, and token revocation.
- [Spring Security — Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html) — `PasswordEncoder`, adaptive one-way hashing, DelegatingPasswordEncoder, BCrypt, work factors.
- [Spring Security — DaoAuthenticationProvider](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/dao-authentication-provider.html) — `UserDetailsService`, `PasswordEncoder`, and username/password authentication.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — `@EnableMethodSecurity`, `@PreAuthorize`, service-layer authorization.
- [Spring Security — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html) — `jwt()` test helper and security mock limitations.
- [Spring Web Services Reference 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — `@Endpoint`, SOAP interceptors, WS-Security, `WebServiceTemplate`.
- [OASIS — WS-Security UsernameToken Profile Version 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-UsernameTokenProfile-v1.1.1-os.html) — `PasswordText`, `PasswordDigest`, `Nonce`, `Created`, and replay.
- [IETF RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519) — JWT claims, issuer, audience, expiry.
- [IETF RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) — opaque introspection and `active`.
- [IETF RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — HTTP Authorization Bearer, 401/403, and bearer token handling.

**Takeaway:** **Token verification** checks an issuer-supplied credential on service calls using `JwtDecoder`/public JWKS or introspection. **Password storage** protects long-lived credentials at login systems using a salted one-way `PasswordEncoder` with a work factor, verified via `matches` when needed. In Spring-WS, OAuth2 Bearer at the HTTP Filter, WS-Security UsernameToken/X.509 at the SOAP Header, and operation/resource permissions at the application layer are **three distinct boundaries**; never use password hashes to verify JWTs, never hand out user hashes as SOAP shared secrets, and always verify both HTTP errors and SOAP Faults in real integration tests.
