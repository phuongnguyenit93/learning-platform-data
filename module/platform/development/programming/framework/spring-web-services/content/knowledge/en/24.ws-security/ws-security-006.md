# CallbackHandler and Retrieving Credentials from Managed Sources

## 1. Why Does WS-Security Need a CallbackHandler?

In enterprise SOAP systems, **WS-Security** protects messages at the SOAP layer via UsernameToken, XML signatures, XML encryption, Timestamps, and other agreed authentication mechanisms. A Spring Web Services (Spring-WS) application can use `Wss4jSecurityInterceptor` backed by **Apache WSS4J** to validate incoming messages or secure outgoing ones.

A crucial question is: **where does WSS4J obtain passwords, shared secrets, or private-key unlock passwords?** You cannot hard-code partner passwords inside a controller or pull a string from a SOAP Header and assume it is authenticated. Instead, WSS4J uses the **JAAS `CallbackHandler`** contract: the engine specifies the kind of material it needs along with an identifier and purpose, and the application returns the authorized credential.

For example, a shipment-tracking service receiving requests from a partner with UsernameToken:

- The partner sends `wsse:Username` as `partner-a` and a policy-compliant token.
- WSS4J parses UsernameToken and asks the callback for the **shared secret registered for `partner-a`**.
- The callback queries a managed source, such as a secret manager, and populates the secret on the callback object.
- **WSS4J** verifies PasswordText/PasswordDigest according to token format and policy.
- After authentication succeeds, the application layer still enforces permissions on the requested `accountId` or `shipmentId`.

This is the topic of **"CallbackHandler and Retrieving Credentials from Managed Sources"** in the **WS-Security** chapter of the **SPRING_WEB_SERVICES** module. The module spans **contract-first** SOAP development, XSD/WSDL design, JAXB/OXM, endpoints and clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing for reliable enterprise integration.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `javax.security.auth.callback.CallbackHandler` in WSS4J.
2. Distinguish **the callback providing secrets** from **WSS4J validating tokens** and **the application enforcing authorization**.
3. Identify `WSPasswordCallback` requests via `getIdentifier()` and `getUsage()`.
4. Retrieve credentials from a secret manager, vault, or controlled internal provider.
5. Configure `Wss4jSecurityInterceptor.setValidationCallbackHandler(...)` in Spring-WS.
6. Understand why PasswordDigest cannot be verified using a standalone one-way bcrypt hash.
7. Distinguish UsernameToken shared secrets, private-key passwords, symmetric keys, and certificate trust.
8. Design rotation, caching, partner/tenant scoping, and fail-closed behavior.
9. Test callbacks, SOAP security interceptors, timestamps, nonces, replay, and access control.
10. Keep secrets out of logs, SOAP Faults, metrics, config files, and source repositories.

## 2. Authentication Boundaries in SOAP Integrations

A SOAP request can cross multiple layers:

```mermaid
flowchart TD
    A[Partner SOAP client] --> B[HTTPS / TLS / mTLS]
    B --> C[HTTP authentication at proxy/gateway]
    C --> D[SOAP Envelope and wsse:Security]
    D --> E[WSS4J security interceptor]
    E --> F[CallbackHandler]
    F --> G[Managed credential source]
    G --> F
    F --> E
    E -->|Authentication succeeds| H[Spring-WS endpoint]
    H --> I[Application authorization]
    I --> J[Business use case]
    E -->|Authentication fails| X[Security fault / rejection]
```

| Layer | What does it verify? | Material used |
| --- | --- | --- |
| TLS | Is the sender securely connected to the right server? | Server certificate, truststore |
| mTLS | Does the client hold an approved certificate? | Client cert, private key, CA |
| HTTP authentication | Does the gateway/origin accept the HTTP caller? | `Authorization`, credential provider |
| **WS-Security** | Do SOAP tokens, signatures, timestamps, and encryption satisfy policy? | UsernameToken secret, signing key, trust config |
| **Authorization** | Does the authenticated caller have permission for the requested resource? | Trusted principal and domain policy |
| Business validation | Is the command valid by data/state rules? | XSD, commands, domain invariants |

**The `CallbackHandler` in this lesson belongs to the WSS4J boundary.** It does not configure HTTP Basic/proxies, replace TLS truststores, replace JAXB validation, or decide which shipments a caller may view.

## 3. Anatomy of a UsernameToken

An illustrative SOAP 1.1 Header with UsernameToken **PasswordText for test environments only**:

```xml
<soapenv:Envelope
  xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
  xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
  xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
  xmlns:sh="urn:example:shipment:v1">
  <soapenv:Header>
    <wsse:Security soapenv:mustUnderstand="1">
      <wsu:Timestamp wsu:Id="TS-1">
        <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
        <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
      </wsu:Timestamp>
      <wsse:UsernameToken wsu:Id="UT-1">
        <wsse:Username>partner-a</wsse:Username>
        <wsse:Password
          Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">DEMO-ONLY-SECRET</wsse:Password>
      </wsse:UsernameToken>
    </wsse:Security>
  </soapenv:Header>
  <soapenv:Body>
    <sh:GetShipmentStatusRequest>
      <sh:shipmentId>SHP-1042</sh:shipmentId>
    </sh:GetShipmentStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

**Never send this example to production.** The sample password is test data; the Timestamp only illustrates structure and will expire. A real message must satisfy the exact timing, nonce/replay, SOAP version, and protection policies agreed with your partner.

### 3.1. What the Callback Must Not Trust

- `wsse:Username` is a **sender-declared identifier**, not an authenticated principal yet.
- `wsse:Password` is a **proof/candidate** from the message, not the source of truth for the registered secret.
- `accountId` in the Body does not replace authentication.
- A custom `TenantCode` Header does not verify the tenant.
- The presence of `wsse:Security` does not mean signatures or UsernameTokens have been verified.

WSS4J must validate all policy conditions **before** the business layer trusts any identity.

## 4. Which Java Contract Is CallbackHandler?

`CallbackHandler` belongs to Java's authentication APIs:

```java
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;
import java.io.IOException;

