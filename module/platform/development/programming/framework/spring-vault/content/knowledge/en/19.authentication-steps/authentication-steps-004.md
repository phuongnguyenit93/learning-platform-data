# AuthenticationStepsExecutor for Synchronous Login in Spring Vault

In the **SPRING_VAULT** module, a Java application must authenticate with HashiCorp Vault before it can call `VaultTemplate` to read KV secrets, use Transit encryption, request PKI certificates, or obtain dynamic credentials. For multi-step login flows, Spring Vault lets you describe the steps with **`AuthenticationSteps`** and then execute them with **`AuthenticationStepsExecutor`**. This executor runs **synchronously** and implements the **`ClientAuthentication`** interface, so it can participate in Spring Vault's existing session management mechanism.

This lesson in the **Authentication Steps** chapter focuses on answering: what `AuthenticationStepsExecutor` does, in what order steps execute, how to call `login()`, how to integrate with `SessionManager`, how to choose version-appropriate APIs, and how to handle errors without leaking authentication material. The examples use **AppRole** because it clearly illustrates both building the login payload and sending the request to Vault; the same principles apply to other workload authentication mechanisms supported by Spring Vault.

## 1. Why Does AuthenticationStepsExecutor Exist?

With the traditional API, each Spring Vault authentication method (e.g., `AppRoleAuthentication`, `KubernetesAuthentication`) directly implements `ClientAuthentication.login()`. This works well when you only need to configure a single built-in method.

However, many authentication mechanisms share the same sequence of operations:

1. Obtain initial identity or credentials from the environment, a secret store, or an HTTP source.
2. Transform the data into the payload expected by the Vault login endpoint.
3. Send the login request to the right auth mount.
4. Receive and decode the authentication response to extract the Vault token.
5. Pass the token to session management for subsequent Vault calls.

`AuthenticationSteps` expresses **the operation flow**, while `AuthenticationStepsExecutor` **executes** that flow using blocking HTTP. This enables reusing a single flow definition across different executors while composing steps such as data fetching, `map`, and login.

| Component | Role | Performs HTTP on Construction? |
| --- | --- | --- |
| `AuthenticationSteps` | Defines authentication steps as a functional pipeline. | **No**; only describes the flow. |
| `AuthenticationSteps.Node<T>` | Intermediate step carrying data of type `T`, enabling `map`, `request`, `zipWith`. | Not yet; interpreted only when an executor runs. |
| `AuthenticationStepsExecutor` | Interpreter running the flow **synchronously**, implements `ClientAuthentication`. | Runs when `login()` is called or when the session manager needs a login. |
| `AuthenticationStepsOperator` | Equivalent executor for **reactive** flows. | Triggered when the reactive flow is subscribed to. |
| `SessionManager` | Supplies tokens for `VaultTemplate` calls and manages sessions per implementation. | May request login/renew as needed. |
| `VaultTemplate` | Calls KV, Transit, PKI, and other secret engine APIs using a valid token. | Uses the configured session mechanism. |

**Common misconception:** a line like `AuthenticationSteps.fromSupplier(...)` **does not yet invoke** the supplier or send a request. Only when `AuthenticationStepsExecutor.login()` runs does the executor evaluate the supplier, transform state, and execute the final login step. Therefore, if reading credentials fails, the error surfaces **at login time**, not when creating the steps object.

### 1.1. Activity Diagram

```mermaid
flowchart TD
    A[Application needs Vault token] --> B[ClientAuthentication.login]
    B --> C[AuthenticationStepsExecutor]
    C --> D[Evaluate source: Supplier / Value / HTTP]
    D --> E[Transform data: map / zipWith]
    E --> F[POST Vault auth mount]
    F --> G{Login succeeded?}
    G -->|Yes| H[Extract VaultToken or LoginToken]
    G -->|No| I[VaultLoginException / VaultException]
    H --> J[SessionManager holds and tracks token]
    J --> K[VaultTemplate calls KV / Transit / PKI]
```

