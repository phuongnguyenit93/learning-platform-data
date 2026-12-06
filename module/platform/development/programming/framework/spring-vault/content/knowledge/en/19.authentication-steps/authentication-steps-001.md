# Describing an Authentication Chain Independent of Execution Model

A Java application that wants to access HashiCorp Vault must first **obtain a Vault token**. For example, a workload using AppRole needs to retrieve `role_id` and `secret_id`, build a login payload, and send `POST /v1/auth/approle/login`; a workload running on AWS EC2 may need to fetch an identity document from the metadata service, transform the data, and log in at `auth/aws/login`. Those are **the steps of the authentication flow**. Whether to run them with a synchronous HTTP client or in a reactive model is a separate decision.

In Spring Vault, `AuthenticationSteps` lets you **describe** authentication steps as a pipeline without executing those steps immediately. An executor can interpret the pipeline to obtain a token. The same `AuthenticationSteps` description can be executed by `AuthenticationStepsExecutor` in a synchronous program or `AuthenticationStepsOperator` in a reactive program. This ability to decouple **flow description** from **execution model** is the core focus of this lesson in the **Authentication Steps** chapter.

The ultimate goal remains a `VaultToken` used by `VaultTemplate`/`VaultOperations` or `ReactiveVaultTemplate`, governed by authorization policies, token lifetimes, renewal mechanisms, and error handling of the **SPRING_VAULT** application. The authentication chain does not itself grant permissions to read KV secrets, encrypt via Transit, or issue PKI certificates: those permissions reside in the **Vault policies** attached to the token after a successful login.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between `ClientAuthentication`, `AuthenticationSteps`, `AuthenticationStepsFactory`, the executors, and session managers.
2. Describe a pipeline with **data source → state transformation → terminal login operation** using the Spring Vault API.
3. Explain why `fromSupplier(...)` and HTTP requests declared in steps do not execute immediately when building the pipeline.
4. Use the same `AuthenticationSteps` for both **synchronous** and **reactive** execution without duplicating payload-building logic.
5. Know when to use built-in factories for AppRole, AWS, Kubernetes, or Token, and when you need to compose custom steps.
6. Identify where to handle errors, secure credentials, manage token TTL, renew/re-login, and test authentication.

## 2. Why Do We Need Authentication Steps?

A traditional `ClientAuthentication` object provides a `login()` method that both knows **what to do** and directly performs the authentication call to return a `VaultToken`.

For example, an AppRole implementation might sequentially:

1. Read the role ID and secret ID from a provider;
2. Assemble the JSON `{"role_id":"...","secret_id":"..."}`;
3. Send an HTTP POST to the login endpoint;
4. Read the token from the Vault response.

An implementation coupled to a synchronous client is convenient for synchronous programs. However, when building `ReactiveVaultTemplate`, you cannot arbitrarily call a blocking `login()` on the reactive processing thread. Separating the **chain declaration** lets Spring Vault reuse a single authentication logic across multiple runtimes.

```mermaid
flowchart TD
    S["Define AuthenticationSteps"] --> A["Data source: Supplier / HTTP / value"]
    A --> B["State transformation: map / zipWith / request"]
    B --> C["Terminal step: login"]
    C --> E{"Choose execution mode"}
    E --> D["AuthenticationStepsExecutor<br/>synchronous"]
    E --> R["AuthenticationStepsOperator<br/>reactive"]
    D --> T["VaultToken"]
    R --> T
    T --> V["Session manager → VaultTemplate or ReactiveVaultTemplate"]
```

This diagram illustrates **two selectable execution paths**; it does not mean an application runs both executors simultaneously for a single login.

### Distinguishing the Components

| Spring Vault Component | Primary Responsibility | Executes Login Directly? |
| --- | --- | --- |
| `AuthenticationSteps` | Holds the **definition** of the authentication pipeline | **No**, when merely creating the object |
| `AuthenticationSteps.Node<T>` | Intermediate node representing state of type `T` and the next operator | **No**, when merely composing |
| `AuthenticationStepsFactory` | Provides `getAuthenticationSteps()` for a specific auth mechanism | Only builds the description |
| `AuthenticationStepsExecutor` | Interprets steps using a synchronous HTTP client; implements `ClientAuthentication` | **Yes**, when `login()` is called |
| `AuthenticationStepsOperator` | Interprets steps using Reactor, returning `Mono<VaultToken>` | **Yes**, when the publisher is subscribed to |
| `ClientAuthentication` | Synchronous contract to obtain a token via `login()` | Depends on implementation; usually yes |
| `VaultToken` / `LoginToken` | Token value; `LoginToken` additionally contains TTL/renewability | No |
| `SessionManager` | Supplies tokens for Vault requests; implements lifecycle with renew/re-login | Uses the configured auth mechanism |