public interface CallbackHandler {
    void handle(Callback[] callbacks)
        throws IOException, UnsupportedCallbackException;
}
```

This is the API signature description, **not an interface to re-declare** in your project.

In Spring Framework 6 / Spring-WS 4.x using Jakarta EE for JAXB/SAAJ, **JAAS `CallbackHandler` stays in `javax.security.auth.callback`**—it does not move to `jakarta.security.auth.callback`.

WSS4J passes an array of callbacks; a handler may receive multiple callbacks in **a single invocation**, so never inspect only index zero and ignore the rest.

### 4.1. Callbacks by Purpose, Not String Shape

WSS4J uses `org.apache.wss4j.common.ext.WSPasswordCallback` to request material. Common members:

```java
String id = passwordCallback.getIdentifier();
int usage = passwordCallback.getUsage();
passwordCallback.setPassword(secret);
```

- `identifier` can be a username or a key alias depending on the request type.
- `usage` specifies **the kind of material the engine needs**.
- `setPassword(String)` supplies the password/shared secret to WSS4J.
- Some usages require `setKey(byte[])` or `setCustomToken(Element)` instead of `setPassword`.

Do not assume `getIdentifier()` is always a human SOAP user account; for signing/decryption, it is usually a **key alias**.

## 5. Key `WSPasswordCallback` Usages

| Usage | Typical side | What does WSS4J need? | Data the application must manage |
| --- | --- | --- | --- |
| `USERNAME_TOKEN` | Inbound and some outbound flows | Secret for UsernameToken creation/validation | Shared secret or password-equivalent per profile |
| `SIGNATURE` | Outbound signing | Password to unlock private key by alias | Key-entry password, not the entire private key |
| `DECRYPT` | Inbound decryption | Password to unlock decryption private key | Decryption key-entry password |
| `SECRET_KEY` | Depends on security action | Symmetric key bytes | Symmetric key material provisioned for purpose |
| `SECURITY_CONTEXT_TOKEN` | Secure conversation | Key associated with token | Security context key |
| `CUSTOM_TOKEN` | Custom token resolution | DOM Element of token | Safely managed/issued token |
| `PASSWORD_ENCRYPTOR_PASSWORD` | Crypto property handling | Master password to decrypt protected properties | Master secret per chosen encryptor |

Names and semantics correspond to WSS4J 2.x. Check the actual API for your dependency version because not every flow uses every usage code.

### 5.1. Mandatory Rule

**Never return the same password for every usage** simply because `WSPasswordCallback` exposes `setPassword`. UsernameToken shared secrets, private-key passwords, and master secrets for encrypted properties have **distinct purposes, scopes, and lifecycles**.

If a callback is responsible only for `USERNAME_TOKEN` and receives `SIGNATURE` or `DECRYPT`, the safe behavior is to **reject unsupported usages**. Never silently return another secret.

## 6. CallbackHandler Is Not an AuthenticationManager

WSS4J calls `CallbackHandler` to **provide material**. For UsernameToken PasswordDigest, the normal flow is:

1. WSS4J parses `Username` and token data.
2. It invokes the callback to fetch the server-managed secret.
3. The handler supplies the secret matching the identifier/usage.
4. WSS4J computes and compares the digest per the UsernameToken profile.
5. WSS4J checks timestamp, nonce, replay, and remaining actions per policy.
6. Upon success, the application can construct/receive a trusted principal via security integration.
7. The application enforces **authorization** on resources.

A custom callback **must not manually compare SOAP digests with a homegrown algorithm**, or create a `SecurityContext` authentication merely upon seeing a username. Doing so risks bypassing timestamps/replay, key derivation, algorithm policies, and WSS4J validation.

### 6.1. What Do Exceptions Signal?

- `UnsupportedCallbackException`: the callback type or usage is unsupported by the implementation.
- `IOException`: required credentials cannot be supplied or the secret source errored.
- Rejecting a disallowed identifier should map to a **generic public authentication error**, without disclosing whether an account exists.
- Vault/network outages are infrastructure errors, yet **must never fail open** with a default secret.

In internal logs, categorize lookup errors for operations; in public SOAP Faults, limit detail per security policy.

## 7. What Counts as a Managed Credential Source?

A **managed credential source** may be:

- A secrets manager/Vault with access control, auditing, rotation, and secret versioning.
- An internal key/secret service protected by workload identity.
- An external KMS/HSM exposing signing/decryption APIs without exporting private keys (not necessarily mapping to a `String password`).
- An application config provider populated via deployment secret injection with restricted read access.
- A user directory/identity service when paired with Spring Security handlers and compatible validation.
- A PKCS#12/JKS keystore whose password comes from a secret manager, alongside policy-governed certificate trust.

Never treat the following as "safely managed" merely because code can read them:

- Hard-coded password strings in `@Configuration`.
- Plaintext secrets in Git repositories or sample WSDLs.
- Passwords placed in the SOAP Body or arbitrary custom Headers.
- Config files with live secrets committed or echoed to logs.
- Passwords read directly from unauthenticated request parameters.
- A static global map of passwords with no rotation or audit trail.

### 7.1. Separating Identities

| Identity/material | Example | Used where |
| --- | --- | --- |
| Application workload identity | Kubernetes/host service account | Authenticating to the secret manager |
| UsernameToken identity | `partner-a` | Selecting shared secret per profile |
| HTTP Basic identity | `http-service-a` | HTTP `Authorization` |
| mTLS client identity | Certificate subject/SAN | TLS handshake |
| Keystore alias | `shipment-signer-v2` | Opening key for signing/decryption |
| Domain principal | Authenticated `partner-a` | Authorization on accounts/shipments |

A partner may use different identities across layers; never take a UsernameToken username and guess keystore aliases or secret-manager paths unless explicitly specified by contract.

## 8. An Interface Boundary for Managed Secrets

To stay decoupled from a specific Vault/KMS SDK, use a minimal abstraction:

```java
import java.io.IOException;

public interface WssCredentialSource {

    /**
     * Returns a wipeable copy of the shared secret.
     * null if username is disallowed/does not exist.
     * Caller owns the char[] and must clear it after use.
     */
    char[] loadUsernameTokenSecret(String username)
            throws IOException;
}
```

This is an **application abstraction**, not a built-in Spring-WS class. Benefits:

1. The callback knows nothing about Vault tokens/APIs.
2. Tests can inject a fake source.
3. Secret access is isolated in a reviewable module.
4. Backends can be swapped during cloud/provider migrations.
5. One central place enforces timeouts, caching, rotation, and auditing.

### 8.1. Why Return `char[]`?

`char[]` can be overwritten after use; `String` is immutable and provides no API to wipe its contents from the heap.

However, `WSPasswordCallback.setPassword(...)` takes a **`String`**, so the callback eventually creates or passes a `String` containing the secret. **Do not claim clearing `char[]` removes all copies from the heap.** The goal is minimizing copies and exposure lifetime; when the `String` is garbage-collected is not fully under application control.

For private keys and HSMs, a better approach is avoiding exporting key material altogether when the library/provider supports key handles or provider-backed crypto APIs.

## 9. Never Construct Vault Paths Directly from SOAP Usernames

A design flaw:

```java
// Anti-pattern: username comes from SOAP, unauthenticated.
String ref = "secrets/partners/" + username;
char[] secret = vault.readSecret(ref);
```

Even if path traversal is blocked, this lets any caller pick arbitrary **secret refs** to probe or enumerate identities outside policy. Use a **fixed allowlisted mapping** from public usernames to application-managed secret references.

### 9.1. Secret Provider and Allowlisted Mapping

```java
import java.io.IOException;
import java.util.Map;

public interface ManagedSecretProvider {
    /**
     * Each call returns a fresh char[] that the caller may wipe.
     * secretRef must originate from trusted configuration.
     */
    char[] readCharacters(String secretRef) throws IOException;
}

public final class AllowlistedWssCredentialSource
        implements WssCredentialSource {

    private final Map<String, String> refs;
    private final ManagedSecretProvider provider;

    public AllowlistedWssCredentialSource(
            Map<String, String> allowedUsernameToSecretRef,
            ManagedSecretProvider provider) {

        this.refs = Map.copyOf(allowedUsernameToSecretRef);
        this.provider = provider;
    }

    @Override
    public char[] loadUsernameTokenSecret(String username)
            throws IOException {

        if (username == null || username.length() > 128) {
            return null;
        }

        String secretRef = refs.get(username);
        if (secretRef == null) {
            return null;
        }

        return provider.readCharacters(secretRef);
    }
}
```

`secretRef` values are **operator-configured internal identifiers**, not passwords. `Map.copyOf` produces a read-only copy of the mapping, preventing concurrent mutation during authentication. `ManagedSecretProvider` should only be granted permissions to those explicitly provisioned secret refs.

If multiple tenants share identical usernames, do not key by username alone: scope the key by a **trusted partner binding from endpoint/mTLS/gateway**. Never incorporate an unauthenticated tenant value from the SOAP Body into secret lookups.

### 9.2. Conditional Caching

A remote secret manager incurs latency, quotas, and network failures. Querying it on every SOAP message can bottleneck authentication or trigger a self-inflicted DoS.

A secure cache may be used if:

- Keys use **trusted secretRef + version/realm**, never raw arbitrary paths.
- TTL is short, with bounded entry counts and concurrency limits.
- Every consumer receives a copied buffer, never a mutable reference held by the cache.
- Rotation/revocation triggers invalidation rather than serving stale credentials indefinitely.
- Values are never logged or serialized into dumps.
- Cache misses/unavailable secret sources fail closed per policy.

Never assume any caching library guarantees perfect memory zeroization inside the JVM.

## 10. Writing a CallbackHandler for UsernameToken Secrets

The example below handles only `USERNAME_TOKEN`. It **does not parse tokens from SOAP**, verify PasswordDigest itself, or accept private-key callbacks.

```java
import java.io.IOException;
import java.util.Arrays;

