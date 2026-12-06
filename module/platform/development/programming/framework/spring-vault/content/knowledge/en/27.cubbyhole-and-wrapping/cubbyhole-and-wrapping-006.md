# Unwrap and Single-Use Semantics

In Java systems using **Spring Vault**, certain secrets must be handed off from a provisioning component to another workload: an AppRole SecretID for application startup, dynamic credentials, sensitive configuration data, or PKI responses. Sending these values directly in deployment messages, environment variables, or queues increases the risk of secret exposure. **HashiCorp Vault Response Wrapping** lets the provisioner transfer only a short-lived **wrapping token**; the recipient uses that token to **unwrap** and retrieve the original response.

This lesson belongs to the **Cubbyhole and wrapping** chapter of the `SPRING_VAULT` module. It focuses on **single-use** semantics, how `lookup`, `unwrap`, and `rewrap` differ, how to verify behavior with the Vault CLI and Java `VaultTemplate`, as well as failure modes, monitoring, and integration testing.

## 1. Why Unwrap, and Why Only Once?

Suppose a deployment service needs to pass an AppRole SecretID to a Java process in Kubernetes. The provisioner asks Vault to create a SecretID **with response wrapping**, then sends the Java process a wrapping token. The application receives the token and calls `sys/wrapping/unwrap` to obtain the SecretID contained in the original response.

If someone else steals the wrapping token and unwraps it first, the legitimate application's subsequent unwrap fails. If the legitimate application unwraps first, a thief cannot reuse the token afterward to retrieve the same response. This property helps **detect that a token may already have been used**; failing to unwrap alone does not prove an attacker was involved, since the token could also have expired or been revoked.

```mermaid
sequenceDiagram
    participant Issuer as Provisioner
    participant Vault as Vault
    participant App as Java Workload
    participant Other as Token Reuser

    Issuer->>Vault: Request secret + X-Vault-Wrap-TTL
    Vault->>Vault: Store response in wrapping token's cubbyhole
    Vault-->>Issuer: wrap_info.token, ttl, creation_path
    Issuer-->>App: Send wrapping token over protected channel
    App->>Vault: lookup(token), verify origin
    Vault-->>App: Metadata (secret not exposed)
    App->>Vault: unwrap(token)
    Vault-->>App: Original secret response
    Note over Vault: Wrapping token is consumed
    Other->>Vault: unwrap(same token)
    Vault-->>Other: Token is no longer valid
```

**Single-use applies to the wrapping token and the wrapped response.** It does not mean the extracted secret itself can only be used once. For instance, an unwrapped KV password or SecretID still obeys its own lifecycle and policies: its own expiration, usage count, lease, and revocation rules.

## 2. Relationship Between Cubbyhole and Response Wrapping

Cubbyhole is a data space bound to **one Vault token**. Under response wrapping, Vault uses the cubbyhole of a dedicated wrapping token to hold the wrapped response. The recipient does not need to know or read the internal storage path directly.

Conceptual workflow:

1. A client calls a regular Vault API, adding the `X-Vault-Wrap-TTL: 2m` header (or CLI `-wrap-ttl=2m`).
2. Vault creates a short-lived wrapping token and saves the **original response** inside the cubbyhole associated with that token.
3. The client receives `wrap_info` instead of receiving the secret in `data`/`auth` as in an unwrapped call.
4. The recipient uses the token to inspect metadata, then calls `POST /v1/sys/wrapping/unwrap`.
5. Vault validates the token, returns the original response, and disables any further reuse of the wrapping token.

| Concept | Meaning | Should not be confused with |
| --- | --- | --- |
| Regular Cubbyhole | Private data store tied to the owning token | Not a general-purpose secret store for arbitrary app records. |
| Response wrapping | Delivery of **one Vault response** via a temporary token | Does not eliminate the need for TLS or token protection. |
| Wrapping token | Capability to retrieve the wrapped response, with a short TTL | Not a workload token for calling KV/Transit/PKI arbitrarily. |
| `wrap_info` | Metadata containing token, TTL, creation time, creation path | Does not contain the plaintext of the original response. |
| `unwrap` | Retrieve the original response from a wrapping token | Once consumed successfully, the token cannot unwrap a second time. |
| Inner secret/lease | Vault's underlying data or credential | Its TTL can **differ** from the wrapping token's TTL. |

Although cubbyhole is involved internally, **you should use the `sys/wrapping/unwrap` endpoint** because it validates the token, returns the exact original response format, and produces audit records; never read `cubbyhole/response` directly as a substitute for unwrap.

