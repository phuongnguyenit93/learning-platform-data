# SimpleSessionManager and Scope of Responsibility

## 1. Why does a Spring Vault application need session management?

A Java application using **Spring Vault** and `VaultTemplate` to read KV secrets, call Transit encryption, or use PKI can send many requests to HashiCorp Vault. Each request requires a valid Vault token, but logging in again by workload identity (Kubernetes, AppRole, AWS IAM, etc.) after **every** operation both wastes time and increases load on the auth method.

`SimpleSessionManager` provides minimal session management: it obtains a `VaultToken` from `ClientAuthentication` and **reuses that token** for subsequent calls. The key limitation to remember: it **does not automatically renew tokens, does not automatically re-authenticate when a token expires, and does not automatically revoke tokens on application shutdown**.

This lesson belongs to the **Sessions and Token Lifecycle** chapter of the **SPRING_VAULT** module and helps learners:

1. Understand the relationship between `ClientAuthentication`, `SessionManager`, `VaultToken`, and `VaultTemplate`.
2. Explain token caching, initial login synchronization, and the reuse scope of `SimpleSessionManager`.
3. Recognize expired/revoked tokens and distinguish authentication errors from policy errors.
4. Compare `SimpleSessionManager` and `LifecycleAwareSessionManager`.
5. Write Java examples and verify them against a Vault dev server.

## 2. Participating components

| Component | Function | Scope |
| --- | --- | --- |
| `ClientAuthentication` | Calls `login()` to return a `VaultToken` | Can call a login endpoint or return a preconfigured token |
| `VaultToken` | Identifies a Vault access session | Only holds the token value; not a policy or scheduler |
| `SessionManager` | Supplies a token via `getSessionToken()` | Interface for token management strategy |
| `SimpleSessionManager` | Acquires the token initially and reuses it | Does not renew/revoke |
| `VaultTemplate` | Performs Vault operations using the token | Does not decide which capabilities the token has |
| Vault server | Verifies the token and ACL on each request | Enforces lifetime, policies, paths, and capabilities |

**Workload authentication** determines which identity the application receives a token under. **Vault authorization** determines which operations that token is allowed to perform. `SimpleSessionManager` only handles how Java obtains and uses the token; it does not elevate privileges, switch roles, or modify policies.

## 3. SimpleSessionManager flow

~~~mermaid
sequenceDiagram
    participant A as Java application
    participant T as VaultTemplate
    participant S as SimpleSessionManager
    participant C as ClientAuthentication
    participant V as Vault
    A->>T: kv.get("apps/demo")
    T->>S: getSessionToken()
    alt No token in manager yet
        S->>C: login()
        C-->>S: VaultToken T1
        Note over S: Cache T1
    end
    S-->>T: T1
    T->>V: GET KV v2 with T1
    V-->>T: Result per ACL and token validity
    A->>T: kv.get("apps/demo") second call
    T->>S: getSessionToken()
    S-->>T: Cached T1
    T->>V: GET KV v2 with T1
    V-->>T: Result
~~~

When a token is needed for the first time, `SimpleSessionManager` calls `ClientAuthentication.login()`. The login is **synchronized**: threads sharing **the same instance** do not race into duplicate logins at session initialization time. The token is stored in the manager and returned on subsequent calls.

Token acquisition may happen when `VaultTemplate` initializes or when the application triggers an authenticated operation, depending on configuration. The token is cached **per manager instance**, not in shared memory across JVMs, Pods, or all Spring application contexts.

On every request to Vault, the server still verifies the token and ACL permissions. A token still sitting in application memory **does not mean** it is still valid on Vault.

## 4. Responsibility boundaries of SimpleSessionManager

It can be instantiated directly via Spring Vault APIs:

~~~java
ClientAuthentication authentication = /* workload-appropriate mechanism */;
SessionManager sessions = new SimpleSessionManager(authentication);
VaultToken token = sessions.getSessionToken();
~~~

These classes live in `org.springframework.vault.authentication` (`ClientAuthentication`, `SessionManager`, `SimpleSessionManager`); `VaultToken` lives in `org.springframework.vault.support`.