import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;

import org.apache.wss4j.common.ext.WSPasswordCallback;

public final class ManagedUsernameTokenCallbackHandler
        implements CallbackHandler {

    private final WssCredentialSource credentialSource;

    public ManagedUsernameTokenCallbackHandler(
            WssCredentialSource credentialSource) {
        this.credentialSource = credentialSource;
    }

    @Override
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {

        for (Callback callback : callbacks) {
            if (!(callback instanceof WSPasswordCallback password)) {
                throw new UnsupportedCallbackException(
                        callback, "Unsupported WS callback type");
            }

            if (password.getUsage()
                    != WSPasswordCallback.USERNAME_TOKEN) {
                throw new UnsupportedCallbackException(
                        callback, "Unsupported WS credential purpose");
            }

            char[] secret;
            try {
                secret = credentialSource.loadUsernameTokenSecret(
                        password.getIdentifier());
            } catch (IOException lookupFailure) {
                // Provider records sanitized internal audit/metrics;
                // never propagate raw secret-manager errors to the SOAP stack.
                throw new IOException(
                        "Authentication material unavailable");
            }

            if (secret == null || secret.length == 0) {
                throw new IOException(
                        "Authentication material unavailable");
            }

            try {
                // WSS4J API expects String; never log or cache this String.
                password.setPassword(new String(secret));
            } finally {
                Arrays.fill(secret, '\0');
            }
        }
    }
}
```

This uses **WSS4J 2.x** (`org.apache.wss4j.common.ext`) and Java 17+ (`instanceof` pattern matching). To run, implement `WssCredentialSource` and configure the secret provider and Spring-WS interceptor as shown in the next sections.

### 10.1. What Is Good About This Callback?

- Processes **every element** in `Callback[]`.
- Rejects out-of-scope callback types/usages.
- Retrieves secrets only through a managed interface.
- Never stores secrets in static fields or logs.
- Wipes the `char[]` buffer received by the callback.
- Prevents unknown usernames from reading arbitrary secret paths.
- Gives identical generic failure behavior for unknown users and missing secrets.

### 10.2. Known Limitations

- `setPassword(String)` allocates/passes a `String` secret whose heap lifetime cannot be immediately erased.
- Secret lookup exceptions can stall calls; enforce timeouts, connection pools, and bounded retries in the provider.
- The secret-manager adapter must record sanitized internal audit events; the callback throws only a generic message, never passing raw provider errors containing secret references/endpoints to the SOAP fault mapper.
- If the secret manager returns null or throws `IOException`, the outcome must **reject**, never falling back to demo values.
- This single handler **does not unlock private keys** for `SIGNATURE`/`DECRYPT`. If operations need those usages, design separate purpose-scoped handlers.
- Calling `setPassword` does not mean authentication succeeded; WSS4J still has to verify the token.
- A singleton handler may be shared if its dependencies are thread-safe; never store per-request usernames/passwords in mutable fields.

## 11. Wiring CallbackHandler into the Spring-WS Interceptor

In Spring-WS 4.x, `Wss4jSecurityInterceptor` accepts a `CallbackHandler` via `setValidationCallbackHandler(...)`.

```java
import java.util.List;
import javax.security.auth.callback.CallbackHandler;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class ShipmentWsSecurityConfig implements WsConfigurer {

    private final CallbackHandler usernameTokenHandler;

    public ShipmentWsSecurityConfig(
            CallbackHandler usernameTokenHandler) {
        this.usernameTokenHandler = usernameTokenHandler;
    }

    @Bean
    public Wss4jSecurityInterceptor shipmentWsSecurity() {
        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();

        interceptor.setValidationActions(
                "UsernameToken Timestamp");

        interceptor.setValidationCallbackHandler(
                usernameTokenHandler);

        interceptor.setValidationTimeToLive(300);
        interceptor.setTimestampStrict(true);

        return interceptor;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(shipmentWsSecurity());
    }
}
```

**Register the callback handler bean** and its `WssCredentialSource` dependency in the application context; `CallbackHandler` is a JAAS interface and is not auto-instantiated by Spring without bean registration.

### 11.1. Why Both UsernameToken and Timestamp?

`validationActions = "UsernameToken Timestamp"` mandates both checks per policy. The SOAP sample in Section 3 has both a standalone `wsu:Timestamp` and `wsse:UsernameToken`.

A `wsu:Created` **inside UsernameToken** does not automatically satisfy a separate `Timestamp` action; never configure both actions while sending only UsernameToken expecting the server to accept it. Test with real SOAP messages.

### 11.2. An Interceptor Bean Alone Is Not Enough Until Attached to the Chain

`@Bean Wss4jSecurityInterceptor` only instantiates the object. `WsConfigurer.addInterceptors(...)` registers it onto the Spring-WS endpoint interceptor chain per standard configuration. If your app has multiple Spring-WS contexts, verify the interceptor runs on the exact `MessageDispatcher` serving sensitive endpoints.

Run an integration test with an invalid UsernameToken and assert **the application use case was never called**. If the endpoint still executes, configuration failed even though all beans exist.

### 11.3. Versions and SOAP Factory

The modern Spring-WS package is `org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor`; very old Spring-WS documentation uses `wss4j`. On Spring-WS 4.x, the interceptor uses WSS4J 2.x and pairs with `SaajSoapMessageFactory` per docs. Verify compatible Spring Framework/Jakarta XML/SAAJ versions instead of copying Spring-WS 2.x configurations verbatim.

## 12. Creating Beans Backed by a Managed Secret Manager

Illustrative wiring:

```java
import java.util.Map;
import javax.security.auth.callback.CallbackHandler;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManagedCredentialConfiguration {

    @Bean
    public WssCredentialSource wssCredentialSource(
            ManagedSecretProvider provider) {

        return new AllowlistedWssCredentialSource(
            Map.of(
                "partner-a", "prod/soap/inbound/partner-a/v1",
                "partner-b", "prod/soap/inbound/partner-b/v2"
            ),
            provider
        );
    }

    @Bean
    public CallbackHandler usernameTokenHandler(
            WssCredentialSource source) {

        return new ManagedUsernameTokenCallbackHandler(source);
    }
}
```

Here, strings like `prod/soap/...` are **references**, not secret values. In production, load mappings from access-controlled configuration rather than hard-coding environment-specific refs inside a reusable library; preserve environment and deployment separation.

`ManagedSecretProvider` is an application **port**; real adapters can use Vault, AWS/GCP/Azure secret stores, or an internal credential service depending on the environment. Provider choice does not affect the SOAP contract as long as lookup, rotation, and security policy semantics hold.

### 12.1. Least Privilege for the Service Identity

The workload identity used by the app to call the vault needs only:

- Read access to the exact provisioned prefix/refs.
- No permission to list all tenants unless strictly needed.
- No permission to create/modify/delete secrets when only authenticating.
- Audit logs keyed by secret ref/request category without secret values.
- Network egress/endpoint allowlists to the secret service.
- No sharing of one vault token across unrelated applications.

If the service is compromised, narrow permissions limit blast radius to unrelated secrets.

## 13. How Do PasswordText and PasswordDigest Differ?

The WS-Security UsernameToken Profile defines two common representations:

- **PasswordText**: password or password-equivalent appears in the token in readable form if the unencrypted SOAP message is inspected.
- **PasswordDigest**: a digest computed from nonce, timestamp, and shared secret per profile without sending the literal shared secret as PasswordText.

Logical representation:

\[
\text{PasswordDigest} =
\operatorname{Base64}\left(
\operatorname{SHA1}(
\text{nonceBytes}\,\Vert\,\text{createdUtf8}\,\Vert\,\text{secretUtf8})
\right)
\]

Where `nonceBytes` is the **Base64-decoded bytes** of `wsse:Nonce`, not the Base64 string characters; `createdUtf8` is the UTF-8 bytes of the timestamp inside `wsu:Created`; and `secretUtf8` is the secret bytes per profile.

**This is a legacy interoperability mechanism for the UsernameToken standard, not a modern database password-hashing algorithm.** Avoid re-implementing the algorithm outside WSS4J when the engine provides a profile-tested implementation.

### 13.1. PasswordDigest Does Not Replace HTTPS or XML Signature

- Digest **does not** encrypt the SOAP Body.
- Digest does not sign any business fields in the SOAP Body.
- Digest alone does not stop all replays if the receiver omits timestamp/nonce/cache checks.
- SHA-1 is a historical part of the UsernameToken profile; never take its presence as advice for designing new signatures.
- For sensitive data, require TLS and WS-Security encryption/signatures per threat model and partner policy.

### 13.2. Why Does the Callback Need the Original Secret or Password-Equivalent?

To verify the digest, WSS4J needs material matching the shared secret used by the sender. A **bcrypt/Argon2 hash** stored in a database **cannot serve directly as the raw shared secret** in the standard UsernameToken PasswordDigest formula.

Do not do this:

```java
// Wrong: stuffing a bcrypt hash into WSPasswordCallback as the password
// and expecting WSS4J to validate a digest computed from the raw secret.
passwordCallback.setPassword("$2a$..."); 
```

If both sides explicitly agree on a password-equivalent as a shared secret, that becomes **a new secret requiring password-grade management and protection**. Never turn a database password hash into a shared credential to "work around" this limitation.

### 13.3. When Can One-Way Password Hashes Be Used?

For applications accepting only PasswordText over a secure channel backed by an identity store with bcrypt/Argon2, you can integrate a **Spring Security authentication flow** that checks passwords with a matching `PasswordEncoder`. Use a handler/validator explicitly built for that pattern and verify interoperability—do not confuse it with raw `WSPasswordCallback.USERNAME_TOKEN` sources providing shared secrets to WSS4J.

## 14. When Is `SpringSecurityPasswordValidationCallbackHandler` Appropriate?

Spring-WS provides `SpringSecurityPasswordValidationCallbackHandler` (in `org.springframework.ws.soap.security.wss4j2.callback`). Per docs, it uses `UserDetailsService` to load user details and validate UsernameTokens via Spring Security/WSS4J mechanisms.

Strengths:

- Integrates account status checks such as disabled/locked/expired when configured.
- Can populate `SecurityContextHolder` authentication per Spring Security integration.
- Reuses an existing identity store instead of a manual password map.
- Encapsulates UsernameToken authentication through a built-in handler.

Caveats:

1. **Does not automatically support every hashed password format for every UsernameToken digest mode.** Check your Spring-WS/Spring Security version and actual credential format.
2. `UserDetailsService` only loads user details; authorization still requires separate configuration.
3. Security context is thread/request-scoped; if dispatching to async executors, establish explicit propagation/cleanup policies.
4. A SOAP service may combine mTLS, UsernameToken, and signatures; a Spring Security principal is trustworthy only if identities map consistently.
5. Account caches need expiration and revocation policies.

Choose the built-in handler when your workflow genuinely authenticates **user accounts**. Choose a custom managed `CallbackHandler` when handling **partner-specific shared secrets/keystore material** fetched from a vault.

## 15. XML Signatures: CallbackHandler for `SIGNATURE`

For WS-Security **Signature**, WSS4J usually needs:

- `Crypto` to locate certificates/private keys by **alias**.
- Private-key entry password if the keystore protects keys with a password.
- Security policy specifying signing algorithm, canonicalization, signed parts, and key identifier.
- On the receiving side, trust configuration to validate the signer's certificate.

When WSS4J invokes the callback with `WSPasswordCallback.SIGNATURE`, `getIdentifier()` is normally the **key alias**, not a username in the SOAP Body. The handler supplies the **key-entry password** via `setPassword(String)`.

### 15.1. Example Handler Handling Only `SIGNATURE`

```java
import java.io.IOException;
import java.util.Arrays;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;
import org.apache.wss4j.common.ext.WSPasswordCallback;

