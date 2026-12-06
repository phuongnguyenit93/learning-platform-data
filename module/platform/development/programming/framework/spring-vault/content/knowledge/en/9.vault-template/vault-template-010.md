# Calling Endpoints Without Dedicated Abstractions Using `VaultTemplate`

Spring Vault provides convenient operation groups like `opsForKeyValue()`, `opsForTransit()`, and `opsForPki()`. Even so, HashiCorp Vault includes many system endpoints, advanced capabilities, custom plugins, and newer features for which **the Spring Vault version in your project may lack a dedicated abstraction**. In those cases, a Java application can still access Vault safely via the low-level APIs of **`VaultTemplate`**, provided the developer understands the exact HTTP method, path, request body, response schema, and required permissions.

This lesson belongs to the **VaultTemplate** chapter of the **SPRING_VAULT** module: Java applications accessing HashiCorp Vault via `VaultTemplate`, workload authentication, authorization policies, KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. The focus of this lesson is **calling endpoints without dedicated abstractions** without bypassing Vault API authentication, security, and correctness guarantees.

## Learning Objectives

After completing this lesson, you will be able to:

1. Decide when to use `opsFor...` and when to call an endpoint directly with `VaultTemplate`.
2. Construct the exact relative API path and choose `read()`, `write()`, `delete()`, or `list()` according to the **endpoint's HTTP contract**.
3. Prepare JSON bodies, unwrap `VaultResponse.getData()`, and handle successful responses that return no body.
4. Recognize the limits of low-level APIs, especially when an endpoint needs `PATCH`/`PUT`, raw HTTP responses, or special authentication modes.
5. Write a Java service with validation, minimal permissions, error classification, and integration tests.

## 1. When Do You Need to Call an Endpoint Directly?

Dedicated abstractions encapsulate repetitive details—for example, KV v2 has a `data` JSON layer and `/data/` path, while Transit has cryptographic input/output formats. However, at least four situations require dropping down to the HTTP endpoint level:

- **Vault API is newer than the Spring Vault dependency:** Vault server provides a new feature whose method is not yet present on your client version's facade.
- **Additional endpoints on a known engine:** a specific metadata, configuration, inspection, or administrative operation not exposed by the interface you are using.
- **Custom secrets engines/plugins:** your organization deploys a plugin on a dedicated mount with its own published API paths and JSON schemas.
- **Special request/response control needed:** the endpoint returns a structure outside standard `data`, requires a different HTTP method, custom headers, or special status codes.

Lacking an abstraction does not permit guessing the API. Always rely on the **contract of the Vault server or plugin version actually deployed**, including path, method, data shapes, and ACL capabilities.

| Situation | First Choice | When to Drop to Low-Level API? |
|---|---|---|
| Basic KV v1/v2 | `opsForKeyValue(mount, backend)` | Specialized endpoint or feature not yet supported by facade |
| Transit encrypt/decrypt | `opsForTransit(mount)` | Operation/method unavailable in your facade version |
| PKI certificate operations | `opsForPki(mount)` | Newer PKI endpoint or custom configuration data |
| Tokens and system | `opsForToken()`, `opsForSys()` when suitable | API lacks a matching method or raw response is needed |
| Custom plugin | Plugin API via `VaultTemplate` | Usually requires low-level calls from the start |
| Dynamic secrets | Matching read API or lease mechanism | Endpoint/role lacks a specific abstraction |

**Never assume** `opsFor<Engine>()` exists for every secrets engine. At the same time, do not rewrite all KV/Transit/PKI operations as manual requests just because `VaultTemplate` can make HTTP calls: built-in facades reduce path and serialization bugs.

## 2. Four Common Low-Level Operations

`VaultTemplate` provides operations taking relative paths. The table below summarizes **general intent** and common HTTP semantics; the target endpoint determines which methods are supported.

