# Inspecting Creation Path and Wrapping Token Metadata

## 1. Context: Why Check a Wrapping Token Before Opening It?

In Java systems integrating **HashiCorp Vault** via **Spring Vault** (`VaultTemplate` or `VaultOperations`), a service may need to receive bootstrap secrets such as an AppRole `secret_id`, one-time configuration, or sensitive data from a provisioning system. Sending secrets directly through an intermediary channel increases the risk of leaks in logs, queues, email, or deployment tools. **Response wrapping** lets Vault hold the original response inside a **cubbyhole** bound to a short-lived wrapping token; the issuer sends only the wrapping token to the recipient.

However, just because a token can be `unwrap`ped does not mean its contents came from the **exact endpoint** the application expects. For example, an application might only accept a `secret_id` created at `auth/approle/role/orders-service/secret-id`. Receiving a wrapping token created via `sys/wrapping/wrap` or a different role and immediately opening and using its payload could lead to mixing up identities, secrets, or environments.

The topic **"Inspecting Creation Path and Wrapping Token Metadata"** in the **Cubbyhole and wrapping** chapter addresses this: using metadata—especially **`creation_path`**—to decide whether to **accept or reject before unwrapping**. This is a vital check alongside workload authentication, Vault policies, token/lease lifecycles, monitoring, and integration testing in the **SPRING_VAULT** module.

After this lesson, you will be able to:

- Distinguish a wrapping token from a regular Vault client token and understand its connection to cubbyhole.
- Read and interpret `creation_path`, `creation_time`, `creation_ttl`, `ttl`, and accessor.
- Use the `sys/wrapping/lookup` endpoint to inspect a wrapping token **without consuming** it.
- Enforce policies checking path, lifetime, delivery source, and identity prior to `sys/wrapping/unwrap`.
- Integrate these checks into Java/Spring Vault and design test cases for errors, consumed tokens, and expired tokens.

## 2. How Response Wrapping Works

A wrapping token is **not** a direct copy of the secret, nor is it an access token granting arbitrary read permissions across Vault paths. It is a Vault-issued token for accessing **one wrapped response** inside the corresponding cubbyhole. This token typically has a short TTL and is intended to be **opened exactly once**. After a successful unwrap, the token cannot be reused to reopen the same response.

```mermaid
sequenceDiagram
    participant I as Provisioning system
    participant V as HashiCorp Vault
    participant R as Receiving Java app

    I->>V: Create secret_id, request X-Vault-Wrap-TTL: 120s
    V->>V: Hold original response in wrapping token's cubbyhole
    V-->>I: wrap_info (token, creation_path, ttl, ...)
    I->>R: Pass wrapping token over trusted channel
    R->>V: POST sys/wrapping/lookup (token)
    V-->>R: creation_path, creation_time, creation_ttl, ttl
    R->>R: Validate path, timing, channel, purpose
    alt Metadata matches expectations
        R->>V: POST sys/wrapping/unwrap (token)
        V-->>R: Original response; wrapping token consumed
        R->>R: Validate secret structure and use safely
    else Metadata invalid
        R->>R: Reject token; do not unwrap
    end
```

Key distinctions:

| Component | Role | Notes |
| --- | --- | --- |
| **Wrapped data** | Original response to deliver to the recipient. | May hold sensitive data such as an AppRole `secret_id`. |
| **Wrapping token** | Short-lived "ticket" to perform lookup/unwrap on the wrapped response. | Is a usable secret; never log or share broadly. |
| **Cubbyhole** | Private storage area attached to a token in Vault. | The token holder accesses the corresponding payload via the wrapping mechanism. |
| **`wrap_info`** | Metadata received when Vault returns a wrapped response. | The issuer sees the token along with its TTL and creation path. |
| **`sys/wrapping/lookup`** | Inspects wrapping token metadata once the recipient has the token. | Does not return the wrapped secret; does not consume the token. |
| **`sys/wrapping/unwrap`** | Opens the original response. | Consumes the wrapping token; call only after checks pass. |

Metadata helps catch tokens generated from an unexpected path. However, it **does not replace** transport security, sender identity verification, business validation rules, or post-unwrap payload checks.

## 3. `creation_path`: The Most Important Field

