# API Keys for Client Identification and Quotas

An API key is a credential commonly used to identify the application or system calling an API. It helps providers know which client a request originates from, enforce quotas, collect usage metrics, and manage access policies per integration. However, an API key does not independently prove who the end user is, nor does it replace the API's full authorization mechanism.

A secure design must answer four questions: which client the key represents, what the client is allowed to do, how much quota the client has remaining, and how to revoke the key when it is no longer trusted. Simply generating a secret string and checking it at the gateway exposes the system to credential leaks, key sharing across applications, quota bypass, or granting broader permissions than needed.

## 1. What Problem Does an API Key Solve?

An API key is a value issued by a provider to an application, service, or integration. The client sends the key in a request so the API can recognize the registered credential and look up its corresponding metadata.

Example:

```http
GET /v1/catalog/items HTTP/1.1
Host: api.example.com
X-API-Key: ak_live_k8f3m2q1.VERY_LONG_RANDOM_SECRET
Accept: application/json
```

From a verified key, the system can identify the client, project, environment, tenant bound to the integration, granted scopes, and quota policy. A key can also support usage metering or contractual billing.

API keys are typically suited for the following scenarios:

- Identifying an application calling a public API or partner API.
- Tracking usage per client or project.
- Enforcing quotas, rate limits, and access policies per integration.
- Managing separate credential lifecycles for each API-calling system.
- Granting narrow-scoped access to a workload when the authentication model is appropriate.

An API key should not be treated as an end-user identity. One application may serve thousands of users while using only a single backend key. In that case, the API key identifies the application, whereas each user's identity and permissions must be verified via a separate mechanism such as an OAuth 2.0/OIDC access token or a protected session.

## 2. Distinguishing Client Identification, Authentication, and Authorization

These concepts are related but answer different questions:

| Concept | Question | Example |
|---|---|---|
| Client identification | Which integration or application did the request come from? | `client_id=partner-reporting` |
| Client authentication | Did the client prove ownership of a registered credential? | The secret key matches an active key record |
| User authentication | Who is the end user? | Access token with `sub=user-123` |
| Authorization | Which actions on which resources is the principal allowed to perform? | The client has scope `reports:read` and the user can view reports belonging to their tenant |
| Quota / rate limit | How much usage does the client or tenant have left? | 100,000 requests per month and at most 20 requests per second |

An API key can serve as a client authentication method based on proving possession of a secret. Yet when a key is used solely to tag requests or meter usage, it should not be interpreted as sufficient proof that the caller is permitted to access all data exposed by the API.

For example, a partner with a valid key should still only read endpoints covered by granted scopes. If a request accesses a user's order, the API must also check permissions on that specific order and the associated tenant. Data ownership must never be inferred merely from a valid key.

## 3. Designing Per-Client Keys

### 3.1. Do Not Share One Key Across Multiple Integrations

Each client or workload must have its own credential. If multiple applications share a single key, the system cannot easily determine the request origin, enforce fair quotas, or revoke one integration without breaking others if the secret leaks.

Keys should be separated by:

- Specific client or partner.
- Project or tenant according to the service delivery model.
- Environment such as development, staging, and production.
- Usage purpose or API groups with different risk levels.

For example, `partner-a-reporting-prod` and `partner-a-billing-prod` should have separate keys if they have different owners, permissions, or limits. Staging keys must never be accepted in production, and vice versa.

### 3.2. Separating the Public Identifier from the Secret

A key format can contain both a public identifier part and a secret part:

```text
ak_live_<key-id>.<secret>
```

- `ak_live_` indicates the key type and environment.
- `<key-id>` is a random code or non-secret identifier for looking up the record in the data store.
- `<secret>` is the secret portion proving the client holds the credential.

The public identifier enables fast lookup without scanning the entire key store. It must never be used alone for authentication. If only the key ID is provided without the corresponding secret, the request must be rejected.

The secret must be generated using a cryptographically secure pseudorandom number generator (CSPRNG) with sufficient entropy. For system-issued credentials, use at least 128 bits of entropy; 256 bits is a sound choice when storage and transmission overhead are negligible. Do not construct keys from application names, emails, timestamps, sequential numbers, or predictable strings.

The example below illustrates structure only and is not a real credential:

```text
ak_live_k8f3m2q1.7jQm...random-secret...xP9w
```

### 3.3. Storing Metadata and Digest Instead of the Plaintext Secret

The data store can keep fields such as:

| Field | Purpose |
|---|---|
| `key_id` | Look up the key record; not a secret |
| `client_id` | Client or integration owning the key |
| `tenant_id` / `project_id` | Data or project scope associated with the client |
| `secret_digest` | Digest of the secret used to verify the presented key |
| `scopes` | Set of granted actions or APIs |
| `environment` | Environment in which the key is allowed to be used |
| `status` | Active, revoked, expired, or suspended |
| `created_at`, `expires_at`, `revoked_at` | Track key lifecycle |
| `last_used_at` | Support operations and detect unused keys |
| `quota_policy_id` | Applied quota policy |
| `owner` / `description` | Owner and integration purpose |

The secret should be displayed only once when the key is created. Afterward, the management UI should only show the key ID, prefix, or a few leading/trailing characters so operators can identify it. If a user loses the secret, the proper procedure is to create a new key and rotate it; the secret cannot be recovered from the digest.

Because keys are randomly generated with high entropy, a SHA-256 digest can be stored for lookup and comparison. Another option is HMAC-SHA-256 with a pepper stored separately in a secret manager or KMS. The pepper must be managed and rotated on a schedule. If users are allowed to choose low-entropy keys themselves, they must be treated like passwords using an appropriate slow key derivation function; do not apply simplified storage designed for high-entropy random secrets.

## 4. Transmitting API Keys Safely

### 4.1. Use HTTPS and Headers

Send API keys only over HTTPS connections with verified server certificates. TLS protects credentials in transit and helps clients confirm they are connecting to the intended server.

Prefer sending keys in a header, for example:

```http
X-API-Key: <api-key>
```

Or use a dedicated scheme in `Authorization` if explicitly specified by the API contract:

```http
Authorization: ApiKey <api-key>
```

Do not place keys in query strings:

```http
GET /v1/reports?api_key=<api-key>
```

URLs can appear in access logs, browser history, proxies, analytics systems, caches, or `Referer` headers. Using HTTPS does not eliminate the risk of URLs being recorded at endpoint systems.

Do not send keys in the body of requests unrelated to issuing or rotating credentials. Likewise, do not store keys in browser cookies or local storage as though they were durable secrets.

### 4.2. Keep Secrets Out of Logs and Telemetry

API gateways, reverse proxies, APMs, tracing, error reports, and application logs may record headers by default. Configure masking or stripping for `X-API-Key` and `Authorization` before data leaves the request processing pipeline.

Do not log secrets in:

- Access logs, application logs, distributed traces, or metric labels.
- Exception messages, debug dumps, or full request/response logs.
- URLs, screenshots, support tickets, or documentation guides.
- Analytics events, session replay tools, or third-party monitoring systems.

When investigation is needed, log `key_id`, `client_id`, endpoint, timestamp, and authentication outcome. These identifiers are sufficient for tracing without exposing credentials.

## 5. Verifying API Keys in the Request Pipeline

Verification should occur in a shared layer such as an API gateway, authentication filter, or middleware so every endpoint requiring a key enforces it consistently.

A basic flow:

1. Read the key from the designated header; reject if missing or if multiple invalid values are present.
2. Parse the prefix, key ID, and secret according to the expected format.
3. Look up the record by key ID.
4. Verify status, environment, expiration, and allowed usage scope.
5. Compute the digest of the received secret and compare it against the stored digest using a constant-time comparison.
6. Build a client principal from server-side metadata.
7. Pass the principal to authorization and quota enforcement.

Illustrative Java example showing secret verification using HMAC:

```java
public ClientPrincipal authenticate(String presentedKey) {
    ParsedApiKey parsed = apiKeyParser.parse(presentedKey);
    if (parsed == null) {
        throw new InvalidApiKeyException();
    }

    ApiKeyRecord record = apiKeyRepository.findByKeyId(parsed.keyId())
            .orElseThrow(InvalidApiKeyException::new);

    if (!record.isActive()
            || record.isExpired(clock.instant())
            || !record.environment().equals(currentEnvironment)) {
        throw new InvalidApiKeyException();
    }

    byte[] candidate = hmacSha256(keyPepper, parsed.secret());
    if (!MessageDigest.isEqual(candidate, record.secretDigest())) {
        throw new InvalidApiKeyException();
    }

    return new ClientPrincipal(
            record.clientId(),
            record.tenantId(),
            record.scopes(),
            record.keyId());
}
```

This is a skeleton example; `keyPepper` must be retrieved from a secret manager, `hmacSha256` must use the exact same algorithm and encoding as during key creation, and the parser must bound input length. Never include the secret or the presented key value in exception messages.

After authenticating the client, authorization must still be performed separately:

```java
authorizationService.requireScope(client, "reports:read");
authorizationService.requireCanReadReport(client, report);
quotaService.consume(client.quotaSubject(), "reports.read", 1);
```

