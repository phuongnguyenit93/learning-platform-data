# AuthenticationStepsFactory in Supported Methods

## 1. The Problem: One Way to Log Into Vault, Multiple Execution Models

In **SPRING_VAULT**, a Java application must obtain a Vault token before `VaultTemplate` can read KV secrets, encrypt via Transit, invoke PKI, or use leased dynamic secrets. Workload identity may come from a Kubernetes Service Account, AppRole, AWS IAM, Azure Managed Identity, or other methods. Each method must prepare a specific piece of evidence before calling the HashiCorp Vault login HTTP API.

For synchronous programs, a `ClientAuthentication` can perform the entire workflow and return a `VaultToken`. For WebFlux programs, we need to express those tasks as steps executable by a reactive HTTP client. **`AuthenticationStepsFactory` is the contract bridging the two approaches**: it provides an `AuthenticationSteps` description for a supported authentication mechanism.

After this lesson, learners will be able to:

- Explain the difference between `ClientAuthentication.login()`, `AuthenticationStepsFactory.getAuthenticationSteps()`, and the executor running the steps.
- Identify which Spring Vault methods **do** implement `AuthenticationStepsFactory`, rather than assuming support merely because a Vault server supports an auth mount.
- Create an AppRole flow using built-in APIs and run it in either a synchronous or reactive application.
- Know when to use `AuthenticationStepsExecutor`, `AuthenticationStepsOperator`, and a session manager to manage tokens.
- Analyze the limitations of cloud identity providers, TLS, credential rotation, and re-login failures.

> **Version Scope:** The class list is verified against the **Spring Vault 4.1.0** Javadoc. APIs, constructors, implementation lists, and auto-configuration support may vary across Spring Vault / Spring Cloud Vault versions; always verify against your project's actual dependencies before applying.

## 2. Three Contracts: Authentication, Step Description, and Execution

| Component | Role | Key Result / Return Type |
| --- | --- | --- |
| `ClientAuthentication` | Strategy to obtain a token **synchronously**. | `VaultToken login()`; may return a `LoginToken` with TTL and renewability. |
| `AuthenticationStepsFactory` | Supplies the definition of steps required to log in. | `AuthenticationSteps getAuthenticationSteps()`. |
| `AuthenticationSteps` | Describes data sources, transformation steps, HTTP requests, and the final login step. | A **flow description** object; creating it does not automatically log in. |
| `AuthenticationStepsExecutor` | Executes `AuthenticationSteps` synchronously. | Implements `ClientAuthentication`; call `login()` to receive a `VaultToken`. |
| `AuthenticationStepsOperator` | Executes `AuthenticationSteps` reactively. | Implements `VaultTokenSupplier`; `getVaultToken()` returns `Mono<VaultToken>`. |
| `SessionManager` / `ReactiveSessionManager` | Holds the token and coordinates renew and re-login per configuration. | Token reused across multiple `VaultTemplate` / `ReactiveVaultTemplate` requests. |

The `AuthenticationStepsFactory` interface has a concise contract:

```java
package org.springframework.vault.authentication;

@FunctionalInterface
public interface AuthenticationStepsFactory {
    AuthenticationSteps getAuthenticationSteps();
}
```

The snippet above illustrates the **interface signature**, not an instruction to re-create this interface in your project. An implementation often implements both `ClientAuthentication` and `AuthenticationStepsFactory`; thus, the same authentication method can be used in an imperative configuration or serve as the step source for reactive authentication.

```mermaid
flowchart TD
    A[AppRole / Kubernetes / AWS / Azure / GCP Configuration] --> B[AuthenticationStepsFactory]
    B --> C[AuthenticationSteps: flow description]
    C --> D{Choose execution model}
    D --> E[AuthenticationStepsExecutor]
    D --> F[AuthenticationStepsOperator]
    E --> G[Synchronous VaultToken]
    F --> H[Mono VaultToken]
    G --> I[SessionManager]
    H --> J[ReactiveSessionManager]
    I --> K[VaultTemplate / VaultOperations]
    J --> L[ReactiveVaultTemplate / ReactiveVaultOperations]
```

**Invocation timing matters:** `getAuthenticationSteps()` produces a flow definition; `AuthenticationStepsExecutor.login()` runs the synchronous flow, while `AuthenticationStepsOperator.getVaultToken()` describes a reactive flow executed upon subscription. Having a `Mono` created does not mean Vault has received a request. The session manager is responsible for avoiding re-logging in on **every** business request.