**`creation_path`** is the Vault request path that produced the **wrapped response**. It identifies the **source of the wrap operation**, not an arbitrary path an application can write into a token after creation.

Suppose the provisioning system requests an AppRole `secret_id` at:

```text
auth/approle/role/orders-service/secret-id
```

When Vault directly wraps the response from this call, expected metadata contains:

```json
{
  "creation_path": "auth/approle/role/orders-service/secret-id"
}
```

The application should accept **only the exact configured path string** (once path conventions are agreed upon with the provisioning system). If a token originates from:

```text
auth/approle/role/payments-service/secret-id
```

it must be rejected for the `orders-service` flow, even if the token is still unexpired and unwrappable.

Another case is data wrapped through the general-purpose endpoint:

```text
sys/wrapping/wrap
```

For wrapping created via this generic endpoint, `creation_path` reports `sys/wrapping/wrap`, which **does not prove** the inner data truly came from `auth/approle/role/orders-service/secret-id`. If application policy requires tokens directly from the AppRole SecretID issuance endpoint, any token with `creation_path=sys/wrapping/wrap` must be rejected.

### 3.1. Exact Contract Matching

A sound check validates the **full path**, not merely `contains("secret-id")` or a `/secret-id` suffix. Consider:

- **Mount:** `auth/approle` may differ if the organization mounts AppRole at a custom path.
- **Role:** `orders-service` and `payments-service` are distinct identities.
- **Environment:** production and staging role/mount names need strict boundaries.
- **Operation type:** a `secret-id` creation endpoint, a metadata read endpoint, and the generic wrap endpoint carry different semantics.

**Do not confuse `creation_path` with the receiving application's ACL path.** It describes where the wrapped response originated, yet does not by itself prove who delivered the token to the app, whether the contents satisfy the business contract, or whether the token followed the authorized issuance pipeline. Securing Vault TLS, the token delivery channel, and each party's identity remains mandatory.

## 4. Metadata Fields to Understand When Inspecting a Token

`sys/wrapping/lookup` returns details for a valid wrapping token; common fields include:

| Field | Meaning | How the application uses it |
| --- | --- | --- |
| `creation_path` | Endpoint that generated the wrapped response. | Exact comparison against a configured path allowlist. |
| `creation_time` | Timestamp when the wrapping token was created; typically RFC 3339 format. | Compare against current time, allowing small clock skew and rejecting overly stale tokens. |
| `creation_ttl` | Initial TTL when the wrapping token was created, typically in seconds. | Enforce the TTL ceiling allowed by the provisioning workflow. |
| `ttl` | **Remaining** lifetime of the wrapping token at lookup time, typically in seconds. | Reject tokens lacking enough remaining time for unwrap/initialization if policy requires. |
| `accessor` | Token reference identifier, also visible in `wrap_info` on the issuer side. | Used for investigation/revocation per policy; not the string used for unwrapping. |

Illustrative lookup response:

```json
{
  "data": {
    "creation_path": "auth/approle/role/orders-service/secret-id",
    "creation_time": "2026-11-25T07:00:00Z",
    "creation_ttl": 120,
    "ttl": 97
  }
}
```

An application may enforce a policy: `creation_path` must match strictly, `creation_ttl` must not exceed 120 seconds, `ttl` must exceed a minimum threshold, and `creation_time` must fall within an allowed window. **These bounds are example application policies**, not mandatory Vault defaults.

Between calls, `ttl` ticks downward. Do not assume `ttl` equals `creation_ttl`, or treat the difference between them as an exact stopwatch given network latency and clock drift. To estimate an expiration instant, compute `creation_time + creation_ttl` and rely on the validity state returned by Vault. **A successful lookup does not guarantee a subsequent unwrap will succeed** if the token expires or is consumed by another party between the two operations.

### 4.1. How Does `wrap_info` Differ from Lookup Output?

Right when Vault creates response wrapping, the issuer's response typically contains `wrap_info`:

```json
{
  "wrap_info": {
    "token": "<WRAPPING_TOKEN>",
    "accessor": "<TOKEN_ACCESSOR>",
    "ttl": 120,
    "creation_time": "2026-11-25T07:00:00Z",
    "creation_path": "auth/approle/role/orders-service/secret-id"
  }
}
```

