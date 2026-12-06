# Lifetime, Max TTL, and Server-Enforced Renewal Limits

When a Java application accesses **HashiCorp Vault** via **Spring Vault**, login tokens and dynamic credentials typically carry a **Time To Live (TTL)**. The application can ask Vault to extend a token or lease, yet **Vault alone decides the approved TTL**. Therefore, requesting "extend by 1 hour" does not mean the server always grants a full extra hour, even when the initial response includes `renewable: true`.

This lesson belongs to the **Sessions and Token Lifecycle** chapter of the **SPRING_VAULT** module. We will distinguish current TTL, default TTL, max TTL, explicit max TTL, and periodic tokens; inspect server-imposed caps during issuance or renewal; and apply this to `VaultTemplate`, `LifecycleAwareSessionManager`, workload authentication, and real error scenarios.

## 1. Actual TTL is remaining time, not a promise of infinite renewal

Vault uses TTL to limit how long a token or dynamic secret remains valid. A regular token might be issued with a 30-minute TTL; if not renewed in time, the token expires and Vault can revoke both the token and its associated leases. Being revoked differs from merely timing out: an administrator or an authorized operation can **revoke immediately** even while TTL remains.

For example, an AppRole/Kubernetes login might return:

```json
{
  "auth": {
    "client_token": "<REDACTED>",
    "policies": ["default", "payments-read"],
    "lease_duration": 1800,
    "renewable": true,
    "token_type": "service"
  },
  "data": null,
  "lease_id": "",
  "lease_duration": 0
}
```

Meaning:

- `auth.lease_duration = 1800`: the newly issued **token** TTL is approximately 1,800 seconds (30 minutes), measured at response time.
- `auth.renewable = true`: the token may **request** renewal if conditions allow; it does not mean renewal lasts forever.
- `auth.token_type = "service"`: service tokens can support renewal. Batch tokens are not renewed like service tokens.
- `lease_duration = 0` at the **response root** is not the TTL of the newly issued token; do not confuse it with `auth.lease_duration`.

After 10 minutes, the token's remaining lifetime does not magically stay at 30 minutes. Looking up the token then will reflect the decreased TTL unless the token was renewed in the meantime.

### 1.1. Related but distinct concepts

| Concept | Meaning | Common pitfalls |
| --- | --- | --- |
| **Current TTL** (`ttl` on lookup) | Seconds the token remains valid **at the exact moment of lookup**. | Do not mistake login-time TTL for current TTL. |
| **Default TTL** | System/mount default TTL when a request omits a specific value. | Not a guaranteed value for every auth role. |
| **Requested TTL / increment** | Duration the application or operator **requests** on issuance or renewal. | Does not force Vault to approve that exact duration. |
| **Maximum TTL (max TTL)** | Upper limit computed by Vault from system, mount, and auth method/role config. | For standard tokens, caps **total token age**, not reset on each renewal. |
| **Explicit max TTL** | Hard absolute lifetime cap attached directly to the token. | Cannot be bypassed via renewal; applies even to periodic tokens. |
| **Period** | TTL cycle of a **periodic token**; each valid renewal resets TTL to the period. | Do not assume periodic tokens are exempt from all other limits. |
| **Renewable flag** | Indicates the object is marked eligible to request renewal. | Renewal still depends on token type, policies, timing, and max TTL. |

Vault has server-level defaults for `default_lease_ttl` and `max_lease_ttl`. The default configuration is commonly **768 hours (32 days)**, though real deployments can change these values, and individual auth/secrets mounts can override them. Never hardcode 32 days in an application as an immutable rule.

## 2. Who decides TTL? Configuration layers on the Vault server

For a **regular token** (non-periodic and without an explicit max TTL), when issuing or renewing a token, Vault evaluates multiple configuration layers.

