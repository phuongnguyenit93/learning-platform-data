# Scope, Quota, and Expiry for Each Key

An API key is a credential commonly used to identify an application, integration, or service calling an API. Keys help the system know which client a request belongs to, enforce functional permissions, limit usage, and track the lifecycle of each integration. However, a static key can be copied and used by anyone holding it. Therefore, an API key must be granted least privilege, have clear quotas and expiration, be stored securely, be rotatable or revocable, and be monitored individually.

In API Security, an API key should not be treated as sufficient proof of end-user identity. A key typically identifies an application or project. If a request performs actions on behalf of a user, the system must still authenticate the user and check permissions on each object, property, and business state. The three policies `scope`, `quota`, and `expiry` answer three different questions: what the key can do, how much it can be used, and until when it can be used.

## 1. What does an API key identify?

An API key is a secret string issued to an application or integration. When a client sends the key, the server uses it to look up the key record and determine its owner, environment, permissions, and usage policies.

Example request:

```http
GET /api/v1/catalog/products HTTP/1.1
Host: api.example.com
X-API-Key: ak_live_7Kp2mQ.<secret-part>
Accept: application/json
```

Some APIs use the `Authorization` header with a custom scheme, which must follow the API contract. For API keys, a dedicated header such as `X-API-Key` helps distinguish application credentials from Bearer tokens representing a user or OAuth session.

An API key typically identifies:

- A project or workspace integrating with the API.
- A backend application, partner, or service account.
- A specific environment such as development, staging, or production.
- A specific integration so permissions, quotas, expiry, and revocation can be managed independently.

An API key does not by itself indicate which end user is acting. If many people share one application key, the server only sees that requests come from that application. User identity cannot be inferred from a shared key.

## 2. Scope, quota, and expiry solve three different problems

| Policy | Question | Example |
|---|---|---|
| Scope | What is the key allowed to do? | Read catalog only, cannot create or delete orders |
| Quota and rate limit | How much can the key be used? | 10,000 requests/day, maximum 10 requests/second |
| Expiry | Until when is the key valid? | Expires at a UTC timestamp or revoked earlier |

The three policies must be evaluated separately. A key with the `orders:read` scope can still generate heavy load without request limits. A key with remaining quota that has expired must still be rejected. A key that is unexpired and under quota must still not call functions outside its scope.

A key can simultaneously be subject to policies at multiple levels: key, project, tenant, endpoint, and system-wide. For example, a key may have a quota of 5,000 requests/day while its owning project is only allowed up to 20,000 requests/day across all keys combined. Aggregate limits help prevent creating multiple keys to bypass a project's quota.

## 3. Designing format and generating API keys

An API key should be a high-entropy random string created with a cryptographic random number generator. Do not use sequential IDs, application names, emails, timestamps, or predictable strings as secrets.

An operationally convenient format can consist of:

```text
ak_live_<key-id>.<secret>
```

- `ak` indicates this is an API key.
- `live` distinguishes the production environment from `test` or `dev`.
- `key-id` is the public identifier used to find the key record; it must not be used as an authentication secret.
- `secret` is the random secret part, displayed only when creating the key.

Java example generating the secret part with `SecureRandom`:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class ApiKeyGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private ApiKeyGenerator() {}

    public static String generateSecret() {
        byte[] bytes = new byte[32]; // 256 random bits
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
    }
}
```

Do not use `java.util.Random` to create credentials. The secret should be long enough to be practically impossible to guess by brute force. If the key has a prefix or key ID, that part only helps with identification and lookup; security must rely on the random secret.

Create separate keys for each application, project, environment, or partner. Do not share one production key across unrelated services. When one integration is compromised, separating keys makes it possible to revoke the right credential and reduce impact on other systems.

## 4. Storing keys securely on the server side

The server needs to verify the key on each request, but does not need to store the plaintext secret. A common flow is:

1. Client sends the key over HTTPS in the designated header.
2. Server parses the key ID or prefix to find the candidate record.
3. Server computes the hash/HMAC of the received secret using a securely managed algorithm and pepper.
4. Compare the computed value with the stored value using constant-time comparison.
5. If matched, check status, expiration, scopes, quotas, and other constraints.

Because API keys are randomly generated with high entropy, a cryptographic hash such as SHA-256 can be stored. HMAC-SHA-256 with a pepper stored outside the database in a secret manager or KMS adds another layer of protection if the database is leaked. Do not use fast hashes for low-entropy user passwords; random API keys have a different model, yet the pepper and its rotation process must still be protected.

Example computing HMAC-SHA-256 in Java:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;

public final class ApiKeyHasher {
    private ApiKeyHasher() {}

    public static byte[] hmacSha256(String secret, byte[] pepper)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(pepper, "HmacSHA256"));
        return mac.doFinal(secret.getBytes(StandardCharsets.UTF_8));
    }
}
```

