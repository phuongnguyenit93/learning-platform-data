# Customizing the Login Chain While Preserving Responsibility Boundaries in Spring Vault

## 1. The Problem: Adding Steps to Login—Who Owns What?

In a Java application using **Spring Vault**, a workload that wants to read KV secrets, invoke Transit encryption, or request certificates via PKI must first authenticate with HashiCorp Vault. Usually, a built-in implementation such as `KubernetesAuthentication`, `AppRoleAuthentication`, or `JwtAuthentication` suffices to obtain a **Vault token**.

However, enterprise workflows sometimes need extra steps before calling Vault: reading a fresh JWT from a platform-mounted file, fetching identity evidence from a trusted metadata endpoint, validating credential format, combining several config fields into a login body, or logging into a **custom auth mount**. Putting all of these actions inside a controller, `VaultTemplate`, or a hand-written interceptor easily blurs responsibilities and produces hard-to-maintain bugs.

Spring Vault provides the **`AuthenticationSteps`** DSL to **describe the token-acquisition step chain**. This flow is then executed by `AuthenticationStepsExecutor` (imperative) or `AuthenticationStepsOperator` (reactive). `SessionManager` manages the **Vault token after login**, while `VaultTemplate` executes secret operations with that token.

This lesson belongs to the **Authentication Steps** chapter of the **SPRING_VAULT** module. The goal is to know how to **customize the order of login steps** within each component's responsibility boundary while keeping authentication policies, token lifecycle, errors, and tests controllable.

After studying this lesson, you will be able to:

1. Separate **fetching credentials**, **transforming the login payload**, **calling the Vault auth endpoint**, **managing the session**, and **calling KV/Transit/PKI**.
2. Use the extension points `AuthenticationSteps.fromSupplier(...)`, `.map(...)`, `.loginAt(...)`, or `.login(...)` in the right context.
3. Choose between `AuthenticationStepsExecutor` and `AuthenticationStepsOperator` for synchronous or reactive models.
4. Keep custom flows from leaking credentials, bypassing Vault role bindings, or creating a login loop on every request.
5. Design tests at each boundary instead of testing everything through a single monolithic end-to-end test.

## 2. Five Mandatory Clear Responsibility Boundaries

| Layer or Component | Primary Responsibility | What Should NOT Be Delegated to It |
| --- | --- | --- |
| **Credential source** | Reads JWT, Kubernetes service account token, AppRole role ID/secret ID, or workload identity data | Granting Vault ACLs, logging Vault tokens, or managing token TTL |
| **`AuthenticationSteps` / `AuthenticationStepsFactory`** | Describes input sources, transformation steps, and the terminal login request | Sending business KV/Transit/PKI requests; caching/revoking Vault tokens with ad-hoc code |
| **`AuthenticationStepsExecutor` / `AuthenticationStepsOperator`** | Interprets and executes the declared flow via the corresponding HTTP clients | Deciding workload policies or generating root credentials outside the flow contract |
| **`SessionManager`** | Supplies Vault tokens to clients; reuses, renews/re-logins per implementation | Minting privileges beyond Vault policy or verifying JWTs in place of Vault |
| **`VaultTemplate` / `VaultOperations`** | Calls KV, Transit, PKI APIs with the issued Vault token | Storing passwords/JWTs, running login logic itself, or refreshing tokens per request |

**The Vault server remains the final authority** on JWT signatures, role/bound claims, TTLs, token policies, and per-API-path ACL permissions. Input validation in Java catches misconfigurations early; it does not substitute for Vault's trusted verification.

### A Standard Flow in a Workload JWT Example

```mermaid
flowchart TD
    A[Workload needs to call Vault] --> B[SessionManager: need token?]
    B -->|Managed token still valid| H[Reuse Vault token]
    B -->|None yet or must re-login| C[AuthenticationSteps]
    C --> D[Supplier reads fresh JWT from trusted source]
    D --> E[map: minimal checks and build role + jwt]
    E --> F[Executor/Operator calls auth/jwt-apps/login]
    F --> G[Vault verifies signature, claims, role]
    G -->|Success| H
    G -->|Denied| X[Authentication error]
    H --> I[VaultTemplate calls KV/Transit/PKI]
    I --> J[Vault ACL checks token + path]
    J --> K[Result or permission denied]
```

Two distinctions stand out in the diagram. `AuthenticationSteps` **only describes** the steps; when `SessionManager` needs a login, the executor runs them. Once a token has been issued, reading a secret **is not equivalent** to re-executing the entire login flow.

## 3. Why Not Just Write a Custom `ClientAuthentication`?

`ClientAuthentication` has a minimal contract: `VaultToken login()`. A hand-written implementation can read credentials, build JSON, send HTTP, and extract a token. That works, yet it tightly couples **describing the workflow** with **running the workflow**.

`AuthenticationSteps` separates the two:

- **Definition:** where input data comes from, what transformations it undergoes, and what the final endpoint is.
- **Execution:** synchronously via `AuthenticationStepsExecutor` or asynchronously/reactively via `AuthenticationStepsOperator`.

When multiple authentication methods require fetching HTTP metadata, loading identity documents, mapping to a payload, and logging in, the DSL lets you use a uniform composition model. Most built-in Spring Vault auth methods also implement `AuthenticationStepsFactory` to describe their flows.

### APIs in the DSL

| API | Meaning | Notes |
| --- | --- | --- |
| `AuthenticationSteps.just(VaultToken.of(...))` | A flow that simply returns an existing token | Does not mint a new Vault token via auth login |
| `AuthenticationSteps.fromValue(value)` | Starts from an existing value | Data is already captured when the definition is created |
| `AuthenticationSteps.fromSupplier(supplier)` | Fetches data from a `Supplier` when the flow runs | Suitable for reading credentials that may rotate |
| `AuthenticationSteps.fromHttpRequest(request)` | Starts with an HTTP request to an input source | Requires a trusted endpoint, TLS, timeouts, and SSRF controls |
| `AuthenticationSteps.fromVaultRequest(request)` | Starts with a request to Vault | Used when an auth workflow needs a Vault call; not for KV business logic |
| `.map(transformer)` | Transforms the input state into the next state | Avoid side effects; never log JWTs/SecretIds |
| `.zipWith(other)` | Combines two sources/steps into a pair of values | Use only when two sources are truly needed; must handle errors from both |
| `.onNext(consumer)` | Callback when state passes through | Never print sensitive payloads or turn callbacks into business I/O |
| `.loginAt(authMount)` | POSTs current state to `auth/<mount>/login` | Available since Spring Vault 4.1; pass mount name, e.g., `jwt-apps` |
| `.login(uriTemplate, vars...)` | POSTs to the specified login endpoint | Useful when specifying custom paths or using older versions |
| `.login(mappingFunction)` | Terminates the flow by transforming state into a `VaultToken` | Does not automatically imply an HTTP login to Vault |

`.loginAt(...)` and `.login(...)` are **terminal operations**: they finish constructing the flow definition. You cannot arbitrarily chain more `.map(...)` calls afterward as you can when holding a `Node<T>`.

### Defining a Flow vs. Executing a Flow

```java
AuthenticationSteps steps = AuthenticationSteps
    .fromSupplier(jwtSource)
    .map(jwt -> Map.of("role", "orders-service", "jwt", jwt))
    .loginAt("jwt-apps");

// Up to here, we only have the flow DEFINITION.
// No HTTP login request has been made by creating steps alone.
```

Only when the executor/operator interprets `steps` do the `Supplier` and transformations execute. This matters for platform-rotated credentials: **do not read the JWT at bean creation time and freeze it forever**, unless your design intentionally uses a fixed credential with an explicit lifecycle.

## 4. Practical Example: Adding a JWT Read Step Before Login

Suppose workload `orders-service` runs on a platform delivering JWTs via a file with restricted read permissions. Vault has the JWT auth method enabled at mount `jwt-apps` with role `orders-service`. The application needs to:

1. Read the *latest available* JWT from the configured source.
2. Verify the input exists/is non-empty and trim outer newline characters.
3. Build the payload `{"role": "...", "jwt": "..."}`.
4. POST to `auth/jwt-apps/login`.
5. Return the Vault token to `SessionManager`; do not implement token caching inside custom steps.

### 4.1. Defining a Reusable `AuthenticationStepsFactory`

Example using Spring Vault **4.1.x**, Java 17+. The snippet below creates **a dedicated class**:

```java
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsFactory;

public final class WorkloadJwtSteps implements AuthenticationStepsFactory {

    private final Supplier<String> jwtSource;
    private final String authMount;
    private final String vaultRole;

    public WorkloadJwtSteps(
            Supplier<String> jwtSource,
            String authMount,
            String vaultRole) {

        this.jwtSource = Objects.requireNonNull(jwtSource, "jwtSource");
        this.authMount = Objects.requireNonNull(authMount, "authMount");
        this.vaultRole = Objects.requireNonNull(vaultRole, "vaultRole");
    }

    @Override
    public AuthenticationSteps getAuthenticationSteps() {
        return AuthenticationSteps
            .fromSupplier(jwtSource)
            .map(jwt -> {
                if (jwt == null || jwt.isBlank()) {
                    throw new IllegalStateException(
                        "Workload identity token is missing");
                }
                // Do not print jwt, do not decode claims into logs.
                return Map.of(
                    "role", vaultRole,
                    "jwt", jwt.trim()
                );
            })
            .loginAt(authMount);
    }
}
```

**Preserved boundaries:** `WorkloadJwtSteps` knows nothing about KV paths, holds no `VaultTemplate`, and does not decide TTLs or policies. It only builds the login payload and specifies the auth method's endpoint. If stricter validation is desired, check for emptiness/format and data bounds without attempting to replace Vault's verification of signatures, audience, issuer, or bound claims.

