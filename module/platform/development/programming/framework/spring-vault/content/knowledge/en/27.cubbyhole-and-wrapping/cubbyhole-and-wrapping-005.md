# Requesting Response Wrapping Per API Call

## 1. Why Request Wrapping on a Per-Request Basis?

In **Spring Vault**, Java applications use `VaultTemplate` / `VaultOperations` to access HashiCorp Vault with a workload identity and Vault policies. Certain APIs return highly sensitive information such as an AppRole `secret_id`, login token, certificate with private key, or KV data. If a provisioner must hand that result off to another process, placing the raw secret into messages, environment variables, logs, or deployment tools increases exposure risk.

**Response wrapping** solves the **result handoff step for an API call**: instead of returning the payload immediately, Vault places the real response inside a `cubbyhole` bound to a single-use **wrapping token**, then returns that metadata/token to the caller. The recipient checks its origin and unwraps when needed.

The core lesson of **"Requesting Response Wrapping Per API Call"** is: the client requests wrapping **directly on a specific HTTP request** via the `X-Vault-Wrap-TTL` header. This lets the same `VaultTemplate` execute one normal request and one wrapped request without changing the global configuration of other calls.

Running example: an orchestrator issues a `secret_id` for the `orders` AppRole for a new service. The orchestrator is authorized by Vault to generate the SecretID, yet receives only a **wrapping token** to pass to the workload. The workload is the final party that unwraps and uses the SecretID to log into Vault.

After this lesson, you will be able to:

- Explain how `X-Vault-Wrap-TTL`, `wrap_info`, and the wrapping token's cubbyhole work.
- Send wrapped requests via the Vault CLI, HTTP API, and Spring Vault.
- Use `VaultWrappingOperations.lookup/read` to verify origin and unwrap **once**.
- Distinguish per-request wrapping from `sys/wrapping/wrap` and standard KV/cubbyhole storage.
- Configure policies requiring wrapping, handle TTLs, handle already-used token errors, and write integration tests.

> **Scope:** A request can only return a wrapping token if Vault allows wrapping and the caller still has permission on the **underlying API**. Wrapping does not grant extra create/read permissions on secrets and does not replace workload authentication, TLS, Vault ACLs, or secret issuance policies.

## 2. Understanding the Wrapping and Cubbyhole Flow

~~~mermaid
sequenceDiagram
    participant Issuer as Provisioner (Spring Vault)
    participant Vault as HashiCorp Vault
    participant Receiver as Orders workload
    Issuer->>Vault: POST /auth/approle/role/orders/secret-id
    Note over Issuer,Vault: X-Vault-Wrap-TTL: 90s
    Vault->>Vault: Create SecretID; store response in wrapping token's cubbyhole
    Vault-->>Issuer: wrap_info { token, ttl, creation_path, ... }
    Issuer-->>Receiver: Deliver wrapping token over protected channel
    Receiver->>Vault: POST /sys/wrapping/lookup
    Vault-->>Receiver: creation_path, creation_time, creation_ttl
    Receiver->>Receiver: Verify exact source API, token not expired
    Receiver->>Vault: POST /sys/wrapping/unwrap
    Vault-->>Receiver: Original response containing SecretID
    Receiver->>Vault: AppRole login with RoleID + SecretID
    Vault-->>Receiver: Vault session token per policy
~~~

**Vault-side sequence:**

1. Vault receives a regular API request along with a positive `X-Vault-Wrap-TTL` header.
2. Vault executes the request under the caller token's permissions and generates the original response.
3. Vault creates a **wrapping token** with the corresponding TTL and saves the original response in the cubbyhole linked to that token.
4. The response returned to the caller contains `wrap_info`, where `token` is the **bearer token** granting access to retrieve the wrapped response.
5. The recipient can look up metadata without seeing the secret, then unwrap **exactly once**; a successful unwrap consumes the wrapping token.

Cubbyhole is a secrets engine tied to token identity. In response wrapping, Vault uses cubbyhole **internally** to hold the response. Clients do not need to access `cubbyhole/response` directly. Use the `sys/wrapping/lookup` and `sys/wrapping/unwrap` endpoints: they perform proper token validation and audit logging.

**A wrapping token is not a long-lived session token:** it is primarily usable to lookup/unwrap/rewrap its associated result, and does not carry general policies for the application to read other secrets. Nevertheless, anyone holding a valid wrapping token can attempt to unwrap it, so the token itself remains a **secret to protect**.