## 3. Implementations Providing `AuthenticationStepsFactory`

According to the **All Known Implementing Classes** list for `AuthenticationStepsFactory` in Spring Vault 4.1.0, there are **13 classes**:

| Method / Group | Spring Vault Class | Evidence or Token Source | Typical Vault Endpoint |
| --- | --- | --- | --- |
| Existing token | `TokenAuthentication` | Pre-issued Vault token; can perform self-lookup if configured. | Not necessarily a login; may call `auth/token/lookup-self`. |
| AppRole | `AppRoleAuthentication` | `role_id`, `secret_id` (if required by role), including supported pull/unwrap modes. | `POST /v1/auth/approle/login`. |
| Kubernetes | `KubernetesAuthentication` | Kubernetes Service Account JWT and Vault role. | `POST /v1/auth/kubernetes/login`. |
| JWT | `JwtAuthentication` | JWT and bound role in Vault. | `POST /v1/auth/jwt/login`. |
| AWS EC2 | `AwsEc2Authentication` | PKCS#7 instance identity, nonce, and EC2 instance metadata. | `POST /v1/auth/aws/login`. |
| AWS IAM | `AwsIamAuthentication` | AWS STS `GetCallerIdentity` request signed with AWS SigV4. | `POST /v1/auth/aws/login`. |
| Azure MSI | `AzureMsiAuthentication` | Azure Managed Identity token and environment metadata. | `POST /v1/auth/azure/login`. |
| GCP GCE | `GcpComputeAuthentication` | Identity JWT fetched from the GCE metadata service. | `POST /v1/auth/gcp/login`. |
| TLS certificate | `ClientCertificateAuthentication` | Client certificate and private key in the TLS session. | `POST /v1/auth/cert/login`. |
| Cubbyhole / response wrapping | `CubbyholeAuthentication` | Initial token to read/unwrap the actual token. | `sys/wrapping/unwrap`, `cubbyhole/...`, or lookup depending on config. |
| GitHub | `GitHubAuthentication` | GitHub token verified by Vault against an auth role. | `POST /v1/auth/github/login`. |
| Username/password | `UsernamePasswordAuthentication` | Username and password for the `userpass` auth method. | `POST /v1/auth/userpass/login/{username}`. |
| PCF | `PcfAuthentication` | PCF instance certificate and signature; may require BouncyCastle. | `POST /v1/auth/pcf/login` (if default mount). |

The `auth/<mount>` paths in the table are **default examples**. Vault allows mounting auth methods at custom paths, such as `auth/team-k8s/`. In that case, both the Spring Vault configuration and Vault ACLs/roles must reference the actual mount. Do not assume from the name `KubernetesAuthentication` that every environment uses `auth/kubernetes/login`.

Notably, **`GcpIamCredentialsAuthentication` implements `ClientAuthentication` but is not in the `AuthenticationStepsFactory` list** in Spring Vault 4.1.0. The GCP IAM mechanism needs to call the Google IAM Credentials API to sign a JWT and uses synchronous APIs in the current implementation. The Vault server can still support GCP IAM login; the limitation here lies in the Java client's reactive integration path via `AuthenticationSteps`.

Do not conclude that a mechanism **does not support Vault authentication** simply because it lacks a factory. Distinguish four separate questions: whether the Vault auth method works; whether Spring Vault has a `ClientAuthentication` class; whether that class implements `AuthenticationStepsFactory`; and whether Spring Cloud Vault auto-configuration supports that setup.

## 4. What Steps Does an `AuthenticationSteps` Describe?

An authentication flow can start from a value, a `Supplier`, or an HTTP request; then transform the data and execute the login step. The logical example for AppRole is:

```mermaid
sequenceDiagram
    participant App as Java Application
    participant Steps as AuthenticationSteps
    participant Exec as Steps Executor / Operator
    participant Vault as Vault HTTP API

    App->>Steps: Build definition from RoleID and SecretID
    App->>Exec: Pass AuthenticationSteps
    Exec->>Exec: Read credentials from configured source
    Exec->>Exec: Build JSON {role_id, secret_id}
    Exec->>Vault: POST /v1/auth/approle/login
    alt Valid credentials
        Vault-->>Exec: auth.client_token + lease_duration + renewable
        Exec-->>App: VaultToken / LoginToken
    else Invalid, expired, or unauthorized credentials
        Vault-->>Exec: HTTP 4xx + errors
        Exec-->>App: VaultLoginException / Mono.error
    end
```

