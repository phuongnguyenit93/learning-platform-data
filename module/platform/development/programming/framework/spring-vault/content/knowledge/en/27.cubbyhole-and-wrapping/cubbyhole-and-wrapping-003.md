# Response Wrapping and the Token Used to Retrieve Responses

**Chapter:** Cubbyhole and wrapping  
**Module:** SPRING_VAULT

## 1. Why Do We Need Response Wrapping?

When deploying a Java application using **Spring Vault**, the challenge is not only reading secrets from **HashiCorp Vault** but also **delivering the initial secret to the right workload safely**. For example, a deployment pipeline needs to hand an **AppRole SecretID** to a new application instance. If the provisioner writes the SecretID directly into CI logs, shared configuration files, queues, or messages, an intermediary could read the secret before the application receives it.

**Response wrapping** changes how that handoff works. When a client asks Vault to *wrap* a response, Vault stores the original response inside the **cubbyhole of a time-limited wrapping token**, then returns the **wrapping token** to the caller. The deployer passes this token to the target workload. The workload uses the token to **unwrap exactly once** and obtain the original response.

This mechanism does not replace TLS, ACL policies, secret lifecycle management, or workload authentication. It provides a protective layer for the **response handoff** stage: the secret never travels straight across an intermediary channel, the token has a short TTL, and prior consumption can be detected upon inspection.

In the **Cubbyhole and wrapping** chapter, this lesson focuses on **response wrapping and the token used to retrieve responses**; examples are situated in the SPRING_VAULT ecosystem, where Java applications access Vault via `VaultTemplate` / `VaultOperations`, using workload authentication and policies to work with KV secrets, tokens/leases, Transit encryption, or PKI.

**Learning objectives:**

1. Understand why a wrapping token is a **short-lived, single-use bearer token**, distinct from a regular Vault access token.
2. Explain the roles of cubbyhole, `X-Vault-Wrap-TTL`, `wrap_info`, and `creation_path`.
3. Use `lookup`, `unwrap`, and `rewrap` correctly along with the limits of each operation.
4. Practice with the Vault CLI/HTTP and `VaultWrappingOperations` in Spring Vault.
5. Design a flow for delivering an AppRole SecretID, verifying its origin, and handling expired or already-consumed tokens.

## 2. Three Parts of a Wrapped Response

| Part | What is it? | Who can see it? | Lifecycle |
| --- | --- | --- | --- |
| **Original response** | The payload the Vault API intends to return, e.g., `data.secret_id` or `auth.client_token` | Initially held by Vault in the wrapping token's cubbyhole; only the successful unwrapper receives it | Returned upon unwrap; the *inner secret's* lifetime has its own rules |
| **Wrapping token** | Special Vault token granting permission to retrieve the specific wrapped response | The requester and the recipient via the delivery channel | Has a TTL, used **once** to unwrap; cannot be unwrapped again afterward |
| **`wrap_info` metadata** | Metadata such as token, TTL, creation time, `creation_path` | Included in the wrapping response and inspectable via lookup | Used to verify origin/token age without revealing the original response |

Vault executes the following sequence:

1. A client calls a valid Vault endpoint and requests `X-Vault-Wrap-TTL`, e.g., `5m`.
2. Vault processes the underlying operation and produces the response as usual.
3. Vault serializes the response and stores it in a **private cubbyhole bound to a new wrapping token**.
4. Vault returns only `wrap_info` containing the wrapping token and metadata instead of the original secret.
5. The recipient holds the wrapping token, verifies its origin/TTL, and calls `sys/wrapping/unwrap`.
6. Vault returns the **original HTTP response** and renders the token unusable again.

```mermaid
sequenceDiagram
    participant O as Provisioner
    participant V as HashiCorp Vault
    participant D as Target Java workload

    O->>V: POST /auth/approle/role/orders-api/secret-id<br/>X-Vault-Wrap-TTL: 5m
    V->>V: Generate SecretID, hold response<br/>in wrapping token's cubbyhole
    V-->>O: wrap_info {token, ttl, creation_path}
    O-->>D: Pass wrapping token over delivery channel
    D->>V: POST /sys/wrapping/lookup
    V-->>D: creation_path, ttl, creation_time
    D->>D: Verify expected origin
    D->>V: POST /sys/wrapping/unwrap
    V-->>D: Original response {data: {secret_id: "..."}}
    D->>D: Use SecretID for AppRole login
    Note over D,V: A second unwrap attempt fails
```

