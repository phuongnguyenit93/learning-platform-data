# Never Use API Keys in Place of User Authorization

An API key is commonly used to identify an application, project, or integration calling an API. It can tell the server which client a request came from, enforce quotas, and restrict which endpoints the client may use. However, an API key does not by itself prove who the acting user is, which tenant they belong to, or whether they are authorized to read and modify a specific object.

For example, an e-commerce application has an API key to call the product catalog service. If a user logs into the application and sends a request to view an order, having a valid API key in the request only indicates the application holds an issued credential. The server must still authenticate the user and verify whether that user is authorized to view that order. Relying solely on the API key means anyone who obtains the key could exercise the application's permissions.

In the `SECURITY_API_SECURITY` module, API security is designed per endpoint, data object, and business flow. An API key can be part of client identification or integration authentication, but it does not replace user authentication, functional authorization, object/tenant authorization, and business state checks.

## Learning objectives

After this lesson, learners will be able to:

- Distinguish application/client identity from user identity.
- Explain what an API key proves and what it does not prove.
- Design a model combining API keys, user authentication, and endpoint/object authorization.
- Limit each key's scopes, quotas, and permissions according to the principle of least privilege.
- Manage the key lifecycle: creation, distribution, storage, rotation, revocation, and leak investigation.
- Recognize risks of API keys in browsers, mobile apps, URLs, logs, and source code.
- Test cross-user/tenant access and ensure keys do not become system-wide access privileges.

## 1. Who does an API key represent?

An API key is a credential issued by the system to an application, project, integration, or workload. When the server receives a valid key, it can identify the client to which the key was issued according to system policy.

A key is typically associated with management metadata such as:

- Owner or organization responsible for the integration.
- Application name, environment, and usage purpose.
- APIs, operations, or resources the key is allowed to call.
- Quotas, rate limits, IP restrictions, or time limits if applicable.
- Active status, creation date, expiration date, and rotation history.

An API key does not inherently contain end-user identity. If a key is embedded in a mobile app or web frontend, thousands of users may send requests using the same key. The server sees the same client identity, even though each request was initiated by a different person.

### 1.1. Distinguishing principal types

| Principal | Represents | Example | Decisions to check |
|---|---|---|---|
| User principal | Logged-in person or delegated user | `user-123` | Which orders can this person read, which fields can they edit, which actions can they perform? |
| Application/client principal | Application or project issued a credential | `mobile-store-app` | Which APIs can this client call, which quota does it use, is it revoked? |
| Workload/service principal | A service or workload in the system | `order-service` | Which services can this service call and which operations can it execute? |
| Tenant/organization context | Organizational boundary the request operates within | `tenant-abc` | Does the resource belong to the authenticated and authorized tenant? |

A single request can carry multiple contexts at once. For example, `mobile-store-app` sends a request on behalf of `user-123` in `tenant-abc`. The server needs to verify the client credential if required by contract, authenticate the user token, determine the tenant from trusted context, and check permissions on the resource. Do not collapse these identities into a single `clientId` or self-declared `X-User-Id` from the client.

### 1.2. Is an API key authentication?

An API key is a type of credential and can be used to authenticate or identify an application at the client level. Saying "an API key does not replace user authorization" means the key is insufficient to determine an end user's permissions on data and business operations.

A valid key may allow a client to call a public API or a narrowly scoped integration operation. That does not mean the caller is allowed to access every account, tenant, or object. Nor should a valid key be treated as proof that a user has logged in.

## 2. Risks of using API keys instead of user authorization

### 2.1. Every user shares the application's permissions

Suppose a frontend sends the same `X-API-Key` for all users. The backend checks only the key and returns data by `orderId`:

```http
GET /api/orders/ord-9002
X-API-Key: app-key-abc123
```

If the server does not authenticate the user and verify the relationship between the user and the order, a user can swap `orderId` to read someone else's order. A valid key only confirms the request uses the application's credential; it does not confirm order ownership.

This is Broken Object Level Authorization (BOLA/IDOR). If the key is also granted broad permissions, an incident can affect every user of the application.

### 2.2. A leaked key means client permissions are abused

API keys placed in JavaScript bundles, mobile apps, public config files, or URLs can be extracted. Attackers do not need to compromise a specific user's account if the key alone suffices to call endpoints. They can use the key from scripts or another server, consume quotas, enumerate data, incur costs, or exploit operations granted to the key.