```mermaid
flowchart TD
    A[Workload requests token/renew] --> B[Auth method and role propose TTL]
    B --> C[Vault applies server default TTL and max TTL]
    C --> D[Vault applies auth mount tuning]
    D --> E[Vault checks limits imposed by auth method/role]
    E --> F[Checks token age, max TTL, and other conditions]
    F --> G{Can issue/renew?}
    G -->|Yes| H[Return actual approved TTL]
    G -->|No| I[Reject or token can no longer be extended]
```

Layers to distinguish:

1. **Server:** `default_lease_ttl` and `max_lease_ttl` in Vault server config. This is the baseline when no override applies.
2. **Mount:** an auth mount (such as `auth/approle/`, `auth/kubernetes/`) has its own `default_lease_ttl` and `max_lease_ttl` configured via `vault auth tune`. A mount can override system max TTL; depending on its value, it may be shorter or longer than system max.
3. **Auth method/role:** a login role can propose TTL and max TTL values smaller than mount limits; for instance, AppRole has `token_ttl` and `token_max_ttl`.
4. **Token itself:** a token may carry `explicit_max_ttl`, `period`, token type, usage limits, parent-child relationships, and other constraints.
5. **At renewal time:** Vault compares how long the token has lived, active caps, and the requested `increment`; it may grant less or reject.

**Key point:** for regular tokens, **max TTL bounds total lifetime measured from token creation**, whereas **current TTL is the interval until the next expiration**. Each renewal typically resets the remaining validity interval as decided by Vault, **without resetting the token's creation timestamp**.

### 2.1. Example AppRole with 30-minute default TTL and 2-hour max TTL

Assuming an operator holds administrative permissions in a test environment:

```bash
# View TTL settings of the AppRole auth mount.
vault read sys/auth/approle/tune

# Set mount TTL limits in the lab.
vault auth tune -default-lease-ttl=30m -max-lease-ttl=2h approle/

# Define a role issuing service tokens with a proposed 30-minute TTL
# and a 2-hour maximum lifetime limit.
vault write auth/approle/role/payments-service \
  token_policies="payments-read" \
  token_ttl="30m" \
  token_max_ttl="2h"

# Verify role configuration.
vault read auth/approle/role/payments-service
```

The commands above illustrate configuring an already enabled auth mount with an existing `payments-read` policy. Mount names and operator permissions vary by system. If an auth mount is already used in production, changing TTLs affects tokens issued/renewed according to Vault's rules; evaluate the impact before modifying.

From this example configuration, when AppRole issues a **regular token** at 09:00, it may receive a 30-minute TTL subject to a 2-hour total lifetime cap, i.e., until roughly 11:00. In reality Vault calculates from all active configuration; only while those assumed bounds stay unchanged do these fixed timestamps hold.

## 3. Timeline example: why does a 1-hour request only get 20 minutes?

Suppose a regular token is created at **09:00** with an initial 30-minute TTL, an effective **2-hour** max TTL, and renewal permitted. Follow renewals in an environment where configuration does not change:

| Time | Token age | Request or state | Possible Vault grant |
| --- | --- | --- | --- |
| **09:00** | 0 min | Login. Proposed TTL 30 minutes. | Token expires around 09:30 if not renewed. |
| **09:20** | 20 min | Request renew with `increment=30m`. | May grant ~30-minute TTL, valid until 09:50. |
| **09:40** | 40 min | Request renew for another 70 minutes. | May grant ~70-minute TTL, valid until 10:50. |
| **10:40** | 100 min | Request renew for another 60 minutes. | **Only ~20 minutes max left** before the 11:00 max TTL. |
| **11:00** | 120 min | Hit the 2-hour max TTL limit. | Regular token can no longer be extended under the assumed limits. Workload needs a new token. |

This is an illustrative timeline, not an exact algorithm for every token type. Mount and auth method limits can change; some auth methods also enforce their own constraints. **The TTL Vault returns after each renewal is the only reliable number for operational scheduling.**