**Core point:** wrapping is not simply Base64 encoding or encrypting the secret into a self-contained token. Vault keeps the **original payload server-side**, and the wrapping token is a capability to retrieve that held data. Anyone who steals a valid token can use it before the intended recipient; therefore TLS, a secure delivery channel, a short TTL, and single-use verification remain essential.

## 3. How Does Cubbyhole Relate to Wrapping?

**Cubbyhole** is a special secrets engine providing isolated storage per **Vault token**. Token A's space is isolated from Token B's space. A caller with Token B cannot see Token A's cubbyhole merely by having read permission on a path.

In response wrapping, Vault uses the **wrapping token's cubbyhole** to hold the serialized response. You do not manually create a record at `cubbyhole/response`. Calling `sys/wrapping/unwrap` is the official way to retrieve and validate the response.

> Reading `cubbyhole/response` directly to "open" a wrapped response is an obsolete approach that should not be used; the unwrap endpoint performs additional checks, returns the exact original response structure, and supports auditing.

Still distinguish a **regular token's cubbyhole** from a **wrapping token's cubbyhole**. A regular Vault token's cubbyhole can store session-private data per ACL; response wrapping uses a single-purpose wrapping token to retrieve a response once.

## 4. How Wrapping Tokens Differ from Regular Tokens, SecretIDs, and Leases

| Object | Primary purpose | What can it do? | Should not be confused with |
| --- | --- | --- | --- |
| **Wrapping token** | Deliver a wrapped response | Lookup metadata, unwrap once; rewrap via valid permissions/mechanism | A regular Vault login token |
| **Vault client token** | Authenticate a session and grant policy permissions | Call endpoints allowed by ACL; may be renewable depending on token type | A wrapping token used only to receive a response |
| **AppRole SecretID** | One AppRole authentication factor alongside RoleID | Used during AppRole login per SecretID constraints | The wrapping token carrying the SecretID issuance response |
| **Vault lease** | Represents the lifecycle of a dynamic secret per secrets engine | Renew/revoke the lease if supported by the secret/backend | The wrapping token's TTL |
| **Inner secret value** | E.g., DB password, cert/private key, SecretID | Used according to the secret's contract after unwrapping | Remaining TTL of the wrapping token |

Two independent "clocks":

- **Wrapping TTL:** how long the wrapping token remains valid to retrieve the response. For example, `5m`.
- **Inner secret/token TTL or expiration:** governed by the issuing backend/auth method and its own policy. Unwrapping **does not automatically extend** the original token/secret's lifetime, and the wrapping TTL does not guarantee the inner secret is still usable.

For example, a wrapping token valid for up to 5 minutes does not mean the AppRole SecretID has a 5-minute TTL. A SecretID has `secret_id_ttl` and `secret_id_num_uses` defined in the AppRole configuration; check those values when designing bootstrap. Similarly, a wrapped Vault login token still carries its own login token lifecycle from issuance.

## 5. Requesting Response Wrapping via HTTP and CLI

Response wrapping is **per request**. Over the HTTP API, the client passes the header:

```http
X-Vault-Wrap-TTL: 5m
```

Vault accepts seconds or duration strings such as `30s`, `5m`, `1h`; organizations may enforce minimum/maximum TTLs via policies and configuration.

### 5.1. Requesting an AppRole SecretID as a Wrapped Response

This example assumes an AppRole `orders-api` already exists at the `approle` auth mount and the provisioner's token has permission to generate a SecretID.

```bash
vault write -wrap-ttl=5m -f auth/approle/role/orders-api/secret-id
```

This illustrative command requires an authenticated Vault CLI. The provisioner receives output similar to:

```text
Key                              Value
---                              -----
wrapping_token:                  <WRAPPING_TOKEN>
wrapping_accessor:               <ACCESSOR>
wrapping_token_ttl:              5m
wrapping_token_creation_time:    <CREATION_TIME>
wrapping_token_creation_path:    auth/approle/role/orders-api/secret-id
```

