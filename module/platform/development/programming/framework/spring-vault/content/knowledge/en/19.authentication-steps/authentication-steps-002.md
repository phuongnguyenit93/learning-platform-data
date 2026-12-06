# AuthenticationSteps and the Steps to Fetch, Transform, and Send Data

In **SPRING_VAULT**, a Java application can use `VaultTemplate` to read KV secrets, call Transit encryption, or request PKI certificates. Before those operations, the client needs a **Vault token**. For workload-based authentication methods such as Kubernetes, AppRole, AWS IAM, or cloud identity, obtaining a token can involve multiple steps: **fetching initial authentication material**, **transforming it into the expected payload**, **sending a login request to HashiCorp Vault**, and **receiving the token**.

`AuthenticationSteps` in Spring Vault describes that sequence using a **functional-style DSL**. Crucially, the step chain only describes *what needs to be done*; an executor is what actually runs the steps. This lesson in the **Authentication Steps** chapter focuses on how to represent data sources, transformation operations, and terminal login operations, how they coordinate with `ClientAuthentication`/`SessionManager`, as well as common mistakes and testing strategies.

## 1. From Manual Login Flows to AuthenticationSteps

Consider a workload using AppRole. To log into Vault, the application needs `role_id` and `secret_id`, turns those two values into JSON, and sends a `POST` to the `auth/approle/login` endpoint. Another flow, such as AWS EC2, may need to fetch an identity document/signature from the metadata service and normalize its contents before sending it to Vault.

If each auth method writes its own full sequence of loading data, building a body, and making HTTP calls, reusing common steps becomes harder. `AuthenticationSteps` solves this by separating:

1. **Source (fetching data):** an existing value, a supplier fetching credentials at runtime, or an HTTP request to an external source or Vault.
2. **Intermediate steps (transforming/combining):** `map`, `zipWith`, `request`, and intermediate callbacks to produce the next state.
3. **Terminal step (completing authentication):** `login(...)` sending the login payload to Vault, or another terminal operation producing a `VaultToken`.
4. **Executor:** interpreting the chain of steps and performing I/O in a synchronous or reactive model.

```mermaid
flowchart LR
    A[Source: value / supplier / HTTP] --> B[map: normalize data]
    B --> C[zipWith / request if needed]
    C --> D[login: send payload to Vault]
    D --> E[VaultToken]
    E --> F[SessionManager]
    F --> G[VaultTemplate / VaultOperations]
    G --> H[KV / Transit / PKI]
    I[AuthenticationStepsExecutor or Operator] -. executes .-> A
    I -. executes .-> D
```

**Core distinction:** `AuthenticationSteps` is not where the active token used for every request is stored. It describes how to **obtain a token**. `SessionManager` manages supplying tokens to Vault operations and can coordinate renewal or re-login depending on the implementation. `VaultTemplate` executes business requests using the token provided by the session manager.

## 2. Three Key Concepts in the DSL

| Concept | Role | Inputs and Outputs |
| --- | --- | --- |
| `AuthenticationSteps` | Represents a fully described authentication flow | When executed, the final target is a `VaultToken` |
| `AuthenticationSteps.Node<T>` | An intermediate step carrying state of type `T` | Can be chained with a `T → R` transformation, data combination, or HTTP request |
| `AuthenticationSteps.HttpRequest<T>` | Describes a request and the expected response data type | Built using `HttpRequestBuilder`, then executed by the appropriate client |

For example, `Node<String>` represents that the current data is a string (a JWT, a PKCS7 document, or a `secret_id`). After `map` creates a `Map<String, String>`, the next node carries the request body data to be sent. The terminal `login` turns that flow into a complete `AuthenticationSteps`.

The type parameters `T` represent **in-flight state in the authentication flow**, which does not mean Spring Vault persists them automatically. Avoid `toString()`, logs, or exception messages containing JWTs, `secret_id`, credential contents, or Vault tokens.

### Description Is Separate from Execution

```java
AuthenticationSteps steps = AuthenticationSteps
    .fromSupplier(() -> loadCredentialAtExecutionTime())
    .map(credential -> createLoginBody(credential))
    .login("auth/{mount}/login", "approle");
```

