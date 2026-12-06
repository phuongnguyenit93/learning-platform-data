# AuthenticationStepsOperator for Reactive Login in Spring Vault

## 1. Why Do We Need Reactive Login?

When a Java application uses **Spring Vault** to access HashiCorp Vault, it must obtain a **Vault token** after proving its identity. An application using synchronous `VaultTemplate` can call `ClientAuthentication.login()`. However, in a Spring WebFlux application or Reactor pipeline, blocking on an HTTP login call on an event-loop thread can cause stalls, especially under high concurrency or when Vault or the identity provider responds slowly.

**`AuthenticationStepsOperator`** in package `org.springframework.vault.authentication` handles reactive execution of the login flow. It accepts an `AuthenticationSteps` flow description, uses reactive clients to make HTTP requests, and provides **`Mono<VaultToken>`** via the `VaultTokenSupplier` interface.

This lesson belongs to the **Authentication Steps** chapter. The goal is to understand how to declare steps, how `AuthenticationStepsOperator` runs them upon subscription, how to manage the Vault token, and how to use that token in `ReactiveVaultTemplate`. The topic connects to broader **SPRING_VAULT** concepts: workload authentication, Vault ACL policies, KV v2, token/lease lifecycle, Transit, PKI, error handling, and integration testing.

After this lesson, you will be able to:

- Distinguish between `AuthenticationSteps`, `AuthenticationStepsOperator`, `AuthenticationStepsExecutor`, `VaultTokenSupplier`, and `ReactiveSessionManager`.
- Build an AppRole login flow with securely supplied inputs that executes upon subscription.
- Integrate with `ReactiveVaultTemplate` to read KV v2 without calling `.block()` on HTTP handler threads.
- Understand why Vault tokens must be reused, renewed, or replaced rather than logging in again on every request.
- Test reactive flows, login failures, ACL errors, token expiration, and secret isolation.

## 2. Components Collaborating During Authentication

| Component | Role | Result / Data Type |
| --- | --- | --- |
| `AuthenticationSteps` | **Declares** data sources, transformation steps, HTTP queries, and the final login step. | A flow description; does not log in immediately upon declaration. |
| `AuthenticationStepsFactory` | Builds `AuthenticationSteps` for a specific authentication method. | `getAuthenticationSteps()`. |
| `AuthenticationStepsOperator` | **Executes the flow reactively**, calls Vault or external services, and converts login responses into a token. | `getVaultToken(): Mono<VaultToken>`. |
| `AuthenticationStepsExecutor` | Executes the flow **synchronously**. | `login(): VaultToken`. |
| `VaultTokenSupplier` | Contract supplying tokens to the reactive Vault access layer. | `Mono<VaultToken>`. |
| `ReactiveSessionManager` | Manages a shared session token. | Supplies session tokens, typically via `getSessionToken()`. |
| `ReactiveLifecycleAwareSessionManager` | Tracks TTL, renews or re-authenticates across the lifecycle, and revokes tokens appropriately on shutdown. | Lifecycle-managed token. |
| `ReactiveVaultTemplate` | Calls KV, Transit, PKI, or Vault APIs using the session token. | Business `Mono`/`Flux`. |

A helpful mental model:

~~~mermaid
flowchart TD
    A["Workload credentials"] --> B["AuthenticationSteps: declare flow"]
    B --> C["AuthenticationStepsOperator"]
    C -->|"subscribe"| D["HTTP login to Vault"]
    D --> E{"Vault accepts?"}
    E -->|"Yes"| F["Mono<VaultToken>"]
    E -->|"No"| X["Mono.error(...)"]
    F --> G["ReactiveSessionManager"]
    G --> H["ReactiveVaultTemplate"]
    H --> I{"Vault ACL"}
    I -->|"Allow"| J["KV v2 / Transit / PKI"]
    I -->|"Deny"| K["403 permission denied"]
~~~

`AuthenticationStepsOperator` is only the **login executor**. It does not determine policies or secret access permissions: those decisions belong to the Vault auth role and ACL policies. Nor does it replace a full session manager.