`<WRAPPING_TOKEN>` is a **placeholder**, not a real token. The wrapped response **does not display the original SecretID**. The actual token value must be delivered to the target workload over a secure, access-controlled channel. Minimize the number of people or intermediary systems that can observe that token.

### 5.2. HTTP Request and `wrap_info`

```http
POST /v1/auth/approle/role/orders-api/secret-id HTTP/1.1
Host: vault.example.internal
X-Vault-Token: <ISSUER_VAULT_TOKEN>
X-Vault-Wrap-TTL: 5m
Content-Type: application/json

{}
```

Abbreviated response (with real tokens replaced by placeholders):

```json
{
  "request_id": "example-request-id",
  "data": null,
  "wrap_info": {
    "token": "<WRAPPING_TOKEN>",
    "ttl": 300,
    "creation_time": "2026-11-25T09:00:00Z",
    "creation_path": "auth/approle/role/orders-api/secret-id"
  }
}
```

Some responses include a `wrapped_accessor` field when the wrapped object is a **token-issuing auth** response; do not assume every wrapped response contains this field. The `creation_path` value is important because it identifies which request produced the **response being wrapped**, distinct from the `sys/wrapping/unwrap` path the recipient will call later.

If `X-Vault-Wrap-TTL` is rejected, unsupported by the backend/endpoint, or the request fails, do not proceed assuming the secret was wrapped. Both issuer and recipient must detect the condition **expecting wrapping but `wrap_info.token` is missing**.

## 6. Lookup: Inspecting the Token Before Unwrapping

**Lookup** reads the wrapping token's metadata without **opening the secret** and without **consuming the token**. This step lets the recipient detect an expired/already-used token or a token created from an unexpected API path.

Over HTTP:

```http
POST /v1/sys/wrapping/lookup HTTP/1.1
Host: vault.example.internal
X-Vault-Token: <WRAPPING_TOKEN>
Content-Type: application/json

{}
```

Illustrative response:

```json
{
  "data": {
    "creation_time": "2026-11-25T09:00:00Z",
    "creation_path": "auth/approle/role/orders-api/secret-id",
    "creation_ttl": 300,
    "ttl": 240
  }
}
```

Numbers are illustrative only. Remaining duration decreases over time; never assume `ttl` always equals `creation_ttl`.

When receiving a token to fetch a SecretID, the workload should:

1. **Verify the token arrived** over the expected channel and over a trusted connection to Vault.
2. **Lookup and verify the token is still valid** (not `null`/error) and has not been unwrapped already.
3. **Compare `creation_path` exactly** against `auth/approle/role/orders-api/secret-id`, not merely matching the `auth/approle` prefix.
4. **Check creation time/TTL** against the expected bootstrap window to avoid accepting abnormally stale tokens.
5. **Unwrap once**, process the response, and protect the secret after unwrapping.

If a token unexpectedly does not exist, do not immediately conclude an attack occurred: it could have exceeded its TTL, been revoked, or been consumed by an earlier legitimate run. Nevertheless, this event should be **investigated with Vault audit logs** rather than silently reissuing the token, ignoring the error, or retrying unwrap repeatedly.

### Why Must You Check `creation_path` Exactly?

If an intermediary **wraps** data they crafted themselves, the new token can still look up and unwrap validly, yet **it does not prove the data came from the expected endpoint**. When calling `sys/wrapping/wrap`, `creation_path` is typically `sys/wrapping/wrap`, not `auth/approle/role/orders-api/secret-id`. Checking the path catches this kind of substitution.

This is not an independent cryptographic signature on the payload; you still need TLS to the legitimate Vault server and strict access policies on the issuing system.

## 7. Unwrap: Using the Token to Receive the Original Response Exactly Once

**Unwrap** is performed at `POST /v1/sys/wrapping/unwrap`. There are two ways to pass the token, but **choose only one per request**.

### Method A — Wrapping Token in the Header

```http
POST /v1/sys/wrapping/unwrap HTTP/1.1
Host: vault.example.internal
X-Vault-Token: <WRAPPING_TOKEN>
Content-Type: application/json

{}
```

When the wrapping token is sent in `X-Vault-Token`, **do not** also pass that same token in the JSON `token` field.

### Method B — Another Client Token, Wrapping Token in the Body

A client already authenticated with another Vault token that has **permission to call the unwrap endpoint** can pass the wrapping token in the body:

```http
POST /v1/sys/wrapping/unwrap HTTP/1.1
Host: vault.example.internal
X-Vault-Token: <AUTHENTICATED_CLIENT_TOKEN>
Content-Type: application/json

{
  "token": "<WRAPPING_TOKEN>"
}
```

**Avoid sending the same wrapping token in both the header and the JSON body:** Vault documentation warns that doing so can revoke the token without returning the original response because it is treated as used twice in the same request.

For an AppRole SecretID, a successful unwrap response might look like:

```json
{
  "request_id": "example-original-request",
  "data": {
    "secret_id": "<APPROLE_SECRET_ID>",
    "secret_id_accessor": "<SECRET_ID_ACCESSOR>",
    "secret_id_ttl": 3600,
    "secret_id_num_uses": 1
  }
}
```

This is the **response of the SecretID creation API**, not a JSON containing only a bare SecretID string. The `secret_id_ttl` and `secret_id_num_uses` fields depend on the AppRole configuration and are not mandatory in every response. Once succeeded, the wrapping token **has been consumed**: you cannot call unwrap a second time to retrieve the secret again.

### Why Must You Never Blindly Retry Unwrap?

If the client experiences a timeout after Vault already succeeded, the client may **not know** whether the token was consumed. Calling unwrap again will not necessarily return the same data; therefore, your design needs bootstrap coordination/state tracking, recording secret receipt on the target side and issuing a **new wrapped response** when recovery is needed. Never store raw secrets in logs for retries.

## 8. Rewrap: Issuing a New Token Without Exposing the Content

`POST /v1/sys/wrapping/rewrap` takes an **old wrapping token** as input and creates a **new wrapping token** carrying the same response without returning the original secret to the client. The old token is invalidated.

```http
POST /v1/sys/wrapping/rewrap HTTP/1.1
Host: vault.example.internal
X-Vault-Token: <AUTHENTICATED_CLIENT_TOKEN>
Content-Type: application/json

{
  "token": "<OLD_WRAPPING_TOKEN>"
}
```

After a successful rewrap, `wrap_info.token` in the response is the **new token**. Vault documentation states that the new token's TTL uses the **original creation TTL**, meaning rewrap can refresh the TTL window rather than merely preserving remaining time. Control permissions and rewrap frequency so you do not extend secret-retrieval exposure beyond operational intent.

```mermaid
flowchart LR
    A["Wrapping token A<br/>still valid"] -->|"rewrap"| B["Wrapping token B<br/>same response"]
    A --> C["Token A invalidated"]
    B -->|"unwrap exactly once"| D["Original response"]
    B --> E["Token B invalid after unwrap"]
```

**Lookup** does not consume the token. **Unwrap** exposes the response to the caller and consumes the token. **Rewrap** does not expose the response, revokes the old token, and issues a new token. This distinction determines whether you can safely repeat an operation during error recovery.

## 9. Spring Vault: VaultWrappingOperations

Spring Vault provides the `org.springframework.vault.core.VaultWrappingOperations` interface, available since Spring Vault 2.1 and accessible via `VaultOperations.opsForWrapping()`. Once the application has configured `VaultTemplate`, workload authentication, and TLS to Vault, you can call these methods directly:

| Method | Result | Consumes the old token? |
| --- | --- | --- |
| `lookup(VaultToken token)` | `WrappedMetadata` or `null` if invalid/expired | **No** |
| `read(VaultToken token)` | `VaultResponse` or `null`; performs unwrap | **Yes, when unwrap succeeds** |
| `read(VaultToken token, Class<T> responseType)` | `VaultResponseSupport<T>` or `null`; deserializes response to type | **Yes, when unwrap succeeds** |
| `rewrap(VaultToken token)` | `WrappedMetadata` for the new token | **Yes: old token is invalidated** |
| `wrap(Object body, Duration ttl)` | `WrappedMetadata` for client-supplied data | Creates a new token; no old token to consume |

**Two wrapping styles to distinguish:**

- **Wrapping the original response of a Vault endpoint** via the `X-Vault-Wrap-TTL` header on the request itself, e.g., `POST auth/approle/role/orders-api/secret-id`. Here `creation_path` reflects the actual source API.
- **`VaultWrappingOperations.wrap(body, ttl)`** invokes Vault's wrapping utility to wrap **client-supplied data**. This is useful for practice, but its source path is `sys/wrapping/wrap`; **it is not equivalent to proving a SecretID was issued by Vault's AppRole endpoint**.