| Java Call | Typical HTTP Equivalent | Role | Result Type |
|---|---|---|---|
| `read(path)` | `GET /v1/{path}` | Retrieve information from endpoint | `VaultResponse` or `null` |
| `read(path, Type.class)` | `GET /v1/{path}` | Read `data` portion into a Java type | `VaultResponseSupport<Type>` or `null` |
| `write(path, body)` | `POST /v1/{path}` | Send JSON body to endpoint | `VaultResponse` or `null` |
| `delete(path)` | `DELETE /v1/{path}` | Invoke endpoint delete action | `void` or exception |
| `list(path)` | Vault `LIST` / supported list variant | Retrieve child entry names | `List<String>` or `null` |

Examples:

```java
VaultResponse info = vaultTemplate.read("some-mount/object");

VaultResponse result = vaultTemplate.write(
        "some-mount/actions/run",
        Map.of("mode", "check"));

vaultTemplate.delete("some-mount/object");

List<String> names = vaultTemplate.list("some-mount/children");
```

The `some-mount/...` paths are **illustrative placeholders**, not endpoints guaranteed to exist in HashiCorp Vault. Before deploying in an application, replace them with real endpoints on configured mounts and use only methods documented by those endpoints.

### Relative Paths and Logical Keys Are Not the Same

Suppose KV v2 mount is named `secret` and logical key is `app/db`:

```java
// Low-level API: includes mount + mandatory KV v2 /data/ segment.
VaultResponse raw = vaultTemplate.read("secret/data/app/db");

// KV v2 facade: mount is passed when creating the facade,
// while get() takes the logical key.
VaultKeyValueOperations kv2 = vaultTemplate.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);
VaultResponse logical = kv2.get("app/db");
```

This is especially important when switching from a facade to the low-level API: **do not copy `get("app/db")` directly into `read("app/db")`**, and do not pass `secret/data/app/db` into `kv2.get()`. For non-KV endpoints, path rules can differ completely.

### Do Not Add Hostnames or `/v1/` Manually

`VaultTemplate` is already configured with the Vault endpoint and HTTP layer, so `path` is a **relative** string like `"sys/tools/random/16"` or `"my-plugin/actions/check"`. Ordinarily, do not pass `https://vault.example/v1/...` into `read()`/`write()` or prepend another `/v1/`.

When building dynamic paths from external inputs, constrain the mount, prefix, allowed characters, and business authorization; never assemble raw URLs from user input.

## 3. Determine the Exact HTTP Contract Before Calling

Before writing Java code, draft a contract checklist for the endpoint:

| Question | Example to Determine |
|---|---|
| Where is the endpoint mounted? | `sys/tools/random/16`, `secret/metadata/app/db`, or `plugin-name/actions/...` |
| Which HTTP method? | `GET`, `POST`, `DELETE`, `LIST`, or `PATCH` |
| What is the request body structure? | JSON with `input`, `format`, `versions`, `options`, etc. |
| Where does the response put its result? | `data.random_bytes`, `data.metadata`, top-level fields, or no body |
| Which policy is required? | `read`, `update`, `delete`, `list` on the actual path |
| Are there side effects? | Creating secrets, modifying metadata, issuing certificates, revoking leases |
| Is retrying safe? | Depends on idempotency and concurrency conditions |
| Which lifecycle governs the object? | KV version, dynamic lease, token, certificate, or no lease at all |

For example, an endpoint requiring `POST` with a JSON body **cannot** be called properly via `read()` just because "I want to fetch a result". Having output data does not equate to HTTP `GET`; several Vault computation endpoints accept inputs via `POST` and return data to the caller.

```mermaid
flowchart TD
    A["Need to call a Vault API"] --> B{"Dedicated opsFor available?"}
    B -->|"Yes"| C["Prefer matching engine facade"]
    B -->|"No or insufficient"| D["Read endpoint contract"]
    D --> E{"HTTP method?"}
    E -->|"GET"| F["VaultTemplate.read"]
    E -->|"POST"| G["VaultTemplate.write"]
    E -->|"DELETE"| H["VaultTemplate.delete"]
    E -->|"LIST"| I["VaultTemplate.list"]
    E -->|"PATCH / PUT / other method"| J["Appropriate HTTP client/session API"]
    F --> K["Validate response + policy"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L["Validation, safe logging, integration tests"]
```

## 4. Practical Example: Calling `sys/tools/random` via `write()`