According to the Spring Vault API, `AuthenticationSteps` and the executors have been available since the Spring Vault 2.0 line. Constructor names, HTTP clients, and certain operators depend on the version; examples in this lesson prioritize the API documented for **Spring Vault 4.1.x** and note where differences exist.

## 3. What Parts Make Up a Pipeline?

`AuthenticationSteps` typically has three stages:

**Source** creates the initial state. A source can be an existing value, a `Supplier<T>` invoked at runtime, or the result of an HTTP request.

**Intermediate steps** use the current state to transform data, combine multiple sources, or make additional HTTP calls. Each `Node<T>` carries the current data type so the compiler can enforce type checking during further composition.

**Terminal step** converts the state into a `VaultToken` or performs a login at a Vault endpoint, producing the completed `AuthenticationSteps` object.

```mermaid
flowchart LR
    A["Supplier<RoleCredentials>"] --> B["map: build login Map"]
    B --> C["login: auth/approle/login"]
    C --> D["Vault returns auth.client_token"]
    D --> E["VaultToken / LoginToken"]
```

**Example of state flowing across nodes:**

| Node | State Type | Sample Data | Purpose |
| --- | --- | --- | --- |
| Source | `RoleCredentials` | `roleId`, `secretId` | Fetch credentials from a trusted environment |
| `map` | `Map<String, String>` | Two fields `role_id` and `secret_id` | Format request body according to the Vault AppRole API |
| `login` | `VaultToken` | Token issued by Vault with TTL/policies | Terminate the authentication chain |

Do not treat `Node` instances as long-lived session state: **authentication state** is only intermediate data used to obtain a token, and it often contains sensitive credentials.

## 4. Minimal Example: An Already Available Token

If a workload receives an existing Vault token from a secure distribution mechanism and only needs to pass that token to the session system:

```java
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.support.VaultToken;

VaultToken token = VaultToken.of(existingTokenFromSecureSource);
AuthenticationSteps steps = AuthenticationSteps.just(token);
```

`existingTokenFromSecureSource` is a variable supplied by the application; never hardcode a real token in source code. This is a **single-step pipeline**: it does not call a login endpoint in Vault and does not need to construct a payload.

A simple `just(VaultToken)` operation differs from calling `POST /auth/.../login`. The token is still subject to its own lifetime and permissions. If the application needs to know TTL/renewability for lifecycle management, it can use **self-lookup** or configure `TokenAuthentication` appropriately.

Another source is `fromValue(value)`, but that method returns a **`Node<T>`** for further composition and requires a terminal step; it does not implicitly mean logging in.

## 5. AppRole Example: Describe First, Execute Later

AppRole enables machines or workloads to use `role_id` and `secret_id` to obtain a Vault token. This lesson uses AppRole because it clearly demonstrates **all three stages** of a pipeline.

Assume Vault has the auth method enabled at `auth/approle/` and a matching role with minimal policies. The login request is:

```http
POST /v1/auth/approle/login
Content-Type: application/json

{
  "role_id": "<role-id>",
  "secret_id": "<secret-id>"
}
```

### 5.1. Describing the Pipeline with `fromSupplier`

```java
import java.util.Map;
import java.util.function.Supplier;
import org.springframework.vault.authentication.AuthenticationSteps;

// This method ONLY builds the flow; it does not send a request to Vault yet.
static AuthenticationSteps appRoleSteps(
        Supplier<String> roleIdProvider,
        Supplier<String> secretIdProvider) {

    return AuthenticationSteps
            .fromSupplier(() -> Map.of(
                    "role_id", roleIdProvider.get(),
                    "secret_id", secretIdProvider.get()))
            .login("auth/{mount}/login", "approle");
}
```

