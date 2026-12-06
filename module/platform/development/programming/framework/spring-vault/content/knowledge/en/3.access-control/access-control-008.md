# Lookup, Renew, and Revoke Permissions by Required Lifecycle in Spring Vault

When a Java application uses **Spring Vault** to access **HashiCorp Vault**, logging in and reading a secret is only the beginning of the story. Tokens have a lifetime and can be renewed or revoked. Some secrets engines also issue **leased dynamic secrets** with their own separate lifecycle. Confusing tokens with leases, or granting overly broad administrative permissions just to handle renewals, exposes the application to outages and authorization risks.

This lesson sits in the **Access Control** chapter of the **SPRING_VAULT** module and focuses on three operations—**lookup, renew, and revoke**—across two layers: **Vault tokens** and **dynamic-secret leases**. The content connects with `VaultTemplate`, Kubernetes/AppRole workload authentication, KV v2, Transit encryption, PKI, error handling, monitoring, and integration testing. The goal is to grant **only the exact API paths and capabilities each component needs**, avoiding blanket grants like `auth/token/*` or `sys/leases/*`.

## 1. Learning Outcomes

After this lesson, you can:

- Explain the purpose and limits of `lookup`, `renew`, and `revoke` for tokens and leases.
- Distinguish ACL capabilities from operation verbs: Vault does not define `lookup`/`renew`/`revoke` capabilities; those endpoints typically require `read` or `update`.
- Choose the self-service endpoints `auth/token/lookup-self`, `renew-self`, and `revoke-self` rather than other token-administration endpoints.
- Distinguish token TTL/renewable/max TTL from database dynamic credential TTL, KV v2 versions, and PKI certificate TTL.
- Map Spring Vault session management requirements to `SessionManager` and dynamic secret lifecycles to `SecretLeaseContainer` where appropriate.
- Write least-privilege HCL policies; verify allowed and denied behavior using a workload token.
- Classify ACL errors, expired tokens, non-renewable leases, backend failures, and network errors.

## 2. Three Operations on Different Objects

| Operation | Meaning | Must NOT be misunderstood as |
| --- | --- | --- |
| **Lookup** | Read status, TTL attributes, or management metadata of a token/lease | Reading all secrets or all tokens |
| **Renew** | Request extending lifetime within allowed limits | Granting extra ACL capabilities, exceeding max TTL, or reviving a revoked credential |
| **Revoke** | Terminate a token/lease through Vault and backend mechanisms | Deleting all KV versions or automatically invalidating previously issued PKI certificates |

```mermaid
flowchart TD
    A["Java Workload"] -->|"Kubernetes/AppRole login"| B["Vault token + policies"]
    B --> C["lookup-self"]
    B --> D["renew-self if renewable"]
    B --> E["revoke-self on controlled session end"]
    B --> F["GET db-prod/creds/orders-ro"]
    F --> G["DB credential + lease ID"]
    G --> H["Lease lookup / renew / revoke"]
    B --> I["KV v2 / Transit / PKI"]
    I --> J["KV version / ciphertext / certificate"]
```

Core distinctions:

| Object | Issued by | Lifecycle |
| --- | --- | --- |
| **Vault token** | Auth method or token subsystem | TTL, renewable, max TTL, re-login, and revoke |
| **Database dynamic-secret lease** | Database secrets engine when issuing credentials | Lease ID, lease TTL, engine-dependent renewal/revocation |
| **KV v2 version** | KV engine when writing a secret | CAS, version retention, soft delete, undelete, destroy; typically has no dynamic lease |
| **PKI certificate** | PKI engine per PKI role | Certificate validity window, re-issuance, and PKI revocation; not extended by token renewal |
| **Transit operation** | Transit engine handling encrypt/decrypt | Operations governed by ACL/token; ciphertexts are not DB leases |

A still-valid token **does not guarantee** previously fetched database credentials still have an active lease. Conversely, renewing a Vault token does not update a KV version or extend a certificate's `notAfter`.

