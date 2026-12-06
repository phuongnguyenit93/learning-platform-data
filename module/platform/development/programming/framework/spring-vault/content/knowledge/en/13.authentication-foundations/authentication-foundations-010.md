# Checking Capabilities and Renewability of an Issued Token in Spring Vault

A Java application connecting to HashiCorp Vault via Spring Vault needs a **valid token** to read KV secrets, call Transit encryption, request PKI certificates, or obtain dynamic credentials. However, a successful login only tells you Vault issued a token; the application must also know **what that token is allowed to do** and **how long it can continue to be used**.

This lesson belongs to the **Authentication Foundations** chapter of the **SPRING_VAULT** module. We will use Vault APIs and `VaultTemplate` to check a token's *effective capabilities*, read its TTL, determine renewal conditions, and choose how to handle a token nearing expiration. Examples assume the application authenticates as a workload via AppRole or Kubernetes; token strings and sensitive data are redacted.

## 1. Three Questions to Answer After Vault Issues a Token

When a workload logs in, Vault may return:

```json
{
  "auth": {
    "client_token": "<REDACTED>",
    "accessor": "<REDACTED>",
    "policies": ["default", "payments-reader"],
    "metadata": {"role": "payments-api"},
    "lease_duration": 1800,
    "renewable": true,
    "token_type": "service"
  },
  "data": null,
  "lease_id": "",
  "lease_duration": 0
}
```

Distinguish clearly:

1. **What permissions does the token currently hold?** `auth.policies` lists attached policy names, yet a policy name is not the final permission list. You must check capabilities on the **actual API path**.
2. **How long does the token remain valid?** `auth.lease_duration = 1800` means the token TTL granted at login is about 30 minutes. This is not a dynamic secret TTL; the top-level `lease_duration` has a different meaning.
3. **Is the token renewable?** `auth.renewable = true` states that the token type permits **requesting** renewal. Whether renewal succeeds still depends on policies, token type, TTL caps, token status, and auth method settings.

Never put `client_token` into logs, URLs, source code, or error messages. Spring Vault provides `SessionManager` to supply tokens for post-login requests; business code generally does not need to hold the token as a string.

## 2. Understanding Vault Authorization Policies

Vault enforces ACL policies by **API path** and **capability**. Key capabilities include:

| Capability | Typical meaning | Example |
| --- | --- | --- |
| `read` | Reads data or metadata from an endpoint. | `GET secret/data/payments/config` on KV v2. |
| `list` | Lists key/path names on endpoints supporting list. | `LIST secret/metadata/payments` on KV v2. |
| `create` | Creates new resources on applicable endpoints. | Creating data at an API path supporting creation. |
| `update` | Performs updates or `POST` on many action endpoints. | `POST transit/encrypt/orders`, `POST auth/token/renew-self`. |
| `delete` | Deletes data/resources per endpoint semantics. | Deleting KV v2 versions via an authorized API. |
| `patch` | Performs partial updates on endpoints supporting patch. | KV v2 patch API when suitably configured. |
| `sudo` | Elevated access for specially protected Vault endpoints. | Administrative APIs requiring `sudo`. |
| `deny` | Explicitly denies access. | A policy with `deny` overrides permissions for the matched path. |

Effective permissions combine token-attached policies, identity policies, path precedence rules, and extra constraints. **You cannot deduce permissions solely from a name like `payments-reader` or from a `policies` array in the login response.**

### 2.1. KV v2 Paths Differ from Logical Spring Vault Paths

With a `secret/` mount running KV v2:

| Need | Path developers commonly pass | ACL/API path that must be checked |
| --- | --- | --- |
| Read payments config | `vaultTemplate.opsForKeyValue("secret", KV_2).get("payments/config")` | `secret/data/payments/config` |
| List secret names under payments | `payments` in a dedicated KV API | `secret/metadata/payments` |
| Write KV v2 secret | `payments/config` | `secret/data/payments/config` |
| Encrypt via Transit | Call key `orders` | `transit/encrypt/orders` |
| Request PKI certificate | Call role `backend` | `pki/issue/backend` |