This flow only creates a **Vault client token**. It does not grant additional ACL policies on its own. If the token lacks `read` permission on `secret/data/payments/config`, reading KV will still return `403` even though the executor logged in successfully.

## 2. Core APIs to Remember

### 2.1. Initial Step Sources

`AuthenticationSteps` offers several ways to create an initial input source:

| API | Input Data | When to Use |
| --- | --- | --- |
| `AuthenticationSteps.just(VaultToken.of(...))` | An existing token. | Single-step flow using a pre-supplied token; does not call a login endpoint. |
| `AuthenticationSteps.fromValue(value)` | An existing value. | A value that does not need reloading at runtime, e.g., pre-prepared parameters. |
| `AuthenticationSteps.fromSupplier(supplier)` | `Supplier<T>` evaluated when the flow executes. | Fetch fresh role ID/secret ID from a secure source or build payloads for each login. |
| `AuthenticationSteps.fromHttpRequest(request)` | Result of an external HTTP request. | Fetch metadata, identity documents, or credentials from a trusted HTTP source. |
| `AuthenticationSteps.fromVaultRequest(request)` | Result of a request to Vault. | Look up login-supporting data or unwrap using an appropriate initial token. |

Do not call `just(VaultToken.of(...))` with a long-lived token and expect the executor to mint a new token when it expires. The `just` flow only supplies the existing token; re-authentication capability depends on external credential provisioning.

### 2.2. Transforming and Terminating the Flow

A pipeline can use:

- `map(Function<T,R>)`: converts current data to another type, e.g., converting identity claims into a login payload.
- `zipWith(otherSteps)`: combines two independent sources, e.g., role ID and secret ID.
- `request(HttpRequest<R>)`: fetches additional information over HTTP while building state.
- `onNext(Consumer<T>)`: runs a side action as state passes through. Avoid logging sensitive data from state.
- `login("auth/{mount}/login", mount)`: **terminal step**, POSTs current state to the Vault login API.
- `loginAt(mount)`: shortcut building the `auth/<mount>/login` path; available since **Spring Vault 4.1**.
- `login(Function<T, VaultToken>)`: terminal step converting state to a token via a custom function for special cases.

`login(...)` or `loginAt(...)` closes the pipeline definition and returns `AuthenticationSteps`. Once the flow passes a terminal operation, you cannot chain further `map` calls onto the `AuthenticationSteps` object.

### 2.3. Executor Output

Per the current Javadoc:

```java
public class AuthenticationStepsExecutor implements ClientAuthentication {
    @Override
    public VaultToken login() throws VaultException {
        // The executor interprets steps, calls endpoints, and obtains the token.
    }
}
```

The snippet above only illustrates the **method signature**, not the actual implementation source code. In practice:

- `VaultToken` is the general return type of `ClientAuthentication.login()`.
- When Vault actually issues a token via login, Spring Vault may represent the token as a `LoginToken` (a subtype carrying TTL/renewability information).
- When using `AuthenticationSteps.just(VaultToken.of(...))`, the result is the provided token; it does not necessarily carry lifetime metadata.
- If Vault rejects the login or returns an invalid response, the executor may throw `VaultLoginException` or `VaultException`. Calling code should classify errors by root cause and avoid logging bearer tokens.

## 3. Complete Example: Synchronous AppRole Login

The example assumes Vault has the AppRole auth method enabled at mount `approle/`, with an application role carrying minimal policies for KV v2. AppRole login accepts two values:

```json
{
  "role_id": "<ROLE_ID>",
  "secret_id": "<SECRET_ID>"
}
```

The endpoint is:

```http
POST /v1/auth/approle/login
Content-Type: application/json

{
  "role_id": "<ROLE_ID>",
  "secret_id": "<SECRET_ID>"
}
```