## 3. The `X-Vault-Wrap-TTL` Header: Per-Request Control

### 3.1. Syntax and Meaning

HTTP header:

~~~http
X-Vault-Wrap-TTL: 90s
~~~

Vault accepts seconds or duration strings such as `15s`, `2m`, or `1h`. The value specifies the **wrapping token's lifetime**, **not** the lifetime of the underlying SecretID, Vault token, KV secret, PKI certificate, or associated lease.

| Request | Header present? | Expected result |
| --- | --- | --- |
| `POST /v1/auth/approle/role/orders/secret-id` | `X-Vault-Wrap-TTL: 90s` | `wrap_info` contains the wrapping token; SecretID data does not appear in the caller's response |
| Same endpoint, a subsequent request | No | Normal response containing `data.secret_id` if policy does not require wrapping |
| `GET /v1/secret/data/orders/config` | `X-Vault-Wrap-TTL: 2m` | KV v2 response is wrapped; `data.data` appears only upon unwrap |
| `POST /v1/sys/wrapping/unwrap` | Do not attach wrapping header | Recipient gets original response; avoids unintended nested wrapping |

**Each request must explicitly declare its own TTL.** Never assume all `VaultOperations` `read` or `write` calls are wrapped. In particular, never add `X-Vault-Wrap-TTL` to a shared HTTP client interceptor: it could accidentally wrap login requests, health checks, token renewals, or unwrap calls themselves.

### 3.2. How Should You Choose the TTL?

The TTL must cover orchestration time, token delivery, startup, and network latency, while staying short enough to limit the window in which a leaked token could be abused.

| Scenario | Illustrative TTL | Considerations |
| --- | --- | --- |
| Provisioner and workload in the same cluster, immediate handoff | 60–120 seconds | Queue delay and startup schedule |
| Provisioning via job orchestration with predictable delay | A few minutes | Backoff, clock skew, bounded retries |
| Handoff across systems with no clear SLA | Do not blindly raise TTL | Improve handoff pipeline and monitoring |

These ranges are **operational examples**, not mandatory values. Vault policies may define `min_wrapping_ttl` and `max_wrapping_ttl`; exceeding those bounds causes the API to reject the request. If a response was wrapped and the token expires before unwrap, the recipient cannot retrieve the response with that token. Depending on the task, a fresh request/secret must be issued under a controlled workflow.

## 4. Sending an HTTP Request Asking for Response Wrapping

Assume AppRole auth is mounted at `auth/approle/`, role `orders` exists, the caller's policy permits generating a SecretID, and Vault is reached over trusted HTTPS.

~~~http
POST /v1/auth/approle/role/orders/secret-id HTTP/1.1
Host: vault.internal.example
X-Vault-Token: <provisioner-session-token>
X-Vault-Wrap-TTL: 90s
Content-Type: application/json

{}
~~~

Illustrative response (values replaced with placeholders, **not real tokens**):

~~~json
{
  "request_id": "<id>",
  "lease_id": "",
  "renewable": false,
  "lease_duration": 0,
  "data": null,
  "wrap_info": {
    "token": "<wrapping-token-secret>",
    "accessor": "<wrapping-accessor>",
    "ttl": 90,
    "creation_time": "2026-11-25T08:00:00Z",
    "creation_path": "auth/approle/role/orders/secret-id"
  },
  "warnings": null
}
~~~

Metadata attributes can vary by Vault version and response type; do not rely on field ordering or counts beyond what your code explicitly checks. On an unwrapped direct response, the payload would contain AppRole's `data.secret_id` and `data.secret_id_accessor`.

**Permission note:** Vault validates the provisioner's token when processing `auth/approle/.../secret-id`. Wrapping only changes **how the result is delivered**; SecretID generation can still mutate state in Vault. If a response is dropped or blindly retried, multiple distinct SecretIDs may end up being issued.

### 4.1. Reading the Fields of `wrap_info`

| Field | Meaning | Usage |
| --- | --- | --- |
| `token` | Wrapping token for lookup/unwrap | Deliver to the right recipient; never log |
| `ttl` | Token TTL in seconds at issuance | Check whether enough time remains for delivery |
| `creation_time` | Timestamp when the wrapping token was created | Compute token age; detect sluggish delivery |
| `creation_path` | Vault path that generated the wrapped response | Verify the **exact** expected source API before unwrapping |
| `accessor` / `wrapped_accessor` if present | Administrative metadata, especially for token responses | Do not confuse accessor with the wrapping token or real secret |