## 3. Wrapping Token Lifecycle: Creation, Lookup, Consumption

A wrapping token can transition through the following states:

```mermaid
flowchart TD
    A["Create wrapping token with TTL"] --> B["Unused, valid"]
    B -->|"lookup"| B
    B -->|"unwrap succeeds"| C["Consumed"]
    B -->|"rewrap"| D["Old token invalid; new token valid"]
    D -->|"unwrap new token"| C
    B -->|"TTL expires or revoked"| E["No longer valid"]
    D -->|"TTL expires or revoked"| E
    C --> F["Cannot unwrap again"]
    E --> F
```

| Operation | Exposes original response? | Consumes the target token? | Outcome |
| --- | --- | --- | --- |
| `sys/wrapping/lookup` | No | No | Metadata to check token, origin, and creation time. |
| `sys/wrapping/unwrap` | Yes, only on success | **Yes** | Original response; old token can no longer be used. |
| `sys/wrapping/rewrap` | No | **Yes, for the old token** | New wrapping token for the same data, with the same creation TTL starting at creation time. |
| TTL expiry/revocation | No | Token invalidated | Response can no longer be retrieved with that token. |

`lookup` can be called multiple times before unwrapping because it does not consume the token. However, **a successful lookup does not reserve the right to unwrap**: the token could expire or be consumed by another party right after lookup. Therefore, applications must handle failures at **both steps**.

When two processes concurrently invoke `unwrap` on **the same wrapping token**, at most one can retrieve the response through valid consumption. The other will see an invalid-token or equivalent error. This is a property of the token, not a distributed lock or a guarantee that a business task runs only once.

## 4. Vault CLI Practice: Unwrapping Successfully Once

The examples use a test Vault environment, the `vault` CLI, `jq`, and a Bash shell; the test identity has permissions to configure KV and read test data. All secret strings in the examples are **dummy data**.

### Step 1: Prepare a Test KV v2 Secret

```bash
# Run on a dedicated lab Vault; skip enable if the mount already exists.
vault secrets enable -path=kv-wrap-lab -version=2 kv

vault kv put kv-wrap-lab/service/bootstrap \
  username=demo-user password=example-only

# Verify using an identity with read permission:
vault kv get kv-wrap-lab/service/bootstrap
```

Note: creating and checking before wrapping displays the dummy data in your terminal. With real data, never print plaintext to output or CI logs.

### Step 2: Request a Wrapped Response

```bash
# Actual KV v2 API path includes the /data/ segment.
WRAP_JSON="$(vault read -format=json -wrap-ttl=2m \
  kv-wrap-lab/data/service/bootstrap)"

# Keep the token only in a shell variable for the test session.
WRAP_TOKEN="$(printf '%s' "$WRAP_JSON" | jq -er '.wrap_info.token')"

# Inspect non-sensitive metadata; avoid printing the token to screen.
printf '%s' "$WRAP_JSON" \
  | jq '{ttl: .wrap_info.ttl, creation_path: .wrap_info.creation_path}'
```

The Vault JSON response has the conceptual structure:

```json
{
  "data": null,
  "wrap_info": {
    "token": "<wrapping-token>",
    "ttl": 120,
    "creation_time": "<creation-timestamp>",
    "creation_path": "kv-wrap-lab/data/service/bootstrap"
  }
}
```

The actual KV data does not yet appear under `data`; it is wrapped. The token **is a secret**—never copy it into issue trackers, Git, logs, URL query strings, or public messages.

### Step 3: Lookup Without Consuming

```bash
# Can be run multiple times before unwrapping.
vault write -format=json sys/wrapping/lookup \
  token="$WRAP_TOKEN" \
  | jq '.data | {creation_path, creation_time, creation_ttl}'
```

Verify that `creation_path` is **strictly** `kv-wrap-lab/data/service/bootstrap`. `creation_time` and `creation_ttl` help evaluate issuance timing; actual validity remains enforced by Vault. For KV v2, **do not mistakenly match** the CLI path `kv-wrap-lab/service/bootstrap` instead of the API path `kv-wrap-lab/data/service/bootstrap`.

Looking up neither creates a "new unwrap attempt" nor extends the token's TTL.

### Step 4: Unwrap and Confirm Plaintext