### How Does Reactive Differ from Synchronous?

~~~text
Synchronous:
  AuthenticationSteps -> AuthenticationStepsExecutor.login()
                                        -> VaultToken

Reactive:
  AuthenticationSteps -> AuthenticationStepsOperator.getVaultToken()
                                        -> Mono<VaultToken>
                                        -> executes on subscribe
~~~

`Mono` describes an asynchronous computation that can emit **at most one value**, complete empty, or emit an error signal. Calling `getVaultToken()` to obtain the publisher does not mean an HTTP request has been executed. Only when Reactor/WebFlux subscribes do the steps run. Each subscription to an uncached publisher **can trigger a new login**; therefore, you must separate the concept of "reactive" from "log in only once."

## 3. Structure of the `AuthenticationSteps` DSL

`AuthenticationSteps` is a DSL for chaining **data source → transformation → terminal step**. Intermediate steps process an **authentication state object**, such as a JWT string, a map containing `role_id`/`secret_id`, or data fetched from a metadata service.

Common APIs:

| API | Meaning | Notes |
| --- | --- | --- |
| `AuthenticationSteps.just(VaultToken.of(...))` | Flow using a pre-supplied token. | Suitable for demos or externally managed tokens; does not perform a login to mint a new token. |
| `AuthenticationSteps.fromSupplier(...)` | Fetches input data from a `Supplier<T>` at execution time. | Custom suppliers might perform blocking work; understand scheduler implications. |
| `AuthenticationSteps.fromHttpRequest(...)` | Fetches input from an HTTP endpoint outside Vault. | Must verify trusted hosts and protect credentials. |
| `AuthenticationSteps.fromVaultRequest(...)` | Fetches input from a Vault endpoint before login. | Used when needing to unwrap/pull credentials from Vault. |
| `.map(...)` | Transforms the state object, e.g., JWT → login payload map. | Never log state contents if they contain secrets. |
| `.request(...)` | Performs an HTTP request as an intermediate step. | The result can be transformed further. |
| `.login("auth/{mount}/login", "approle")` | POSTs the current payload to Vault to log in. | `{mount}` is expanded; the mount is not necessarily the default path. |
| `.loginAt("approle")` | Shorthand for standard login endpoints. | Use only if your Spring Vault version has this API (available in 4.1). |

The **final** step must produce a `VaultToken`, such as `.login(...)`. Do not end a flow at a `.map(...)` and expect `AuthenticationStepsOperator` to infer how to log in.

### Example AppRole Flow

Vault AppRole uses `role_id` and (when required by the role) `secret_id` to log in via `auth/approle/login`. The snippet below describes the flow without performing the login yet:

~~~java
import java.util.Map;
import java.util.function.Supplier;
import org.springframework.vault.authentication.AuthenticationSteps;

public final class AppRoleSteps {

    public static AuthenticationSteps create(
            Supplier<String> roleId,
            Supplier<String> secretId) {

        return AuthenticationSteps.fromSupplier(
                () -> Map.of(
                    "role_id", roleId.get(),
                    "secret_id", secretId.get()))
            .login("auth/{mount}/login", "approle");
    }
}
~~~

This assumes `roleId.get()` and `secretId.get()` return valid, non-`null` strings. `Map.of` from Java 9 onward rejects `null` values. In real environments, credentials are supplied from a protected source rather than hardcoded in source code.

If AppRole is mounted at a different path, such as `auth/production-approle/`, replace `"approle"` with `"production-approle"`. With Spring Vault 4.1+, you can write `.loginAt("approle")` for standard login endpoint paths; to support 3.x versions as well, the example above uses `.login(String, String...)`.

Instead of constructing state manually, many Spring Vault auth methods already provide `AuthenticationStepsFactory` or static step factory methods. For instance, `AppRoleAuthentication.createAuthenticationSteps(options)` uses `AppRoleAuthenticationOptions`. This is especially useful when AppRole must pull `role_id`/`secret_id` from Vault, handle response wrapping, or when Kubernetes/JWT logins require specialized steps.

