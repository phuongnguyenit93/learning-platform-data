# Authenticated Session vs. Unauthenticated Callbacks with `VaultTemplate`

Spring Vault lets Java applications access HashiCorp Vault via `VaultTemplate.read()`, `write()`, `delete()`, or `opsFor...` operation groups. Sometimes high-level APIs do not cover every requirement of a specialized endpoint: you may need control over the HTTP method, headers, or custom response handling. In those cases, **`VaultTemplate` callbacks** let you execute HTTP calls using a `RestOperations` instance prepared by the library.

The core focus of this lesson is distinguishing **authenticated session callbacks** (`doWithSession()`) from **unauthenticated callbacks** (`doWithVault()`). Choosing the wrong one can lead to permission errors, false conclusions about Vault health, or the risk of leaking tokens if a request is sent to an untrusted URI.

This lesson belongs to the **VaultTemplate** chapter of the **SPRING_VAULT** module: Java integration with Vault using workload authentication and policies, KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. The material below focuses on callback authentication contexts; examples use KV v2 and the health endpoint for illustration.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the `RestOperationsCallback<T>` callback and the value it returns.
2. Distinguish `doWithSession()` from `doWithVault()` regarding tokens, endpoints, and ACL checks.
3. Construct safe Vault API URIs, perform HTTP calls from Java, and process responses.
4. Understand why callbacks are not transactions, do not guarantee an immutable token, and do not manage secret leases.
5. Test with-session/without-session cases, HTTP statuses, missing permissions, and the risk of sending tokens to untrusted hosts.

## 1. How Do Callbacks Differ from Standard `read()` and `write()`?

With the high-level API, a KV v2 read call might look like:

```java
VaultResponse response =
        vaultTemplate.read("secret/data/app/service");
```

The argument `"secret/data/app/service"` is a **relative API path**. With a specialized facade, the application can also use:

```java
VaultKeyValueOperations kv2 = vaultTemplate.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);
VaultResponseSupport<AppSecret> response =
        kv2.get("app/service", AppSecret.class);
```

Here `"secret"` is the KV v2 mount and `"app/service"` is the **logical key**; the facade handles KV v2's `data` JSON layer. By contrast, a callback gives you an HTTP client to construct the request yourself:

```java
VaultResponse response = vaultTemplate.doWithSession(
        rest -> rest.getForObject(
                vaultApiUri, VaultResponse.class));
```

The lambda form above matches Spring Vault's `RestOperationsCallback<T>`. The callback receives `RestOperations` and can return any Java object matching type `T`. For example, `getForObject(...)` can return `VaultResponse`; `getForEntity(...)` returns `ResponseEntity<T>`; or the callback can return a validated DTO.

Unlike KV facades, a callback is directly responsible for:

- Choosing the HTTP method matching the endpoint's **contract**.
- Choosing the Vault REST API URI, including `/v1/` and the secrets engine path.
- Handling JSON, HTTP status codes, empty bodies, and exceptions.
- Protecting sensitive data across requests, responses, logs, and tracing.

**Prefer high-level APIs** whenever they fully support your business requirement. Callbacks are useful for specialized endpoints or when you need HTTP control not exposed by high-level APIs.

## 2. `doWithSession()` vs. `doWithVault()`

| Aspect | `doWithSession(callback)` | `doWithVault(callback)` |
|---|---|---|
| Context | HTTP client attached to the Vault session | HTTP client without using a Vault auth session |
| Token | Uses the token/session mechanism managed by `SessionManager` | Does not automatically attach `SessionManager`'s token |
| Purpose | Call endpoints requiring authentication, e.g., protected KV/Transit/PKI | Call Vault endpoints accessible without a token, e.g., health when permitted |
| ACL Policy | Token must still have capabilities on the exact path | Endpoint must allow unauthenticated access; does not bypass security controls |
| Return value | Type `T` returned by the callback | Same |
| Common mistake | Thinking the callback is a transaction or can take arbitrary URLs | Thinking unauthenticated calls still have permission to read secrets |
| Specific risk | Sending tokens to an untrusted host if the URI is attacker-controlled | Masking 403 errors by treating the endpoint as missing |