This is **structural illustrative code**: `loadCredentialAtExecutionTime` and `createLoginBody` are application-supplied methods. Only when an executor interprets `steps` is the supplier invoked and the request sent. Simply calling `fromSupplier(...)` and `map(...)` does not mean Vault has been contacted.

This is especially useful when credentials can rotate: each **execution of the login flow** has an opportunity to fetch fresh data from the supplier rather than capturing a value once when creating a bean. However, the supplier is responsible for reading the right source, validating data, and handling races while the credential source is changing.

## 3. Fetching Data: Sources of an Authentication Flow

Spring Vault provides several entry points:

| API | Where Does Data Start? | When to Use |
| --- | --- | --- |
| `AuthenticationSteps.just(VaultToken)` | A pre-supplied Vault token | Simple token-based auth; no login payload needed |
| `AuthenticationSteps.fromValue(value)` | A specific value supplied when building the DSL | Immutable value provided by the caller, or a fixture for lessons/tests |
| `AuthenticationSteps.fromSupplier(supplier)` | Function returning data when the executor runs | Read current credentials from a secure source, build initial login state |
| `AuthenticationSteps.fromHttpRequest(request)` | External HTTP endpoint outside Vault | Fetch instance identity/assertion from a metadata service or identity provider |
| `AuthenticationSteps.fromVaultRequest(request)` | HTTP request related to Vault | Fetch authentication-supporting data from Vault, e.g., unwrapping or pulling credentials via configured mechanisms |

`fromHttpRequest` and `fromVaultRequest` are separated so the executor uses the appropriate HTTP client for **external sources** and **Vault**. Connecting to a metadata service may have a different hostname, headers, TLS, and timeouts than Vault. Never send a Vault token to an external endpoint, and do not configure a single client with a token-injecting interceptor for all services.

### 3.1. Source with an Existing Token

```java
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.support.VaultToken;

VaultToken provided = VaultToken.of("test-token-placeholder");
AuthenticationSteps steps = AuthenticationSteps.just(provided);
```

This code only illustrates the shape of the DSL; never commit real tokens in source code. In production, use a secure token provisioning mechanism. `just(...)` does not verify that the token still has remaining TTL, has the right policies, or has not been revoked. Having a `VaultToken` also does not automatically provide `renewable`/TTL metadata like a token obtained from login.

### 3.2. Source with a Supplier

```java
import org.springframework.vault.authentication.AuthenticationSteps;

AuthenticationSteps.Node<String> currentSecretId =
    AuthenticationSteps.fromSupplier(() -> {
        String value = System.getenv("VAULT_SECRET_ID");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing AppRole secret ID");
        }
        return value;
    });
```

The supplier is under the application's control. For an AppRole `secret_id` distributed via response wrapping, you may need a source that reads the wrapping token and requests unwrapping instead of reading plaintext from an environment variable. For Kubernetes, the data source is usually a projected ServiceAccount JWT from a file; watch out for rotation and file permissions. When a source **cannot obtain the initial credential**, the executor should surface a diagnosable error; never fall back to an admin token to continue logging in.

### 3.3. Source with an HTTP Request

`HttpRequestBuilder` creates an object describing a request, for example:

```java
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationSteps.HttpRequestBuilder;

AuthenticationSteps.Node<String> signedIdentity =
    AuthenticationSteps.fromHttpRequest(
        HttpRequestBuilder
            .get("http://169.254.169.254/latest/dynamic/instance-identity/pkcs7")
            .as(String.class)
    );
```

The example path belongs to EC2 instance metadata and represents **fetching source data**, not sending a login to Vault. In environments using **IMDSv2**, a mechanism to obtain a metadata session token and include the appropriate header must precede the GET request; the minimal snippet above **does not include** that step, so it is not a complete production AWS configuration. Applications should prefer existing auth-method `createAuthenticationSteps(...)` factories when applicable, because those factories include platform-specific handling.

## 4. Transformation Steps: map, zipWith, and request

### 4.1. Typed Transformation with map

`map(Function<T, R>)` takes the current state and produces a new state. Common scenarios include normalizing a document, extracting relevant claims, or building the payload to send to Vault.