Vault has the **`sys/tools/random`** system endpoint to generate random bytes. This example demonstrates calling an endpoint that returns data via **`POST`**, rather than inventing a fictional abstraction. In an environment with proper policies, the request is:

```http
POST /v1/sys/tools/random/16
Content-Type: application/json

{
  "format": "base64"
}
```

A successful response might contain:

```json
{
  "data": {
    "random_bytes": "AAECAwQFBgcICQoLDA0ODw=="
  }
}
```

The Base64 value above is an **illustrative sequence of deterministic bytes**, not real randomness, and must never be used as a security key. In reality, `random_bytes` returned by Vault differs on every request.

### Java Service: Validate Both Request and Response

The example uses Java 17+ and a `VaultTemplate` injected from application configuration. The service only permits requesting exactly **16 bytes** to serve as a nonce in a test flow; it does not accept arbitrary paths from callers and never logs the result.

```java
import java.util.Base64;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class VaultRandomService {

    private static final String ENDPOINT = "sys/tools/random/16";
    private static final int EXPECTED_SIZE = 16;

    private final VaultTemplate vaultTemplate;

    public VaultRandomService(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public byte[] nextNonce() {
        // Endpoint uses POST even though the goal is to receive output.
        VaultResponse response = vaultTemplate.write(
                ENDPOINT,
                Map.of("format", "base64"));

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Vault random endpoint returned no data");
        }

        Object raw = response.getData().get("random_bytes");
        if (!(raw instanceof String encoded) || encoded.isBlank()) {
            throw new IllegalStateException(
                    "Vault random endpoint missing random_bytes");
        }

        final byte[] bytes;
        try {
            bytes = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException ex) {
            // Do not include input Base64 in exceptions or logs.
            throw new IllegalStateException(
                    "Vault random endpoint returned invalid Base64");
        }

        if (bytes.length != EXPECTED_SIZE) {
            throw new IllegalStateException(
                    "Vault random endpoint returned wrong byte count");
        }
        return bytes;
    }
}
```

This service fulfills all three pillars of a low-level endpoint integration:

1. **Right contract:** `POST`, path `sys/tools/random/16`, and body `{"format":"base64"}`.
2. **Right schema:** validates `response`, `data`, `random_bytes`, Base64 decoding, and decoded length; does not treat every 2xx HTTP response as valid data.
3. **Right security boundary:** does not log sensitive output, does not accept arbitrary paths, and does not turn every error into `null`.

In production, determine the exact cryptographic purpose, how generated bytes are consumed, and entropy requirements. If you only need random numbers inside the JVM, `SecureRandom` may be more suitable; the Vault example here illustrates **API integration**, not a claim that every application must call Vault for nonces.

### Corresponding Policy

A `POST` request to this endpoint typically requires the `update` capability on the API path:

```hcl
path "sys/tools/random/16" {
  capabilities = ["update"]
}
```

Never open `sys/*` or grant `sudo` just to use the random endpoint. If your organization has default policies or special restrictions on `sys/tools`, verify the actual policy bound to the workload and audit path before assuming permissions are missing.

## 5. Another Example: Reading KV v2 Metadata via Low-Level Path

A KV facade handles reading/writing logical keys, yet when a task needs to read **key metadata** and your library version does not expose all required attributes, you can call the metadata endpoint directly.

```java
VaultResponse response =
        vaultTemplate.read("secret/metadata/app/database");

if (response == null || response.getData() == null) {
    throw new IllegalStateException(
            "No KV v2 metadata available");
}

Object rawCurrentVersion =
        response.getData().get("current_version");

if (!(rawCurrentVersion instanceof Number number)) {
    throw new IllegalStateException(
            "Metadata missing valid current_version");
}
```

For the KV v2 metadata endpoint, `response.getData()` is **the key's metadata**, not the `username`/`password` secret map. Fields may include `current_version`, `max_versions`, `cas_required`, `versions`, and custom metadata. Verify the exact schema before mapping to a DTO.

Important distinctions:

| Goal | KV v2 API Path | Typical Capability |
|---|---|---|
| Read current version values | `secret/data/app/database` | `read` |
| Read metadata and version history | `secret/metadata/app/database` | `read` |
| List key names under `app` | `secret/metadata/app` | `list` |
| Write secret content | `secret/data/app/database` | `create`/`update` |
| Soft-delete latest version | `secret/data/app/database` | `delete` |

Do not grant metadata read permission just so an application can read a key's secret value. Conversely, if an application **truly** needs history/version/CAS details, define a separate policy for metadata access; never assume `read` on `secret/data/...` automatically includes `secret/metadata/...`.

## 6. When an Endpoint Does Not Fit `read/write/delete/list`

Not every endpoint can be modeled with those four operations. Some endpoints require `PATCH`, `PUT`, special headers, query parameters, raw bodies, or HTTP responses that do not fit `VaultResponse.data`.

Example of a hypothetical endpoint whose contract requires:

```http
PATCH /v1/custom-mount/items/example
Content-Type: application/merge-patch+json

{
  "enabled": true
}
```

This is a **hypothetical endpoint** purely illustrating a `PATCH` request; it is not a built-in Vault API. Calling `vaultTemplate.write("custom-mount/items/example", body)` sends `POST` and **does not automatically switch to `PATCH`**. As a result, your code may receive HTTP 405 or 404, or trigger a different operation if the endpoint multiplexes methods on the same path.

Appropriate approach:

1. Check built-in abstractions/support in your Spring Vault version, including other operation groups or `RestOperations` callback APIs.
2. If a custom HTTP method is required, use the **Vault-session-bound HTTP client** provided by the library (such as `doWithSession(...)` in versions that support it), or a client properly configured with TLS/authentication. Verify exact method names/signatures against your dependency before implementing.
3. For manual HTTP methods, build URIs from the **configured `VaultEndpoint`**; never hardcode hosts, tokens, or construct URLs from untrusted input.
4. Set `HttpMethod`, `Content-Type`, body, and response type per the endpoint's contract; if inspecting raw responses, check both HTTP status codes and JSON.
5. Never use `doWithVault(...)` or an **unauthenticated** HTTP client for protected endpoints just because it can reach the server. Distinguish session callbacks from unauthenticated Vault requests.
6. Reuse timeouts, TLS trust, proxies, observability, and error handling per application policy.

> **Practice rule:** Only use `VaultTemplate.write()` for endpoints whose contract accepts `POST`. Never swap HTTP methods simply because the Java method is named "write", and never rely on `write()` to execute PATCH/PUT.

### Responses That Do Not Follow the `data` Structure

Some endpoints return top-level JSON fields, plain text/binary, `204 No Content`, or critical data in headers. `VaultResponse` is not suitable for **every** HTTP response Vault or a plugin can produce. When using low-level HTTP clients/callbacks:

- Declare the matching response type, such as a custom DTO or `ResponseEntity<byte[]>` if the contract returns binary data.
- Evaluate HTTP 2xx and response body independently: success without a body **does not** mean failure.
- Do not call `response.getData()` if the endpoint has no `data` JSON field.
- Map errors accurately; never treat every 404 as "KV key does not exist".
- Bound response body sizes, timeouts, and logging.

For instance, `sys/health` serves a different purpose and representation from `secret/data/...`. If you need Vault's specific health status codes, use an API/client designed to inspect **HTTP status codes** rather than assuming `VaultResponse.getData()` always carries server health status.

## 7. Operations with Side Effects and Retry Concerns

`POST` endpoints can perform many kinds of actions: generating random bytes, creating/writing secrets, issuing dynamic credentials, issuing PKI certificates, signing data with Transit, changing config, or revoking leases. They are **not uniformly idempotent**.

| Situation | Risk of Uncontrolled Retries | Handling Strategy |
|---|---|---|
| POST generating random bytes | Each retry may generate different output, not the same nonce | Clarify goal; use only the completed call's response |
| POST writing KV v2 | Can create extra versions or cause CAS conflicts | Use CAS or re-read metadata when needed |
| POST issuing a PKI certificate | Can issue extra certificates/serials | Check outcome/audit and issuance workflow before retrying |
| POST creating dynamic credentials | Can allocate extra credentials and leases | Manage issued leases and avoid orphaned resources |
| POST updating a plugin | May have endpoint-dependent side effects | Follow the plugin's idempotency contract |
| DELETE removing latest KV v2 | Retrying after another writer creates a new version may delete the wrong version | Use version-specific APIs when precision matters |