A policy granting `read` only on `secret/data/payments/config` does not automatically grant `list` on `secret/metadata/payments`. Listing names and reading values are independent capabilities. For action-style APIs like Transit encrypt or PKI issue, using HTTP `POST` typically requires the `update` capability—do not guess it from the English verbs "read" or "issue".

Example HCL policy for a workload reading configuration and inspecting token lifecycle:

```hcl
path "secret/data/payments/config" {
  capabilities = ["read"]
}

path "auth/token/lookup-self" {
  capabilities = ["read"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}

path "sys/capabilities-self" {
  capabilities = ["update"]
}
```

This is an illustrative policy; real environments may already grant part of self-inspection through the `default` policy or enforce stricter restrictions. Grant only the paths and capabilities the workload truly uses. Granting `renew-self` **does not** make a token renewable if its token type and issuance settings forbid it.

## 3. Using `auth/token/lookup-self` to Inspect Token Status

Self-lookup API for the current token:

```http
GET /v1/auth/token/lookup-self
X-Vault-Token: <CURRENT_TOKEN>
```

Example response (with sensitive and non-essential fields omitted):

```json
{
  "data": {
    "policies": ["default", "payments-reader"],
    "token_policies": ["default", "payments-reader"],
    "identity_policies": [],
    "ttl": 1270,
    "renewable": true,
    "creation_ttl": 1800,
    "explicit_max_ttl": 0,
    "expire_time": "2026-11-25T14:25:00Z",
    "type": "service",
    "path": "auth/kubernetes/login",
    "num_uses": 0
  }
}
```

| Field in `data` | Interpretation |
| --- | --- |
| `ttl` | Seconds remaining **at lookup time**; this value decreases over time. |
| `renewable` | Renewal eligibility at lookup time; actual conditions must still be verified. |
| `expire_time` | Expiration timestamp reported by Vault; shifts when the token is renewed. |
| `creation_ttl` | TTL when the token was created/issued; not necessarily the maximum renewal ceiling. |
| `explicit_max_ttl` | Explicitly declared max TTL cap if any. A value of `0` does not mean infinite renewal. |
| `type` | `service` or `batch`; batch tokens do not support service-token renewal. |
| `policies`, `token_policies`, `identity_policies` | Policies associated with the token; do not replace path-level capability checks. |
| `num_uses` | Usage count limit if configured; `0` typically means unlimited by this counter. |
| `path` | Path that created the token, helping identify the authentication method. |

CLI command to inspect the current token:

```bash
# VAULT_ADDR and VAULT_TOKEN are already configured in a secure environment.
vault token lookup
```

**Important note:** `lookup-self` queries can fail if blocked by ACLs. A `403` means calling the self-lookup endpoint was denied—it does not necessarily prove all other permissions of the token are denied. Also, an expired or revoked token generally cannot look itself up.

### 3.1. Remaining TTL Differs from Initial TTL

If `auth.lease_duration = 1800` at login, then 10 minutes later `lookup-self` may return `data.ttl` around 1200 seconds. Do not assume the app still has 30 minutes left simply because you cached the earlier login response. Likewise, do not rely solely on the client clock: use the TTL Vault just returned, account for latency, and re-check after renewal.

## 4. Using `sys/capabilities-self` to Check Effective Permissions

The `sys/capabilities-self` API lets you ask Vault: **which capabilities does the active token hold on these paths?** Example:

```http
POST /v1/sys/capabilities-self
X-Vault-Token: <CURRENT_TOKEN>
Content-Type: application/json

{
  "paths": [
    "secret/data/payments/config",
    "secret/metadata/payments",
    "auth/token/renew-self",
    "transit/encrypt/orders"
  ]
}
```

