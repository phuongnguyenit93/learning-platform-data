# UserDetailsService and Identity Verification Callbacks for WS-Security

In Spring Web Services (Spring-WS), a SOAP request may carry a **WS-Security UsernameToken** in the SOAP Header instead of using HTTP Basic or an OAuth token in HTTP headers. To authenticate the sender, the system must read the token, check password/nonce/timestamp policies, look up the identity, verify the password under the right mechanism, establish an **Authentication**, and finally enforce **business authorization**. This is where **Apache WSS4J**, **Spring Security**, `UserDetailsService`, and **identity verification callbacks** meet.

A common design mistake is assuming `UserDetailsService.loadUserByUsername(...)` already "logs the user in," or assuming that WSS4J reporting a valid UsernameToken automatically grants permission to invoke any SOAP operation. A trickier bug arises when a system stores **BCrypt/Argon2** passwords yet expects to accept **UsernameToken PasswordDigest**: the standard UsernameToken digest requires a secret to recompute the digest, whereas a one-way adaptive hash cannot simply be reversed back into the original password.

This lesson belongs to the **Spring Security Integration** chapter in the **SPRING_WEB_SERVICES** module, situated within a **contract-first** SOAP architecture with XSD/WSDL, JAXB/OXM, `@Endpoint`, and `WebServiceTemplate`. We will connect WS-Security processing to Spring Security while keeping the other protection layers intact: SOAP Faults, interceptors, XML hardening, TLS/mTLS, XML Signature, certificates, interoperability testing, and replay protection.

> **Principle:** `UserDetailsService` is a **user-details loader**, not a password verifier; `AuthenticationManager`/`AuthenticationProvider` is responsible for authentication; the WSS4J callback bridge passes token details to the right mechanism; **authorization** must additionally check permissions, tenant, and operation. Never accept `UsernameToken PasswordDigest` merely because a username exists in the database.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Trace the path of a SOAP request carrying `wsse:UsernameToken` through HTTP/TLS, Spring-WS, WSS4J, Spring Security, and the endpoint.
2. Distinguish **UsernameToken PasswordText**, **UsernameToken PasswordDigest**, **nonce**, `wsu:Created`, and replay-protection requirements.
3. Explain the responsibilities of `UserDetailsService`, `UserDetails`, `PasswordEncoder`, `DaoAuthenticationProvider`, `AuthenticationManager`, and `SecurityContextHolder`.
4. Identify the role of `CallbackHandler`/`WSPasswordCallback` and Spring-WS integration callback handlers.
5. Configure `Wss4jSecurityInterceptor` to mandate inbound UsernameToken validation without skipping missing/invalid tokens.
6. Understand why comparing a `PasswordDigest` against a BCrypt hash as plain strings is **wrong**, and choose a safe, compatible alternative.
7. Map verified identities to authorities, enforcing SOAP operation permissions and tenant/resource-level authorization.
8. Distinguish HTTP filter-chain authentication from SOAP interceptor message-level authentication, avoiding security bypass routes.
9. Design safe SOAP Faults/transport errors that do not leak account or password details.
10. Write unit, integration, and negative tests for bad passwords, locked accounts, replays, missing tokens, insufficient permissions, and concurrent requests.

## 2. The Big Picture: Three Distinct Decisions

A request faces at least three questions:

- **Authentication — who is the sender?** UsernameToken is processed per policy; account details are loaded, password/credentials are verified, and account status is checked.
- **Authorization — what may they do?** Which `GrantedAuthority`/roles does the authenticated user hold, and are they permitted to invoke this operation and affect this tenant/order?
- **Message integrity/freshness — what content can be trusted?** Are the token/Body/headers protected by TLS and, if needed end-to-end, by XML Signature and Timestamp/replay policies?

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant H as HTTPS / Servlet filter chain
    participant W as Spring-WS + WSS4J
    participant B as UsernameToken callback bridge
    participant A as AuthenticationManager
    participant U as UserDetailsService
    participant E as Secured business service
    C->>H: HTTP POST + SOAP Envelope
    H->>W: Request past transport controls
    W->>W: Read wsse:Security / UsernameToken
    W->>B: Verify credential per token policy
    B->>A: authenticate(username, credential)
    A->>U: loadUserByUsername(username)
    U-->>A: UserDetails + password hash + authorities
    A-->>B: Authentication or error
    B-->>W: Authentication result
    W->>E: Invoke endpoint → secured service
    E->>E: Check operation + tenant/resource
    E-->>C: SOAP response or safe Fault
```

The diagram depicts the **PasswordText integration path with Spring Security**. For PasswordDigest, WSS4J may need to **look up a secret via the callback and verify the digest itself** instead of calling `AuthenticationManager` with a raw password; these are two distinct authentication models. How `Authentication` is placed into `SecurityContextHolder` also depends on the configured integration handler and request lifecycle—**never assume every callback does that automatically**.

### Separation of Responsibilities

| Component | What It Does | What It Does Not Do Automatically |
|---|---|---|
| HTTP TLS/mTLS + `SecurityFilterChain` | Protects transport, enforces HTTP authentication/policy | Parse and verify UsernameToken per WS-Security by default |
| Spring-WS `MessageDispatcherServlet` | Receives SOAP, maps endpoints, processes messages | Automatically authenticate every user/token |
| `Wss4jSecurityInterceptor` | Executes configured WSS4J security actions | Grant business permissions for a tenant |
| `CallbackHandler`/WSS4J validator | Supplies/verifies credentials per token type | Know passwords and roles unless wired |
| `UserDetailsService` | Loads user + hash + status + authorities | Compare passwords or log users in |
| `PasswordEncoder` | Checks raw password against stored hash in the proper flow | Verify UsernameToken PasswordDigest directly from a bcrypt hash |
| `AuthenticationManager` | Authenticates via `AuthenticationProvider` | Determine access to specific business objects |
| `SecurityContextHolder` | Holds current `Authentication` within the proper scope | Automatically create or clean up context on custom threads |
| `@PreAuthorize`/service policy | Enforces permissions/roles/tenant on execution | Replace XSD validation or WS-Security signatures |
| `FaultMessageResolver` / exception handling | Translates errors per SOAP client/server policy | Expose account existence details on password errors |

## 3. SOAP Contract and Security: Body vs. Security Header

Suppose operation `SubmitPayment` has a document/literal contract with Body element:

```text
{urn:example:payments:v1}SubmitPaymentRequest
```

Minimal XSD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:pay="urn:example:payments:v1"
           targetNamespace="urn:example:payments:v1"
           elementFormDefault="qualified">

    <xs:element name="SubmitPaymentRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="xs:string"/>
                <xs:element name="tenantId" type="xs:string"/>
                <xs:element name="accountId" type="xs:string"/>
                <xs:element name="amount" type="xs:decimal"/>
                <xs:element name="currency" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="SubmitPaymentResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="xs:string"/>
                <xs:element name="paymentId" type="xs:string"/>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

WSDL defines operations, input/output `wsdl:part` elements, and the SOAP binding. **UsernameToken is not added as a child of `SubmitPaymentRequest`**: the WS-Security token resides inside `wsse:Security` in the **SOAP Header**, and the operation's security requirements are described via **WS-SecurityPolicy** or an equivalent integration profile document.

### Why Not Trust `tenantId` in the Body as Identity?

`tenantId` is a client-supplied value. A caller holding credentials for tenant A could easily write `TENANT-B` if unchecked. Even with a valid password, the server must verify **whether the user is permitted to transact for tenant B**. This is **object-level authorization**, completely separate from UsernameToken authentication.

A valid WSDL/XSD does not authenticate the caller either: XSD only checks that `amount` is a decimal and child elements follow the sequence; it knows nothing about signing identity or roles.

## 4. Structure of UsernameToken in the SOAP Header

A PasswordText UsernameToken is typically serialized as follows:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:pay="urn:example:payments:v1">
    <soap:Header>
        <wsse:Security soap:mustUnderstand="1">
            <wsse:UsernameToken wsu:Id="UsernameToken-1">
                <wsse:Username>soap-payment-client</wsse:Username>
                <wsse:Password
                  Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">REDACTED_TEST_SECRET</wsse:Password>
                <wsse:Nonce
                  EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">BASE64_TEST_NONCE</wsse:Nonce>
                <wsu:Created>2026-11-27T03:00:00Z</wsu:Created>
            </wsse:UsernameToken>
        </wsse:Security>
    </soap:Header>
    <soap:Body>
        <pay:SubmitPaymentRequest>
            <pay:requestId>REQ-1001</pay:requestId>
            <pay:tenantId>TENANT-A</pay:tenantId>
            <pay:accountId>ACC-101</pay:accountId>
            <pay:amount>125.00</pay:amount>
            <pay:currency>VND</pay:currency>
        </pay:SubmitPaymentRequest>
    </soap:Body>
</soap:Envelope>
```