When comparing byte arrays, use a constant-time function such as `MessageDigest.isEqual` rather than comparing byte-by-byte and stopping as soon as a difference occurs. The pepper must be loaded from a secret manager, not hardcoded in source code or stored next to hashes in the same database.

A key record can have these fields:

| Field | Purpose |
|---|---|
| `key_id` | Record identifier, non-secret |
| `secret_hash` | Hash/HMAC of the secret, never store plaintext secret |
| `owner_id` / `project_id` | Key owner |
| `environment` | `test`, `staging`, or `live` |
| `scopes` | List of granted functional permissions |
| `resource_constraints` | Allowed project, tenant, or resource boundaries |
| `rate_limit_policy_id` | Rate limit policy |
| `quota_policy_id` | Periodic quota policy |
| `created_at`, `created_by` | Key creation audit trail |
| `expires_at` | Expiration timestamp |
| `revoked_at`, `revoked_by` | Revocation timestamp and actor |
| `last_used_at` | Most recent usage timestamp |
| `status` | Current status per lifecycle rules |

The secret should only be displayed once upon creation. If a user loses the secret, create a new key and revoke the old one rather than re-displaying a stored secret. Do not put secrets in emails, tickets, logs, analytics, or notification contents.

## 5. Granting least-privilege scopes per key

Scope is the set of functional permissions a key is allowed to use. Scopes should be specific to actions, avoiding broad permissions like `full_access` if the application only needs part of the API.

Examples:

| Scope | Capability |
|---|---|
| `catalog:read` | Read product catalog |
| `orders:read` | Read orders within granted boundaries |
| `orders:create` | Create orders |
| `orders:update` | Update allowed order fields |
| `reports:export` | Export reports |
| `users:admin` | User administration functions, grant only when genuinely needed |

If an integration only synchronizes the catalog, the key only needs `catalog:read`. Do not grant `orders:create`, `orders:delete`, or `users:admin` for configuration convenience. When needs change, the owner can request a scope upgrade through a review and audit process.

### Scope does not replace object-level authorization

The `orders:read` scope only indicates the key may call the order-reading function. It does not mean the key can read every order in the system. The server must still bind objects by project, tenant, customer, or granted relationship. For partner integrations, the key can be restricted to a specific set of accounts or a specific project.

If a request combines an API key and a user access token, apply the intersection of both permission sets: is the application allowed to call that function, and is the user allowed to perform the action on the specific object? A valid key cannot elevate a user's permissions beyond their policy.

### Distinguishing scope from role

Roles typically describe groups of responsibilities such as `ADMIN`, `OPERATOR`, or `VIEWER`. Scopes describe API actions granted to a credential such as `orders:read`. A role may map to multiple scopes, but role names sent by the client should not be treated as a trusted source of permissions. Permissions must be derived from the verified key or token record and server policy.

## 6. Quota and rate limit per key

Quotas and rate limits both restrict usage, but serve different purposes.

| Mechanism | Limits | Example |
|---|---|---|
| Rate limit | Request rate over a short time window | 10 requests/second, maximum burst of 20 |
| Quota | Total consumption over a period | 100,000 requests/month or 5 GB data/day |
| Concurrency limit | Number of requests/tasks running simultaneously | Maximum 5 concurrent export jobs |
| Payload/resource limit | Size or cost of a single request | Maximum upload 10 MB, maximum batch 100 objects |

Rate limits protect service availability and dampen abnormal bursts. Quotas control budgets, contracts, or allocated consumption over a period. Concurrency and payload limits protect specific resources that raw request counts do not fully reflect.

### Per-key policies

For example, a partner key may be granted:

```yaml
keyId: partner-inventory-live
scopes:
  - catalog:read
  - inventory:read
rateLimit:
  requestsPerSecond: 8
  burst: 16
quota:
  requestsPerDay: 50000
  resetZone: UTC
concurrency:
  maxInFlight: 4
expiry:
  expiresAt: 2027-03-31T23:59:59Z
```