Suppose Vault determines effective permissions as follows (data portion illustrated):

```json
{
  "secret/data/payments/config": ["read"],
  "secret/metadata/payments": ["deny"],
  "auth/token/renew-self": ["update"],
  "transit/encrypt/orders": ["deny"]
}
```

From this output you can conclude: the token may read payments config, may not list secrets under payments, and may not call Transit encrypt. The token holds `update` on `auth/token/renew-self`, **yet you must still verify `renewable` and TTL limits** before expecting renewal to work.

Vault may format responses slightly differently between single-path and multi-path queries; verify the exact structure for your Vault endpoint and version during integration. The core check is **the requested path** and its corresponding capability list.

Equivalent CLI commands to inspect permissions on an API path:

```bash
vault token capabilities secret/data/payments/config
vault token capabilities auth/token/renew-self
```

Distinguish clearly:

- **`lookup-self`** returns lifecycle details, token type, and policy lists.
- **`capabilities-self`** returns effective permissions for specific API paths.
- **Actual API calls** can still fail if the token expires between calls, uses the wrong namespace/mount, violates environment constraints, exhausts use limits, or hits secrets-engine conditions. Capabilities are diagnostic checks, not a guarantee that subsequent calls always succeed.

Never send an entire catalog of paths or dump policy probes into logs; check only the endpoints the workload genuinely needs.

## 5. Token Renewal Conditions: More Than a `renewable` Flag

`renewable: true` means you can **attempt renewal**; for it to succeed, several conditions apply:

1. **Token is still valid:** not past TTL, not revoked, and not invalidated by use limits or related constraints.
2. **Token type supports renewal:** service tokens can be configured for renewal; batch tokens do not renew like service tokens.
3. **Policy allows the renew operation:** for the active token itself, `auth/token/renew-self` typically requires the `update` capability.
4. **TTL remains within limits:** `max_ttl`, `explicit_max_ttl`, auth mount config, token role, parent token lifecycle, and Vault rules can limit additional lifetime.
5. **Suitable token issuance mechanism:** periodic tokens can be renewed per period while conditions hold; ordinary tokens can hit their max ceiling and require re-authentication.

Example request to renew the currently active token:

```http
POST /v1/auth/token/renew-self
X-Vault-Token: <CURRENT_TOKEN>
Content-Type: application/json

{
  "increment": "30m"
}
```

`increment` is the **requested** duration, not a duration Vault is forced to grant. After a successful renewal, read the new TTL from the renewal response (typically under `auth.lease_duration` for token renewal APIs) or call `auth/token/lookup-self` to verify. Never treat the requested `"30m"` as the actual granted TTL.

### 5.1. Distinguishing TTL Limits

| Concept | Meaning | Key point to remember |
| --- | --- | --- |
| `auth.lease_duration` at login | Initial token TTL when issued. | Does not automatically stay valid just because you kept the login response. |
| `data.ttl` from `lookup-self` | Remaining lifetime of the token. | Counts down every second and changes after renewal. |
| `data.creation_ttl` | TTL when the token was created. | Not necessarily the maximum ceiling. |
| `data.explicit_max_ttl` | Explicitly declared max TTL cap if non-zero. | `0` does not erase other TTL ceilings. |
| `increment` on renew | Additional duration requested. | Vault may grant less or reject it. |
| Top-level `lease_duration` in dynamic secret response | Dynamic secret TTL. | This is a **different lease** from the token TTL. |

For example, a token may be issued with a 30-minute TTL and `renewable: true`, yet once it hits the maximum allowed total TTL, renewal fails or extends less than expected. At that point, the workload must re-authenticate using its valid auth method.

### 5.2. Token Renewal and Secret Lease Renewal Are Two Different Operations