In Spring Vault examples, a flow can be declared with DSL operations such as:

```java
AuthenticationSteps steps = AuthenticationSteps
    .fromSupplier(() -> Map.of(
        "role_id", roleId,
        "secret_id", secretId))
    .login("auth/{mount}/login", "approle");
```

This is a **minimal example to understand the DSL**; `roleId` and `secretId` are variables supplied from an external secure source and must not be hard-coded. This snippet only covers **push** AppRole where RoleID/SecretID are already available. Real flows may need to read credentials from a file, fetch a response-wrapping token, unwrap it, or query a metadata service and sign a payload before logging in. When using a standard auth method, prefer Spring Vault's `createAuthenticationSteps(...)` or `getAuthenticationSteps()` to reuse built-in specialized handling.

Meaning of the DSL building blocks:

| Concept | Responsibility |
| --- | --- |
| `AuthenticationSteps.just(VaultToken.of(...))` | A flow that simply returns an existing token without calling a login endpoint. |
| `fromSupplier(...)` | Fetches input state at execution time, e.g., a credential `Map`. |
| `fromHttpRequest(...)` | Declares a request to an external information source such as an instance metadata service. |
| `map(...)` | Transforms state, e.g., processing an identity document or building login JSON. |
| `login(...)`/`loginAt(...)` | Final step calling a Vault auth path to obtain a token. |

**Do not mistake the DSL for the executor:** calling `.login(...)` while constructing the definition does not itself perform an HTTP request. The executor/operator processes the steps; specifically, the operator reacts to subscription. Users should not cache `AuthenticationSteps` and assume its internal data automatically refreshes every time: that depends on how each `Supplier`/HTTP step and credential source is declared.

## 5. Java Example: AppRole Builds `AuthenticationSteps` Once, Then Executes

Suppose the `payments-api` application uses AppRole at auth mount `approle`, with `VAULT_ROLE_ID` and `VAULT_SECRET_ID` provided by the deployment platform. Illustrative configuration with Spring Vault 4.x:

```java
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsFactory;

String roleId = System.getenv("VAULT_ROLE_ID");
String secretId = System.getenv("VAULT_SECRET_ID");

if (roleId == null || roleId.isBlank()
        || secretId == null || secretId.isBlank()) {
    throw new IllegalStateException("AppRole credentials have not been provided");
}

AppRoleAuthenticationOptions options = AppRoleAuthenticationOptions.builder()
        .roleId(RoleId.provided(roleId))
        .secretId(SecretId.provided(secretId))
        .build();

AuthenticationStepsFactory factory =
        () -> AppRoleAuthentication.createAuthenticationSteps(options);

AuthenticationSteps steps = factory.getAuthenticationSteps();
```

`AuthenticationSteps` in the snippet above is **only the definition**. If integrating into an imperative setup with `VaultClient` and `RestClient` already initialized for the Vault URL, the synchronous executor uses:

```java
import org.springframework.vault.authentication.AuthenticationStepsExecutor;
import org.springframework.vault.support.VaultToken;

// vaultClient, restClient: HTTP client beans configured with TLS/endpoint.
AuthenticationStepsExecutor executor =
        new AuthenticationStepsExecutor(steps, vaultClient, restClient);

VaultToken token = executor.login();
// Hand the token to the appropriate session mechanism; do not log the token.
```

For **reactive** execution with `ReactiveVaultClient` and `WebClient` configured for the Vault endpoint, the equivalent looks like:

```java
import org.springframework.vault.authentication.AuthenticationStepsOperator;
import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.support.VaultToken;
import reactor.core.publisher.Mono;

VaultTokenSupplier tokenSupplier = new AuthenticationStepsOperator(
        steps, reactiveVaultClient, webClient);

Mono<VaultToken> tokenWhenSubscribed = tokenSupplier.getVaultToken();
// Spring Vault's reactive session manager will consume this token supplier.
```

