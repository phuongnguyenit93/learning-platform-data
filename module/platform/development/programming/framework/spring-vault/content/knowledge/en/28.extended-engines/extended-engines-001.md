# Using read and write for Engines Without Dedicated APIs in Spring Vault

## 1. The Problem: Vault Has More Engines Than Built-in Convenience APIs

Java applications using **SPRING_VAULT** typically access HashiCorp Vault via `VaultTemplate` to retrieve KV secrets, call Transit, work with PKI, or manage workload authentication. Spring Vault provides dedicated APIs such as `opsForKeyValue(...)`, `opsForTransit(...)`, and `opsForPki(...)` to reduce boilerplate code. However, not every Vault secrets engine, plugin, or new endpoint has a corresponding Java class in the Spring Vault version you are using.

In those cases, the application can still interact with the Vault API using two generic operations:

- **`VaultTemplate.read(path)`**: issues an HTTP **GET** request to the Vault path and returns a `VaultResponse`; suitable for read endpoints that do not require a request body.
- **`VaultTemplate.write(path, body)`**: issues an HTTP **POST** request to the Vault path with a body (typically JSON) and returns a `VaultResponse` if present; suitable for endpoints designed to accept POST.

The key point is that **you must understand the target engine's API contract**: mount name, endpoint, HTTP method, parameters, response structure, access permissions, and side effects. `read`/`write` are authenticated HTTP calls; they do not automatically turn an endpoint into a KV store and do not automatically handle every type of secret or lease.

After this lesson, you will be able to read an engine's documentation, map its endpoints to `VaultTemplate.read/write`, safely inspect the results, and know when to use a dedicated API or a lower-level HTTP callback.

## 2. Choosing the Right Level of Abstraction

| Need | Preferred API | Reason |
| --- | --- | --- |
| Standard KV v1/KV v2 | `opsForKeyValue(mount, backend)` | Understands KV path conventions and versioning structure |
| Transit/PKI supported by Spring Vault | `opsForTransit(...)` / `opsForPki(...)` | Provides objects and operations reflecting the domain semantics |
| Engine or plugin with GET/POST endpoints but no dedicated API | `read(path)` / `write(path, body)` | Calls the HTTP contract directly and receives generic data |
| Endpoints requiring LIST, DELETE | `list(path)` / `delete(path)` when appropriate | GET is not equivalent to LIST; POST is not equivalent to DELETE |
| Endpoints requiring PUT, PATCH, custom headers, or special response handling | Authenticated callbacks such as `doWithSession(...)` or an appropriate Vault HTTP client | `write` always implies POST; the HTTP method cannot be customized |

In application code, you can depend on the `VaultOperations` interface for easier testing. The central implementation class is `VaultTemplate`, which uses the configured connection details and session token management. Typical paths are provided **relative** to the Vault endpoint.

Do not build a separate unauthenticated REST client just because an API lacks a wrapper: `VaultTemplate` lets you reuse the Vault endpoint configuration, TLS, tokens, and authentication/renewal mechanisms suited for your workload.

## 3. From Vault API to Spring Vault Path

Suppose an organization installs **a custom secrets engine/plugin** named `team-engine` at mount `team-engine/`. The plugin documentation specifies:

| Hypothetical Plugin Contract | HTTP method | Request | Response |
| --- | --- | --- | --- |
| `/v1/team-engine/entries/{id}` | GET | No body | JSON containing `data.owner`, `data.enabled` |
| `/v1/team-engine/entries/{id}` | POST | JSON `{"owner":"...","enabled":true}` | May return JSON or 204 No Content |

**This is an illustrative API for a hypothetical plugin, not a built-in Vault endpoint.** To run the example as-is, the environment must have an actual plugin providing those exact two endpoints and contract. When switching to a real engine, replace the mount/path/body according to that engine's documentation.

In `VaultTemplate`, use:

```java
vaultTemplate.read("team-engine/entries/service-a");

vaultTemplate.write(
    "team-engine/entries/service-a",
    Map.of("owner", "platform-team", "enabled", true)
);
```

Do not prepend `/v1/` to the path; Spring Vault automatically uses the configured API endpoint. Do not habitually concatenate the server URL into the path. Spring Vault can also handle absolute URIs in certain cases; **do not allow clients to dictate an absolute URI**, because credentials could be sent to an unintended destination.

### 3.1. Mount, Path, and Namespace Are Three Separate Concepts