| Target | Typical endpoint/mechanism | When to use |
| --- | --- | --- |
| Current token | `auth/token/renew-self` | Extend the auth session while Vault permits it. |
| Another token | `auth/token/renew` with proper permissions | Authorized administrative or token-lifecycle workflows. |
| Dynamic secret with `lease_id` | `sys/leases/renew` or Spring Vault lease lifecycle | Renew dynamic credentials when supported by the engine. |
| Static KV secret | No dynamic lease to renew via `lease_id` | Manage secret updates/rotations per business logic. |

Renewing a token does not extend issued database credentials indefinitely; conversely, a valid credential lease does not guarantee the token used to read Vault remains valid. The application must track both lifecycles separately.

## 6. Inspecting Status and Capabilities with `VaultTemplate`

Spring Vault provides `VaultOperations` / `VaultTemplate` to call Vault APIs. The following example inspects **the actual token currently used by `VaultTemplate`** without exposing the token externally:

```java
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class VaultTokenInspector {
    private final VaultOperations vault;

    public VaultTokenInspector(VaultOperations vault) {
        this.vault = vault;
    }

    public TokenSnapshot lookupCurrentToken() {
        VaultResponse response = vault.read("auth/token/lookup-self");
        Map<String, Object> info = requireData(response);

        Object ttlValue = info.get("ttl");
        Object renewableValue = info.get("renewable");
        Object typeValue = info.get("type");

        if (!(ttlValue instanceof Number)
                || !(renewableValue instanceof Boolean)
                || !(typeValue instanceof String)) {
            throw new IllegalStateException("Token lookup response is missing required fields");
        }

        return new TokenSnapshot(
                ((Number) ttlValue).longValue(),
                (Boolean) renewableValue,
                (String) typeValue);
    }

    public Set<String> capabilitiesFor(String apiPath) {
        // Only use an apiPath selected by the application from a trusted path list.
        VaultResponse response = vault.write(
                "sys/capabilities-self",
                Map.of("paths", List.of(apiPath)));
        Map<String, Object> data = requireData(response);

        // Single-path responses may provide "capabilities" or key by the path itself.
        Object value = data.get(apiPath);
        if (value == null) {
            value = data.get("capabilities");
        }
        if (!(value instanceof Collection<?>)) {
            throw new IllegalStateException("Invalid capabilities response");
        }

        return ((Collection<?>) value).stream()
                .map(String::valueOf)
                .collect(Collectors.toUnmodifiableSet());
    }

    private static Map<String, Object> requireData(VaultResponse response) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault did not return requested data");
        }
        return response.getData();
    }

    public record TokenSnapshot(long ttlSeconds, boolean renewable, String type) {
        public boolean canAttemptRenewal() {
            return ttlSeconds > 0 && renewable && "service".equals(type);
        }
    }
}
```

Example usage with a `VaultTemplate` configured for authentication and TLS:

```java
VaultTokenInspector inspector = new VaultTokenInspector(vaultTemplate);

VaultTokenInspector.TokenSnapshot token = inspector.lookupCurrentToken();
Set<String> rights = inspector.capabilitiesFor("secret/data/payments/config");

if (!rights.contains("read")) {
    throw new IllegalStateException("Workload lacks permission to read payments config");
}

// Log only non-sensitive data for monitoring:
System.out.printf("tokenType=%s, ttlSeconds=%d, renewable=%s%n",
        token.type(), token.ttlSeconds(), token.renewable());
```

`canAttemptRenewal()` is only a preliminary check for whether **renewal can be attempted**. It does not replace the actual renewal flow or Vault's maximum lifetime caps. When `lookup-self` or `capabilities-self` is denied, Spring Vault may throw an HTTP exception (such as `VaultException`) rather than returning an empty `VaultResponse`; application code should classify exceptions when calling these methods.

### 6.1. Token Lifecycle in Spring Vault

In applications using workload authentication, let `SessionManager` manage the active token. `LifecycleAwareSessionManager` manages sessions, including token lifecycles and renewal when configuration conditions are met. `ClientAuthentication` (such as AppRole or Kubernetes) supplies how new tokens are acquired.

