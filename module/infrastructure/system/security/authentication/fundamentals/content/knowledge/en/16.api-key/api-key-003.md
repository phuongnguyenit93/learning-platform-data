# Key scope

**Key scope** is the set of actions and resources an API key is permitted to use. When a client presents a valid API key, the server needs to determine which integration, service, or project the key represents, which endpoints it is allowed to call, on which tenant's data, and under what conditions. Well-designed scopes limit damage if a key is leaked or misused.

This lesson belongs to the **API key** chapter in the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Learners will understand how to distinguish API keys from user identities and OAuth scopes; design scopes by action, resource, and tenant; apply least privilege; combine environment, network, expiration, and quota restrictions; and protect the lifecycle of key creation, storage, rotation, and revocation.

An important principle: **a valid API key only proves the caller holds an issued credential. It does not automatically prove who the end user is or that the caller has permission to access all data.** The server must still check scopes, key status, tenant, object-level permissions, and business conditions.

## 1. What problem do API keys and scopes solve?

An API key is typically a random secret string issued to an application, integration, or service to authenticate requests to an API. For instance, a course synchronization service might use a dedicated key to read course lists and update completion status.

If the system only checks “does the key exist in the database?”, a key issued broad privileges can perform far too many actions. Key scope adds explicit boundaries:

- Which key can call which API?
- Which resource types can the key read, create, update, or delete?
- Which tenant or project can the key operate within?
- Is the key allowed to call administrative endpoints or sensitive operations?
- Is the key restricted by environment, time, network, or usage limits?

Examples:

| API key | Granted Scope | Allowed Actions |
| --- | --- | --- |
| `course-sync-read` | `courses.read` | Read authorized course lists and details. |
| `completion-writer` | `completions.create`, `completions.read` | Record and read completion statuses. |
| `billing-export` | `invoices.read` | Read invoices within the granted scope to export reports. |
| `platform-admin` | Special administrative privileges | Issued only for administrative workflows with enhanced controls. |

If `course-sync-read` is leaked, an attacker should not be able to issue certificates, change permissions, or read billing data. Scopes do not prevent every abuse, but they shrink the range of actions a leaked key can perform.

## 2. Distinguishing API key, identity, and scope

These concepts are often conflated:

| Component | Role | Example |
| --- | --- | --- |
| **API key** | Credential a client presents for the server to authenticate the request. | Secret string issued to the `course-sync` integration. |
| **Key identity / owner** | Internal entity the key represents and that bears responsibility. | `client_id=course-sync-prod`, owned by the training integrations team. |
| **Scope** | Set of actions or permissions the key can request. | `courses.read`, `completions.create`. |
| **Resource / tenant binding** | Data scope the key can affect. | Only data of tenant `org-7` or project `project-12`. |
| **Restriction** | Additional conditions when using the key. | Production environment, IP allowlist, expiration, or quota. |

An API key is typically a **bearer credential**: whichever party holds the secret string can present it. Therefore, keys must be protected like passwords or sensitive tokens. However, a key usually represents an integration/service rather than an end user.

**Do not use an API key as proof that a human logged in with MFA.** If an API needs to act on behalf of a user, an appropriate delegation/token mechanism is required to convey authenticated and authorized user context.

## 3. Designing scopes by action and resource

A good scope must clearly express **which action on which type of resource**. Scope names are merely a convention; the server must map them to actual policies.

### 3.1. Separating read and write permissions

Example for a courses API:

| Scope | Example Action |
| --- | --- |
| `courses.read` | View course lists and details. |
| `courses.create` | Create new courses. |
| `courses.update` | Edit course metadata or content. |
| `courses.archive` | Archive courses per allowed workflow. |
| `courses.delete` | Delete courses if supported by business rules and caller is authorized. |

Avoid a catch-all scope like `courses.manage` for every integration if most only need read access. Write, delete, membership change, or certificate issuance permissions carry higher impact than read permissions and thus require separate scopes, separate approvals, or step-up authentication.

### 3.2. Scopes must bind to specific resource types

A scope like `read` is too generic. It does not indicate which type of data is being read. Choose clearly namespaced names, for example:

- `learners.read`
- `courses.read`
- `completions.create`
- `certificates.issue`
- `certificates.revoke`
- `webhooks.manage`

Scope names should be stable, with descriptions, owners, and corresponding policies. Do not change the meaning of a scope currently in use without assessing existing keys.

### 3.3. Scopes do not replace object-level authorization

Suppose a key has the `invoices.read` scope. That may allow calling the invoice-reading endpoint, but **does not automatically allow reading invoices of every tenant or every customer**.

The server must still check:

- Which tenant or project the key belongs to.
- Whether the resource ID belongs to that tenant/project scope.
- Whether the caller has permission on the exact object and business state.
- Whether the request exceeds data limits or intended usage purpose.

For example, `GET /invoices/inv-99` must not return tenant B's invoice merely because tenant A's key has the `invoices.read` scope. Checking only scope while skipping object-level authorization still leaves the system vulnerable to IDOR/BOLA.

## 4. Scopes, roles, permissions, and OAuth scopes

Permission models are related but not identical:

| Concept | Meaning |
| --- | --- |
| **Scope** | Permission-range label attached to a credential or token within a protocol/policy. |
| **Permission** | Specific right to perform an action on a resource. |
| **Role** | Collection of permissions assigned to a principal by responsibility. |
| **Policy** | Rule deciding whether to allow an action based on subject, action, resource, and context. |

An API key can store a scope list directly in the key record. When a request arrives, the server maps scopes to permissions or evaluates policies. In OAuth 2.0, scopes are typically permission strings a client requests and the authorization server grants in an access token. **An OAuth scope is not a self-enforcing permission**: the resource server still needs to define and enforce how scopes map to privileges.

Example:

```text
API key record:
  key_id: key_82a
  client_id: course-sync-prod
  tenant_id: org-7
  scopes:
    - courses.read
    - completions.create
  status: active
  expires_at: 2027-01-01T00:00:00Z

Request:
  GET /v1/courses

Authorization decision:
  authenticate key
  require key.status == active
  require key has courses.read
  require requested tenant == org-7
  require resource policy allows this client
```

If the system uses RBAC/ABAC, scope can serve as one input to policy rather than the entire policy. For instance, `certificates.issue` may still require the course to be completed, the learner to belong to a valid tenant, and the key to be authorized to issue that certificate type.

## 5. Limiting scope by tenant, project, and environment

### 5.1. Tenant binding

In multi-tenant systems, a key should be bound to a specific tenant or set of tenants. Never allow clients to supply `tenant_id` themselves and treat that value as the allowed scope.

The flow should:

1. Authenticate the key and locate the internal key record.
2. Retrieve the tenant/project binding from the trusted record.
3. Compare request context with the binding and allowed policies.
4. Verify the resource belongs to that tenant.
5. Record an audit log with key ID, tenant, resource, and outcome.

If an integration genuinely needs multi-tenant access, explicitly declare the list/scope with an owner and approval; never use a global key with implicit access.

### 5.2. Environment separation

Create separate keys for development, staging, and production:

- Development keys cannot call production.
- Staging keys only access test data.
- Production keys must not be copied onto personal machines or test environments.
- When changing environments or owners, create a new key via the provisioning process.

Merely putting `prod` in metadata is insufficient. The API must verify both the key's environment and the environment the resource server is serving.

### 5.3. Network and caller-source restrictions

IP allowlists, mTLS, or endpoint restrictions can reduce the chance of a key being used from an unfamiliar source. However, IP is a network signal/region, not a complete identity; NAT, proxies, cloud egress, and deployment environments can change addresses. If using allowlists, maintain procedures for updating, testing, and handling IP changes.

HTTP referrer/origin restrictions are often helpful as a limiting layer for public API keys in browsers, but **do not turn a client-side key into a secret**. Headers/referrers can be spoofed in other environments; do not grant sensitive permissions based solely on origin checks.

## 6. Principle of least privilege when issuing keys

A key should only have the **minimum permissions needed for a specific integration**. Do not grant broad permissions just to avoid reconfiguring later.

Recommended procedure:

1. Identify the accountable owner and the service using the key.
2. List the endpoints and actions actually needed.
3. Select the smallest possible scopes, separating read/write/delete/admin.
4. Bind tenant/project and environment.
5. Set expiration, quotas, and network conditions according to risk level.
6. Require approval when the key has sensitive permissions or multi-tenant access.
7. Test both allowed requests and requests that must be denied.
8. Record owner, purpose, issuance date, expiration date, and rotation procedure.

For example, an integration that only syncs course lists hourly does not need `certificates.issue`, `users.delete`, or `admin.*`. When business needs change, create or adjust keys through an audited management process rather than silently elevating an old key's permissions.

## 7. API keys are bearer secrets: protecting generation and storage

### 7.1. Generate high-entropy keys

API keys should be created using a cryptographically secure pseudo-random number generator (CSPRNG), sufficiently long and free of predictable structure. Never construct keys from application names, timestamps, incrementing numbers, or email hashes.

A common format:

```text
ak_live_<public-prefix>_<random-secret>
```

The prefix can help identify the environment or locate the record in the system, but must not contain sensitive information. The secret portion must have high entropy; never reuse the same secret across multiple integrations.

### 7.2. Display secrets only at creation

After issuing a key, the UI can display the secret once so the owner can store it in a secret manager. Once the user leaves the screen, the server does not need to show the original secret again. If a key is lost, create a new key and revoke the old one per procedure.

Because API keys are randomly generated with high entropy, servers can usually store a **hash/HMAC verifier** rather than the plaintext secret. For example, use HMAC with a pepper kept separately in KMS/secret manager for lookup/verification; the exact choice must account for the threat model and key lookup architecture. If a key has low entropy or is user-chosen, use storage suited to weak secrets such as password hashing. Do not put secrets in logs or analytics systems.

### 7.3. Transmit keys securely

- Send only over TLS; reject or redirect insecure flows per policy.
- Use a dedicated header such as `X-API-Key` or the `Authorization` mechanism defined by the API documentation.
- Do not place keys in query strings, URLs, paths, or parameters that can appear in browser history, proxy logs, and analytics.
- Do not write headers containing keys into application logs, tracing, error reports, or audits.
- Do not embed production secrets in source code, container images, frontend bundles, or mobile apps.
- Store keys in an appropriate secret manager; restrict which people and workloads can read or use them.

**API keys embedded in browser/mobile apps cannot be kept secret from device users.** If a public client must call an API, only use keys with tightly restricted/public permissions such as project identification, quotas, or public data access. For private data or actions on behalf of a user, use a backend-for-frontend or OAuth/OIDC with an appropriate flow (such as Authorization Code + PKCE for public apps).

## 8. Enforcing scopes at the API server

An authorization decision must rely on the authenticated key and trusted server-side data, not on a `scope` field sent by the client.

Example pseudocode:

```text
handleRequest(request):
    rawKey = readApiKeyFromConfiguredHeader(request)
    keyRecord = lookupAndVerifyKey(rawKey)

    require keyRecord exists
    require keyRecord.status == "active"
    require keyRecord.expiresAt is absent or now < keyRecord.expiresAt
    require request.environment is allowed by keyRecord
    require request.sourceNetwork satisfies keyRecord restrictions

    action = mapRouteAndMethodToPermission(request)
    require keyRecord.scopes contains requiredScope(action)

    tenant = keyRecord.tenantBinding
    resource = loadResource(request.resourceId)
    require resource.tenantId == tenant
    require policyAllows(keyRecord.clientId, action, resource, request.context)

    enforceQuotaAndRateLimit(keyRecord.keyId, action)
    recordSecurityAudit(keyRecord.keyId, action, tenant, resource.id)
    return executeRequest()
```

Key points to note:

- `mapRouteAndMethodToPermission` must be configured server-side. Do not accept scopes from query/body.
- Disabled or expired keys must be rejected even if the secret is still right.
- Routes and HTTP methods must map explicitly to actions; never allow a write endpoint to be invoked via another method without checking.
- Resources and tenants must be loaded/checked server-side; do not trust client-supplied IDs to belong to the key's scope.
- Quotas/rate limits do not replace authorization, but help curb brute force and abuse.
- Audits should log only key ID/prefix and necessary metadata, never the secret.