**Never use a root token** for AppRole login. `role_id` identifies the role, while `secret_id` is a credential to protect like a password; store and distribute it via secure runtime secrets mechanisms, never hardcoded or committed to Git.

### 3.1. Creating AuthenticationSteps with a Supplier

The sample below uses the **Spring Vault 4.1+** API. `VaultClient` handles requests to Vault; `RestClient` can support external HTTP steps outside Vault in the flow. Endpoint, TLS, timeout, and trust store configuration must be tailored to your deployment environment.

```java
import java.util.Map;
import java.util.function.Supplier;

import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsExecutor;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.support.VaultToken;
import org.springframework.web.client.RestClient;

public final class AppRoleStepsFactory {

    private AppRoleStepsFactory() {
    }

    public static ClientAuthentication create(
            String vaultUrl,
            Supplier<String> roleIdSource,
            Supplier<String> secretIdSource) {

        AuthenticationSteps steps = AuthenticationSteps
                .fromSupplier(() -> Map.of(
                        "role_id", required(roleIdSource.get(), "role_id"),
                        "secret_id", required(secretIdSource.get(), "secret_id")))
                .login("auth/{mount}/login", "approle");

        // For HTTP calls to Vault, with a valid HTTPS endpoint.
        VaultClient vaultClient = VaultClient.create(vaultUrl);

        // For external HTTP sources outside Vault; this simple AppRole flow
        // does not need external HTTP, but the 4.1 constructor accepts both clients.
        RestClient externalRestClient = RestClient.create();

        return new AuthenticationStepsExecutor(
                steps, vaultClient, externalRestClient);
    }

    private static String required(String value, String name) {
        if (value == null || value.isBlank()) {
            // Only name the field; never log credential values.
            throw new IllegalStateException("Missing field: " + name);
        }
        return value;
    }

    // Illustrates a manual login call in testing.
    public static void example(String vaultUrl) {
        ClientAuthentication authentication = create(
                vaultUrl,
                () -> System.getenv("VAULT_ROLE_ID"),
                () -> System.getenv("VAULT_SECRET_ID"));

        VaultToken vaultToken = authentication.login();

        // We have a token to call Vault, but must never print vaultToken.
        if (vaultToken == null) {
            throw new IllegalStateException("Did not receive a Vault token");
        }
    }
}
```

Key points from the code:

1. `fromSupplier(...)` only **registers** how to prepare the payload. Every time the executor performs a login, the supplier invokes the two credential sources anew.
2. `Map.of(...)` uses the exact keys `role_id` and `secret_id` per the Vault API; both values must be non-`null`.
3. `login("auth/{mount}/login", "approle")` creates the POST request for the `approle` auth mount. If the mount is renamed, you must use the exact mount name.
4. `VaultClient.create(vaultUrl)` configures the Vault endpoint for the new API. In production, you must add appropriate TLS, namespace, proxy, timeout, and trust store settings; never use unencrypted HTTP.
5. `AuthenticationStepsExecutor` is returned as `ClientAuthentication` because the class implements that interface.
6. `authentication.login()` runs synchronously; the calling thread waits until login completes or fails. For business Java APIs, let `SessionManager` invoke login rather than calling it manually on every request.

Using environment variables above is only for illustrating the flow. For production workloads, prefer a secret manager, workload identity, response wrapping, or an appropriate secure mechanism; environment variables still carry exposure risks if host configuration and access permissions are not tightly locked down.

### 3.2. Tracing Execution Order in the Example

```text
At create(...) time:
    - Declares Supplier -> Map -> login("auth/{mount}/login", "approle")
    - Creates VaultClient and RestClient
    - Creates AuthenticationStepsExecutor
    - No requests sent and no token generated yet

At executor.login() time:
    1. Calls roleIdSource.get()
    2. Calls secretIdSource.get()
    3. Validates inputs, builds role_id/secret_id Map
    4. POSTs to auth/approle/login
    5. Processes Vault response and extracts VaultToken / LoginToken
    6. Returns the token or throws an exception
```

