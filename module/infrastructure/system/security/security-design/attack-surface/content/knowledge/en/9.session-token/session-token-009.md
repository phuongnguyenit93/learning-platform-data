# Token Introspection: Checking Token Status and Effective Permissions

**Token introspection** is a mechanism allowing a resource-protecting system to ask an authorization provider whether a token is still valid and permitted in the current context. In OAuth 2.0, this mechanism is specified in RFC 7662. A resource server sends a token to the authorization server's introspection endpoint; the endpoint returns status information, where the `active` field indicates whether the token is considered active under the authorization server's policy.

Introspection is commonly used with opaque access tokens because resource servers cannot inspect token contents themselves. It can also be used with other token types if supported by the authorization server. For JWT access tokens, resource servers may validate signatures and claims locally, or combine local verification with introspection depending on revocation, latency, and architectural requirements. Not every JWT requires introspection.

In attack surface management, the introspection endpoint is a privileged interface between resource servers and the authorization server. It receives high-value credentials, reveals token states, and can become a bottleneck or abuse target if unrestricted. The inventory must document who is permitted to call the endpoint, which tokens are checked, what data is returned, how results are cached, how unavailability is handled, and how logs are protected.

## 1. What Problem Does Token Introspection Solve?

Access tokens are typically issued to clients to access an API or resource. Resource servers need to know whether a token is valid, unexpired, from the right issuer, for the right audience, and holds sufficient permissions for the operation. With opaque tokens, the token value typically carries no claims decodable at the resource server. Thus, the resource server must query the authorization server or a trusted service to learn the token's status.

Introspection lets the authorization server enforce centralized decisions. It can evaluate tokens based on lifetime, revocation status, client, grant, session, policies, or other internal conditions. The resource server receives the result to decide whether to continue processing the request.

Introspection helps:

- Check whether a token remains active according to status published by the authorization server.
- Support centralized revocation without always waiting for tokens to expire naturally.
- Retrieve necessary attributes such as subject, client, scope, audience, and lifetimes.
- Eliminate the need for resource servers to understand internal formats or mechanics of opaque tokens.
- Apply consistent decisions across multiple APIs sharing an authorization server.
- Provide an observation point to detect anomalous tokens, unknown clients, or abnormal introspection patterns.

Introspection does not replace the full authorization step. `active: true` only indicates that the authorization server considers the token active; the resource server must still verify that the token is intended for this API, carries suitable scopes or permissions, matches the tenant, and meets business policies.

## 2. Components in the Introspection Flow

A basic flow involves three roles:

- **Client:** application or workload obtaining an access token and sending requests to an API.
- **Authorization server:** issues tokens and exposes the introspection endpoint.
- **Resource server:** API or service protecting resources, verifying tokens before processing requests.

The resource server typically authenticates itself to the introspection endpoint using registered client credentials, such as HTTP Basic authentication or another method supported by the authorization server. The token under inspection is sent in the request formatted as required by the endpoint. The transport channel must be protected with TLS.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource server
    participant A as Authorization server
    C->>R: API request + access token
    R->>A: POST introspection (token)
    Note over R,A: TLS and resource server authentication
    A->>A: Check token status and policy
    A-->>R: active + permitted claims
    R->>R: Verify audience, scope, and business permissions
    alt Token valid and authorized
        R-->>C: Process API request
    else Token invalid or unauthorized
        R-->>C: 401 or 403 per semantics
    end
```

In practice, an API gateway or service mesh may perform introspection on behalf of individual backends. When doing so, document where tokens are checked, how results are securely passed to backends, and how clients are prevented from spoofing identity or scope headers. If backends can still be reached directly, ensure they do not trust client-set headers to bypass verification.

## 3. RFC 7662 and Request/Response Structure

RFC 7662 defines an HTTP endpoint accepting introspection requests. Requests typically use `POST` with form-encoded data, including the `token` parameter and optional `token_type_hint`. Resource servers must authenticate per authorization server policy. Endpoints may support additional client authentication methods depending on configuration.

Illustrative `curl` request example:

```bash
curl --request POST \
  --user 'resource-server-client:CLIENT_SECRET_FROM_VAULT' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'token=ACCESS_TOKEN_FROM_SECURE_SOURCE' \
  --data-urlencode 'token_type_hint=access_token' \
  https://auth.example.com/oauth2/introspect