### 9.1. Example: Wrap, Lookup, and Unwrap Demo Data

The snippet below assumes the application already has a `VaultOperations` configured for a test environment. The example payload contains no real secrets.

```java
import java.time.Duration;
import java.util.Map;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.WrappedMetadata;

@Service
public class WrappingDemoService {

    private final VaultWrappingOperations wrapping;

    public WrappingDemoService(VaultOperations vaultOperations) {
        this.wrapping = vaultOperations.opsForWrapping();
    }

    public Map<String, Object> roundTripDemo() {
        WrappedMetadata issued = wrapping.wrap(
            Map.of("purpose", "demo", "code", "example-only"),
            Duration.ofMinutes(5));

        VaultToken token = issued.getToken();
        // Do not log token; do not serialize token into exceptions.

        WrappedMetadata metadata = wrapping.lookup(token);
        if (metadata == null) {
            throw new IllegalStateException(
                "Wrapped response expired or token invalid");
        }

        if (!Objects.equals("sys/wrapping/wrap", metadata.getPath())) {
            throw new SecurityException("Unexpected creation_path");
        }

        VaultResponse unwrapped = wrapping.read(token);
        if (unwrapped == null || unwrapped.getData() == null) {
            throw new IllegalStateException("Unable to unwrap response");
        }

        // This is the demo data passed directly to wrap(body, ttl).
        return unwrapped.getData();
    }
}
```

**Checkpoints:**

- `issued.getToken()` returns a `VaultToken` holding the wrapping token; protect it like a secret.
- `metadata.getPath()` is the `WrappedMetadata` API method to inspect `creation_path`. `getTtl()` returns the TTL as a `Duration`, and `getCreationTime()` returns an `Instant`.
- `wrapping.lookup(...)` only reads metadata; `wrapping.read(...)` **unwraps** and consumes the token.
- Never call `wrapping.read(...)` a second time on the same token; subsequent calls must fail or return no data.
- In production flows, call `read(...)` **only after verifying the expected path** to detect substituted tokens.

A business-layer receiver obtaining a token from a bootstrap channel might only perform `lookup(token)` → path comparison → `read(token)` → typed extraction. It does not need to call `wrap(...)` when the issuer wrapped the response with `X-Vault-Wrap-TTL`.

### 9.2. Example: Receiving a Wrapped SecretID

```java
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.WrappedMetadata;

public final class WrappedSecretIdReceiver {

    private final VaultWrappingOperations wrapping;

    public WrappedSecretIdReceiver(VaultOperations vaultOperations) {
        this.wrapping = vaultOperations.opsForWrapping();
    }

    public String receiveSecretId(String wrappedTokenValue) {
        VaultToken token = VaultToken.of(wrappedTokenValue);

        WrappedMetadata info = wrapping.lookup(token);
        String expected =
            "auth/approle/role/orders-api/secret-id";

        if (info == null || !Objects.equals(expected, info.getPath())) {
            throw new SecurityException(
                "Invalid wrapping token or unexpected origin");
        }

        VaultResponse response = wrapping.read(token);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Cannot unwrap SecretID");
        }

        Object raw = response.getData().get("secret_id");
        if (!(raw instanceof String secretId) || secretId.isBlank()) {
            throw new IllegalStateException("Missing SecretID in response");
        }

        // Pass to the AppRole login step over a secure internal channel;
        // never return over a public HTTP API or write to logs.
        return secretId;
    }
}
```

The code above illustrates the **recipient's** responsibility when a `VaultOperations` already operates under an independent bootstrap identity. **Do not initialize `VaultOperations` using the very AppRole SecretID you are trying to unwrap:** that creates a circular authentication dependency. When **the wrapping token is the sole credential at startup**, use `AppRoleAuthentication`'s `SecretId.wrapped(...)` capability so the library unwraps during login, or set up a dedicated bootstrap client that uses the wrapping token as the request credential. If your policy requires checking `creation_path` before unwrapping, perform that verification in this bootstrap client before proceeding to AppRole login.