Key points to read carefully:

1. `fromSupplier(...)` **registers the source** `Supplier<Map<String, String>>`. The lambda body executes **when the executor interprets the steps**, not when `appRoleSteps(...)` is called.
2. `Map.of(...)` builds the exact body required by the AppRole endpoint. Values passed in must be non-`null` and retrieved from a secure source.
3. `login("auth/{mount}/login", "approle")` is a **terminal operation**: Spring Vault uses the current map to POST to the corresponding Vault auth endpoint.
4. The value `"approle"` is the **mount path of the auth method**. If Vault mounts AppRole at `auth/teams/approle/`, the login URI must change accordingly; do not assume the role name equals the mount name.
5. Template parameters are processed according to URL-encoding rules; never concatenate untrusted input directly into the endpoint.

When using Spring Vault 4.1 or later, you can shorten the terminal step:

```java
AuthenticationSteps steps = AuthenticationSteps
        .fromSupplier(() -> Map.of(
                "role_id", roleIdProvider.get(),
                "secret_id", secretIdProvider.get()))
        .loginAt("approle"); // Spring Vault 4.1+
```

`loginAt("approle")` resolves to the `auth/approle/login` path; if you need a non-standard endpoint, use `login(uriTemplate, uriVariables)`.

### 5.2. Writing an Explicit `map` Transformation Step

In a real project, the credential source may return an object different from the HTTP payload:

```java
import java.util.Map;
import org.springframework.vault.authentication.AuthenticationSteps;

record AppRoleCredentials(String roleId, String secretId) {}

AuthenticationSteps steps = AuthenticationSteps
        .fromSupplier(() -> new AppRoleCredentials(
                roleIdProvider.get(),
                secretIdProvider.get()))
        .map(credentials -> Map.of(
                "role_id", credentials.roleId(),
                "secret_id", credentials.secretId()))
        .login("auth/{mount}/login", "approle");
```

After `fromSupplier(...)`, the state has type `AppRoleCredentials`; after `map(...)`, the state becomes `Map<String, String>`. This is the advantage of a typed DSL: the code explicitly shows **when data is transformed into the request body**.

`record` requires Java 16+; on older Java versions, replace it with an equivalent class/POJO. The snippet shows the core logic of a method that already has `roleIdProvider` and `secretIdProvider`, not a standalone runnable Java file.

### 5.3. Synchronous Execution

Once you have `AuthenticationSteps steps`:

```java
import org.springframework.vault.authentication.AuthenticationStepsExecutor;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.support.VaultToken;
import org.springframework.web.client.RestClient;

// Spring Vault 4.1+: VaultClient handles HTTP calls to Vault.
VaultClient vaultClient =
        VaultClient.create("https://vault.internal.example:8200");

// RestClient is for external HTTP steps outside Vault if the pipeline uses any.
RestClient externalClient = RestClient.builder().build();

AuthenticationStepsExecutor executor =
        new AuthenticationStepsExecutor(steps, vaultClient, externalClient);

VaultToken token = executor.login();
// Never log token.getToken().
```

**Only at `executor.login()` is the pipeline executed**: reading credentials from the supplier, building the request body, sending HTTP requests, and obtaining the token. `AuthenticationStepsExecutor` implements `ClientAuthentication`, so it can be used in place of a synchronous `ClientAuthentication` implementation in appropriate configurations.

The `VaultClient.create(...)` example illustrates passing a URL. In production, you must configure **TLS trust**, mTLS if required, namespace (if used), timeouts, controlled retries, and the exact endpoint. Never include sensitive information in the URL.

**Version compatibility:** Spring Vault 4.1 provides the constructor `AuthenticationStepsExecutor(steps, VaultClient, RestClient)`. Older versions have a constructor taking `RestOperations`, which is marked deprecated in the 4.1 API; do not mix configuration snippets from the two client generations without checking your version.

## 6. The Same Steps in a Reactive Model

One design goal of `AuthenticationSteps` is reusing authentication descriptions for programs using Reactor and WebFlux.