## 4. Preparing a Vault Lab and Least-Privilege Permissions

Suppose a test Vault runs at `https://vault.example.org:8200`, KV v2 is mounted at `secret/`, and the application needs to read a key `orders/config`. The commands below are run by a **Vault admin in the lab**, not with the runtime AppRole token:

~~~bash
# Only enable mounts that do not already exist.
vault secrets enable -path=secret -version=2 kv
vault auth enable -path=approle approle

vault kv put -mount=secret orders/config \
  endpoint=https://api-orders.example.org \
  mode=test
~~~

Create policy file `orders-read.hcl`:

~~~hcl
path "secret/data/orders/config" {
  capabilities = ["read"]
}
~~~

Apply the policy and create the AppRole:

~~~bash
vault policy write orders-read orders-read.hcl

vault write auth/approle/role/orders-reactive \
  token_policies=orders-read \
  token_ttl=15m \
  token_max_ttl=1h \
  secret_id_ttl=30m \
  secret_id_num_uses=10
~~~

Look up the RoleID and issue a SecretID for testing using an admin identity:

~~~bash
vault read -field=role_id \
  auth/approle/role/orders-reactive/role-id

vault write -f -field=secret_id \
  auth/approle/role/orders-reactive/secret-id
~~~

**Do not share the output of these two commands.** SecretID is a sensitive login credential; keep it out of CI logs, screenshots, shell history, and source code. In production, use response wrapping and a dedicated credential distribution mechanism. This example sets `secret_id_num_uses=10`, so if every subscription triggers a new login, the SecretID use quota will be exhausted quickly.

### Auth Roles and Vault Policies Protect Two Different Layers

The `orders-reactive` AppRole governs **who can obtain a Vault token** and attaches `orders-read` to that token. The policy only allows reading `secret/data/orders/config`; a successful login does not grant permission to list all of `secret/`, read another application's secrets, call Transit encrypt/decrypt, or issue PKI certificates.

Before testing with Java, you can manually test logging in with the test credentials to verify Vault is configured properly. Never use a root token for permission tests; root tokens bypass standard ACL checks.

## 5. Reactive Execution with `AuthenticationStepsOperator`

A long-supported constructor is:

~~~java
AuthenticationStepsOperator(
    AuthenticationSteps steps,
    WebClient webClient
)
~~~

In Spring Vault 4.1, there is also an overload accepting `ReactiveVaultClient` for requests to Vault and `WebClient` for external HTTP queries:

~~~java
AuthenticationStepsOperator(
    AuthenticationSteps steps,
    ReactiveVaultClient vaultClient,
    WebClient webClient
)
~~~

In older versions, `WebClient` handles HTTP for the authentication flow. Choose the overload matching your dependency version, and configure trusted HTTPS/TLS, timeouts, and the proper Vault API base path. In the example below, `vaultApiWebClient` is an **already configured** WebClient pointing to Vault API `/v1/`; if requests go to external systems, explicitly configure that client's target endpoints and access boundaries.

~~~java
import java.util.function.Supplier;
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsOperator;
import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.support.VaultToken;

public final class ReactiveAppRoleLogin {

    private final VaultTokenSupplier supplier;

    public ReactiveAppRoleLogin(
            WebClient vaultApiWebClient,
            Supplier<String> roleId,
            Supplier<String> secretId) {

        AuthenticationSteps steps = AppRoleSteps.create(roleId, secretId);
        this.supplier = new AuthenticationStepsOperator(steps, vaultApiWebClient);
    }

    public Mono<VaultToken> getVaultToken() {
        // Describes login; HTTP executes on subscribe.
        return supplier.getVaultToken();
    }
}
~~~

Example usage in a test context with a configured client:

~~~java
WebClient vaultApiWebClient = WebClient.builder()
    .baseUrl("https://vault.example.org:8200/v1/")
    .build();