Because the supplier runs at login time, if `roleIdSource` reads a dynamic source, it can retrieve updated values after credentials are rotated. If you use `fromValue(...)` with a static value, the pipeline reuses the value provided at construction time.

**Note:** Rebuilding the `AuthenticationSteps` object for every Vault request is unnecessary. Authentication runs on the session lifecycle, while KV/Transit/PKI reads normally reuse the current token via the session manager.

### 3.3. Using the loginAt Shortcut in Spring Vault 4.1+

If you are on version **4.1+** and the login endpoint follows the standard `auth/<mount>/login` shape, you can replace the terminal line with:

```java
AuthenticationSteps steps = AuthenticationSteps
        .fromSupplier(() -> Map.of(
                "role_id", roleIdSource.get(),
                "secret_id", secretIdSource.get()))
        .loginAt("approle");
```

`loginAt("approle")` and `login("auth/{mount}/login", "approle")` both target the standard AppRole login path. If an auth method uses a non-standard endpoint, use the appropriate `login(uriTemplate, vars...)`. Do not arbitrarily prepend `/v1` to the mount name because the client handles the API prefix when calling Vault.

## 4. Leveraging Built-in Auth Method Factories

Spring Vault already provides `AppRoleAuthentication.createAuthenticationSteps(options)`. When you do not need to build the payload manually, using the factory reuses the framework's AppRole logic, especially for pulling or unwrapping `RoleId`/`SecretId`.

Example:

```java
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsExecutor;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultClient;
import org.springframework.web.client.RestClient;

// roleId/secretId come from a securely configured secret source.
AppRoleAuthenticationOptions options = AppRoleAuthenticationOptions.builder()
        .roleId(RoleId.provided(roleId))
        .secretId(SecretId.provided(secretId))
        .build();

AuthenticationSteps steps =
        AppRoleAuthentication.createAuthenticationSteps(options);

VaultClient vaultClient = VaultClient.create(vaultUrl);
RestClient externalClient = RestClient.create();

ClientAuthentication authentication =
        new AuthenticationStepsExecutor(steps, vaultClient, externalClient);

// In a lab environment, a manual login call:
authentication.login();
```

The AppRole factory can handle more credential provisioning modes than two pre-supplied strings, such as `SecretId.wrapped(...)` or `SecretId.pull(...)` when fully configured. In those scenarios, the executor may run extra requests to unwrap/pull credentials before calling login.

| How Steps Are Built | Advantages | Caveats |
| --- | --- | --- |
| Custom `fromSupplier(...).login(...)` | Easy to inspect every step; fits custom flows or learning. | You are responsible for exact endpoint/payload formatting and protecting credentials. |
| `AppRoleAuthentication.createAuthenticationSteps(options)` | Reuses Spring Vault's AppRole logic, including RoleId/SecretId provisioning modes. | Must understand AppRole options and initial token requirements for pull/wrapped modes. |
| Using `new AppRoleAuthentication(options, vaultClient)` directly | Concise if you only need synchronous AppRole without wiring the executor manually. | Less flexible when reusing a single pipeline with a reactive executor. |

Do not implement manual unwrap or pull logic just to have "more steps" when the factory already supports that capability.

## 5. Constructors Change Across Spring Vault Versions

The `AuthenticationStepsExecutor` API has evolved over time. When upgrading, check the Javadoc for the exact version used in your project:

| Spring Vault | Illustrative Constructor | Notes |
| --- | --- | --- |
| **2.x–3.x** | `AuthenticationStepsExecutor(steps, RestOperations)` | Synchronous API based on Spring `RestOperations`, usually `RestTemplate`. |
| **4.0** | `AuthenticationStepsExecutor(steps, RestClient)` | Supports Spring Framework `RestClient`. |
| **4.1+** | `AuthenticationStepsExecutor(steps, VaultClient, RestClient)` | Explicit API separating Vault and external HTTP. The `RestOperations` constructor is deprecated as of 4.1. |