```

This is a structural example. Never record real secrets or tokens in shell history, documentation, tickets, or logs. In real environments, retrieve credentials from a secret manager or secure runtime credential mechanism; verify TLS certificates and use the authorization server's official endpoint.

### 3.1. The `active` Field

The introspection response contains a Boolean `active` field. This is mandatory under RFC 7662. If `active` is `true`, the authorization server indicates the token is active per its policy. If `false`, the resource server must not accept the token as an active credential.

`active: false` may be returned when the token does not exist, has expired, was revoked, was not issued by that server, or is not recognized in the inspection context. Resource servers should not rely on the response to distinguish sensitive reasons if the authorization server does not disclose them.

`active: true` does not automatically authorize every API. The resource server must still check audience, scope, client, subject, tenant, token type, and resource-specific conditions.

### 3.2. Attributes That May Appear

RFC 7662 permits the response to contain additional token metadata. Depending on the authorization server and disclosure policy, common fields include:

| Field | Common Meaning | How Resource Server Should Use It |
|---|---|---|
| `scope` | Scopes granted to the token | Compare against scopes required for the endpoint and operation |
| `client_id` | Client issued the token | Verify whether the client is permitted to use this API or flow |
| `username` | Associated username, if present | Use only when needed; do not treat as sole stable identifier |
| `token_type` | Token type | Verify alignment with credential types accepted by the API |
| `exp` | Expiration time as Unix timestamp | Reject token use after expiration timestamp |
| `iat` | Time token was issued | Aids token age checks and investigation |
| `nbf` | Time token becomes valid | Do not accept token before this timestamp |
| `sub` | Subject of the token | Correlate with identity or principal per policy |
| `aud` | Intended audience | Confirm token was issued for the current resource server |
| `iss` | Token issuer | Confirm trusted issuance source |
| `jti` | Token identifier, if issued | Aids tracing or revocation correlation per policy |
| `cnf` | Credential binding info in certain profiles | Verify sender-constrained tokens when applicable |

Not every response includes all fields. The inventory must document the actual schema provided by the authorization server and use only needed attributes. If a critical field is absent, the resource server needs an explicit policy: reject, consult another trusted source, or apply an approved rule. Never infer missing values automatically.

### 3.3. Example Response

```json
{
  "active": true,
  "scope": "orders.read orders.write",
  "client_id": "orders-web-client",
  "token_type": "Bearer",
  "exp": 1795860000,
  "iat": 1795856400,
  "sub": "user-4821",
  "aud": ["orders-api"],
  "iss": "https://auth.example.com/"
}
```

The values above are illustrative only. The resource server must check that `aud` includes the current API, `scope` suffices for the method, timestamps remain valid, and `iss` is in the trusted issuer list. If the API requires tokens bound to a specific client or tenant, also verify `client_id`, subject, and corresponding attributes.

## 4. Distinguishing Introspection, JWT Validation, and Token Revocation

These mechanisms are related yet do not fully substitute for one another:

| Mechanism | Purpose | Characteristics |
|---|---|---|
| Token introspection | Query authorization server about token status and attributes | Requires network request to trusted endpoint; supports opaque tokens and centralized state |
| JWT validation | Resource server locally verifies JWT signature and claims | Can execute locally, yet revocation state may be hard to update instantaneously without extra mechanisms |
| Token revocation | Request authorization server to revoke a token or grant per supported mechanism | Updates state on issuance side; resource servers must learn or check the updated state |
| Session termination | End a login session or application session | May affect multiple tokens/sessions depending on architecture and policy |

For JWTs, verifying the signature is necessary but insufficient. Resource servers must still check issuer, audience, lifetimes, allowed algorithms, token type, and permissions. If fast revocation detection is needed, combine revocation lists, introspection, update events, or short token lifetimes.

For opaque tokens, introspection is the common way for resource servers to check token status. However, resource servers must design caching and behavior when the authorization server is unavailable. Calling introspection on every request can increase latency and load; caching too long delays reflecting revocations.

## 5. Authenticating Resource Servers to the Introspection Endpoint

The introspection endpoint reveals information about tokens and must not be exposed to arbitrary Internet clients for querying. The authorization server must authenticate resource servers and restrict query permissions by registration, scope, or policy.

Measures to consider:

- Issue separate credentials per resource server or workload; avoid sharing secrets across multiple APIs.
- Prefer strong platform-supported client authentication, such as private-key JWT or mutual TLS where appropriate.
- Store secrets and private keys in secret management systems; never hardcode or log them.
- Restrict which resource servers can call introspection and which token types they may inspect.
- Use TLS and verify the authorization server's hostname and certificate.
- Rotate and revoke credentials; establish procedures for exposed credentials.
- Restrict networks or use private connectivity where supported, while still requiring application-layer authentication.
- Enforce per-client rate limits and monitoring to prevent abuse or token-status probing.
- Avoid returning detailed error info to unauthenticated callers.

Never send user tokens to an introspection endpoint based solely on a URL from a request or unverified configuration. Resource servers must use the trusted endpoint tied to the configured issuer.

## 6. Validating Introspection Results Before Granting Access

After receiving a response, the resource server must apply a consistent validation sequence. Never check `active` alone and permit all operations.

### 6.1. Status and Time Checks

- Is the response properly formatted and from the trusted endpoint?
- Is `active` a Boolean equal to `true`?
- Is the token within its `exp` lifetime?
- If `nbf` is present, has the current time reached the validity window?
- Is there a policy limiting token age or acceptable clock skew?

### 6.2. Issuer, Audience, and Token Type Checks

`iss` must match a trusted issuer; `aud` must include the handling resource server or API. Do not accept a token merely because it works on a different API. Verify `token_type` or token profile matches, avoiding using ID tokens as access tokens. ID tokens are designed for clients to confirm login details; they are not automatically credentials for calling APIs.

### 6.3. Scope, Client, and Subject Checks

Scopes must meet the minimum permissions for the endpoint and HTTP method. A token with `orders.read` must not be accepted for write operations. If the API enforces object-level or tenant-level permissions, verify the subject is allowed to access that specific resource; broad scopes do not replace per-record authorization checks.

`client_id` can be used to restrict which client types may call the API. `sub` must be interpreted according to issuer and grant type; do not assume every subject is a human user. With client credentials, `sub` may represent the client or another principal depending on the authorization server.

### 6.4. Sender-Constraint Checks When Applicable

Bearer tokens can be used by any party holding the token. For tokens bound to a client or key, the resource server must verify the corresponding proof, such as mTLS certificate binding or DPoP proof per the deployed profile. Do not treat the mere presence of `cnf` in the response as sufficient without verifying proof from the request and profile rules.

## 7. Introspection Caching: Balancing Latency and Revocation

Calling the authorization server on every request yields the freshest status at query time, yet increases latency, load, and network dependency. Caching responses reduces cost, but creates a window where resource servers continue accepting a token after it is revoked.

When designing caches, define:

- **Maximum TTL:** cache duration must not exceed the remaining token lifetime or security policy limits.
- **Token sensitivity:** high-privilege tokens or sensitive actions may require shorter TTLs or more frequent introspection.
- **Inactive results:** may be cached briefly to curb repeated lookups, though consider newly issued tokens or status transitions.
- **Invalidation:** provide cache eviction upon receiving revocation or status-change events if supported by the platform.
- **Cache keys:** do not store raw tokens as observable keys; use secure digests and restrict storage access.
- **Cache scope:** do not share results across different issuers, audiences, tenants, or resource servers if policies differ.
- **Data protection:** caches need restricted access permissions, retention limits, and must not log tokens or sensitive claims.

TTL must be calculated against the expiration timestamp. For instance, if a token has only 20 seconds remaining, the cache cannot retain an active result for 60 seconds. Account for bounded clock skew and never let cached entries outlive `exp`.

### 7.1. Risk-Based Caching

An API reading low-sensitivity content may accept short caching under general policy. Administrative, permission-changing, payment, or bulk data-export APIs typically require near-real-time status checks. Decisions must weigh the impact of a revoked token remaining accepted during the cache window.

### 7.2. Revocation and Consistency

If the authorization server supports revocation events or notification channels, resource servers can use them to invalidate caches early. However, verify authenticity, ordering, event loss possibilities, and reconciliation mechanisms. If an event is lost, caches may hold stale state until TTL expires.

Never claim immediate revocation if caches remain or resource servers have not received updates. Document realistic revocation time bounds in the architecture and SLA.

## 8. Handling Errors When the Introspection Endpoint Is Unavailable

The authorization server may become unreachable due to network, DNS, TLS, timeouts, rate limits, service outages, or expired resource server credentials. How the resource server handles errors directly impacts security and availability.

| Scenario | Behavior to Consider |
|---|---|
| Inactive token | Reject request per authentication policy; do not treat as transient error |
| Malformed introspection response | Do not accept token based on unverifiable data; log operational error |
| Timeout or connection failure | Apply fail-closed policy or pre-approved fallback mechanism |
| HTTP `429` | Respect limits, back off, and avoid aggressive retries |
| HTTP `5xx` | Bounded retries if safe; monitor availability and circuit breakers |
| Invalid resource server credential | Alert operations; do not try arbitrary credentials or fall back to skipping auth |
| Valid cached active entry | Use only if policy permits, cache TTL is unexpired, and token is unexpired |

With fail-closed, the resource server rejects or pauses processing when unable to verify tokens. This protects privileges yet can disrupt service during authorization server or state-store outages. Fail-open maintains availability at the risk of accepting revoked or invalid tokens. Do not apply fail-open broadly across all APIs; any exception must be bounded by endpoint, duration, token type, and designated approver.

Retries must be bounded with exponential backoff and jitter. Never retry indefinitely or amplify load on a struggling authorization server. Circuit breakers can prevent repeated calls to a failing endpoint; while open, handling of new requests must adhere to defined policy.

## 9. Data Protection, Logging, and Privacy

Tokens are credentials capable of granting resource access. Never write raw tokens into logs, traces, metric labels, tickets, URLs, or error messages. Introspection responses can contain subject, username, scope, audience, and identity attributes; collect only necessary fields and protect them like other security data.

Operational logs may record:

- Resource server/client ID performing the query.
- Configured issuer or tenant.
- Active/inactive outcome and error category at necessary detail.
- Request ID, latency, HTTP status, and timestamp.
- Token type or normalized scopes if needed for investigation.
- Audience/authorization check results without storing full tokens or payloads.

If correlating checks for the same token is necessary, use an appropriately designed fingerprint or digest rather than raw tokens. Assess the risk of inferring tokens from digests, log read permissions, retention limits, and cross-system correlation risks.

Authorization servers must also scope responses per authenticated resource server. Do not return all claims or profile details when an API only needs status, scopes, and audience. Data minimization reduces blast radius if logs or a resource server are compromised.

## 10. Introspection Endpoint as a Protected Asset

The introspection endpoint can be abused to probe token statuses, generate load, or harvest claim details. Therefore, the endpoint must be governed as a sensitive API.

Controls to have:

- Accept requests only from registered and authenticated resource servers.
- Validate submitted token formatting and bound request sizes.
- Apply rate limiting by resource server, client, and calling source.
- Avoid returning detailed reasons why a token is inactive unless necessary.
- Restrict returned claims based on the resource server's permissions and purpose.
- Protect introspection credentials and support rotation.
- Use TLS and manage certificates, hostnames, and trusted endpoint discovery.
- Log audit events for configuration changes, client registrations, and endpoint policies.
- Monitor inspected token volume, inactive rates, authentication failures, and anomalous callers.
- Plan scaling, caching, and resilience so the endpoint does not become a single point of failure.

If multiple resource servers share a single credential, revocation and investigation become harder. Separate credentials by workload or trust domain when feasible and scope permissions to need.

## 11. Inventory and Risk Assessment

Each introspection flow should have its own record. If a resource server uses multiple authorization servers or issuers, document each endpoint and policy separately.

| Category | Fields to Record | Questions to Answer |
|---|---|---|
| Identification | Introspection ID, endpoint URL, issuer | Which authorization server owns this endpoint? |
| Caller | Resource server ID, client registration, workload identity | Who is allowed to query? |
| Token | Token type, issuer, audience, profile | Which token types are introspected? |
| Protocol | HTTP method, content type, TLS, client authentication | How are requests protected? |
| Response | Active, returned claims, schema/version | What info does the resource server receive? |
| Authorization | Audience, scope, subject, client, tenant checks | What actions do results authorize? |
| Cache | TTL, key strategy, invalidation, cache scope | How long can revocation be delayed? |
| Availability | Timeout, retry, circuit breaker, fail policy | What happens when the endpoint fails? |
| Logging | Redaction, request ID, retention, access control | Can incidents be investigated without leaking credentials? |
| Ownership | Owner team, security contact, operator | Who handles changes and incidents? |
| Lifecycle | Active, deprecated, last review, credential rotation | Are the endpoint and credentials still needed? |

Findings typically warranting priority include:

| Finding | Potential Impact | Initial Remediation Direction |
|---|---|---|
| Introspection endpoint requires no resource server authentication | Outsiders can probe token states or attributes | Enforce client authentication and restrict callers |
| Multiple APIs share one powerful credential | Single credential exposure impacts multiple resource servers | Separate credentials and narrow permissions |
| Checking only `active` | Tokens valid at another issuer or API could be misused out of context | Verify issuer, audience, scope, token type, and business permissions |
| Active results cached too long | Revoked tokens remain accepted | Bound TTL by `exp` and risk level; support invalidation |
| Unbounded fail-open | Unverifiable tokens may still be accepted | Define fail policy by endpoint and action type |
| Full tokens or responses logged | Credentials and identity data exposed | Redact, minimize data, and scrub existing logs |
| No monitoring on introspection errors or latency | Prolonged auth disruptions go undetected | Monitor availability, latency, and error rates |
| Resource server trusts client-sent headers | Backend token checks can be bypassed | Authenticate at trusted edge and protect backend paths |
| Unverified endpoint discovery or issuer | Tokens could be sent to a spoofed endpoint | Bind endpoint to trusted issuer config and verify TLS |

Assess priority by token privileges, API sensitivity, number of dependent resource servers, cache duration, fail-open exposure, and data revealed by introspection.

## 12. Example Token Introspection Record

The example below describes a resource server checking opaque access tokens before permitting order reads. Values only illustrate inventory structure.

```yaml
token_introspection:
  id: INTROSPECT-ORDERS-001
  authorization_server:
    issuer: https://auth.example.com/
    endpoint: https://auth.example.com/oauth2/introspect
    protocol: oauth2-rfc7662
  resource_server:
    id: orders-api
    owner_team: commerce-platform
    client_authentication: private-key-jwt
    credential_storage: managed-secrets-vault
  token_policy:
    accepted_type: access-token
    token_format: opaque
    expected_audience: orders-api
    required_scopes:
      - orders.read
  response_validation:
    active_required: true
    issuer_validation: required
    audience_validation: required
    expiry_validation: required
    scope_validation: method-specific
    token_type_validation: required
  cache:
    enabled: true
    max_ttl: policy-defined
    never_exceed_token_expiry: true
    invalidation: revocation-event-when-supported
  availability:
    timeout: policy-defined
    retry: bounded-backoff
    circuit_breaker: enabled
    failure_policy: fail-closed-for-sensitive-actions
  logging:
    token_value: prohibited
    response_claims: minimum-required
    request_correlation: enabled
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
    credential_rotation: scheduled