- **Mount path**: where the engine is mounted in Vault, such as `team-engine/` or `company/data-tools/`. The mount name is chosen by the administrator and may differ from the engine type name.
- **Endpoint path**: the path segment defined by the engine, for example `entries/service-a`. Do not assume every engine has `/data/`, `/metadata/`, or `/config/` operations like other engines.
- **Vault Enterprise namespace** (if used): the tenant/administrative group context in Vault. Namespaces are usually configured on the client or via headers; they cannot arbitrarily be treated as part of the secret path.

In all cases, verify where the engine is mounted and its API structure. If an engine is mounted at `team/secure-data/`, valid requests may start with `team/secure-data/...`; Java code using the wrong mount will receive a 404 or permission error.

## 4. Reading with VaultTemplate.read()

Generic method:

```java
VaultResponse response =
        vaultTemplate.read("team-engine/entries/service-a");
```

Key characteristics to remember:

1. `read(path)` performs a GET request, suitable for endpoints that do not require a body.
2. The return value is a `VaultResponse`; `response.getData()` is the `Map<String, Object>` of the **`data`** field in the Vault response.
3. If the path does not exist, `read` may return `null` (as described in the Spring Vault API documentation). Always check for `null` before calling `getData()`.
4. JSON inside `data` may contain nested objects, lists, numbers, booleans, and strings; do not cast blindly.
5. Vault metadata such as `lease_id`, `lease_duration`, and `renewable` sit **outside** `data` in standard responses and can be retrieved from `VaultResponse`.

Illustrative response example:

```json
{
  "request_id": "<REQUEST_ID>",
  "lease_id": "",
  "renewable": false,
  "lease_duration": 0,
  "data": {
    "owner": "platform-team",
    "enabled": true
  }
}
```

If an endpoint does not exist, permissions are missing, or a plugin returns an error, these cases do not necessarily yield the same result. **Do not conflate a 403 permission error into "secret not found"**, and do not assume every 404 means the ID was deleted: the mount or route itself may be wrong.

### 4.1. Real-World Engine Read Example: Dynamic Database Credentials

If an administrator has configured the database secrets engine with a `reporting` role, the real endpoint `database/creds/reporting` typically allows fetching dynamic credentials:

```java
VaultResponse response = vaultTemplate.read("database/creds/reporting");
if (response == null || response.getData() == null) {
    throw new IllegalStateException("Vault did not return database credentials");
}

Map<String, Object> data = response.getData();
String username = (String) data.get("username");
String password = (String) data.get("password");

String leaseId = response.getLeaseId();
long leaseDurationSeconds = response.getLeaseDuration();
boolean renewable = response.isRenewable();

// Pass username/password to a secure connection management component;
// do not log credential values.
```

**Note:** This is a **GET that has the effect of generating new credentials** according to the database engine contract, even though the Java method is named `read`. Calling it repeatedly can generate different leases/accounts. Do not use infinite retries or high-frequency polling against this endpoint. Validate `username/password` for null, data types, lease details, and role policies in production code.

## 5. Writing with VaultTemplate.write()

Generic method:

```java
VaultResponse response = vaultTemplate.write(
    "team-engine/entries/service-a",
    Map.of(
        "owner", "platform-team",
        "enabled", true
    )
);
```

`write(path, body)` sends an **HTTP POST** and converts the Java object into a request body matching the configured serializer. `Map` and POJOs can be used to map JSON. Spring Vault does not automatically know whether the plugin expects `owner` or `enabled`; the developer must follow the exact API contract.

**Do not require the response to always be non-`null`**: a write endpoint may return a success status with no body. If the contract expects a server-generated ID, version, or metadata, check the response and required fields; if the endpoint simply returns 204, success is indicated by the request completing without error.

Consider side effects: for some engines, a POST can **create credentials, sign certificates, rotate keys, or delete resources**, rather than performing an ordinary "save a record" operation. The name `write` denotes the HTTP method; the actual domain operation depends entirely on the endpoint.

### 5.1. When Is write Not Appropriate?

If the engine documentation states that an endpoint only accepts PUT or PATCH, `VaultTemplate.write` cannot change the HTTP method. If you need a body with GET, special query parameters, custom headers, or a response outside the standard Vault envelope, you must use an appropriate client/callback and verify the API contract of the Spring Vault version in use.