For example, if a project uses **Spring Vault 3.x** and already has a `RestOperations` configured to call Vault (including base URL, HTTPS, and required client settings), the executor is constructed as:

```java
// Only for Spring Vault 3.x or branches supporting the older API.
// restOperations must be configured with the right endpoint and message converters.
AuthenticationSteps steps = AppRoleAuthentication.createAuthenticationSteps(options);
ClientAuthentication authentication =
        new AuthenticationStepsExecutor(steps, restOperations);
```

With 4.1+, use `VaultClient` for Vault requests and `RestClient` for external HTTP outside Vault. Do not mix a constructor from another version's example and conclude the code is broken when your IDE reports a missing signature.

For flows that only call Vault, passing `RestClient.create()` as the external client suffices to demonstrate the concept. If there is a `fromHttpRequest(...)` step accessing an identity endpoint, configure a dedicated `RestClient` for that endpoint, including TLS, timeouts, redirect policies, and appropriate credentials. Never automatically send the **Vault token** to external HTTP endpoints outside Vault.

## 6. Synchronous Mechanism and Differences from Reactive

`AuthenticationStepsExecutor.login()` is a **synchronous call**:

- The calling thread must wait for credential reading, HTTP requests, and Vault login to finish.
- On network errors, Vault errors, or programming errors in supplier/`map`, an exception is thrown on the calling thread.
- Suitable for applications using synchronous `VaultTemplate`, startup routines, batch jobs, or worker threads dedicated to blocking I/O.
- If invoked on the Reactor/WebFlux event loop, blocking operations can degrade request throughput. Never call `login()` directly on the event loop.

Spring Vault provides the reactive executor `AuthenticationStepsOperator` using the same `AuthenticationSteps` model, but returning tokens reactively. When running reactively, use the corresponding clients and proper configuration rather than forcing a blocking executor to appear non-blocking by wrapping the result in `Mono.just(...)`.

```mermaid
flowchart LR
    A[AuthenticationSteps] --> B[AuthenticationStepsExecutor]
    A --> C[AuthenticationStepsOperator]
    B --> D[ClientAuthentication.login]
    D --> E[Synchronous VaultToken]
    C --> F[Reactive token flow]
    E --> G[VaultTemplate / SessionManager]
    F --> H[Reactive Vault APIs]
```

**Do not infer that every authentication method has full reactive AuthenticationSteps support.** Some mechanisms rely on cloud-specific SDKs and may only support synchronous authentication in certain Spring Vault versions. Always verify support for your specific auth method.

## 7. Integrating with SessionManager and VaultTemplate

Once the executor returns a `VaultToken`, the application needs a mechanism to attach the token to Vault calls. Spring Vault uses `SessionManager` to supply a currently valid token to `VaultTemplate`.

The standard flow should be:

```text
ClientAuthentication (AuthenticationStepsExecutor)
    |
    v
SessionManager manages Vault token
    |
    v
VaultTemplate reads/writes KV, Transit, PKI...
```

Example method providing `ClientAuthentication` in a Spring Vault configuration:

```java
// In Spring Vault configuration with vaultUrl, RoleId source, and SecretId source available.
// Spring Vault 4.1+ example.
@Override
public ClientAuthentication clientAuthentication() {
    return AppRoleStepsFactory.create(
            vaultUrl, roleIdSource, secretIdSource);
}
```

This snippet assumes your configuration extends/implements the appropriate configuration mechanism and declares `vaultUrl`, `roleIdSource`, and `secretIdSource`. Creating `VaultTemplate`/`SessionManager` uses the framework's configuration support; this is an **integration** snippet, not a complete standalone Java class.

When using `LifecycleAwareSessionManager`:

1. When no token is held yet, the session manager calls `ClientAuthentication.login()`; the executor runs the pipeline.
2. Vault returns a token with TTL and renewability attributes (typically as a `LoginToken` when logging in via an auth method).
3. The session manager monitors TTL and can request token renewal when permitted.
4. When the token reaches its renewal limit or is no longer usable, the session manager can re-log in to obtain a new token if the auth method can still supply valid credentials.
5. `VaultTemplate` uses the token supplied by the session manager for corresponding requests.

This explains why **the Supplier may be invoked again** when the session manager has to perform a fresh login. However, renewing an active token **does not mean** re-running the login pipeline; the session manager can call the renewal API without requiring another AppRole login.

### 7.1. LoginToken vs. VaultToken

| Type | Information and Behavior | Practical Impact |
| --- | --- | --- |
| `VaultToken` | Wraps the token string; does not necessarily contain TTL/renewable metadata. | E.g., from `AuthenticationSteps.just(...)` or a pre-supplied token. |
| `LoginToken` | Token issued via login carrying TTL/renewability metadata. | Gives the session manager data to schedule renewal or re-login. |

If using a pre-configured token, `LifecycleAwareSessionManager` may look up TTL metadata via `lookup-self` depending on configuration and token permissions. A **static token** does not turn into re-login credentials on its own, so when it expires you still need a rotation workflow or an appropriate workload authentication method.

Do not manually cache a newly logged-in token in a static variable to share across applications. Tokens are sensitive credentials, and lifecycle management belongs in the session layer.

## 8. Security When Designing Authentication Steps

A pipeline may pass through multiple intermediate values: cloud JWTs, role IDs, secret IDs, initial tokens used for unwrapping, and metadata endpoint responses. Protect them at every step.

| Risk | Prevention |
| --- | --- |
| Logging the full login payload `Map` in `map` or `onNext`. | Never log state containing `secret_id`, JWTs, bearer tokens, or HTTP headers. |
| Reading role ID/secret ID from a committed secret file. | Use a proper secrets distribution mechanism with least-privilege access permissions. |
| Using HTTP URLs instead of HTTPS. | Verify TLS and CA/trust store; never disable certificate verification. |
| Sending the Vault token to an external HTTP endpoint via `fromHttpRequest`. | Use a separate `RestClient`, attaching only the credentials required for each target. |
| Hardcoding Vault login mounts or wrong namespaces. | Configure endpoint/mount/namespace explicitly and validate before deploy. |
| Minting a new token on every secret read. | Use `SessionManager` to manage the session and re-authenticate only when needed. |
| Using a root token for testing. | Create an auth role and minimal Vault policy representing the real workload. |
| Retrying infinitely on 403 denials. | Classify permission/credential errors; only do bounded retries for transient errors. |

If an auth method requires response wrapping, ensure the wrapping token is **unwrapped only once** and protected just like any credential. With AppRole pull mode, the token used to fetch the SecretID must also have tightly scoped permissions and never be logged.

## 9. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `login()` returns 403 `permission denied` | Wrong role ID/secret ID, invalid role, expired secret ID, missing pull/unwrap permissions, or wrong login path. | Isolate which step failed; check auth mount and credentials in the test environment. |
| `404` at `auth/approle/login` | Auth method not enabled at that mount or wrong path. | Verify the actual auth mount; do not double-prepend `/v1`. |
| `login()` does not run the supplier as expected | Only constructed `AuthenticationSteps`, or used `fromValue` instead of `fromSupplier`. | Review pipeline execution timing. |
| `Map.of(...)` throws `NullPointerException` | A credential source returned null. | Validate inputs and fail fast; never put null/secret values into error messages. |
| `RestClient` cannot connect to Vault | Missing endpoint/base URL, wrong DNS/TLS/proxy. | Use version-appropriate `VaultClient` and verify network and CA settings. |
| IDE reports constructor does not exist | Using a 4.1 example in a 3.x project, or vice versa. | Cross-check dependency version and matching constructor Javadoc. |
| Login succeeds, but KV read gets 403 | Vault token lacks `read` on the actual KV v2 path. | Inspect policy on `secret/data/<path>` and token capabilities. |
| Token expires, session fails to re-login | `ClientAuthentication` no longer provides valid credentials or session manager is misconfigured. | Check workload identity/AppRole SecretID rotation and token lifecycle. |
| 429/5xx/network errors | Vault overloaded or HTTP dependency unavailable. | Clear timeouts, bounded retries with backoff, monitoring. |