### 8.1. Scope and quota are two different limits

Scope limits **what can be done**; quota/rate limit limits **how much or how fast**. A key with `courses.read` can still cause heavy load if allowed to send millions of requests. A key with a low quota but `admin.*` scope can still perform dangerous actions in just a few requests.

Combine permissions, quotas, burst limits, payload sizes, pagination, timeouts, and per-client anomaly detection.

## 9. Rotation, revocation, and scope changes

Keys have a lifecycle: creation, distribution, usage, renewal/rotation, revocation, and metadata deletion per policy. Do not keep a key indefinitely merely because the integration has been running for a long time.

### 9.1. Zero-downtime rotation

A rotation workflow can include:

1. Owner requests a new key with reviewed scopes/bindings.
2. Server issues the new key and displays the secret only once.
3. Integration updates the secret in the secret manager and deploys the new version.
4. Monitor successful requests using the new key; confirm the old key is no longer needed.
5. Revoke the old key and check for any remaining usage.
6. Save audit logs and update the inventory.

During the transition window, two valid keys may coexist, but each must have its own ID and status, a clear transition deadline, and permissions no broader than needed.

### 9.2. Emergency revocation

When a key is leaked:

- Mark the key revoked at the management source and block new requests.
- Identify the tenant, scopes, resources, and timeframe during which the key could have been abused.
- Inspect logs by key ID/prefix without needing to search for the original secret.
- Rotate other secrets if they were stored together or may have been exposed simultaneously.
- Audit data that was read/modified and revoke derived sessions/tokens if any.
- Issue a replacement key with least-privilege scopes after fixing the root cause.

If keys are exchanged for JWTs or self-contained tokens, understand that revocation may depend on token expiration, introspection, denylists, or resource-server status checks. Do not claim instant revocation if the API still accepts the old credential until it expires.

### 9.3. Changing scopes

If scopes are stored in the database and checked on every request, narrowing permissions can take effect as soon as the record updates or caches expire. If permissions are packaged into self-contained tokens, changes at the issuer may not affect already-issued tokens until they expire or a revocation mechanism applies.

When expanding scopes, require risk-based approval and record the reason. When reducing scopes, monitor whether the integration breaks and confirm old permissions are gone. Never change the meaning of an existing scope name without explicit versioning/migration.

## 10. Threat model for API key scope

| Threat | Cause | Control |
| --- | --- | --- |
| **Key leakage** | Key in source code, logs, URLs, tickets, or frontend bundles. | Secret manager, redaction, secret scanning, rotation, and revocation. |
| **Over-scoped key** | Granting `admin.*` or write/delete privileges to a read-only integration. | Least privilege, dedicated scopes, approval, and periodic reviews. |
| **Cross-tenant access** | Trusting tenant ID from request or sharing keys across multiple tenants. | Server-side tenant binding and object-level authorization. |
| **Key sharing** | Multiple integrations/people sharing one key. | Separate keys per owner, service, environment; audit by key ID. |
| **Browser/mobile extraction** | Secret embedded in bundles or apps can be extracted. | Never put sensitive secrets in public clients; use BFF/OAuth appropriately. |
| **Replay / token theft** | Bearer key stolen and reused from elsewhere. | TLS, expiration, network limits when appropriate, rate limiting, rotation, monitoring. |
| **Brute-force discovery** | Short, predictable keys or unlimited key verification endpoints. | CSPRNG, high entropy, rate limiting, uniform responses, scanning detection. |
| **Stale key** | Key has no owner or never expires after integration stops. | Inventory, owner, expiry, reviews, and policy-based auto-revocation. |
| **Privilege escalation** | Wrong endpoint scope mapping or trusting client-supplied scopes. | Server-side permission mapping, deny-case testing, route/policy change reviews. |
| **Confused deputy** | Broadly privileged service uses its key to access resources the caller is not allowed to reach. | Bind caller, tenant, object, context, and delegate properly. |

## 11. Practical scenario: course-reading key used to issue certificates

**Context:** A `course-sync` integration only needs to synchronize course lists. When creating the key, the development team grants `courses.read` and `certificates.issue` to avoid requesting more permissions later. An exposed log contains the API key. An attacker uses the key to issue fake certificates.