Do not replace checking the API with "try POST first, and if it fails try GET": that approach can accidentally trigger an operation with side effects.

## 6. Complete Example: Gateway for a Hypothetical Plugin

Suppose the environment has the `team-engine` plugin with the GET/POST contract from section 3, and a `VaultTemplate` bean is already configured through Spring Vault with workload authentication (Kubernetes auth, AppRole, or an organization-supported method).

A small gateway below:

- Hides the endpoint structure from business layers.
- Restricts IDs so unexpected paths cannot be constructed.
- Validates the response and data types instead of casting unchecked.
- Distinguishes between GET returning no data and write returning no body.

```java
import java.util.Map;
import java.util.regex.Pattern;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class TeamEngineGateway {

    private static final String MOUNT = "team-engine";
    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final VaultTemplate vaultTemplate;

    public TeamEngineGateway(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public record Entry(String id, String owner, boolean enabled) {}

    public Entry readEntry(String entryId) {
        VaultResponse response = vaultTemplate.read(pathFor(entryId));
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Entry is missing");
        }

        Map<String, Object> data = response.getData();
        Object rawOwner = data.get("owner");
        Object rawEnabled = data.get("enabled");

        if (!(rawOwner instanceof String owner) || owner.isBlank()) {
            throw new IllegalStateException("Invalid owner in Vault response");
        }
        if (!(rawEnabled instanceof Boolean enabled)) {
            throw new IllegalStateException("Invalid enabled in Vault response");
        }
        return new Entry(entryId, owner, enabled);
    }

    public void writeEntry(Entry entry) {
        String path = pathFor(entry.id());
        if (entry.owner() == null || entry.owner().isBlank()) {
            throw new IllegalArgumentException("Owner is required");
        }

        Map<String, Object> body = Map.of(
                "owner", entry.owner(),
                "enabled", entry.enabled()
        );
        // POST as defined by the plugin contract.
        // An empty response can be a valid success.
        vaultTemplate.write(path, body);
    }

    private static String pathFor(String entryId) {
        if (entryId == null || !SAFE_ID.matcher(entryId).matches()) {
            throw new IllegalArgumentException("Invalid entry ID");
        }
        return MOUNT + "/entries/" + entryId;
    }
}
```

Usage example:

```java
gateway.writeEntry(
    new TeamEngineGateway.Entry("service-a", "platform-team", true)
);

TeamEngineGateway.Entry entry = gateway.readEntry("service-a");
System.out.println(entry.enabled()); // true, if the plugin supports the contract above
```

**Limitations of the example:** The plugin and JSON schema are simulated to illustrate how read/write map to Vault calls. It cannot be executed against a default Vault instance without the corresponding plugin. In a real application, clearly distinguish "record not found" exceptions, HTTP 403, response schema changes, and network errors; add controlled timeouts/retries and appropriate business boundaries.

### 6.1. Processing Diagram

```mermaid
sequenceDiagram
    autonumber
    participant Biz as Business Service
    participant Gate as TeamEngineGateway
    participant VT as VaultTemplate
    participant Vault as HashiCorp Vault
    Biz->>Gate: writeEntry(entry)
    Gate->>Gate: Validate ID, serialize body
    Gate->>VT: write(path, body)
    VT->>Vault: POST /v1/team-engine/entries/id
    Vault-->>VT: Response / 204
    VT-->>Gate: VaultResponse or null
    Biz->>Gate: readEntry(id)
    Gate->>VT: read(path)
    VT->>Vault: GET /v1/team-engine/entries/id
    Vault-->>VT: JSON data
    VT-->>Gate: VaultResponse
    Gate-->>Biz: Schema-validated Entry
```

## 7. Reading the VaultResponse Structure Correctly

`VaultResponse` wraps response information at two levels:

```json
{
  "request_id": "<REQUEST_ID>",
  "lease_id": "<LEASE_ID_IF_PRESENT>",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "result": {
      "owner": "platform-team",
      "enabled": true
    }
  }
}
```

In this case, `response.getData().get("owner")` is `null` because `owner` is inside `data.result`. To read nested objects, perform type checks:

```java
VaultResponse response = vaultTemplate.read("some-engine/some-route");
if (response == null || response.getData() == null) {
    throw new IllegalStateException("Empty response");
}

Object rawResult = response.getData().get("result");
if (!(rawResult instanceof Map<?, ?> result)) {
    throw new IllegalStateException("Unexpected response format");
}
Object owner = result.get("owner");
if (!(owner instanceof String ownerName)) {
    throw new IllegalStateException("Missing owner");
}
```