```text
Create token     Renew           Renew             Renew             Max TTL
09:00            09:20           09:40             10:40             11:00
  |----------------|---------------|-----------------|------------------|
  | TTL 30m        | TTL 30m       | TTL 70m         | Only ~20m left   |
  |                |               |                 |                  |
  +-------------------------- 2-hour maximum lifetime ------------------+
```

If an application treats `increment=3600` (1 hour) as the actual TTL after the 10:40 renewal, it may try to use the token past 11:00 and receive 403 errors. The right approach is to **read the TTL Vault granted**, recognize the remaining time is short, and prepare to **re-login**.

### 3.1. Max TTL can be recomputed at renewal time

In Vault's design, **standard maximum TTL is an effective value derived from current configuration**, which can change between renewals. Modifying auth mount tuning, token-issuing policies, or auth role config can affect subsequent renewals. Consequently, `token lookup` usually does not expose a simple static `max_ttl` field for every token; check server configuration and renewal responses.

Do not compute "remaining max TTL" simply as `creation_ttl - age`: `creation_ttl` is the **creation-time** TTL, not max TTL. Likewise, do not assume `explicit_max_ttl = 0` means unlimited; it only indicates **no explicit max TTL** was set directly on the token.

## 4. Explicit max TTL: a hard lifetime ceiling on the token

In some cases, an operator or auth method issues a token with **`explicit_max_ttl`**. This is a hard lifetime ceiling **measured from token creation**, cannot be extended via renewal, and **does not automatically change** if system/mount max TTL is adjusted.

Example (only for users authorized to create tokens in the lab):

```bash
# Create a service token with an initial 20-minute TTL,
# which must strictly never live beyond 1 hour from creation.
vault token create \
  -type=service \
  -ttl=20m \
  -explicit-max-ttl=1h \
  -policy=payments-read
```

Model:

- If the token is created at 14:00, its initial TTL may be 20 minutes.
- Each valid renewal extends the immediate expiration time.
- No matter how many times it is renewed, the token cannot remain active past its explicit max TTL boundary at **15:00**.
- Approaching 15:00, renewal responses may return a shorter TTL than requested; once the ceiling is hit, the token can no longer be renewed.

Do not treat explicit max TTL as "adding 1 hour after each renewal." It is a **hard cap on total lifetime**.

### 4.1. Distinguishing three easily confused fields in lookup

A token lookup result may contain:

```json
{
  "data": {
    "ttl": 720,
    "creation_ttl": 1200,
    "explicit_max_ttl": 3600,
    "renewable": true,
    "type": "service",
    "expire_time": "2026-11-25T09:12:00Z"
  }
}
```

| Field | Meaning in the example |
| --- | --- |
| `ttl: 720` | Token currently has ~12 minutes left **at lookup time**. |
| `creation_ttl: 1200` | Initial TTL when the token was created was 20 minutes. |
| `explicit_max_ttl: 3600` | Total lifetime is capped at 60 minutes from creation. |
| `renewable: true` | Renewal may be requested while the token is valid and limits permit. |
| `expire_time` | Expiration timestamp **in the current state**; updates after renewal but never past the explicit max TTL ceiling. |

Timestamps are shown only for format illustration. In real observations, fields can vary by token type and API version.

## 5. Periodic tokens: TTL resets per period, still controlled by Vault

**Periodic tokens** are intended for long-running workloads. Instead of applying the normal total lifetime cap, Vault assigns a **period** such as `30m`. On each successful renewal **before expiration**, the TTL resets to the configured period.

Suppose Vault issues a periodic token with `period = 30m`:

```text
09:00     Periodic token issued: TTL ~30m
09:20     Renewal succeeds: TTL resets to ~30m
09:40     Renewal succeeds: TTL resets to ~30m
...       Continues while token remains valid and each renewal is accepted
```