`data: null` is a helpful indicator in this example, but the decisive check is that **`wrap_info.token` is present and valid**. If the application asked for wrapping yet receives the raw secret directly, treat it as a workflow failure and do not forward the raw secret over a channel meant only for wrapping tokens.

## 5. CLI Practice: Wrapping Only One Command

The Vault CLI supports `-wrap-ttl`, matching the `X-Vault-Wrap-TTL` header. Pass the flag **only on the specific issuance command**:

~~~bash
# Dev/test environment with AppRole enabled and orders role created.
# This command generates a new SecretID and returns only the wrapping token.
vault write -f -wrap-ttl=90s -format=json \
  auth/approle/role/orders/secret-id
~~~

The output typically includes `wrap_info.token` and `creation_path`. In real environments, the provisioner sends this token over an authenticated channel to the target workload. To confirm the token is intact and from the right origin, the workload can call lookup. Illustrated in a test shell:

~~~bash
# WRAPPED_TOKEN is a sample token obtained from a secret channel in the test environment.
# Never type real tokens directly into shell history.
vault write -format=json sys/wrapping/lookup \
  token="$WRAPPED_TOKEN" \
  | jq '.data | {creation_path, creation_time, creation_ttl}'

# Run only after comparing creation_path with the expected value.
# This command prints the secret to stdout: use ONLY with dummy data in tests.
vault unwrap "$WRAPPED_TOKEN"
~~~

After a successful unwrap, calling `vault unwrap` again with the old token fails. Because `vault unwrap` prints the original payload and can expose secrets to stdout, production systems should unwrap inside application memory with tight logging and lifetime controls.

**Do not set the `VAULT_WRAP_TTL` environment variable globally for the entire CLI process** when your goal is wrapping a single request: a global setting can inadvertently make subsequent commands request wrapping too. Set `-wrap-ttl` only on the command that needs it.

Control experiment: call the endpoint again for the same role **without `-wrap-ttl`** in the test environment. If policy does not force wrapping, the response contains the normal SecretID. If policy mandates wrapping, the call without a TTL must be rejected.

## 6. Spring Vault: Attaching the Header to the Right API Call

### 6.1. Why Use `doWithSession(...)`?

Simple Spring Vault APIs like `vaultOperations.write(path, body)` cover standard requests but do not take a per-call `wrapTtl` argument. Spring Vault provides the `VaultOperations.doWithSession(...)` callback to run `RestOperations` **inside the authenticated Vault session**, allowing you to build an `HttpEntity` with request-specific headers.

`VaultWrappingOperations` in Spring Vault handles **lookup, read/unwrap, rewrap**, and `wrap(Object, Duration)` via the system endpoint. Calling `opsForWrapping().wrap(...)` wraps **client-supplied data sent to `sys/wrapping/wrap`**; it does not enable wrapping on a separate call to `pki/issue`, `transit/encrypt`, `kv get`, or `auth/approle/.../secret-id`.

### 6.2. Java: Provisioner Receives Only the Wrapping Token

This example uses Java 17+, Spring Vault with `VaultOperations.doWithSession`, and Spring Web `RestOperations`. JSON is mapped via Jackson, typically included with Spring Boot. Workload authentication, TLS, and Vault endpoint are preconfigured, and the `orders` AppRole exists with its corresponding policy.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import java.time.Duration;
import java.util.Map;
import java.util.Objects;

import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.vault.core.VaultOperations;

public final class WrappedSecretIdIssuer {

    private static final String ISSUE_PATH =
            "auth/approle/role/orders/secret-id";
    private static final String WRAP_TTL = "90s";

    private final VaultOperations vaultOperations;

    public WrappedSecretIdIssuer(VaultOperations vaultOperations) {
        this.vaultOperations = Objects.requireNonNull(vaultOperations);
    }

