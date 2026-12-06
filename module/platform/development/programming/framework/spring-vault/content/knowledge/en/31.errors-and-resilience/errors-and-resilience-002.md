# Distinguishing Authentication Denial from Policy Permission Gaps in Spring Vault

## 1. The Problem: Same HTTP 403, Two Different Causes

A Java service using **SPRING_VAULT** connects to HashiCorp Vault via `VaultTemplate` to read KV v2 configuration, obtain dynamic secrets, call Transit, or sign PKI certificates. One day, a KV read call fails:

```text
HTTP 403: permission denied
```

There are two fundamental root cause groups:

- **Authentication denial (authn):** Vault does not accept the workload's identity/credentials, or the Vault token attached to the request has expired, been revoked, or is invalid. For example, a Kubernetes JWT has the wrong service account/namespace, or an AppRole `secret_id` is invalid.
- **Authorization denial (authz):** Vault accepts the token, but the effective **ACL policies** do not allow the operation on the **logical path** being called. For example, the application has `read` permission on `kv/data/orders/*` but calls `kv/data/payments/config`.

**You cannot rely solely on HTTP 403 to claim an authn or authz error.** Vault can return 403 for both an unaccepted token and missing ACLs. Failed logins can also return 400 or other errors depending on the auth method and version. To diagnose properly, inspect the **failing endpoint**, **stage in the request flow**, **token state**, **actual path**, and **effective capabilities**.

Lesson objectives in the **Errors and Resilience** chapter:

1. Understand how Vault evaluates identity, tokens, and policies.
2. Distinguish failures during token login/renewal from failures at a secrets engine or System API.
3. Inspect with Vault CLI and `sys/capabilities-self` without exposing tokens or secrets.
4. Handle errors safely in Spring Vault and know when to retry or fail closed.
5. Design separate policies and integration tests for both error categories.

## 2. HashiCorp Vault's Two Security Gates

### 2.1. Authentication: Does Vault Accept the Identity?

| Mechanism | Identity Proof | What Vault Checks | Succeeds When |
| --- | --- | --- | --- |
| Kubernetes auth | Service account JWT and role | Role, signature/issuer/audience when applicable, bound service account/namespace | Issues a Vault token for the role |
| AppRole | `role_id` and usually `secret_id` | Valid role, Secret ID unexpired/has remaining uses, CIDR and other restrictions if configured | Issues a Vault token for the role |
| JWT/OIDC | JWT or OIDC flow | Issuer, audience, signature, claims/bound claims | Issues a Vault token and corresponding identity |
| Token auth | Previously issued Vault token | Token exists, is valid, is not revoked, and is valid within request scope | Token can proceed to ACL evaluation |

Example login request for a Kubernetes workload:

```http
POST /v1/auth/kubernetes/login
Content-Type: application/json

{
  "role": "orders-service",
  "jwt": "<SERVICE_ACCOUNT_JWT>"
}
```

This is an **illustrative** request. The auth mount may be configured under a name other than `kubernetes/`. If the role does not accept the JWT's service account/namespace, Vault rejects the login and **does not issue a new token from that login attempt**. Granting extra `read` permission on KV will not fix Kubernetes auth bindings.

Do not log the JWT, AppRole Secret ID, Vault token, or full login request body.

### 2.2. Authorization: What Can the Authenticated Identity Do?

A business request carrying a valid token:

```http
GET /v1/kv/data/orders/config
X-Vault-Token: <VALID_WORKLOAD_TOKEN>
```

If KV v2 is mounted at `kv/`, the logical path evaluated by Vault ACLs is `kv/data/orders/config`. Minimal HCL policy:

```hcl
path "kv/data/orders/*" {
  capabilities = ["read"]
}
```

This policy allows reading the corresponding orders branch; it does **not** automatically allow reading payments, LISTing KV v2 metadata, writing secrets, or administering `sys/*`. A token can log in successfully yet still receive 403 if it lacks the required capability on the target path.

Some system administration endpoints also require `sudo` in addition to the operation capability. `sudo` is an extra privilege for root-protected endpoints, is not equivalent to a root token, and does not implicitly grant all permissions.

### 2.3. Overall Verification Flow