There is no way to keep a secret genuinely secret inside client code distributed to end users. Obfuscation or encrypting the key inside the app does not make it a safe secret because the application must decrypt or use the key at runtime.

### 2.3. Broad-privilege keys become shared accounts

A single key might be configured with read, write, admin, or multi-tenant access. When a key is used by multiple applications and environments, it is very hard to determine which request source is responsible when abuse occurs. Revoking the key can also disrupt multiple integrations simultaneously.

Treat each key as a credential with its own scope, owner, and lifecycle. Do not use one all-powerful key across every environment, service, or partner.

### 2.4. Confusing quotas with authorization

Rate limits can stop a client from sending too many requests, but do not decide which data the client is allowed to read. An unauthorized request can still succeed if quota remains. Conversely, a legitimately authorized user can still be rate-limited when exceeding thresholds.

Quotas and authorization solve two different problems: quotas limit resource consumption; authorization limits accessible actions and data.

## 3. Designing a model combining API keys and user authorization

### 3.1. Defining each verification layer

For applications with logged-in users, a request flow typically requires these steps:

1. Receive the API key if the contract requires application identification.
2. Check that the key exists, is valid, belongs to the right application/environment, and has permission to call the operation.
3. Authenticate the user via an appropriate access token or session.
4. Determine the tenant and context from the verified identity or a trusted delegation mechanism.
5. Check whether the user has permission to perform the action on the endpoint.
6. Check whether the resource belongs to the user/tenant boundary or whether the user has an authorized relationship to the resource.
7. Check permissions on individual properties and business state conditions.
8. Execute the request, record audit logs, and enforce appropriate quotas/rate limits.

Not every API needs both an API key and a user token. A public API reading only catalog data can use a restricted client key to manage quotas. A personalized API needs user authentication and object authorization. A service-to-service API can use workload identity or OAuth client credentials. Choose principals suited to the purpose—do not add API keys just because you can.

### 3.2. Access decision flow

```mermaid
flowchart TD
    A[HTTP request] --> B{API key required?}
    B -- Yes --> C[Check key and client status]
    B -- No --> F
    C --> D{Client allowed to call operation?}
    D -- No --> E[403 or credential error per policy]
    D -- Yes --> F{Endpoint requires user identity?}
    F -- Yes --> G[Authenticate user token/session]
    F -- No --> K[Check client/service permissions]
    G --> H{User valid?}
    H -- No --> I[401 Unauthorized]
    H -- Yes --> J[Check tenant, resource, and action]
    J --> L{Permitted?}
    L -- No --> M[403 or 404 per policy]
    L -- Yes --> N[Business validation and execution]
    K --> N
```

The diagram is a generalized model. Public endpoints not needing a user principal must still restrict data and actions by client permissions. Endpoints with private data require user context and object authorization before returning data.

### 3.3. Example: key identifies app, access token identifies user

```http
GET /api/orders/ord-9002
X-API-Key: <application-key>
Authorization: Bearer <user-access-token>
```

In this example:

- `X-API-Key` identifies the integrating application and can bind to quotas or an operation allowlist.
- `Authorization: Bearer ...` authenticates the user under the established token mechanism.
- The server derives the tenant from verified claims or a delegated context.
- Order Service checks whether the user has `order:read` permission and whether the order belongs to the allowed tenant/scope.

Do not take `userId` or `tenantId` from queries/bodies as the primary identity source. If the request contains these fields, the server must reconcile them against the verified principal or ignore them per contract.

## 4. Authorization per key and per user

### 4.1. Restricting key permissions

Each key should be granted only the permissions needed for its integration:

| Attribute | Policy example |
|---|---|
| Application/client | `partner-reporting-prod` |
| Environment | Production separate from staging/development |
| API/operation | Only `catalog:read` and `inventory:read` |
| Resource scope | Only specific authorized projects or tenants |
| Network restriction | Only fixed egress IPs of partner backend if appropriate |
| Quota | Requests per minute, day, or month per contract |
| Expiration | Expiration date or time requiring review |
| Owner | Responsible team and operational contact info |

Do not grant `admin:*` or system-wide read/write permissions to a key just because an integration needs one operation. If an integration needs additional permissions, grant them with justification, expiration, and proper approval.