The `authMount` name must come from trusted configuration, never from an end-user HTTP request field. With `.loginAt("jwt-apps")`, Spring Vault derives `auth/jwt-apps/login`. **Do not pass** `auth/jwt-apps/login` as the mount name.

### 4.2. Wiring Steps into `AbstractVaultConfiguration`

Spring Vault core example:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.AuthenticationStepsFactory;
import org.springframework.vault.authentication.AuthenticationStepsExecutor;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;
import org.springframework.web.client.RestClient;

@Configuration
public class OrdersVaultConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create("https://vault.example.internal:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        AuthenticationStepsFactory factory = new WorkloadJwtSteps(
            this::readWorkloadJwt,
            "jwt-apps",
            "orders-service"
        );

        // In this example there are no external HTTP steps outside Vault.
        // The auxiliary RestClient is passed only to satisfy the executor's contract.
        RestClient auxiliaryHttp = RestClient.create();

        // vaultClient() obtains the Vault configuration from AbstractVaultConfiguration.
        return new AuthenticationStepsExecutor(
            factory.getAuthenticationSteps(),
            vaultClient(),
            auxiliaryHttp
        );
    }

    private String readWorkloadJwt() {
        Path file = Path.of("/var/run/secrets/workload/identity.jwt");
        try {
            return Files.readString(file, StandardCharsets.UTF_8);
        } catch (IOException ex) {
            // Safe message, do not attach JWT contents.
            throw new UncheckedIOException(
                "Cannot read workload identity source", ex);
        }
    }
}
```

In the example above:

- `WorkloadJwtSteps` **declares** the login chain.
- `AuthenticationStepsExecutor` implements `ClientAuthentication`, so it can be returned from `clientAuthentication()`.
- `vaultClient()` handles requests to Vault. The auxiliary `RestClient` is used for HTTP steps outside Vault if any are declared; if external HTTP is actually used, configure TLS, timeouts, proxy, and an endpoint allowlist instead of leaving defaults.
- `AbstractVaultConfiguration` builds `SessionManager` and `VaultTemplate` via Spring Vault's wiring. `LifecycleAwareSessionManager` is used by default to manage token lifecycle.
- The JWT file is read when the flow needs to log in. If the file rotates before the next login, the `Supplier` can read the new JWT; this **does not mean** Java automatically re-logs in simply because the file contents changed.

The Java snippet is a structural example illustrating Spring Vault 4.1.x; adapt dependencies, SSL, endpoints, secret volumes, and JWT sources for real environments. Never place private keys/JWTs in source code, public classpaths, or build artifacts.

### 4.3. Calling KV, Transit, or PKI in the Business Layer

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersSecretReader {

    private final VaultOperations vault;

    public OrdersSecretReader(VaultOperations vault) {
        this.vault = vault;
    }

    public void verifyAccess() {
        // KV v2: mount "secret", key "orders".
        VaultResponse value = vault.read("secret/data/orders");
        if (value == null) {
            throw new IllegalStateException("Orders secret is not present");
        }
        // Do not write secrets or Vault tokens to logs.
    }
}
```

`OrdersSecretReader` does not know which file the JWT came from or how many steps login took. Changing the JWT source or renaming the auth mount **requires no changes to KV reading code**. Conversely, changing KV policies or secret paths **requires no rewrite of AuthenticationSteps**.

Transit and PKI operations follow the same rule: `VaultOperations` or `VaultTemplate` uses the **active Vault token**; Vault enforces permissions via dedicated policy paths for `transit/encrypt/...` and `pki/issue/...`.

## 5. HashiCorp Vault Configuration Must Match the Java Flow

A valid login payload is not enough if Vault lacks the matching auth mount and role. For the JWT example, a test Vault might have:

```bash
# Run only by an operator authorized to configure auth methods.
vault auth enable -path=jwt-apps jwt

# Example using the JWKS of a trusted internal issuer.
vault write auth/jwt-apps/config \
  jwks_url="https://issuer.example.internal/.well-known/jwks.json" \
  bound_issuer="https://issuer.example.internal"

# Minimal KV v2 policy.
vault policy write orders-kv-read orders-kv-read.hcl

# Role accepts only JWTs with matching issuer/audience/subject.
vault write auth/jwt-apps/role/orders-service \
  role_type="jwt" \
  user_claim="sub" \
  bound_subject="orders-service" \
  bound_audiences="vault" \
  token_policies="orders-kv-read" \
  token_ttl="30m"
```

Contents of `orders-kv-read.hcl`:

```hcl
path "secret/data/orders" {
  capabilities = ["read"]
}
```

