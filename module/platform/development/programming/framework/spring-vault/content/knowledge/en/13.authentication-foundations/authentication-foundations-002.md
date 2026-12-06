# `ClientAuthentication` and the Contract for Returning `VaultToken`

In Spring Vault, a Java application needs a **valid Vault token** before reading KV secrets with `VaultTemplate`, calling Transit encryption, or requesting certificates from PKI. The application may obtain a token via Kubernetes, AppRole, JWT, cloud mechanisms, certificates, or a pre-issued token. These methods differ in how they prove identity, yet at the client layer they must produce the same result: **a token for making authenticated requests to Vault**.

`ClientAuthentication` is the extension point that standardizes that step. This lesson explains the exact `login()` contract, the difference between `VaultToken` and `LoginToken`, how `SessionManager` uses them, and common mistakes when implementing authentication yourself. This is foundational knowledge for configuring `VaultTemplate`, enforcing policy-based authorization, and managing token/lease lifecycles in Spring Vault.

## 1. What Problem Does `ClientAuthentication` Solve?

Consider the `orders-api` service needing to call a secret engine in HashiCorp Vault. To obtain a token, the service might:

- Send a Kubernetes-issued JWT to `auth/kubernetes/login`.
- Send `role_id` and `secret_id` to `auth/approle/login`.
- Prove identity using cloud IAM, JWT/OIDC, or a client certificate.
- Use a pre-existing token supplied by another mechanism.

If `VaultTemplate` had to understand every login flow, secret-handling code would be coupled directly to the runtime environment. Spring Vault separates responsibilities across layers:

| Component | Responsibility | What falls outside its primary responsibility |
|---|---|---|
| `ClientAuthentication` | Obtains a `VaultToken` using an authentication method | Does not decide which secrets the application may read |
| `VaultToken` | Wraps the token value for calling Vault | Does not represent full Vault policies or renew itself |
| `LoginToken` | Subtype of `VaultToken` carrying session lifecycle metadata | Not a renewal scheduler itself |
| `SessionManager` | Supplies a session token for Vault calls | Does not generate initial workload identity itself |
| `VaultTemplate` / `VaultOperations` | Calls Vault APIs such as KV, Transit, PKI, and system APIs | Not the place to embed per-method login logic |
| Vault policies and auth roles | Assign and enforce access permissions and resource limits | Not determined by the Java `VaultToken` data type |

Therefore, **succeeding at authentication does not mean every request is permitted**. Vault still evaluates the token's policies against every path and action.

## 2. The Java Contract of `ClientAuthentication`

In Spring Vault, this interface resides in `org.springframework.vault.authentication.ClientAuthentication`. The core contract can be written with its exact API signature as follows:

```java
@FunctionalInterface
public interface ClientAuthentication {

    VaultToken login() throws VaultException;
}
```

The snippet above excerpts the **contract** for explanation; when writing applications, import the interface from Spring Vault rather than redeclaring it. `VaultToken` belongs to package `org.springframework.vault.support`; `VaultException` belongs to `org.springframework.vault`.

Four key points follow from the `VaultToken login()` signature:

1. **Inputs are not parameters of `login()`.** The role, token file, JWT supplier, certificate, Vault client, or environment details are provided when configuring the implementation.
2. **The result is a `VaultToken`, not an HTTP response.** The implementation is responsible for sending any needed login request, reading the response, and extracting the credential for subsequent APIs.
3. **A call does not necessarily create a new token.** `TokenAuthentication` can return a pre-issued token without calling a login endpoint; auth methods like Kubernetes or AppRole typically perform an actual Vault login.
4. **Failures must be signaled with exceptions.** Authentication, connection, TLS, or invalid-response errors must not be turned into dummy tokens or empty success results. The API may throw `VaultException` and more specific subtypes depending on the situation.

`ClientAuthentication` is a synchronous (*imperative/synchronous*) interface. For reactive flows, Spring Vault uses abstractions such as `VaultTokenSupplier`, `ReactiveSessionManager`, and the corresponding `AuthenticationSteps`/executors. Do not assume `login()` is automatically non-blocking.

### Actual Call Flow

```mermaid
sequenceDiagram
    participant S as Service / VaultOperations
    participant T as VaultTemplate
    participant M as SessionManager
    participant C as ClientAuthentication
    participant V as HashiCorp Vault

    S->>T: read / write / transit / pki
    T->>M: getSessionToken()
    alt No valid session token yet
        M->>C: login()
        opt Auth method requires calling Vault
            C->>V: POST auth/<mount>/login + proof
            V-->>C: auth.client_token, TTL, renewable, ...
        end
        C-->>M: VaultToken or LoginToken
    end
    M-->>T: Current VaultToken
    T->>V: HTTP request with X-Vault-Token
    V-->>T: Result or policy error
    T-->>S: Mapped data
```