On the receiving side, **do not trust metadata merely attached alongside the token by the sender**. The recipient should call Vault's `sys/wrapping/lookup` with the actual token to retrieve Vault-confirmed metadata. You may compare both sources to detect discrepancies in the delivery pipeline, but **the lookup result returned by Vault over trusted TLS** must be the basis for validation.

Note: extra fields in `wrap_info`, such as accessor details of a wrapped token, can vary by API/response type. Do not build application logic around optional fields without a clear contract.

## 5. Vault CLI Practice: Create, Lookup, and Unwrap

Assume:

1. Vault has AppRole auth enabled at mount `auth/approle/`.
2. Role `orders-service` exists.
3. The provisioning system has permission to call the role's SecretID creation endpoint.
4. The recipient receives the wrapping token over a secure transport channel.

Commands are illustrative for a test environment only. **Never put real wrapping tokens into documentation, screenshots, shell history, or logs.**

### 5.1. Creating a SecretID as a Wrapped Response

The provisioner can use the Vault CLI `-wrap-ttl` flag:

```bash
# Executed with an authorized provisioning identity.
vault write -wrap-ttl=120s -f \
  auth/approle/role/orders-service/secret-id
```

Instead of displaying `secret_id`, the output typically presents fields like:

```text
wrapping_token                  <WRAPPING_TOKEN>
wrapping_accessor               <TOKEN_ACCESSOR>
wrapping_token_ttl              2m
wrapping_token_creation_time    2026-11-25T07:00:00Z
wrapping_token_creation_path    auth/approle/role/orders-service/secret-id
```

Over the HTTP API, the equivalent mechanism sends **`X-Vault-Wrap-TTL: 120s`** on the issuance request. Do not configure overly long TTLs because a wrapping token grants access to the wrapped secret.

### 5.2. Lookup Before Unwrapping

Continuing the example, assume the recipient stored the token safely in a temporary variable `WRAP_TOKEN`. In a test shell:

```bash
vault write -format=json sys/wrapping/lookup \
  token="$WRAP_TOKEN"
```

The response typically contains `data.creation_path`, `data.creation_time`, `data.creation_ttl`, and `data.ttl`. This endpoint **does not return the SecretID**, so the application can verify where the token originated without consuming it. Some API call patterns support passing the wrapping token as the lookup request's client token instead of sending a `token` field; pick the auth pattern fitting your Vault version and client design.

CLI commands taking tokens via arguments can expose tokens in process listings or command logs in some environments. In deployed applications, pass tokens over trusted internal channels, restrict request-body logging, and avoid embedding tokens directly in shell commands recorded in history.

Set example validation criteria:

```text
creation_path == "auth/approle/role/orders-service/secret-id"
creation_ttl > 0
creation_ttl <= 120 seconds
ttl > 0
creation_time close to issuance request time, within clock skew tolerance
```

If the token was created from `sys/wrapping/wrap`, `auth/approle/role/payments-service/secret-id`, or any unauthorized path, **abort before unwrapping**.

### 5.3. Unwrap Only After Valid Metadata Check

```bash
vault unwrap -format=json "$WRAP_TOKEN"
```

The original response may include `data.secret_id` and `data.secret_id_accessor` if it came from a valid AppRole SecretID creation call. **Never print this response to logs or share it publicly.** In real applications, extract the SecretID directly in memory, verify the data contract, and pass it into the AppRole authentication flow per policy.

After one successful unwrap, attempting to unwrap the same wrapping token again fails because the token is no longer usable. When unwrap fails, distinguish the cause: expired token, already-used token, authentication failure, or Vault outage; never automatically unwrap some other token supplied by an untrusted channel.

## 6. Java Practice with Spring Vault

Spring Vault provides `VaultOperations`/`VaultTemplate` for Java applications to call Vault. In this example, the Vault client is already configured with its URL, TLS, and workload authentication (Kubernetes Auth/AppRole/IAM depending on environment). **Never hardcode Vault tokens** in source code and never emit wrapping tokens to logs.