`reactiveVaultClient`, `webClient`, `vaultClient`, and `restClient` in the snippets above are **objects supplied by your connection configuration**, not variables magically generated in every application. In Spring Vault 4.1, the three-argument constructor of `AuthenticationStepsExecutor`/`AuthenticationStepsOperator` uses `VaultClient`/`ReactiveVaultClient` respectively; older versions have different constructors. In a Spring Cloud Vault application with full auto-configuration, you usually do not need to manually instantiate all of these beans.

A common mistake is calling `executor.login()` on every business request. Tokens must be reused and lifecycle-managed by `SessionManager`; logging in continuously with AppRole can exhaust SecretID use limits or create far more tokens than needed.

## 6. Mapping `AuthenticationStepsFactory` Implementations to the Vault HTTP API

`AuthenticationStepsFactory` does not change Vault's identity verification mechanism. It only describes how Spring Vault gathers evidence and calls the **right API path**. The table below highlights two common workload examples and their payload differences:

| Operation | AppRole | Kubernetes |
| --- | --- | --- |
| Credential source | RoleID/SecretID provisioned by deployment system. | Service Account JWT mounted into the workload. |
| Login HTTP call | `POST /v1/auth/approle/login` | `POST /v1/auth/kubernetes/login` |
| Minimal body | `{"role_id":"...","secret_id":"..."}` | `{"role":"payments","jwt":"..."}` |
| Spring implementation | `AppRoleAuthentication` | `KubernetesAuthentication` |
| Re-login | Requires SecretID with remaining TTL and uses. | Requires currently valid/refreshed JWT and matching role binding. |

A successful login response may look like:

```json
{
  "auth": {
    "client_token": "<redacted>",
    "accessor": "<redacted>",
    "lease_duration": 1800,
    "renewable": true,
    "policies": ["default", "payments-readonly"]
  }
}
```

`AuthenticationStepsExecutor` or `AuthenticationStepsOperator` parses this result into a token for Spring Vault. `auth.lease_duration`/`auth.renewable` reflect the **Vault client token**, not the lease duration of a dynamic database secret or the TTL of a SecretID. When subsequently reading KV v2 with `VaultTemplate`, another request uses `X-Vault-Token` to call `GET /v1/secret/data/payments/db`; access still depends on policies on that KV endpoint.

For AWS IAM, steps must prepare a signed STS `GetCallerIdentity` request; for AWS EC2, instance identity metadata is needed; for Azure MSI or GCP GCE, an identity token must be fetched from the metadata service. Having a factory expresses these steps in a consistent flow, but it does not replace Vault role bindings or cloud identity permission controls.

## 7. How Far Reactive Support Goes and Key Boundaries

A class implementing `AuthenticationStepsFactory` lets `AuthenticationStepsOperator` run the flow in Reactor, but **does not prove every credential provider is non-blocking**. The operator uses `ReactiveVaultClient` for Vault HTTP and `WebClient` for external HTTP; standard `Supplier` steps can be offloaded to a scheduler. Even so, calling SDKs, signing data, reading credentials from custom providers, and refreshing cloud tokens must still be measured, tested, and bounded by timeouts.

Important boundaries:

- **GCP IAM:** `GcpIamCredentialsAuthentication` has no factory in Spring Vault 4.1.0; you cannot simply switch `VaultTemplate` to `ReactiveVaultTemplate` and expect GCP IAM login to become reactive automatically. You need a synchronous approach isolated off the Netty event loop, another suitable auth method, or a separately designed and tested integration.
- **TLS certificate auth:** steps can describe the login, but the HTTP client must actually present the client certificate and private key. Simply adding a JSON field cannot substitute for mTLS configuration.
- **AppRole:** push/pull/wrapped credentials produce different flows; support in the core library vs. Spring Cloud Vault auto-configuration may vary by version. Wrapped tokens have their own TTL/unwrap limit, and SecretIDs have their own TTL/login count.
- **TokenAuthentication:** the factory can build a flow from a static token. This does not mean the system has a way to **re-log in** if that token expires; there must be a fresh token source or appropriate renewal mechanism.
- **Kubernetes/JWT:** the JWT source, audience, issuer, role, and workload refresh behavior determine re-login success; the factory does not renew tokens issued by Kubernetes or the identity provider.
- **AWS/Azure/GCP compute:** the metadata service may be unreachable locally/in CI, inside containers, or due to proxies/NAT; separate identity-retrieval errors from Vault ACL errors and HTTP errors.

For comparison:

| Scenario | Has `AuthenticationStepsFactory`? | What Can Be Concluded? |
| --- | --- | --- |
| `AwsIamAuthentication` in WebFlux | Yes | A reactive execution path exists; still need to verify AWS SDK/provider behavior. |
| `GcpComputeAuthentication` running on a GCE VM | Yes | Reactive flow exists with GCE identity JWT; still requires reachable metadata and valid Vault role. |
| `GcpIamCredentialsAuthentication` | No | Does not directly support the default `AuthenticationSteps` mechanism; synchronous auth remains a separate option. |
| `TokenAuthentication` | Yes | Flow exists to return a pre-supplied token; does not prove the token can be renewed/re-logged in. |
| `ClientCertificateAuthentication` | Yes | Flow can be described; TLS keystore and certificates must actually be configured. |

## 8. Integration with Token Lifecycle, Policies, and Monitoring

After the steps execute successfully, the token must be managed over the session lifecycle. `LifecycleAwareSessionManager` or `ReactiveLifecycleAwareSessionManager` can store the token, renew it when appropriate, and request a fresh login when the token nears its limit; exact behavior depends on configuration and token type. **`AuthenticationStepsFactory` is not a token cache, a renewal scheduler, or a secret-lease manager.**

```mermaid
sequenceDiagram
    participant Service as Java Service
    participant Session as ReactiveSessionManager
    participant Operator as AuthenticationStepsOperator
    participant Vault as Vault

    Service->>Session: Need token to access KV
    alt Valid token available
        Session-->>Service: Return held token
    else New token needed
        Session->>Operator: getVaultToken()
        Operator->>Vault: Login via AuthenticationSteps
        Vault-->>Operator: client_token + TTL
        Operator-->>Session: VaultToken
        Session-->>Service: Valid token
    end
    Service->>Vault: GET secret with X-Vault-Token
    Vault-->>Service: Data / ACL error
```

In operations, distinguish these failure states:

| Where the Error Occurs | Example | Investigation Direction |
| --- | --- | --- |
| Preparing credentials for steps | Missing JWT file, unreachable cloud metadata, expired SecretID. | Inspect credential source and workload environment. |
| Auth login endpoint | `403`, mismatched role binding, wrong JWT audience. | Verify auth mount, payload, Vault role, and audit logs. |
| After login, calling secrets engine | Valid token but `403` at `secret/data/...`, `transit/encrypt/...`. | Inspect Vault policy/capabilities on the exact API path. |
| Renew/re-login after long runtime | Token hits max TTL, SecretID out of uses, JWT rotated. | Inspect session lifecycle and ability to obtain fresh identity. |
| Transient failure | Timeout or Vault `5xx`, slow cloud identity endpoint. | Bounded retry/backoff; measure latency and availability. |

Useful metrics include login count, failed login count by **auth method**, identity preparation duration, HTTP latency to Vault, renew/re-login failure count, and secrets-engine request failure rate by type. Never log `VaultToken`, RoleID/SecretID, JWTs, GitHub tokens, AWS signatures, or private keys. For correlation, use request IDs and controlled metadata—never use credential values as metric labels.

## 9. Practical Testing for Each Factory Group

A proper test must prove the **definition → executor/operator → Vault token → secrets engine** flow works; merely testing that an object implements an interface is insufficient. Use an isolated Vault instance for testing, mock metadata services when necessary, and use least-privilege roles/policies.

| Case | Test | Expectation |
| --- | --- | --- |
| AppRole push | `getAuthenticationSteps()` then log in with valid RoleID/SecretID. | Token received; test KV readable per policy. |
| AppRole SecretID exhausted | Use a single-use SecretID, then force re-login. | Subsequent login fails cleanly; no infinite retry loop. |
| Kubernetes | Valid JWT and Vault role, then swap with expired/wrong-audience JWT. | Distinguishes JWT source errors from Vault role binding errors. |
| Token authentication | Build steps from static token; test self-lookup and token revocation. | Detects expired/revoked token; no false assumption of auto re-login. |
| AWS EC2/IAM | Valid metadata/SDK; then simulate timeout at identity source. | Steps handle external-to-Vault errors with bounded timeout. |
| Azure MSI/GCP GCE | Mock metadata identity and run integration test in cloud environment with real identity. | Flow logs in properly; clear diagnosis between metadata and Vault login errors. |
| GCP IAM | Verify class lacks factory; test synchronous path separately if chosen. | Do not assume a reactive operator works out of the box for this class. |
| TLS certificate | HTTP client with and without a valid client certificate. | Login succeeds only when mTLS and Vault role match. |
| Token renewal | Use short TTL, wait for renew/re-login from session manager. | Maintains access while renewable or when fresh login credentials exist. |
| KV/Transit/PKI ACLs | Login succeeds, but endpoint lacks `read`/`update`. | `403` error attributed to secrets engine, not misblamed on factory. |