    public WrappedDelivery issueForOrders() {
        // Headers belong strictly to this single request's HttpEntity.
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("X-Vault-Wrap-TTL", WRAP_TTL);

        HttpEntity<Map<String, Object>> entity =
                new HttpEntity<>(Map.of(), headers);

        return vaultOperations.doWithSession(rest -> {
            ResponseEntity<JsonNode> response = rest.exchange(
                    ISSUE_PATH,
                    HttpMethod.POST,
                    entity,
                    JsonNode.class
            );

            JsonNode body = Objects.requireNonNull(
                    response.getBody(), "Vault response is null");
            JsonNode wrap = body.path("wrap_info");

            String token = wrap.path("token").asText("");
            String path = wrap.path("creation_path").asText("");
            long ttlSeconds = wrap.path("ttl").asLong(0L);

            if (token.isBlank()) {
                throw new IllegalStateException(
                        "Expected response wrapping but no token returned");
            }
            if (!ISSUE_PATH.equals(path)) {
                throw new IllegalStateException(
                        "Unexpected wrapping creation_path");
            }
            if (ttlSeconds <= 0 || ttlSeconds > 90) {
                throw new IllegalStateException(
                        "Unexpected wrapping TTL");
            }

            return new WrappedDelivery(
                    token, path, Duration.ofSeconds(ttlSeconds));
        });
    }

    // Transfer this record only over an authorized secure channel.
    // Prevent the record's auto-generated toString() from printing into application logs.
    public record WrappedDelivery(
            String token,
            String creationPath,
            Duration ttl) {
        @Override
        public String toString() {
            return "WrappedDelivery[redacted]";
        }
    }
}
~~~

**Key observations:**

- `headers.set("X-Vault-Wrap-TTL", "90s")` lives solely inside the `HttpEntity` for the SecretID issuance call.
- `doWithSession` uses the authentication context managed by Spring Vault; no root token is embedded in source code.
- The result is verified to contain a token and the expected `creation_path`; it never tries to extract `data.secret_id` from the response.
- `token` is still a secret `String` on the heap; minimizing its lifetime, guarding logs/traces, and securing transport remain necessary.
- The return object is named `WrappedDelivery` to avoid confusion with a SecretID or a Vault session token.

The code illustrates the imperative style. In Spring Vault 4.x, newer HTTP client abstractions may support per-request wrapping directly; `doWithSession` remains a reliable option when targeting `RestOperations` compatible with the referenced versions. If using a non-default Vault namespace, configure namespace and endpoint through official client/session settings rather than building URLs from untrusted input.

### 6.3. Java: Recipient Verifies Before Unwrapping

Spring Vault exposes `VaultWrappingOperations` via `vaultOperations.opsForWrapping()`:

~~~java
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.WrappedMetadata;

public final class WrappedSecretIdConsumer {

    private static final String EXPECTED_PATH =
            "auth/approle/role/orders/secret-id";

    private final VaultWrappingOperations wrapping;

    public WrappedSecretIdConsumer(VaultOperations vaultOperations) {
        this.wrapping = vaultOperations.opsForWrapping();
    }

    public String unwrapOrdersSecretId(String tokenValue) {
        if (tokenValue == null || tokenValue.isBlank()) {
            throw new IllegalArgumentException("Missing wrapping token");
        }

        VaultToken wrappingToken = VaultToken.of(tokenValue);

        // Lookup does not expose the SecretID and does not consume the token.
        WrappedMetadata metadata = wrapping.lookup(wrappingToken);
        if (metadata == null) {
            throw new IllegalStateException(
                    "Invalid, expired or already used wrapping token");
        }
        if (!EXPECTED_PATH.equals(metadata.getPath())) {
            throw new IllegalStateException(
                    "Unexpected source of wrapped secret");
        }

        // read() unwraps once; the token cannot be used again.
        VaultResponse unwrapped = wrapping.read(wrappingToken);
        if (unwrapped == null || unwrapped.getData() == null) {
            throw new IllegalStateException("Unwrap returned no data");
        }

        Map<String, Object> data = unwrapped.getData();
        Object secretId = data.get("secret_id");

        if (!(secretId instanceof String id) || id.isBlank()) {
            throw new IllegalStateException(
                    "Wrapped response has no AppRole SecretID");
        }

        return id; // Pass only to the internal AppRole login component.
    }
}
~~~

Note: this `read` example matches the `data` payload of the SecretID creation API. If the wrapper holds an **authentication response**, the original payload may reside in the `auth` field; deserialize according to the real response schema. The consumer should know the expected source endpoint and schema up front rather than guessing payload structure from raw JSON.

Checking `creation_path` **must happen before** unwrapping. Checking only a broad prefix such as `auth/approle/` could accept a token from a different role. For KV v2, distinguish `secret/data/...`, `secret/metadata/...`, and the exact namespace/mount the application expects.