The sample below reads metadata via the system API, **validates fail-closed**, and only then permits unwrapping. `EXPECTED_PATH`, `MAX_TTL_SECONDS`, and `MIN_REMAINING_SECONDS` must be tuned to your actual issuance contract.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class VerifiedWrappingService {
    private static final String EXPECTED_PATH =
            "auth/approle/role/orders-service/secret-id";

    private static final long MAX_TTL_SECONDS = 120;
    private static final long MIN_REMAINING_SECONDS = 5;
    private static final Duration CLOCK_SKEW = Duration.ofSeconds(30);

    private final VaultOperations vault;
    private final Clock clock;

    public VerifiedWrappingService(VaultOperations vault) {
        this.vault = vault;
        this.clock = Clock.systemUTC();
    }

    public record WrapMetadata(
            String creationPath,
            Instant creationTime,
            long creationTtlSeconds,
            long remainingTtlSeconds) {}

    public WrapMetadata lookupAndValidate(String wrappingToken) {
        if (wrappingToken == null || wrappingToken.isBlank()) {
            throw new IllegalArgumentException("Missing wrapping token");
        }

        VaultResponse response = vault.write(
                "sys/wrapping/lookup",
                Map.of("token", wrappingToken));

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("No wrapping lookup data");
        }

        Map<String, Object> data = response.getData();
        String path = requiredText(data, "creation_path");
        String createdText = requiredText(data, "creation_time");
        long creationTtl = requiredSeconds(data, "creation_ttl");
        long remainingTtl = requiredSeconds(data, "ttl");
        Instant created = OffsetDateTime.parse(createdText).toInstant();

        if (!EXPECTED_PATH.equals(path)) {
            throw new SecurityException("Unexpected wrapping creation path");
        }
        if (creationTtl <= 0 || creationTtl > MAX_TTL_SECONDS) {
            throw new SecurityException("Unexpected wrapping creation TTL");
        }
        if (remainingTtl < MIN_REMAINING_SECONDS
                || remainingTtl > creationTtl) {
            throw new SecurityException("Wrapping token TTL is invalid");
        }

        Instant now = clock.instant();
        if (created.isAfter(now.plus(CLOCK_SKEW))
                || created.isBefore(now.minusSeconds(
                        MAX_TTL_SECONDS + CLOCK_SKEW.getSeconds()))) {
            throw new SecurityException("Wrapping creation time is invalid");
        }

        return new WrapMetadata(path, created, creationTtl, remainingTtl);
    }

    public VaultResponse unwrapAfterValidation(String wrappingToken) {
        lookupAndValidate(wrappingToken);
        VaultResponse unwrapped = vault.write(
                "sys/wrapping/unwrap",
                Map.of("token", wrappingToken));

        if (unwrapped == null) {
            throw new IllegalStateException("Vault returned no unwrap response");
        }
        return unwrapped;
    }

    private static String requiredText(
            Map<String, Object> data, String field) {
        Object value = data.get(field);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException(
                    "Wrapping metadata missing: " + field);
        }
        return text;
    }

    private static long requiredSeconds(
            Map<String, Object> data, String field) {
        Object value = data.get(field);
        if (value instanceof Number number) {
            return number.longValue();
        }
        if (value instanceof String text) {
            return Long.parseLong(text);
        }
        throw new IllegalStateException(
                "Wrapping TTL field missing: " + field);
    }
}
```

**Meaning of the example:**

- `vault.write("sys/wrapping/lookup", ...)` invokes lookup **without consuming the token**. You can configure the client to send the wrapping token as the client token if required by your API/environment; here the `token` parameter illustrates the flow.
- `EXPECTED_PATH.equals(path)` enforces the exact source endpoint, avoiding ambiguous prefix or suffix matching.
- Validating `creation_ttl`, `ttl`, and `creation_time` rejects tokens whose age or TTL violates the contract, allowing for clock skew.
- `unwrapAfterValidation` opens only after metadata checks pass. **There is no atomic transaction** between lookup and unwrap, so the token can still expire or be consumed in the interval; handle exceptions from the unwrap step.
- The `VaultResponse` from unwrap contains the **original response**, whose shape depends on the wrapped endpoint. For an AppRole SecretID, read only expected fields after validating structure rather than sharing one decoder across every secret type.
- Exceptions should be translated into distinct business/infrastructure errors at the caller layer. Never include the wrapping token in exception messages.

For easier testing, production code can inject a `Clock` instead of hardcoding `Clock.systemUTC()`. If the project targets an older Java profile lacking `record`, pattern matching `instanceof`, or `Map.of`, translate the snippet to equivalent constructs without changing the validation rules.

### 6.1. How Should Malformed Metadata Responses Be Handled?

Even though `creation_path` looks like a Vault path, **never use it dynamically to build endpoint calls** such as `vault.write(creationPath, ...)`. The expected path must come from trusted, fixed configuration per service and environment. When metadata misses fields, has unexpected types, fails timestamp parsing, or violates TTL bounds, reject the token and log a sanitized error.

If `lookup` times out or Vault is unavailable, **do not skip lookup** and proceed straight to unwrap. Report a transient failure, retry in a bounded manner before expiration, or request re-issuance over an authenticated channel.

## 7. When Is `creation_path` Not Enough?

`creation_path` is a Vault-verified origin signal, yet it cannot prove the entire security context:

1. **Same endpoint, different request:** Two AppRole SecretID creations share the exact same `creation_path`. To bind a token to a specific deployment or request, verify the sender's identity, handoff context, and secret attributes after unwrapping.
2. **Compromised token transport channel:** Anyone obtaining a wrapping token before it is unwrapped can try to use it. Short TTLs, TLS, and authenticated delivery reduce risk but do not make the token public data.
3. **Generic endpoint:** Tokens created via `sys/wrapping/wrap` can hold caller-supplied data. `creation_path=sys/wrapping/wrap` does not prove the payload originated from a specific role or business engine.
4. **Mount configuration drift:** `auth/approle` might be remounted or vary across environments. Path contracts must be updated deliberately rather than falling back to broad wildcards.
5. **Valid metadata, invalid payload contract:** Even after unwrapping, still validate JSON shape, required fields, data types, role/environment, and proper usage.

Therefore, a secure workflow usually layers these checks:

```text
Receive token from authenticated channel
        ↓