The `issuer`, `subject`, `audience`, JWKS URL, and token TTL values above are illustrative. The workload must present a JWT signed by a **real issuer** with claims matching the role configuration. Notably, in modern Vault JWT auth, if a JWT contains an `aud` claim, the role's `bound_audiences` must match at least one audience in the token.

**Vault's ultimate responsibility:** verify signatures, issuer/audience, expiration, and role bound claims, and issue a Vault token carrying `token_policies`. Adding `.map(...)` or calling `loginAt(...)` in Java cannot bypass those constraints.

If your organization uses AppRole/Kubernetes instead of JWT, you should generally start with the built-in implementations and `AuthenticationStepsFactory`. Write custom flows only when you genuinely need a different credential source or custom step composition.

## 6. Designing Custom Chains by Data Source Type

### 6.1. Pre-Existing Static Token

```java
AuthenticationSteps steps =
    AuthenticationSteps.just(VaultToken.of("<TOKEN_FROM_SECURE_SOURCE>"));
```

This example shows syntax only; never put real token literals in code. This is a **flow that sends no HTTP login to Vault**. Static tokens require a secure rotation mechanism, explicit TTL/renewability tracking, and revocation handling. When using `LifecycleAwareSessionManager`, lookup/renew behavior depends on token type and configuration. Do not use `just(...)` to simulate a JWT login-based flow.

### 6.2. Credentials Rotated via File/Secret Volume

Read credentials with `fromSupplier(...)` at login execution time:

```java
AuthenticationSteps steps = AuthenticationSteps
    .fromSupplier(workloadCredentialSupplier)
    .map(credential -> Map.of(
        "role", "orders-service",
        "jwt", credential.trim()))
    .loginAt("jwt-apps");
```

The `Supplier` should not spawn its own threads, run infinite retry loops, or place credentials into static caches. It must fail clearly when the file is missing, unreadable, mid-rotation, or invalid. For reactive code, evaluate the supplier type and any blocking I/O implications before running on an event loop.

### 6.3. Credentials from an HTTP Metadata Endpoint

The DSL supports `AuthenticationSteps.HttpRequestBuilder`:

```java
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationSteps.HttpRequestBuilder;

AuthenticationSteps steps = AuthenticationSteps
    .fromHttpRequest(
        HttpRequestBuilder
            .get("https://identity.example.internal/workload/assertion")
            .as(String.class))
    .map(assertion -> Map.of(
        "role", "orders-service",
        "jwt", assertion))
    .loginAt("jwt-apps");
```

This is a structural example. A real metadata endpoint may require authentication headers, specific JSON payloads, or cloud-environment proofs; simply having a URL does **not** yield valid credentials. Use HTTPS for endpoints outside dedicated VM link-local addresses, configure CAs/timeouts, restrict redirects and hostnames, and never accept URLs from arbitrary user input.

Distinguish clearly:

- HTTP to the **credential source** is handled by the executor/operator using the auxiliary client.
- HTTP to the **Vault auth backend** is performed by `loginAt(...)`/`login(...)` and the Vault client.
- HTTP to **KV/Transit/PKI** after authentication is performed by `VaultTemplate`/`VaultOperations`.

Never call `VaultTemplate.read("secret/...")` inside `.map(...)` for "extra validation." Doing so creates a circular dependency: reading secrets requires a token, while the custom flow is still trying to obtain that token.

### 6.4. Combining Multiple Sources

`.zipWith(...)` is useful if an auth scheme genuinely requires two separate sources, such as metadata evidence and a nonce from a trusted source. However, it increases failure points and credential exposure risk. Use `.map(...)` to assemble the final payload; do not assume ordering or parallelism across sources is always identical between the imperative executor and reactive operator.

Conceptual diagram:

```text
Source A: workload info
                       ─┐
                        ├─ zipWith → map → payload → Vault login
Source B: identity proof┘
```

If two sources must be cryptographically bound together, Java string concatenation is **not enough**; both the identity provider protocol and the Vault auth method must support and verify the proper proof.

## 7. Choosing Imperative Executor or Reactive Operator

| Aspect | `AuthenticationStepsExecutor` | `AuthenticationStepsOperator` |
| --- | --- | --- |
| Execution model | Synchronous, fits imperative code | Reactive, returns `Mono<VaultToken>` |
| Integration contract | Implements `ClientAuthentication` | Implements `VaultTokenSupplier` |
| HTTP to Vault | `VaultClient` (4.1 API) | `ReactiveVaultClient` (4.1 API) |
| External HTTP | `RestClient` | `WebClient` |
| Step trigger | When `login()` is called | When the publisher is subscribed to |
| Session management | Paired with `SessionManager` | Paired with reactive token supplier/cache/lifecycle mechanisms |
| Intended use | Java/Spring MVC apps, synchronous tasks | WebFlux/reactive pipelines |

### 7.1. Imperative