Without an explicit max TTL, a periodic token can be renewed continuously over a long time as long as all Vault conditions remain satisfied. However:

- **If a renewal window is missed and the token expires**, a dead token cannot be "renewed back to life."
- **If the token is revoked**, renewal cannot rescue it.
- **If `explicit_max_ttl` is set**, the periodic token still stops when it hits that ceiling.
- **If the token depends on a parent token that becomes invalid**, child tokens may be revoked via the parent-child relationship; periodic does not exempt this rule.
- **If role/configuration/capabilities change**, the next renewal may be rejected.

An operator with special privileges in a lab can create a periodic token:

```bash
# May require root/sudo or appropriate permissions via a token role.
vault token create -period=30m -policy=payments-read
```

In real operations, an auth method like AppRole can be configured via a role to issue periodic tokens; design policies and permissions carefully. Never create periodic tokens merely to bypass organizational credential lifetime rules.

| Token type | Renewable? | Lifetime limit |
| --- | --- | --- |
| Regular service token, `renewable=true` | May request renewal. | Subject to effective max TTL from system/mount/auth role. |
| Service token with explicit max TTL | May request renewal if conditions hold. | **Never exceeds** explicit max TTL. |
| Periodic service token | May request renewal per period. | Exempt from normal max TTL cap of regular tokens, **but still bound by explicit max TTL if set**. |
| Batch token | Not renewable via service token mechanism. | Fixed TTL; no periodic renewal. |
| Non-expiring root token | No normal TTL when issued as non-expiring. | Special administrative case; never use for application sessions. |

## 6. Checking current TTL via CLI and HTTP API

When you need to check how long the **currently active** token has left, use `auth/token/lookup-self`. In the CLI example below, `VAULT_ADDR` and `VAULT_TOKEN` are assumed to be set securely, and the token has `lookup-self` permission.

```bash
# Inspect current token information (full output may contain metadata).
vault token lookup

# Extract only lifecycle parameters to monitor without printing the client token.
vault token lookup -format=json \
  | jq '.data | {ttl, creation_ttl, explicit_max_ttl, period, renewable, type, expire_time}'
```

Equivalent API:

```http
GET /v1/auth/token/lookup-self
X-Vault-Token: <CURRENT_TOKEN>
```

Key fields:

| Field in `data` | How to read |
| --- | --- |
| `ttl` | Remaining TTL in seconds, counting down over time. |
| `renewable` | Whether the token can request renewal. |
| `type` | `service` or `batch`. |
| `creation_ttl` | Initial TTL of the token; not max TTL. |
| `explicit_max_ttl` | Hard lifetime limit if configured. |
| `period` | Cycle period of a periodic token, if applicable. |
| `expire_time` | Current expiration timestamp; updates after a successful renewal. |
| `num_uses` | If usage-limited, the token may become invalid before TTL hits 0. |

`renewable=true` does not prove the token has permission to call `auth/token/renew-self`. If policy blocks that endpoint or the token has reached its cap, renewal still fails. Likewise, `lookup-self` can return 403 due to policy or an invalid token; the application must handle the error rather than defaulting TTL to 0.

## 7. Renewal requests: Vault may grant less than requested

To renew **the exact current token**:

```http
POST /v1/auth/token/renew-self
X-Vault-Token: <CURRENT_TOKEN>
Content-Type: application/json

{
  "increment": "30m"
}
```

The Vault CLI equivalent:

```bash
# Request a 30-minute extension for the active token.
vault token renew -increment=30m

# Re-read the token's TTL after renewal without printing the token.
vault token lookup -format=json | jq '.data | {ttl, expire_time, renewable}'
```

Distinctions:

1. `increment` is the **caller's desired duration**, not a guaranteed TTL.
2. Vault determines the **actual TTL** based on max TTL/period/explicit max TTL and current auth conditions.
3. You may receive a TTL **shorter than** `increment`, a warning, or an error.
4. After renewal, always rely on **the server-returned TTL or a fresh self-lookup** to schedule next steps.
5. If TTL no longer increases after renewal or approaches its cap, prepare to **re-authenticate for a new token** if the auth method supports it.