An expected flow:

```mermaid
flowchart TD
    A[Workload logs in using configured method] --> B[SessionManager holds session/token]
    B --> C[Inspect needed TTL and capabilities]
    C --> D{Token still valid?}
    D -->|Yes| E[VaultTemplate calls KV/Transit/PKI]
    E --> F{Need to keep session alive?}
    F -->|Not yet| E
    F -->|Yes| G{Renewable?}
    G -->|Yes| H[Request renew and verify new TTL]
    H -->|Succeeded| E
    H -->|Failed| I[Workload re-authenticates]
    G -->|No| I
    D -->|No| I
    I --> B
```

In business code, never manually call `auth/token/renew-self` at the same time the session manager manages renewal for the same token without explicit synchronization. External manual renewals can cause the session manager's tracked TTL state to drift out of sync. If the application only needs secrets, let the standard session manager handle renewal/re-login; the lookup APIs covered here serve permission checks, observability, and diagnostics.

If a workload uses a pre-configured static token instead of a re-login mechanism, establish a valid token rotation workflow before expiration. Failed renewals cannot be fixed simply by increasing retry counts.

## 7. Strategy When a Token Is Nearing Expiration

Suppose `lookup-self` returns 180 seconds of remaining TTL, `renewable = true`, and type `service`. The application should:

1. Verify that lifecycle session management is active and the workload can re-authenticate.
2. Ensure `update` permission on `auth/token/renew-self` if renewing via that endpoint.
3. Request renewal **before** the token hits zero TTL with a safety margin appropriate for network latency and system load.
4. Confirm the actual post-renewal TTL. If renewal fails due to lifecycle limits, use workload authentication to obtain a new token.
5. Retry only on transient errors with bounded backoff; never retry infinitely on `403` or revoked tokens.

| Scenario | Assessment | Recommended action |
| --- | --- | --- |
| `renewable: false` | Token is not marked as renewable. | Prepare for re-authentication or token rotation; do not repeatedly call renew. |
| `renewable: true` but `deny` capability on `renew-self` | Insufficient permissions to call the endpoint. | Review workload policy if business needs truly require renewal. |
| Renewal succeeds, yet TTL increases less than requested | Likely capped by policy/TTL limits. | Use the TTL returned by Vault to schedule the next check. |
| `403 permission denied` reading KV | Missing ACL, wrong path/namespace, or invalid token. | Check actual API path and token status; never print the token. |
| `403` calling `lookup-self` | Lookup endpoint restricted or token already invalid. | Check policy and session setup; do not assume KV is also forbidden. |
| Token expired/revoked | Requests using old token fail. | Re-login using valid workload identity; do not try to renew the old token. |
| `lookup-self` returns positive `num_uses` | Token has a usage count limit. | Do not rely solely on TTL to judge continued usability. |

### 7.1. Operational and Monitoring Principles

Only log/trace safe fields: auth method type, sanitized endpoint name, status code, processing latency, numeric TTL, renewable flag, and renewal/re-login outcome. Track failed renewal counts, `403` counts by operation type, and remaining TTL before session replacement.

Never log `client_token`, `accessor`, secret-bearing `data` payloads, workload JWTs, AppRole SecretIDs, or full lookup responses (which can include sensitive identifiers). Set alerts on repeated renewal or re-login failures so the application never silently loses secret access.

## 8. Testing Permissions and Renewal in Integration Environments

You can use a test Vault instance, Testcontainers, or an isolated dev Vault to create two workload roles with distinct policies. Never use a root token for least-privilege tests, because root bypasses many ACLs that real applications must obey.