public final class SigningKeyPasswordCallbackHandler
        implements CallbackHandler {

    private final KeyPasswordSource keys;

    public SigningKeyPasswordCallbackHandler(
            KeyPasswordSource keys) {
        this.keys = keys;
    }

    @Override
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {

        for (Callback callback : callbacks) {
            if (!(callback instanceof WSPasswordCallback password)
                    || password.getUsage()
                        != WSPasswordCallback.SIGNATURE) {
                throw new UnsupportedCallbackException(callback);
            }

            char[] entryPassword = keys
                    .readSigningKeyPassword(
                            password.getIdentifier());

            if (entryPassword == null) {
                throw new IOException(
                    "Signing key material unavailable");
            }

            try {
                password.setPassword(new String(entryPassword));
            } finally {
                Arrays.fill(entryPassword, '\0');
            }
        }
    }
}
```

`KeyPasswordSource` is an application-defined port; it must accept only a **trusted alias allowlist**. This example supplies only the unlock password; actual signing still requires `Crypto`, a keystore/PKCS#11 provider, and WSS4J action config.

### 15.2. Watch Out: One Key Does Not Mean One Password

- **Keystore password** opens the keystore file.
- **Key-entry password** unlocks a specific private key inside the keystore.
- **Private key material** is a secret protected by KeyStore/HSM; never serialize it into SOAP or put it in a `String`.
- **Certificate** carries only the public key/metadata and does not replace trust policy.
- **Truststore** holds trusted certificates/CAs on the verifying side, separate from keystores holding private keys.

A `SIGNATURE` callback does not replace configuring `securementSignatureCrypto` and `securementSignatureUser` per your WSS4J/Spring-WS API.

## 16. XML Decryption: CallbackHandler for `DECRYPT`

When an inbound SOAP message is encrypted with the receiver's public key, the receiver needs its private key to decrypt the session key. WSS4J can invoke a `DECRYPT` callback to obtain the private-key entry password.

```java
switch (password.getUsage()) {
    case WSPasswordCallback.DECRYPT -> {
        char[] secret = decryptionKeys.readEntryPassword(
                password.getIdentifier());
        // Check null, setPassword, wipe char[] in finally.
    }
    default -> throw new UnsupportedCallbackException(password);
}
```

This is a **directional snippet**, not a standalone runnable class. `decryptionKeys` is a user-defined provider, and the snippet omits full secret-lifecycle handling; follow the full pattern from Section 15 when implementing.

### 16.1. A Clear Separation of Duties Table

| Need | Callback purpose | Resource |
| --- | --- | --- |
| Verify UsernameToken | `USERNAME_TOKEN` | Shared secret per partner username |
| Sign SOAP Body | `SIGNATURE` | Password unlocking signing private key |
| Decrypt SOAP Body | `DECRYPT` | Password unlocking decryption private key |
| Sign with HSM key | Depends on provider integration | Key handle/PKCS#11; not always a raw password callback |
| Verify partner signature | Not callback alone | Trusted certificate store/Crypto and signature policy |

**Never reuse a signing key password as a UsernameToken shared secret.** These secrets have different responsibilities and exposure profiles.

## 17. Roles of `CryptoFactoryBean` and `KeyStoreCallbackHandler`

Spring-WS provides convenience components:

- `CryptoFactoryBean` builds WSS4J `Crypto` instances from keystore/truststore properties.
- `KeyStoreCallbackHandler` helps supply key passwords or symmetric key material from a keystore per configuration.
- `Wss4jSecurityInterceptor` provides setters for `securementSignatureCrypto`, `validationSignatureCrypto`, `validationDecryptionCrypto`, and related options.
- `setValidationCallbackHandler(...)` provides the callback handler for validation/decryption flows needing credential material.

### 17.1. Never Embed Secrets in Production XML Bean Configs

Some official examples write `keyStorePassword="..."` or `privateKeyPassword="..."` inline for illustration. Those are **test/example values**, not production deployment practice.

Production should use:

1. A secret manager supplying key-entry/keystore passwords by workload identity.
2. Keystore/truststore artifacts stored in protected locations.
3. Allowlisted certificate/key aliases.
4. Controlled rotation and trust-chain verification.
5. HSM/KMS when policy forbids exporting private keys.

**Getting a password from a callback does not mean the application verified the signer certificate.** Incoming XML Signatures require trusted `Crypto`, algorithm policies, reference coverage, and revocation checks when dictated by the threat model.

## 18. Outbound UsernameToken: Do Not Assume Every Setter Has a CallbackHandler

A Spring-WS client can secure outgoing requests with:

```java
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;
import org.apache.wss4j.common.WSS4JConstants;