Call Vault lookup over trusted TLS
        ↓
Compare creation_path against exact allowlist
        ↓
Check creation_time, creation_ttl, ttl
        ↓
Unwrap once, handle errors explicitly
        ↓
Verify secret schema and context
        ↓
Use secret for its intended purpose; minimize retention time
```

For an application receiving a SecretID, if the creation path does not match, **reject it and ask the provisioner to issue a new token through the proper workflow**. Never "unwrap just to peek", as doing so defeats the entire purpose of pre-unwrap verification.

## 8. Permissions, Operations, and Monitoring

### 8.1. Least Privilege

The provisioner needs permission to invoke the source endpoint (such as creating `secret_id`) while requesting response wrapping with a TTL. The recipient needs a way to call `sys/wrapping/lookup` and `sys/wrapping/unwrap` matching your Vault auth design; wrapping tokens carry special capability for these two endpoints. Client policies must align with your workload identity and Vault version.

Separate the **provisioning identity**, the **recipient identity**, and **AppRole/PKI/Transit admin privileges**. Never grant a workload broad read access across all cubbyholes or other roles' secrets merely to support an unwrap workflow.

### 8.2. TTL and Lifecycle

A wrapping token has a separate lifecycle from the application login token and from any inner secret lease:

| Object | What does its TTL govern? | Consequence of expiration |
| --- | --- | --- |
| Wrapping token | Window during which the wrapped response may be opened. | Wrapped response can no longer be unwrapped with the expired token. |
| Workload Vault token | Application authentication session and API permissions. | Application must re-authenticate or renew appropriately. |
| Wrapped secret/lease | Lifetime and renew/revoke rules of the secret itself, if any. | Secret can become invalid even after a successful earlier unwrap. |

**Never assume** that unwrapping automatically extends the TTL of the issued secret or of another Vault token. For leased secrets, manage lease state using the corresponding Spring Vault and Vault mechanisms.

### 8.3. Incident Monitoring

Selectively monitor lookup counts, unwrap success/failure counts, path-mismatch rates, overly low TTLs, Vault errors, and already-consumed token events. When auditing, record request ID, workload, expected path, error category, and timestamp; **never** log wrapping tokens or secret contents.

In particular, multiple `lookup` calls for the same token in a short span may indicate retry loops or unusual activity; draw conclusions only after checking application context. Trigger an alert if a system expecting tokens from a specific role's SecretID endpoint receives tokens from `sys/wrapping/wrap`.

## 9. Error Handling and Common Confusions

| Symptom | Likely cause | Handling |
| --- | --- | --- |
| Lookup returns an unexpected `creation_path` | Wrong role, wrong mount, wrong token type sent, or potential token substitution. | Reject **before unwrapping**; audit the provisioning workflow. |
| Lookup errors or returns no metadata | Invalid/expired/consumed token, auth error, API error, or Vault disruption. | Do not unwrap; classify error and apply bounded retries only when appropriate. |
| Lookup succeeds but unwrap fails | Token expired or was consumed by another party between calls; network/API fault. | Do not assume the secret was received; request fresh issuance via trusted workflow if needed. |
| `creation_ttl` is too high | Issuer set a TTL exceeding policy. | Reject and fix issuer configuration to shrink the exposure window. |
| Very little `ttl` remains | Token is about to expire. | Reject or request re-issuance when insufficient time remains for safe processing. |
| Unwrap returns data mismatching schema | Source metadata matches, but payload contract is wrong or issuer changed. | Do not use the secret; log a sanitized error and coordinate a contract fix. |
| Second unwrap fails | Single-use enforcement working normally. | Do not repeat the call just to "double-check"; retain result safely in memory if needed. |

**Crucial rule:** `lookup` does not replace `unwrap`, and `unwrap` does not replace validating business data. Each operation serves a distinct purpose with different side effects.

## 10. Integration Test Scenarios

Use a test Vault and dedicated test AppRoles. Tests should exercise real lookup/unwrap APIs rather than merely mocking JSON strings in unit tests:

1. **Valid origin:** wrap a SecretID creation response from `auth/approle/role/orders-service/secret-id`; lookup returns the expected `creation_path`, `creation_time`, and TTL; unwrap then yields a valid response.
2. **Wrong role:** create a wrapping token from another role; verify path mismatch and confirm **no unwrap call is made**.
3. **Generic wrapper:** create a token via `sys/wrapping/wrap`; verify the app rejects it when policy accepts only the SecretID creation path.
4. **Expired:** create a wrapping token with a very short TTL and let it expire in test; lookup/unwrap must report an appropriate error and the app must not use the secret.
5. **Already consumed:** unwrap successfully once; the second attempt fails without re-issuing a secret.
6. **Invalid TTL:** create a token exceeding `MAX_TTL_SECONDS` (when allowed by the test Vault); verify validation blocks it.
7. **Malformed/missing metadata:** simulate a response missing `creation_path` or `ttl` to verify rejection.
8. **Network/Vault errors:** simulate timeouts, HTTP errors, and lost client auth; verify the app never bypasses lookup.
9. **Secret violates contract:** unwrapped response lacks expected fields; the app rejects it even though `creation_path` matched.

Design exercise: a CI/CD pipeline creates AppRole SecretIDs for `orders-service` and delivers wrapping tokens to Java pods. Describe the pipeline's Vault policy, the `creation_path` contract, target TTL, how the token reaches the pod, lookup checks in `VerifiedWrappingService`, and what happens if a token arriving from `payments-service` is received.

## 11. Adoption Checklist

- [ ] Receive wrapping tokens over an authenticated channel; never put tokens into logs or commits.
- [ ] Know the exact response-creating endpoint required and configure the expected `creation_path`.
- [ ] Call `sys/wrapping/lookup` to inspect before opening; validate against Vault-returned metadata.
- [ ] Check `creation_ttl`, `ttl`, and `creation_time` accounting for clock skew and real processing latency.
- [ ] Reject tokens with unexpected `creation_path`, including `sys/wrapping/wrap` when a specific AppRole source is required.
- [ ] Call `sys/wrapping/unwrap` only once after checks pass; handle expired, consumed, or between-call failures.
- [ ] Validate the secret's structure and context after unwrapping, keeping in-memory retention brief.
- [ ] Separate issuer and recipient permissions, monitor errors, and test both valid flows and origin mismatches.

**Remember:** `creation_path` identifies **the Vault path that produced the wrapped response**. Together with creation time and TTL, it lets a Spring Vault client decide whether a token should be unwrapped. Unwrap only when Vault metadata satisfies your contract and the delivery channel has been authenticated.