| Behavior | Does SimpleSessionManager perform it? |
| --- | --- |
| Accepts `ClientAuthentication` on construction | Yes |
| Calls `ClientAuthentication.login()` to obtain initial token | Yes |
| Synchronizes the initial login request across multiple threads | Yes |
| Retains and returns the token for subsequent requests | Yes |
| Schedules token renewal based on TTL | **No** |
| Automatically calls `auth/token/renew-self` | **No** |
| Automatically detects an expired token and creates a new session | **No** |
| Automatically revokes the token when the Spring context is destroyed | **No** |
| Automatically rotates AppRole secret ID, Kubernetes JWT, or AWS credentials | **No** |
| Automatically manages leases for database credentials or PKI certificates | **No** |

**Practical consequence:** if token T1 is revoked or expires, the manager may still return T1 from memory. Vault may respond with **403 Forbidden** when receiving a request using T1. Calling `getSessionToken()` repeatedly does not force the manager to log in again.

You should also avoid creating a new `SimpleSessionManager` inside every secret-read method: each new instance has its own cache, defeating reuse and potentially generating repeated logins if `ClientAuthentication` has to call Vault to obtain a token.

## 5. Token TTL vs. secret lease TTL

Token TTL is determined by the **Vault server** based on auth method, role, policies, and lifetime limits. Spring Vault can be informed whether a token is renewable; `SimpleSessionManager` still does not schedule anything using that information.

Example of a non-renewable token with a 60-second TTL:

~~~text
t = 00s   Workload receives Vault token T1, TTL=60s
t = 05s   Spring Vault uses T1 -> GET succeeds
t = 25s   Spring Vault reuses T1 -> GET succeeds
t = 60s   T1 expires on the Vault server
t = 65s   SimpleSessionManager may still return T1
t = 65s   Vault rejects request using T1 (typically HTTP 403)
~~~

If the program runs longer than the TTL, an appropriate renewal/re-authentication mechanism is required; you cannot turn `SimpleSessionManager` into a renewal system simply by calling `getSessionToken()` again.

Distinguish four concepts:

- **Token TTL:** how long Vault allows the workload's token to be used.
- **Token renewal:** extending an eligible token, subject to Vault's limits.
- **Secret lease TTL:** lifetime of a dynamic credential, such as a Vault-issued database account or a PKI certificate.
- **Lease renewal/revocation:** operates separately on dynamic secrets; a valid token does not mean every secret lease has been renewed.

Spring Vault has separate lease management mechanisms. `SimpleSessionManager` does not manage the lifecycle of database credentials, Transit keys, or PKI certificates, nor does it grant permissions on `secret/data/...`, `transit/...`, or `pki/...` APIs.

## 6. Java example: explicit SimpleSessionManager configuration

The following example targets **Spring Vault 4.1+** and uses the `VaultClient` API. To observe caching behavior clearly, the example reads a short-lived token from the `LAB_VAULT_TOKEN` environment variable; this is for learning purposes, not a production workload authentication method.

~~~java
import java.net.URI;

import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultKeyValueOperationsSupport;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public class SimpleSessionDemo {

    public static void main(String[] args) {
        String address = System.getenv().getOrDefault(
                "VAULT_ADDR", "http://127.0.0.1:8200");
        String token = System.getenv("LAB_VAULT_TOKEN");

        if (token == null || token.isBlank()) {
            throw new IllegalArgumentException("LAB_VAULT_TOKEN is required");
        }

        VaultEndpoint endpoint =
                VaultEndpoint.from(URI.create(address));
        ClientAuthentication authentication =
                new TokenAuthentication(token);

        SessionManager sessionManager =
                new SimpleSessionManager(authentication);

        VaultClient client = VaultClient.builder()
                .endpoint(endpoint)
                .build();

        VaultTemplate vault =
                new VaultTemplate(client, sessionManager);

        for (int i = 1; i <= 2; i++) {
            VaultResponse response = vault.opsForKeyValue(
                    "secret",
                    VaultKeyValueOperationsSupport.KeyValueBackend.KV_2
            ).get("apps/session-demo");

            if (response == null || response.getData() == null) {
                throw new IllegalStateException("Secret not found");
            }

            // Do not log secret values or tokens.
            System.out.println("READ_OK attempt=" + i);
        }
    }
}
~~~