```mermaid
flowchart TD
    A[Java needs to call Vault] --> B{Has valid Vault token?}
    B -->|No| C[Log in or refresh workload session]
    C --> D{Authentication accepted?}
    D -->|No| E[AUTHN error: role, JWT, Secret ID, token]
    D -->|Yes| F[Receive Vault token and policies]
    B -->|Yes| G[Send business request]
    F --> G
    G --> H{Token accepted by Vault?}
    H -->|No| I[Token invalid/expired/revoked]
    H -->|Yes| J{ACL allows operation/path?}
    J -->|No| K[AUTHZ error: missing capability/policy]
    J -->|Yes| L[Engine processes request]
    L --> M[Success or other business/backend error]
```

In Spring Vault, the session manager may log in to acquire a token **when `VaultTemplate.read(...)` is called**. Consequently, an authn failure can surface at the secret-reading call site even though the failure occurred during token acquisition.

## 3. Practical Symptoms and the Limits of HTTP Status Codes

| Observation | Hypothesis to Verify | Next Check |
| --- | --- | --- |
| `auth/kubernetes/login` rejected | Invalid JWT, role, service account, namespace, or audience | Inspect role and auth method bindings |
| `auth/approle/login` rejected | Wrong Role ID/Secret ID, TTL/uses/CIDR | Inspect Secret ID issuance and lifecycle |
| Reading `kv/data/orders/config` returns 403 | Invalid/expired token **or** missing `read` | Token lookup, `capabilities-self` on the actual path |
| KV GET succeeds but LIST fails | Missing `list` on the `metadata/` branch | Check LIST operation and KV v2 ACL |
| Calling `sys/mounts` returns 403 | Missing ACL and possibly missing `sudo` | Capability on the system endpoint |
| Transit/PKI POST returns 403 | Expired token or missing `update` | Token and path `transit/encrypt/:key` / `pki/sign/:role` |
| Receive 404 | Wrong secret/mount/path/version or nonexistent route | Check mount, KV v1/v2, endpoint |
| Receive 400 | Invalid body/schema, or rejected login info depending on backend | Stage/endpoint and secret-filtered error |
| TLS handshake, DNS, timeout error | Failed to establish connection to Vault | CA trust, hostname, proxy, network |

Do not infer that "403 is always a missing policy permission" or "401 is always a bad token". Documentation and behavior can vary across auth methods. The most important distinction is between a **login request** and a **token-authenticated request to a protected endpoint**.

## 4. Pinpointing Failure Location in Spring Vault

Basic flow:

1. The application configures the Vault endpoint, TLS, namespace, and auth method (Kubernetes auth, AppRole, JWT/OIDC, or token).
2. Spring Vault obtains a token via `ClientAuthentication` and the configured session/token manager if needed.
3. `VaultTemplate` executes GET/POST against the logical path of KV/Transit/PKI or System API.
4. Vault validates token validity and ACLs.
5. The engine processes the request and Spring Vault receives the response or throws an exception.

Errors at step **2** usually relate to login/session; errors at steps **3–4** may relate to the current token, path permissions, or namespace. The Java exception thrown at the `VaultTemplate` call is not enough to identify the failing stage; you must check which request was actually rejected.

### 4.1. Java Example Reading a KV v2 Secret