## 3. Token Lookup: Inspecting Your Own Session or Looking Up Other Tokens?

### 3.1. Token Self-Inspection

Once a workload logs into Vault via Kubernetes/AppRole, it receives a token for API calls. The session-management component may need to inspect the token's TTL and `renewable` status via:

```text
GET /v1/auth/token/lookup-self
```

Allowing ACL:

```hcl
path "auth/token/lookup-self" {
  capabilities = ["read"]
}
```

Corresponding CLI command:

```bash
# Run with the workload token itself in a test environment.
vault token lookup
```

Returned details can include TTL, creation time, policies, metadata, and token attributes depending on token type and Vault version. **Never log the raw response**, as identities, policies, and token references can be sensitive.

A successful `lookup-self` only proves the token may **inspect its own state**. It does not grant `read` on `app-kv/data/orders-api/runtime` or any other secret.

### 3.2. Looking Up Other Tokens Is a Sensitive Function

| Endpoint | Typical HTTP | Capability | Target |
| --- | --- | --- | --- |
| `auth/token/lookup-self` | GET | `read` | Caller's own token |
| `auth/token/lookup` | POST, sending token ID | `update` | Specified token |
| `auth/token/lookup-accessor` | POST, sending accessor | `update` | Token via specified accessor |

`auth/token/lookup` and `lookup-accessor` serve authorized token management/auditing workflows. **Application tokens normally do not need them.** A token accessor supports administrative actions without using the raw bearer token value; nevertheless, accessors must still be protected because they relate to lookup and revocation.

A self-lookup policy `lookup-self` does not expand into permission to look up all tokens. If building a token broker, design dedicated identity/namespace boundaries, guardrails, and auditing.

## 4. Token Renewal: Permission to Call Does Not Guarantee Extension

A renewable token can request an extension via:

```text
POST /v1/auth/token/renew-self
{
  "increment": "15m"
}
```

Policy:

```hcl
path "auth/token/renew-self" {
  capabilities = ["update"]
}
```

The `increment` value is only a **requested duration**. Vault determines the actual granted lifetime based on token state, auth method, token type, `renewable`, max TTL, and period if configured.

### When Does Renewal Fail?

| Condition | Possible outcome | Handling |
| --- | --- | --- |
| Token alive, renewable, and below limits | Renewed with Vault-accepted TTL | Use the actual TTL from the response |
| Non-renewable token | Cannot renew even with ACL access to the endpoint | Re-login via the original auth method |
| Token reached max TTL or related limit | Cannot extend further as requested | Re-login if the workload still needs Vault |
| Token expired or revoked | Credential no longer valid | Re-authenticate; avoid infinite renew retries |
| Temporary Vault or network error | Renew/re-login interrupted | Bounded retry/backoff and monitoring |
| Token type does not support renewal | Lifecycle incompatible with renew strategy | Pick an appropriate token type/session strategy |

Crucially, **renewal never elevates privileges**. A token lacking `read` on a secret before renewal will not gain `read` afterward. A `403` due to missing ACLs must be fixed in access policies, not by renewing the token.

To renew a **specified token** (other than self), Vault provides `auth/token/renew`, usually via POST with token ID and `update` capability. That is a separate token-management operation, unnecessary for a Java runtime merely extending its own session.

## 5. Token Revocation: Ending Your Own Session vs. Managing Other Tokens

If a workload has an intentional session-shutdown workflow, Vault offers:

```text
POST /v1/auth/token/revoke-self
```

Policy:

```hcl
path "auth/token/revoke-self" {
  capabilities = ["update"]
}
```

Once `revoke-self` succeeds, that token can no longer be used. If multiple `VaultTemplate` threads share one session, revoking after every KV read will break subsequent requests. Thus, `revoke-self` is a **session-lifecycle decision**, not a default cleanup after every API call.