This is an illustrative configuration. Actual values must be based on system capacity, expected consumption, contracts, and endpoint sensitivity.

### Combining limits across multiple levels

Do not limit only per key. If a project can create multiple keys, per-key limits alone can be bypassed by creating more keys. Consider simultaneously:

- Per-key limits to detect abuse of a specific integration.
- Aggregate per-project/tenant limits to control total consumption.
- Per-endpoint or resource-group limits to protect expensive APIs.
- System-wide limits to protect shared capacity.
- IP or network-source limits where appropriate, without using IP as the sole identity.

A single request may have to pass through multiple limit buckets. The system should define the evaluation order, cost calculation, and consistent response information so clients know when they can retry.

## 7. Implementing reliable rate limits and quotas

In multi-instance environments, do not rely solely on in-memory counters inside each application instance. If there are 5 instances and each allows 100 requests/minute, a key could reach nearly 500 requests/minute when requests are evenly distributed. Use a shared state store or API gateway to enforce limits consistently.

Common algorithms:

- **Fixed window:** counts requests in fixed windows; easy to implement, but can create bursts at window boundaries.
- **Sliding window:** calculates usage over a sliding window; smoother, but can cost more state or computation.
- **Token bucket:** tokens are replenished at a defined rate; requests consume tokens, allowing bounded bursts.
- **Leaky bucket:** processes or emits requests at a steady rate, helping smooth out traffic.

Daily/monthly quotas need atomic updates so two concurrent requests cannot both bypass the limit. For requests with varying costs, quotas should be metered by consumption units such as number of records, bytes, processing seconds, or upstream calls rather than only counting requests.

Clearly define which requests count toward quota: received requests, successful requests, requests reaching upstream, or completed tasks. For asynchronous APIs, quota can be deducted when accepting the task or when executing it, but the contract must state this consistently. Retries and idempotency also need to be accounted for so clients are not charged multiple times for the same already-confirmed operation.

When a rate limit is exceeded, APIs commonly return `429 Too Many Requests`, optionally with `Retry-After` or headers indicating remaining limits. When a periodic quota is exceeded, `429` can also be used if the contract treats it as a usage limit; some APIs use a dedicated business error or `403` for exhausted quota. The key is distinguishing exhausted quota from an invalid token/key and clearly describing the reset time.

## 8. Expiry: key validity lifetime

Every key should have an `expires_at` or a maximum lifetime policy. Keys should not live indefinitely simply because an integration has operated for a long time. Expiration creates a checkpoint forcing owners to review the need, scopes, and who is using the credential.

When verifying a key, the server needs to check:

1. Does the key exist and does the secret match?
2. Is the key in an active state?
3. Has `revoked_at` been set?
4. Is the current time before `expires_at`?
5. Does the key belong to the current environment and resource server?
6. Do scopes, quotas, rate limits, and additional conditions permit the request?

Store timestamps in UTC and handle boundary conditions consistently. For example, a key expires when `now >= expires_at`; avoid ambiguous local timezones that cause keys to expire earlier or later than intended.

Expiry should be distinct from inactivity timeout. `expires_at` is a fixed expiration timestamp; `last_used_at` helps detect keys no longer in use. The system can alert on keys inactive for a long period and require owner confirmation or revocation, but should not automatically extend expiration merely because an arbitrary request arrived.

## 9. Key rotation and revocation

Rotation replaces an old key with a new key under a controlled procedure. The process typically includes:

1. Create a new key with appropriate owner, environment, scopes, quota, and expiry.
2. Display the secret once and deliver it via a secure secret management channel to the integrating application.
3. Update the application to use the new key; verify requests succeed and telemetry records the new key.
4. Maintain a short transition window if needed to avoid disruption, but with a clear end time.
5. Revoke the old key and confirm requests using the old key are rejected.
6. Record audit events for the creator, rotation time, and revoked old key.

Do not keep two keys coexisting permanently just because it is unclear which client is still using the old key. Use `last_used_at`, client ID, environment, and secret-redacted logs to find remaining dependent integrations. If a key is leaked, perform an emergency revocation first, then handle client updates and service recovery via the incident process.