Here, `client` is the principal constructed from the server-side record. Never take `client_id`, `tenant_id`, scopes, or quotas from arbitrary headers asserted by the caller.

## 6. API Keys Do Not Replace Authorization and User Identity

A valid key only indicates that the request carries a credential belonging to a registered client. The API must still verify:

- Is the client allowed to call this endpoint and HTTP method?
- Which scopes or functional permissions have been granted?
- Which tenant, project, or dataset is the client allowed to access?
- Does the end user, if present, have permission on the specific object?
- Are the returned data fields appropriate for the principal's permissions?
- Is the action valid under the current business state?

For example, a reporting partner's key may be granted `reports:read` but must not call `payments:refund`. Even when a client holds `orders:read`, the API must still restrict queries by tenant and verify permissions on individual orders if policy requires.

Do not use a shared key to represent all end users and record actions as if the key identified who performed them. If business logic requires per-user authorization, require a user access token or equivalent delegation mechanism. An API key can be combined with an OAuth access token to identify both the application and the user with delegated permissions.

For internal workloads or integrations requiring strong authentication, consider mTLS or workload identity. An API key is a bearer secret: any party that obtains the key can attempt to use it within the granted scope. A key does not bind a request to a specific host, nor does it provide a signature over the request content.

## 7. Designing Per-Client Quotas and Rate Limits

### 7.1. Distinguishing Quotas from Rate Limits

Quotas and rate limits are often used together but control two different aspects:

| Mechanism | Goal | Example |
|---|---|---|
| Quota | Limit total usage over a billing cycle or budget | 100,000 requests per month |
| Rate limit | Limit request speed over a short time window | Up to 20 requests per second |
| Concurrency limit | Limit the number of tasks running simultaneously | Up to 5 report export jobs |
| Payload / resource limit | Limit the cost of a single request or amount of created resources | Up to 10 MB per upload |

A client may still have monthly quota remaining yet exceed the rate limit within a few seconds. Conversely, a low-rate client can exhaust its monthly quota if calling continuously.

### 7.2. Choosing the Right Quota Key

Limits can be applied along one or more dimensions:

- `key_id`: individual limit per credential.
- `client_id`: total usage of an integration, even when the client has multiple keys.
- `tenant_id` or `project_id`: aggregate limit for a customer or project.
- Endpoint or operation group: reflecting different costs between catalog reads and heavy data exports.
- End user: applied when requests carry an authenticated user identity.

If limits are enforced only per key, a client could create multiple keys to stack limits. If a contract sells quota per tenant or project, an aggregated counter at that level is required. You can enforce a client-level quota alongside a per-key rate limit to prevent abuse of a single credential.

Do not use IP addresses as the sole identifier for customer quotas. Multiple clients may share NAT or proxies, and a single client's IP can change. IP can serve as a supplementary anti-abuse signal, not a replacement for an authenticated client identifier.

### 7.3. Updating Counters Safely Under Concurrent Requests

In multi-instance API deployments, per-machine in-memory counters are insufficient to enforce a shared quota. Instances may accept more requests than intended or lose counters upon restart.

Use a shared counter store or a dedicated quota layer. Checking and consuming quota must be atomic so concurrent requests cannot simultaneously observe remaining quota and all be accepted. With Redis, an appropriate Lua script or atomic operation can be used; with relational databases, transactions and conditional updates can be applied.

Policies must clearly specify:

- Quota calculation windows and reset times.
- Which requests are counted: successful requests, all authenticated requests, or specific operation types.
- Weights of operations with different costs.
- Behavior for retried requests and idempotency keys.
- Fallback handling when the quota store is unreachable.
- How quotas are synchronized across regions or deployment clusters.

If quotas are part of a billing contract, reliable reconciliation and auditing are required. Do not rely solely on metrics that may be dropped or sampled to count billable transactions.

### 7.4. Responses When Limits Are Exceeded