```java
// ANTI-PATTERN: never revoke a shared token after every read.
try {
    readSecret();
} finally {
    revokeSharedToken(); // Other requests may lose their session.
}
```

Token revocation APIs to distinguish:

| Endpoint | Behavior | Intended scope |
| --- | --- | --- |
| `auth/token/revoke-self` | Revokes the authenticating token itself | Designed application/test sessions |
| `auth/token/revoke` | Revokes a specified token | Controlled operations/orchestration |
| `auth/token/revoke-accessor` | Revokes via accessor | Specialized token administration |
| `auth/token/revoke-orphan` | Revocation variant with specific token-tree handling | Admin tasks understanding token hierarchy |

For POST-based token-management APIs, the required capability is typically `update` on the chosen endpoint. **Permission for `revoke-self` does not grant `revoke` on other tokens.**

Revoking a token can cascade to child tokens and attached leases according to Vault's hierarchy rules, subject to orphan/token-type exceptions and backend behavior. However, **never assume** revoking a token deletes KV data or immediately invalidates all issued PKI certificates. For certificates, manage revocation/CRL/OCSP separately according to your PKI deployment.

## 6. HCL Policies Based on Real Requirements

Suppose `orders-api` only needs to read KV v2 and encrypt PII via Transit. Its session manager needs to look up and renew its own token. Policy:

```hcl
# orders-api-runtime.hcl
path "app-kv/data/orders-api/runtime" {
  capabilities = ["read"]
}

path "crypto/encrypt/orders-pii" {
  capabilities = ["update"]
}

# Declare only when the session genuinely needs these,
# and the token does not already receive them via effective policies.
path "auth/token/lookup-self" {
  capabilities = ["read"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}
```

If the workload also has a self-termination mechanism, add separately:

```hcl
path "auth/token/revoke-self" {
  capabilities = ["update"]
}
```

**Do not grant** `auth/token/lookup`, `auth/token/renew`, `auth/token/revoke`, `auth/token/create`, or `auth/token/*` to a service that only manages its own session. An administrator needing those endpoints is a separate requirement needing a separate identity/policy.

The `default` policy often provides several token self-service permissions; however, a role or token creation configuration may **omit the `default` policy**. Inspect effective policies before adding rules. Do not assume every workload starts with the same baseline rights.

### Admin Rights to Operate on Other Tokens

If an operations component is authorized to revoke tokens via accessor, an illustrative policy:

```hcl
# Privileged admin example; never attach to application runtimes.
path "auth/token/lookup-accessor" {
  capabilities = ["update"]
}

path "auth/token/revoke-accessor" {
  capabilities = ["update"]
}
```

Requests pass the accessor in the **request body**, so the ACL path above **does not by itself restrict** impact to a single service's tokens. Evaluate API limits, identities, namespaces, auditing, and organizational controls before granting such rights.

## 7. Dynamic-Secret Leases Use Different Endpoints

When a service fetches dynamic credentials from the database secrets engine:

```text
GET /v1/db-prod/creds/orders-ro
```

Credential-issuing policy:

```hcl
path "db-prod/creds/orders-ro" {
  capabilities = ["read"]
}
```

Illustrative response carrying a lease:

```json
{
  "lease_id": "db-prod/creds/orders-ro/<lease-id>",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "v-orders-ro-<generated>",
    "password": "<redacted>"
  }
}
```

Whether `renewable` is true depends on engine/role/lease configuration; not every credential is renewable.

### 7.1. Lease Lookup, Renew, Revoke

| API path | Typical HTTP | Typical capability | Purpose |
| --- | --- | --- | --- |
| `sys/leases/lookup` | POST | `update` | Inspect details of a specified lease |
| `sys/leases/renew` | POST | `update` | Request renewal of a specific lease |
| `sys/leases/revoke` | POST | `update` | Revoke a specific lease |
| `sys/leases/revoke-prefix/<prefix>` | POST | Endpoint-specific admin privilege, may require `sudo` | Revoke multiple leases by prefix |
| `sys/leases/revoke-force/<prefix>` | POST | Special admin privilege per endpoint | Force revoke; requires strict restriction |