```java
import org.springframework.vault.authentication.AuthenticationStepsOperator;
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.support.VaultToken;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

ReactiveVaultClient reactiveVaultClient =
        ReactiveVaultClient.create("https://vault.internal.example:8200");
WebClient externalWebClient = WebClient.builder().build();

AuthenticationStepsOperator operator =
        new AuthenticationStepsOperator(
                steps, reactiveVaultClient, externalWebClient);

Mono<VaultToken> tokenMono = operator.getVaultToken();
// The pipeline is triggered when a subscriber subscribes to tokenMono.
```

`AuthenticationStepsOperator` implements the `VaultTokenSupplier` contract. It is not a blocking `ClientAuthentication`; its `getVaultToken()` method returns `Mono<VaultToken>`. The reactive model executes appropriate HTTP requests using `ReactiveVaultClient`/`WebClient` and **defers execution until subscription**.

For a standard `Supplier` source, the reactive implementation has mechanisms to avoid running blocking logic directly on the event loop. However, that **does not inherently make an arbitrary supplier non-blocking**. If the credential source is a file, metadata endpoint, or other I/O system, you should use an appropriate abstraction/request and evaluate latency.

Do **not** call `.block()` or manually `.subscribe()` just to obtain a token in every WebFlux handler. In real applications, the token supplier should be integrated with a `ReactiveSessionManager` configuration or the corresponding reactive Vault component to manage tokens and avoid triggering a new login per business request.

### Comparing One Pipeline, Two Executors

| Property | `AuthenticationStepsExecutor` | `AuthenticationStepsOperator` |
| --- | --- | --- |
| Token retrieval API | `VaultToken login()` | `Mono<VaultToken> getVaultToken()` |
| Model | Synchronous, blocking call at login point | Reactive; non-blocking HTTP via Reactor chain |
| Contract | `ClientAuthentication` | `VaultTokenSupplier` |
| Vault client | `VaultClient` (4.1) | `ReactiveVaultClient` (4.1) |
| External HTTP | `RestClient` | `WebClient` |
| Best suited for | `VaultTemplate` and synchronous configurations | `ReactiveVaultTemplate` and reactive configurations |
| Shared artifact | **Same `AuthenticationSteps`** | **Same `AuthenticationSteps`** |

There is no need to maintain two identical DSL definitions; simply change the executor and session integration according to the application.

## 7. Core Operators and Their Meanings

Here are the key APIs on `AuthenticationSteps` and `AuthenticationSteps.Node<T>`:

| Group | API | Role |
| --- | --- | --- |
| Source | `just(VaultToken)` | Simple pipeline with an existing token |
| Source | `fromValue(value)` | Start with an existing value, returning `Node<T>` |
| Source | `fromSupplier(supplier)` | Fetch data when the executor runs |
| Source | `fromHttpRequest(request)` | Start with an HTTP request, e.g., external metadata outside Vault |
| Source | `fromVaultRequest(request)` | Start with a request to Vault |
| Intermediate | `map(function)` | Transform state of type `T` to `R` |
| Intermediate | `request(httpRequest)` | Use a request to fetch additional data during flow execution |
| Intermediate | `zipWith(otherNode)` | Combine two sources into a `Pair<L, R>` |
| Intermediate | `onNext(consumer)` | Execute a callback as state passes through the node |
| Terminal | `login(uriTemplate, vars...)` | POST the current state to a Vault endpoint to obtain a token |
| Terminal | `loginAt(authMount)` | POST to `auth/{mount}/login`, available since 4.1 |
| Terminal | `login(mappingFunction)` | Convert the current state into a `VaultToken` using a function |
| Terminal | `login(httpRequest)` | Execute a login request described by `HttpRequest<VaultResponse>` |

**Distinguishing HTTP sources:**

- `fromHttpRequest(...)` describes a general HTTP request, such as fetching identity material from a metadata service outside Vault.
- `fromVaultRequest(...)` describes a request to Vault.
- Both remain **descriptions**; the appropriate HTTP client is used by the executor at runtime.

### Example: Building an HTTP Source

```java
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationSteps.HttpRequestBuilder;

AuthenticationSteps.HttpRequest<String> request =
        HttpRequestBuilder
                .get("https://identity.example.internal/workload-id")
                .as(String.class);

// Describes a GET step. No network request happens at this point.
AuthenticationSteps.Node<String> identity =
        AuthenticationSteps.fromHttpRequest(request);
```