public final class OutboundUsernameTokenFactory {

    public static Wss4jSecurityInterceptor create(
            String username, String secret) {

        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();

        interceptor.setSecurementActions("UsernameToken");
        interceptor.setSecurementUsername(username);
        interceptor.setSecurementPassword(secret);
        interceptor.setSecurementPasswordType(
                WSS4JConstants.PW_DIGEST);

        return interceptor;
    }
}
```

This code only illustrates **the UsernameToken creation API**, not full secret management: `secret` must never be hard-coded or logged. SAML securement handlers use different APIs; **never invent `setSecurementCallbackHandler(...)`** on `Wss4jSecurityInterceptor` if your version lacks that method.

### 18.1. Problem with Secrets Stored on Shared Interceptors

`setSecurementPassword(String)` keeps the secret String in the interceptor's configuration. When rotating credentials at runtime, never mutate the password on **a shared singleton interceptor serving concurrent traffic** without synchronization and cutover controls; in-flight requests may read inconsistent credentials.

Valid approaches depending on framework version:

- Build a **new client/security profile** from the new secret version, test it, then swap atomically and retire the old profile.
- Isolate `WebServiceTemplate`/security interceptors per partner credential profile.
- Use lower-level WSS4J callbacks/configuration or a message-context mechanism with verified APIs and thread safety if per-request credentials are required.
- With dynamic token suppliers, verify TTL/rotation and never share one global secret String across tenants.

Test each approach while credentials rotate **concurrently across active SOAP calls**.

### 18.2. Adding the Interceptor to `WebServiceTemplate`

`WebServiceTemplate` supports client interceptors. When multiple interceptors exist (tracing, security, custom SOAP headers), ordering affects what gets signed and logged:

```java
template.setInterceptors(
    new org.springframework.ws.client.support.interceptor.ClientInterceptor[] {
        outboundSecurityInterceptor
    }
);
```

`outboundSecurityInterceptor` must be fully configured beforehand; this snippet does not configure TLS or HTTP auth. Never mutate a signed SOAP Body in a custom interceptor after signing if it changes canonicalized content.

## 19. PasswordDigest, Nonce, Created, and Replay Protection

A UsernameToken with `PasswordDigest` typically pairs:

- `wsse:Nonce`: sender-generated random value.
- `wsu:Created`: token creation timestamp.
- `wsse:Password`: digest computed per profile algorithm.

Computing a valid digest is **only one condition**; it does not prevent replay if the receiver accepts the same nonce/token forever.

### 19.1. Acceptance Policy Should Require

1. Token/timestamp `Created` within a short, reasonable window.
2. Sufficiently random nonces never reused within the retention window.
3. A replay cache with explicit TTL and entry caps.
4. Clock synchronization across partner systems.
5. Accepting only profile-approved password types/algorithms.
6. Rejecting duplicate UsernameTokens or timestamp ambiguity.
7. Halting requests before application use cases whenever validation fails.

Configuring `setValidationTimeToLive(...)` handles freshness per API; **do not assume it solves all replay policies** across tokens and attachments automatically. Confirm WSS4J's replay cache is configured and active in deployment, especially across multiple instances.

### 19.2. Multi-Instance Replay Cache

In multi-pod deployments, per-pod in-memory nonce caches cannot stop a token replayed to a different pod depending on replay design and load balancing.

Evaluate a distributed replay cache or consistent routing per security policy. Since a remote replay cache introduces latency/availability dependencies, configure TTLs, atomic insert-if-absent, and capacity limits.

## 20. Managed Secret Rotation Must Never Expose Old Secrets

A system may rotate:

- Per-partner UsernameToken shared secrets.
- Signing private keys or key-entry passwords.
- Decryption private keys.
- Keystore passwords.
- Master secrets for encrypted Crypto properties.
- Credentials used by the app to authenticate to the secret manager.

### 20.1. Recommended Rotation Workflow

```mermaid
flowchart TD
    A[Publish new secret version] --> B[Update trusted username/alias mapping]
    B --> C[Load new version into bounded cache]
    C --> D[Test SOAP authentication/signature]
    D --> E[Coordinated cutover]
    E --> F[Revoke old version]
    F --> G[Audit and prune caches]
```

Overlap windows between old and new secrets are possible, yet for **UsernameToken PasswordDigest**, the callback normally returns **one shared secret per identifier** per check. Do not simply keep two passwords in a list expecting WSS4J to try both automatically.

Controlled approaches:

- **Versioned usernames/realms/key IDs** if allowed by contract, e.g., `partner-a-v2`.
- Scheduled cutover with synchronized clocks and cutoff for old versions.
- Explicitly designed handlers/security implementations accepting multiple versions per policy with replay/trust tests and no unbounded fallback.
- Verify cache invalidation genuinely purges revoked secrets.

### 20.2. Secret Versions Are Not SOAP Usernames

Never rely on a self-declared field in the SOAP Body as a version selector for shared secrets without trust binding. A cleaner approach pairs the version with a pre-provisioned identifier or a partner-agreed ID at the security layer.

### 20.3. Private Key Rotation Differs from Password Rotation

Changing a **key-entry password** does not change the public certificate. Changing a **signing private key/certificate** may require partners to update trust chains, aliases, or key identifiers. Never treat the two procedures as identical; each needs distinct interoperability tests.

## 21. Caching, Concurrency, and Secret Source Failures

### 21.1. A Callback Can Execute Concurrently

Spring-WS servers process SOAP messages across multiple threads. A singleton `CallbackHandler` must:

- Never store mutable `currentUsername`/`currentPassword` fields across requests.
- Use only local variables for transient credentials.
- Access providers/caches in a thread-safe manner.
- Never return a shared `char[]` across concurrent threads.
- Bound concurrent calls to the vault.
- Enforce timeouts and circuit breaking to avoid overwhelming the secret backend.

### 21.2. What Should the App Do When the Vault Fails?

- If policy forbids stale secrets, **fail closed** and return an appropriate security/technical error.
- If policy permits short-lived caching, serve only a **verified, unexpired snapshot** within strict limits.
- Never fall back to demo/test secrets.
- Never let callers supply fallback secrets inside SOAP Headers.
- Never retry the vault indefinitely on request threads.
- Never log raw secret-manager responses if they contain secret values.

Depending on where the error occurs, the public SOAP response may be a security Fault, HTTP/gateway rejection, or temporary service error; never promise a single typed SOAP Fault in every failure mode.

### 21.3. When a Username Does Not Exist

Never reveal:

> "Username partner-a exists, but the password is wrong."

versus for an unknown username:

> "Username does not exist in Vault."

Such differences enable account enumeration. Return a generic authentication failure externally and log categorized causes inside a protected internal audit system.

## 22. Tenant Identity: Finding a Secret Does Not Prove Authorization

Suppose a request arrives:

```xml
<sh:GetShipmentStatusRequest
    xmlns:sh="urn:example:shipment:v1">
  <sh:accountId>ACCT-900</sh:accountId>
  <sh:shipmentId>SHP-1042</sh:shipmentId>