Requests to `lookup`/`renew`/`revoke` typically pass the **lease ID in the body**:

```json
{
  "lease_id": "db-prod/creds/orders-ro/<lease-id>",
  "increment": "15m"
}
```

Only for a component **explicitly tasked with managing dynamic leases**, the policy might require:

```hcl
# Example for a reviewed lease-manager component.
path "sys/leases/lookup" {
  capabilities = ["update"]
}
path "sys/leases/renew" {
  capabilities = ["update"]
}
path "sys/leases/revoke" {
  capabilities = ["update"]
}
```

**Scope warning:** ACLs on these endpoints match the fixed paths `sys/leases/renew` or `sys/leases/revoke`. The lease ID sits in the **payload**, not in the ACL path. Therefore, granting access to the endpoint **does not automatically restrict** requests to leases under `db-prod/creds/orders-ro`. Evaluate Vault's validation behavior, identity/namespace, blast radius, additional constraints, and operational processes; avoid granting these to all workloads by default.

### 7.2. Lease Renewal vs. Token Renewal

| Aspect | Token renewal | Lease renewal |
| --- | --- | --- |
| Endpoint | `auth/token/renew-self` | `sys/leases/renew` with lease ID |
| Object extended | Vault token used to authenticate APIs | Dynamic credential issued by a secrets engine |
| Conditions | Renewable, token type, TTL/max TTL, auth method | Renewable, TTL/max TTL, engine/role, and lease state |
| ACL impact | Does not expand permissions | Does not expand permissions |
| When renewal fails | Re-login if the workload still needs APIs | Fetch fresh credentials and update connections |

KV v2 **normally stores versioned static secrets**, not leased dynamic credentials. `sys/leases/renew` does not extend KV versions or restore soft-deleted versions. PKI certificates also have their own validity period; they typically require **certificate re-issuance**, not token renewal, to change `notAfter`.

## 8. Spring Vault: `SessionManager` and `SecretLeaseContainer`

Spring Vault supports session/token management and dynamic secret lifecycles. For long-running applications, configure these lifecycle components properly rather than writing custom renew or revoke loops around individual HTTP requests.

| Requirement | Spring Vault mechanism | What to check |
| --- | --- | --- |
| Workload authentication | `ClientAuthentication` with Kubernetes/AppRole or matching method | Right identity/auth role, no hardcoded root token |
| Token/session management | `SessionManager` with appropriate lifecycle strategy | TTL/renewable, re-login capability, Vault error handling |
| Reading KV v2 | `VaultTemplate.opsForKeyValue(..., KV_2)` | `read` on `<mount>/data/<key>` |
| Requesting dynamic credentials | `VaultTemplate.read("db-prod/creds/orders-ro")` or dedicated API | Lease ID/TTL and sensitive credential handling |
| Tracking/renewing secret leases | `SecretLeaseContainer` where applicable | Lease API permissions, renewal, rotation, and cleanup |

### 8.1. Java Example for `lookup`/`renew`/`revoke-self` Endpoints

The snippet below illustrates the APIs; **do not run it alongside automatic session renewal on the same token** without explicit coordination. `revokeSelfForTest()` is solely for an **isolated test session**, since it invalidates the client's token.

```java
import java.util.Map;

import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public final class TokenLifecycleDemo {

    private final VaultTemplate vaultTemplate;

    public TokenLifecycleDemo(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public VaultResponse lookupSelf() {
        return vaultTemplate.read("auth/token/lookup-self");
    }

    public VaultResponse renewSelfForTest() {
        return vaultTemplate.write(
                "auth/token/renew-self",
                Map.of("increment", "15m"));
    }

    public VaultResponse revokeSelfForTest() {
        return vaultTemplate.write("auth/token/revoke-self", Map.of());
    }
}
```