Assume the environment has configured a `VaultTemplate` bean and mount `kv/` is KV v2:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrderConfigReader {

    private static final String PATH = "kv/data/orders/config";
    private final VaultTemplate vaultTemplate;

    public OrderConfigReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public boolean paymentEnabled() {
        VaultResponse response = vaultTemplate.read(PATH);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing orders configuration");
        }

        // KV v2 holds the secret values in response.data.data.
        Object raw = response.getData().get("data");
        if (!(raw instanceof Map<?, ?> values)) {
            throw new IllegalStateException("Unexpected KV v2 response");
        }
        if (!(values.get("paymentEnabled") instanceof Boolean enabled)) {
            throw new IllegalStateException("Invalid paymentEnabled value");
        }
        return enabled;
    }
}
```

This is a low-level read example to illustrate the **actual logical path**. When working with KV v2 normally, consider using the dedicated `opsForKeyValue("kv", KeyValueBackend.KV_2)` API so the library manages the `data/` prefix, metadata, and versions.

If `vaultTemplate.read(PATH)` fails, it could be a login/token failure in the session manager or an ACL failure on `GET kv/data/orders/config`. Do not immediately blame `VaultTemplate` alone, nor overlook the authentication mechanism.

### 4.2. Error Classification at the Application Boundary

| Application Error Group | Evidence Sufficient for Investigation | Handling Approach |
| --- | --- | --- |
| `LOGIN_REJECTED` | Auth/login rejected; no new token received | Check role, JWT/Secret ID, auth mount |
| `TOKEN_INVALID_OR_EXPIRED` | Current token is not accepted by Vault | Refresh/re-login via proper mechanism, bounded |
| `ACL_DENIED` | Token is valid, capability on logical path does not permit request | Review policy and role; do not blindly retry |
| `RESOURCE_NOT_FOUND` | Path/mount is valid but data does not exist | Handle absence per business rules |
| `BAD_REQUEST_OR_CONFIG` | Schema/body/path/version is incorrect | Fix request; do not escalate permissions |
| `VAULT_UNAVAILABLE` | 429, 5xx errors, or temporary connection/timeout issues | Backoff and circuit breaker when appropriate |

Names like `LOGIN_REJECTED` are **suggested business labels**, not mandatory standard Spring Vault exception names. Spring Vault/Spring Framework exception types depend on the version; extract status from supported exceptions/responses and combine with *endpoint/stage*. Do not classify based on an error message string that may change.

## 5. Step One: Verify Workload Authentication

### Kubernetes Auth

Check in order: auth mount, role name, pod service account, Kubernetes namespace, projected JWT, audience if configured, token timing, Vault connectivity to the Kubernetes API/reviewer token, and bound claims. The role example below is solely illustrative in a test Vault with Kubernetes auth configured:

```bash
# An administrator runs this in a test environment with Kubernetes auth configured.
vault write auth/kubernetes/role/orders-service \
  bound_service_account_names=orders \
  bound_service_account_namespaces=apps \
  token_policies=orders-read \
  ttl=1h
```

A pod running with service account `orders` in namespace `apps` can satisfy this binding. However, to read `kv/data/orders/config`, the post-login token must also have `read` permission from policy `orders-read`. A valid role does not guarantee sufficient policy permissions.

### AppRole Auth

For AppRole, verify `role_id`, `secret_id`, issuer source, Secret ID TTL/usage count, CIDR restrictions if any, and the AppRole auth mount. If the Secret ID has expired or been revoked, adding KV permissions cannot make those credentials valid.

### JWT/OIDC and Token Auth

For JWT/OIDC, verify issuer, audience, JWT expiration, and claims against the role. For token auth, verify token provenance, TTL/renewability, namespace scope, and revocation status. Never print full tokens/JWTs to logs, terminal output, or chat for comparison.

**Principle:** only after confirming that Vault accepts the identity or token should you use ACL permission checks to explain a rejected business request.

## 6. Step Two: Verify the Exact Active Token

The token being inspected must be **the token actually sent in the failing request**. A token on an administrator's workstation has broader policies than an application token; testing with an admin token can mask the real bug.

In a test environment, using Vault CLI logged in with the exact identity under investigation:

```bash
# Check TTL and permitted metadata of the current token.
vault token lookup -self