### 6.4. Distinguishing Three Spring Vault Operations

| Call | Behavior | Origin proof of the response |
| --- | --- | --- |
| `doWithSession(... X-Vault-Wrap-TTL ...)` | Wraps the **response of a source API** on a single chosen request | `creation_path` is the underlying API path |
| `opsForWrapping().wrap(body, ttl)` | Sends a client-created body to `sys/wrapping/wrap` for Vault to wrap | `creation_path` is `sys/wrapping/wrap`, not proof the data came from any secrets engine |
| `opsForWrapping().lookup(token)` / `read(token)` | Inspects metadata / unwraps a wrapped response | Used to verify origin and retrieve the payload once |

**Security implication:** If the receiver must be certain Vault actually issued the SecretID, require `creation_path=auth/approle/role/orders/secret-id`. A token created via `sys/wrapping/wrap` could contain an arbitrary string supplied by the sender and is not proof that Vault generated a SecretID at that endpoint.

## 7. Enforcing Wrapping with a Vault Policy

If your system requires every SecretID issuance at a path to be wrapped, you can define a policy like:

~~~hcl
path "auth/approle/role/orders/secret-id" {
  capabilities = ["create", "update"]

  min_wrapping_ttl = "1s"
  max_wrapping_ttl = "2m"
}
~~~

The Vault administration team attaches this policy to the provisioner's token. `min_wrapping_ttl = "1s"` makes wrapping **mandatory** on this path; `max_wrapping_ttl = "2m"` caps the token lifetime. The lesson's `90s` request falls within the permitted range.

Do not arbitrarily raise the client TTL when policy rejects a request: re-examine actual delivery latency, the purpose of wrapping, and operational security decisions. Likewise, never grant `sudo` or broad wildcards like `auth/approle/role/*` just to work around a 403 error.

**Separation of privileges:**

- **Provisioner** has permission to generate SecretIDs strictly for the `orders` role under a wrap-requiring policy. It only passes the wrapping token to the target workload.
- **Workload** uses the wrapping token only to lookup/unwrap the payload tied to that token. After unwrapping the SecretID, the workload performs `auth/approle/login` via AppRole and receives an application token with its own ACLs.
- **Admin** manages AppRoles, rotation, mounts, policies, and auditing. Never use admin/root tokens inside routine provisioning jobs.

Receiving a wrapping token generated by a privileged token does not grant the recipient the full permissions of the provisioner token.

## 8. Receiving, Looking Up, Unwrapping, and Rewrapping Safely

### 8.1. Receiver Pre-Unwrap Checklist

1. Receive the wrapping token over a protected channel; know the **exact source API** the token must represent.
2. Call `sys/wrapping/lookup` or `VaultWrappingOperations.lookup` to verify the token is still valid.
3. Match `creation_path` against the exact expected API, mount, role, and namespace; check creation time and TTL against business rules.
4. Only after checks pass, call `sys/wrapping/unwrap` or `VaultWrappingOperations.read`.
5. Deserialize the original response per the API's schema and keep the secret in memory for the shortest time needed.
6. Remove/clear wrapping token references from the delivery mechanism; never retry unwrap with the same token once succeeded.

If lookup fails, the token may have expired, already been unwrapped, been revoked, or never existed. That **does not automatically prove** theft, yet in sensitive systems it warrants alerting and inspecting the relevant audit logs.

### 8.2. Two HTTP Unwrap Forms

When calling the API directly, Vault supports two forms:

~~~http
POST /v1/sys/wrapping/unwrap HTTP/1.1
X-Vault-Token: <wrapping-token>

{}
~~~

Or using another authorized token as the bearer while passing the wrapping token in the body:

~~~http
POST /v1/sys/wrapping/unwrap HTTP/1.1
X-Vault-Token: <authorized-session-token>
Content-Type: application/json

{"token": "<wrapping-token>"}
~~~

**Never put the same wrapping token in both `X-Vault-Token` and the body's `token` field**: Vault can treat this as using the token twice, revoking it without returning the payload. Receivers should standardize on **one** calling convention per SDK/client.

After unwrapping, the returned payload is the **original response in wire format**; its content may live under `data`, `auth`, or another structure. Parse according to the verified source endpoint.

### 8.3. Lookup vs. Unwrap vs. Rewrap