Responses from token operations may differ from KV `data` structures. Never assume `VaultResponse.getData()` always holds the new TTL; inspect the response fields matching your endpoint and client version. If your Spring Vault version offers dedicated token-operations APIs, use those classes per the SDK documentation.

### 8.2. Static KV Reads and Dynamic Credentials Are Separate Operations

```java
import java.util.Map;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public final class OrdersSecrets {

    private final VaultTemplate vaultTemplate;
    private final VaultKeyValueOperations kv;

    public OrdersSecrets(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
        this.kv = vaultTemplate.opsForKeyValue("app-kv", KeyValueBackend.KV_2);
    }

    public Map<String, Object> staticConfig() {
        VaultResponse response = kv.get("orders-api/runtime");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing orders-api/runtime");
        }
        return response.getData();
    }

    public VaultResponse requestDbCredentials() {
        // Can issue a new credential and lease on each call.
        return vaultTemplate.read("db-prod/creds/orders-ro");
    }
}
```

`staticConfig()` needs `read` on `app-kv/data/orders-api/runtime`. `requestDbCredentials()` needs `read` on `db-prod/creds/orders-ro`; if the application holds credentials over time, a dedicated mechanism must manage leases and refresh connection pools. **Never fetch fresh dynamic credentials on every end-user request**, as that can generate excessive DB users/leases and unnecessary load.

## 9. CLI Practice and Permission Checks

All commands below target a **test Vault** with auth roles, KV mount, and database backend pre-provisioned. Use a dedicated test token, never a root token or production token.

```bash
# Self-inspect token state if permitted.
vault token lookup

# Request token self-renewal, only when token is renewable.
vault write auth/token/renew-self increment=15m

# WARNING: invalidates the very token the CLI is using.
# Run only inside a disposable test session.
vault write -force auth/token/revoke-self
```

To verify permissions before testing session termination:

```bash
# Expected: read (if self-service policy allows lookup).
vault token capabilities auth/token/lookup-self

# Expected: update (if policy allows renew).
vault token capabilities auth/token/renew-self

# Expected: deny for tokens not permitted to manage other tokens.
vault token capabilities auth/token/lookup
vault token capabilities auth/token/renew
vault token capabilities auth/token/revoke
vault token capabilities auth/token/create

# Check lease endpoints according to workload policy.
vault token capabilities sys/leases/renew
vault token capabilities sys/leases/revoke
```

Actual outcomes depend on **all effective policies** of the token, including `default` if present. For instance, `revoke-self` may already be granted by `default` even if the app policy omits it. `vault token capabilities` also calls a self-inspection capability API; if the token is barred from that endpoint, the diagnostic tool can fail. In that case, use an admin-approved evaluation method—never grant broad administrative permissions to runtime just to make the check command run.

For dynamic leases:

```bash
# Test database only; response may contain a password.
vault read db-prod/creds/orders-ro

# Replace <lease-id> with a real lease ID from the test environment.
vault lease lookup <lease-id>
vault lease renew <lease-id>
vault lease revoke <lease-id>
```

Lease renew/revoke commands must use a **real, currently active lease** where needed, and a caller with proper permissions. Never revoke production credentials or another workload's leases.

## 10. Lifecycle Integration Testing

Provision a test Vault instance or integration namespace with KV v2 `app-kv/`, key `orders-api/runtime`, Transit `crypto/`, and test database engine `db-prod/`. Create a runtime auth role/token with a narrow policy; use a separate test operations token/identity to set up and clean up fixtures.