A specific note on **KV v2**: the low-level API uses paths like `kv/data/<key>` and typically returns data nested under `data.data` along with version metadata. Therefore, `read("kv/my-key")` is not equivalent to `opsForKeyValue("kv", KeyValueBackend.KV_2).get("my-key")`. When working with KV v2, prefer the dedicated API to handle versioning, CAS, and response structure.

For dynamic secrets, the outer `lease_id` and `lease_duration` fields must be preserved when passed into lifecycle management; do not extract only `data` and lose the metadata needed for renewal/revocation. Not every endpoint creates a lease, so `lease_duration = 0` or an empty `lease_id` can be normal.

## 8. Permissions and Workload Authentication

Even when using generic APIs, Vault still checks capabilities against the request path. For the hypothetical engine, an illustrative HCL policy might look like:

```hcl
# Workload can read and write only the entries branch of the hypothetical engine.
# Whether both create and update are required depends on the engine contract.
path "team-engine/entries/*" {
  capabilities = ["create", "read", "update"]
}
```

For a workload that only fetches dynamic database credentials from a configured role, a dedicated policy can be narrowed down:

```hcl
path "database/creds/reporting" {
  capabilities = ["read"]
}
```

These policies apply to requests hitting the exact path. Never grant broad permissions like `path "*"` or `sudo` just to "fix a 403 error". Also never let the application accept an arbitrary mount name or endpoint from user HTTP input: if a client can pass an arbitrary path, it may reach outside its intended business resource scope even though the Vault token only holds granted permissions.

**Recommendation:** store mounts/paths as constants or in trusted deployment configuration, validate path segments that vary by business parameters, and enforce tenant authorization checks in the application. Vault ACL paths do not replace authorization on application records.

With Spring Vault, authentication should be tied to the workload via Kubernetes auth, AppRole, or an appropriate method. Manage tokens, TTL/renewal, and Vault errors via your application's Spring Vault/Spring Cloud Vault configuration. Never hard-code Vault tokens in classes, committed test files, or diagnostic logs.

## 9. Errors, Retries, and Data Safety

| Situation | Possible Cause | How to Handle |
| --- | --- | --- |
| GET returns `null` | Path does not exist; 404 mapped to an empty result by Spring Vault | Verify mount, endpoint, and ID; handle "not found" explicitly |
| HTTP 403 | Token/role lacks capability or token is invalid | Review workload auth, policy, and actual path |
| HTTP 400/405 | Invalid schema or HTTP method not supported by the engine | Cross-check the API contract; do not arbitrarily switch GET/POST |
| HTTP 429/5xx | Throttling, or an error in Vault or the plugin | Limit retries, use exponential backoff, metrics, and alerts |
| POST succeeds but `VaultResponse` is null | Endpoint returns 204 or an empty body | Check the contract; do not assume null means failure |
| `getData()` lacks expected fields | Endpoint returns a different schema, nested map, or changed version | Validate data; distinguish schema errors from "secret missing" |
| GET generates new credentials repeatedly | Endpoint issues dynamic secrets despite using HTTP GET | Limit call frequency; manage leases and credential lifecycle |
| Retried POST creates multiple resources | Endpoint does not guarantee idempotency | Use API-supported request IDs/idempotency or reconcile results |

When handling exceptions, let Spring Vault propagate client or Vault errors and translate them into appropriate application errors at the boundary: 403 becomes Vault access denied rather than a business 404 if monitoring is needed; network/timeout errors become "temporarily unavailable". Never log response bodies if they contain secrets, tokens, private keys, or sensitive data.

**Retry trap:** not every GET is purely read-only, and not every POST is idempotent. A GET endpoint that issues credentials or a POST that creates a token must not be blindly retried if the connection drops after the server may have already executed it. Understand the endpoint's semantics, transaction state, and cleanup/revocation policy.

For observability, track p50/p95/p99 latency by endpoint group, HTTP status codes, retry counts, parse/schema errors, expired leases, and workload auth failure rates. Avoid putting raw paths containing sensitive IDs or secret payloads into metric labels.

## 10. When Another HTTP Method or Advanced API Is Needed