A `403` error can happen due to an invalid token, missing permissions, exceeding limits, or revocation. Do not retry infinitely or automatically raise `increment` trying to bypass TTL caps.

### 7.1. Permission to call the renew endpoint

A workload using its own token to renew typically needs the `update` capability on:

```hcl
path "auth/token/renew-self" {
  capabilities = ["update"]
}
```

Many environments grant this permission through Vault's `default` policy, but never assume every deployment preserves the default policy unmodified. Add this policy explicitly only when needed and after reviewing the session management mechanism.

**Note:** a policy allowing `renew-self` does not make a token marked `renewable=false` become renewable. ACL permissions, token type, and TTL caps are **separate** conditions.

### 7.2. Post-renewal validation rules

An application can apply decision rules such as:

```text
If renew returns 403 or the token has expired:
    -> Do not keep retrying renew with the old token
    -> Trigger re-login (if supported by the workload)

If renew succeeds and the new TTL suffices for the next cycle:
    -> Schedule next renewal based on the new TTL and safety margin

If renew succeeds but the new TTL is too short or did not grow:
    -> Expect max TTL/explicit max TTL is near
    -> Prepare re-login and swap token before expiration

On network/5xx error:
    -> Bounded retry with backoff while safety margin remains
    -> Observe token state and distinguish transient errors from rejections
```

Never reuse a revoked token. Expiration is evaluated server-side by Vault; the application should keep a **safety margin** to absorb network latency, processing time, and clock skew.

## 8. How Spring Vault manages sessions when max TTL hits its ceiling

Spring Vault provides `ClientAuthentication` to acquire tokens via workload authentication (AppRole, Kubernetes, AWS, GCP, etc.), `SessionManager` to supply tokens to `VaultTemplate` calls, and `LifecycleAwareSessionManager` to track token lifecycle.

With a lifecycle-aware session manager:

- When no token exists yet, the session manager calls `ClientAuthentication` to log in.
- If it receives a `LoginToken` with TTL and renewability metadata, Spring Vault uses that information to manage renewals.
- When the token can no longer be renewed or hits its final cap, the session manager can **re-login** to acquire a new token if the authentication method remains functional.
- With `TokenAuthentication` providing a plain `VaultToken`, TTL/renewable info may be fetched via self-lookup when enabled; a static token does not turn into a login method capable of issuing new tokens.
- When the application shuts down, session management has revocation rules for login-acquired tokens; actual behavior depends on token type and configuration.

Therefore, when using Spring Vault, let one **consistent session management mechanism** own renewal and re-login. Avoid letting `LifecycleAwareSessionManager` auto-renew while simultaneously calling `auth/token/renew-self` manually from multiple threads: the TTL tracked by different components can fall out of sync.

### 8.1. Java example: read-only token state inspection without manual renewal

This Java snippet uses `VaultOperations` to inspect the current TTL of the token Spring Vault is using. It **never exposes the token** and can be used in health checks or runtime diagnostics:

```java
import java.util.Map;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class VaultTokenTtlInspector {
    private final VaultOperations vault;

    public VaultTokenTtlInspector(VaultOperations vault) {
        this.vault = vault;
    }

    public TokenState lookupCurrentToken() {
        VaultResponse response = vault.read("auth/token/lookup-self");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault returned no token info");
        }

        Map<String, Object> data = response.getData();
        Object ttl = data.get("ttl");
        Object renewable = data.get("renewable");
        Object type = data.get("type");

        if (!(ttl instanceof Number)
                || !(renewable instanceof Boolean)
                || !(type instanceof String)) {
            throw new IllegalStateException("Invalid token lookup response");
        }

        return new TokenState(
                ((Number) ttl).longValue(),
                (Boolean) renewable,
                (String) type);
    }

    public record TokenState(long ttlSeconds, boolean renewable, String type) {
        public boolean canRequestRenew() {
            return ttlSeconds > 0 && renewable && "service".equals(type);
        }
    }
}
```