```java
AuthenticationSteps steps = new WorkloadJwtSteps(
    jwtSource, "jwt-apps", "orders-service")
    .getAuthenticationSteps();

AuthenticationStepsExecutor executor =
    new AuthenticationStepsExecutor(steps, vaultClient, restClient);

// Demo: calling login() explicitly fetches a Vault token.
// Real applications typically hand the executor to SessionManager.
VaultToken token = executor.login();
```

`jwtSource`, `vaultClient`, and `restClient` are configured dependencies; the snippet illustrates API wiring, not a standalone main class. When integrating `SessionManager`, **do not manually call `executor.login()` for every business request**.

### 7.2. Reactive

```java
AuthenticationSteps steps = new WorkloadJwtSteps(
    jwtSource, "jwt-apps", "orders-service")
    .getAuthenticationSteps();

AuthenticationStepsOperator operator =
    new AuthenticationStepsOperator(
        steps, reactiveVaultClient, webClient);

Mono<VaultToken> tokenOnceSubscribed = operator.getVaultToken();
```

`operator.getVaultToken()` describes a reactive flow; **subscription** triggers the steps. If multiple subscribers subscribe independently without a session/cache layer, multiple independent logins may run. Use the token supplier/session lifecycle mechanisms provided by reactive Spring Vault (such as `AbstractReactiveVaultConfiguration` and its components) rather than creating an operator per subscriber.

Do not block the Reactor/Netty event loop with `Thread.sleep` or arbitrary `.block()`. If the credential source only offers a blocking API, evaluate built-in offloading support or provide an appropriate reactive I/O source and load-test it.

### 7.3. Version Differences to Check

In Spring Vault 4.1, `.loginAt("jwt-apps")` builds `auth/jwt-apps/login`, and the constructor `AuthenticationStepsExecutor(AuthenticationSteps, VaultClient, RestClient)` is the new form. On some older releases, use:

```java
AuthenticationSteps steps = AuthenticationSteps
    .fromSupplier(jwtSource)
    .map(jwt -> Map.of("role", "orders-service", "jwt", jwt))
    .login("auth/{mount}/login", "jwt-apps");
```

Although the approach is similar, never mix constructors, `VaultClient`, and WebClient APIs from different major/minor releases. Always check the dependency BOM and Javadoc for the exact Spring Vault/Spring Cloud Vault version you are running.

## 8. Boundary Between Custom Login and Token Lifecycle

Customizing the step chain **does not mean** replacing `SessionManager`. Upon a successful login, Vault returns a token with policies, TTL, and renewability governed by the auth method/role. Spring Vault manages that result via the appropriate session manager.

| Scenario | Responsible Component |
| --- | --- |
| Fetching JWT before login | `Supplier` / HTTP source in `AuthenticationSteps` |
| Building login body and endpoint | `.map(...)`, `.loginAt(...)` |
| Verifying JWT signature and role constraints | Vault auth method |
| Holding the Vault token across `VaultTemplate` requests | `SessionManager` |
| Renewing token as TTL decreases | `LifecycleAwareSessionManager` when eligible |
| Re-logging in when a new token is needed | Session manager re-invokes `ClientAuthentication`/executor |
| Reading KV after login | `VaultOperations` and Vault ACLs |
| Renewing dynamic secret leases | Lease-specific logic/container, not the login steps themselves |

For example, at 09:00 the application runs `WorkloadJwtSteps` and receives Vault token `T1` with a 30-minute TTL. At 09:10 and 09:20 the application reads KV using `T1`. If the token is renewable and the manager renews it before expiration, **there is no need to re-run the JWT read step** solely because a token renewal happened. If the token expires or is revoked and the manager needs a new login, the `Supplier` is called again to fetch a currently valid JWT.

**Important caution:** changing the contents of the JWT file does not automatically make `SessionManager` discard an active Vault token. If the system must revoke sessions immediately when workload identity changes, design explicit revocation, rotation, restart, or lifecycle policies. Never mutate token caches manually or trigger redundant logins from controllers.

## 9. Customizations That Break Boundaries

### 9.1. Embedding Authentication Logic Inside `VaultTemplate`

Wrong idea: before every `vaultTemplate.read(...)`, make an HTTP call to the identity provider and manually attach the `X-Vault-Token` header.

Consequence: logins scale with request count, token reuse is lost, proper renewal/revocation becomes difficult, and auth errors become hard to test separately from KV errors. Keep token acquisition in `ClientAuthentication`/`AuthenticationSteps` and let the session manager govern it.

### 9.2. Skipping Vault Role Bindings When Adding Java Checks

A `.map(...)` step checking `role.equals("orders-service")` is merely an in-app value check. It does not replace `bound_subject`, `bound_audiences`, `bound_claims`, policies, and signature checks enforced by Vault/the issuer. Java code inside a workload is **not a trusted policy enforcement point** if the workload can be modified.

### 9.3. Falling Back to a Broader-Privilege Token on Any 403 Error