**`doWithVault()` is not tokenless admin access.** It simply uses a code path that does not rely on an authenticated session. If an endpoint requires a token, Vault will still reject the request. **`doWithSession()` does not grant permissions automatically either**: Vault enforces the identity's policy on each endpoint.

```mermaid
flowchart TD
    A["Java Application"] --> B["VaultTemplate"]
    B --> C{"Which callback?"}
    C -->|"doWithSession"| D["RestOperations with Vault session"]
    C -->|"doWithVault"| E["RestOperations without Vault session"]
    D --> F["Vault authenticates token and checks policy"]
    E --> G["Vault evaluates unauthenticated access"]
    F --> H["HTTP response or exception"]
    G --> H
```

### "Session" Does Not Mean a Brand-New Login Every Time

Spring Vault uses `SessionManager` to supply token context according to the configured authentication method, such as Kubernetes Auth or AppRole. When an authenticated callback makes a request, the client uses that authentication mechanism; the developer **does not manually add the `X-Vault-Token` header**.

However, calling `doWithSession()` does not guarantee a new token is created each time, that a single TCP connection is used, or that the token stays unchanged across a long sequence of operations. Tokens can expire, be revoked, or be refreshed according to `SessionManager` configuration. A token is neither a dynamic secret lease nor a KV v2 version.

## 3. Choosing a Callback by Endpoint Type

| Need | Recommended Choice | Notes |
|---|---|---|
| Routine KV read/write/delete | `opsForKeyValue(..., KV_1/KV_2)` | Fewer path, body, and JSON wrapper mistakes |
| Transit encryption/decryption | `opsForTransit(mount)` | Uses encryption key name, not a KV path |
| PKI certificate issuance | `opsForPki(mount)` if supported | Must protect private keys and certificate details |
| Authenticated Vault API without a suitable facade | `doWithSession()` | Control method, URI, and schema manually |
| Public health endpoint | `doWithVault()` | No session token needed if deployment permits |
| Token/system operations with high-level APIs | `opsForToken()` / `opsForSys()` | Do not default to raw HTTP callbacks |
| Leased dynamic database credentials | Matching API and lease management | Callbacks do not replace renew/revoke |

Callback semantics depend on the **actual API**. For instance, `GET /v1/sys/health` may be accessible without a token under default configuration, yet a reverse proxy, firewall, or deployment policy might block it. Never infer an endpoint is public simply because it uses HTTP GET.

## 4. Callback URIs Must Come from Trusted Sources

An easy-to-make mistake involves path differences:

```text
VaultTemplate.read(...)                 : secret/data/app/service
VaultKeyValueOperations.get(...)        : app/service
RestOperations callback with full URI   : https://vault.example.invalid:8200/v1/secret/data/app/service
```

With `RestOperations`, using an **absolute URI** built from a managed base URL avoids HTTP client resolution pitfalls:

```java
import java.net.URI;

URI apiBase = URI.create(
        "https://vault.example.invalid:8200/v1/");

URI secretUri = apiBase.resolve("secret/data/app/service");
URI healthUri = apiBase.resolve("sys/health");
```

`URI.resolve()` requires the `/v1/` base to end with `/` to append relative paths properly. If your deployment uses a reverse proxy or path prefix, configure the URI to match the real architecture and verify via integration tests.

**Security warning:** An authenticated callback can attach the workload's token to the request. Passing user-supplied URIs or URIs taken from unvalidated external responses risks sending the token to a different host. Never use callbacks as a general-purpose HTTP proxy. The base URI must come from trusted configuration, point to the exact Vault origin used by `VaultTemplate`, use HTTPS with certificate verification, and restrict HTTP redirects so credentials never leave the trusted origin.