Example usage:

```java
VaultTokenTtlInspector inspector = new VaultTokenTtlInspector(vaultTemplate);
VaultTokenTtlInspector.TokenState state = inspector.lookupCurrentToken();

System.out.printf("Token TTL=%d s, renewable=%s, type=%s%n",
        state.ttlSeconds(), state.renewable(), state.type());

if (state.ttlSeconds() < 120) {
    // Observe/alert: session is approaching expiration.
    // SessionManager remains responsible for renewing or re-logging in.
}
```

`state.canRequestRenew()` only reflects **preliminary conditions**: the token still has positive TTL, is marked renewable, and is a service token. It cannot check every server-side max TTL or policy. Never treat this result as proof that a renewal will definitely succeed.

If Vault returns `403` to `lookup-self` or connectivity fails, `vault.read(...)` may throw an exception rather than returning an empty `VaultResponse`. Health checks should separate authentication, authorization, and network errors, and must never let exceptions log bearer tokens or full secret bodies.

### 8.2. Why Java code should not hardcode "renewal interval = login TTL"?

The snippet below demonstrates flawed logic:

```java
// Logically wrong: login-time TTL is not remaining time forever.
long ttlFromFirstLogin = 1800L;
// After each renewal, you cannot assume another 1800 seconds was granted.
```

Instead of caching old TTLs and projecting endlessly, let the session manager manage the token and inspect renewal outcomes. In admin/lab code that calls the renew API directly, always read the TTL from the response or a fresh lookup and reschedule from the actual result.

Spring Vault also provides `SecretLeaseContainer` to manage leases of **dynamic secrets**. This is a **different lifecycle** from the session token: renewing the token does not automatically renew database credential leases; conversely, old credentials with valid leases may still be revoked when the issuing token expires.

## 9. Distinguishing token limits from dynamic secret lease limits

When reading a dynamic database secret, Vault may return:

```json
{
  "lease_id": "database/creds/reporting/abc123",
  "lease_duration": 900,
  "renewable": true,
  "data": {
    "username": "v-reporting-abc",
    "password": "<REDACTED>"
  },
  "auth": null
}
```

The **outer** `lease_duration = 900` means the dynamic credential has a lease of ~15 minutes. It does not describe the current TTL of the Vault token used to read that credential.

| Object | Where to read TTL | Control mechanism | Mistake from confusion |
| --- | --- | --- | --- |
| Vault session token | `auth.lease_duration` at login; `data.ttl` at `lookup-self`. | `auth/token/renew-self` or session manager. | Renewing the token and assuming database credentials live longer. |
| Dynamic secret lease | `lease_duration`, `lease_id`, `renewable` in secret response. | `sys/leases/renew` or `SecretLeaseContainer` depending on engine. | Renewing the secret while ignoring the TTL of the managing token. |
| Static KV v1/v2 secret | Usually no dynamic lease ID to renew. | Rotate values/versions through application workflows. | Sending a lease renew request for KV with `lease_id=""`. |
| PKI certificate | Lease if issued, plus certificate validity (`not_after`). | Manage both lease and X.509 expiration date. | Checking only lease TTL and forgetting X.509 expiry. |

When the token that generated dynamic secrets is **revoked** or **expires**, leases tied to it can be revoked by dependency. Therefore, as a token approaches max TTL, in addition to re-logging in, the application must account for connection pools or clients holding dynamic credentials issued under the old token.

Secret engine lease lifetimes also follow their own default TTL, max TTL, and tuning, which may differ from the token-issuing auth mount. Never add or conflate the two limits.