Revocation must take effect quickly across all instances and gateways. If key status is cached, an invalidation mechanism or appropriately short TTL is needed. A revoked key must not continue working merely because a cache on one instance has not been updated.

## 10. Key verification flow in an API

A processing flow can be organized as follows:

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Read API key from header]
    B --> C{Key present in valid format?}
    C -- No --> X[401 Unauthorized]
    C -- Yes --> D[Look up key by key ID]
    D --> E{Secret hash matches?}
    E -- No --> X
    E -- Yes --> F{Active, not revoked, not expired?}
    F -- No --> X
    F -- Yes --> G{Scope allows endpoint and method?}
    G -- No --> Y[403 Forbidden]
    G -- Yes --> H{Quota and rate limit available?}
    H -- No --> Z[429 Too Many Requests]
    H -- Yes --> I[Check object and business rules]
    I --> J{Permitted?}
    J -- No --> Y
    J -- Yes --> K[Execute and record safe telemetry]
```

The diagram shows an illustrative logical order. Real systems may perform some steps at the gateway, filter, or service. Object/tenant checks must never be skipped just because the key passed authentication.

When returning errors, avoid revealing the key ID or detailed status to unauthorized callers. The same generic message can be used for nonexistent key, wrong secret, expired, or revoked to reduce key enumeration. Internal logs still need to categorize the cause without recording the raw secret.

## 11. Example data model and permission check

Abbreviated model example using PostgreSQL syntax:

```sql
CREATE TABLE api_keys (
    key_id VARCHAR(80) PRIMARY KEY,
    secret_hash BYTEA NOT NULL,
    owner_id UUID NOT NULL,
    project_id UUID NOT NULL,
    environment VARCHAR(20) NOT NULL,
    scopes JSONB NOT NULL,
    quota_policy_id UUID,
    rate_limit_policy_id UUID,
    created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    last_used_at TIMESTAMPTZ
);
```

An actual schema can also store `created_by`, `revoked_by`, status, pepper version, resource constraints, and audit metadata. Do not store raw secrets in database columns.

Verification pseudocode:

```java
ApiKeyRecord key = keyRepository.findByKeyId(parsed.keyId())
    .orElseThrow(InvalidApiKeyException::new);

byte[] candidate = hasher.hmacSha256(
    parsed.secret(), pepperProvider.forVersion(key.pepperVersion()));
if (!MessageDigest.isEqual(candidate, key.secretHash())) {
    throw new InvalidApiKeyException();
}

Instant now = clock.instant();
if (key.revokedAt() != null || !now.isBefore(key.expiresAt())) {
    throw new InvalidApiKeyException();
}

if (!key.scopes().contains(requiredScope)) {
    throw new InsufficientApiKeyScopeException();
}