In Reactor, `StepVerifier` can verify that `Mono<VaultToken>` emits a value or error; blocking-detection tools and event-loop latency measurements help evaluate non-blocking behavior. Be sure to test the moment **the session must acquire a new token**, because metadata/SDK/SecretID issues often stay hidden while the application still holds a valid initial token.

## 10. Case Study: Migrating AppRole from MVC to WebFlux

The `payments-api` service originally used `AppRoleAuthentication.login()` with `VaultTemplate`. After migrating controllers to WebFlux, the team replaced `VaultTemplate` with `ReactiveVaultTemplate` but still called synchronous `login()` inside `Mono.map(...)`, while also logging in again on every request. When deploying 6 replicas with a SecretID limited to 3 uses, some replicas began failing with AppRole errors.

**Resolution:**

1. Confirm the Spring Vault version supports `AppRoleAuthentication.createAuthenticationSteps(...)`; retrieve credentials properly from the workload's secret distribution.
2. Build `AuthenticationSteps`, pass it to `AuthenticationStepsOperator`, and integrate `ReactiveLifecycleAwareSessionManager` instead of calling `ClientAuthentication.login()` on the event loop.
3. Distribute SecretIDs appropriately for replica count, restarts, token max TTL, and re-login scenarios. Never share a low-use-limit SecretID across multiple replicas without a re-issuance mechanism.
4. Independently test `GET /v1/auth/token/lookup-self`/token renew, fresh login, and policies on `secret/data/payments/db`.
5. Test AppRole errors and latency when the token needs replacement, not only KV reads right after service startup.

**Question 1:** Why does `AppRoleAuthentication` implementing `AuthenticationStepsFactory` not guarantee the WebFlux service runs completely non-blocking? Because custom credential sources, external I/O outside Vault, schedulers, and how application code uses operators/sessions can still introduce blocking; reactivity must be verified end-to-end.

**Question 2:** If an auth class only implements `ClientAuthentication`, can you turn it into an `AuthenticationStepsFactory` via a cast? **No.** An implementation must genuinely provide `getAuthenticationSteps()`, or you must design an appropriate integration; casting fails if the class does not implement the interface.

**Question 3:** Does `getAuthenticationSteps()` automatically generate a new Vault token? **No.** It returns a step description; a token only appears when an executor runs it or an operator is successfully subscribed to.

## 11. Application Principles and References

- **Start from the concrete implementation:** check whether the class implements `AuthenticationStepsFactory` in the Javadoc of your running version.
- **Separate definition and execution:** the factory builds `AuthenticationSteps`; the executor/operator runs them; the session manager holds and refreshes the token.
- **Prefer built-in factories:** AppRole, JWT, Kubernetes, and cloud auth operations are already provided; only write custom DSL when you truly need a custom flow and have audited its security.
- **Evaluate reactivity end-to-end:** a factory does not eliminate the need to inspect SDKs, credential providers, identity sources, and HTTP client TLS.
- **Separate authentication from authorization:** having a token does not mean permission to read KV, call Transit, or issue PKI; Vault ACLs still govern the actual API paths.

Spring documentation to cross-check by version:

- [Spring Vault — Authentication Methods and Authentication Steps](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- [Javadoc `AuthenticationStepsFactory` — Spring Vault 4.1.0](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsFactory.html).
- [Javadoc `AuthenticationSteps` — Spring Vault 4.1.0](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.html).
- [Javadoc `AuthenticationStepsOperator` — Spring Vault 4.1.0](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsOperator.html).
- [Spring Vault — Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html).

When designing SPRING_VAULT for Java, follow the chain **workload identity → factory building steps → executor/operator executing → Vault token → session manager → VaultTemplate/ReactiveVaultTemplate → secrets engine**. Understanding the exact responsibility of each piece ensures proper authentication in both synchronous and reactive models, while making it easier to trace errors, protect credentials, and test token/lease lifecycles.