## 5. Session Callback: Reading KV v2 over HTTP

Suppose Vault has mount `secret` (KV v2), logical key `app/service`, and a read-allowing policy. The corresponding endpoint is:

```http
GET /v1/secret/data/app/service
```

The following snippet illustrates `doWithSession()` and manual unwrapping of `data`. In production applications that only read KV, prefer `opsForKeyValue("secret", KV_2)`.

```java
import java.net.URI;
import java.util.Map;

import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public class AuthenticatedCallbackExample {

    private final VaultTemplate vaultTemplate;
    private final URI apiBase;

    public AuthenticatedCallbackExample(
            VaultTemplate vaultTemplate, URI apiBase) {
        this.vaultTemplate = vaultTemplate;
        this.apiBase = apiBase;
    }

    public String readServiceName() {
        URI uri = apiBase.resolve("secret/data/app/service");

        VaultResponse response = vaultTemplate.doWithSession(
                rest -> rest.getForObject(uri, VaultResponse.class));

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "KV v2 returned no usable data");
        }

        // KV v2: response.data.data is the secret content.
        Object rawData = response.getData().get("data");
        if (!(rawData instanceof Map<?, ?> fields)) {
            throw new IllegalStateException(
                    "KV v2 response has invalid data structure");
        }

        Object rawName = fields.get("service_name");
        if (!(rawName instanceof String name) || name.isBlank()) {
            throw new IllegalStateException(
                    "Missing valid service_name field");
        }
        return name;
    }
}
```

Key takeaways:

1. `apiBase` must be a trusted URI matching the Vault endpoint used by `VaultTemplate`.
2. The callback receives `RestOperations`; the client executes within the managed authenticated session.
3. Vault checks the `read` capability on `secret/data/app/service`.
4. KV v2 JSON has two `data` layers, so validate types before reading fields.
5. Never log the entire `VaultResponse`, as it may contain passwords or other secrets.

### Need Specific HTTP Methods or Headers? Use `exchange()`

```java
import java.net.URI;

import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;
import org.springframework.vault.support.VaultResponse;

URI uri = apiBase.resolve("secret/data/app/service");

ResponseEntity<VaultResponse> response =
        vaultTemplate.doWithSession(rest -> rest.exchange(
                uri,
                HttpMethod.GET,
                HttpEntity.EMPTY,
                VaultResponse.class));
```

For POST, construct an `HttpEntity<Map<String,Object>>` with a JSON body and appropriate `Content-Type`. **Do not** manually attach `X-Vault-Token` inside an authenticated callback. When calling a specialized endpoint, verify the HTTP method, body format, and response type supported by Vault rather than treating `exchange()` as automatic contract discovery.

## 6. Unauthenticated Callback: Vault Health Status

`doWithVault()` suits endpoints that the environment allows accessing **without a token**, such as `sys/health`.

```java
import java.net.URI;

import org.springframework.vault.core.VaultTemplate;

public class HealthCallbackExample {

    private final VaultTemplate vaultTemplate;
    private final URI apiBase;

    public HealthCallbackExample(
            VaultTemplate vaultTemplate, URI apiBase) {
        this.vaultTemplate = vaultTemplate;
        this.apiBase = apiBase;
    }

    public String getHealthResponse() {
        URI uri = apiBase.resolve("sys/health");

        return vaultTemplate.doWithVault(
                rest -> rest.getForObject(uri, String.class));
    }
}
```

This is an API call illustration, **not a complete production health indicator**. Vault health can report active, standby, sealed, or uninitialized states using different HTTP status codes. Some **non-2xx** codes cause `RestOperations`'s error handler to throw an exception before returning a body.

Distinguish clearly:

- An HTTP 200 from health with valid JSON does not prove the workload has permission to read KV secrets.
- HTTP 429/472/473/501/503 from health may reflect Vault cluster state or access configuration; do not assume it means an invalid token.
- Unauthenticated health endpoints remain subject to network rules, TLS, reverse proxies, and deployment policies.
- Do not expose raw cluster status verbatim on your application's public endpoints if it contains sensitive operational details.