```java
AuthenticationSteps steps = AuthenticationSteps
    .fromSupplier(() -> obtainSignedIdentity())
    .map(identity -> identity.replace("\r", ""))
    .map(identity -> java.util.Map.of(
        "pkcs7", identity,
        "nonce", "nonce-from-approved-source"
    ))
    .login("auth/{mount}/login", "aws");
```

`obtainSignedIdentity()` is a hypothetical application method; `nonce` must also be retrieved/generated according to the real AWS auth flow requirements. `map` should not be treated as performing full identity verification: Vault still checks the signature and auth role constraints. The example illustrates the data path `String → String → Map`.

**Do not transform security-sensitive data arbitrarily.** Calling `trim()`, replacing newlines, Base64-encoding, or generating signatures must strictly follow the format expected by the auth backend; being off by one byte can invalidate a signature. Maintain a test against real backend responses before going to production.

### 4.2. Combining Two Sources with zipWith

With AppRole, `role_id` and `secret_id` may come from **two different sources**. `zipWith` combines two nodes into an `AuthenticationSteps.Pair<L, R>`; then `map` builds the login body.

```java
import java.util.Map;
import org.springframework.vault.authentication.AuthenticationSteps;

AuthenticationSteps.Node<String> roleId =
    AuthenticationSteps.fromSupplier(() -> requiredEnv("VAULT_ROLE_ID"));

AuthenticationSteps.Node<String> secretId =
    AuthenticationSteps.fromSupplier(() -> requiredEnv("VAULT_SECRET_ID"));

AuthenticationSteps appRoleFlow = roleId
    .zipWith(secretId)
    .map(ids -> Map.of(
        "role_id", ids.getLeft(),
        "secret_id", ids.getRight()
    ))
    .login("auth/{mount}/login", "approle");
```

`requiredEnv` is a custom helper that validates input. In this snippet, `zipWith` **combines the results**; it does not guarantee automated provisioning, rotation, or management of `secret_id`. Do not assume the two sources are invoked in parallel in every executor; the synchronous or reactive execution model determines the runtime details.

### 4.3. request and onNext

`Node.request(HttpRequest<R>)` adds an HTTP call producing state `R` for subsequent processing. It is useful when a step needs to fetch additional data before constructing the login body. `Node.onNext(Consumer<T>)` runs a callback on the current state and can be used for observation.

However, **do not do this**:

```java
// WRONG example: leaks authentication credentials.
node.onNext(System.out::println);
```

The callback can run at execution time and observe payloads containing credentials. If observability is needed, log only the step type code and success/failure outcome in the executor layer or appropriate telemetry, never raw state. When using `request`, distinguish between requests to Vault and external endpoints, and configure HTTPS, headers, timeouts, and safe HTTP redirect handling.

## 5. Sending Data: Terminal login

Once the source and transformation steps have produced the login data, the terminal `login(...)` closes the chain and lets the executor turn the payload into a Vault token.

Example default AppRole endpoint:

```http
POST /v1/auth/approle/login HTTP/1.1
Host: vault.example.internal:8200
Content-Type: application/json

{
  "role_id": "example-role-id",
  "secret_id": "<redacted>"
}
```

Vault's login response may contain an `auth` section with `client_token`, `policies`, `lease_duration`, and `renewable`. The token must be kept within the session mechanism, **never returned to a browser** or logged into tracing.

Notable terminal forms:

| Terminal | Meaning |
| --- | --- |
| `login("auth/{mount}/login", mount)` | Sends the current state as a POST payload to the Vault login URL using a URI template |
| `loginAt(mount)` | Shorthand for an auth mount at `auth/{mount}/login`; only available in newer versions such as Spring Vault 4.1+ |
| `login(HttpRequest<VaultResponse>)` | Uses a custom-described HTTP request for a specialized login step |
| `login(Function<T, VaultToken>)` | Completes with a function mapping state to a token when the flow does not need a standard POST login |

In examples targeting broad Spring Vault version compatibility, `.login("auth/{mount}/login", "approle")` makes the endpoint explicit. Never concatenate URL strings from credentials or user input; URI variables are processed by the URI template mechanism and should be checked against the actual configured mount path.

## 6. Complete Java Example: Fetch → Transform → Send AppRole