**A timeout after sending a request does not prove Vault failed to process it.** The retry layer must distinguish pure reads, resource creation, CAS-guarded updates, and non-idempotent actions. Never apply one retry policy to all 400, 403, 404, or timeout responses.

If a plugin supports an idempotency key or version condition per its contract, use that exact mechanism; never invent an `Idempotency-Key` header and assume Vault honors it across all endpoints.

## 8. Workload Authorization and Authentication

A successful request requires both a **valid identity** and a **matching policy**. `VaultTemplate` typically uses the application's configured session manager to obtain tokens for requests. For example, Kubernetes Auth/AppRole binds an identity to a workload, while Vault ACLs check capabilities on the **called API path**.

Example of three separated permissions:

```hcl
# Generate random bytes via the specific POST endpoint.
path "sys/tools/random/16" {
  capabilities = ["update"]
}

# Read KV v2 metadata; does not grant reading secret values.
path "secret/metadata/app/database" {
  capabilities = ["read"]
}

# Read KV v2 secret values; does not grant reading metadata.
path "secret/data/app/database" {
  capabilities = ["read"]
}
```

These are **examples of per-task capabilities** and should not necessarily be combined on one workload. Each service should receive only the paths it genuinely needs. For custom plugins, capabilities usually follow HTTP methods and plugin/API rules (GET maps to `read`, POST usually maps to `update` or `create` depending on the endpoint; LIST uses `list`, DELETE uses `delete`). Verify actual policies and paths via audits/tests rather than guessing from Java method names.

**`sudo` is not needed** to casually work around 403 errors. Certain system endpoints have special requirements and must be governed under least privilege. Avoid broad wildcards like `path "sys/*"` or `path "+/*"` because they can expose unintended access.

Authentication lifecycles must also remain separate: the token used by `VaultTemplate` has its own TTL and lifecycle. An endpoint issuing dynamic credentials may return `lease_id`/`lease_duration` for the **issued secret**, not the lifetime of the calling token. KV v2 versioning is independent of both.

## 9. Standardizing Errors and Safe Response Handling

Applications should treat **HTTP status, schema, and business errors** as distinct layers.

| Symptom | Possibility | Recommended Handling |
|---|---|---|
| `response == null` after `write()` | Endpoint succeeded with no body, or client-specific behavior | Rely on contract/exceptions; do not assume failure |
| `response` exists, `data == null` | Endpoint returned no data or unexpected schema | Check endpoint; do not call `getData().get(...)` |
| `data.random_bytes` missing/wrong type | Response violates random contract | Report integration error; never use default values |
| HTTP 400 | Malformed body/field/method/condition | Fix request; typically do not retry unchanged |
| HTTP 403 | Token/policy forbids access | Check identity and ACL path; never escalate privileges |
| HTTP 404 | Mount/route/key does not exist, depending on API | Verify endpoint and path; distinguish from absent KV data |
| HTTP 405 | HTTP method not accepted by endpoint | Check `read/write/delete/list` and contract |
| HTTP 429/5xx | Rate limit or transient outage | Bounded retries/backoff per operation and server guidance |
| Timeout/TLS/network | Request may not have been sent or may already have been processed | Reconcile post-call state when side effects exist |
| Unparseable JSON | Contract, content type, or serializer mismatch | Report schema error; restrict logging raw responses |

Concise response check example:

```java
VaultResponse response = vaultTemplate.write(endpoint, requestBody);

if (response == null || response.getData() == null) {
    throw new IllegalStateException(
            "Endpoint did not return required payload");
}

Object result = response.getData().get("result");
if (!(result instanceof String value) || value.isBlank()) {
    throw new IllegalStateException(
            "Endpoint returned invalid result");
}
```

The snippet above applies **only when the endpoint's contract mandates returning a string `data.result`**. Do not apply this check to endpoints that succeed with no body—such as many configuration/delete calls—or endpoints with a different schema.