When a client exceeds a rate limit or quota, APIs typically return `429 Too Many Requests`. Where possible, provide the retry time or delay so the client knows when to retry:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/quota-exceeded",
  "title": "Request limit exceeded",
  "status": 429,
  "detail": "The client has reached the current request limit."
}
```

Do not return internal information such as other key counts, other tenants' quotas, or counter store architecture. Clients should honor `Retry-After`, use exponential backoff with jitter, and avoid continuous retries before the permitted time.

## 8. Key Issuance, Rotation, and Revocation

An API key has its own lifecycle and must be managed as a real credential.

### 8.1. Issuance

When creating a key, the system should:

1. Verify the requester has permission to manage the client or project.
2. Record the purpose, owner, environment, scopes, and required quota.
3. Generate the key ID and secret using a CSPRNG.
4. Store the digest and metadata; never store the plaintext secret.
5. Display the secret once over a protected administrative channel.
6. Log an audit event for key creation without logging the secret.

Do not automatically grant administrative permissions or unlimited quotas to new keys. Apply least privilege and limits aligned with verified needs.

### 8.2. Rotation

When rotation is needed, issue the new key first, update the secret on the client, verify new requests succeed, and then revoke the old key. During the transition window, two keys may coexist briefly if the risk is acceptable. Each key must still be individually identifiable to observe the cutover.

Do not extend the acceptance window of old keys indefinitely. Set a concrete deadline, notify owners before expiration, and automatically disable expired keys if policy dictates.

### 8.3. Revocation

When a key is exposed, its owner is no longer valid, or an integration ends, it must be possible to revoke by `key_id` without affecting other clients. If the system caches key state, define the maximum time a cache can retain an active status and how caches are invalidated on revocation.

In a leak incident, prioritize immediate revocation and investigate requests that used the key during the suspected window. Do not merely delete the key from an admin UI; update the actual authentication source used by every API instance.

## 9. Risks of Placing Keys in Public Applications

Secrets embedded in browser JavaScript, mobile apps, extensions, or user-distributed source code can be extracted. Obfuscation, encryption inside a binary, or build environment variables do not turn a secret into a confidential credential if the client must decrypt and use it.

Therefore:

- Do not embed API keys with access to sensitive data or large quotas into frontends or publicly distributed apps.
- Route calls requiring secrets through an organization-controlled backend; the backend authenticates the user and enforces authorization before calling downstream services.
- If a provider requires a public key in the browser, grant only narrow permissions for public data, restrict by origin where appropriate, and set low quotas. Origin restrictions reduce abuse, not provide absolute secrecy guarantees.
- For mobile apps, do not treat package signatures or obfuscation as long-term secret protection. Use proper user authentication mechanisms and short-lived tokens.
- Monitor unusual usage to detect keys copied or shared unexpectedly.

A public API key can be useful for app identification and usage metering, but it must never serve as the sole boundary protecting private data.

## 10. Monitoring and Testing

### 10.1. Monitoring by Key ID and Client

Metrics and events should aid anomaly detection without exposing secrets:

- Request counts by `client_id`, `key_id`, endpoint, environment, and outcome.
- Rates of authentication failures, expired keys, or revoked keys.
- Quota consumption rate and frequency of `429` responses.
- Unusual changes in IP, geographic region, or user agent where those signals match the client type.
- Long-unused keys, keys nearing expiration, and keys lacking a clear owner.
- Key creation, rotation, scope changes, quota changes, and revocation events.

Do not record key values in metric labels or logs. Avoid creating high-cardinality metric labels; use dashboards or controlled security events to look up details per key ID.

### 10.2. Test Matrix

| Scenario | Outcome to Verify |
|---|---|
| Missing key | Request rejected per API contract |
| Malformed key or mismatched secret | Rejected without disclosing valid key IDs |
| Expired or revoked key | Rejected across all API instances |
| Staging key used in production | Rejected due to environment mismatch |
| Valid key missing required scope | Rejected at authorization step |
| Key with right scope accessing cross-tenant object | Cannot read or modify the object |
| Key sent in query string | Unsupported; logs and gateway do not store secret |
| Two keys belonging to the same client | Aggregate client/tenant quota is still enforced properly |
| Concurrent requests near threshold | Does not exceed limit beyond defined tolerance |
| Key revoked while cache is active | Acceptance window after revocation stays within policy limits |
| Secret appearing in exception or trace | No secrets in logs, traces, or telemetry |
| Compromised key rotated | New key works, old key disabled at the scheduled time |

Test both happy paths and concurrency, multi-instance setups, quota store outages, secret manager failures, and key revocation. A single unit test for digest comparison does not prove the entire gateway and backend APIs enforce the same policy.

## 11. Implementation Principles

When designing API keys, start from client identification needs and usage models. Issue separate keys per client, project, and environment; generate strong random secrets; store only digests; transmit over HTTPS headers; mask secrets from logs; and establish clear provisioning, rotation, expiration, and revocation workflows.

After authenticating a key, build a client principal from server-side metadata. Use that principal to check scopes, tenants, object-level permissions, and quotas. Set quotas at levels reflecting contracts while keeping rate limits to prevent bursts and abuse. If requests must represent end users, authenticate users with an appropriate mechanism and combine that identity with the client identity.

**API keys help the system know which client is calling and enforce corresponding usage policies. Security is only complete when keys are managed as secrets, permissions are checked at every endpoint and object, and quotas are enforced consistently across the entire system.**