**Illustrative XML only**, not an authenticatable message: `REDACTED_TEST_SECRET`/`BASE64_TEST_NONCE` are placeholders. X.509 signatures, standalone Timestamps, and nonce verification are not fully shown in this example. Date/time values are historical example data; tests should generate Created/Nonce using appropriate current time and entropy.

Key elements:

- `wsse:Security`: SOAP Header block dedicated to WS-Security; must honor SOAP role/`mustUnderstand`.
- `wsse:UsernameToken`: token carrying username, password proof/secret, and optional Nonce/Created.
- `Password Type`: identifies PasswordText or PasswordDigest per profile.
- `Nonce`: random value reducing token reuse risk; requires replay checking.
- `wsu:Created`: token creation timestamp, used for age-window checks.
- `soap:Body`: business request, **never assumed signed merely because UsernameToken is present**.

### UsernameToken Is Not XML Signature

UsernameToken with a password authenticates credentials, yet **does not imply the Body is protected by an XML Signature**. If end-to-end integrity across multiple intermediaries is needed, add a WS-Security Signature covering the Body and critical headers per policy. HTTPS protects each TLS hop; when an intermediary terminates TLS and opens a new connection, evaluate the trust boundary.

## 5. PasswordText and PasswordDigest: Two Different Verification Paths

| Characteristic | UsernameToken PasswordText | UsernameToken PasswordDigest |
|---|---|---|
| `wsse:Password` content | Text password/secret per profile | Base64 of digest built from nonce, created, and secret |
| At server security layer | Raw credential is available | Digest proof is available, usually **without raw password** |
| Integration with `PasswordEncoder` | Can call `matches(raw, storedHash)` via AuthenticationManager | Cannot extract raw password from digest to match against BCrypt hash |
| Credential source in `UserDetailsService` | Storing BCrypt/Argon2 works well with PasswordText + TLS | One-way hashes are usually **insufficient** to recompute standard digests |
| Replay | Still requires policy; PasswordText can be replayed if unchecked | Nonce/Created + replay cache mandatory for a safe policy |
| Protects SOAP Body from tampering | Does not protect Body itself | Does not protect Body itself |
| Transport | **TLS mandatory** in real deployments | **TLS still recommended**; digest does not replace TLS |
| Legacy interoperability | Widely supported across stacks | Depends on stack, password storage, and proof algorithm |
| Fit for apps storing adaptive hashes | **Better fit** when partner accepts it | Requires dedicated credential backend/validation and risk assessment |

### 5.1. Why PasswordText Is Not "Insecure" When Done Properly

`PasswordText` is a readable credential in XML form. Thus you must protect transport with HTTPS/TLS, never log SOAP Headers, never persist raw requests, apply least privilege, and avoid routing secrets through untrusted intermediaries. With proper TLS hostname/trust validation and policy-enforced endpoints, `AuthenticationManager` can verify `PasswordEncoder.matches(raw, bcryptHash)` **without** storing plaintext passwords.

Never send PasswordText over plaintext HTTP or through a gateway that logs raw SOAP traffic. Choose it only when the partner and system policy explicitly permit it.

### 5.2. Understanding the Standard PasswordDigest Formula

UsernameToken Profile typically uses:

```text
PasswordDigest =
  Base64(
    SHA-1(
      nonce-decoded-bytes
      || UTF-8(Created)
      || UTF-8(password-or-shared-secret)
    )
  )
```

`||` denotes byte concatenation, not Java string concatenation. `nonce-decoded-bytes` are the bytes after Base64-decoding `Nonce`. This is a **legacy WS-Security UsernameToken PasswordDigest** mechanism, **not** a recommendation to use SHA-1 for storing passwords. It differs from BCrypt/Argon2 and from XML Signature SHA-256.

Example UsernameToken PasswordDigest (values invalid):

```xml
<wsse:UsernameToken
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
    <wsse:Username>soap-payment-client</wsse:Username>
    <wsse:Password
      Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">BASE64_DIGEST_PLACEHOLDER</wsse:Password>
    <wsse:Nonce
      EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">BASE64_NONCE_PLACEHOLDER</wsse:Nonce>
    <wsu:Created>2026-11-27T03:00:00Z</wsu:Created>
</wsse:UsernameToken>
```

A server storing only `BCrypt(password)` **lacks sufficient data** to recompute the standard SHA-1 of `nonce || Created || password`, because bcrypt cannot be reversed into the password. **Never call `PasswordEncoder.matches(digest, bcryptHash)` thinking you verified PasswordDigest.** Approaches must be agreed upon via contract/security policy rather than inventing custom wire digest algorithms.

## 6. Nonce, Created, Timestamp, and Replay Protection

A PasswordDigest with nonce and Created makes digest reuse across contexts harder, yet **does not stop replay by itself** if the server accepts the same `username + nonce + created + digest` tuple multiple times.

You need:

1. A high-entropy Nonce generated freshly per message per profile.
2. `Created` within an acceptable time window with bounded clock skew.
3. A replay cache recording seen nonce/token fingerprints **scoped by identity/tenant and TTL**.
4. A **cluster-wide** replay cache across multiple replicas (or an equivalent replay defense).
5. Rejection of tokens missing nonce/created when required by policy, with no silent fallback.
6. Bounded cache capacity/entries to protect against DoS.
7. Separate **business idempotency** on write operations—never treat nonce as a business `requestId`.

### Nonce vs. Business Idempotency Key

| Value | Purpose | Should It Be Reused on Retry? |
|---|---|---|
| WS-Security Nonce | Prevents token/message replay per policy | **No**, generate a fresh nonce for the new message |
| `wsu:Created` | Time freshness | **No**, generate with the new send time |
| WS-Addressing `MessageID` | SOAP message identification/correlation | Usually a new message gets a new ID per contract |
| Business `requestId` | Idempotent retry of the same transaction | **Yes**, keep unchanged for the same operation |
| TLS session ID | Transport/session | Never use as idempotency key or username |
| JWT `jti` (if using another token) | Token identification per policy | Does not automatically replace WS-Security nonce |

When a client times out after sending `SubmitPayment`, the server **may already have recorded the transaction**. Retrying uses a new Timestamp/Nonce while **keeping the same business `requestId`**, and the server must deduplicate atomically. A replay cache alone cannot stop a new request carrying a fresh token from repeating the same payment intent.

## 7. What Does UserDetailsService Actually Do?

In Spring Security, `UserDetailsService` looks up a user by name:

```java
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;

public interface UserDetailsService {
    UserDetails loadUserByUsername(String username)
        throws UsernameNotFoundException;
}
```

This is an **illustrative interface signature**, not a redefinition in application code. `UserDetails` typically contains:

- Normalized username per policy.
- Stored password hash (e.g., BCrypt/Argon2).
- Status flags: `enabled`, `accountNonLocked`, `accountNonExpired`, `credentialsNonExpired`.
- Set of `GrantedAuthority` values for permitted operations.

**Never** treat `UserDetailsService` as the place that checks passwords. It returns `UserDetails` for a valid username even when the caller supplied a wrong password; verification still depends on `AuthenticationProvider` and `PasswordEncoder`.

### What Not to Put Inside loadUserByUsername

- Never read raw SOAP PasswordText and log it.
- Never return an "anonymous" user with default roles when the username is missing.
- Never bypass disabled/locked account flags "to avoid integration errors."
- Never make unbounded external network calls on the hot path.
- Never use `tenantId` from the SOAP Body to look up arbitrary accounts before authentication.
- Never map a username from an unsigned header to another tenant's permissions.
- Never let a `UserNotFound` exception leak account existence through Fault details.

## 8. Designing an Identity Store for SOAP Partners