The example below describes an AppRole flow and is suitable for learning the DSL on Java 17+. The required Spring Vault classes must be present in the project dependencies.

```java
import java.util.Map;
import org.springframework.vault.authentication.AuthenticationSteps;

public final class AppRoleStepsExample {

    private AppRoleStepsExample() {
    }

    private record AppRoleInput(String roleId, String secretId) {
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing credential source: " + name);
        }
        return value;
    }

    public static AuthenticationSteps create() {
        return AuthenticationSteps
            // Step 1: fetch input credentials when the flow is executed.
            .fromSupplier(() -> new AppRoleInput(
                requiredEnv("VAULT_ROLE_ID"),
                requiredEnv("VAULT_SECRET_ID")
            ))
            // Step 2: convert to the login body required by Vault AppRole.
            .map(input -> Map.of(
                "role_id", input.roleId(),
                "secret_id", input.secretId()
            ))
            // Step 3: POST payload and obtain a Vault token via the executor.
            .login("auth/{mount}/login", "approle");
    }
}
```

**Prerequisites to run:** Vault has the auth backend mounted at `approle`, a valid AppRole `role_id`/`secret_id`, and a Vault role with minimal policies attached. The example does not provision a role ID or secret ID on its own. For production, prefer `AppRoleAuthentication.createAuthenticationSteps(options)` if the integration mechanism meets your requirements, especially when `RoleId`/`SecretId` are obtained via pull or response wrapping.

An easy-to-verify property: `create()` only **returns the flow description object**; reading the two environment variables happens when the executor runs the supplier. If you replace `fromSupplier` with `fromValue(new AppRoleInput(...))`, `requiredEnv` runs **immediately when constructing the flow**, leading to different behavior when credentials rotate.

### Data Flow Through Java Types

| Milestone | State Type | Description | Has I/O Occurred? |
| --- | --- | --- | --- |
| Constructing `AuthenticationSteps` | Source not run yet | Defines supplier, map, login | No login, supplier not read |
| Source `fromSupplier` | `AppRoleInput` | `roleId` and `secretId` | Yes, read from credential source |
| Intermediate `map` | `Map<String, String>` | Login body keyed by `role_id`/`secret_id` | In-JVM transformation |
| Terminal `login` | Login response and `VaultToken` | Vault verifies AppRole and issues token | Yes, HTTP POST to Vault |
| Subsequent business requests | KV/Transit/PKI data | Token supplied by SessionManager when calling Vault | Separate HTTP calls to secret engines |

The flow above shows **logical stages**. Response class names and how the executor maps the token depend on the Spring Vault version; you do not need to parse raw `client_token` manually when using a built-in executor.

## 7. Who Executes AuthenticationSteps?

### 7.1. Synchronous: AuthenticationStepsExecutor

`AuthenticationStepsExecutor` is a `ClientAuthentication` implementation for synchronous flows. It takes `AuthenticationSteps` and the required HTTP clients, then executes via `login()`.

```java
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsExecutor;
import org.springframework.vault.support.VaultToken;

// Assume the clients are already configured with proper endpoint, TLS, and timeouts.
// Spring Vault 4.1+ provides a constructor taking VaultClient and RestClient.
AuthenticationSteps steps = AppRoleStepsExample.create();

AuthenticationStepsExecutor executor =
    new AuthenticationStepsExecutor(steps, vaultClient, restClient);

VaultToken token = executor.login();
// Do not print or log the token.
```

`vaultClient` and `restClient` above are clients **pre-configured** by the application; the snippet focuses on the executor. In other versions, you may use a constructor taking `RestClient` or `RestOperations` according to the matching API; some older constructors are deprecated. When upgrading Spring Vault versions, verify the constructor signatures and HTTP client configuration rather than guessing names.

For long-running operation, applications typically pass this `ClientAuthentication` into an appropriate `SessionManager` mechanism and then use `VaultTemplate`. Calling `executor.login()` once **does not automatically schedule token renewal or cache the token for subsequent requests**. Choose the session manager based on the workload's TTL, auth type, and policies.

### 7.2. Reactive: AuthenticationStepsOperator