## 10. Operational scenarios and troubleshooting table

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| Requested 60-minute renewal, new TTL is only 10 minutes | Token is near max TTL or explicit max TTL. | Use the new TTL and schedule re-login before expiry. |
| Token reports `renewable=true`, yet renew gets 403 | Missing `update` on `renew-self`, revoked token, or unmet conditions. | Check policies, token type, and session state; avoid blind retries. |
| After several renewals, TTL stops increasing | Hit regular token lifetime cap. | Re-login via workload identity/AppRole/Kubernetes. |
| Periodic token stops working | Missed renewal window, revoked, parent token invalidated, or hit explicit max TTL. | Classify root cause; issue a new token through valid workflow. |
| Batch token cannot renew | Batch tokens do not support service-token renewal. | Design re-issuance before expiry or switch to an appropriate token type. |
| `lookup-self` shows `explicit_max_ttl=0` | No explicit cap set directly on the token. | Server/mount/auth role max TTL still applies. |
| Token lookup shows `ttl=300` despite `creation_ttl=3600` | Token has 5 minutes left; creation TTL was 1 hour. | Track current `ttl`; never interpret `creation_ttl` as remaining TTL. |
| Java keeps using old token past max TTL | `SessionManager` misconfigured or workload cannot re-login. | Inspect `ClientAuthentication`, session lifecycle, and re-login permissions. |
| Token renewed, yet database credential expired | Separate secret lease expired or was revoked. | Track `SecretLeaseContainer` and rotate credentials/pools. |
| Changed mount max TTL, token does not reflect it immediately | Rules and caps apply at issuance/renewal time depending on context. | Review mount config, actual renewal responses, and auth method docs. |

### 10.1. Monitoring signals you should have

- **Renew success / failure** rate by auth method.
- Actual TTL **after** each renewal and count of responses shorter than requested.
- **Re-login** count and session failure count due to expiration/revocation.
- `403`, `429`, `5xx` status codes and latency for `lookup-self`, `renew-self`, and `login`.
- Dynamic lease expiration errors and impact on database connections and secret caches.

Log only safe metadata such as auth method name, error code, numeric TTL, event timestamp, and Vault `request_id` if available. **Never log Vault tokens, token accessors, SecretIDs, cloud JWTs, database passwords, or full JSON responses.**

TTLs that are too long allow compromised credentials to be abused longer; TTLs that are too short without a renew/re-login strategy risk service disruption. Choose TTLs based on security requirements, application reaction time, and Vault availability.

## 11. Lab: proving the server enforces the TTL ceiling

In a **lab** Vault environment (with required permissions granted), run the following verification. Use test roles and test tokens; never tweak production auth mounts just to test TTLs.

1. Enable AppRole on a test mount, tuning the mount with `default_lease_ttl=10m` and `max_lease_ttl=1h`.
2. Create a test role with `token_ttl=10m`, `token_max_ttl=1h`, and a policy limited to one test secret plus `lookup-self`/`renew-self` paths.
3. Log in via AppRole to acquire a token; inspect `ttl`, `creation_ttl`, `explicit_max_ttl`, `renewable`, and token type.
4. Call `renew-self` with `increment=1h` and record **the TTL Vault actually grants**. Depending on limits and token age, this may be less than requested.
5. Repeat renewal at appropriate intervals, observing the token approach the 1-hour ceiling and the point where it can no longer be extended.
6. Re-login and confirm the new token starts a fresh lifetime window; compare with renewing the old token.
7. Test a service token with `explicit_max_ttl=20m`; verify it cannot be extended past that hard limit even when the mount has a 1-hour max TTL.
8. If the environment allows creating periodic tokens, try `period=5m` and verify renewal resets TTL to the period; then test a periodic token with an explicit max TTL.
9. Record results in a timeline table, revoke test tokens, and restore lab mount configuration afterward.

**Suggested results table:**