How `wrappedTokenValue` is retrieved from the deployment environment must ensure the token reaches only the intended instance, has an appropriate TTL, and is never committed to the repository. The example uses pattern matching for `instanceof` (Java 16+); on older JDKs, write the equivalent check and cast.

### 9.3. Rewrap with Spring Vault

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.WrappedMetadata;

public WrappedMetadata rotateDeliveryToken(
        VaultOperations vaultOperations, String oldToken) {

    return vaultOperations.opsForWrapping()
        .rewrap(VaultToken.of(oldToken));
}
```

`WrappedMetadata.getToken()` yields the new token. After rewrapping, delete references to the old token in the delivery system, pass the new token to the proper recipient, and monitor the new TTL. Do not use rewrap to automatically renew indefinitely whenever expiration approaches; it is a deliberate security operation that must be controlled.

## 10. Combining Response Wrapping with AppRole Authentication

**AppRole** typically requires a **RoleID** and a **SecretID**. The RoleID usually identifies the role, while the SecretID must be kept secret according to the organization's configuration model. Response wrapping is well suited to delivering the initial SecretID when the workload does not yet have credentials to access Vault.

Deployment workflow:

1. A minimally privileged provisioner generates a SecretID at `auth/approle/role/orders-api/secret-id` and requests a short wrapping TTL.
2. The deployment system receives only the **wrapping token** and delivers it over a protected channel to the target workload.
3. The workload verifies the token is valid and its `creation_path` is exact.
4. The workload unwraps to obtain the SecretID, then combines it with RoleID for AppRole login to receive a **Vault login token**.
5. Spring Vault uses the login token to read KV secrets, invoke Transit/PKI, or call endpoints granted by policy. The login token is managed under an appropriate session/token lifecycle.

Spring Vault supports a **wrapped SecretID** in AppRole authentication configuration:

```java
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.support.VaultToken;