### Never Expose Secrets in Logs and Metrics

Track operation name, normalized engine/mount, HTTP status class, latency, error rate, retry count, and correlation ID where appropriate. **Never log** raw tokens, passwords, PKI private keys, Transit plaintext, raw JSON requests/responses, or unnecessary lease IDs. Path names can also reveal tenant details and system structure; mask dynamic names and avoid high-cardinality metric labels.

If `VaultResponse` contains `request_id` or `warnings`, extract details for investigation only after considering data sensitivity. A warning is not necessarily an error; do not branch business logic solely on free-form warning strings.

## 10. Designing Adapters Instead of Scattering Paths Across Code

Low-level APIs are flexible, yet they easily cause path strings and JSON field names to be duplicated across many services. Encapsulate endpoints lacking a facade inside a **small adapter**, defining a clean contract and returning typed values.

```java
import java.util.Base64;
import java.util.Map;

import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Component
public class VaultRandomAdapter {

    private static final String RANDOM_16 = "sys/tools/random/16";
    private final VaultTemplate vaultTemplate;

    public VaultRandomAdapter(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public byte[] generateNonce() {
        VaultResponse response = vaultTemplate.write(
                RANDOM_16, Map.of("format", "base64"));

        if (response == null || response.getData() == null) {
            throw new VaultIntegrationException(
                    "Missing random payload");
        }

        Object raw = response.getData().get("random_bytes");
        if (!(raw instanceof String encoded)) {
            throw new VaultIntegrationException(
                    "Invalid random_bytes schema");
        }

        byte[] result;
        try {
            result = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException ex) {
            throw new VaultIntegrationException(
                    "Random data is not valid Base64");
        }

        if (result.length != 16) {
            throw new VaultIntegrationException(
                    "Invalid random byte size");
        }
        return result;
    }

    public static final class VaultIntegrationException
            extends RuntimeException {
        public VaultIntegrationException(String message) {
            super(message);
        }
    }
}
```

The adapter above targets **one fixed endpoint** with a structured body and easily testable validation. If your application needs to call several endpoints, build dedicated adapters (such as a metadata reader or custom plugin client) rather than a "generic Vault proxy" accepting arbitrary URLs/paths/methods from external HTTP requests.

**Never expose `VaultTemplate` directly in a controller as an open proxy.** If callers can supply arbitrary paths, an application-layer authorization bug can cause the service to use its own token to access another tenant's secrets. Enforce segment validation, business-level authorization checks, and Vault ACLs.

## 11. Hands-On Practice in a Test Environment

The first experiment requires no KV mount or plugin setup—just a test Vault with a policy for the random endpoint. Use a test identity granted the exact permission and verify the response with the Vault CLI:

```bash
# Use only a test Vault and a token with a matching policy.
vault write sys/tools/random/16 format=base64
```

Then invoke `VaultRandomService.nextNonce()` from your Java application to confirm:

- The API path is `sys/tools/random/16` and uses `write()` because the endpoint requires `POST`.
- `response.getData().get("random_bytes")` is a decodable Base64 string.
- The decoded result has exactly 16 bytes.
- No raw random bytes, tokens, or full responses appear in logs.

To test the KV v2 metadata endpoint, run only against a version-2 `secret` mount in an isolated environment:

```bash
# Create mount only if missing; Vault dev may already have secret.
vault secrets enable -path=secret -version=2 kv

# Demo data; never enter real credentials.
vault kv put -mount=secret app/database \
  username=demo_user password=demo-only

# Inspect metadata with CLI.
vault kv metadata get -mount=secret app/database
```

Then use `vaultTemplate.read("secret/metadata/app/database")` to retrieve `data.current_version`. The CLI has its own abstraction, so `vault kv metadata get` takes the mount and logical key; the Java raw API takes the exact metadata path.