```bash
# Do not print the response to stdout. Compare dummy secrets in the lab only.
UNWRAPPED_JSON="$(vault unwrap -format=json "$WRAP_TOKEN")"

printf '%s' "$UNWRAPPED_JSON" \
  | jq -e '.data.data.username == "demo-user"
           and .data.data.password == "example-only"'
# Expect jq to return true with exit code 0.
```

For KV v2, the original response has a nested `data.data` layer holding application values. Auth, PKI, or KV v1 responses have different structures. **Unwrap returns the exact original API response shape**, without forcing every secret into one schema.

### Step 5: Reuse the Token and Observe Failure

```bash
if vault unwrap -format=json "$WRAP_TOKEN" >/dev/null 2>&1; then
  echo "FAIL: wrapping token was reused"
  exit 1
else
  echo "PASS: wrapping token cannot be unwrapped a second time"
fi
```

Concluding **PASS** requires that step 4 actually succeeded beforehand. If step 4 failed due to TTL expiration, missing permissions, or network loss, step 5 failing does **not** prove single-use.

> Using `vault unwrap "$WRAP_TOKEN"` avoids mutating `VAULT_TOKEN` globally in your shell. Treat both the token and unwrapped response as sensitive even while held only in process variables.

## 5. Lookup, Unwrap, and Rewrap: When to Use Each?

### `lookup`: Check Before Consuming

The recipient should call lookup right upon receiving the wrapping token and cross-check against expectations from the orchestration channel:

- Whether the token arrived as expected.
- Whether the token is still valid at lookup time or already expired, revoked, or consumed.
- Whether `creation_path` matches the exact authorized secret-issuing API.
- Whether `creation_time`/expiration aligns with the agreed bootstrap window.

If the token was expected from `auth/approle/role/order-service/secret-id`, yet metadata reports `sys/wrapping/wrap` or a different KV path, **do not unwrap** just because lookup succeeded. An intermediary may have wrapped different data and passed a new token to the application.

In systems using `rewrap`, look up the **new token** and re-verify `creation_path` against your handoff policy; do not assume metadata always changes or always stays identical after rewrapping. Never relax path matching to "any path".

### `unwrap`: Consume to Retrieve the Response

Vault supports two primary ways to call it:

```http
POST /v1/sys/wrapping/unwrap
X-Vault-Token: <wrapping-token>
```

Or using **another workload token** permitted on the endpoint and passing the wrapping token in the request body:

```http
POST /v1/sys/wrapping/unwrap
X-Vault-Token: <workload-token-with-unwrap-permission>
Content-Type: application/json

{"token":"<wrapping-token>"}
```

**Never pass the wrapping token in both `X-Vault-Token` and the body's `token` field simultaneously.** Vault warns that dual usage can revoke the token without returning the wrapped data. Calling through Spring Vault's `VaultWrappingOperations.read(VaultToken)` encapsulates endpoint invocation and avoids manual header/body mistakes.

### `rewrap`: Replace the Token Without Viewing the Secret

`POST /v1/sys/wrapping/rewrap` generates a new wrapping token for the same response and invalidates the old token; the operation does not return the secret contents:

```bash
# Use a freshly created token that has NOT been unwrapped yet.
# vault write -format=json sys/wrapping/rewrap token="$WRAP_TOKEN"
# Output contains a new wrap_info.token; the old token can no longer unwrap.
```

Keep this snippet descriptive so you do not accidentally call `rewrap` after step 4, where the token was already consumed. When actually using rewrap, the issuer must deliver the **new token** to the recipient. The post-rewrap TTL matches the old token's *creation TTL* starting from the new rewrap time; it does not extend the TTL of the secret inside.

## 6. Spring Vault: `VaultTemplate` and `VaultWrappingOperations`

Since Spring Vault 2.1, `VaultOperations` (typically a `VaultTemplate` bean) exposes `opsForWrapping()` returning `VaultWrappingOperations`. This interface provides `lookup`, `read`, `rewrap`, and `wrap`; `read(VaultToken)` performs the unwrap operation.

Example recipient service that **verifies origin and unwraps exactly once**:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.WrappedMetadata;

@Service
public class WrappedBootstrapReceiver {

    private final VaultWrappingOperations wrapping;

    public WrappedBootstrapReceiver(VaultOperations vaultOperations) {
        this.wrapping = vaultOperations.opsForWrapping();
    }