This is only the **source** part to illustrate `HttpRequestBuilder`; producing a token requires transformation steps matching the specific auth method and a terminal `login(...)`. The URL must point to a trusted and controlled system; never pass a URL taken directly from user input into a credential-issuing request.

`HttpRequestBuilder` provides methods such as `get(...)`, `post(...)`, `put(...)`, `method(...)`, `with(HttpHeaders)`, `with(HttpEntity)`, and `as(Class)`. The builder declares **what request is needed and what response type is expected**; it is not an HTTP client that executes by itself. Headers and bodies containing secrets must be treated as sensitive credentials.

### When to Use `zipWith`?

For example, if a flow needs a **role ID** from source A and a **secret ID** from source B, you can describe two `Node` instances, combine them with `zipWith(...)`, and then `map(...)` to a JSON body. The combined result has type `AuthenticationSteps.Pair<L, R>`. Use `zipWith` when there truly are two independent data branches; for a simple AppRole flow from two synchronous sources, a single `Supplier` returning an object containing both fields is often easier to read and control.

### Warning About `onNext`

`onNext(consumer)` runs a callback to observe state as the flow executes. Never use it to print `role_id`, `secret_id`, JWTs, Vault tokens, certificate private keys, or sensitive response bodies. If logging is required, log only step-progression markers and overall latency; avoid relying on side effects in `onNext` to construct credentials.

## 8. Built-in Factories: Avoiding Rewriting Every Flow

Common Spring Vault auth implementations typically implement `AuthenticationStepsFactory` or provide static factory methods creating `AuthenticationSteps`. For example:

```java
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AuthenticationSteps;

// options must be configured with roleId/secretId and the auth mount.
AppRoleAuthenticationOptions options = configuredAppRoleOptions;

AuthenticationSteps steps =
        AppRoleAuthentication.createAuthenticationSteps(options);
```

`configuredAppRoleOptions` is a variable from application configuration, not a built-in API. When using this factory, Spring Vault automatically describes the AppRole-specific steps without rewriting SecretId reading/unwrapping or request formatting according to its options.

A configured `AppRoleAuthentication` instance can also supply steps via `getAuthenticationSteps()`. Mechanisms such as `AwsEc2Authentication`, `AwsIamAuthentication`, `KubernetesAuthentication`, `CubbyholeAuthentication`, and `TokenAuthentication` also belong to the group supporting step descriptions. **Each mechanism still has its own credential sources, endpoints, and security requirements**.

### Criteria for Choosing an Approach

| Need | Choice | Reason |
| --- | --- | --- |
| Using synchronous Spring Vault with a built-in supported auth method | Built-in `ClientAuthentication` | Minimal configuration code, easy to deploy |
| Using reactive mode while wanting library-supported AppRole/Kubernetes/AWS logic | `AuthenticationStepsFactory` + `AuthenticationStepsOperator` | Reuses existing authentication flows |
| Authenticating across multiple sources or normalizing payloads before login | Custom-built `AuthenticationSteps` | Can compose `Supplier`, HTTP, and `map` |
| Already have a fixed token | `TokenAuthentication` or `AuthenticationSteps.just(token)` | Avoids unnecessary login requests |
| Long-running workload needing token renewal or rotation | Combine with an appropriate session manager | Steps do not renew or revoke tokens on their own |

The goal is not to replace every `ClientAuthentication` object with the DSL, but to **reuse the flow description when multiple execution models are needed**.

## 9. Security Boundary: Describing the Chain Does Not Determine Permissions

An AppRole login pipeline may succeed, yet the new token still lacks permission to read `secret/data/payment/runtime`. Vault authorization is based on **policies and roles**, not on the executor type.

Example policy for a workload that only reads a KV v2 secret:

```hcl
path "secret/data/payment/runtime" {
  capabilities = ["read"]
}
```

An administrator can configure the role:

```bash
# Illustrative example, assuming auth/approle is enabled and the policy exists.
vault write auth/approle/role/payment-service \
  token_policies=payment-read \
  token_ttl=30m \
  token_max_ttl=4h
```

After AppRole configuration, the application receives `role_id` and `secret_id` through a controlled distribution mechanism. Never embed these values in source code, URLs, Git, Docker images, or logs.