Spring Vault may throw `VaultLoginException`/`VaultException` on Vault errors. Additionally, suppliers or HTTP clients may raise other runtime exceptions when retrieving metadata/credentials. Never handle exceptions by falling back to a root token or overly broad backup credentials.

### 9.1. Example Application-Level Error Handling

```java
import org.springframework.vault.VaultException;
import org.springframework.vault.authentication.ClientAuthentication;

// auth is a ClientAuthentication backed by AuthenticationStepsExecutor.
try {
    authentication.login();
} catch (VaultException ex) {
    // Log error category / request correlation per observability policy.
    // Avoid logging the full request body or token.
    throw new IllegalStateException("Vault login failed", ex);
}
```

This example illustrates handling at the boundary of a manual login flow. In production, when a session manager manages login/re-login, handle and monitor errors at the session lifecycle level rather than calling `login()` independently in every service method. When logging exceptions from HTTP libraries, configure redaction so secrets never appear in logs or APM.

## 10. Meaningful Integration Testing

Use Vault in a test environment (an isolated Vault dev server or Testcontainers) with a dedicated AppRole and a policy granting read access to only a single secret. Never use a root token as the application's authentication credential.

Your test suite should focus on **behavior**:

1. **Successful login:** build `AuthenticationSteps` with valid role ID and secret ID; `executor.login()` returns a valid token. Do not print the token.
2. **Invalid SecretID:** supplier returns an invalid secret ID; login fails with an appropriate error and returns no token.
3. **Wrong mount:** replace `approle` with a non-existent mount; the login request fails, proving the path is an active part of the flow.
4. **Supplier executes at login time:** use a counting supplier in the test; building steps/executor does not invoke the supplier; after `login()` runs, the counter increments. No need to assert unrelated internal request counts.
5. **Least privilege:** the logged-in token can read `secret/data/payments/config` if allowed by policy; calling an unauthorized endpoint returns 403.
6. **Re-authentication:** issue a short-TTL token, configure a session manager, and verify the system can acquire a new token when needed via the auth method rather than mutating a string token variable by hand.
7. **Network/timeout errors:** simulate Vault unavailability and verify the application detects the auth failure, handles it within bounds, and leaks no credentials.

### 10.1. Input/Expectation Matrix

| Case | Role ID | Secret ID | Endpoint | Expected Outcome |
| --- | --- | --- | --- | --- |
| Valid | Valid | Valid | `auth/approle/login` | Login succeeds, Vault token returned. |
| Wrong Secret ID | Valid | Invalid | `auth/approle/login` | Login rejected. |
| Wrong mount | Valid | Valid | `auth/not-configured/login` | Endpoint 404 or corresponding error. |
| Missing Secret ID when role requires it | Valid | Empty/null | `auth/approle/login` | Fails fast or Vault rejects per design. |
| Token with read-only policy | Valid | Valid | Valid login | KV read allowed, KV update denied. |
| Vault timeout | Valid | Valid | Valid login, Vault unresponsive | Login fails with timeout; never bypasses authentication. |

In a lab, revoke test tokens and SecretIDs after use. If testing token renewal, separate **login pipeline** tests from **session manager renewal** tests, because renewal does not necessarily re-invoke the supplier.

## 11. Self-Check Exercises