A production system typically uses **partner service accounts**, not personal user accounts. Fields to manage:

| Field | Meaning |
|---|---|
| `username` or `principalId` | Unique service client identifier within a trust domain |
| `passwordHash` | Adaptive hash of the PasswordText secret (if using this mechanism) |
| `enabled` | Whether the account is active |
| `locked` / `expiresAt` | Lockout/revocation policy |
| `authorities` | E.g., `SOAP_PAYMENT_READ`, `SOAP_PAYMENT_WRITE` |
| `allowedTenants` | Authorized tenant list or policy link |
| `credentialVersion` | Supports rotation/auditing without storing raw secrets |
| `partnerId` | Links identity to the partner organization |
| `rateLimitTier` | Quotas, brute-force and overload protection |
| `revokedAt` | Revocation state per policy |

**Separate roles from tenant membership**: `SOAP_PAYMENT_WRITE` indicates the user may perform write-type operations; it **does not** automatically permit acting on accounts in every tenant. In multi-tenant systems, authorization must evaluate both the verified principal and the actual object/context.

### Duplicate Usernames Across Partners

If two partners both choose the username `service`, do not assume they represent the same identity. Enforce a clear trust domain/namespace—such as globally unique issued usernames, principal keys scoped by partner realm, or identities bound to verified mTLS certificates. Never construct an identity by concatenating an unauthenticated `tenantId` from the SOAP Body with the username.

## 9. UserDetailsService With a Repository and UserDetails

Example of an application loading accounts from a database repository. Spring Security receives the **stored password hash**, not the original password.

```java
package org.example.payments.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;

@Configuration
public class SoapIdentityConfiguration {

    @Bean
    public UserDetailsService soapUserDetailsService(
            SoapAccountRepository accounts) {

        return username -> accounts.findByUsername(username)
            .map(account -> User.withUsername(account.username())
                .password(account.passwordHash())
                .disabled(!account.enabled())
                .accountLocked(account.locked())
                .authorities(
                    account.authorities().toArray(String[]::new)
                )
                .build())
            .orElseThrow(() -> new UsernameNotFoundException(
                "Invalid credentials"
            ));
    }
}
```

**Assumptions:** `SoapAccountRepository` is an application interface with `findByUsername(String)` returning `Optional<SoapAccount>`; `SoapAccount` exposes `username()`, `passwordHash()`, `enabled()`, `locked()`, and `authorities()` returning a collection of `String`. They are **not defined in this code fragment**. Username normalization, duplicate handling, lookup timeouts, and auditing must follow your project's data schema.

**Never place `passwordHash` into SOAP responses, Faults, or logs.** If the app uses tenant-specific accounts, the repository must enforce a server-determined trust namespace/realm rather than trusting a caller-supplied tenant as authentication proof.

### 9.1. Never Ship Default "Rescue" Users in Production

`InMemoryUserDetailsManager` is handy for tests and demos, but production requires credential provisioning/revocation lifecycles, password rotation, and a secured data store. Hard-coded users/passwords in `@Configuration` are difficult to revoke and risk leaking via Git, logs, or build artifacts.

### 9.2. Trade-Offs of Caching UserDetails

`UserDetailsService` may sit behind a cache to cut latency, but:

- Account locks/revocations need **invalidation or short TTLs** per policy.
- Authority changes must invalidate/refresh so revoked callers cannot keep invoking SOAP.
- Never cache raw request passwords.
- Cache keys must include the trust realm if usernames are not globally unique.
- Never let a cache miss fall through to anonymous success.
- Monitor database/cache latency because authentication runs on **every SOAP message** or per session per policy.

## 10. PasswordEncoder and DaoAuthenticationProvider

With PasswordText transported over policy-compliant TLS, Spring Security can use `PasswordEncoder` to verify the raw credential against an adaptive stored hash.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

@Configuration
public class SoapAuthenticationConfiguration {

    @Bean
    public PasswordEncoder soapPasswordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    public AuthenticationManager soapAuthenticationManager(
            UserDetailsService soapUserDetailsService,
            PasswordEncoder soapPasswordEncoder) {

        DaoAuthenticationProvider provider =
            new DaoAuthenticationProvider(
                soapUserDetailsService
            );

        provider.setPasswordEncoder(
            soapPasswordEncoder
        );

        return new ProviderManager(provider);
    }
}
```

**Version note:** this example targets Spring Security 6.x supporting the `DaoAuthenticationProvider(UserDetailsService)` constructor; some versions use the no-arg constructor plus setter. Check the exact BOM and APIs in your actual build. Never mix Spring Security 5/`javax.servlet` with Spring Security 6/`jakarta.servlet` merely by swapping imports.

Execution flow:

```mermaid
flowchart LR
    A["Username + raw PasswordText"] --> B["AuthenticationManager"]
    B --> C["DaoAuthenticationProvider"]
    C --> D["UserDetailsService"]
    D --> E["Stored bcrypt/Argon2 hash + authorities"]
    E --> F["PasswordEncoder.matches(raw, hash)"]
    F --> G{"Password and account status OK?"}
    G -- "Yes" --> H["Authenticated principal + authorities"]
    G -- "No" --> I["AuthenticationException"]
```

Understand that `PasswordEncoder.matches(raw, storedHash)` fits **raw PasswordText**, not **WS-Security PasswordDigest**. If using `DelegatingPasswordEncoder` with `{bcrypt}`/`{argon2}` prefixes, manage hash format migrations per policy. Never invent a custom "encrypted password" string to skip hashing.

### 10.1. Brute-Force and Password-Spraying Exposure

A public SOAP endpoint can be targeted with repeated username/password guesses. Beyond password hashing, enforce:

- TLS/mTLS or network allowlists per threat model.
- API gateway rate limiting by signer/IP/partner, not just a single proxied IP.
- Controlled per-identity lockout/backoff to avoid enabling trivial DoS.
- Concurrency/timeout limits on `UserDetailsService`/DB.
- Identical Faults for "unknown user" and "wrong password" to prevent user enumeration.
- Auditing of failed authentications with correlation IDs and sanitized metadata.
- Alerting on spikes in failures or nonce replays.

## 11. AuthenticationManager Does Not Read SOAP UsernameToken by Itself

`AuthenticationManager` accepts an `Authentication` object such as `UsernamePasswordAuthenticationToken`; it **has no idea** where `wsse:UsernameToken` sits inside a SOAP Header.

A bridge layer must:

1. Receive the UsernameToken parsed by WSS4J per profile.
2. Identify PasswordText/PasswordDigest and related policies.
3. For PasswordText, submit username + raw credential to `AuthenticationManager` using the proper token class.
4. On success, extract the verified principal and authorities.
5. Populate the security context on the request thread if endpoints rely on method security.
6. On failure, reject the message with the appropriate WSS4J/SOAP security error.
7. Never retain passwords or `Authentication` in mutable singleton fields.
8. Never silently "skip authentication" if a callback finds no matching provider.

Example Spring Security authentication call:

```java
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;

public final class CredentialVerifier {

    private final AuthenticationManager authenticationManager;

    public CredentialVerifier(
            AuthenticationManager authenticationManager) {
        this.authenticationManager = authenticationManager;
    }

    public Authentication authenticatePasswordText(
            String username, String password) {

        return authenticationManager.authenticate(
            UsernamePasswordAuthenticationToken.unauthenticated(
                username,
                password
            )
        );
    }
}
```

**This is a generic authentication service class, not a WSS4J `CallbackHandler`.** Code on the UsernameToken receiver side must invoke it at the proper hook while also enforcing Nonce/Created/Replay policies and managing `SecurityContext`. If WSS4J handles a token type where the callback provides a secret for WSS4J to compare, do not redundantly invoke this method without understanding the verification sequence.

## 12. CallbackHandler in WSS4J: One Callback, Multiple Purposes

WSS4J relies on Java's `javax.security.auth.callback.CallbackHandler` across multiple security actions. `WSPasswordCallback` carries different usages/purposes: requesting secrets to **sign/decrypt**, to **verify UsernameToken**, or to serve other token types.

This leads to two frequent bugs:

- A handler meant for **outbound signing private-key passwords** gets wired as the inbound UsernameToken validator.
- A handler sees a username and returns the raw database password hash regardless of token type, causing WSS4J to treat the hash as the **original password**.

### 12.1. Conceptual Signature

```java
import java.io.IOException;