For production health probes, interpret the endpoint's HTTP statuses and configure active/standby/sealed checks to match monitoring goals rather than treating any non-empty `getForObject()` string as healthy.

## 7. Java Service Intentionally Combining Both Callbacks

The example below uses Java 17+ and Spring; `VaultTemplate` is preconfigured with HTTPS, certificate validation, and workload authentication. To avoid accepting untrusted URIs at runtime, the base URL is injected from **operational configuration**.

```java
import java.net.URI;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class VaultCallbackGateway {

    private final VaultTemplate vaultTemplate;
    private final URI apiBase;

    public VaultCallbackGateway(
            VaultTemplate vaultTemplate,
            @Value("${app.vault.api-base-uri}") String apiBaseUri) {
        this.vaultTemplate = vaultTemplate;

        URI candidate = URI.create(apiBaseUri);
        if (!"https".equalsIgnoreCase(candidate.getScheme())
                || candidate.getHost() == null
                || candidate.getPath() == null
                || !candidate.getPath().endsWith("/v1/")
                || candidate.getRawQuery() != null
                || candidate.getRawFragment() != null) {
            throw new IllegalArgumentException(
                    "Invalid Vault API base URI configuration");
        }
        // Configuration must match VaultTemplate's trusted Vault origin.
        this.apiBase = candidate;
    }

    // Endpoint requiring no session token, if permitted.
    public String publicHealthDocument() {
        URI uri = apiBase.resolve("sys/health");
        return vaultTemplate.doWithVault(
                rest -> rest.getForObject(uri, String.class));
    }

    // Endpoint requiring authentication and ACL.
    public String authenticatedServiceName() {
        URI uri = apiBase.resolve("secret/data/app/service");

        VaultResponse result = vaultTemplate.doWithSession(
                rest -> rest.getForObject(uri, VaultResponse.class));

        if (result == null || result.getData() == null) {
            throw new IllegalStateException("KV v2 missing data");
        }

        Object payload = result.getData().get("data");
        if (!(payload instanceof Map<?, ?> fields)) {
            throw new IllegalStateException(
                    "KV v2 missing data.data structure");
        }

        Object value = fields.get("service_name");
        if (!(value instanceof String name) || name.isBlank()) {
            throw new IllegalStateException(
                    "KV v2 missing service_name");
        }
        return name;
    }
}
```

Example dummy configuration:

```properties
# Trusted deployment configuration; not a real live address.
app.vault.api-base-uri=https://vault.example.invalid:8200/v1/
```

**Limitation:** Constructor validation checks HTTPS, host presence, and the `/v1/` format, yet **is not enough by itself to prove the origin matches** the underlying client. At deployment, bind the configured address to an approved `VaultEndpoint` or a dedicated allowlist. Never accept `apiBaseUri` from end-user requests. Authenticated callbacks especially require strict redirect and host controls.

`publicHealthDocument()` returns the raw health body to illustrate the API and should not be exposed verbatim on a public REST endpoint if observability policy requires redacting details. `authenticatedServiceName()` returns only the validated field; in real applications, restrict where secret data can flow.

## 8. Callbacks Are Neither Transactions Nor Lease Managers

A single callback can perform multiple requests:

```java
VaultResponse result = vaultTemplate.doWithSession(rest -> {
    VaultResponse first = rest.getForObject(
            firstUri, VaultResponse.class);

    VaultResponse second = rest.getForObject(
            secondUri, VaultResponse.class);

    return second;
});
```

These two requests **do not form an atomic transaction**. One request can succeed and the next fail; there is no automatic rollback. Between requests, another workload could write a new KV v2 version, a token could expire, or Vault state could change.