```

When verifying the record, check that the endpoint matches the issuer, credentials belong exclusively to `orders-api`, actual audience matches the API, scopes are checked per method, and cache duration never exceeds token lifetime. Also test inactive tokens, responses missing required claims, authorization server timeouts, and expired resource server credentials in test environments.

## 13. Scoped Testing

Introspection testing can affect authentication across multiple APIs. Before starting, confirm the authorization server, resource server, issuer, token types, tenants, environments, request limits, and approver. Prefer staging environments, test tokens, and dedicated test client registrations.

Suitable verification steps include:

1. Cross-check the endpoint against the issuer and trusted configuration metadata.
2. Verify the resource server authenticates before calling introspection.
3. Use valid, expired, revoked, and wrong-audience test tokens to verify outcomes.
4. Confirm `active: true` is insufficient if scopes or audiences do not match.
5. Verify responses missing claims, having wrong data types, or violating schema are handled safely.
6. Verify cache TTLs, capping against `exp`, and post-revocation invalidation.
7. Simulate timeouts, `429`, `5xx`, and bad credentials in test environments.
8. Verify fail policies do not automatically accept tokens when checks cannot complete.
9. Inspect logs, traces, and metrics to ensure no tokens or secrets appear.
10. Confirm backend APIs do not trust identity headers set by external clients.

Never use real user tokens or production tokens for testing. Never send tokens to unverified endpoints or generate request floods impacting the authorization server. If testing revocation in production is necessary, use test tokens, narrow scope, and an approved procedure.

## 14. Token Introspection Checklist

- [ ] Identified issuer, introspection endpoint, and authorized resource servers.
- [ ] Resource servers authenticate with distinct credentials and are protected by TLS.
- [ ] Credentials are stored securely, rotated, and revoked per procedure.
- [ ] Token types and formats are clearly documented.
- [ ] `active` response is treated as necessary, not sufficient.
- [ ] Issuer, audience, expiry, token type, scope, client, and subject are verified as required.
- [ ] Tenant, object, and action permissions are enforced at the resource server.
- [ ] Returned claims are scoped to the resource server's purpose and permissions.
- [ ] Cache TTL never exceeds token expiration and limits risk.
- [ ] Invalidation or reconciliation policies exist when tokens are revoked.
- [ ] Timeouts, retries, circuit breakers, and fail-open/fail-closed policies are defined.
- [ ] Introspection endpoint enforces rate limits and monitors anomalous callers.
- [ ] Tokens, secrets, and sensitive claims are kept out of logs beyond necessity.
- [ ] Gateways and backends maintain clear trust boundaries; spoofed headers are stripped.
- [ ] Testing uses approved tokens, clients, and environments.
- [ ] Changes to issuers, endpoints, credentials, claims, and cache policies are reviewed periodically.

## Conclusion

Token introspection lets resource servers query an authorization server about token status and attributes, which is especially valuable for opaque access tokens and architectures requiring centralized revocation decisions. Using it safely requires authenticating resource servers, protecting channels with TLS, validating `active` alongside issuer, audience, lifetimes, scopes, and business permissions, and designing caches within revocation bounds. The introspection endpoint itself must also be inventoried as a sensitive API with dedicated access controls, rate limits, logging, and monitoring. When the flow is verified, owned, and tested within a clear scope, organizations can maintain consistent access decisions while controlling latency, availability, and token exposure risks.