**Q1.** An application calls `AuthenticationSteps.fromSupplier(...)`, immediately checks logs, and sees no HTTP request. Is the pipeline broken?

**Answer:** No. The flow was only declared; the supplier and HTTP requests run only when an executor executes them, such as `AuthenticationStepsExecutor.login()`.

**Q2.** You have an AppRole `AuthenticationSteps` and want to use it synchronously with `VaultTemplate`. Which executor should you choose?

**Answer:** `AuthenticationStepsExecutor`, because it implements `ClientAuthentication`. Use the result as a `ClientAuthentication` in the appropriate session configuration so `VaultTemplate` receives Vault tokens managed by the session manager.

**Q3.** `login()` returns a `VaultToken`. Can you log the token value for debugging?

**Answer:** No. It is a bearer credential. Log only success/failure status, auth method type, duration, and safely redacted error codes.

**Q4.** A project uses Spring Vault 3.2, and the IDE cannot find the `AuthenticationStepsExecutor(steps, vaultClient, restClient)` constructor. How do you fix this?

**Answer:** That three-argument constructor was introduced in Spring Vault 4.1. On 3.x, use the constructor taking a properly configured `RestOperations`, or upgrade the dependency with compatibility testing.

**Q5.** A workload has a working `ClientAuthentication` and logs in successfully, yet the token cannot read KV v2. Did the executor fail to finish logging in?

**Answer:** Not necessarily. The Vault token may have been issued, while its ACL policy lacks the `read` capability on `secret/data/<path>`. Check the policy and actual API path.

**Q6.** Why use `fromSupplier` instead of `fromValue` when the secret ID rotates continuously?

**Answer:** The supplier is evaluated at login time so it can fetch the current secret ID from an appropriate source. `fromValue` captures a value prepared when building the flow, risking stale credentials if the pipeline is reused. Still, ensure the supplier actually loads fresh values and does not cache improperly.

**Q7.** When the session manager renews a Vault token, does it necessarily call `AuthenticationStepsExecutor.login()` again?

**Answer:** No. Renewing an existing token and logging in for a new token are two different operations. The executor is called when **logging in**, not for every renewal.

## 12. Key Takeaways

- `AuthenticationSteps` **describes** the authentication flow; `AuthenticationStepsExecutor` **runs** it synchronously when `login()` is called.
- The executor implements `ClientAuthentication` and returns a `VaultToken`. Login-based auth methods typically yield a `LoginToken` carrying TTL and renewability for session management.
- `fromSupplier` supplies data fetched at execution time; `map` transforms state; `login("auth/{mount}/login", mount)` POSTs to Vault. From 4.1 onward, `loginAt(mount)` is available.
- For Spring Vault 4.1+, the recommended constructor is `AuthenticationStepsExecutor(steps, vaultClient, restClient)`; 2.x–3.x projects use the corresponding `RestOperations` API.
- `SessionManager` keeps token usage stable and handles lifecycle. Never manually invoke login on every secret read.
- Synchronous flows perform blocking I/O; reactive applications need the appropriate reactive executor/mechanism.
- Keep RoleId/SecretID, JWTs, tokens, and HTTP headers confidential; grant minimal Vault ACLs and test with real workload tokens.

Official references to verify APIs by version:

1. [Spring Vault – Authentication Methods and Authentication Steps](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
2. [Spring Vault – AuthenticationStepsExecutor Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsExecutor.html).
3. [Spring Vault – AuthenticationSteps Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.html).
4. [Spring Vault – AuthenticationSteps.Node Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.Node.html).
5. [Spring Vault – AppRoleAuthentication Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthentication.html).
6. [HashiCorp Vault – AppRole auth method](https://developer.hashicorp.com/vault/docs/auth/approle).

By clearly separating **pipeline definition**, **login executor**, and **session manager handling tokens**, Java applications can maintain a structured, testable synchronous authentication flow flexible enough for Vault's workload authentication methods.