If an engine supports PATCH or an endpoint requires custom request headers/query parameters, `read/write` alone may not suffice. Spring Vault provides callbacks such as `doWithSession(...)` to access the HTTP client in an authenticated context; exact API signatures depend on the Spring Vault version.

**Illustrative** example for a plugin's PATCH endpoint (only use if the engine actually supports PATCH at that path):

```java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.vault.support.VaultResponse;

VaultResponse response = vaultTemplate.doWithSession(rest ->
    rest.exchange(
        "team-engine/entries/service-a",
        HttpMethod.PATCH,
        new HttpEntity<>(Map.of("enabled", false)),
        VaultResponse.class
    ).getBody()
);
```

The callback belongs to Spring Vault's API; check the method signature and request construction in your project's exact version. Prefer **session-aware** callbacks for secret endpoints that require a token. The `doWithVault(...)` callback does not automatically attach a session and is only suitable for certain unauthenticated operations; do not use it in place of `doWithSession(...)` to access secrets.

Similarly, for LIST endpoints use `vaultTemplate.list(path)` when supported by the contract; Vault's LIST has specific semantics and should not be inferred from GET. For DELETE endpoints, use `vaultTemplate.delete(path)` when appropriate and assess deletion impact. Specialized APIs such as token renewal, lease renewal, KV v2 CAS, or rotation should prefer their corresponding abstractions when provided by the library.

## 11. Integration Testing for Extended Engines

Do not stop at unit tests mocking `VaultTemplate`, because the main risk lies in the **actual HTTP contract** with the engine. In an isolated test environment, install the appropriate engine/plugin or use a test backend that accurately simulates the Vault API and status codes:

1. **Correct mount and path:** GET/POST to allowed paths succeed; invalid paths yield the expected error.
2. **Request schema:** POST sends JSON with the right keys/types without accidentally nesting the body at the wrong level.
3. **Response schema:** read `data` at the expected location, handling missing fields, booleans/strings/numbers, and nested responses.
4. **Empty body:** POST returning 204 is still treated as success per the contract; GET 404 is handled distinctly.
5. **Least privilege:** a token with only `read` cannot call POST; a token granted write on one branch cannot access another branch.
6. **Auth lifecycle:** token TTL expiration/re-login via workload auth, Vault timeouts, and 403 errors are properly reported/monitored.
7. **Side effects and leases:** for engines issuing dynamic credentials, verify that each GET can issue a lease and that proper renewal/revocation/cleanup flows exist.
8. **Retries:** simulate a timeout after the server processes a POST; verify that the application does not create duplicate objects or corrupt state.

When using a real HashiCorp Vault instance for integration tests, create dedicated engines/roles/policies in a cleanable test environment. Never run mutation examples against a production mount just to test behavior.

## 12. Checklist Before Integrating a New Engine

Before writing a Java wrapper, answer the following questions:

1. Where is the engine mounted, what API version does it use, and is there a namespace?
2. Does the endpoint actually accept GET, POST, or another method? What request body/query/headers are required?
3. Is this a pure read operation, or can it generate credentials, modify keys, issue certs, or create leases?
4. What is the shape of the `data` field in the response; is there lease metadata; can it be null/204/404?
5. What capabilities does the workload need on the **exact** path, and what tenant restrictions are enforced in the application?
6. Is the endpoint idempotent; what level of retries/timeouts/circuit breakers is safe?
7. Is there already a dedicated API in Spring Vault for this engine, and how far does the current framework version support it?

Once these questions have clear answers, a thin wrapper over `VaultTemplate.read/write` is usually enough to integrate an additional engine while maintaining consistent authentication, authorization, and observability.

## 13. Key Takeaways

- **`read(path) = HTTP GET`**; **`write(path, body) = HTTP POST`**. The Java method name does not dictate the endpoint's domain semantics.
- For engines without a convenience API, you must follow the **official mount/endpoint contract**: path, method, body, response, and permissions.
- `VaultResponse.getData()` holds generic data that may be multi-level nested; `lease_id/lease_duration/renewable` may reside at the outer level.
- Handle `null`/404, empty write responses, exceptions, token expiration, and retries per endpoint; avoid logging credentials or secrets.
- Use workload auth, least-privilege ACLs, allowlisted paths, and integration tests. For supported KV/PKI/Transit operations, continue to prefer dedicated APIs.

### References

- [Spring Vault – Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault – VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [HashiCorp Vault – HTTP API](https://developer.hashicorp.com/vault/api-docs)