**Analysis:**

1. The key authenticated properly, but its **scope exceeded the integration's needs**.
2. Exposing the key turned a valid credential into a tool for executing a sensitive action.
3. The API may have checked only `certificates.issue` without checking course completion, tenant, and learner conditions.
4. Missing inventory/owner or alerts on anomalous issuance-scope usage delayed incident detection.

**How to redesign:**

- Issue a key with only `courses.read`, bound to the appropriate tenant/project and environment.
- If certificate issuance is needed later, create a separate key for that workflow with `certificates.issue`, an owner, approval, and appropriate quota.
- Never log secrets; if leaked, revoke the key, audit usage history, and issue a new key.
- The Certificate API must verify scope, tenant, permissions on learner/course, completion results, and idempotency before issuing.
- Monitor key ID, actions, tenant, outcomes, and request volume to detect abuse.

**Exercise:** If an integration needs to read courses across three tenants, should you use one unrestricted key or three separate keys? A more controllable option is issuing a key per tenant if operations permit; if using a single multi-tenant key, the tenant list must be explicitly declared, owned/approved, and every request must still enforce tenant checks server-side.

## 12. Key scope design checklist

- [ ] Every key has a clear owner, purpose, client/service, and environment.
- [ ] Scopes are separated by resource and action; separating read, write, delete, admin, and sensitive operations.
- [ ] No wildcards or broad permissions granted if the integration does not need them.
- [ ] Keys are bound to tenant/project; self-declared tenant IDs from requests are never trusted.
- [ ] Distinguish scope, role, permission, policy, quota, and network restrictions.
- [ ] Enforce route/method -> permission mapping on the server; never trust client-sent scopes.
- [ ] Check object-level authorization and business conditions after scope succeeds.
- [ ] Generate high-entropy random keys; display secrets only at creation.
- [ ] Transmit over TLS/headers; never place keys in URLs, source code, frontend bundles, or logs.
- [ ] Store appropriate verifiers/hashes/HMACs and protect peppers/secrets in KMS or a secret manager.
- [ ] Maintain expiry, rotation, revocation, inventory, and periodic permission reviews.
- [ ] Rate limiting, quotas, anomaly monitoring, and a leaked-key response workflow exist.
- [ ] Test both permitted requests and requests with wrong scope, wrong tenant, expired keys, or revoked keys.
- [ ] Do not use API keys to assume a user is authenticated or has authorized an action.

## 13. Self-check questions

**1. Does a valid API key mean the caller can call every endpoint?**  
No. The key must still be active, in the right environment, and satisfy scope, tenant, resource policy, and business conditions.

**2. Does the `invoices.read` scope allow reading invoices of all tenants?**  
No. Scope limits the action; tenant binding and object-level authorization limit which data can be accessed.

**3. How does scope differ from quota?**  
Scope answers “what is allowed”; quota answers “how much or at what rate.”

**4. Does an API key prove the end user logged in with MFA?**  
No. API keys typically represent a client/service. If acting on behalf of a user is needed, use a delegation mechanism and pass protected authentication context.

**5. Why shouldn't sensitive API keys be embedded in the frontend?**  
Because users or attackers can extract secrets from bundles, memory, or requests. Referrer/origin restrictions only reduce certain abuses and do not make the secret confidential.

**6. Why are separate keys needed per integration?**  
To separate owners, scopes, environments, auditing, and revocation. A shared key increases blast radius and obscures incident sources.

**7. If a scope is reduced in the database, do issued tokens/keys definitely lose access immediately?**  
Not necessarily. Effectiveness depends on how the API looks up scopes, caching, self-contained tokens, introspection, and revocation mechanisms.

**8. Besides creating a new key, what must be done when a key is leaked?**  
Revoke the old key, determine scope/tenant impact, review logs and actions, assess accessed data, rotate related secrets, and fix where the key leaked.

**Takeaway:** Key scope limits what an API key is permitted to do. Design around **resource + action + tenant**, apply least privilege, enforce permissions server-side, protect keys as bearer secrets, and manage the full lifecycle. Scope is only one part of authorization; it does not replace object-level permission checks, user context, or business conditions.