In Windows PowerShell, trailing `\` in Bash commands is not PowerShell's line continuation character; use a single-line command or PowerShell-compatible syntax.

### Test Matrix

| Test Case | Result to Verify |
|---|---|
| Valid random endpoint, policy has `update` | Returns `byte[16]`, logs no contents |
| `null` response or `getData() == null` | Reports response error when contract requires a payload |
| `random_bytes` missing, `null`, numeric, or invalid Base64 | Reports safe schema error |
| Random returns wrong byte count | Detected and rejected |
| Token lacks `update` permission | Receives 403 error rather than treating as empty output |
| Wrong endpoint or wrong HTTP method | Receives appropriate 404/405; check contract |
| Read KV v2 metadata on exact path | Extracts `current_version` from metadata map |
| Intentionally query `secret/data/...` for metadata | Test catches path/contract mismatch |
| Plugin returns HTTP 204 success with no body | Adapter follows contract instead of failing merely on `null` |
| Endpoint requires PATCH, `write()` called | Does not assume `POST` substitutes for `PATCH` |
| Timeout after POST with side effects | Does not retry blindly; reconciles state |
| TLS failure or Vault unavailable | Classifies infrastructure error with bounded retries |
| Logs/metrics | Expose no secrets, tokens, lease IDs, or sensitive dynamic paths |

**Unit tests:** mock `VaultTemplate` to test exact paths, bodies, `VaultResponse` structures, and validation, though mocks do not prove the endpoint actually accepts the method or policy. **Integration tests:** use a real test Vault/container and real policies to verify HTTP, serialization, response schemas, auth/ACLs, 403/404 statuses, and with-body/without-body behavior. For custom plugins, deploy the matching plugin/version in the test environment.

## 12. Common Design Pitfalls

**"No `opsFor...` means Spring Vault cannot be used."** False. `VaultTemplate` provides low-level APIs for many endpoints; for specialized methods/responses you can use an HTTP client integrated with the Vault session.

**"`write()` covers every HTTP write operation."** False. `write()` typically sends `POST`; endpoints requiring `PATCH` or `PUT` need a matching invocation mechanism.

**"Endpoints that return output always use `read()`."** False. Some computation endpoints accept inputs via `POST` and return data, such as generating random bytes via `sys/tools/random`.

**"`response != null` proves the data is valid."** False. Validate `data` and individual fields per contract; bodyless endpoints must also be handled explicitly.

**"Passing a logical key to the raw API prepends the mount automatically."** False. `VaultTemplate.read/write` take **relative API paths**; `opsForKeyValue` takes the mount and logical key as separate arguments.

**"Using the application's token is enough; no need to check caller permissions."** False. If caller input determines the path, the service can become a proxy bypassing caller boundaries. Enforce business-layer authorization and least-privilege ACLs.

**"Every POST can be retried on timeout."** False. Vault may have already executed the operation; issuance, dynamic credentials, and config updates have distinct consequences.

**"You can print the full `VaultResponse` to debug."** False. Responses may include passwords, private keys, ciphertext, internal paths, or sensitive metadata.

## Self-Check Questions

1. When should you prefer `opsForKeyValue()` over calling `VaultTemplate.read()` directly?
2. Why is `vaultTemplate.write("sys/tools/random/16", body)` appropriate even though the desired result is random data?
3. For KV v2, how do the paths `secret/data/app/database` and `secret/metadata/app/database` differ in meaning and policy?
4. Why can't you call an endpoint requiring `PATCH` via `write()` and assume Vault understands?
5. Which `null`/malformed-schema cases must be checked when reading `response.getData()`?
6. Why can a successfully authenticated token still receive HTTP 403?
7. How must a timeout after a POST creating dynamic credentials be handled differently from a pure GET?
8. What is the benefit of encapsulating raw endpoints in dedicated adapters instead of letting callers supply arbitrary paths?

**Reference Hints:** When no dedicated abstraction exists, use `VaultTemplate` according to the **endpoint's real contract**: `read` for GET, `write` for POST, `delete` for DELETE, and `list` for LIST. For PATCH/PUT or special responses, use an appropriate HTTP API bound to the Vault session without swapping methods. Always verify path, body, schema, ACL, idempotency, error handling, and log hygiene. This allows Java applications to integrate new Vault features or custom plugins while upholding Spring Vault's safety principles.