import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;

public final class ExampleCallbackHandler
        implements CallbackHandler {

    @Override
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {

        for (Callback callback : callbacks) {
            // Inspect exact class + usage, then handle
            // per configured credential type and policy.
        }
    }
}
```

`CallbackHandler` belongs to the Java Authentication and Authorization Service (JAAS callback API), which remains in `javax.security.auth.callback.*` on modern JDKs. It is **not** `jakarta.security.*` and does not switch to a `jakarta` package merely because Spring Boot 3 uses Jakarta Servlet/JAXB.

### 12.2. Interpreting WSPasswordCallback Accurately

A `WSPasswordCallback` carries an identifier/username and a `usage`. Usage constants and processing paths vary slightly across WSS4J versions; when writing a custom handler, verify your version's exact contract, for example:

- Inbound UsernameToken PasswordText may be passed to a custom **validator** for direct authentication.
- Inbound UsernameToken PasswordDigest typically causes the engine to request the **credential secret** so it can recompute the digest per UsernameToken Profile.
- Outbound UsernameToken PasswordText/Digest may invoke the callback to obtain the sender's secret.
- XML Signature/Decryption callbacks request crypto key passwords, **not user authentication passwords**.

**Never accept every `WSPasswordCallback` and return the same secret.** Branch strictly by usage/type, never leak credentials, and **fail closed** on unsupported callbacks.

## 13. Standard Bridge: Spring Security Password Validation Callback Handler

In Spring-WS versions providing WSS4J2 integration handlers, **`SpringSecurityPasswordValidationCallbackHandler`** can bridge inbound UsernameToken PasswordText to `AuthenticationManager`. This is preferable to writing custom UsernameToken verification logic, **provided** your Spring-WS version, token profile, and `Authentication` context requirements have been verified.

Illustrative configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.ws.soap.security.wss4j2.callback.SpringSecurityPasswordValidationCallbackHandler;

@Configuration
public class UsernameTokenCallbackConfiguration {

    @Bean
    public SpringSecurityPasswordValidationCallbackHandler
            usernameTokenValidationHandler(
                    AuthenticationManager soapAuthenticationManager) {

        SpringSecurityPasswordValidationCallbackHandler handler =
            new SpringSecurityPasswordValidationCallbackHandler();

        handler.setAuthenticationManager(
            soapAuthenticationManager
        );

        return handler;
    }
}
```

**API/version caveat:** package/class/method availability and PasswordText/PasswordDigest support in Spring-WS integration can vary across Spring-WS/WSS4J releases. This snippet is a **handler wiring pattern**, not a substitute for verifying resolved APIs in your project.

**Do not infer** that this handler automatically supports PasswordDigest with BCrypt. If your deployment stores only one-way adaptive hashes, the safe paths are confirming the token profile permits **PasswordText over TLS** with `AuthenticationManager`, or moving to an X.509 Signature/token scheme agreed upon by both sides.

### 13.1. Why Not Compare Password Strings Yourself in a Handler?

Anti-pattern:

```java
String passwordFromSoap = /* extract UsernameToken */;
String stored = accountRepository.findPasswordByUsername(user);

// DO NOT DO THIS: comparing raw plaintext or hashes with String.equals
if (passwordFromSoap.equals(stored)) {
    return; // Broken "authenticated" design.
}
```

If `stored` is BCrypt, string equality will fail. If `stored` is plaintext, your credential storage architecture already has a severe flaw. Moreover, such code skips account lockouts, expiration, nonce/replay checks, trust realms, and proper principal/authority construction.

**Use `AuthenticationManager`/`PasswordEncoder` for PasswordText**, and use standard WSS4J validators for other token types when policy permits.

## 14. Wss4jSecurityInterceptor on the SOAP Receiving Side

Spring-WS provides `org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor` for WS-Security processing. On the inbound side, a configuration mandating UsernameToken may look like:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;
import org.springframework.ws.soap.security.wss4j2.callback.SpringSecurityPasswordValidationCallbackHandler;

@Configuration
public class InboundSoapSecurityConfiguration {

    @Bean
    public Wss4jSecurityInterceptor usernameTokenInterceptor(
            SpringSecurityPasswordValidationCallbackHandler handler) {

        Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();

        interceptor.setValidationActions(
            "UsernameToken"
        );

        interceptor.setValidationCallbackHandler(
            handler
        );

        return interceptor;
    }
}
```

**Snippet intent:** configures the **inbound validation policy**. Also verify:

- `validationActions` actually rejects missing/malformed UsernameTokens rather than merely "processing if present."
- The handler matches your exact **WSS4J token type** and version, not just the Java interface.
- Nonce/Created replay cache and timestamp policy are enabled as required.
- Whether `Authentication` is placed into `SecurityContextHolder` on the endpoint thread—and cleared afterward.
- If the endpoint requires an **XML Signature** on the Body, configure the additional action and signed-parts enforcement; `UsernameToken` **does not sign the Body**.
- SOAP version and WS-Security profile match the partner.
- Security-layer Faults are returned safely and business methods never execute on invalid tokens.

### 14.1. Registering the Interceptor on the Server Endpoint Chain

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class SoapServerInterceptors implements WsConfigurer {

    private final Wss4jSecurityInterceptor usernameTokenInterceptor;

    public SoapServerInterceptors(
            Wss4jSecurityInterceptor usernameTokenInterceptor) {
        this.usernameTokenInterceptor =
            usernameTokenInterceptor;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        interceptors.add(
            usernameTokenInterceptor
        );
    }
}
```

This is a server skeleton requiring `MessageDispatcherServlet`/`@EnableWs`/`@Endpoint` and appropriate security beans. When combining XSD validation, logging, WS-Addressing, or custom audit interceptors, verify the **ordering** so unauthenticated data cannot trigger business side effects.

### 14.2. Checking for Bypass Paths

Some errors **never reach this interceptor**: alternate HTTP routes, SOAP parsing failures, missing endpoint mappings, or failed transport authentication. Conversely, an HTTP route **permitted through** without the security interceptor attached to the Spring-WS endpoint chain becomes a vulnerability. Test every SOAP operation and servlet mapping, not just one sample endpoint.

## 15. SecurityContextHolder and Per-Request Identity

A callback returning a valid credential **does not automatically prove** the business service sees `Authentication`. `SecurityContextHolder` is where Spring Security normally holds the principal and authorities on the request thread.

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication == null || !authentication.isAuthenticated()) {
    throw new IllegalStateException("Verified principal required");
}
```

This snippet is only a baseline check: an **anonymous Authentication** can report `isAuthenticated() == true` in some setups, so business authorization must require specific authorities and a trusted identity.

A plain `CallbackHandler` might only hand a secret to WSS4J without calling `AuthenticationManager` or updating `SecurityContextHolder`. When using an integration handler with Spring Security support, verify:

1. The callback receives the expected UsernameToken type and validates credentials properly.
2. `AuthenticationManager`/provider is actually invoked on the PasswordText path.
3. The result holds the principal/authorities for the **current request**.
4. The endpoint/service reads `Authentication` on the right thread.
5. On failure or missing token, the service never runs under an anonymous identity.
6. Context is cleared after SOAP Faults, parser errors, and normal completion.
7. Thread-pool reuse never carries user A's identity into user B's request.

### 15.1. Scoping the Context Properly

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

public static void installVerifiedIdentity(
        Authentication verified) {
    if (verified == null || !verified.isAuthenticated()) {
        throw new IllegalArgumentException("Unverified identity");
    }

    SecurityContext scoped =
        SecurityContextHolder.createEmptyContext();
    scoped.setAuthentication(verified);
    SecurityContextHolder.setContext(scoped);
}
```

This is only an **illustrative helper**, not a complete WSS4J handler. It **does not** close the scope itself. Invoke it only after verification and use a request-boundary `try/finally` mechanism to restore/clear it. In Servlet apps, `SecurityContextHolderFilter` manages part of the lifecycle, but integration tests must confirm it wraps every SOAP execution path.

A scope helper that makes cleanup explicit:

```java
import java.util.function.Supplier;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

public static <T> T runWithVerifiedIdentity(
        Authentication verified,
        Supplier<T> operation) {
    SecurityContext previous =
        SecurityContextHolder.getContext();
    SecurityContext next =
        SecurityContextHolder.createEmptyContext();
    next.setAuthentication(verified);

    try {
        SecurityContextHolder.setContext(next);
        return operation.get();
    } finally {
        SecurityContextHolder.setContext(previous);
    }
}
```

**Never** call `runWithVerifiedIdentity` inside the callback and let it finish **before the endpoint executes**; doing so restores the context too early. Integrate with a scope wrapping the endpoint invocation or standard framework lifecycle mechanisms.

### 15.2. Thread Pools, Async, and SecurityContext

`SecurityContextHolder` defaults to `ThreadLocal`. When an endpoint hands work to `@Async` or an `Executor`, do not assume the security context follows automatically. Use a controlled `DelegatingSecurityContextExecutor`/`TaskDecorator` for short tasks; for long-running jobs, persist the verified **actorId/tenantId** and decision/audit metadata and re-check permissions if needed. Never enqueue raw UsernameTokens or serialize entire `SecurityContext` objects into background queues.

## 16. Method Security and Tenant Authorization

After authentication, a principal may hold `SOAP_PAYMENT_READ` and `SOAP_PAYMENT_WRITE`. Yet `SOAP_PAYMENT_WRITE` **does not** grant default permission to pay from any account in any tenant.

The application must verify:

- Operation permission (`SOAP_PAYMENT_WRITE` for `SubmitPayment`).
- Tenant membership against the server's identity store.
- Object ownership/`accountId` belonging to the authorized tenant.
- Business limits/amounts/status and request idempotency.
- Message integrity if the contract mandates a signed Body/headers.

### 16.1. Service Protected With `@PreAuthorize`

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class PaymentMethodSecurityConfiguration {}
```

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class PaymentApplicationService {
    private final PaymentAuthorizationPolicy authorization;
    private final PaymentRepository repository;

    public PaymentApplicationService(
            PaymentAuthorizationPolicy authorization,
            PaymentRepository repository) {
        this.authorization = authorization;
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SOAP_PAYMENT_WRITE')")
    public PaymentReceipt submit(SubmitPaymentRequest request) {
        authorization.requireTenantAndAccountAccess(
            request.getTenantId(),
            request.getAccountId()
        );

        return repository.recordIdempotently(
            request.getRequestId(),
            request.getAccountId(),
            request.getAmount()
        );
    }
}
```

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class PaymentEndpoint {
    private static final String NS = "urn:example:payments:v1";
    private final PaymentApplicationService service;

    public PaymentEndpoint(PaymentApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS,
                 localPart = "SubmitPaymentRequest")
    @ResponsePayload
    public SubmitPaymentResponse submit(
            @RequestPayload SubmitPaymentRequest request) {
        PaymentReceipt receipt = service.submit(request);
        return createSoapResponse(receipt);
    }
}
```

**Assumptions:** `PaymentAuthorizationPolicy`, `PaymentRepository`, `PaymentReceipt`, generated JAXB types, and `createSoapResponse` are undefined application components. These fragments illustrate architecture, not a runnable project.

Putting `@PreAuthorize` on a **separate service bean** allows the Spring AOP proxy to intercept calls from the endpoint. If a protected method is called via `this.method(...)` inside the same bean, **self-invocation** can bypass the proxy. Test the endpoint invoking the real service through the Spring context.

### 16.2. Never Trust Tenant Values in the SOAP Body for Authorization

`tenantId` is a caller-controlled input, even when XSD-valid. Authorization must rely on the authenticated principal and trusted membership/ownership records. Never write:

```java
// Anti-pattern:
if (request.getTenantId() != null) {
    allowPayment();
}
```

A `TenantContext` header is not automatically trustworthy either just because UsernameToken passed. When traversing intermediaries, headers used in authorization decisions must be integrity-protected per policy and bound to the verified identity.

## 17. HTTP Filter Chain and SOAP Interceptor Are Two Different Boundaries

An HTTP SOAP request reaching `MessageDispatcherServlet` passes through `SecurityFilterChain` first. HTTP filters can enforce mTLS/HTTP Basic/OAuth2/CSRF; `Wss4jSecurityInterceptor` inspects `wsse:Security` after the SOAP message is parsed.

```mermaid
flowchart TD
    A["HTTPS SOAP POST"] --> B["SecurityFilterChain"]
    B --> C{"HTTP policy pass?"}
    C -- "No" --> D["HTTP 401/403 / TLS rejection"]
    C -- "Yes" --> E["Spring-WS MessageDispatcherServlet"]
    E --> F["WSS4J UsernameToken validation"]
    F --> G{"Authenticated?"}
    G -- "No" --> H["Security Fault / reject"]
    G -- "Yes" --> I["SecurityContext and secured service"]
    I --> J{"Authority + tenant policy?"}
    J -- "No" --> K["AccessDenied / safe Fault"]
    J -- "Yes" --> L["Business SOAP response"]
```

Two integration models:

**HTTP authentication as a mandatory layer:** the filter requires mTLS/HTTP credentials, and UsernameToken may be an additional SOAP contract requirement. If the HTTP identity differs from the SOAP identity, enforce a consistency policy.

**UsernameToken as the primary authentication mechanism:** HTTP requests must be allowed to reach the SOAP processor; a `permitAll()` on the HTTP route applies only at the **transport filter**, and does not make the SOAP endpoint public. WSS4J and method security must be **mandatory**, with missing-token tests across all SOAP URLs/operations.

### CSRF and Cookie-Based Authentication

Stateless SOAP integrations normally do not need cookie-based browser sessions; configure a CSRF exemption only after assessing the model and strictly for **specific SOAP routes**, never disabling CSRF app-wide. When the app also serves a browser UI, separate `SecurityFilterChain`/matcher beans and verify precedence so no vulnerability leaks to form endpoints.

### HTTPS Behind a Reverse Proxy

If TLS terminates at a gateway, the backend must trust forwarded headers (`X-Forwarded-Proto`, client-certificate metadata) only from controlled proxies. Never trust arbitrary client-sent headers, and never use unverified proxy metadata to skip WSS4J.

## 18. PasswordDigest and BCrypt/Argon2: Choosing the Right Verification Model

UsernameToken Profile PasswordDigest needs the secret to recompute:

```text
Base64(
  SHA-1(nonceBytes || UTF8(Created) || UTF8(rawSecret))
)
```

Meanwhile, the database might store only:

```text
BCrypt(rawSecret)
```

BCrypt cannot be reversed to recover the original secret; nor can you pass the BCrypt hash string itself as a stand-in secret and expect standard PasswordDigest compatibility. **Never call `PasswordEncoder.matches(tokenDigest, bcryptHash)`.**

| Option | Scenario | Trade-Off |
|---|---|---|
| PasswordText + TLS + adaptive hash | Partner permits it and HTTPS/logging policies are sound | Raw PasswordText appears transiently in the message |
| X.509 WS-Security Signature | Message-level integrity/trust needed | PKI, signed-parts verification, rotation |
| mTLS + server authorization | Sufficient under transport trust model | Does not protect Body across intermediaries |
| PasswordDigest + secret backend | Legacy contract mandates digest, approved | Server must retrieve secret/secret-equivalent |
| Other token/profile | Both parties agree on a standard | Depends on specific validator/trust policy |

**Never weaken password storage by keeping plaintext in the database just to appease a legacy SOAP client.** If digest is mandatory, use an approved vault/HSM or compatible secret backend with rotation, least privilege, and proper WSS4J verification.

### Callback Path and Authentication for Digest

WSS4J can ask the callback for a secret to verify the digest. The callback **must not set an authenticated principal before WSS4J verifies the digest, nonce, and timestamp**. Only after verification should the integration layer connect the trusted identity to `UserDetails`/authorities and `SecurityContext`. A handler built for PasswordText + `AuthenticationManager` does not automatically support PasswordDigest.

### Do Not Write a Custom "SHA-1 Password Encoder"

The WS-Security digest is a legacy proof format, not a suitable password-storage hashing algorithm. Never replace BCrypt/Argon2 with a homegrown `SHA-1(password)`, and never drop Nonce/Created or replay caches to work around compatibility issues.

## 19. UsernameToken and XML Signature Have Separate Jobs

UsernameToken **authenticates credentials**; it does not sign `soap:Body`. For SOAP messages traversing gateways/intermediaries, if policy demands end-to-end integrity, add a WS-Security Signature covering:

- The actual business SOAP Body processed by the endpoint.
- The Timestamp if used for security decisions.
- WS-Addressing `To`/`Action` if they affect routing/operation.
- Custom tenant/authorization headers if they influence permission checks.
- MTOM/SwA attachment bytes per profile if binary payloads require integrity.

The receiver must verify **signature cryptography + trust + required signed parts + identity binding**, not merely "presence of `ds:Signature`." Never configure `validationActions="UsernameToken"` and assume the Body and Headers are signed.

## 20. Classifying SOAP Faults, HTTP Errors, and Authentication Failures

| Failure | Layer | Appropriate Behavior |
|---|---|---|
| Missing `wsse:Security` | WSS4J | Security rejection; endpoint does not run |
| Unknown username | Repository/provider | Reject without user enumeration |
| Wrong PasswordText | AuthenticationManager/PasswordEncoder | Reject without logging raw secrets |
| Disabled/locked account | UserDetails/provider | Reject even if password matches |
| Wrong PasswordDigest | WSS4J verifier | Reject with no fallback |
| Replayed/expired Nonce/Created | Replay/freshness policy | Reject |
| Valid credential, missing authority | Method security | AccessDenied, no commit |
| Valid role, wrong tenant/account | Application authorization | Reject, no commit |
| XML Body violates XSD | Parser/XSD/JAXB | Validation/contract Fault |
| Malformed XML/forbidden DOCTYPE | Message factory/parser | Protocol/parser failure |
| HTTP 401/403 before SOAP | HTTP filter/gateway | May contain no SOAP Envelope |
| TLS/mTLS failure | Transport | No SOAP Fault |
| HTTP 500 + SOAP 1.1 Fault | SOAP binding | Client classifies as valid SOAP Fault |
| Read timeout after payment | Transport/outcome | Server commit status unknown; reconcile |

Never include "user exists, wrong password," stored password hashes, tokens, keystores, or repository internals in SOAP Faults. Use grouped error codes, correlation IDs, and metadata-only logs. A security failure **must never** be caught and allowed to proceed as an anonymous success.

```java
// Anti-pattern: NEVER DO THIS.
try {
    verifyUsernameToken();
} catch (org.springframework.security.core.AuthenticationException ex) {
    // Swallowed error.
}
submitPayment();
```

These helper names illustrate the anti-pattern. When a token is invalid, business logic must not run; integration tests should assert zero DB side effects.

## 21. Client Side: Sending UsernameToken With WebServiceTemplate

For a SOAP client, `WebServiceTemplate` marshals the JAXB payload, while a client-side `Wss4jSecurityInterceptor` generates the outbound UsernameToken:

```java
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