For instance, when a flow fails with JWT role `orders-service`, automatically falling back to a root token from an environment variable to "recover." This is a **privilege boundary violation**: authentication or ACL failures must be diagnosed, never bypassed by escalating to a broader identity.

If an organization genuinely has two approved backup auth methods, that choice requires approved roles/policies with equal or narrower privileges, explicit failover conditions, auditing, and proper lifetimes. Never treat high-privilege fallback as a routine HTTP retry.

### 9.4. Introducing Side Effects in `map(...)` or `onNext(...)`

Transformation steps should be deterministic and constrained:

- Never send JWTs to analytics systems, logs, or exception messages.
- Never issue certificates, write to databases, or perform business side effects.
- Never spawn worker threads, timers, or background renewal loops inside `map(...)`.
- Never call a Vault API that requires the very Vault token currently being requested.
- Never swallow exceptions into `null` and keep proceeding with login.

`onNext(...)` should only be used for safe observation such as **incrementing a counter with no sensitive labels**; tokens and login bodies must never appear in logs.

### 9.5. Creating a New Custom Flow on Every HTTP Request

Creating both a new `AuthenticationStepsExecutor` and a new `SessionManager` per controller request can trigger a new login on every request. Scope components to the workload/application and keep them thread-safe like Spring Vault's built-in implementations. The number of session managers should reflect **the number of identities**, not the number of endpoints.

## 10. Handling Errors at the Exact Origin Stage

| Stage | Error Example | Diagnosis and Resolution |
| --- | --- | --- |
| Credential source | JWT file not mounted yet, permission denied, empty file | Check secret volume/readiness, file permissions, path, and rotation timing; never log contents |
| HTTP metadata | Timeout, wrong TLS/CA, 429 or 5xx | Configure client, connect/read timeouts, allowlist, bounded backoff |
| Payload transformation | Wrong role name, map missing `jwt` field, null data | Unit-test `Supplier`/`map`; fail fast with a credential-free message |
| Vault login routing | HTTP 404 on `auth/jwt-apps/login` | Check `vault auth list`, mount, namespace, API path |
| Vault auth rejection | 400/403: expired JWT, wrong issuer/audience, role constraints mismatch | Check JWKS, claims, Vault role, and audit logs; never retry infinitely |
| Vault token renewal | Token non-renewable or hit max TTL | Inspect TTL/renewability; allow re-login if credential source remains valid |
| KV/Transit/PKI | Login succeeds, but API returns 403 | Check Vault ACL policy on the **exact API path**; do not blindly tweak the JWT |
| Transport | `SSLHandshakeException`, DNS, timeout, Vault 5xx | Check Vault endpoint/TLS/timeout/capacity; distinguish from auth rejections |

### Where Should Retries Live?

- **Credential source**: apply retry/backoff for transient errors if the source contract permits; permanent missing-file/credential errors should fail clearly.
- **Vault auth login step**: apply bounded retries only for appropriate network/5xx/429 failures; never tight-loop retry 400/403 caused by identity or role mismatches.
- **`SessionManager`**: manages token/re-login lifecycle; do not replace it with login retries inside each endpoint.
- **Business requests**: handle individually based on idempotency. In particular, automatically retrying PKI `issue` can mint duplicate certificates; Transit operations require care with protocol nonces/response handling.

Set timeouts and concurrency limits so multiple requests waiting on a single login do not hang indefinitely when Vault or the identity provider degrades. Synchronizing token acquisition within one JVM does not reduce cluster-wide login count to one.

## 11. Observing and Monitoring Custom Flows

A well-instrumented system should answer three questions:

1. **Did credential retrieval succeed?** Which file, metadata, or provider failed; what was the wait time?
2. **Did Vault login succeed?** Which auth mount/role, how many logins, how many 400/403/429/5xx errors, and what response latency?
3. **Did using the Vault token succeed?** TTL/renew/re-login behavior, and which KV/Transit/PKI APIs were denied by policy?

Example secret-free telemetry representation:

```text
identity_source_reads_total{source="workload-file", outcome="success"} 12
vault_auth_attempts_total{method="jwt", mount="jwt-apps", result="success"} 3
vault_auth_attempts_total{method="jwt", mount="jwt-apps", result="denied"} 1
vault_token_renew_failures_total{reason="non_renewable"} 0
vault_requests_total{engine="kv", code="403"} 2
```

These are **project-designed example metric names**, not default metrics emitted automatically by Spring Vault. Use Vault audit logs and built-in `AuthenticationListener`/`AuthenticationErrorListener` hooks at the session manager layer where appropriate. Use only stable labels such as auth method and controlled mount/role; never use tokens, JWTs, SecretIds, or personal claim values as metric labels.

If logging from an `onNext(...)` callback, emit only a fixed event like `"workload credential prepared"`, never stringifying `Map.of("jwt", ...)`. On exceptions, keep payloads out of messages, stack traces, and HTTP client logs.