ReactiveAppRoleLogin login = new ReactiveAppRoleLogin(
    vaultApiWebClient, roleIdSupplier, secretIdSupplier);

Mono<Boolean> authenticated = login.getVaultToken()
    .map(token -> token != null);
~~~

`roleIdSupplier` and `secretIdSupplier` are `Supplier<String>` instances declared and protected in the configuration layer. `authenticated` does not run until subscribed to. The example only checks whether a token was issued; never print `token.getToken()` to logs.

**Do not call `.block()` or manual `.subscribe()` inside a WebFlux controller** to "trigger login." Return the `Mono` to Spring WebFlux or compose it into another pipeline. Manual `.subscribe()` can detach errors from the originating request and make lifecycle coordination difficult to control.

### Do Blocking Suppliers Break Reactivity?

`AuthenticationStepsOperator` detects certain specialized suppliers, such as `ResourceCredentialSupplier`, to read files with non-blocking I/O; general suppliers can be offloaded to an appropriate scheduler to avoid running blocking work directly on the event loop. Even so, that is no reason to put long blocking database queries or heavy secret-reading operations inside a `Supplier` lambda. When credential sources are asynchronous, choose a retrieval mechanism suited to your API version, configure timeouts, and verify with thread/latency profiling tools.

## 6. Managing Tokens with `ReactiveSessionManager`

### The Problem: The Operator Alone Is Not an Application-Wide Token Store

A single login may produce a token that lives for 15 minutes. If every HTTP request subscribes to a fresh login flow, the application will:

- Hit Vault's auth endpoint too frequently, increasing latency and load on Vault.
- Exhaust AppRole's `secret_id_num_uses`, quickly causing subsequent logins to be rejected.
- Issue far more Vault tokens than necessary, complicating revocation and auditing.
- Potentially fail during a brief auth backend outage even while an existing token is still valid.

Therefore, after constructing `AuthenticationStepsOperator`, delegate token acquisition and reuse to a session manager. `ReactiveLifecycleAwareSessionManager` can obtain tokens from a `VaultTokenSupplier`, monitor TTL, renew renewable tokens, re-authenticate when needed, and revoke `LoginToken` instances appropriately on shutdown.

Example wiring the components together (abbreviated code; `scheduler` and `vaultApiWebClient` are configured, lifecycle-managed beans):

~~~java
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.authentication.AuthenticationStepsOperator;
import org.springframework.vault.authentication.ReactiveLifecycleAwareSessionManager;
import org.springframework.vault.authentication.ReactiveSessionManager;
import org.springframework.web.reactive.function.client.WebClient;

public ReactiveSessionManager createSessionManager(
        AuthenticationStepsOperator operator,
        TaskScheduler scheduler,
        WebClient vaultApiWebClient) {

    return new ReactiveLifecycleAwareSessionManager(
        operator, scheduler, vaultApiWebClient);
}
~~~

This is a **wiring method example**, not a complete Spring configuration: you must manage `TaskScheduler`, `WebClient`, SSL, lifecycle events, and closing the session manager on shutdown. Versions 4.1+ also support a constructor based on `ReactiveVaultClient`. When using `AbstractReactiveVaultConfiguration` with a `ClientAuthentication` that implements `AuthenticationStepsFactory`, Spring Vault already provides built-in wiring for the corresponding reactive components.

`CachingVaultTokenSupplier.of(operator)` also exists, but caching a token **is not equivalent** to full TTL tracking, renewal, and revocation provided by a lifecycle-aware session manager. Pick one consistent session strategy; avoid layering redundant caches.

### Token TTL Differs from Secret Leases

Vault tokens have a TTL, may be renewable or non-renewable, and can be revoked. Dynamic database credentials or PKI certificates have **their own** leases/lifetimes; managing the Vault token does not automatically renew every credential the application fetched. KV v2 holds versioned static secrets, which do not gain leases simply because the application uses reactive login.