| Operation | Returns inner secret? | Can the old wrapping token still be used? |
| --- | --- | --- |
| `lookup` | No | Yes, while unexpired and valid |
| `unwrap` / Spring Vault `read` | **Yes** | No; token is consumed after a successful unwrap |
| `rewrap` | No; returns metadata/new token only | **No**; old token is invalidated, replaced by the new token |

`rewrap` is useful when rotating the wrapping token while preserving the inner payload, such as across multi-hop delivery stages. It is not KV versioning, Transit key rotation, or SecretID re-issuance—nor is it a way to recover an already-unwrapped or expired token. The new token remains a secret requiring metadata/source and TTL verification.

## 9. Wrapping Token TTL, Secret TTL, and Leases Are Three Different Lifecycles

| Lifecycle | Example | What expires? |
| --- | --- | --- |
| **Wrapping TTL** | `X-Vault-Wrap-TTL: 90s` | Right to unwrap the response; expiration can prevent retrieving the payload |
| **AppRole SecretID TTL** | Role setting `secret_id_ttl` | Right to use the SecretID for AppRole login |
| **Vault token TTL** | Token issued after AppRole login | Right to call APIs under the token's policy |
| **Secret lease TTL** | Dynamic database credentials or other secrets | Usage duration of the issued secret and its renew/revoke rules |

The inner secret can **expire before** the wrapping token, or the session token obtained after unwrapping has a completely independent TTL. Setting `90s` **does not guarantee** the inner SecretID or dynamic credential stays valid for 90 seconds from the moment the receiver unwraps. Clients must handle the underlying secret type's metadata under its own rules.

**Never call lease renewal to extend a wrapping token**, and do not treat rewrap as renewing or extending the secret inside. For long-lived operation after receiving the secret, rely on session/token lifecycles, lease renewal, and reissuing the appropriate secret type.

## 10. Common Errors When Requesting Per-Call Wrapping

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Response contains `data.secret_id` instead of `wrap_info` | `X-Vault-Wrap-TTL` not sent, wrong header, or client hit another API path | Inspect the exact outgoing request and fail closed; do not forward raw secrets |
| `400`/`403` when requesting wrapping | TTL outside policy bounds, token lacks permission on source path, wrong role/mount | Check TTL, policy on exact path, and workload auth |
| `wrap_info.token` is empty/null | Wrapping was not applied or deserialization failed | Stop handoff; inspect HTTP/raw response safely |
| Token lookup reports invalid/expired | Token expired, already used, revoked, wrong namespace, or wrong token passed | Check audit logs, evaluate issuing a fresh request; do not retry endlessly |
| `creation_path` mismatch | Token points to another API or wrapper was created from `sys/wrapping/wrap` | Reject before unwrapping; investigate issuer and delivery chain |
| Second unwrap fails | Wrapping token is single-use | Persist/handle first response safely; if lost, follow re-issuance workflow |
| Unwrapped secret lost despite HTTP success | Token consumed, client crashed before safe handling/persistence | Design idempotent business handoff; reissue when needed |
| Spring Vault wraps unrelated requests too | Header placed in shared interceptor or `VAULT_WRAP_TTL` set globally for CLI | Scope the header to the single request's `HttpEntity` |
| Receiver gets secret but AppRole login fails | SecretID TTL/num_uses exhausted, wrong RoleID, IP bind/CIDR policy | Diagnose AppRole independently; successful wrapping does not prove the secret is still usable |

In production, logs should record only allowlisted endpoints, request types, timestamps, latency, success/failure outcomes, and sanitized error codes. **Never** log wrapping tokens, raw requests/responses, SecretIDs, Vault session tokens, or unwrapped secret payloads. Especially avoid logging `WrappedDelivery` via default serializers/loggers.

## 11. Per-Call Integration Testing

Prepare an isolated test Vault with the `orders` AppRole, permission to generate SecretIDs, and a Java client authenticating with a workload identity. A dev/test Vault container in CI works well, provided policies and setup paths remain consistent.