    public VaultResponse receive(String rawWrappingToken, String expectedPath) {
        if (rawWrappingToken == null || rawWrappingToken.isBlank()) {
            throw new IllegalArgumentException("Missing wrapping token");
        }
        if (expectedPath == null || expectedPath.isBlank()) {
            throw new IllegalArgumentException("Missing expected path");
        }

        VaultToken token = VaultToken.of(rawWrappingToken);

        // Lookup is read-only with respect to the wrapping token's lifecycle.
        WrappedMetadata metadata = wrapping.lookup(token);
        if (metadata == null) {
            throw new IllegalStateException("Wrapping token unavailable");
        }

        // expectedPath must come from a trusted application source,
        // never taken directly from an untrusted user request.
        if (!expectedPath.equals(metadata.getPath())) {
            throw new SecurityException("Unexpected wrapping origin");
        }

        // read(token) performs unwrap; never call it a second time.
        VaultResponse original = wrapping.read(token);
        if (original == null) {
            throw new IllegalStateException("Wrapping token consumed or expired");
        }
        return original;
    }
}
```

Example invocation:

```java
VaultResponse response = receiver.receive(
        tokenDeliveredByProvisioner,
        "kv-wrap-lab/data/service/bootstrap");

if (response.getData() == null) {
    throw new IllegalStateException("Unwrapped response has no data");
}

// KV v2 responses nest data -> data/metadata.
// Map according to the source API type and validate schema before use.
```

**Production notes:** validate/restrict trusted paths, schemas, payload sizes, and response types. Minimize how long secrets stay in memory, clear/close wipeable resources, and never log `VaultResponse` or tokens. Workload authentication such as AppRole/Kubernetes/OIDC and `VaultTemplate` TLS must be configured separately; a wrapping token does not replace an application login session.

The typed interface also supports creating and rotating wrappers:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.vault.support.WrappedMetadata;

// Use dummy data for illustration only:
WrappedMetadata created = vaultOperations.opsForWrapping()
        .wrap(Map.of("demo", "hello"), Duration.ofMinutes(2));

VaultToken oneUseToken = created.getToken();
WrappedMetadata checked = vaultOperations.opsForWrapping()
        .lookup(oneUseToken);

VaultResponse first = vaultOperations.opsForWrapping()
        .read(oneUseToken); // Consumes token; execute once only.
```

When `rewrap` is needed, call `VaultWrappingOperations.rewrap(token)` **before** `read(token)`, extract `getToken()` from the new metadata, and deliver the new token. Never rewrap an already-consumed token.

## 7. Permissions: Who Can Wrap, and Who Can Unwrap?

Permission to read the underlying secret belongs to the **provisioner**. For example, with KV v2:

```hcl
# Provisioner may read only the specific secret to wrap.
path "kv-wrap-lab/data/service/bootstrap" {
  capabilities = ["read"]
}
```

The recipient can use the **wrapping token itself** as its client token to call `sys/wrapping/unwrap`. If a Spring Vault app already authenticated with **its own workload token** passes the wrapping token as an argument, the workload's policy must permit the corresponding endpoints:

```hcl
# Illustrative policy for a workload receiving wrapped data.
path "sys/wrapping/lookup" {
  capabilities = ["update"]
}

path "sys/wrapping/unwrap" {
  capabilities = ["update"]
}
```

Having lookup/unwrap permission does not imply permission to read `kv-wrap-lab/data/service/bootstrap` via the KV API. The recipient must still guard the wrapping token because **anyone possessing the token and able to reach the endpoint can consume the response**. Depending on architecture, restrict network paths, keep tokens out of URLs, and grant endpoint capabilities only when actually required.

Do not grant `sys/wrapping/rewrap` or `sys/wrapping/wrap` to every workload simply because they use unwrap; scope policies to the specific distribution flow. Successfully receiving a SecretID also does not grant unlimited rights: once logged in, the application token remains bound by its own TTL, policies, and revocation rules.

## 8. What Single-Use Guarantees—and What It Does Not

| Scenario | Expected outcome | Explanation |
| --- | --- | --- |
| A looks up token three times, then unwraps | Can unwrap once while TTL remains | `lookup` does not consume. |
| A unwraps, then B unwraps the same token | B is rejected | A consumed token cannot be used a second time. |
| A and B unwrap nearly simultaneously | At most one party retrieves the response via the token | Contending for the same single-use capability. |
| Token TTL expires before unwrapping | Nobody can retrieve the response with that token | Expiration alone does not prove theft. |
| `rewrap` the old token | Only the new token remains usable | The response is not exposed during rewrap. |
| Unwrap retrieves a valid KV password | The KV password still exists per KV policy | Single-use does not automatically delete the source secret. |
| Unwrap retrieves a leased dynamic credential | Credential still depends on its lease/TTL and revocation | Lease TTL is independent of wrapping TTL. |
| Client times out right after sending unwrap | Uncertain whether Vault consumed the token | Never assume a timeout means "nothing happened". |
| `creation_path` metadata mismatches expectation | Reject before unwrapping | Must verify origin against trusted expectations. |