This is a *conceptual* flow. Depending on the implementation and configuration, the session manager may reuse a stored token, renew, look up, or re-authenticate; not every `VaultTemplate` call triggers `login()`.

## 3. `VaultToken`: The Minimal Token Value

The `org.springframework.vault.support.VaultToken` class is a value object representing a token sent to Vault. Typical API usage:

```java
import org.springframework.vault.support.VaultToken;

VaultToken token = VaultToken.of("s.example-only-not-a-real-token");

// Value used for the authentication header; never log this:
String sensitiveValue = token.getToken();
```

The example only demonstrates object creation; the string above is not an active token. `VaultToken` also provides a factory accepting `char[]` and a method to retrieve it as a character array. However, using `char[]` does not guarantee secrets never appear in the heap, crash dumps, or transport layers; issuance, transmission, and storage paths still require protection.

`VaultToken` **does not natively include** attributes such as `getLeaseDuration()`, `isRenewable()`, or a policy list. That is why it must be distinguished from `LoginToken`.

## 4. `LoginToken`: A Token with Lifecycle Metadata

`org.springframework.vault.authentication.LoginToken` **extends** `VaultToken` and adds information typically received when Vault issues a token upon login. Because of inheritance, a `LoginToken` instance is fully valid as the `VaultToken` return type of `login()`.

| API / attribute | `VaultToken` | `LoginToken` | Meaning |
|---|---|---|---|
| `getToken()` | Yes | Yes, inherited | Sensitive token value used for Vault APIs |
| `getLeaseDuration()` | No | Yes (`Duration`) | Token TTL duration from metadata at receipt/lookup time |
| `isRenewable()` | No | Yes | Whether Vault reports the token as eligible for renewal |
| `getAccessor()` | No | Yes, nullable | Token accessor used for certain administrative/lookup operations |
| `getType()` | No | Yes, nullable | Token type, such as service or batch when Vault supplies metadata |
| `isServiceToken()` / `isBatchToken()` | No | Yes | Classifies token behavior by type |
| Detailed policies | No | No | Policies belong to Vault's configuration/enforcement, not default fields on either class |

Abbreviated example of a Vault login response (all credentials redacted):

```json
{
  "auth": {
    "client_token": "REDACTED",
    "accessor": "REDACTED",
    "policies": ["orders-read"],
    "lease_duration": 900,
    "renewable": true,
    "token_type": "service"
  }
}
```

An authentication implementation can turn `client_token` into the token value and populate TTL/renewability metadata into a `LoginToken`. Do **not** assume every JSON field appears as a getter on `LoginToken`: for instance, the `policies` list is not a property of this class. Likewise, `lease_duration: 900` is the duration in seconds reported in the response; it does not mean the token still has 900 seconds remaining at later points in time.

### Reading Metadata Without Exposing the Token

```java
import java.time.Duration;

import org.springframework.vault.authentication.LoginToken;
import org.springframework.vault.support.VaultToken;

public final class TokenMetadata {

    public record Summary(boolean hasTtl, Duration ttl, boolean renewable) {}

    public static Summary summarize(VaultToken token) {
        if (token instanceof LoginToken loginToken) {
            return new Summary(
                    true,
                    loginToken.getLeaseDuration(),
                    loginToken.isRenewable());
        }

        // Plain VaultToken does not carry TTL/renewability.
        return new Summary(false, Duration.ZERO, false);
    }
}
```

Here, `hasTtl=false` means **there is no TTL metadata on the Java object**, not that the token lives forever or is definitely non-renewable. The `record` type and pattern-matching `instanceof` syntax in the example require Java 17 or newer. Never put `token.getToken()`, `token.toString()`, or login response JSON into logs or tracing.

### Return Types by Token Source

| Implementation or token source | Typical return value | Session management consequence |
|---|---|---|
| `TokenAuthentication` with pre-configured token | `VaultToken` | Lacks metadata to determine TTL directly; the manager may need `lookup-self` if enabled and permitted |
| `KubernetesAuthentication`, `AppRoleAuthentication`, `JwtAuthentication`, and login-response auth methods | Typically `LoginToken` | Can use TTL/renewability from login to schedule lifecycle actions |
| Custom auth adapter fetching tokens from an external source | `VaultToken` or `LoginToken` depending on verified info | Must ensure metadata matches the real token; never fabricate TTLs |