Both read attempts share the same `sessionManager`; `VaultTemplate` sends that token to Vault. `TokenAuthentication` reads the token already provided from the environment, so this snippet demonstrates token reuse, **not whether the Vault login endpoint was called once or twice**.

With **Spring Vault 3.x**, you can replace the template creation with the overload accepting `VaultEndpoint`, `ClientHttpRequestFactory`, and `SessionManager`:

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;

VaultTemplate vault = new VaultTemplate(
        endpoint,
        new SimpleClientHttpRequestFactory(),
        sessionManager
);
~~~

This overload still exists in Spring Vault 4.1 but is marked **deprecated**. When upgrading major versions, check the API matching your project's dependencies.

## 7. Verifying caching without a Vault server

To distinguish **token caching** from logging in every time, use a fake `ClientAuthentication` that counts `login()` calls. The Java example below is strictly a component-level check and does not send the fake token to Vault:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.support.VaultToken;

public class SessionCacheCheck {

    public static void main(String[] args) {
        AtomicInteger loginCalls = new AtomicInteger();

        ClientAuthentication fakeAuth = () -> {
            loginCalls.incrementAndGet();
            return VaultToken.of("fake-token-for-unit-test");
        };

        SimpleSessionManager sessions =
                new SimpleSessionManager(fakeAuth);

        VaultToken first = sessions.getSessionToken();
        VaultToken second = sessions.getSessionToken();

        if (loginCalls.get() != 1 || first != second) {
            throw new AssertionError("Unexpected token reuse");
        }

        System.out.println("PASS loginCalls=" + loginCalls.get());
    }
}
~~~

Expected output:

~~~text
PASS loginCalls=1
~~~

When running multiple threads, you must **share the exact same instance** and verify that initial login is not multiplied by a race condition. If you create a new `SimpleSessionManager` per thread, the result will differ because each manager has its own cache.

Do not conclude that a token is still valid just because `first == second`. The check above does not validate the token, TTL, or policies against a real Vault server.

## 8. Vault lab: success, expiration, and revocation

This lab uses only a **Vault dev server** and dummy data, running Bash commands on Linux/macOS/Git Bash. You need the Vault CLI and cURL if you want to inspect HTTP status codes directly.

### 8.1. Prepare Vault and KV v2

First terminal:

~~~bash
vault server -dev -dev-root-token-id=root
~~~

Second terminal:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="root"

vault status
vault secrets list -detailed
~~~

In dev mode, the `secret/` mount is usually already enabled as KV v2. If it **does not exist yet**, create it with the command below; if it already exists, only verify the version and do not mount on top of it:

~~~bash
vault secrets enable -path=secret -version=2 kv
~~~

Create a test secret and a **read-only** policy for that exact key:

~~~bash
vault kv put -mount=secret apps/session-demo \
  value="for-local-testing-only"

vault policy write session-demo-read - <<'HCL'
path "secret/data/apps/session-demo" {
  capabilities = ["read"]
}
HCL
~~~

Note that KV v2 uses the API path **`secret/data/apps/session-demo`**, even though CLI commands use the logical key `apps/session-demo`.

### 8.2. Issue a short-lived token for the application

Use the root token only to create a simulated token; do not pass the root token into Java:

~~~bash
APP_TOKEN="$(vault token create \
  -policy=session-demo-read \
  -ttl=90s \
  -renewable=false \
  -field=token)"
~~~

Vault may cap TTL via system configuration. Using `-renewable=false` makes non-renewability explicit in the lab; **`SimpleSessionManager` still does not automatically renew even when a token is renewable**.

Verify permissions before the TTL expires:

~~~bash
VAULT_TOKEN="$APP_TOKEN" vault kv get \
  -mount=secret apps/session-demo
~~~

The read command is expected to succeed. To run the Java example in section 6, pass the same token via an environment variable:

~~~bash
export LAB_VAULT_TOKEN="$APP_TOKEN"

# Run the compiled SimpleSessionDemo class in your IDE/Java application.
# Do not print the value of LAB_VAULT_TOKEN to the terminal or CI logs.
~~~

Java is expected to print `READ_OK attempt=1` and `READ_OK attempt=2` while the token is valid and the secret exists.

### 8.3. Check after the token expires

Let the token expire according to its actual TTL and then reuse the **same old token** without creating a new one:

~~~bash
VAULT_TOKEN="$APP_TOKEN" vault kv get \
  -mount=secret apps/session-demo
~~~

Vault typically rejects it with a token/permission denied error (HTTP 403). In a still-running Java application, `SimpleSessionManager` may still return the old token; the next `kv.get` request will fail. If you restart Java while still passing the old `LAB_VAULT_TOKEN`, a new manager **cannot make the old token valid again**.

### 8.4. Test revocation before TTL expiration

Create another token with a longer TTL to test active revocation:

~~~bash
REVOKE_TOKEN="$(vault token create \
  -policy=session-demo-read \
  -ttl=10m \
  -field=token)"

VAULT_TOKEN="$REVOKE_TOKEN" vault kv get \
  -mount=secret apps/session-demo

# The shell still holds VAULT_TOKEN=root, so revoke runs with root privileges.
vault token revoke "$REVOKE_TOKEN"

VAULT_TOKEN="$REVOKE_TOKEN" vault kv get \
  -mount=secret apps/session-demo
~~~

Result: the read before revocation succeeds; the read after revocation fails. This proves **the Vault server decides token validity**, not the token value cached in the JVM.

### 8.5. Distinguish authorization errors from expired tokens

A valid token without a `read` policy on the exact path is still rejected by Vault. That is an **ACL** issue, not a bug in `SimpleSessionManager`. Likewise, if the token has `read` but the key does not exist, the result is typically **404/no data**, which should not be treated automatically as an access-permission error.

In a Java service, errors must be classified for operations: workload authentication, expired/revoked token, missing path ACL capability, deleted KV key, network error, or TLS error. Do not retry infinitely with the old token and do not switch to a root token upon encountering 403.

## 9. Comparison with LifecycleAwareSessionManager

For long-running workloads, Spring Vault provides `LifecycleAwareSessionManager` to manage tokens across their lifecycle. Practical differences:

| Criterion | `SimpleSessionManager` | `LifecycleAwareSessionManager` |
| --- | --- | --- |
| Acquires token via `ClientAuthentication` | Yes | Yes |
| Reuses token within the session | Yes | Yes |
| Synchronizes login across threads | Yes | Yes |
| Schedules renewal for eligible tokens | **No** | Yes |
| Tracks TTL/renewability via lookup when appropriate | **No** | Yes |
| Discards old token and attempts re-login when renewal fails with invalid-token error | **No** | Yes |
| Revokes login token on dispose | **No** | Yes, for eligible **service tokens** |
| Participates in bean lifecycle and requires a scheduler | No scheduled management | Yes |
| Manages dynamic secret leases | No | Not its core responsibility |

Spring Vault documentation describes `LifecycleAwareSessionManager` as scheduling renewal for renewable tokens, refreshing tokens when necessary, and handling revocation when the bean stops. However, **infinite renewal is not guaranteed**: it still depends on max TTL, token type, policies, and auth method health. Some tokens (for example batch tokens) behave differently from service tokens; do not assume every token will be revoked on shutdown.

**Defaults depend on how you initialize:**

- When constructing `new SimpleSessionManager(authentication)` directly, you explicitly opt out of renew/revoke behavior.
- When using `new VaultTemplate(endpoint, authentication)`, the template may use simple session management for the supplied `ClientAuthentication`.
- When extending `AbstractVaultConfiguration`, Spring Vault configures **`LifecycleAwareSessionManager`** by default.
- If using Spring Cloud Vault or Vault Agent, inspect the auto-configuration class and token mechanism used in **your project version**; do not assume one manager applies to every integration style.

### When to choose which?

`SimpleSessionManager` suits demos, unit tests, or short-lived batch jobs with their own token and cleanup mechanism. A continuously running Spring Boot service with short-TTL tokens typically needs an appropriate renew/re-authentication strategy or an external out-of-process token management solution.

**Do not set TTL to infinity, hardcode root tokens, or drop ACLs just to avoid lifecycle handling.** It is far better to grant a least-privilege workload identity, manage credentials securely, and verify behavior when tokens become invalid.

## 10. Common mistakes and how to distinguish them

### "Can SimpleSessionManager call login again when the token expires?"