Further distinction: single-use is not **exactly-once message delivery**. A network might deliver the same wrapping token to multiple places, and a retry mechanism might resend a request after Vault already processed it. What Vault enforces is **at most one successful opening of the wrapped response**, not a distributed transaction across the entire bootstrap workflow.

## 9. Error Handling and Network Uncertainty

| Symptom | Possible cause | Appropriate action |
| --- | --- | --- |
| `lookup` cannot find token | Already unwrapped, rewrapped, revoked, wrong token, or TTL expired | Stop; check audit logs and issuance history rather than assuming theft with certainty. |
| `lookup` succeeds but `unwrap` fails | Token expired or was consumed between the two steps; race condition | Mark receipt as failed and investigate; consider reissuing via a trusted workflow. |
| HTTP 403 | Missing endpoint policy or invalid token | Check workload identity, ACL permissions, and token placement. |
| HTTP 400 | Malformed unwrap request or token sent in both header and body | Inspect request and cleanly separate wrapping token from workload token. |
| 429, 5xx, or timeout | Rate limits, cluster error, network, proxy | Record uncertain outcome; inspect state/audit logs before deciding next steps. |
| Unwrap succeeds but payload fails to parse | Wrong expected response type, schema change, or unverified `creation_path` | Reject payload; verify schema against the source API. |
| Token rewrapped but recipient still holds old token | Delivery not updated with the new token | Sync distribution channel and verify the new token; discard the old token. |

**Timeout after unwrap is a failure mode you must design for ahead of time.** Vault may have consumed the token and sent the response while the client never received it. Resending the same token may return an "invalid token" error. This signals an indeterminate state in a sensitive step—never a reason to bypass checks or let the app read the raw secret directly. Typically, have the authorized provisioner create a **new wrapper from the legitimate source**, while verifying and logging the re-issuance event.

If a token is already invalid when the recipient receives it, investigate two hypotheses: expiration caused by legitimate delay, or consumption by another party. Use Vault audit logs, request IDs, and issuance timestamps to investigate without exposing token values or payloads.

## 10. Integration Testing Single-Use Behavior

Base your test suite on a test Vault with an authenticated session and matching permissions. Use **dummy data**, create a fresh wrapping token per test case, and never share tokens across concurrent tests.

Recommended matrix:

| Test | Action | Expected result |
| --- | --- | --- |
| W01 | `wrap → lookup → lookup → unwrap` | Both lookups see metadata; single unwrap succeeds. |
| W02 | `wrap → unwrap → unwrap` | First returns original response; second is rejected or returns no response. |
| W03 | `wrap → lookup`, check mismatched `creation_path` | Application aborts before unwrapping. |
| W04 | `wrap → rewrap`, check old token | Old token cannot be used; new token unwraps successfully. |
| W05 | Create wrapper with very short TTL, unwrap after expiry | Token invalid; distinguish TTL expiry from replay. |
| W06 | Two clients race to unwrap the same token | Both cannot obtain the response. |
| W07 | Workload lacks endpoint permission or misconfigures header/body | Fails due to ACL/config; do not misreport as "stolen". |
| W08 | Simulate timeout after Vault processes request | Outcome uncertain; system does not loop infinitely. |

Short JUnit 5 example verifying two core properties via `VaultWrappingOperations`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.WrappedMetadata;

class WrappingOneTimeIntegrationTest {

    private final VaultWrappingOperations wrapping;

    // In Spring Test, provide a VaultOperations configured against
    // a test Vault and a workload token with wrapping permissions.
    WrappingOneTimeIntegrationTest(VaultOperations vault) {
        this.wrapping = vault.opsForWrapping();
    }

    @Test
    void lookupDoesNotConsumeButUnwrapDoes() {
        WrappedMetadata created =
                wrapping.wrap(Map.of("probe", "example-only"),
                              Duration.ofMinutes(2));
        VaultToken token = created.getToken();

        assertNotNull(wrapping.lookup(token));
        assertNotNull(wrapping.lookup(token));

        VaultResponse first = wrapping.read(token);
        assertNotNull(first);
        assertNotNull(first.getData());
        assertEquals("example-only", first.getData().get("probe"));

        // Spring Vault documents that lookup for invalid/expired tokens returns null.
        assertNull(wrapping.lookup(token));
    }