Do not construct a `LoginToken` with `renewable=true` just to make Spring Vault attempt renewal: actual renewability is decided by Vault depending on auth role, TTL, max TTL, token type, and policies. Even a token marked `renewable=true` can fail renewal once it reaches its max TTL or has been revoked.

## 5. `SessionManager` as the Bridge to `VaultTemplate`

`ClientAuthentication` supplies a token when called; `SessionManager` decides when to call it, which token to reuse, and whether to manage the token lifecycle. The minimal contract of `org.springframework.vault.authentication.SessionManager` is:

```java
public interface SessionManager {
    VaultToken getSessionToken();
}
```

This is also a simplified interface excerpt for explanation. In real applications, `VaultTemplate` works with `SessionManager`; business code uses `VaultOperations` rather than calling `login()` directly in each service.

Two common implementations:

| `SessionManager` | How it works | Best suited for |
|---|---|---|
| `SimpleSessionManager` | Synchronizes the initial login and reuses the session token; does not schedule TTL-based renewal/re-login | Test examples, externally managed tokens, or explicitly controlled lifecycles |
| `LifecycleAwareSessionManager` | Manages tokens by TTL, renews when appropriate, handles re-login and shutdown lifecycle based on token type/config | Long-running services needing automatic token management |

`LifecycleAwareSessionManager` can call Vault's `auth/token/lookup-self` to fetch additional metadata if `ClientAuthentication` only returns a plain `VaultToken`. This requires Vault connectivity and appropriate permissions; a lookup failure does not mean `login()` itself failed. Under Spring Vault's semantics, this manager can revoke a **service-type** `LoginToken` on shutdown, whereas a plain `VaultToken` is not automatically revoked the same way. Exact behavior should be verified against the library version and configuration in use.

### Java Example: `TokenAuthentication` and `SimpleSessionManager`

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.support.VaultToken;

public final class TokenSessionExample {

    public static SessionManager createSessionForDemo() {
        String value = System.getenv("VAULT_TOKEN");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("VAULT_TOKEN is required");
        }

        ClientAuthentication authentication = new TokenAuthentication(value);
        return new SimpleSessionManager(authentication);
    }

    public static void useSession() {
        SessionManager session = createSessionForDemo();
        VaultToken current = session.getSessionToken();

        // Token obtained for VaultTemplate; do not print current.getToken().
        if (current == null) {
            throw new IllegalStateException("Missing Vault session token");
        }
    }
}
```

This example uses a pre-existing token to focus on the **Java contract**; it does not solve production identity bootstrap. Environment variables can be observed by processes with appropriate OS privileges; for real workloads, prefer platform-bound authentication such as Kubernetes, cloud IAM, or AppRole with a secure SecretID delivery channel. `SimpleSessionManager` is unsuitable if the application expects the library to automatically renew a short-lived token.

### Integrating with Plain Spring Vault

Spring Vault's `AbstractVaultConfiguration` provides the `clientAuthentication()` configuration hook. Example **excerpting only the method to override** inside a configuration class that already configures endpoint, TLS, and HTTP client appropriately:

```java
@Override
public ClientAuthentication clientAuthentication() {
    // For demo use only when another system has already issued and manages the token.
    String value = environment.getRequiredProperty("vault.token");
    return new TokenAuthentication(value);
}
```

This snippet is a method inside a configuration class whose `environment` field is properly initialized, not a standalone runnable class. If the application uses Spring Cloud Vault, autoconfiguration can choose the auth method and session manager from `spring.cloud.vault.*` properties; you do not need to write `ClientAuthentication` manually for every service. Avoid registering multiple session configurations simultaneously so threads do not unintentionally use different tokens.

## 6. Why You Should Not Call `login()` on Every Secret Read

Suppose every HTTP request to `orders-api` calls `clientAuthentication.login()` before using `VaultTemplate`. Such a design can:

1. Create many redundant Vault tokens and increase load on auth endpoints.
2. Exhaust quotas or rate limits; with AppRole, it can also consume the SecretID's remaining use count.
3. Make it hard to track which tokens need revocation or have expired.
4. Bypass Spring Vault's built-in synchronization and session management.
5. Cause cascading failures during brief Vault outages even when an active session token is still valid.

Business code should depend on `VaultOperations` or `VaultTemplate`, letting `SessionManager` provide tokens according to lifecycle policy. If manual `login()` calls are needed for testing, isolate them behind a clear technical boundary and never treat direct calls as a substitute for session management.

## 7. Contracts to Respect When Implementing `ClientAuthentication` Yourself

Spring Vault already includes implementations for common auth methods. Write a custom implementation only when you genuinely have a proprietary token-issuing mechanism or an unsupported integration layer. A proper implementation must satisfy:

| Requirement area | Expected behavior |
|---|---|
| **Inputs** | Obtain proof from a trusted source, supporting refresh when the platform rotates credentials |
| **Login** | Call the proper auth mount/role using a TLS endpoint that verifies server identity |
| **Return contract** | Return a valid `VaultToken`; use `LoginToken` only when Vault-confirmed TTL/renewability metadata actually exists |
| **Errors** | Throw a contextual exception when denied or unable to reach Vault; never fall back to a root token |
| **Concurrency** | Avoid unsynchronized mutable state; `ClientAuthentication` is typically shared across threads |
| **Security** | Never log input credentials, `client_token`, SecretID, or JWT; never embed secrets in exception messages |
| **Lifecycle** | Let the session manager own caching/renewal/re-login; if self-managed, define a clear ownership contract |
| **Authorization** | Do not hardcode policies in Java or assume access is granted; final policies are verified and enforced by Vault |

When a token is supplied from an **external source**, `ClientAuthentication` can be represented via an adapter. The example illustrates the contract but **does not manage token refresh itself**:

```java
import java.util.function.Supplier;