### 4.2. User authorization remains independent

A key with the `orders:read` scope only indicates the application is permitted to use the order-reading operation within the key's scope. For requests on behalf of a user, the server must also check whether the user has permission to read the requested order.

Policy example:

```text
allow request when:
    clientKey.isActive
    AND clientKey.allows("orders:read")
    AND user.isAuthenticated
    AND user.hasPermission("order:read")
    AND order.tenantId == user.tenantId
    AND orderPolicy.canRead(user, order)
```

This is a logical representation, not specific policy-engine syntax. A support role might be allowed to read orders outside a tenant within an authorized scope; that exception must be expressed explicitly via policy and audited, never inferred solely from an API key.

### 4.3. Service-to-service is not the same as user-to-service

If a backend calls an API to run a system-initiated background task, workload identity or OAuth 2.0 Client Credentials with dedicated scopes can be used. An application's API key should not be used to impersonate a user.

If a service is making a request on behalf of a user, delegation/token exchange or a clearly signed and verified context is needed. The receiving service needs to know which workload called and which user initiated it, then apply corresponding policies. Never turn a shared key into proof of user consent or user authorization.

## 5. Storing, transmitting, and protecting API keys

### 5.1. Secure key distribution

Display the full key only at creation time if the product flow allows; afterward provide ways to rotate or create a new key rather than allowing indefinite viewing of the secret. Deliver keys over secure channels and restrict who can access them. Never send keys in unprotected emails/tickets, public chats, or source control.

For secrets used on the backend, store them in a secret manager or equivalent secret-management mechanism. Restrict secret read access by workload and environment. Never put keys into committed config files, Docker images, build artifacts, or startup logs.

### 5.2. Server-side key storage

If the server only needs to verify keys, store a derived value instead of plaintext. API keys should be generated randomly by the system with high entropy; in that case, store the SHA-256 of the secret or HMAC-SHA-256 with a pepper kept in a secret manager. A public prefix helps locate the record before comparing derived values. If credentials are chosen by users and have low entropy, handle them like passwords using a salted password KDF with appropriate cost; better yet, do not allow users to set their own API keys. Choose storage based on lookup requirements, performance, and rotation procedures.

A key design can look like:

```text
ak_live_<public-prefix>_<high-entropy-secret>
```

The prefix helps identify the environment or look up the record, while the secret portion must be sufficiently random and unpredictable. The prefix is not a secret. Do not use sequential IDs or plain UUIDs as API keys if they lack the necessary secret entropy.

Server-side records can store prefix, hash/HMAC, owner, scopes, status, `createdAt`, `expiresAt`, `lastUsedAt`, and audit metadata. Never store the raw secret just to display it again later.

### 5.3. Passing keys in requests properly

Prefer transmitting keys via headers per contract, for example:

```http
X-API-Key: <api-key>
```

Avoid placing keys in query strings:

```http
GET /api/catalog?api_key=<api-key>
```

URLs can appear in browser history, reverse proxy logs, analytics, monitoring, cache keys, and error reporting systems. Headers can also be logged if misconfigured, so redaction is needed at gateways, application logs, and tracing. Never log raw request headers containing secrets.

### 5.4. Do not embed secrets in public clients

Browser apps and mobile apps distributed to users are public clients. Users can inspect bundles, decompile apps, observe network requests, or read runtime memory. Therefore:

- Never put API keys with secret or elevated privileges in frontend JavaScript, mobile binaries, or publicly distributed desktop clients.
- Never treat obfuscation, minification, or local encryption as a way to keep secrets.
- For browsers/mobile, use proper user authentication and call a backend-for-frontend or API gateway controlled by the organization if provider credentials must be held.
- If a public API needs a key to identify the application, treat that key as a public/restricted credential: narrow scopes, quotas, origin/referrer restrictions if available, and no permissions for private data.

Origin/referrer restrictions help mitigate some abuse cases but are not strong authentication. The `Origin` header may be absent on non-browser clients and can be spoofed outside browsers.

## 6. Rotating and revoking keys

Keys with clear lifecycles reduce how long a leaked credential can be abused. A typical procedure includes:

1. Create a new key with defined owner, scopes, environment, and expiration.
2. Provision the new key via a secret manager or protected distribution channel.
3. Allow a time-bounded overlap period if needed for consumers to transition.
4. Track `lastUsedAt`, client identity, and the ratio of requests using old vs. new keys.
5. Confirm consumers have switched, then revoke the old key.
6. Verify requests are rejected after revocation and handle un-updated consumers.

Do not let overlap extend indefinitely. If the old key is suspected of exposure, prioritize immediate revocation/rotation under the incident procedure instead of waiting for a scheduled cycle. Related clients or operations may need restriction during investigation.

### 6.1. Revocation must take effect on every instance

If applications cache key status, define a maximum cache duration and invalidation mechanism. A revoked key must not keep working indefinitely on an out-of-sync instance. Short cache TTLs, event invalidation, or credential-store status checks can be used depending on risk level.

### 6.2. Investigating when a key is leaked

When key leakage is suspected:

- Identify the key, owner, scopes, environment, and possible time of exposure.
- Revoke or rotate the key; review other keys sharing the same secret or permissions.
- Search requests by prefix/client ID, IP, endpoint, tenant, and time range.
- Check read/exported data, modified records, created jobs, and consumed costs/quotas.
- Narrow permissions, disable the integration, or restrict egress if needed.
- Confirm legitimate consumers use the new key and update distribution processes to prevent recurrence.

Investigative logs need sufficient metadata without recording the secret. If plaintext keys ever appeared in logs or repositories, treat them as exposed credentials and handle them via revocation procedures.

## 7. Alternatives and when to use them

API keys fit some simple client-identification cases, quota-governed public APIs, or narrowly scoped backend integrations. For complex identity and delegation requirements, choose a more suitable mechanism:

| Need | Usually suitable mechanism | Reason |
|---|---|---|
| Identify project calling a public API | Restricted API key | Easy to issue keys per project, quota, and usage |
| User logs in and accesses private data | OAuth 2.0/OIDC or appropriate session | Provides user identity, tokens/sessions, and user auth flows |
| Backend calling backend on its own behalf | Workload identity or OAuth 2.0 Client Credentials | Service identity and scopes can be managed separately |
| Service calling on behalf of a user | Token exchange/delegation or verified context | Preserves user context and restricts audience/scope for target service |
| Signing requests to prevent tampering/replay in specialized integrations | HMAC or digital signature with timestamp/nonce | Can verify integrity and freshness if canonicalization/replay are designed properly |

HMAC does not replace user authorization. A valid signature only indicates the request was created by the party holding the key and has not been altered under the signing scheme; the server must still check permissions on resources and actions. Nor does OAuth solve BOLA automatically if the API skips object-level authorization checks.

## 8. Implementation example: API key for app and user token for orders

Suppose a system has a store application and an Order Service API. The application sends both the API key identifying the client and the user's access token:

```http
GET /api/orders/ord-9002
X-API-Key: <application-key>
Authorization: Bearer <user-access-token>
```

Server-side pseudocode:

```text
function getOrder(request, orderId):
    client = authenticateApiKey(request.header("X-API-Key"))
    require(client.isActive)
    require(client.allows("orders:read"))
    enforceClientQuota(client)

    user = authenticateBearerToken(request.header("Authorization"))
    require(user.isAuthenticated)
    require(user.hasPermission("order:read"))

    order = orderRepository.findVisibleToTenant(orderId, user.tenantId)
    require(order exists)
    require(orderPolicy.canRead(user, order))

    audit(client.id, user.id, "order:read", order.id)
    return responseMapper.toAllowedFields(order, user)
```

The example shows separate responsibilities: the key identifies the client and bounds operations/quotas; the token authenticates the user; the policy checks the resource; the mapper filters the response. In practice, token format, audience, issuer, expiry, key revocation, policy errors, and transactions must be handled per the framework in use. Never log raw keys or bearer tokens in audit records.

### 8.1. Example of an endpoint using only an API key

An endpoint fetching public catalog data might not need a user token:

```http
GET /api/public/catalog/items?page=1
X-API-Key: <restricted-catalog-key>
```

The server verifies the key belongs to an active client, has only the `catalog:read` scope, enforces quotas, and returns public data. If the endpoint begins returning account-specific pricing, purchase history, or tenant-sensitive inventory data, user/service identity and corresponding policies must be added. Do not expand public key permissions to serve private data.

## 9. Security testing for API keys and user authorization