### Separating Permissions and Credentials

1. **Login credentials** (`role_id`/`secret_id`, JWT, IAM signature, PKCS#7...): only used during authentication preparation and the login request.
2. **Vault token**: only used for authorized requests; managed according to TTL by the session manager.
3. **Vault policy**: enforces permissions on paths like `secret/data/...`, `transit/encrypt/...`, `pki/issue/...`, or specific endpoints.
4. **Secret lease**: lifecycle of dynamic secrets, not a step inside `AuthenticationSteps`.

Never use `onNext(...)`, exception messages, or body-level HTTP loggers to record authentication state. Be careful with retries: a **use-limit = 1** SecretId, an expired JWT, or a consumed wrapping token may be invalid on a subsequent attempt.

## 10. Definition vs. Execution: Common Timing Misconceptions

| Event | Credentials Read? | HTTP Login Sent? |
| --- | --- | --- |
| `AuthenticationSteps.fromSupplier(supplier)` | Supplier not called yet | No |
| `.map(...)` while building the pipeline | Function not applied yet | No |
| `.login("auth/{mount}/login", "approle")` during chaining | No | No |
| `new AuthenticationStepsExecutor(...)` | No, only constructs executor | No |
| `executor.login()` | Yes, if the flow needs the supplier | Yes, if the flow ends with a login endpoint |
| `operator.getVaultToken()` returning `Mono` | Usually source has not run yet | Not until subscription |
| Subscribing to `Mono<VaultToken>` | Yes, per the flow | Yes, if the flow requires a login request |

**Important exceptions to understand:** `AuthenticationSteps.just(token)` holds an already existing token and makes no HTTP login call. And the `fromValue(value)` source may already be evaluated before entering the pipeline: **computation occurring outside the pipeline** is not automatically deferred. If you want to fetch fresh credentials on every login attempt, prefer `fromSupplier(...)` instead of calling `fromValue(alreadyReadCredential)` and reusing it forever.

An incorrect pattern:

```java
// SecretId is read ONLY ONCE at the time steps are built.
String staleSecretId = secretIdProvider.get();
AuthenticationSteps steps = AuthenticationSteps
        .fromValue(Map.of("role_id", roleIdProvider.get(),
                          "secret_id", staleSecretId))
        .login("auth/{mount}/login", "approle");
```

When re-login is needed hours later, this `secret_id` may have been rotated, reached its TTL, or exhausted its use count. Replace it with `fromSupplier(...)` to re-read the credential source **each time the pipeline is interpreted**; the provider must actively manage rotation.

## 11. Token Lifecycle and Session Manager

The output of authentication is a `VaultToken` or `LoginToken`. `LoginToken` can provide TTL and renewability metadata from the Vault response. Spring Vault manages these via a session manager, such as `LifecycleAwareSessionManager` in synchronous configurations.

```mermaid
sequenceDiagram
    autonumber
    participant App as Java Application
    participant SM as SessionManager
    participant Exec as Steps Executor
    participant Vault as Vault
    App->>SM: Need token to read KV
    SM->>Exec: Initial login
    Exec->>Vault: POST auth/approle/login
    Vault-->>Exec: LoginToken T1, TTL, renewable
    Exec-->>SM: T1
    SM-->>App: T1
    App->>Vault: Read KV using T1
    Note over SM,Vault: Near expiration and still renewable
    SM->>Vault: Renew T1 (if configured)
    Vault-->>SM: TTL extended
    Note over SM,Vault: T1 expired or no longer renewable
    SM->>Exec: Perform re-login
    Exec->>Vault: POST new auth/approle/login
    Vault-->>Exec: LoginToken T2
    Exec-->>SM: T2
```

**Steps only acquire a token; they do not monitor TTL.** You must wire the executor/operator into Spring Vault's session management; token lifecycle and renewal scheduling are determined by the session manager, role/token policy, and application configuration.

When a flow starts from an existing token (token authentication), `VaultToken` may not yet contain TTL/renewability. Spring Vault provides a token lookup mechanism to retrieve metadata when needed. For login tokens returned by Vault, `LoginToken` typically carries this information.

If re-login uses limited-use credentials, you must design a mechanism to re-issue `secret_id`/JWT/wrapping tokens. The pipeline can re-run, but it **cannot make an already expired credential valid again**.

## 12. Handling Errors at the Right Layer

| Error | Step Where It Occurs | How to Handle |
| --- | --- | --- |
| Unable to read credential file/env | `Supplier` / source | Check source, access permissions, injection config; do not log values |
| Metadata HTTP returns 401/403/timeout | `fromHttpRequest` / `request` | Check identity, endpoint, timeout, TLS, and metadata system policy |
| Wrong payload keys (`role_id`/`secret_id`) | `map` / body preparation | Check mapping and auth method schema |
| Vault login 400 | `login(...)` | Check JSON, mount path, credential state, and sanitized Vault error message |
| Vault login 403 | `login(...)` | Check token/role/auth mount, expired SecretId, constraints, or Vault policy |
| TLS handshake failure | HTTP client | Configure CA/truststore, endpoint certificates, mTLS, and hostname |
| Login succeeds but KV returns 403 | **After** authentication | Check ACL on `secret/data/...`, independent of steps |
| Token expires at runtime | Session management | Monitor renew/re-login and fresh credential supply |
| Reactive flow does not execute | Missing subscription | Integrate `Mono` with reactive session manager; do not leave the publisher unsubscribed |
| Unexpectedly frequent logins | Session / retry | Check lifecycle, retry policy, and whether a new executor is created per request |

**Do not blindly retry every error.** For transient network failures, bounded retries with delay and backoff may be used if the request is safe to repeat. For single-use SecretIds, short-lived JWTs, response wrapping, or rotated AppRole secrets, you must **obtain fresh credentials and inspect state**; repeating the exact same request can cause additional errors or even consume a valid credential.

HTTP clients within the same pipeline may call **two different systems**: a metadata provider and Vault. Distinguish errors from each system in logs, metrics, and traces; do not forward credentials from one system to the other outside the designed auth payload.

## 13. Testing: Verifying Flow Definition and Execution

To avoid tests that merely mirror the implementation, define observable behaviors to verify:

| Scenario | Setup | Expected Outcome |
| --- | --- | --- |
| Only building `AuthenticationSteps` | Use a `Supplier` counting invocations | No credential read, no HTTP call made |
| First execution | Valid AppRole, Vault test role | Supplier runs and token is issued |
| Re-execution | Change SecretId at source then call login a second time | Flow picks up the new credential when using `fromSupplier` |
| Payload mapping | Stub endpoint receiving JSON | Request contains exact `role_id`/`secret_id`, no extra fields |
| Auth mount URL | Mount AppRole at a non-default path | Request uses the configured mount |
| Pre-existing token | `AuthenticationSteps.just(token)` | Executor returns token without calling auth endpoint |
| Synchronous executor | AppRole flow, `AuthenticationStepsExecutor` | Token obtained via `login()` |
| Reactive operator | Same flow, `AuthenticationStepsOperator` | No HTTP before subscription; token received after subscription |
| Metadata HTTP error | Metadata endpoint returns an error | Does not send login request with invalid input data |
| Invalid SecretId | Vault rejects login | Error is propagated; no fake session created |
| Short token TTL | Vault issues short-lived renewable token | Session renews properly and re-logins when needed |
| Token lacks KV permission | Login succeeds, policy lacks read | KV API is denied without changing login outcome |
| No credential leakage | Enable logging sufficient to verify | No SecretId/Vault token appears in logs or traces |

For pure DSL code, mock/stub suppliers and HTTP clients can observe **step ordering and lazy evaluation**. Then add integration tests against an **isolated test Vault instance** to verify the real AppRole contract, TTL, errors, and ACLs. There is no need to hit production AWS/PKI just to verify the DSL.

### Pseudocode Example for Testing Lazy Evaluation

```text
counter = 0
steps = fromSupplier(() => {
    counter += 1
    return appRolePayload()
}).login("auth/{mount}/login", "approle")

assert counter == 0              // Only described, not executed yet
executor = createExecutor(steps)
assert counter == 0              // Only created executor
executor.login()                 // Runs flow against Vault test endpoint
assert counter == 1              // Source read once
```

This is **pseudocode illustrating the testing idea**, not complete Java/JUnit syntax. Real tests should target a Vault test endpoint and never use valid production credentials.

## 14. Common Misconceptions

**Misconception 1 — "Creating steps means I am already logged in."** False: `AuthenticationSteps` is a description; an executor and proper execution trigger are required.

**Misconception 2 — "The reactive executor just calls blocking login inside a Mono."** False: `AuthenticationStepsOperator` has its own model backed by `ReactiveVaultClient`/`WebClient`, deferring execution until subscription; you should not wrap a blocking `executor.login()` directly onto the event loop.

**Misconception 3 — "`map` always turns the payload into a token."** False: `map` only transforms the type of the current state. A terminal `login(...)` or equivalent terminal step determines the token output.

**Misconception 4 — "Every auth method requires writing HTTP login manually."** False: Spring Vault already provides factories/implementations for AppRole, Kubernetes, AWS, Token, and other mechanisms; using the right factory reduces errors.

**Misconception 5 — "Sharing the same steps guarantees the same token TTL and ACLs."** False: TTL and ACLs are determined by Vault roles/policies, token type, and runtime state. Steps do not replace operational policies.

**Misconception 6 — "The Supplier is always called only once."** False: the supplier is called whenever the flow is interpreted; the application may re-run the flow on subsequent logins. If the credential source is single-use, the design must provide a way to supply fresh credentials.

## 15. Choosing an API by Problem

| Question | Approach |
| --- | --- |
| I only need to read secrets with `VaultTemplate` using built-in synchronous auth? | Use the appropriate `ClientAuthentication` implementation, with a session manager managing the token |
| I need to describe an auth flow and run it on both sync and reactive? | Use `AuthenticationSteps` with `AuthenticationStepsExecutor` or `AuthenticationStepsOperator` |
| I need extra steps to fetch tokens/JWT/metadata before login? | Use `fromSupplier` or `fromHttpRequest` and `map` to build the payload |
| I want to use AppRole without writing the login JSON manually? | Use `AppRoleAuthentication.createAuthenticationSteps(options)` |
| I already have an externally issued Vault token? | `AuthenticationSteps.just(token)` or `TokenAuthentication` |
| I want automatic token renewal, TTL monitoring, and re-login management? | Integrate the appropriate `SessionManager`/`ReactiveSessionManager`; do not handle this in the DSL |

**Architectural connection principle:** `AuthenticationSteps` answers **"what steps are needed to obtain a Vault token?"**; the executor/operator answers **"how do those steps run?"**; the session manager answers **"when is the token reused, renewed, or re-issued?"**. Separating these three responsibilities makes Java applications using Spring Vault easier to test, easier to swap HTTP clients, and less prone to inconsistent credential handling.

## 16. Self-Assessment Questions

1. Why is `AuthenticationSteps.fromSupplier(...)` more suitable than `fromValue(...)` when SecretId can be rotated?
2. How do `AuthenticationStepsExecutor` and `AuthenticationStepsOperator` differ in contract and execution timing?
3. When `.map(...)` returns a `Map<String, String>`, has the HTTP login already occurred?
4. In the AppRole model, which part of the pipeline do `role_id` and `secret_id` belong to? Which part does the returned token belong to?
5. Why can `VaultTemplate` still receive HTTP 403 when reading a KV v2 secret after a successful login?
6. If an application uses a single-use wrapping token to provision credentials, why might blindly retrying the pipeline after a restart fail?
7. What must remain unchanged to reuse one `AuthenticationSteps` definition for both synchronous and reactive execution? What must change?

## References

- [Spring Vault Reference — Authentication Methods and Authentication Steps](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault Javadoc — AuthenticationSteps](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.html)
- [Spring Vault Javadoc — AuthenticationSteps.Node](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.Node.html)
- [Spring Vault Javadoc — AuthenticationStepsFactory](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsFactory.html)
- [Spring Vault Javadoc — AuthenticationStepsExecutor](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsExecutor.html)
- [Spring Vault Javadoc — AuthenticationStepsOperator](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsOperator.html)
- [Spring Vault Javadoc — AuthenticationSteps.HttpRequestBuilder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.HttpRequestBuilder.html)
- [Spring Vault Javadoc — AppRoleAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthentication.html)