Wss4jSecurityInterceptor outbound =
    new Wss4jSecurityInterceptor();

outbound.setSecurementActions("UsernameToken");
outbound.setSecurementUsername("partner-service-account");

// Incomplete: secret supplied via approved
// secrets manager/callback per WSS4J version.
// Never hard-code passwords in @Configuration.
```

This snippet shows only where securement and username sit; it is **incomplete** because secret/callback, PasswordText/Digest, and Nonce/Created must be configured per policy. Never cache a serialized `UsernameToken` for reuse; each SOAP message needs a fresh token/freshness metadata per profile. You still need TLS/hostname verification, HTTP timeouts, and WS-Security Signature if required by contract.

### PasswordText in Logs

`WebServiceTemplate`/interceptors can log SOAP Envelopes for debugging. **Never enable raw SOAP Header logging in production**, as it exposes PasswordText/nonces/tokens; for diagnostics, log only filtered operation, partner, outcome, duration, and correlationId.

## 22. Performance, Rate Limiting, and Resource Management

Every PasswordText authentication can trigger a DB lookup and BCrypt/Argon2 verification, which is **intentionally CPU-intensive** to deter password cracking. Design against DoS:

| Resource | Risk | Control |
|---|---|---|
| Password hashing CPU | Password spraying/brute force | Per-partner rate limits, concurrency caps |
| DB connection pool | Excessive UserDetails lookups | Bounded pool, timeouts, indexes |
| UserDetails cache | Stale revoked users/roles | Short TTL/invalidation, never cache raw secrets |
| Replay cache | Nonce floods or multi-replica bypass | Capacity/TTL caps, distributed consistency |
| XML parser | XXE, huge/deep XML | DTD off, size/depth limits |
| MTOM attachments | Large streams/heap/disk exhaustion | Per-part/total quotas, streaming |
| SecurityContext | User leakage across threads | Per-request cleanup/restore |
| HTTP pooled connections | Hanging on backend/remote | Lease/connect/read timeouts |
| Logs | Exposure of SOAP passwords/hashes | Masking, metadata-only logs |

Never wrap every `authenticate(...)` call in a global `synchronized` block; it creates an easy DoS bottleneck. Never cache a successful `Authentication` by username and reuse it on a subsequent request **without verifying the new token**. Never store mutable `currentUsername`/`currentPassword`/`lastAuthentication` fields on a singleton interceptor.

## 23. Unit Testing: UserDetailsService, PasswordEncoder, and AuthenticationManager

Before testing SOAP, prove core Spring Security behavior works:

- Existing username loads the expected password hash and authorities.
- PasswordText is verified accurately by `PasswordEncoder.matches(raw, storedHash)`.
- Missing username, bad password, disabled, and locked accounts are rejected.
- Valid user lacking WRITE authority cannot invoke `SubmitPayment`.
- Repository timeouts never degrade into authenticated or anonymous success.
- Revoked accounts and authority updates have cache invalidation.

Example unit test with a self-configured fixture:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;

class SoapIdentityTest {

    private AuthenticationManager manager;

    @Test
    void correctPasswordReturnsVerifiedPrincipal() {
        Authentication auth = manager.authenticate(
            UsernamePasswordAuthenticationToken.unauthenticated(
                "soap-payment-client",
                "synthetic-test-password"
            )
        );

        assertTrue(auth.isAuthenticated());
        assertTrue(auth.getAuthorities().stream()
            .anyMatch(authority -> "SOAP_PAYMENT_WRITE"
                .equals(authority.getAuthority())));
    }

    @Test
    void incorrectPasswordIsRejected() {
        assertThrows(AuthenticationException.class, () ->
            manager.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                    "soap-payment-client",
                    "incorrect-test-password"
                )
            )
        );
    }
}
```

This is a **JUnit fragment**; `manager` must still be injected/initialized in a fixture backed by a `UserDetailsService` with a **BCrypt hash generated from a test password**, never a bean holding production passwords. Do not run the class as-is with a null field. This test checks only the provider—it does **not** yet test WSS4J/UsernameToken.

### Account State Tests

| Test Data | Expected Result |
|---|---|
| Enabled user, valid hash | Authentication succeeds |
| Nonexistent username | `AuthenticationException`, no user enumeration |
| Wrong password | `AuthenticationException`, no `UserDetails` leaked |
| Locked account | Rejected even with correct password |
| Disabled account | Rejected even with correct password |
| Hash format mismatched with encoder | Rejected, no automatic NoOp fallback |
| READ-only authorities | Authentication passes; WRITE method denied |
| Revoked user still in cache | Request fails once policy invalidates cache |

## 24. Testing WSS4J Callbacks and SecurityContext

A well-scoped suite should assert:

1. Valid PasswordText → callback/bridge genuinely invokes `AuthenticationManager`.
2. Wrong PasswordText → security failure, endpoint does not run.
3. Disabled/locked user → never becomes an authenticated principal.
4. PasswordDigest is not accidentally accepted by a PasswordText-only handler via fallback.
5. Handler receiving Signature/decryption callback usages → never returns user passwords.
6. Authenticated principal inside the secured service matches the request.
7. Request missing a token → never runs under an authenticated principal.
8. After Fault/exception → `SecurityContext` is cleared/restored.
9. Concurrent clients A/B → usernames/authorities never mix.
10. Callback/shared beans never retain raw secrets or `SoapMessage` across calls.

### Special Scenario: Three Sequential Requests