</sh:GetShipmentStatusRequest>
```

UsernameToken may authenticate `partner-a`, yet it does not prove `partner-a` is allowed to access `ACCT-900`.

### 22.1. Two Separate Steps

**Authentication boundary:**

```text
WSS4J verifies UsernameToken
  -> trusted identity = partner-a
```

**Authorization boundary:**

```text
ShipmentUseCase.getStatus(identity=partner-a,
                          accountId=ACCT-900,
                          shipmentId=SHP-1042)
  -> check tenant ownership and privileges
  -> return data or access denial
```

Never use the callback's `getIdentifier()` to set a global static principal before WSS4J confirms verification succeeded.

### 22.2. Combining Multiple Identities

If the gateway authenticates an mTLS certificate for Partner B while the SOAP UsernameToken says Partner A, the system must enforce an explicit policy:

- Allow the combination only when configured delegation exists.
- Otherwise reject because no approved binding/mapping exists.
- Never silently pick whichever identity seems "most convenient."

Trust mappings must come from deployment/security configuration, never self-asserted Body fields from the client.

## 23. Safe Exception Handling and SOAP Faults

Callbacks can throw `IOException`/`UnsupportedCallbackException`; WSS4J/`Wss4jSecurityInterceptor` typically converts these into security errors during validation. The final response may be SOAP 1.1 `Client`, SOAP 1.2 `Sender`, or another rejection depending on stack/policy.

Never:

- Return verbatim exception messages containing secret refs or vault endpoints.
- Place stack traces, raw tokens, nonces, passwords, or private keys in `faultstring`.
- Map every credential issue to `SHIPMENT_NOT_FOUND`.
- Bypass authentication when a fault mapper does not recognize an exception type.

### 23.1. Internal Taxonomy to Maintain

| Internal | Meaning | Public behavior |
| --- | --- | --- |
| `UNKNOWN_USERNAME` | Identity not provisioned | Generic authentication failed |
| `WRONG_TOKEN_PROOF` | Digest/text mismatch | Generic authentication failed |
| `TOKEN_EXPIRED` | Timestamp outside window | Policy-compliant security rejection |
| `REPLAY_REJECTED` | Reused nonce/token | Policy-compliant security rejection |
| `SECRET_SOURCE_UNAVAILABLE` | Vault/KMS failure | Fail closed, optionally safe service unavailable |
| `KEY_ALIAS_NOT_ALLOWED` | Alias outside allowlist | Security rejection |
| `CERTIFICATE_UNTRUSTED` | Signature cert untrusted | Security rejection |
| `RESOURCE_ACCESS_DENIED` | Valid principal lacking permissions | Authorization failure revealing no other tenants |

Keep public codes/messages intentional. Not every internal code belongs in a published XSD/WSDL typed Fault.

### 23.2. Security Exceptions Are Not Business Exceptions

When UsernameToken has not been verified, never invoke the application service and let domain logic decide. If the security interceptor rejects prior to the endpoint, **zero side effects** is a critical invariant to test.

## 24. HTTP Basic, mTLS, and WS-Security CallbackHandlers Are Distinct

A SOAP service might require all of:

- HTTPS with server certificate validation.
- Caller mTLS certificate.
- HTTP Basic at an API gateway.
- UsernameToken or XML Signature in the SOAP Header.
- Principal-based resource access control.

Each layer has its own credential source. A WSS4J `CallbackHandler` **does not populate HTTP Authorization**, choose proxy usernames/passwords, or configure `SSLContext`.

| Scenario | Appropriate configuration component |
| --- | --- |
| HTTP Basic to origin | HTTP client/message sender, scoped credentials |
| HTTP proxy 407 | Proxy auth config, proxy-specific credentials |
| TLS/mTLS | SSL context, trust/key managers |
| Inbound UsernameToken | WSS4J + validation `CallbackHandler` |
| Outbound XML Signature | WSS4J `Crypto` + signing material |
| Inbound XML Encryption | WSS4J `Crypto` + decryption material |
| Domain authorization | Spring Security / application policy |

Reusing the same password across HTTP Basic, proxy, UsernameToken, and keystores is a secret-management and blast-radius anti-pattern.

## 25. Secret Managers and Deployment Environments

An integration may run in development, staging, and production; each environment needs separate namespaces/refs and permissions:

```yaml
partner:
  shipment-soap:
    endpoint: https://soap.example.invalid/ws
    ws-security:
      username-token:
        allowed-identities:
          partner-a: secretref://prod/soap/partner-a/v2
          partner-b: secretref://prod/soap/partner-b/v1
```

This is an **illustrative config schema**, not a default Spring Boot schema. `secretref://...` is only a logical reference—it **contains no secret value** and is not a URI fetched by the SOAP parser. The `ManagedSecretProvider` adapter resolves these references per policy.

### 25.1. Per-Environment Access Control

- Never allow development workloads to read production secrets.
- Never reuse UsernameToken secrets between staging and production.
- When testing interoperability, use dedicated test certificates and test shared secrets.
- Grant CI runners access only to test secrets needed for integration tests, keeping them out of public build logs.
- If one environment is compromised, its credentials can be revoked without breaking other environments.

### 25.2. Separating Metadata from Secret Material

Items safe to keep in configuration:

- Public WS-Security Username/partner IDs.
- Key aliases used.
- Secret references and credential profile IDs.
- Timestamp/replay windows and allowed algorithms.
- Certificate trust policy metadata.

Items that must **never** be committed in source/config:

- Real UsernameToken shared secrets.
- Private key bytes or keystore passwords.
- Vault tokens, API keys, or refresh tokens.
- Decoded `wsse:Password` values.
- Raw XML containing request/response secrets.

## 26. Signing Keys and HSMs: Callbacks Do Not Always Return Strings

Some organizations mandate that **private keys never leave an HSM/KMS**. In such cases:

- Callbacks may still supply a PIN or provider-specific activation material.
- The engine may use a PKCS#11/JCA `PrivateKey` handle or provider-backed `Signature`.
- Signing happens inside the cryptographic provider, **not** by pulling raw private keys into Strings.
- Compatibility between WSS4J `Crypto` and the JCA provider must be verified.
- Keystore aliases/trust chains and algorithm policies must still be properly configured.

Do not design `ManagedSecretProvider.readCharacters(...)` as the sole pathway for all key-security operations. HSM-backed systems may need a dedicated `Signer`/`KeyHandle` abstraction.

### 26.1. Key Passwords Do Not Govern Certificate Trust

A valid key-entry password only unlocks a private key. It does not verify that a peer's certificate is trusted, nor does it check chains, validity dates, subject constraints, or revocation. Those belong to `Crypto` and inbound certificate validation policies.

## 27. Why Does WSS4J Need Both CallbackHandler and Crypto?