| Case | Test action | Assertion |
| --- | --- | --- |
| Wrap a single request | POST SecretID issuance with `X-Vault-Wrap-TTL: 90s` | `wrap_info.token` present; `data` does not return SecretID |
| Subsequent normal request | Call same API without header when policy allows | Receives ordinary response, no longer wrapped |
| Header applies to one call only | Use same `VaultOperations` instance to call another API after the wrapped call | Later request does not carry a wrapping header |
| Wrapping token metadata | Call `lookup` before unwrap | `creation_path` matches and SecretID is not exposed |
| Unwrap once | Call `read(token)` then call again | First returns valid SecretID; second is rejected/null |
| Wrong origin | Supply token from `sys/wrapping/wrap` or another role | Consumer rejects before unwrapping |
| Expired TTL | Issue very short-TTL token in test, handle past deadline | Token invalid, no secret returned; workflow reports failure |
| Policy requires wrapping | Positive `min_wrapping_ttl`; call without header | Request rejected by Vault |
| Policy caps max TTL | Request TTL exceeding max | Rejected, not silently extended |
| 403 error | Call endpoint with under-privileged token | No secret leaked; no false success |
| Network drop / duplicate call | Simulate disconnect after Vault processed request | Does not infinitely retry and mint multiple SecretIDs |

**Example safe-issuance expectation (pseudo-test):**

~~~java
WrappedSecretIdIssuer.WrappedDelivery wrapped = issuer.issueForOrders();
assert wrapped != null;
assert wrapped.token() != null && !wrapped.token().isBlank();
assert "auth/approle/role/orders/secret-id".equals(wrapped.creationPath());

String secretId = consumer.unwrapOrdersSecretId(wrapped.token());
assert secretId != null && !secretId.isBlank();

// Never log secretId or wrapped.token();
// A second call to consumer.unwrapOrdersSecretId(wrapped.token()) must fail.
~~~

This illustrates the test logic; in JUnit use `assertThrows`/proper assertions and set up test Vault with isolated roles. Avoid long `Thread.sleep` waits just for TTLs to expire: separate error-handling unit tests and use short TTLs with bounded synchronization when running real integration tests.

## 12. Pre-Deployment Checklist

- [ ] Identified which APIs genuinely require **response wrapping** for crossing system boundaries.
- [ ] Only the intended request carries a valid `X-Vault-Wrap-TTL`; other requests do not inherit the header accidentally.
- [ ] TTL accommodates handoff latency and respects `min_wrapping_ttl` / `max_wrapping_ttl` bounds.
- [ ] Caller has workload authentication and Vault ACLs limited to the target endpoint.
- [ ] Producer verifies `wrap_info.token`, `ttl`, and `creation_path`, never forwarding raw secrets.
- [ ] Wrapping token is treated as a bearer secret and transported only over authenticated channels.
- [ ] Recipient performs `lookup` and compares `creation_path` **exactly** before unwrapping.
- [ ] Unwrap runs **once**; already-used/expired errors are logged and alerted appropriately.
- [ ] Recipient distinguishes `data` vs. `auth` responses and applies the endpoint's exact schema.
- [ ] Wrapping token TTL is never confused with SecretID, Vault token, or secret lease lifetimes.
- [ ] Tokens, payloads, or copies of secret data are never written to logs, traces, history, or unprotected queues.
- [ ] Tests cover per-call headers, mandatory wrapping policies, invalid TTLs, consumed tokens, wrong origins, and network errors.

## References

- HashiCorp, [Response Wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping) — `X-Vault-Wrap-TTL`, cubbyhole, creation path, and token verification flow.
- HashiCorp, [Vault HTTP API: wrapping lookup](https://developer.hashicorp.com/vault/api-docs/system/wrapping-lookup), [unwrap](https://developer.hashicorp.com/vault/api-docs/system/wrapping-unwrap), [rewrap](https://developer.hashicorp.com/vault/api-docs/system/wrapping-rewrap), [wrap](https://developer.hashicorp.com/vault/api-docs/system/wrapping-wrap).
- HashiCorp, [Policies — Required response wrapping TTLs](https://developer.hashicorp.com/vault/docs/concepts/policies) — `min_wrapping_ttl` / `max_wrapping_ttl`.
- HashiCorp, [Vault CLI reference](https://developer.hashicorp.com/vault/docs/commands) and [unwrap command](https://developer.hashicorp.com/vault/docs/commands/unwrap).
- Spring Vault, [VaultOperations Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html) — `doWithSession` and `opsForWrapping`.
- Spring Vault, [VaultWrappingOperations Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultWrappingOperations.html), [WrappedMetadata](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/WrappedMetadata.html) — lookup, read, rewrap, and wrap.
- Spring, [Hands on with Spring Vault 2.1](https://spring.io/blog/2018/09/24/hands-on-with-spring-vault-2-1/) — distinguishing native API wrapping via callbacks from `VaultWrappingOperations`.