import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.support.VaultToken;

public final class ExternalTokenAuthentication implements ClientAuthentication {
    private final Supplier<String> tokenSupplier;

    public ExternalTokenAuthentication(Supplier<String> tokenSupplier) {
        this.tokenSupplier = java.util.Objects.requireNonNull(tokenSupplier);
    }

    @Override
    public VaultToken login() {
        String value = tokenSupplier.get();
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("External token is unavailable");
        }

        return VaultToken.of(value);
    }
}
```

This adapter only makes sense when `Supplier` is backed by a trusted source; connection errors or permission limits on that source must be handled properly. If the source issues new tokens over time, `SimpleSessionManager` may retain the old token; choose a compatible session manager or rotation mechanism. Never include token details in exceptions or metrics.

## 8. Handling Failures: Knowing Where the Error Lives

A `ClientAuthentication.login()` call can fail while fetching credentials, during HTTP/TLS, in the auth method response, or when parsing the token. Errors on **post-login** requests belong to a separate boundary.

| Scenario | Failure boundary | How to diagnose |
|---|---|---|
| Cannot read JWT inside the Pod | Credential supplier before Vault login | Check projected volume, mount path, read permissions, and JWT lifecycle |
| `auth/kubernetes/login` denied | Auth method / Vault role | Check ServiceAccount, namespace, role, audience, and auth mount config |
| AppRole login fails | Auth method / secret distribution | Check RoleID/SecretID, TTL, use limits, CIDR restrictions, and exact auth mount |
| TLS handshake or hostname verification fails | Transport channel | Fix trust store, CA, hostname/SNI, and route to Vault; do not disable TLS verification |
| `login()` succeeds, yet KV returns `403` | Vault token authorization on subsequent API call | Inspect policy/capabilities and exact KV v1/v2 path; do not immediately blame `ClientAuthentication` |
| Secret read works initially, then fails after TTL | Session/token management | Inspect `LoginToken` metadata, `SessionManager`, renew/re-login, Vault audit logs, and token expiration time |
| `lookup-self` fails when using lifecycle manager | Token metadata lookup | Check Vault availability, lookup policy/permissions, and session manager configuration |

In Spring Vault, `VaultLoginException`, `VaultTokenLookupException`, and `VaultTokenRenewalException` are key exception types to recognize when observing authentication/session lifecycles; exact exceptions depend on the call path and library version. Never catch `Exception` and return `VaultToken.of("test-token")`, ignore `403`, or automatically switch to a higher-privilege token "just to keep running".

For observability, prioritize metrics on successful/failed logins and renewals, latency, auth mount, role (when non-sensitive), and categorized causes. Never use raw tokens or accessors as metric labels; never log HTTP bodies of login requests.

## 9. Testing the Contract Without a Live Vault Instance

To test Java logic that uses `ClientAuthentication`, you can substitute a lambda because it is a functional interface. The following JUnit 5 example verifies that `SimpleSessionManager` acquires a token once and reuses it within the session:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.support.VaultToken;

class ClientAuthenticationContractTest {

    @Test
    void simpleSessionReusesInitialToken() {
        AtomicInteger loginCount = new AtomicInteger();

        ClientAuthentication fake = () -> {
            loginCount.incrementAndGet();
            return VaultToken.of("fake-token-for-unit-test");
        };

        SessionManager manager = new SimpleSessionManager(fake);
        VaultToken first = manager.getSessionToken();
        VaultToken second = manager.getSessionToken();

        assertEquals(1, loginCount.get());
        assertEquals(first, second);
    }
}
```