| Question | CallbackHandler | Crypto / Trust policy |
| --- | --- | --- |
| What is the UsernameToken shared secret? | Yes, if profile uses shared secrets | Usually not primary role |
| What password unlocks a private key? | Yes, per usage | Supplies the key/certificate entry |
| Where does the private key live? | Usually not directly | Keystore/HSM/JCA `Crypto` |
| How is a signature created? | Does not sign itself | WSS4J action + `Crypto`/provider |
| Is the sender's certificate trusted? | Not callback alone | Trust chain/certificate validation |
| Is the Body inside signed parts? | No | XML Signature policy and reference coverage |
| May the user view the shipment? | No | Application authorization |

**Using `CallbackHandler` properly is one piece of the puzzle, not the entire WS-Security configuration.**

## 28. Unit Testing: CallbackHandlers Must Fail Closed

With a fake credential source using test-only strings, you can test `handle(...)` directly without starting the SOAP runtime.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.UnsupportedCallbackException;

import org.apache.wss4j.common.ext.WSPasswordCallback;
import org.junit.jupiter.api.Test;

class ManagedUsernameTokenCallbackHandlerTest {

    private final WssCredentialSource source =
            username -> "partner-a".equals(username)
                ? "TEST-SECRET-ONLY".toCharArray()
                : null;

    private final ManagedUsernameTokenCallbackHandler handler =
            new ManagedUsernameTokenCallbackHandler(source);

    @Test
    void providesSecretForAllowlistedUsername() throws Exception {
        WSPasswordCallback request =
            new WSPasswordCallback(
                "partner-a", WSPasswordCallback.USERNAME_TOKEN);

        handler.handle(new Callback[] { request });

        assertEquals("TEST-SECRET-ONLY", request.getPassword());
    }

    @Test
    void rejectsUnknownUsername() {
        WSPasswordCallback request =
            new WSPasswordCallback(
                "unknown", WSPasswordCallback.USERNAME_TOKEN);

        assertThrows(
            IOException.class,
            () -> handler.handle(new Callback[] { request }));
    }