AppRole has `secret_id_ttl` and `secret_id_num_uses` in addition to `token_ttl`. When a SecretID expires or runs out of uses, **re-login can fail** even with unchanged code; you need a mechanism to provision and rotate source credentials before expiration.

## 7. Using Tokens in `ReactiveVaultTemplate`

`ReactiveVaultTemplate` is the reactive class that executes requests against Vault; `VaultTemplate` is the synchronous counterpart. With `ReactiveVaultTemplate`, the token supplied by the supplier/session manager is attached to authenticated requests. An example initialization looks like:

~~~java
import java.net.URI;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.vault.authentication.ReactiveSessionManager;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultTemplate;

public ReactiveVaultOperations reactiveVaultOperations(
        ReactiveSessionManager sessionManager) {

    VaultEndpoint endpoint =
        VaultEndpoint.from(URI.create("https://vault.example.org:8200"));

    return new ReactiveVaultTemplate(
        endpoint, new ReactorClientHttpConnector(), sessionManager);
}
~~~

This example only illustrates the connection between `ReactiveSessionManager` and the template. In production, use centrally managed TLS, timeouts, proxy, Vault namespace (if any), endpoint, and connector configuration. A single `ReactiveVaultTemplate` can be safely reused across many requests within the same identity scope.

### Reading a KV v2 Secret

~~~java
import java.util.Map;
import reactor.core.publisher.Mono;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.Versioned;

public final class OrdersConfigReader {

    private final ReactiveVaultOperations vault;