```text
Request A:
  valid UsernameToken (userA)
  secured service sees userA

Request B:
  missing UsernameToken
  rejected before service
  never inherits userA

Request C:
  valid UsernameToken (userC)
  secured service sees userC, not userA
```

A unit test spawning a fresh thread per request can miss a `ThreadLocal` leak. Test through a **server thread pool reusing threads**, including error paths.

### MockWebServiceClient and MockWebServiceServer

`MockWebServiceClient` tests the **server-side `@Endpoint`/interceptor chain** in a Spring application context. Calling the helper `withPayload(...)` sends only the Body, so the message **lacks a UsernameToken**; with mandatory security, this must serve as a negative test.

`MockWebServiceServer` mocks a remote server for **outbound `WebServiceTemplate`**. A `payload(...)` matcher inspects only the XML Body and does not prove the client sent `wsse:Security`, exact nonce/Created/PasswordText profile, or that a real partner accepts it.

To test security SOAP Headers, use a WSS4J test client generating valid UsernameTokens, a security-aware matcher, or an HTTP/TLS integration test against a real verifier server. Never put real production passwords in fixtures.

## 25. Positive/Negative Test Matrix

| ID | Condition | Expectation |
|---|---|---|
| P01 | HTTPS + valid PasswordText + enabled user | Correct authenticated principal |
| P02 | READ user calls READ operation | Passes if object policy permits |
| P03 | WRITE user calls `SubmitPayment` for TENANT-A | Passes when tenant/resource policy holds |
| P04 | Fresh UsernameToken Nonce/Created | Freshness checks pass |
| P05 | Different XML prefix, identical QName | Endpoint/XSD mapping still succeeds |
| P06 | Retry with new nonce, same business `requestId` | No double submission |
| P07 | Legacy PasswordDigest + approved secret backend | Profile-compliant WSS4J verification |
| P08 | When required by policy, valid signed Body | Integrity verification passes |
| N01 | Missing `wsse:Security` | Rejected before business logic |
| N02 | Security Header present without UsernameToken | Rejected |
| N03 | Nonexistent username | Rejected without enumeration |
| N04 | Wrong PasswordText | Rejected without logging raw secret |
| N05 | Disabled/locked/expired account | Rejected even with correct password |
| N06 | PasswordText over plaintext HTTP | Transport policy rejects |
| N07 | PasswordDigest sent to PasswordText-only service | Rejected with no fallback |
| N08 | BCrypt hash used as raw secret for digest | Test catches flaw, refuses to accept |
| N09 | Replay of identical Nonce/Created | Rejected by replay cache |
| N10 | Expired Created or too far in the future | Rejected |
| N11 | READ user calls `SubmitPayment` | AccessDenied |
| N12 | WRITE user for unauthorized tenant | Object authorization rejects |
| N13 | WRITE user, `accountId` belongs to another tenant | Rejected without commit |
| N14 | Request XML invalid root QName/sequence/type | Contract validation failure |
| N15 | Policy requires XML Signature but only UsernameToken sent | Rejected |
| N16 | Valid callback yet `SecurityContext` lacks `Authentication` | Fails closed, no anonymous access |
| N17 | Request B inherits userA principal from reused thread | SecurityContext leak test catches failure |
| N18 | Concurrent requests overwrite shared `currentUsername` | Isolation test catches failure |
| N19 | Callback handler returns secret for unsupported usage | Rejected without leaking secret |
| N20 | HTTP route/operation bypasses WSS4J | Security bypass test catches failure |
| N21 | HTTP 401/403 before SOAP | Client classifies HTTP error properly |
| N22 | Untrusted TLS certificate | Handshake fails; verification never disabled |
| N23 | SOAP Fault leaks account existence/password/hash | Privacy test catches failure |
| N24 | Same `requestId` retried | Atomic idempotency; no duplicate payment |
| N25 | Password spraying / high error rate | Rate limits and alerting trigger |
| N26 | Recently revoked account with stale cache | Invalidated per policy; rejected |
| N27 | UserB sends spoofed `TenantContext` claiming TENANT-A | Rejected by identity/integrity policy |
| N28 | Async worker uses stale `SecurityContext` | Context/job scope test catches failure |

**N11–N13/N27 verify authorization**, not authentication; **N16–N18** verify thread context and principal isolation. Never assert HTTP status alone: verify **the business service did not run and the DB did not commit** for rejected cases.

## 26. HTTP/TLS Integration Test: Proving End-to-End Security

An isolated test server should wire the real stack: `SecurityFilterChain`, `MessageDispatcherServlet`, WSS4J, Spring Security provider, endpoint bean, and HTTP/TLS sender.

```mermaid
sequenceDiagram
    participant C as Spring-WS test client
    participant T as TLS / HTTP gateway
    participant W as Spring-WS / WSS4J
    participant A as AuthenticationManager
    participant S as Secured payment service
    C->>T: HTTPS POST + UsernameToken
    T->>W: SOAP message
    W->>A: Validate username/password type
    A-->>W: Verified principal / reject
    alt Authenticated + authorized
        W->>S: SubmitPayment
        S-->>C: SOAP response
    else Invalid token, role or tenant
        W-->>C: Fault / rejection
        Note over S: No business side effect
    end
```

Minimum test suite:

1. UsernameToken PasswordText over HTTPS succeeds.
2. Untrusted TLS certificate / wrong hostname / invalid mTLS rejected.
3. HTTP request missing `wsse:Security` rejected across all SOAP mappings.
4. Wrong password or disabled/locked user rejected.
5. READ user cannot invoke WRITE.
6. WRITE user can act only on assigned tenants.
7. Nonce replay blocked across multiple replicas if topology requires it.
8. Legitimate retry with new nonce and same `requestId` does not double-charge.
9. SOAP 1.1/1.2 matches the binding in use—not merely tweaking Content-Type.
10. Unsigned Body when policy requires signature → rejected.
11. Sequential A/B/C requests on a thread pool → no `SecurityContext` leak.
12. Account rotation/revocation and cache invalidation.
13. HTTP 401/403 distinguished from WSS4J SOAP Faults.
14. Parser/authentication failures do not leak connection leases or raw streams.
15. Logs/audit contain no raw PasswordText, stored hashes, or full SOAP Envelopes.

**Never rely solely on in-memory mocks** to conclude that TLS, nonce caches, thread reuse, and filter-chain-to-Spring-WS policies work properly.

## 27. Troubleshooting: Valid Username Yet SOAP Still Fails

| Symptom | Possible Cause | What to Check |
|---|---|---|
| HTTP 401 before SOAP | Filter requires another HTTP auth | Inspect `SecurityFilterChain` |
| HTTP 403 with valid token | CSRF/method security/HTTP policy | Distinguish HTTP vs. SOAP rejection |
| SOAP Fault missing UsernameToken | Client didn't generate `wsse:Security` | Check outbound securement |
| Callback never invoked | Interceptor/`validationActions` not attached | Inspect server chain |
| `UserDetailsService` never called | Digest path uses different secret lookup | Check PasswordText vs. Digest |
| `UserDetails` loaded, auth still fails | Encoder/hash/status mismatch | Inspect provider and account flags |
| Digest always fails for valid username | Backend stores only BCrypt | Pick a compatible architecture |
| `@PreAuthorize` fails on valid token | Context not populated or missing role | Check `Authentication` inside service |
| `@PreAuthorize` doesn't run at all | Self-invocation or bypassed proxy | Invoke a separate secured bean |
| Role sufficient, tenant denied | Object authorization blocking | Check membership/ownership |
| Failures spike under concurrency | Shared callback state/context leak | Per-request state and cleanup |
| Revoked user still succeeds | Stale cache | TTL/invalidation |
| Replay succeeds across replicas | Local JVM cache only | Shared replay state |
| Fault reveals account status | Overly detailed mapper | Sanitize |
| HTTP 500 HTML parsed as SOAP | Gateway/proxy error | Check Content-Type/Envelope |
| UsernameToken passes, Signature fails | Separate message integrity policy | Check signed parts/trust |
| Retry creates duplicate transaction | Missing idempotency | Atomic dedup + reconciliation |

### Layered Debugging Procedure