`AuthenticationStepsOperator` uses the reactive model, combining `ReactiveVaultClient` and `WebClient` in supported versions. It returns `Mono<VaultToken>`, and actual operations execute when the reactive chain is **subscribed to**.

```java
import reactor.core.publisher.Mono;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsOperator;
import org.springframework.vault.support.VaultToken;

// reactiveVaultClient and webClient are properly configured.
AuthenticationSteps steps = AppRoleStepsExample.create();

AuthenticationStepsOperator operator =
    new AuthenticationStepsOperator(steps, reactiveVaultClient, webClient);

Mono<VaultToken> tokenMono = operator.getVaultToken();
// Integrate tokenMono into the reactive authentication/session flow;
// do not block() on the event loop.
```

In a reactive model, a blocking supplier such as reading a file with blocking APIs must be handled appropriately. The operator has safeguards for some suppliers, but the application must still inspect the I/O characteristics of its credential sources and avoid blocking the event loop with custom code. Do not call `subscribe()` arbitrarily everywhere to avoid triggering unmanaged repeated logins.

### 7.3. Comparing Synchronous and Reactive Executors

| Comparison Point | `AuthenticationStepsExecutor` | `AuthenticationStepsOperator` |
| --- | --- | --- |
| Mechanism | Synchronous/blocking per client API | Reactive, returns `Mono<VaultToken>` |
| Entry point | `login()` | `getVaultToken()` |
| HTTP client | `VaultClient`/`RestClient` or `RestOperations` depending on version | `ReactiveVaultClient`/`WebClient` |
| When it runs | When `login()` is called | When subscribed to |
| Integration | `ClientAuthentication` and synchronous session manager | Reactive authentication/session flow |
| Design risk | Blocks threads if source or Vault is slow and timeouts are missing | Blocking supplier in reactive pipeline, uncontrolled subscriptions |

Both executors **interpret the same flow definition** but have different execution models. Do not assume callback logic shares the same thread, timing order, or retry behavior without testing.

## 8. AuthenticationStepsFactory and Built-in Flows

You do not always need to author `AuthenticationSteps` manually. Many Spring Vault authentication implementations implement `AuthenticationStepsFactory`, providing `getAuthenticationSteps()` or static factory methods like `createAuthenticationSteps(options)`.

For example, the library's AppRole support can handle different ways of supplying `RoleId`/`SecretId`:

- **Provided:** credentials have already been validly distributed.
- **Pull:** role ID or secret ID must be fetched from Vault using the appropriate issuing privileges.
- **Wrapped:** a response-wrapping token must be unwrapped to obtain the credential, with its own TTL and usage limits.

For workloads such as Kubernetes, GCP, or AWS, built-in flows typically know how to read assertions or query identity endpoints according to platform rules. Writing a custom `fromHttpRequest` requires accounting for HTTP headers, IAM signing, token audience, redirects, and metadata service security. In particular, AWS IMDSv2 requires a session token mechanism; taking a metadata URL and sending a bare GET is an example of **missing a mandatory step** in IMDSv2 environments.

**Criteria for choosing an approach:** if a built-in Spring Vault method supports your credential acquisition flow, use that factory. Write custom DSL when you need to combine custom steps, specialized credential sources, or flow control that built-in implementations do not cover.

## 9. Permissions and Tokens After Login

A login flow returning a token does not mean the application can do everything. The Vault auth role determines the policies and limits of the issued token; Vault ACLs evaluate every operation.

| `VaultTemplate`/Engine Operation | Example Vault Endpoint | Typically Required Capability |
| --- | --- | --- |
| Read KV v2 at mount `secret` | `secret/data/apps/orders` | `read` |
| List KV v2 keys | `secret/metadata/apps` | `list` |
| Transit encrypt with key `orders` | `transit/encrypt/orders` | `update` |
| Transit decrypt with key `orders` | `transit/decrypt/orders` | `update` |
| PKI issue with role `orders` | `pki/issue/orders` | `update` |

A successful login whose token policy lacks `read` can result in `403 permission denied` when reading KV. This is an **authorization error at the secret engine**, distinct from credential source or login endpoint errors. Under least-privilege design, grant only the required capabilities and separate policies across workloads.