Testing must verify both client identity and user identity. A valid key must never turn an unauthorized user into an authorized user.

| Test category | Scenario | Expected result |
|---|---|---|
| Key validation | Wrong, expired, revoked, or wrong-environment key | Request rejected per contract; no side effects executed |
| Key scope | Key with only `catalog:read` calls refund or admin endpoint | Rejected |
| User authentication | Valid key but missing user token on private endpoint | `401` or appropriate authentication error |
| Object authorization | Valid key and user B swaps ID to read user A's order | Does not return A's data |
| Tenant isolation | Client sends different `tenantId` in arbitrary body/header | Server uses verified tenant context; no cross-tenant access |
| Function authorization | User with read permission calls delete/refund action | Rejected |
| Key reuse | Same key used from unexpected client or environment | Detected/restricted per policy; do not rely on IP as sole proof |
| Secret exposure | Key appears in URL, logs, traces, or error reports | Redacted; detection and revocation processes work |
| Rotation | Consumer switches from old key to new key during overlap | Both keys work properly within window; old key revoked on time |
| Revocation | Key revoked while requests hit caching instance | Revocation takes effect within designed time limit |
| Rate limit | Valid key sends requests exceeding quota | Throttled without altering data permission decisions |
| Public client | Key extracted from frontend/mobile | Key holds no secret privileges or sensitive data; backend keeps real secrets |

For endpoints with side effects, inspect the database, events, queues, and downstream systems after rejected requests. A `403` response where a transaction was still created or data was still modified is a security bug.

## 10. Logging, monitoring, and auditing

Logs should record metadata helping identify integration and user context:

- Key ID or non-secret prefix, client/application ID, and environment.
- Authenticated user ID/subject if the request has a user principal.
- Tenant context, endpoint, action, and resource ID at the necessary level.
- Key verification result, authorization result, and safe reason codes.
- Request rate, quota, response status, latency, and correlation ID.
- Timestamps of key creation, rotation, revocation, and scope changes.

Never log raw API keys, bearer tokens, secrets, full sensitive headers, or payloads containing unnecessary personal data. Configure redaction consistently across gateways, applications, tracing, error reporting, and centralized logging.

Signals to monitor:

- Key used from IP, country, ASN, or environment differing from known baseline (investigative signal only, not sole proof).
- Sudden spikes in requests, quota, or cost for a client.
- Key calling out-of-scope endpoints or unusual resource groups.
- Many different users/tenants accessed via one key while lacking user tokens or audit context.
- Rate of invalid keys, revoked keys still retried, or keys appearing in URLs/logs.
- A long-inactive key suddenly generating heavy traffic.
- A production key used from a development application or environment.

Audit logs must allow tracing which key was used with which user and affected which resource. Logging only the API key without logging the user principal tells the system which application sent the request, but not which user accessed the data.

## 11. Checklist for secure API key management

- [ ] Each key has a specific owner, purpose, environment, and scopes.
- [ ] Separate keys per integration and environment; never share one all-powerful key.
- [ ] Keys are not treated as proof a user is logged in or owns a resource.
- [ ] Private-data endpoints authenticate the appropriate user or workload and check endpoint/object/tenant permissions.
- [ ] Public clients do not hold high-privilege secrets; public keys are restricted like extractable credentials.
- [ ] Secrets are distributed over protected channels and stored in a secret manager or suitable credential store.
- [ ] Server stores no plaintext when only verification is needed; clear lookup, hash/HMAC, and rotation procedures exist.
- [ ] Keys are passed via headers; URLs, logs, traces, and error reports are redacted.
- [ ] Quotas, rate limits, expiry, last-used tracking, and cross-instance revocation exist.
- [ ] Rotation procedure exists with finite overlap and verification that consumers switched over.
- [ ] Tests exist for key scope, user authentication, BOLA, tenant isolation, revocation, and secret exposure.
- [ ] Audits link client identity with user identity and resource/action, without logging raw secrets.

## Conclusion

An API key is a useful credential for identifying an application or integration, limiting operations, and managing quotas. It does not confirm who the end user is and does not prove a user is allowed to access a specific order, account, or tenant. Separate application identity, user identity, and workload identity; grant least-privilege scopes to keys; authenticate and authorize users in the service owning the data; and manage the secret lifecycle, test cross-access, and monitor key usage.