    @Test
    void rejectsDifferentSecretPurpose() {
        WSPasswordCallback request =
            new WSPasswordCallback(
                "partner-a", WSPasswordCallback.SIGNATURE);

        assertThrows(
            UnsupportedCallbackException.class,
            () -> handler.handle(new Callback[] { request }));
    }
}
```

`TEST-SECRET-ONLY` is purely a test fixture, not a production secret. This test proves **callback wiring**, not that WSS4J has authenticated a real UsernameToken.

### 28.1. Testing Callback Arrays

Add a test where `handle(new Callback[]{a, b})` receives two valid `WSPasswordCallback` instances; both must be handled. When one callback is unsupported, the handler must throw an exception rather than silently skipping that element.

### 28.2. Testing `char[]` Wiping

Have a fake source return a known `char[]` instance, invoke the callback, and assert the array was filled with `'\0'`. Keep in mind the `String` inside `WSPasswordCallback` remains in memory until WSS4J finishes and GC reclaims it.

### 28.3. Testing That Secrets Never Leak into Logs

Attach a test log appender and verify literal `TEST-SECRET-ONLY`, `WSPasswordCallback.getPassword()`, vault API tokens, or raw `wsse:Security` never appear. Never let default unit-test logging print real secrets.

## 29. Integration Testing Spring-WS and UsernameToken

Final verification must traverse **the real SOAP message pipeline**, not merely invoke Java methods on a callback.

### 29.1. Minimum Test Cases

| Scenario | Expected outcome |
| --- | --- |
| Valid UsernameToken, valid Timestamp | Endpoint executes; authorization still checked |
| Nonexistent username | Rejected; endpoint never runs |
| Wrong PasswordText | Rejected |
| Wrong PasswordDigest | Rejected |
| Header missing UsernameToken | Rejected per validation policy |
| Missing standalone Timestamp when `validationActions` requires it | Rejected |
| Expired/far-future token beyond policy | Rejected |
| Replayed nonce/token | Rejected when replay policy requires and is configured |
| SOAP Body altered after signing | Rejected when signature policy requires |
| Callback secret source unavailable | Fails closed; zero business side effects |
| Unsupported callback usage | Authentication/security processing fails |
| Partner A requests Partner B's shipment | Authentication may succeed; authorization rejects |

### 29.2. Using `MockWebServiceClient`

Spring-WS `MockWebServiceClient` sends SOAP payloads/messages through the application context. Tests must actually include **WS-Security Headers and the security interceptor**, rather than sending bare XML Bodies to an endpoint and assuming UsernameToken was checked.

For signature/nonce/digest tests, generate SOAP messages with a WSS4J client configured with **test secrets**; never hand-craft fake digest strings expecting validation to pass.

### 29.3. Always Verify Side Effects

When authentication fails:

- `ShipmentUseCase` is never called.
- Repositories create/modify no shipments.
- No other tenant's data is read.
- Secret sources are queried only for permitted keys/usages.
- Raw passwords and detailed internal errors are never logged or returned to clients.

An HTTP 500 alone does not prove these invariants held.

## 30. Testing Rotation, Caching, and Vault Failures

| Test | Proof required |
| --- | --- |
| Valid v1 secret | Legacy client succeeds during overlap window |
| Cutover to v2 | v2 client succeeds after mapping/cache refresh |
| Revoked v1 | No instance keeps accepting v1 outside policy |
| Vault timeout | Does not fail open or hang indefinitely |
| Vault returns 403 | Workload lacks permission; auth fails safely |
| Cache entry TTL expires | Reloads per policy |
| Concurrent cache misses | Does not stampede Vault |
| 100 parallel requests | No username/secret cross-talk across requests |
| `SIGNATURE` alias requested from UsernameToken handler | Rejected; never returns key password |
| Secret manager returns empty string | Rejected; no default fallback |
| Callback exception | No secret refs/stack traces in SOAP Fault |
| mTLS principal differs from UsernameToken principal | Binding policy catches mismatch |

### 30.1. Testing Across Multiple Pods

Behind a load balancer:

- Every pod receives the updated mapping/secret version.
- The replay cache enforces threat-model guarantees cluster-wide.
- Rotation includes observability identifying any stale pod.
- Timestamps/clock skew remain bounded.
- Never verify one updated pod and assume the whole cluster rotated cleanly.

## 31. Common Anti-Patterns

### 31.1. Hard-Coding Passwords in Interceptors

```java
interceptor.setSecurementPassword("real-production-password");
```

**Fix:** load from a managed secret source. For runtime rotation, perform controlled replacement or security-profile cutover; never commit secrets to code.

### 31.2. Callback Returning One Secret for Every Identifier

```java
password.setPassword(globalPassword);
```

**Fix:** allowlist trusted usernames/key aliases and enforce purpose via `getUsage()`.

### 31.3. SOAP Username Becoming a Vault Path

`"secret/" + untrustedUsername` enables unauthorized queries or identity enumeration.

**Fix:** map trusted IDs → preconfigured `secretRef`; never accept arbitrary paths.

### 31.4. Handler Comparing PasswordDigest Instead of WSS4J

Easy to get decoded nonce bytes, UTF-8 timestamps, algorithms, and replay policies wrong.

**Fix:** let WSS4J verify tokens; the callback supplies material only for matching usages.

### 31.5. Mutating a Singleton to Switch Tenant Passwords

Concurrent requests can grab the wrong secret.

**Fix:** immutable credential profiles, scoped providers, and atomic cutovers.

### 31.6. Treating a Bcrypt Hash as a UsernameToken PasswordDigest Raw Secret

Bcrypt/Argon2 hashes are incompatible with standard UsernameToken digests.

**Fix:** pick an appropriate authentication method, manage dedicated shared secrets, or use verified integration handlers.

### 31.7. Returning Detailed Exceptions in SOAP Faults

An `IOException` may contain a vault URI or secret ID; returning it verbatim exposes infrastructure.

**Fix:** publish generic security errors externally and keep technical diagnostics in internal audit logs.

### 31.8. Verifying UsernameToken Without Authorization

A valid partner can still submit an `accountId` owned by another tenant.

**Fix:** enforce application authorization after authentication.

### 31.9. Using WS-Security Instead of TLS

UsernameToken does not protect SOAP Body confidentiality or binary attachments.

**Fix:** apply TLS/mTLS and signatures/encryption per policy.

### 31.10. Mistaking a Callback Unit Test for a SOAP Integration Test

Unit-testing `getPassword()` does not verify WSS4J actions, nonces, timestamps, or signatures.

**Fix:** test the full pipeline with real SOAP messages and partner interoperability tests.

## 32. Pre-Deployment Checklist

- [ ] WSDL/XSD contract, SOAP version, UsernameToken/X.509 profile, and security policy are clear.
- [ ] `Wss4jSecurityInterceptor` is genuinely registered in the right Spring-WS chain.
- [ ] `validationActions` requires the exact actions sent by partners, including Timestamp if mandated by policy.
- [ ] `CallbackHandler` handles exact `WSPasswordCallback` usages and rejects out-of-scope callbacks.
- [ ] `USERNAME_TOKEN` shared secrets come from a managed provider, never the SOAP Body.
- [ ] Usernames/aliases are allowlisted and scoped by trusted partner/realm.
- [ ] Secret refs are chosen by the application, never concatenated arbitrarily from XML fields.
- [ ] Workload identity to Vault/KMS follows least privilege with auditing.
- [ ] Lookups enforce timeouts, concurrency limits, cache TTLs, and fail-closed behavior.
- [ ] Caches do not retain revoked credentials past policy; rotation is tested across pods.
- [ ] No secrets appear in source code, committed configs, logs, or metrics.
- [ ] `char[]` arrays are wiped when done, recognizing `setPassword(String)` allocates a `String` living until GC.
- [ ] PasswordText/PasswordDigest semantics and password-store compatibility are verified.
- [ ] Nonce/Created/Timestamp freshness and replay protection have real tests.
- [ ] `SIGNATURE`/`DECRYPT` use proper key-entry passwords/aliases, never UsernameToken secrets.
- [ ] Crypto/truststores and key storage protect private keys, trust chains, and revocation policies.
- [ ] Keystore passwords, private-key passwords, certificate trust, and mTLS identities are kept distinct.
- [ ] Outbound secret injection never mutates a singleton interceptor per request.
- [ ] Principals are created/accepted **after** WSS4J verification succeeds.
- [ ] Authorization checks account/shipment ownership without trusting self-declared tenant IDs.
- [ ] Security Faults hide vault errors, raw tokens, passwords, and stack traces.
- [ ] Integration tests prove invalid WS-Security messages never invoke domain use cases.
- [ ] Interoperability tests cover Java/.NET/ESB stacks matching partner profiles.
- [ ] Runbooks exist for rotation, revocation, cache invalidation, clock skew, replay, and vault outages.

## 33. Hands-On Exercises

### Exercise 1 — Write a CallbackHandler

Create a `WssCredentialSource` backed by a fake secret provider; write `ManagedUsernameTokenCallbackHandler` accepting only `WSPasswordCallback.USERNAME_TOKEN`. Test callback arrays, unknown usernames, unsupported usages, and `char[]` wiping.

### Exercise 2 — Secrets from a Managed Source

Build a `ManagedSecretProvider` adapter returning test secrets for three pre-provisioned refs. Reject `getIdentifier()` values containing slashes or unknown names from becoming provider lookup URIs. Write tests confirming zero lookups outside the mapping.

### Exercise 3 — Spring-WS Interceptor

Configure `Wss4jSecurityInterceptor` with `UsernameToken Timestamp`, register it via `WsConfigurer.addInterceptors(...)`, and send valid/invalid SOAP messages using a WSS4J test client. Verify the endpoint runs only when verification passes.

### Exercise 4 — PasswordDigest and Replay

Generate a standards-compliant UsernameToken PasswordDigest client message and send the identical token twice. Test that the receiver blocks replays per policy; mutate the timestamp to expire and verify rejection. Explain why a bcrypt hash cannot directly verify a digest computed from the original password.

### Exercise 5 — Signing and Decryption Aliases

Create two distinct test private-key aliases for signing and decryption. Write a handler distinguishing `SIGNATURE`/`DECRYPT` and returning only provisioned key-entry passwords per alias; test that non-allowlisted aliases fail. Forbid falling back to UsernameToken secrets.

### Exercise 6 — Rotation

Simulate `partner-a` running v1, migrating to v2, then revoking v1. Configure bounded cache TTL/invalidation across two service instances. Verify neither instance accepts v1 past the cutover window.

### Exercise 7 — Vault Outage

Simulate provider timeouts and access-denied responses. Prove fail-closed behavior, zero use-case invocations, and that public SOAP errors hide `secretRef` and vault endpoints. Emit categorized internal metrics without logging secrets.

### Exercise 8 — Independent Authorization

Send a valid UsernameToken for `partner-a` with a SOAP Body requesting a shipment belonging to `partner-b`. Verify WSS4J authenticates the username while domain authorization rejects the resource without leaking cross-tenant data.

## 34. References

- [Spring Web Services 4.1.4 — Reference, WS-Security](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): `Wss4jSecurityInterceptor`, validation actions, callback handlers, UsernameToken, and Spring Security integration.
- [Spring-WS 4.1.4 — Wss4jSecurityInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html): `setValidationCallbackHandler`, `setSecurementPassword`, crypto setters, and time-to-live.
- [Apache WSS4J — User Guide](https://ws.apache.org/wss4j/user_guide.html): callback usages, crypto setup, security actions, and replay controls.
- [Apache WSS4J — WSPasswordCallback API](https://ws.apache.org/wss4j/xref/org/apache/wss4j/common/ext/WSPasswordCallback.html): semantics of `USERNAME_TOKEN`, `SIGNATURE`, `DECRYPT`, `SECRET_KEY`, and other callback purposes.
- [OASIS — UsernameToken Profile 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-UsernameTokenProfile-v1.1.1-os.html): `PasswordText`, `PasswordDigest`, nonces, `Created`, and replay recommendations.
- [Oracle Java — CallbackHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/security/auth/callback/CallbackHandler.html): JAAS callbacks and exception contracts.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycles, access control, rotation, auditing, and log restrictions.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS validation, certificates, and trust policies.

Examples target Java 17+ and Spring-WS 4.x/WSS4J 2.x. **Verify actual framework, JDK, Crypto provider, secret manager, and partner policy versions** before production deployment. Older Spring-WS packages can differ; never assume an older guide's method exists in your current release.

## 35. Summary

**`CallbackHandler` in WSS4J bridges the SOAP security engine and application-managed credential sources.** WSS4J requests material via `WSPasswordCallback` by `identifier` and `usage`; the callback resolves the right secret/key password from a trusted source and hands it to the engine, **never replacing UsernameToken, signature, timestamp, or authorization checks itself**.

In Spring Web Services, `Wss4jSecurityInterceptor.setValidationCallbackHandler(...)` wires the handler into the validation pipeline. Keep secret refs in an allowlist, use least-privilege vault/secret providers, guard rotation and caching, reject unsupported usages, **fail closed** on lookup errors, and keep passwords/tokens out of logs. For UsernameToken PasswordDigest, respect shared-secret and nonce/Created requirements; for `SIGNATURE`/`DECRYPT`, separate private-key passwords, `Crypto`, and certificate trust.

A reliable **SPRING_WEB_SERVICES** integration tests the entire SOAP pipeline: WSS4J authentication, replay protection, pre-endpoint security rejections, domain authorization, TLS/WS-Security interoperability, and secret rotation—not just a unit test checking whether a callback returns a String.