`AuthenticationSteps` does not renew tokens automatically after login. For long-running applications, `LifecycleAwareSessionManager` or an appropriate session manager must handle TTL, `renewable`, and re-login when the token approaches expiration. Vault tokens, KV static secrets, leased database credentials, and PKI certificates each have different lifecycles; do not treat creating `AuthenticationSteps` as a rotation mechanism for all secrets.

## 10. Handling Errors by Failing Step Location

A `401`/`403` error alone is not enough to conclude a Vault policy is missing: you must know whether the request failed at the **external HTTP source**, **Vault auth**, or **Vault secret engine**.

| Phase | Symptom | Causes to Check | Action |
| --- | --- | --- | --- |
| `fromSupplier` | `IllegalStateException`, unreadable credential file | Missing env/mount, file permissions, JWT rotation, expired AppRole secret ID | Check credential source, fail-fast or retry within a deadline |
| `fromHttpRequest` | HTTP `401`/`403` from metadata/identity service | Workload identity/cloud permissions, wrong headers or audience | Fix IAM/identity source; do not loosely grant Vault policies |
| `map` | Parse error, missing key, wrong format | Incorrect Base64/PKCS7/JWT payload transformation | Check input shape; never log raw credentials |
| `login` | Vault auth endpoint returns `400`/`403` | Auth mount, role binding, expired credential, token audience, namespace | Check role/mount/identity; never try a root token |
| `login` | Timeout, Vault `5xx`, TLS handshake fail | Network, Vault unavailable, wrong CA/hostname | Timeouts, backoff/jitter for transient errors; never disable TLS verification |
| After login | KV/Transit/PKI returns `403` | Token policy missing capability or wrong path | Cross-check Vault ACLs and actual API endpoints |
| After login | Token TTL expired or revoked | Session lifecycle or no remaining re-login source | Manage tokens with `SessionManager`, degrade readiness if needed |

### Retries Must Happen at the Right Layer

If a supplier calling cloud metadata times out, **retrying the entire flow** re-runs the source. If AppRole login uses a `secret_id` with a usage limit or an unwrap step designed for **single use**, blind retries can fail because the credential was consumed on the previous attempt. You must determine idempotency and whether the source can issue a **fresh** credential.

For a `403` Vault policy error after login, renewing the token or retrying `AuthenticationSteps` generally will not fix the root cause. For network outages, you can retry with exponential backoff and jitter, but with a strict time budget to prevent a login storm when many Pods start simultaneously. By system design, only one owner should be responsible for retry/login/refresh.

## 11. Testing an AuthenticationSteps Flow

You should verify **execution order, body transformation, correct target endpoint, token response, and error classification**. Separate unit tests for suppliers/`map` from integration tests for the executor against an isolated Vault instance.

| Test | How to Organize | What to Verify |
| --- | --- | --- |
| Flow is only described | Build `AuthenticationSteps` with a supplier incrementing a counter | Supplier does not run when the builder constructs the flow |
| Source is invoked at runtime | Execute with an HTTP test double or lab Vault | Supplier is called specifically during execution |
| Correct AppRole body | Fake Vault auth endpoint capturing request after stripping secrets | `role_id`/`secret_id` are in exact fields with no extra fields |
| `map` transformation | Use sample input containing newlines/documents | Normalized output matches exact backend format |
| `zipWith` | Provide two mock sources | Forms the proper pair and maps payload without swapping role ID/secret ID |
| External HTTP request | Mock metadata endpoint and Vault auth endpoint separately | Never sends Vault token to metadata endpoint; timeouts and URLs are accurate |
| Successful login | Vault dev/Testcontainers with low-privilege test auth role | Executor returns `VaultToken`, scoped KV/Transit requests work |
| Rejected login | Invalid credentials or mismatched Vault role binding | Exception clearly indicates login phase, no credentials logged |
| Missing Vault policy | Login still succeeds, KV read returns `403` | Classified as post-login ACL error, not treated as a bad supplier |
| Credential rotation | Update source before next login | `fromSupplier` reads the current value on the new execution |
| Timeout and shutdown | Isolate Vault to drop network temporarily, close Spring context | Bounded retries, threads/clients shut down, accurate readiness state |

A unit test demonstrating the lazy nature can be written with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.AuthenticationSteps;