1. Check TLS/HTTP filters before SOAP.
2. Inspect Envelope version and `wsse:Security`/UsernameToken type.
3. Confirm WSS4J requires UsernameToken and uses a version-compatible callback handler.
4. For PasswordText, verify `AuthenticationManager`/`UserDetailsService`/`PasswordEncoder`.
5. For Digest, verify secret source/digest path; never pass `bcryptHash` as raw secret.
6. Check nonce, Created, replay cache, and rate limits.
7. Verify principal/authorities inside the secured service.
8. Verify `@PreAuthorize`, tenant membership, and account ownership.
9. Verify XSD QName and Signature if policy requires them.
10. Classify SOAP Faults, HTTP 401s, and transport errors without logging tokens.
11. Reproduce cleanly in a controlled test and add a regression test.

## 28. Hands-On Exercise: Authenticating Two Service Accounts for SubmitPayment

**Context:** A SOAP service has two service accounts; production stores **adaptive hashes**, and credentials are issued/rotated via a dedicated pipeline:

```text
partner-readonly:
  authorities: SOAP_PAYMENT_READ
  tenants: TENANT-A

partner-payments:
  authorities: SOAP_PAYMENT_READ, SOAP_PAYMENT_WRITE
  tenants: TENANT-A, TENANT-B
```

The XSD contract `SubmitPaymentRequest` contains `requestId`, `tenantId`, `accountId`, `amount`, and `currency`.

### Tasks

1. Create a `UserDetailsService` loading username/hash/status/authorities.
2. Configure `PasswordEncoder` and `AuthenticationManager`/`DaoAuthenticationProvider`.
3. Build a callback bridge properly handling WSS4J UsernameToken PasswordText.
4. Attach `Wss4jSecurityInterceptor` to all protected endpoints.
5. Configure TLS/mTLS as required; never log raw UsernameTokens.
6. Enforce Nonce/Created/replay and per-partner rate limits.
7. Ensure `Authentication` context reaches the service and is cleaned up afterward.
8. Enable `@EnableMethodSecurity` and protect `SubmitPayment` with `@PreAuthorize`.
9. Verify tenant/account from the trusted principal rather than trusting Body strings.
10. Enforce XSD validation and idempotency using the same `requestId` on retries.
11. Test missing token, wrong password, disabled/locked user.
12. Test read-only user submitting a payment → rejected.
13. Test payment user on TENANT-A passes, TENANT-C fails.
14. Test replay and a valid retry with a fresh nonce.
15. Test concurrent A/B requests without `SecurityContext` cross-talk.
16. Test that PasswordDigest does not silently fall back to PasswordText.
17. Test safe SOAP Faults and HTTP error classification.
18. Test over real HTTP/TLS, not just Body matchers.

### Self-Check Questions

1. Does `UserDetailsService` compare passwords itself?
2. How does `AuthenticationManager` differ from `UserDetailsService`?
3. Why can PasswordText over TLS use BCrypt hashes?
4. Why cannot standard Digest be verified using only a stored BCrypt hash?
5. Does UsernameToken automatically sign the SOAP Body?
6. Do Nonce/Created stop replay without recording seen nonces?
7. Does a WRITE role grant access to every tenant?
8. Does callback success prove `SecurityContextHolder` is populated?
9. Why shouldn't a mutable `currentUser` field live on a singleton interceptor?
10. Why might `@PreAuthorize` fail to run during self-invocation?
11. Must an HTTP filter returning 401 produce a SOAP Fault?
12. Does `permitAll()` on an HTTP filter make the SOAP endpoint public?
13. Should retrying the same payment generate a new nonce or a new `requestId`?
14. Why shouldn't a SOAP request's `SecurityContext` be placed directly into a background queue?
15. Should you tell the client "user exists, wrong password"?
16. Does a `payload(...)`-only test prove UsernameToken was sent?
17. When is WS-Security XML Signature needed in addition to UsernameToken?
18. Which test detects userA leaking into request B?

### Reference Answers

| Question | Answer |
|---|---|
| 1 | No; it loads `UserDetails`/hash/status/authorities. |
| 2 | Manager orchestrates providers to verify credentials; service loads user data. |
| 3 | `PasswordEncoder.matches(raw,hash)` via AuthenticationManager; TLS/logs protect raw tokens. |
| 4 | Digest needs the secret to recompute over nonce + Created; bcrypt cannot be reversed. |
| 5 | No; Signature requires a separate action/policy. |
| 6 | No; a replay cache and time window are required. |
| 7 | No; tenant/resource-level authorization is a separate condition. |
| 8 | No; a plain callback may only return a secret. |
| 9 | Concurrent requests can mix up users. |
| 10 | Self-invocation can bypass the Spring AOP proxy. |
| 11 | No; HTTP filters can reject before Spring-WS runs. |
| 12 | Only allows requests to reach SOAP; WSS4J + authorization must still block anonymous access. |
| 13 | Fresh nonce; keep the same business `requestId` for the same transaction. |
| 14 | Context is request-scoped and may expire or leak identities. |
| 15 | No; prevent user enumeration. |
| 16 | No; it only checks the Body, not the full Security Header. |
| 17 | When end-to-end message integrity/signed parts are required. |
| 18 | Valid A, rejected missing-token B, valid userC on reused threads. |

## 29. Production Checklist

- [ ] XSD/WSDL, SOAP version, and QNames match the contract.
- [ ] UsernameToken PasswordText/Digest profile agreed upon by both sides.
- [ ] TLS/mTLS/truststore/hostname validation tested.
- [ ] HTTP filters and Spring-WS mappings have no bypass paths.
- [ ] WSS4J validation mandates the token and fails closed when missing/invalid.
- [ ] Callback handler matches the Spring-WS/WSS4J version and token type.
- [ ] `UserDetailsService` loads hashes/status/authorities from a trusted repository.
- [ ] `AuthenticationManager`/provider uses `PasswordEncoder`; never compare hashes with `equals`.
- [ ] PasswordDigest never treats a BCrypt hash as the raw secret.
- [ ] Never transmit PasswordText over plaintext HTTP or log full SOAP Headers.
- [ ] Nonce/Created, replay TTL/cache, clock skew, and rate limits have explicit policies.
- [ ] `Authentication`/authorities are present in the request's `SecurityContext`.
- [ ] `SecurityContext` cleared/restored after Faults/exceptions; concurrency tests pass.
- [ ] Method security invoked via bean proxies with consistent authority names.
- [ ] Tenant/resource authorization uses verified identity, never trusting Body hints.
- [ ] Account revocation/lockout, credential rotation, and cache invalidation have runbooks.
- [ ] XML parser, schema imports, and SOAP Body/MTOM resource limits are hardened.
- [ ] If needed, WS-Security Signature protects the Body and critical headers.
- [ ] Idempotency/reconciliation handles post-timeout retries.
- [ ] SOAP Faults/HTTP errors never leak account existence/tokens/passwords/hashes.
- [ ] Unit/mock/integration tests cover negative cases and context isolation.
- [ ] Logging/metrics track P95/P99, auth failures, and replays/denials with safe metadata.

## 30. Summary

Spring Security's `UserDetailsService` **does not verify SOAP UsernameTokens by itself**. It only loads `UserDetails`: username, password hash, account status, and authorities. `AuthenticationManager`/`DaoAuthenticationProvider` together with `PasswordEncoder` verify credentials in the proper **PasswordText** flow; `Wss4jSecurityInterceptor` and callback integrations connect WS-Security SOAP Headers to the authentication system. Supporting **PasswordDigest**, propagating `Authentication` into `SecurityContextHolder`, and cleaning up afterward must be verified against your exact token path and library version.

**PasswordText and PasswordDigest are not equivalent.** PasswordText over TLS with BCrypt/Argon2 can be a sound choice when the contract permits; standard PasswordDigest requires a secret to recompute the digest from nonce + Created and cannot simply substitute a stored bcrypt hash as the password. Both still require replay protection, resource limits, and secret management. UsernameToken also does not sign the SOAP Body or replace TLS/mTLS.

A secure SOAP system requires the **right principal on the right request**, `@PreAuthorize`/business services enforcing authorities and tenant/resource ownership, failing closed when tokens are missing/invalid, and zero side effects before authentication/authorization. Combining contract-first XSD/WSDL, WSS4J callbacks, Spring Security, safe SOAP Faults, and thorough HTTP/TLS testing ensures consistent identity verification, prevents `SecurityContext` leaks, and enforces each partner's exact permissions.