| Test case | Input conditions | Expected result |
| --- | --- | --- |
| Minimal read permission | Token has `read` on `secret/data/payments/config`. | `capabilities-self` reports `read`; secret read succeeds. |
| Missing list permission | Token lacks `list` on `secret/metadata/payments`. | Capability check returns `deny`/no `list`; list API is rejected. |
| Missing Transit permission | Token only has KV read. | `transit/encrypt/orders` lacks `update` capability; encrypt call is rejected. |
| Renewable token | Service token with remaining TTL and renew permission. | Renewal succeeds within limits; post-renewal TTL is verified. |
| Non-renewable token | Token issued with `renewable = false`. | Application chooses re-auth/rotation instead of relying on renewal. |
| Expired or revoked token | Token is no longer valid. | API calls fail; re-authentication runs if available. |
| Wrong KV v2 path | Check `secret/payments/config` instead of `secret/data/payments/config`. | Reveals capability result does not reflect KV v2 read access. |

For reliable testing, verify both **capability responses** and **real Vault operations**. Short-TTL token tests need timing buffers; never assume a token expires on the exact millisecond of the test runner's clock. After each test, revoke test tokens/leases and clean up test secrets with proper permissions.

## 9. Self-Check Practice Scenarios

### Scenario A: Token Has Permissions Yet Cannot Renew

Vault `lookup-self` returns:

```json
{
  "data": {
    "ttl": 450,
    "renewable": false,
    "type": "service",
    "policies": ["payments-reader"]
  }
}
```

Meanwhile, `capabilities-self` for `auth/token/renew-self` returns `["update"]`. Should you always call renew with a 30-minute increment?

**Answer:** No. The `update` capability allows calling the endpoint per ACLs, yet `renewable: false` indicates the token is currently not eligible for renewal. The application must prepare to re-authenticate via workload identity or use its designed rotation mechanism.

### Scenario B: Token Is Renewable Yet Cannot Read KV

`lookup-self` returns `ttl = 1200`, `renewable = true`. Capability on `secret/data/payments/config` is `["deny"]`.

**Answer:** The token is alive and renewable, yet cannot read that KV path. Renewing the token does not grant extra permissions. Grant the proper policy to the workload if reading is required, or fix the API path if querying the wrong mount/version.

### Scenario C: Distinguishing Token TTL from Database Lease

After login, `auth.lease_duration = 3600`. The application calls `database/creds/reporting` and receives `lease_duration = 900`, `lease_id = "database/creds/reporting/abc"`, `renewable = true`.

**Answer:** The initial token lives about 3,600 seconds, whereas the database credential carries roughly a 900-second lease. Token renewal serves the authentication lifecycle; the credential requires tracking its own lease and updating the connection pool when credentials rotate. Never use `auth/token/renew-self` in place of renewing a database lease.

### Scenario D: Granted Less Renewal Time Than Requested

The application requests a 1-hour increment; Vault accepts it, yet the new TTL is only 10 minutes.

**Answer:** Increment is not a guarantee. Use the actual TTL returned by Vault, inspect TTL ceilings, and prepare to re-authenticate before expiration; never assume a full 1-hour extension was granted.

## 10. Key Takeaways

- **Inspecting tokens:** `auth/token/lookup-self` reveals remaining TTL, `renewable`, token type, and policy info.
- **Inspecting permissions:** `sys/capabilities-self` returns effective capabilities for **specific API paths**; for KV v2, remember `/data/` and `/metadata/`.
- **Checking renewability:** consider valid state, `renewable`, token type, renew capability, and TTL limits together.
- **Renewing the right object:** tokens via `auth/token/renew-self`; dynamic secret leases follow their own lifecycle.
- **Spring Vault integration:** use `VaultTemplate` to inspect when needed, pairing `ClientAuthentication` and `SessionManager` to manage sessions, renewals, and re-authentication.
- **Security and testing:** grant least privilege, test using real workload tokens, and never expose tokens or secrets in logs.

By clearly separating **effective capabilities** from **token lifecycle**, Java applications can proactively verify permitted operations, predict when re-authentication is needed, and handle errors cleanly when working with Vault.