class AuthenticationStepsDefinitionTest {

    @Test
    void buildingFlowDoesNotRunSupplier() {
        AtomicInteger calls = new AtomicInteger();

        AuthenticationSteps steps = AuthenticationSteps
            .fromSupplier(() -> {
                calls.incrementAndGet();
                return "test-secret-id";
            })
            .map(secretId -> Map.of(
                "role_id", "test-role-id",
                "secret_id", secretId
            ))
            .login("auth/{mount}/login", "approle");

        assertEquals(0, calls.get());
        // The supplier is only evaluated when the executor runs the flow.
    }
}
```

This test proves the **flow description rule**, not HTTP transmission. Integration tests should run the real executor against a test Vault instance with prepared auth backends/roles and verify requests; never use a root token to run a business client. In test environments with mock data, grant policies scoped to exact paths and test both success and missing-permission cases.

## 12. Common Design Mistakes

1. **Building a flow and assuming you are already logged in:** `AuthenticationSteps` only describes; an executor is required.
2. **Using `fromValue` for frequently rotated credentials:** data is captured at flow-creation time; use a supplier or appropriate factory to obtain fresh values.
3. **Confusing `fromHttpRequest` and `fromVaultRequest`:** may use the wrong client, base URL, token header, or TLS configuration.
4. **Printing state in `map`/`onNext`:** leaks `secret_id`, JWTs, or identity documents.
5. **Sending to the wrong endpoint:** AppRole `auth/approle/login` differs from Kubernetes `auth/kubernetes/login`; auth mounts vary by environment.
6. **Hand-rolling AWS/GCP/Azure flows while omitting platform steps:** metadata tokens, claims, request signing, or audiences may be mandatory.
7. **Recreating executors or logging in per business request:** increases Vault load and duplicates token lifecycles; integrate with a session manager when appropriate.
8. **Equating successful login with permission to read secrets:** token policies still need capabilities for each KV v2/Transit/PKI path.
9. **Retrying all errors without bounds:** may reuse a single-use credential, exhaust leases, or trigger an auth request storm.
10. **Putting tokens in exceptions/logs:** severe secret leakage; log only events, failure phase, response status, and correlation ID.

## 13. Self-Check Quiz

**Q1.** Does calling `AuthenticationSteps.fromSupplier(...).map(...).login(...)` immediately make an HTTP request?  
**Answer:** No. That is only the flow definition; the executor executes it.

**Q2.** To combine `role_id` and `secret_id` from two separate sources, which operator is suitable?  
**Answer:** `zipWith` creates a pair of values, then `map` builds the AppRole JSON body.

**Q3.** Is `map` responsible for verifying a JWT/PKCS7 signature?  
**Answer:** It only transforms data on the client; identity verification belongs to the auth backend/Vault and specialized cryptographic steps if needed.

**Q4.** After `AuthenticationStepsExecutor.login()` succeeds, a Java service gets `403` reading KV v2. Is `fromSupplier` wrong?  
**Answer:** You cannot conclude that. You need to inspect token policies, the `read` capability, the `secret` mount, and the `secret/data/...` API path.

**Q5.** Can `AuthenticationStepsOperator` be used to make reactive HTTP calls and await a token via `getVaultToken()`?  
**Answer:** Yes, the method returns `Mono<VaultToken>`; the chain runs on subscription. Avoid calling `block()` on the event loop.

**Q6.** An AppRole `secret_id` is revoked while the application is running; can simply re-running `map` on the body allow login?  
**Answer:** No. The application must receive valid initial credentials from an authorized source; transforming data cannot fix a revoked credential.

By separating **fetch data → transform → send login → use token**, you can build and test Spring Vault authentication much more cleanly. `AuthenticationSteps` expresses the token-acquisition logic, the executor runs that logic, and `SessionManager` plus Vault policies ensure the session is used properly across the Java application's lifecycle.

### References

- [Spring Vault – Authentication Methods / Authentication Steps](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault API – AuthenticationSteps](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.html)
- [Spring Vault API – AuthenticationSteps.Node](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.Node.html)
- [Spring Vault API – AuthenticationStepsExecutor](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsExecutor.html)