| Scenario | Expected | Meaning |
| --- | --- | --- |
| Workload logs in via right Kubernetes/AppRole | Vault issues token | Auth method/role configured properly |
| `lookup-self` with token having `read` | Returns session status | Self-service allowed |
| `renew-self` with renewable token below limits | Extends to Vault-accepted TTL | ACL + token lifecycle work |
| `renew-self` with non-renewable token | Controlled rejection | Client uses re-login path |
| Runtime looks up/renews/revokes **another token** | Denied | No token-administration abuse |
| `revoke-self` in an **isolated test session** | Token can no longer call APIs | Proper session termination |
| GET `app-kv/data/orders-api/runtime` | Succeeds | KV read ACL works |
| After renewal, GET out-of-scope secret | Denied | Renewal never elevates rights |
| GET `db-prod/creds/orders-ro` | Returns credentials and lease when backend supports | Lease separated from token |
| Renewable lease is renewed | Extended within backend limits | Lease lifecycle works |
| Renew expired/revoked lease | Controlled failure | Never assumes leases revive |
| Runtime blocked from bulk prefix lease revocation | Denied | Admin scope stays tight |

Never treat a `404` from a fake lease ID or missing mount as proof permissions blocked the call. For negative tests, endpoints/resources must be valid and tests must verify **authorization error codes**. Isolate token tests and lease tests so a revocation step does not break unrelated test cases.

### Common Errors

| Symptom | Possibilities to check | How to handle |
| --- | --- | --- |
| `lookup-self` returns `403` | Missing `read`, invalid token, or wrong session | Check ACL and token |
| `renew-self` returns `403` | Missing `update` or invalid token | Check endpoint/rights; re-login if needed |
| Renewal returns shorter TTL than requested | TTL/max TTL/period bounds | Use actual TTL returned by Vault |
| Token is non-renewable | Token type/auth role does not support it | Re-login instead of retrying indefinitely |
| After `revoke-self`, every request fails | The active token itself was revoked | Re-establish session if workload still needs it |
| Looking up another token is denied | Runtime lacks token-admin permissions | Keep denied; separate operational duties |
| Lease renewal returns `403` | Missing `sys/leases/renew` or related constraint | Check policy, namespace, and lease |
| Lease fails to renew despite ACL | Lease non-renewable/expired, or engine rejects | Re-issue credential and refresh connections |
| KV reads fail after token renewal | Wrong mount, `data/`, policy, or version | Diagnose KV separately; renewal does not add ACLs |

Authentication/session, ACL authorization, backend/lease, and network errors have different fixes. Use structured HTTP status/responses and Vault audits rather than substring-matching exceptions. Only retry transient failures with bounded backoff; never retry a `403` due to missing policies forever.

## 11. Operations and Monitoring

1. **Track tokens:** login counts, renewals, re-logins, tokens near expiration, failed renewals, and revocations per workload.
2. **Track dynamic leases:** renewals/revocations, active credential counts, and connection-pool errors when credentials expire.
3. **Protect credentials:** never put Vault tokens, SecretIDs, JWTs, DB passwords, private keys, sensitive lease IDs, or accessors into public logs.
4. **Separate identities:** runtime services, rotation jobs, lease managers, and operators each have distinct auth roles/policies.
5. **Restrict powerful endpoints:** lock down `auth/token/*`, `sys/leases/*`, `sudo`, `revoke-prefix`, and force-revoke endpoints.
6. **Observe failures:** correlate Vault audits with application telemetry via request IDs, error codes, operation types, and sanitized timestamps.
7. **Have a session-shutdown plan:** when using `revoke-self`, ensure a shared token is not revoked while other requests remain in flight.
8. **Review after changes:** updates to token type, TTL, auth roles, ACLs, or lease settings require testing and rollout monitoring.

Do not renew overly aggressively just "to be sure the token is alive". Rely on actual TTLs from Vault, session manager renew/re-login schedules, and operational alerts to avoid unnecessary load and retry loops.

## 12. Practice Exercises

### Exercise 1 — Self-Managed Token Policy

Service `notification-api` only reads `app-kv/data/notification-api/runtime` and needs to look up and renew its own token. Write the minimal policy assuming these self-service permissions are not provided by `default`.

<details>
<summary>Suggested answer</summary>