It has no automatic lifecycle refresh or re-authentication mechanism. It reuses the stored token; calling `getSessionToken()` repeatedly does not turn an expired token into a new token.

### "Will switching to LifecycleAwareSessionManager fix a 403 caused by policy?"

No. A `403` can come from an invalid token **or** a valid token lacking capabilities for the path. Renewing a session does not fix ACLs. You must inspect roles, policies, and actual API paths, such as `data/` in KV v2.

### "Should a separate SessionManager be used per end user?"

In the model where a Java application accesses Vault using a **workload identity**, the session manager represents the application. That token's Vault policies do not automatically authorize per end user or tenant. The API must still authenticate and authorize each user via Spring Security or the business layer.

### "Can a cached token be treated as proof that Vault is always online?"

No. The manager stores the token value; it does not guarantee the server is up, TLS is valid, the token is still unexpired, or the secret key exists. Verification must rely on real requests and Vault state.

### "If the token is renewed, are dynamic secrets renewed too?"

No. Token TTL and the lease TTL of dynamic database credentials/PKI are two separate lifecycles. You need appropriate lease management and renewal/revocation policies from the secrets engine.

### "Should tokens be logged for troubleshooting?"

No. Log the operation level, role/workload, sanitized Vault path, status, and correlation ID when needed. Never log Vault tokens, AppRole secret IDs, Kubernetes JWTs, secret values, or sensitive response data.

## 11. Recommended test matrix

| Scenario | Setup | Expected outcome |
| --- | --- | --- |
| Initial login | Mock `ClientAuthentication` with a counter | Token is acquired once when needed |
| Token cache | Two `getSessionToken()` calls on the same manager | Same token, no second login |
| Concurrent access | Multiple threads sharing one manager | Initial login is not duplicated due to race |
| Token TTL expired | Vault dev, short-lived token | Requests after TTL are rejected by Vault |
| Token revoked | Operator revokes the active token | Next read is rejected; Simple manager does not self-recover |
| Valid token lacking ACL | Policy denies `read` on KV path | Vault returns 403 even before token expires |
| Deleted secret | Token has permission but key does not exist | Distinguish missing data from 403 |
| Long-running service | Renewable token, lifecycle-aware manager | Verify renew/re-login according to token capabilities |
| Dynamic secret lease expired | Issue credential with short lease | Separate lease mechanism is responsible |

For integration testing, use an isolated dev/test Vault or Testcontainers and verify **actual behavior**: error codes, presence/absence of secrets, no sensitive value leakage, and no broader permissions than expected.

## 12. Lab cleanup and self-check

Only on the **Vault dev server** dedicated to this lab, the root token can clean up test data:

~~~bash
# An expired token may no longer exist to revoke.
vault token revoke "$APP_TOKEN"

# Delete the KV v2 secret and all versions of the test key.
vault kv metadata delete -mount=secret apps/session-demo
vault policy delete session-demo-read
~~~

`vault kv metadata delete` permanently deletes the key's data. Never run it against real secrets or an unverified mount.

Self-check questions:

1. Suppose there are 100 Vault reads through the same `SimpleSessionManager`. Why doesn't `ClientAuthentication.login()` need to be called 100 times?
2. After token T1 expires, is `getSessionToken()` guaranteed to return a new token T2?
3. Which tasks does `LifecycleAwareSessionManager` improve over `SimpleSessionManager`?
4. When the workload JWT or AppRole credential changes, does `SimpleSessionManager` automatically create a new session?
5. Why must the lifetime of a Vault token and the lease of a database credential be tracked separately?

**Answer hints:** (1) token caching; (2) no; (3) renewal/revocation and lifecycle management; (4) no; (5) the token authenticates Vault calls while the lease governs the issued dynamic secret.

### References

- [Spring Vault — VaultTemplate and Session Management](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html).
- [SimpleSessionManager — Spring Vault API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/SimpleSessionManager.html).
- [SessionManager — Spring Vault API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/SessionManager.html).
- [LifecycleAwareSessionManager — Spring Vault API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html).
- [VaultTemplate — Spring Vault API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html).

`SimpleSessionManager` helps a Java application **obtain and reuse a Vault token within a simple session**. Any requirements for token renewal/revocation, re-authentication, and secret lease lifecycles must be handled by the components responsible for them.