| Token | Created at | Renewed at | Requested increment | Returned Vault TTL | Age at renewal | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Normal | 09:00 | 09:20 | 30m | ... | 20m | Compare against 1h max TTL |
| Normal | 09:00 | 09:50 | 60m | ... | 50m | Check ~10m left before limit |
| Explicit | 10:00 | 10:15 | 60m | ... | 15m | Cannot exceed 20m ceiling |
| Periodic | 11:00 | 11:03 | 5m | ... | 3m | TTL resets to period |

The `...` entries in the result column must be filled from **actual responses**, never assuming the server grants the full increment. Avoid overly long waits or testing right at TTL end in environments lacking timing precision; sample actual timestamps and TTLs for analysis.

### 11.1. Self-check questions

**Question 1.** A token has `creation_ttl=1800`, `ttl=300`, `renewable=true`. How much longer can the application use the token without renewing?

**Answer:** Approximately **300 seconds at lookup time**, not 1,800 seconds. `creation_ttl` is the initial TTL.

**Question 2.** A workload requests a 1-hour renewal and Vault returns only a 10-minute TTL. Is that necessarily a Vault error?

**Answer:** No. Vault may have applied a max TTL/explicit max TTL cap or other restriction. The workload must read the granted TTL and prepare a new token if it cannot renew long enough.

**Question 3.** A token has `explicit_max_ttl=3600` and was created 55 minutes ago. Can a new renewal extend its lifetime by 60 more minutes?

**Answer:** No. Explicit max TTL limits total lifetime to 60 minutes. Assuming the token is still valid and other limits allow, at most **5 minutes** remain.

**Question 4.** Can a 30-minute periodic token be renewed forever?

**Answer:** Only as long as the token remains valid, renewals are accepted before expiration, and no explicit max TTL or other constraint blocks its lifecycle. A periodic token can still be revoked or invalidated for other reasons.

**Question 5.** A Vault token has a 1-hour TTL and a database secret has a 15-minute lease. Does renewing the token automatically extend the database lease to 1 hour?

**Answer:** No. Those are two separate lifecycles. Database credentials must track their own lease and may require lease renewal or fresh credentials; if the token is revoked, related leases may also be revoked.

## 12. Takeaways and references

- **`ttl`** is the token's **remaining** lifetime, **`creation_ttl`** is the initial TTL, and **`explicit_max_ttl`** is a hard cap if present.
- **Regular max TTL** reflects limits decided by the server/mount/auth role and caps **total lifetime of a regular token**. Renewal does not reset the token's creation timestamp.
- **`increment` is only a request**. Vault may return a lower TTL. Always rely on the value Vault actually approves after each renewal.
- **Periodic tokens** reset TTL to the period on each renewal, yet must still be renewed on time, remain unrevoked, and honor `explicit_max_ttl` if set.
- **Spring Vault** provides `LifecycleAwareSessionManager` to renew and re-login when a token hits limits; valid workload authentication is required to issue a new token.
- **Tokens and dynamic secret leases** have separate lifecycles; never treat renewal of one as renewal of the other.

Primary sources to consult when changing configuration or upgrading versions:

1. [HashiCorp Vault – Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): TTL, max TTL, periodic tokens, explicit max TTL, and token types.
2. [HashiCorp Vault – Lease, Renew, Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): lease relationships, renewal, and revocation.
3. [HashiCorp Vault – Tune lease TTL](https://developer.hashicorp.com/vault/docs/troubleshoot/tune-lease-ttl): default/max TTL at auth mounts and tuning.
4. [HashiCorp Vault – Token HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/token): `lookup-self`, `renew-self`, and request/response fields.
5. [Spring Vault – Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): token lifecycle and `LifecycleAwareSessionManager`.

Understanding **granted TTL**, **lifetime ceilings**, **renewal conditions**, and **Vault server authority** enables Java applications to re-login proactively before sessions expire without relying on the false assumption that a token can be renewed forever.