This test **does not prove** that the token is accepted by Vault or that policies are correct, since no network request is sent. It only verifies the client/session manager contract. Full integration testing requires a Vault test instance and matching auth method configuration.

### Required Integration Test Matrix

| Test case | Expected behavior |
|---|---|
| Valid identity proof and valid role | `login()` returns a token; policy-permitted operations succeed |
| Invalid / expired proof or wrong audience | `login()` fails; no fake session is created |
| Login succeeds, but policy lacks permission | `VaultTemplate` is denied on the target API; does not repeatedly re-login seeking higher privileges |
| Renewable token nearing TTL expiration | Manager renews according to configured mechanism without causing unintended failures on normal operations |
| Token reaches max TTL / is non-renewable | Can re-authenticate if bootstrap credential remains valid; surfaces errors if credential source expires |
| Temporary Vault unavailability | Classifies error, applies bounded retries with backoff where appropriate; does not log credentials |
| Application shutdown | Token is handled according to token type and session manager policy; verify actual revocation behavior |

Do not pass fake test tokens into integration tests against a real Vault instance and conclude Vault is broken. Tests must separate **Java contract verification**, **real auth method verification**, and **secret engine authorization verification**.

## 10. Practice Lab: Choosing the Right Token Type and Session Manager

**Context.** The `orders-api` service runs on Kubernetes, logs in to Vault using a ServiceAccount JWT, and reads `kv/data/orders-api/db`. Vault returns a token with a 15-minute TTL, `renewable=true`, and policy `orders-read`. The application runs for days and handles concurrent requests.

**Design requirements:**

1. Identify the appropriate `ClientAuthentication` implementation and where the initial credential comes from.
2. Choose a session management class so the application does not re-login on every request.
3. State what runtime type `login()` may return and where TTL metadata should be read.
4. Analyze what happens if the token stops being renewable while the workload's JWT is still valid.
5. Explain why a successful `login()` does not guarantee permission to read `kv/data/other-team/secret`.

**Reference solution:**

- Configure `KubernetesAuthentication` with the role and ServiceAccount JWT source having the right audience; Vault must be configured to verify Kubernetes tokens and bind the matching ServiceAccount/namespace.
- Use `LifecycleAwareSessionManager` or lifecycle management provided by Spring Cloud Vault, reusing the token across `VaultTemplate` calls. Never call `login()` inside controllers or repositories.
- Login-based auth typically returns `LoginToken` (a subtype of `VaultToken`) containing `Duration` and renewability status; `policies` live on Vault, not as a default getter on the token value object.
- When renewal is no longer possible, the session manager may need to re-login using a valid JWT. If the JWT or role configuration is no longer valid, re-login fails; the application must surface that state rather than escalating privileges.
- The token is only allowed to call Vault APIs granted by policy; `orders-read` should only allow paths genuinely required by the application.

## 11. Self-Check Questions

1. What type does `ClientAuthentication.login()` return? Must it always make an HTTP call to Vault?
2. Which package does `VaultToken` belong to? Which package does `LoginToken` belong to, and what is their inheritance relationship?
3. Why can't you call `isRenewable()` directly on a variable of type `VaultToken`?
4. What can happen if you use `SimpleSessionManager` with a token that only lives 15 minutes in a service running all week?
5. When does `LifecycleAwareSessionManager` need to call `auth/token/lookup-self`? Why is metadata from `LoginToken` helpful?
6. Which tokens can be revoked on shutdown under Spring Vault's lifecycle behavior, and why shouldn't you assume every token behaves identically?
7. How do you prove that a secret-read failure is caused by a policy rather than the `ClientAuthentication.login()` step?

**Key takeaway:** `ClientAuthentication.login()` only promises to **provide a `VaultToken` for Vault access**. `LoginToken` enriches lifecycle metadata; `SessionManager` uses the token according to session policy; `VaultTemplate` calls the APIs; Vault policies govern resource access. Properly separating these four responsibilities makes switching auth methods, rotating tokens, and diagnosing failures much easier to control.

## References

- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): implementations, token lifecycle, and secure introduction.
- [Spring Vault API — `ClientAuthentication`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ClientAuthentication.html): `login()` signature.
- [Spring Vault API — `VaultToken`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultToken.html): token value object.
- [Spring Vault API — `LoginToken`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LoginToken.html): TTL, renewable, accessor, and token type.
- [Spring Vault API — `SessionManager`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/SessionManager.html) and [`LifecycleAwareSessionManager`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html): session and token management.