    @Test
    void rewrapInvalidatesOldToken() {
        WrappedMetadata original =
                wrapping.wrap(Map.of("probe", "demo"),
                              Duration.ofMinutes(2));
        VaultToken oldToken = original.getToken();

        WrappedMetadata renewed = wrapping.rewrap(oldToken);
        VaultToken newToken = renewed.getToken();

        assertNotEquals(oldToken, newToken);
        assertNull(wrapping.lookup(oldToken));
        assertNotNull(wrapping.lookup(newToken));

        VaultResponse result = wrapping.read(newToken);
        assertNotNull(result);
        assertEquals("demo", result.getData().get("probe"));
    }
}
```

The code illustrates **test-case bodies**; to run it, wire up a Spring Test fixture or construct `VaultOperations` targeting a test Vault and inject it via the constructor. Never run tests against production Vault. On certain Vault/Spring Vault combinations, a consumed token may raise an exception instead of returning `null`; real test suites should assert the **expected invalid/consumed state** while excluding 403 permission errors and 429/5xx infrastructure failures.

Testing timeouts and race conditions requires controlled coordination (such as two threads waiting on a barrier), asserting the **number of successful unwraps** rather than matching raw error message strings. Avoid tests relying on long fixed sleeps or ultra-short TTLs that cause flaky CI runs.

## 11. Operations and Protecting the Distribution Path

A reliable bootstrap workflow typically follows these steps:

1. An authenticated provisioner authorized to call the source-data API requests Vault to return a **wrapped response** with a TTL short enough yet suited to deployment latency.
2. Deliver the wrapping token over a recipient-restricted channel, protected with TLS and tight log/queue access controls.
3. The Java workload authenticates appropriately, receives the token, and verifies token existence plus expected `creation_path`/issuance time.
4. Call unwrap **once**, map the original response to the proper schema; if a SecretID was received, use it for AppRole login per policy.
5. Never put tokens or responses in logs; once initialization succeeds, restrict in-process access to the unwrapped secret.
6. When an unexpectedly invalid token is detected, correlate Vault audit logs, issuance timestamps, and sanitized orchestration logs; if needed, issue a **new** wrapper through a verified workflow.

Monitoring should track wrappers issued, unwrap success/failure rates, issuance-to-receipt latency, TTL expirations, permission errors, and re-issuance counts. Never use tokens as metric labels; use non-sensitive correlation IDs to link stages.

In particular, a wrapper with a 2-minute TTL **does not mean** a wrapped dynamic credential inside only has a 2-minute TTL—nor does rewrapping extend the credential's TTL. Lease renewal, login token revocation, and source secret rotation must be managed by their dedicated Vault/Spring Vault mechanisms.

## 12. Self-Check Questions

1. Why is `lookup` run before `unwrap`, and why does a successful `lookup` not guarantee the subsequent `unwrap` will succeed?
2. After a successful `unwrap`, what exact artifact becomes unusable again? What can still remain valid?
3. Why must you match the wrapper's `creation_path` against the source API, especially with KV v2?
4. When two workers receive the same token, what happens if both try to unwrap?
5. Does `rewrap` return a secret or a token? How do the old token and the underlying secret's TTL change?
6. When a client times out after sending an unwrap request, why must you not assume the unwrap definitely did not happen?
7. What is the difference between a wrapping token and a workload's AppRole/Kubernetes token?

**Mastery criteria:** you can describe and implement a safe `lookup → validate → unwrap` flow; demonstrate single-use wrapper enforcement in a test environment; distinguish timeouts, TTL expirations, and consumed tokens; and understand that single-use protects **opening the wrapped response**, without altering the lifecycle of the inner secret.

## Official References

- HashiCorp Vault — [Response Wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping): token mechanics, cubbyhole, TTL, and origin verification.
- HashiCorp Vault API — [`sys/wrapping/unwrap`](https://developer.hashicorp.com/vault/api-docs/system/wrapping-unwrap), [`lookup`](https://developer.hashicorp.com/vault/api-docs/system/wrapping-lookup), and [`rewrap`](https://developer.hashicorp.com/vault/api-docs/system/wrapping-rewrap).
- Spring Vault — [`VaultWrappingOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultWrappingOperations.html) and [`VaultOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html).