# Check effective permissions on the exact logical paths.
vault token capabilities -self kv/data/orders/config
vault token capabilities -self kv/data/payments/config
vault token capabilities -self kv/metadata/orders/
```

Typically useful fields:

| Field | Interpretation |
| --- | --- |
| `ttl` and expiration timestamp | Is the token still accepted by Vault? |
| `renewable`, `period` if present | Can it be renewed or must it re-authenticate? |
| `policies`/`token_policies`/`identity_policies` | Policies contributing to effective permissions |
| `entity_id` or auth metadata when present | Does the token belong to the expected identity/role? |
| Namespace | Are the token and endpoint in the same scope? |

Token lookup/`capabilities-self` may fail if the token has expired or policies are restrictive. In that case, operators must use appropriate diagnostic/audit workflows; do not grant broad permissions just for debugging convenience.

### 6.1. Distinguishing Two Outcomes

- **Valid token + capabilities returns `deny`:** strong evidence that **ACL forbids the path**.
- **Token lookup/`capabilities-self` is also denied:** does not yet prove the business path ACL is wrong. The token may no longer be valid, the request may be targeting the wrong namespace, or inspection permissions/endpoints may be restricted.

A token previously issued with the right policy can also expire or be revoked. When that happens, errors appear after the application has been running smoothly for a while, even though neither code nor policy paths changed.

## 7. Step Three: Inspect Capabilities on the Exact Logical Path

Suppose KV v2 is mounted at `kv/`. A read-only policy for the orders service:

```hcl
path "kv/data/orders/*" {
  capabilities = ["read"]
}
```

To **list key names** in KV v2, you need a capability on the metadata branch:

```hcl
path "kv/metadata/orders/*" {
  capabilities = ["list"]
}
```

| Operation | Example Logical Path | Typical Required Capability |
| --- | --- | --- |
| GET KV v2 secret | `kv/data/orders/config` | `read` |
| LIST KV v2 key names | `kv/metadata/orders/` | `list` |
| Write KV v2 secret | `kv/data/orders/config` | `create` or `update` depending on operation |
| Transit encryption | `transit/encrypt/orders-key` | `update` |
| Sign CSR via PKI | `pki/sign/orders-role` | `update` |
| Read mounts via System API | `sys/mounts` | Corresponding System API permission, possibly requiring `sudo` |

Do not include `/v1/` in HCL policies. If the KV mount is actually named `secret/`, the policy must likewise use `secret/data/...`. For KV v1, the API does not have the KV v2 `data/metadata` split. Mount/version mismatches are easily mistaken for policy errors.

### 7.1. Checking via `sys/capabilities-self`

```http
POST /v1/sys/capabilities-self
X-Vault-Token: <CURRENT_WORKLOAD_TOKEN>
Content-Type: application/json

{
  "paths": [
    "kv/data/orders/config",
    "kv/metadata/orders/",
    "transit/encrypt/orders-key"
  ]
}
```

**Illustrative** response:

```json
{
  "data": {
    "kv/data/orders/config": ["read"],
    "kv/metadata/orders/": ["deny"],
    "transit/encrypt/orders-key": ["deny"]
  }
}
```

This is only an example of **returning effective permissions per path**; the response format depends on the API invocation method and Vault version. If the token is valid, `deny` on `kv/metadata/orders/` explains why GET value succeeds while LIST keys is forbidden.

Do not submit real tokens into unapproved incident tracking systems. Use operator verification workflows with an appropriate identity and Vault audit logs.

## 8. Step Four: Verify Client and Endpoint Configuration

| Component | Errors Commonly Mistaken for ACLs |
| --- | --- |
| `VAULT_ADDR`/endpoint | Mixing up dev, staging, and production Vault |
| TLS trust | CA/hostname mismatch; handshake fails before authentication |
| Enterprise Namespace | Token valid in another namespace, or policy in a different scope |
| Auth mount | `auth/kubernetes` is actually mounted under a different name |
| Role | Pod/login selects a role that does not match the workload |
| KV mount | Code uses `kv/` while the actual mount is named `secret/` |
| KV version | Using KV v1 paths for KV v2 or omitting `data/metadata` |
| Session manager | Stale cached token, renewal/re-login failure, or expired static token |
| Proxy/network | 403 from a proxy/WAF differs from an actual Vault ACL response |

**TLS failure is not a Vault ACL error**; token and policy checks only make sense after the client connects to the right Vault server over valid TLS. If a response comes from a proxy, determine the status origin before concluding Vault denied the request.

```mermaid
sequenceDiagram
    autonumber
    participant Java as Java Service
    participant Session as Spring Vault Session Manager
    participant Auth as Vault Auth
    participant Vault as Vault ACL
    participant KV as KV v2
    Java->>Session: Needs token for VaultTemplate.read()
    alt No valid token yet
        Session->>Auth: auth/kubernetes/login
        alt Login rejected
            Auth-->>Session: 400/403 depending on error
            Session-->>Java: Authentication error
        else Login succeeds
            Auth-->>Session: Vault token + policies
        end
    end
    Session-->>Java: Active token
    Java->>Vault: GET kv/data/orders/config
    alt Token invalid or expired
        Vault-->>Java: 403 / token error
    else Token valid but missing read
        Vault-->>Java: 403 permission denied
    else Token has read permission
        Vault->>KV: Read secret
        KV-->>Java: 200 or 404 if secret does not exist
    end