public AppRoleAuthenticationOptions createOptions(
        String roleId, String responseWrappingToken) {

    return AppRoleAuthenticationOptions.builder()
        .roleId(RoleId.provided(roleId))
        .secretId(SecretId.wrapped(VaultToken.of(responseWrappingToken)))
        .build();
}
```

`SecretId.wrapped(...)` instructs Spring Vault's `AppRoleAuthentication` to obtain the SecretID by unwrapping the wrapping token during login. If you need to verify `creation_path` before consuming the token, perform that verification in your bootstrap flow or use a custom SecretID provider; do not let automatic unwrapping run ahead of origin checks mandated by your policy.

**Important:** a wrapping token is **neither** the login token returned after `auth/approle/login`, **nor** the SecretID value itself. Passing the wrapping token where a plain SecretID is expected (`SecretId.provided(...)`) gives Vault the wrong credential unless you have already unwrapped it to obtain the SecretID.

## 11. Permissions and Relationship with ACLs

The **issuing** account or token needs permission on the endpoint generating the original data, for example:

```hcl
# Grant to the SecretID issuer system, not to every workload.
path "auth/approle/role/orders-api/secret-id" {
  capabilities = ["update"]
}
```

Policies can also enforce wrapping TTL constraints as supported by Vault, such as requiring response wrapping on sensitive endpoints. Check effective policies because Vault can enforce minimum/maximum TTLs and backends have their own limits. A token used to **receive a wrapped response** has a much narrower scope than the issuing token: the holder of a wrapping token has appropriate permission to handle the wrap information **without automatically gaining access to read KV, sign with Transit, issue PKI certs, or generate new SecretIDs**.

A caller authenticating with **another client token** and passing a wrapping token in the body of `/sys/wrapping/unwrap` must have appropriate permissions for that endpoint. Avoid granting broad permissions to roles that only need to retrieve a single response.

**Least-privilege model:** separate the provisioning identity, the workload identity, and the wrapping token. If an AppRole SecretID only needs a single login, combine it with an appropriate `secret_id_num_uses` setting to limit reuse after bootstrap. The wrapping token only governs how **a response is delivered**; all secret usage rights after unwrapping are still governed by policies, token TTLs, and the secret backend.

## 12. Error Handling and Safe Operations

| Situation | Possible cause | Appropriate action |
| --- | --- | --- |
| Recipient has no wrapping token | Token lost, delivery channel failed, response was not wrapped | Halt bootstrap; investigate and request re-issuance over a verified channel |
| `lookup` returns `null` or invalid token error | TTL expired, token revoked, already unwrapped, or wrong token sent | Do not retry blindly; check audit/correlation ID and handle issuing a new token |
| `creation_path` differs from expected | Token created from a different endpoint, possible substitution or config drift | Do not unwrap; investigate origin and issuer configuration |
| `unwrap` returns `403`/`400` | Invalid token/ACL, already used, or malformed payload | Distinguish cause via response/audit; never log token or secret |
| Lookup succeeds but unwrap fails | Token expired or was consumed between the two calls; race condition | Acknowledge race; issue a new token under controlled process |
| Unwrap succeeds on server but response lost to timeout | Token may already have been consumed on Vault | Flag ambiguous bootstrap state; do not assume retry returns the secret |
| SecretID unwrapped but AppRole login fails | Wrong RoleID, SecretID expired/exhausted, CIDR/policy restriction | Verify AppRole config and permissions; reissue SecretID if needed |
| Rewrap succeeds but recipient still holds old token | Unsynchronized delivery of new token | Purge old token copies in the delivery system; deliver new token to right target |
| Audit log shows unwrap from unexpected source | Token leaked or misrouted orchestration | Investigate, isolate inner credential, and rotate/revoke per secret type |

### Preventing Token Leakage

- Protect wrapping tokens **like secrets**: use TLS, keep them out of URLs/query strings, logs, telemetry attributes, exception messages, and committed config files.
- Check the **wrap creation path** to detect substitution, and keep the TTL reasonably short for the deployment window.
- Never log the full `wrap_info`: its `token` field is a credential. You may log verified `creation_path` and safe hashes/correlation IDs per audit policy.
- Ensure brokers/queues/CI systems do not retain tokens beyond their TTL; if a message is replayed, the second unwrap must fail and be handled.
- Use Vault audit logs and metrics to monitor **wrap/unwrap rates, errors, timeouts, and consumed-token alerts**; never emit secret contents.
- When a token has been unwrapped and the inner secret leaks, **revoke/rotate the secret itself** if the backend supports it. Completed wrapping cannot "recall" copies a recipient already obtained.

### Lookup and Unwrap Are Not an Atomic Transaction

Looking up before unwrapping is recommended to verify origin, yet between the two requests the token can expire or be consumed by someone else. The consumer flow must handle this and treat a failed unwrap as a security/operational event to investigate—never silently fall back to reading a raw secret from a less secure source.

## 13. Integration Testing Practice

Use an **isolated dev/test** Vault with dedicated backends, AppRoles, and short-lived tokens. Never use production credentials or hit SecretID-creation endpoints belonging to live systems. Test the Java side using real `VaultWrappingOperations` to verify the response-wrapping contract; mocks only test Java control flow and do not verify Vault's single-use enforcement.

JUnit 5 example, assuming the test environment injects `VaultOperations` and a policy permitting `sys/wrapping/wrap`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.WrappedMetadata;

@SpringBootTest
class VaultResponseWrappingIntegrationTest {

    @Autowired
    VaultOperations vault;

    @Test
    void wrappingTokenCanBeUnwrappedOnlyOnce() {
        VaultWrappingOperations wrap = vault.opsForWrapping();

        WrappedMetadata issued = wrap.wrap(
            Map.of("test", "value"), Duration.ofMinutes(1));

        VaultToken token = issued.getToken();

        WrappedMetadata info = wrap.lookup(token);
        assertNotNull(info);
        assertEquals("sys/wrapping/wrap", info.getPath());

        VaultResponse opened = wrap.read(token);
        assertNotNull(opened);
        assertEquals("value", opened.getRequiredData().get("test"));

        // Depending on Vault/Spring Vault version, an already-used token
        // may return null or throw VaultException; verify it can no longer
        // be opened in a project-specific assertion.
    }
}
```

A thorough test suite should cover: lookup does not consume the token; unwrap succeeds exactly once; an already-unwrapped token is no longer valid; expired tokens fail; mismatched `creation_path` is rejected; rewrap invalidates the old token; requests without wrapping enabled are rejected by business rules; an unwrapped AppRole SecretID logs in with the right permissions; and the recipient cannot invoke KV/Transit/PKI outside its policy.