## 12. Designing Tests at Each Boundary

### 12.1. Unit Testing `AuthenticationStepsFactory`

Minimum test cases:

1. `jwtSource` returns a non-empty JWT → flow constructs payload with exact `role` and `jwt`.
2. `jwtSource` returns `null` or blank string → fails before calling Vault login.
3. Calling `getAuthenticationSteps()` **without running the executor** → does not prematurely read the file/JWT.
4. Second login after changing credential source contents → `Supplier` is called again and picks up the new value.
5. Role/mount come from operator-managed config → never from end-user input.

Credential preparation and payload construction can be unit-tested in pure Java without a real Vault. Verifying that **the executor interprets steps and sends HTTP** should use a mock HTTP transport; never assume calling `getAuthenticationSteps()` alone triggers login.

### 12.2. Component Testing with a Mock Vault Auth Endpoint

Use an HTTP test server or mock adapter appropriate for your Spring Vault version:

| Test Data | Observable Outcome |
| --- | --- |
| `POST /v1/auth/jwt-apps/login`, valid `role+jwt` payload | Executor sends request exactly once per triggered login |
| Auth response contains `auth.client_token` and valid lease metadata | Vault token received in session manager |
| Auth response 400/403 | Login reports error without producing a fake Vault token |
| Endpoint `auth/jwt-apps/login` does not exist | Does not silently fall back to another auth mount |
| JWT source throws an exception | Never calls Vault login; exception propagates without leaking credentials |

For `AuthenticationStepsOperator`, test with `StepVerifier` and verify publisher subscription behavior; never assert the flow definition runs before subscription.

### 12.3. Integration Testing with HashiCorp Vault

Prepare a test Vault or Testcontainers Vault, a test JWT issuer with a matching JWKS, and a configured role. Verify:

- Properly signed JWT with matching issuer/audience/subject → login succeeds, reads the mock KV allowed by policy.
- Expired JWT or tampered signature → Vault rejects login.
- Changing role's bound audience/subject → login fails even though Java sends the exact same payload structure.
- Login succeeds, but policy lacks `read` on `secret/data/orders` → KV API returns 403.
- Two KV reads with the same `VaultTemplate` → does not necessarily invoke login twice.
- Token nears TTL limit → observe renewal or re-login depending on token/manager.
- Multiple threads requesting a new token concurrently → session manager shares one session within an instance; separate pods/processes maintain their own sessions.

**Limitation of mock tests:** they do not prove a real Vault validated signatures or enforced policies; only integration tests against a real Vault/issuer in an isolated environment validate those conditions. Never use a root token in the application under test.

## 13. When to Use Built-in Implementations vs. Custom Steps?

| Need | Appropriate Choice | Reason |
| --- | --- | --- |
| Standard Kubernetes ServiceAccount JWT | `KubernetesAuthentication` | Already supports role, JWT source, and Vault login |
| AppRole role ID/secret ID from standard sources | `AppRoleAuthentication` | Avoids hand-writing credential retrieval and HTTP login |
| JWT auth covered by built-in options | `JwtAuthentication` | Built-in role/path/supplier logic is easier to maintain |
| Pre-existing token, no HTTP login | `TokenAuthentication` or `AuthenticationSteps.just(...)` | No need to build a token-issuing workflow |
| JWT read from a custom standardized source needing mandatory transforms | `AuthenticationSteps` + executor/operator | Expresses exact steps and supports imperative/reactive via config |
| Reusing tokens across many requests | `SessionManager` / reactive token supplier | This is a session lifecycle concern, not a credential transform step |
| Creating new policies or granting KV permissions | Vault operator and policy-as-code | Outside the Java login pipeline's responsibility |

Prefer Spring Vault's battle-tested implementations for standard methods. Custom flows are worthwhile when they **add a valid, well-defined, testable credential operation** not covered by built-in APIs.

## 14. Scenario-Based Exercises

### Exercise A — Swapping the JWT Source Without Touching the Business Layer

1. Create a test JWT file with mock content (for unit tests) and a `Supplier` that reads the file when called.
2. Build `WorkloadJwtSteps` with role `orders-service` and mount `jwt-apps`.
3. Test the first source read; replace the file; run a second simulated login and verify the supplier reads the new value.
4. Keep `OrdersSecretReader` untouched; confirm it still only calls `VaultOperations`.
5. Document why mock JWTs only work for unit tests and cannot authenticate against a real Vault.

**Outcome:** changing the credential source leaves KV logic and token lifecycle untouched.

### Exercise B — Changing Auth Mount and Catching Misconfigurations

1. On a test Vault, mount JWT auth at `jwt-apps` and create a test role.
2. Configure Java `.loginAt("jwt-apps")`; inspect audit logs to confirm the endpoint.
3. Temporarily change to `.loginAt("jwt-missing")`; observe 404 from Vault.
4. Restore the mount and set a wrong `bound_subject`; observe 403 even with the right login path.
5. Compare routing errors against Vault auth binding errors.