```

## 9. Retry, Session Refresh, and Fail Closed

**Do not retry every HTTP 403 infinitely.** Choose the response according to the root cause:

| Scenario | Is Retry Useful? | Action |
| --- | --- | --- |
| Wrong role, JWT, or AppRole Secret ID | No with the same credentials | Inspect/update the identity source via proper process |
| Vault token expired, auth method still healthy | Bounded refresh/re-login is possible | Use session lifecycle, verify new token |
| Token revoked | Only when workflow re-issues a valid identity | Do not resurrect a revoked token via workarounds |
| Valid token but ACL `deny` | No unless policy changes | Fail closed; fix policy/path through controlled change process |
| Vault 429, 5xx, or timeout | Possibly, depending on endpoint | Exponential backoff, jitter, bounded attempts |
| Secret does not exist (404) | Depends on business logic | Do not fall back to an uncontrolled secret |

When a secret cannot be read due to missing permissions, never fall back to indefinite plaintext logs/caches, secrets from another environment, or a root token. For valid caches, enforce TTL policies, access controls, encryption at rest, and invalidation upon credential revocation.

### 9.1. Side-Effect-Aware Retries

Some endpoints create resources: GET dynamic database credentials creates a lease, POST signs PKI certificates, or Transit creates/rotates data keys. If a timeout occurs after Vault has already succeeded, blindly resending the request can create **additional resources**.

For endpoints with side effects, evaluate idempotency, timeouts, request tracing, and cleanup before enabling retries. Separate handling for **Vault temporary unavailability** from **ACL denial**. Circuit breakers and bulkheads can limit cascade failures, but cannot fix incorrect permission policies.

## 10. Safe Logging and Monitoring

To diagnose without leaking secrets, log normalized fields:

```json
{
  "event": "vault_access_failure",
  "phase": "secrets_read",
  "auth_method": "kubernetes",
  "operation": "read",
  "path_group": "kv/data/orders",
  "http_status": 403,
  "classification": "permission_denied_unconfirmed",
  "trace_id": "<OPAQUE_TRACE_ID>"
}
```

`permission_denied_unconfirmed` indicates only that a 403 was observed; ACL denial is not yet proven. Only after verifying the token and capabilities should you record a substantiated `ACL_DENIED`. Do not log raw JWTs, `X-Vault-Token`, Secret IDs, KV values, database passwords, plaintext DEKs, PKI private keys, or full sensitive responses.

| Metric/Alert | Meaning |
| --- | --- |
| Login failures grouped by auth method/role | Identity binding error or auth configuration issue |
| 403 on secrets endpoints | Needs classification between token/session and ACL |
| Token renewal/re-login failures | Risk that all Vault calls will be disrupted |
| Remaining token TTL | Token nearing expiration, risk of renewal loop |
| 429/5xx/timeouts and p95/p99 latency | Vault/network incident requiring resilience controls |
| 403 following a policy change | Sign of policy/role/path drift |
| Audit events for `sys/policies` and auth roles | Track permission and configuration changes |

Avoid putting path values containing sensitive IDs or arbitrary user roles into metric labels. Use allowlisted endpoint groups to avoid leaks and cardinality explosions.

## 11. Exercise: Comparing Two Identities

Assume a test Vault has KV v2 enabled at `kv/` and contains secret `orders/config`. An operator creates policy `orders-read`:

```hcl
path "kv/data/orders/*" {
  capabilities = ["read"]
}
```

Kubernetes role `orders-service` attaches `orders-read`. Two workloads:

- **A**: service account `orders` in namespace `apps`, matching the auth role binding.
- **B**: another service account not permitted by the role.

| Test | Expected Result | Error Group |
| --- | --- | --- |
| A logs in via Kubernetes auth | Receives a valid Vault token | Authentication succeeded |
| A GET `kv/data/orders/config` | Succeeds if the secret exists | ACL read succeeded |
| A GET `kv/data/payments/config` | 403 if lacking permission | Authorization denied |
| A LIST `kv/metadata/orders/` | Denied if lacking `list` | Missing LIST capability |
| B logs in to role `orders-service` | Rejected by Vault | Authentication denied |
| A GET using a revoked token | Rejected by Vault | Invalid token/session |

To inspect **A**'s permissions in a test environment logged in with token A:

```bash
vault token lookup -self
vault token capabilities -self kv/data/orders/config
vault token capabilities -self kv/data/payments/config
vault token capabilities -self kv/metadata/orders/
```

Do not use an administrator token in place of token A for testing; admin requests can succeed even when the workload policy is misconfigured.

## 12. Integration Testing and Edge Cases

You can use an isolated test Vault or Testcontainers with dedicated auth methods and mounts for tests. Cases to verify:

1. **Valid login:** correct service account/JWT or AppRole; token is issued with expected policies.
2. **Invalid login:** invalid role, namespace, JWT, or Secret ID; no new token issued and no fallback to an over-privileged token.
3. **ACL read:** valid token reads `kv/data/orders/config` per policy.
4. **ACL deny:** same token reading `kv/data/payments/config` is denied; effective capabilities do not include `read`.
5. **LIST vs. READ:** KV v2 GET is allowed while metadata LIST is denied when `list` is missing.
6. **Expired/revoked token:** session refreshes if a valid mechanism exists, or reports a safe error; no infinite retries.
7. **Wrong mount/version/namespace:** distinguish path errors from policy errors without expanding permissions.
8. **System API:** KV workload cannot tune mounts; a separate operator identity can hold appropriate permissions including `sudo` when needed.
9. **Vault network failure:** simulate timeout/429/5xx; bounded retries and not treated as an ACL error.
10. **Log redaction:** no tokens, JWTs, Secret IDs, or secret values appear in logs/traces along failure paths.

Unit tests mocking `VaultTemplate` help verify Java-layer error mapping. **Integration tests against a real Vault** are what confirm auth role behavior, path matching, token expiry, and ACLs.

### Self-Check Questions

**Question 1:** A pod logs in successfully, but `GET kv/data/orders/config` returns 403. Can you conclude the Kubernetes role is wrong?

**Answer:** Not yet. Login succeeded; you need to check the token at read time, effective policies, and `read` on the KV v2 path.

**Question 2:** A service account is not in the list allowed by the Kubernetes role. Will adding `read` to the KV policy fix login?

**Answer:** No. Vault has not accepted the identity to issue a token. You must fix the binding/identity through the proper process.

**Question 3:** A workload can read a secret but cannot LIST keys in the same KV v2 mount. Has the token expired?

**Answer:** Not necessarily. GET requires `read` on `data/`; LIST requires `list` on `metadata/`.

**Question 4:** A request that succeeded for hours suddenly returns 403. Should you grant a wildcard policy?

**Answer:** No. Check token TTL/revocation/renewal, role changes, namespace, and policies before adjusting permissions.

## 13. Concise Incident Response Workflow

1. **Identify the rejected request:** login, token renewal, or secrets/System API; log the path group and sanitized status.
2. **Verify connectivity/TLS:** confirm the request reaches the right Vault before diagnosing ACLs.
3. **Verify identity/token:** auth mount, role, JWT/Secret ID, TTL, revocation, namespace, and session manager.
4. **Verify effective permissions:** run `vault token capabilities -self <logical-path>` with the exact identity; check `read/list/update/sudo`.
5. **Verify engine/path:** KV v1 vs. v2, `data/metadata` branch, Transit/PKI role, and System API.
6. **Choose remediation:** fix credentials when login is rejected; fix scoped ACLs when missing permission; refresh session on expired token; use bounded retries on transient Vault errors.
7. **Readback and monitor:** verify the request again, confirm sanitized logs/audits, and ensure denial cases still behave as designed.

**Remember:** authentication answers **"Does Vault accept this identity/token?"**; authorization answers **"Is the accepted token allowed to perform this operation on this path?"**. HTTP 403 can appear in either case. Diagnosing by stage, token, and ACL lets a Spring Vault application recover safely without breaking least-privilege principles.

### References

- [HashiCorp Vault — Authentication](https://developer.hashicorp.com/vault/docs/auth)
- [HashiCorp Vault — ACL policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — System API](https://developer.hashicorp.com/vault/api-docs/system)
- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