Note that testing the demo wrapper at `sys/wrapping/wrap` only verifies the wrapping mechanics; it does not prove the SecretID **origin path** flow. To test the real path, create a wrapped response at `auth/approle/role/.../secret-id` via an API call with `X-Vault-Wrap-TTL` and assert `creation_path` matches expectations.

## 14. Common Misconceptions

| Claim | Accurate assessment |
| --- | --- |
| "A wrapping token is ciphertext—just Base64-decode it to see the secret." | False: Vault holds the payload server-side; the token is a capability to retrieve the response. |
| "Once a wrapping token is handed off, nobody else can open it." | False: it is a bearer token; whoever presents the token first can unwrap it. |
| "Lookup consumes the token." | False: lookup reads metadata; unwrap consumes the token. |
| "Unwrap can be safely retried to get the same secret after an HTTP timeout." | False: it is single-use; retries must account for ambiguous state. |
| "Rewrap only extends the expiration time while keeping the same token." | False: it creates a **new token** and invalidates the old one. |
| "The wrapping TTL is the expiration time of the inner secret." | False: the two lifecycles are independent. |
| "Having permission to fetch a SecretID grants permission to call KV/Transit/PKI." | False: permissions are governed by Vault ACLs and the specific authenticated token. |
| "Calling `wrap(body, ttl)` and checking for the AppRole path still passes." | False: the path reflects the client-supplied wrapping endpoint. |
| "Response wrapping automatically guarantees all downstream systems checked certificate revocation." | False: wrapping only secures response transport; PKI and other mechanisms have their own lifecycles. |

## 15. Self-Assessment Questions

1. Why must a wrapping token be delivered over a secure channel even though it does not contain plaintext directly?
2. Why should the recipient verify the exact `creation_path` before unwrapping?
3. What is the difference in side effects between `lookup`, `unwrap/read`, and `rewrap`?
4. Why must you not pass a wrapping token simultaneously in both `X-Vault-Token` and the JSON `token` field of an unwrap request?
5. If a wrapping token expires before bootstrapping completes, how should the application handle it?
6. What is the difference between a wrapping token TTL and AppRole `secret_id_ttl`/`secret_id_num_uses`?
7. Why does `VaultWrappingOperations.wrap(body, ttl)` not replace a SecretID issuance request with `X-Vault-Wrap-TTL`?
8. Once an AppRole SecretID is successfully unwrapped, which token is actually used to call KV or Transit?
9. In Spring Vault, which method inspects metadata without consuming the token?
10. If unwrapping succeeds on the Vault side but times out on the application side, why is automatic retrying dangerous?

**Hints:** (1) a bearer token can be used early by an interceptor; (2) detects tokens substituted from another endpoint; (3) reads metadata / consumes and exposes response / creates a new token without exposing response; (4) can trigger double-use and lose the payload; (5) investigate and request a new wrapped response; (6) independent lifecycles; (7) it only wraps client-supplied data and has a different path; (8) the Vault client token obtained after AppRole login; (9) `lookup(VaultToken)`; (10) the token may already be consumed, so retry is not idempotent.

## References

- [HashiCorp Vault — Response Wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping): single-use tokens, cubbyhole, `X-Vault-Wrap-TTL`, origin verification, and secret handoff scenarios.
- [HashiCorp Vault — HTTP API: Wrapping Lookup](https://developer.hashicorp.com/vault/api-docs/system/wrapping-lookup): retrieving metadata for a wrapping token.
- [HashiCorp Vault — HTTP API: Wrapping Unwrap](https://developer.hashicorp.com/vault/api-docs/system/wrapping-unwrap): two ways to supply the token and warning against supplying it in both header and body.
- [HashiCorp Vault — HTTP API: Wrapping Rewrap](https://developer.hashicorp.com/vault/api-docs/system/wrapping-rewrap): rotating the token, refreshing TTL, and invalidating the old token.
- [Spring Vault — VaultWrappingOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultWrappingOperations.html): `lookup`, `read`, `rewrap`, and `wrap`.
- [Spring Vault — WrappedMetadata API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/WrappedMetadata.html): `getToken`, `getPath`, `getTtl`, and `getCreationTime`.
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): AppRole with `SecretId.wrapped(...)` and Cubbyhole authentication mechanics.