| Concept | What It Means | What It Does Not Mean |
|---|---|---|
| `doWithSession()` | Execute HTTP within a Vault session context | Transaction or lock |
| `SessionManager` | Manages the client's token/session | Renewing all dynamic secret leases |
| KV v2 CAS | Checks version on write | Making arbitrary callback requests atomic |
| Dynamic secret lease | Lifetime and state of a Vault-issued secret | Equivalent to token TTL |
| Token TTL | Validity of the current identity/token | Age of a KV key or version |

When KV operations face concurrent writers, use **CAS** and resolve conflicts at the business layer. When an application uses dynamic database credentials, use proper lease/rotation management (such as `SecretLeaseContainer` when needed). A `doWithSession()` callback does not track, renew, or revoke those credentials automatically.

## 9. Policies and Error Classification

To read the KV v2 key in the `doWithSession()` example, the workload needs a minimal policy:

```hcl
path "secret/data/app/service" {
  capabilities = ["read"]
}
```

Tokens are issued per workload identity such as Kubernetes Auth or AppRole. Having a token does not guarantee permissions: `read` on `secret/data/app/service` is separate from `list` on `secret/metadata/app` and from `update` on Transit/PKI.

For `doWithVault()`, never grant administrative policies just to turn unauthenticated calls into privileged calls. If an endpoint requires authentication, use the session callback and grant minimal ACLs; if an endpoint is public, review access rules on both Vault and proxies.

| Situation | Possible Symptom | Recommended Handling |
|---|---|---|
| `doWithVault()` calls a protected KV path | Auth/authorization error, typically 403 | Use `doWithSession()` if the task is authorized |
| `doWithSession()` token expired or invalid | Auth/session/token error | Check workload auth and `SessionManager` |
| Valid session token lacking `read` | HTTP 403 | Fix policy path/capability; never use a root token |
| Wrong `/v1/` URI or wrong mount | HTTP 404 or unexpected response | Verify URI, endpoint, and engine version |
| KV v2 missing `data.data` | Malformed schema or no usable secret | Inspect response; prefer KV facade |
| Health returns non-2xx | Error handler may throw exception | Classify health status; do not blame token by default |
| Timeout, TLS, Vault 5xx | Infrastructure exception | Timeouts and bounded retries; monitor latency |
| Callback misparses JSON | `ClassCastException` or validation failure | Check types and fields before use |

**Never use `catch (Exception e) { return null; }` to swallow all errors.** Distinguish `not_found`, `unauthenticated`, `permission_denied`, `invalid_response`, and `unavailable`. Never return tokens, raw responses, or sensitive system details in end-user APIs.

### Controlled Retries

GET requests can use bounded retries for transient network errors. However, if a callback sends a POST to issue a certificate, generate dynamic credentials, or modify a key, the server may have processed the operation before the client timed out; blind retries can trigger duplicate side effects. Callbacks do not automatically make requests idempotent. HTTP 403 permission errors should never be retried indefinitely either.

## 10. Monitoring and Data Protection When Using Callbacks

- Never log raw `RestOperations` requests/responses, `X-Vault-Token` headers, passwords, private keys, sensitive ciphertext, or lease IDs.
- Record only operation categories (`kv2.read`, `sys.health`), latency, HTTP status groups, and normalized error codes; never attach full paths containing tenant/secret names as metric labels.
- If a request ID is needed to correlate with Vault audit logs, store it only in access-controlled internal systems.
- Verify TLS certificates, restrict allowed hosts and redirects; never disable TLS verification to bypass errors.
- Set appropriate connect/read timeouts; never hold a synchronous callback open indefinitely or scan all of Vault in an unbounded loop.
- Separate health-monitoring permissions from secret-reading permissions if your security model requires it.

## 11. Hands-On Practice and Integration Testing

Use an **isolated test Vault**. Assuming the KV v2 mount `secret` exists or is created in your test environment, store a key with dummy values:

```bash
# Enable mount only if secret does not already exist.
vault secrets enable -path=secret -version=2 kv

# Demo secret; never use real credentials.
vault kv put -mount=secret app/service service_name=demo-svc

# Inspect logical key via CLI.
vault kv get -mount=secret app/service
```

Test `doWithSession()` with an identity authorized to read `secret/data/app/service`, then test a token with different permissions and confirm Vault rejects it. Use `doWithVault()` for `sys/health` according to test configuration; next, deliberately call a protected KV endpoint with the unauthenticated callback to observe the difference.

| Scenario | Expected Outcome |
|---|---|
| `doWithSession()`, token has `read` | Reads KV v2 response and unwraps `data.data` |
| `doWithSession()`, token lacks `read` | HTTP 403 is classified rather than treated as an empty secret |
| `doWithVault()` calls valid `sys/health` | Receives health status per endpoint contract |
| `doWithVault()` calls protected KV | Rejected by Vault due to missing authenticated session |
| Health returns non-2xx due to sealed/standby | Classified as health status without assuming broken token |
| URI has wrong base or misses `/v1/` | Validation or integration test catches invalid path |
| Configured URI points to disallowed host | Blocked by allowlist/configuration policy |
| Callback receives response missing `data` | Java handles safely without dereferencing `null` |
| Token expired or connection lost | Classified as auth/infra error; no blind retries |
| Two requests in one callback, second fails | First request is not assumed rolled back |
| Logs/tracing | Contain no tokens, secrets, or raw bodies |

**Unit tests** should cover JSON handling, URI validation, and error classification; **integration tests** require a real Vault server/container or an HTTP test server capable of inspecting headers to verify with-token and without-token behavior. Service mocks cannot prove that callbacks attach headers properly, that Vault enforces ACLs, or that cross-origin URIs are blocked.

## 12. Common Mistakes

**"`doWithSession()` starts a transaction."** No. It runs HTTP calls in an authenticated session context, with no rollback or shared snapshot across multiple requests.

**"`doWithVault()` is a tokenless admin mode."** No. It omits the Vault session; protected endpoints still deny access.

**"Having a token is enough to read any secret."** No. Vault still checks capabilities and API paths for every request.

**"Callbacks allow passing arbitrary URLs."** No. Authenticated callbacks can send credentials to the target URL; always use a trusted Vault origin and never allow end-user control.

**"`RestOperations` understands KV facade logical keys."** No. Callbacks invoke the HTTP API directly and must use Vault endpoint paths such as `secret/data/...` for KV v2 reads.

**"A failed `doWithVault()` health check means the secret is invalid."** No. Health, tokens, and KV data are three independent flows.

**"Callbacks automatically renew dynamic leases."** No. `SessionManager` manages the client token/session; secret leases require their own mechanism.

**"Callbacks automatically redact passwords in logs."** No. Applications must still avoid logging raw requests, responses, and exceptions carrying sensitive data.

## Self-Check Questions

1. When should you use `doWithSession()` instead of `VaultTemplate.read()` or `opsForKeyValue()`?
2. How do `doWithSession()` and `doWithVault()` differ regarding sessions and tokens?
3. Why can you use `doWithVault()` for health checks, yet should not use it to read protected KV secrets?
4. Why do two requests inside a single callback not form a transaction?
5. Why must you never pass a user-supplied URI directly into an authenticated callback?
6. For KV v2, which `data` layers must a raw callback handle?
7. You have a session token yet receive HTTP 403: what factors must you check?
8. Why must integration tests verify headers, origins, and policies rather than mocking data alone?

**Reference Hints:** `doWithSession()` runs an HTTP client within the Vault session managed by `SessionManager`; `doWithVault()` runs an HTTP client without an authenticated session. Callbacks do not grant permissions, do not create transactions, and do not manage secret leases. Choosing the right endpoint, using trusted URIs, enforcing minimal policies, and running real tests are essential when extending Spring Vault with callbacks.