    public OrdersConfigReader(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<String> readEndpoint() {
        return vault.opsForVersionedKeyValue("secret")
            .get("orders/config")
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Orders secret not found")))
            .map(Versioned::getData)
            .map(data -> {
                Object value = data.get("endpoint");
                if (!(value instanceof String)) {
                    throw new IllegalStateException("Invalid endpoint format");
                }
                return (String) value;
            });
    }
}
~~~

The path `"secret"` specifies only the **KV v2 mount**; `"orders/config"` is the relative key. The underlying KV v2 API includes a `data/` segment, which `opsForVersionedKeyValue` handles automatically. If the token only has `read` permission on `secret/data/orders/config`, a request reading `secret/data/finance/config` must be denied.

The `Mono<String>` can be returned directly from a WebFlux handler. When Vault responds with a permission error, the pipeline should emit the corresponding error to inform the caller; do not silently turn `403` errors into empty values or retry with a more privileged token.

## 8. Workload Authentication Without Embedding Secrets in the Application

To obtain a token from AppRole, the workload must be able to supply `role_id` and `secret_id` at the right time. In production, the input source may be a securely mounted read-only file, a wrapped token (response wrapping), or a managed credential delivery mechanism. When using Kubernetes, `KubernetesAuthentication` can build `AuthenticationSteps` based on the ServiceAccount JWT; with JWT auth, the auth role's audience/claims must be configured accurately. Several cloud identity methods also provide `AuthenticationStepsFactory`.

This allows the application to preserve a uniform model:

~~~text
Workload identity / Auth options
          |
          v
  AuthenticationSteps
          |
          v
 AuthenticationStepsOperator
          |
          v
  ReactiveSessionManager
          |
          v
    ReactiveVaultTemplate
          |
          v
  Vault ACL -> KV / Transit / PKI
~~~

Never use an arbitrary end-user JWT to log into a broadly privileged Vault role. Vault must verify the token signature, namespace, or audience according to the chosen auth method and grant least-privilege policies. `AuthenticationStepsOperator` merely executes that flow; it does not enforce role security rules itself.

In a multi-user WebFlux application, a single `ReactiveVaultTemplate` sharing one session manager normally represents **one service-level Vault identity**. If you need **per-user** Vault policies, you must design separate sessions/tokens per identity and never leak one user's token into another user's request.

## 9. Common Errors and How to Handle Them

| Symptom | Causes to Check | Correct Action |
| --- | --- | --- |
| `Mono` never triggers login | No subscription; pipeline was never consumed. | Return the `Mono` to WebFlux or compose it into a subscribed pipeline. |
| Vault receives repeated logins back-to-back | Calling `getVaultToken()` per request or subscribing repeatedly. | Use `ReactiveSessionManager`; inspect caching/lifecycle. |
| `403` at `auth/approle/login` | Wrong RoleID/SecretID, expired/exhausted SecretID, wrong auth mount. | Check AppRole, quota, TTL, audit logs, and credential source. |
| Login passes, but KV read returns `403` | ACL lacks `read` on `secret/data/...`. | Inspect role policies and actual token capabilities. |
| `404` when reading KV | Key missing, version deleted, or wrong path/mount. | Verify key and mount with an authorized identity. |
| TLS/CA or DNS error | Client does not trust Vault certificate or host cannot be resolved. | Configure truststore/SSL; check hostname and network. |
| `ReadTimeout`/high latency | Slow Vault or credential source; blocking supplier. | Measure timeouts, latency, schedulers, and upstream connectivity. |
| Errors start when token expires | Token not renewed; re-login cannot fetch fresh credentials. | Check lifecycle-aware manager, token TTL, and rotation. |
| WebFlux stalls | `.block()`, blocking file I/O, or synchronous work in pipeline. | Remove blocking from the event loop; use reactive APIs/non-blocking I/O. |
| Accidental token leak in logs | Logging payload/state, `VaultToken`, headers, or raw responses. | Scrub sensitive logs, restrict audit access, and rotate exposed credentials. |

**Clearly distinguish failure stages:** if login fails, the KV request was never sent; if login succeeds but KV is denied, inspect Vault ACLs. Use Vault audit logs and correlation/request IDs (without tokens or secret values) to correlate the two stages.

For transient errors such as interrupted connectivity to Vault, bounded retries with appropriate backoff may be applied. Never retry `403` or invalid credentials indefinitely; continuous retries can exhaust SecretID use counts, overload the auth backend, and mask misconfigurations.

## 10. Testing `AuthenticationStepsOperator` and Reactive Sessions

### 10.1. Verifying Lazy Evaluation and Error Signals

With Reactor, `StepVerifier` asserts the output of a `Mono`. The snippet below is a test helper for an integration test passed an operator configured with a valid AppRole:

~~~java
import reactor.test.StepVerifier;
import org.springframework.vault.authentication.AuthenticationStepsOperator;

public final class LoginAssertions {
    public static void assertCanLogin(AuthenticationStepsOperator operator) {
        StepVerifier.create(operator.getVaultToken())
            .assertNext(token -> {
                if (token == null) {
                    throw new AssertionError("No Vault token returned");
                }
            })
            .verifyComplete();
    }
}
~~~

Test fixtures should build the operator through a test Vault configuration, then call `LoginAssertions.assertCanLogin(operator)`. Creating the publisher without `verify()` or `subscribe()` does not run login; to test laziness, use an HTTP stub with a request counter:

1. Create `Mono` via `operator.getVaultToken()` and assert the login request count is 0.
2. Subscribe the first time, assert one login request, and receive the token.
3. Subscribe again **without a session manager** to verify whether a new login is triggered per the specific implementation.
4. Wire the operator into a session manager, send multiple concurrent KV accesses, and verify there is no login storm.

Avoid fixed `Thread.sleep()` calls on event threads in tests; use HTTP stubs and Reactor `StepVerifier` for observable states.

### 10.2. Integration Test Matrix

| Case | Setup | Expectation |
| --- | --- | --- |
| AUTH-01 | Valid AppRole, Vault ready | `Mono<VaultToken>` emits token and completes. |
| AUTH-02 | Invalid RoleID or SecretID | `Mono` emits an error; no valid token issued. |
| AUTH-03 | SecretID past TTL or out of `num_uses` | New login rejected per AppRole configuration. |
| REACTIVE-01 | `getVaultToken()` not subscribed | No HTTP login sent. |
| SESSION-01 | Multiple requests sharing session manager | Reuses token or renews/re-logins per lifecycle; does not log in on every request. |
| ACL-01 | Token has only `orders-read`, reads `orders/config` | PASS. |
| ACL-02 | Same token reads `finance/config` | DENY due to missing ACL; verified as permission error. |
| TTL-01 | Vault token expired | Session manager handles via renewal/re-login when valid credentials remain. |
| UPSTREAM-01 | Vault unavailable/timeout | Pipeline reports controlled error; never masks errors as empty data. |
| ROTATE-01 | AppRole SecretID rotated | When re-login is required, workload picks up the new credential from the provider. |

Every test must distinguish **authentication errors**, **authorization errors**, and **connection errors**. If `finance/config` does not exist or Vault fails to respond, that is not proof that policies restricted access; confirm `403 permission denied` from the target endpoint or `deny` capability on the token.

### 10.3. Observing Real Behavior Without Leaking Secrets

Useful metrics in staging include: login requests per auth mount; login success/failure rates; renew/re-login counts; latency from subscribe to token; `403` responses on login and KV endpoints; TLS/timeout error counts; and credentials hitting TTL or quota expiration.

Log only approved role identifiers, request IDs, and error categories. **Never** log `role_id`/`secret_id`, JWTs, `VaultToken`, `X-Vault-Token` headers, secret contents, or response bodies containing credentials. Protect audit logs and configure retention according to organizational policy.

## 11. Deployment Checklist and Self-Assessment Questions

Before using reactive login in production:

- [ ] Selected the right Vault auth method for the workload and set least-privilege role/ACL constraints.
- [ ] `AuthenticationSteps` accurately expresses the credential source, transformation steps, and mount's login endpoint.
- [ ] `AuthenticationStepsOperator` uses a client with verified TLS/CA, timeouts, and `/v1/` Vault endpoint.
- [ ] Application never calls `.block()` on the WebFlux event loop; `Mono` is composed and subscribed per request lifecycle.
- [ ] A `ReactiveSessionManager` is responsible for token reuse, renewal/replacement, and proper session shutdown.
- [ ] Rotation plan exists for RoleID/SecretID or workload JWTs; no credentials appear in code or logs.
- [ ] Tested successful login, failed login, ACL-denied KV access, and expired-token recovery.
- [ ] If using Transit or PKI, verified separate ACLs on those endpoints; login tokens do not grant blanket permissions.

### Self-Check Questions

1. How does `AuthenticationStepsOperator` differ from `AuthenticationStepsExecutor` in return type and execution model?
2. Why does calling `getVaultToken()` not immediately send an HTTP request? What triggers execution?
3. When using `AuthenticationSteps.fromSupplier(...).map(...).login(...)`, at what points is the state object used?
4. Why should you not subscribe to a fresh login `Mono` on every WebFlux request?
5. How does the role of `ReactiveLifecycleAwareSessionManager` differ from manually caching `Mono<VaultToken>`?
6. AppRole login succeeds, but `ReactiveVaultTemplate` receives `403` when reading KV: should you investigate the auth role or Vault ACLs first?
7. If the JWT/SecretID used for re-login has expired, does the fact that the current token can be renewed guarantee uninterrupted service? Why or why not?
8. When using `opsForVersionedKeyValue("secret").get("orders/config")`, which Vault API path needs permission in the policy?

## Official References

- [Spring Vault — Authentication Methods and Authentication Steps](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault API — AuthenticationStepsOperator](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsOperator.html)
- [Spring Vault API — AuthenticationSteps](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.html)
- [Spring Vault — Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
- [Spring Vault API — ReactiveLifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveLifecycleAwareSessionManager.html)
- [Spring Vault API — ReactiveVaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html)

Key takeaway: **`AuthenticationSteps` describes how to log in, `AuthenticationStepsOperator` executes the flow reactively and emits `Mono<VaultToken>`, and the session manager handles token lifecycle so `ReactiveVaultTemplate` can call Vault APIs in accordance with policy.**