**Outcome:** distinguish endpoints controlled by Java from policies/bindings enforced by Vault.

### Exercise C — Ensuring JWTs Never Leak in Telemetry

1. Put a **fake** JWT containing an easily recognizable marker in a unit test.
2. Let `Supplier`/`map` succeed, then simulate a Vault auth failure.
3. Verify logs, metric labels, and exception messages contain no trace of the marker.
4. Allow only attempt/result counters and per-step latency.
5. Disable or redact HTTP wire logging that could expose request bodies/tokens.

**Outcome:** actionable diagnostic telemetry without exposing credentials to public observability.

### Exercise D — Lifecycle and Concurrent Logins

1. Have 25 threads call Vault concurrently through **one** `SessionManager`/`VaultTemplate` in a test environment.
2. Compare login count to KV request count; observe one session being reused after the initial login succeeds.
3. Test with a token nearing TTL to observe renewal/re-login.
4. Instantiate two independent managers (in tests only) and observe each holds its own token state.
5. Simulate a post-login policy 403; do not add fallback to a privileged token.

**Outcome:** understand that custom authentication flows serve **token acquisition**, while the session manager coordinates reuse and token lifecycle.

## 15. Self-Assessment Questions

1. How does `AuthenticationSteps` differ from `AuthenticationStepsExecutor`?
2. Why should you use `fromSupplier(...)` instead of `fromValue(...)` to read rotating credentials?
3. In the example, who decides whether the token receives policy `orders-kv-read`: `.map(...)`, the executor, or Vault?
4. Which endpoint does `.loginAt("jwt-apps")` call? Why is `.loginAt("auth/jwt-apps/login")` wrong?
5. What triggers the execution of `AuthenticationStepsOperator.getVaultToken()`?
6. Why should you not call `VaultTemplate` to read a secret inside `.map(...)` while preparing login?
7. When a `403` occurs at `auth/jwt-apps/login`, what must you inspect differently compared to a `403` at `secret/data/orders`?
8. Why can an `AuthenticationSteps` built once still use a fresh JWT on subsequent logins?
9. Why should custom steps not renew/revoke Vault tokens themselves or spawn their own timers?
10. When should you use built-in `JwtAuthentication`, and when is a custom flow justified?
11. Why is `onNext(...)` not the right place to log the entire payload?
12. With 10 pods, does having one session manager per pod make the cluster-wide login count equal to 1?

## 16. Production Readiness Checklist

- [ ] Custom steps are genuinely necessary; built-in Spring Vault implementations were evaluated first.
- [ ] Clear boundaries exist: credential source → payload transform → Vault login → session → KV/Transit/PKI.
- [ ] Endpoints/mounts/roles come from trusted configuration, never arbitrary end-user input.
- [ ] Credentials are read at the right time and support rotation; no hardcoded JWTs/SecretIds/tokens.
- [ ] Vault role verifies signature/audience/issuer/subject/claims and grants least-privilege policies.
- [ ] Executor/operator matches Spring Vault version and imperative/reactive model.
- [ ] A `SessionManager` or reactive lifecycle/token supplier is shared per identity.
- [ ] External HTTP clients have TLS, timeouts, redirect/proxy controls, and allowlists.
- [ ] Bounded retries, fail-fast on auth 400/403, no automatic fallback to broad-privilege identities.
- [ ] Unit/component/integration tests distinguish credential, login, renewal, and Vault ACL errors.
- [ ] Logs/metrics contain no JWTs, Vault tokens, secrets, private keys, or sensitive HTTP bodies.

## 17. Key Takeaways and References

**Key takeaway:** `AuthenticationSteps` describes **how to perform a Vault login** via composable steps. `AuthenticationStepsExecutor` and `AuthenticationStepsOperator` execute that definition. `SessionManager` supplies and maintains the Vault token for `VaultTemplate` calls. Vault remains the authority verifying identity and enforcing policies. Preserving these boundaries lets you evolve credential sources or login flows without breaking business logic, security, or session lifecycles.

Official sources to check APIs by version:

- [Spring Vault — Authentication Methods and Authentication Steps](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault API — AuthenticationSteps](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.html)
- [Spring Vault API — AuthenticationSteps.Node](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.Node.html)
- [Spring Vault API — AuthenticationStepsFactory](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsFactory.html)
- [Spring Vault API — AuthenticationStepsExecutor](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsExecutor.html)
- [Spring Vault API — AuthenticationStepsOperator](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsOperator.html)
- [Spring Vault — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
- [HashiCorp Vault — JWT authentication method](https://developer.hashicorp.com/vault/docs/auth/jwt)
- [HashiCorp Vault — JWT auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/jwt)
- [HashiCorp Vault — Tokens and token lifecycle](https://developer.hashicorp.com/vault/docs/concepts/tokens)