```hcl
path "app-kv/data/notification-api/runtime" {
  capabilities = ["read"]
}
path "auth/token/lookup-self" {
  capabilities = ["read"]
}
path "auth/token/renew-self" {
  capabilities = ["update"]
}
```

Do not grant `auth/token/lookup`, `renew`, `revoke`, or `auth/token/create` because the service only needs to manage its own session.

</details>

### Exercise 2 — Renewal Does Not Expand ACLs

Token `orders-api` renews successfully, yet GET `app-kv/data/payroll-api/runtime` still returns `403`. Why?

<details>
<summary>Suggested answer</summary>

Renewal only extends token lifetime within Vault limits; it never adds `read` permissions. The `orders-api` token has no business accessing `payroll-api`, so it must continue to be denied.

</details>

### Exercise 3 — Does `revoke-self` Allow Revoking Other Tokens?

A token has `update` on `auth/token/revoke-self`, and no other capabilities. Can it POST to `auth/token/revoke` to revoke another service's token?

<details>
<summary>Suggested answer</summary>

No. Those are two different API paths. Permission to end one's own session is not permission to administer other tokens.

</details>

### Exercise 4 — Does Lease Manager Permission Automatically Scope DB Roles?

A worker has `update` on `sys/leases/revoke`. Can you conclude the worker can only revoke leases belonging to `db-prod/creds/orders-ro`?

<details>
<summary>Suggested answer</summary>

No. The ACL path is `sys/leases/revoke`, while the lease ID is passed in the body. Check endpoint scoping mechanics, identity, namespace, and backend, and add extra controls as needed. Never treat `sys/leases/revoke` as a DB-role boundary guarantee.

</details>

### Exercise 5 — Can KV v2 Versions Be Renewed via Lease APIs?

A KV v2 secret has versions 1, 2, and 3. Should `sys/leases/renew` be called to prevent version 3 from being soft-deleted?

<details>
<summary>Suggested answer</summary>

No. KV v2 versions are governed by metadata/retention policies and version-management endpoints, not dynamic-secret leases. Renewing a lease has no effect on KV versions.

</details>

### Exercise 6 — Token Expired, Database Lease Still Alive?

A Vault token has exceeded its TTL, yet a previously issued database credential's lease has not expired. Can you conclude the credential definitely still works or definitely expired?

<details>
<summary>Suggested answer</summary>

Do not assume either way unconditionally. Tokens and DB leases have independent lifecycles, yet can still be coupled through revocation/parent-token rules. Verify lease status and actual backend behavior; the application should be prepared to fetch fresh credentials when needed.

</details>

## 13. Pre-Deployment Checklist

1. Is the token issued from the **right auth role/workload identity** rather than an admin/root token?
2. Does `lookup-self` use `read`, and `renew-self`/`revoke-self` use `update` when needed, while other token endpoints remain strictly controlled?
3. Have the `default` policy and **effective policies** been checked instead of duplicating permissions or opening wildcards?
4. Are token type, `renewable`, TTL/max TTL, and period compatible with the session strategy?
5. When a token cannot be renewed, can Spring Vault re-login or fail in a controlled manner?
6. If `revoke-self` is used, does it avoid disrupting other requests sharing the same session?
7. For dynamic secrets, are **lease IDs/TTLs** tracked and renew/revoke permissions granted only to designated components?
8. Are KV versions, PKI certificates, and Transit operations clearly distinguished from dynamic-secret leases?
9. Have self vs. other-token operations, exact endpoint permissions, and ACL-denied cases been tested?
10. Do audits/monitoring capture sufficient diagnostic data without leaking tokens, passwords, private keys, or sensitive metadata?

**Remember:** `lookup` inspects status, `renew` requests extension when eligible, and `revoke` terminates token or lease usage. **Right object, right API path, right capability, and right lifecycle timing** are the principles that keep Spring Vault secure, free of excess privileges, and accurate in error handling.