quotaService.consume(key.keyId(), key.projectId(), requestCost);
```

This is pseudocode, not a complete filter. In real implementations, nonexistent keys and wrong secrets must be handled uniformly, the pepper must be chosen by the version stored on the record, rate limits/quotas must be applied atomically, `last_used_at` updates should avoid causing a database write on every request under high traffic, and object permissions must be checked in the business service. If `quotaService.consume` rejects, do not execute business side effects.

## 12. API keys in browsers and public applications

A key embedded in frontend JavaScript, widely distributed mobile apps, or public source code can be extracted by users. Minification, obfuscation, or placing a key in build-time environment variables does not make it a secret; the value can still appear in the bundle, memory, or client requests.

If a public key is needed to identify a project or use an API with public data:

- Grant only the necessary read permissions for public data.
- Restrict allowed APIs, endpoints, and resources.
- Use origin/referrer restrictions when supported by the provider, while understanding these restrictions do not replace server-to-server authentication.
- Set tight quotas and rate limits, monitor usage, and alert when exceeding normal patterns.
- Never attach private data access or sensitive actions to a public key.

For operations requiring a secret, call the API through a backend/BFF controlled by the organization. The backend keeps the key in a secret manager and enforces end-user authorization. CORS only controls whether browsers can read cross-origin responses; it does not make an API key in the frontend secret.

## 13. Combining API keys with user authentication

A partner API may need to know both the calling application and the user the application represents. In that case, the API key and user access token have distinct roles:

| Credential | Identifies | Controls |
|---|---|---|
| API key | Application/project/partner | Integration scope, quota, expiry, environment |
| User access token | User or user session | Identity, user scopes, audience, and lifetime |

The server needs to verify both credentials according to the contract. Final permissions must satisfy both the application's policy and the user's policy. For example, if an API key has `orders:read` but the user token lacks order-reading permission, the request must still be rejected. If the user token has higher privileges but the key only has `catalog:read`, the key still cannot be used to call order functions.

For service-to-service calls, long-lived API keys are usually not the best choice if the system can use OAuth 2.0 Client Credentials, workload identity, or mTLS. These mechanisms provide better client authentication and infrastructure-managed credential lifecycles in many environments. If API keys are still used, restrict lifetime, scopes, usage sources, and revocation capability.

## 14. Testing scope, quota, and expiry

Testing needs to include valid cases, unauthorized cases, and boundary conditions:

| Category | Test cases |
|---|---|
| Format and verification | Missing key, wrong prefix, nonexistent key ID, wrong secret, truncated secret, or key with invalid entropy/format |
| Scope | Key with only `catalog:read` attempts to call `orders:create`; read-only key attempts to call `PATCH`; valid scope but object belongs to another tenant |
| Quota | Final request reaching exact quota, next request exceeding quota, period reset, concurrent requests, multiple keys in the same project |
| Rate limit | Burst, exceeding rate, retrying after `Retry-After`, multiple instances and multiple gateways processing together |
| Expiry | Just before expiration, at exact expiration timestamp, after expiration, timezones and clock skew |
| Revocation | Revoking while key is cached, concurrent requests during revocation, verifying all instances reject the old key |
| Rotation | New key works, overlap period, old key revoked, old client receives appropriate error |
| Leakage | Secret does not appear in logs, traces, exceptions, analytics, responses, or error messages |
| Boundaries | Test key cannot call live API; project A key cannot access project B resources |

Specifically test concurrent quotas and distributed revocation. A simple sequential test can miss race conditions allowing multiple requests to exceed thresholds simultaneously or leaving one instance still accepting a revoked key.

## 15. Monitoring and responding when keys are exposed

Logs should record `key_id`, owner/project, environment, route template, method, checked scopes, verification result, remaining quota, status code, and request ID. Do not log raw keys or secrets. Things to monitor include:

- Key used from unusual network sources or environments.
- Sudden spikes in requests, authentication errors, or `429` counts.
- Key calling endpoints outside normal usage patterns.
- Keys approaching expiration, unused, or having broader scopes than needed.
- A project creating too many keys or multiple keys hitting limits abnormally.

When a key is suspected of exposure, identify the relevant key ID and project, revoke the key, inspect logs over the timeframe, assess accessed data and actions, then create a replacement key with appropriate scope/quota/expiry. If the key appeared in a repository or logs, handle history and copies as well according to secret management procedures. Removing the key from the current file does not automatically invalidate old copies.

## 16. Per-API-key management checklist

- [ ] Each key belongs to a specific owner/project and a specific environment.
- [ ] Secrets are generated using a cryptographic random generator with sufficient entropy and displayed only once.
- [ ] Server stores only hash/HMAC, pepper is managed outside the database, and comparison avoids timing leaks.
- [ ] Each key has only necessary scopes; functional permissions do not replace object/property checks.
- [ ] Quotas, rate limits, concurrency, and payload limits are configured according to usage and risk.
- [ ] Aggregate limits exist at the project/tenant level to prevent bypassing quotas by creating multiple keys.
- [ ] Each key has expiry, revocation status, creator/revoker, and `last_used_at`.
- [ ] Rotation has a short transition window, verifies the new key, and revokes the old key.
- [ ] Keys do not appear in URLs, source code, logs, traces, tickets, or public clients as secrets.
- [ ] API checks audience/environment, scope, quota, and object before performing side effects.
- [ ] Alerts exist for keys nearing expiration, inactive keys, and abnormal usage.
- [ ] An incident response procedure exists and verifies revocation across all instances when a key is exposed.

## Conclusion

Every API key needs its own policy for permissions, usage limits, and lifetime. Scope limits functions, quota/rate limit protects capacity and budgets, and expiry along with rotation/revocation controls the credential lifecycle. When combined with secure hash storage, per-project/environment key separation, object checks, and monitoring, the system can substantially limit impact if a key is exposed. An API key still only identifies the integration; end-user permissions and per-resource permissions must be checked under separate policies.
