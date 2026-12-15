# Token Introspection

An API receives an access token from a client application. If the token is an opaque string, the API cannot read claims from that string. If the token is a JWT, verifying its signature locally also does not answer whether the authorization system has revoked the token. Token introspection provides a way for an API to ask the issuing system about a token's status and information.

In IAM, introspection brings information from the token lifecycle management system into the access decision. However, it does not replace all application authorization logic, nor does it automatically guarantee all permission changes take effect immediately.

## 1. Introspection Is a System-to-System Exchange

OAuth 2.0 Token Introspection lets an authorized resource server ask the Authorization Server about a token, receiving its status and associated metadata. The protocol is defined in [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html).

Parties in an illustrative deployment include:

| Component | Responsibility |
|---|---|
| Client | Obtains an access token and presents it when calling the API |
| Resource Server | Protects resources, calls introspection, and decides whether to allow the action |
| Authorization Server | Checks token status and returns appropriate information to the caller |
| User or workload | Subject or party whose rights relate to the token issuance flow |

For example, an order management app sends a token to the orders API. The API uses its own service identity to call the configured introspection endpoint. The browser does not need to know the API's internal credentials, and those credentials must never be embedded in frontend code.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Orders API
    participant A as Authorization Server
    C->>R: Request with access token
    R->>A: Introspection, API authenticates itself
    A-->>R: Status and permitted metadata
    R->>R: Check scope, tenant, and resource permissions
    R-->>C: Data or denial response
```

Two actions to distinguish in the diagram are: the API authenticates itself in order to query, while the access token sent by the client is the subject of the query. Never treat the fact that the API has valid introspection credentials as proof that the user's access token is valid.

## 2. Basic Request and Response

An introspection request uses POST with form data containing the `token` parameter; `token_type_hint` is an optional hint. A protocol-level successful response is JSON with a required boolean `active` field. This structure is specified in [RFC 7662, Sections 2.1–2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1).

The example below illustrates message format only; both token and credentials are dummy values:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.org
Authorization: Basic BASE64_CREDENTIALS_REDACTED
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-example-only&token_type_hint=access_token
```

In a real integration, the HTTP client must form-encode properly. Never concatenate an arbitrary token directly into a request string and assume special characters will not affect the payload.

The value `token_type_hint=access_token` aids lookup, not proof that the token actually belongs to the access token type. The recipient must still follow the token-type contract; never treat sending a hint as having validated that token type.

An illustrative response:

```json
{
  "active": true,
  "scope": "orders.read orders.update",
  "client_id": "order-portal",
  "sub": "employee-417",
  "aud": "urn:example:api:orders",
  "iss": "https://auth.example.org"
}
```

This example intentionally omits listing every possible field. The API must know its data contract: which fields are returned by the issuer, which are required for access decisions, and how missing fields are handled.

When a token is inactive or the caller is not permitted to inspect that specific token, a response may be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

HTTP `200` here indicates the introspection request was processed, not that the access token is accepted to access the API.

## 3. Interpreting `active` Within the Right Scope

`active` reflects token status per the Authorization Server's data and rules, within the caller's context. Checks may involve expiration, revocation, and where the token is used. Other metadata is optional in the specification; one cannot assume every response contains full `sub`, `aud`, `iss`, or `exp` fields. See [RFC 7662, Sections 2.2 and 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2).

When designing an API, treat `active: true` as an input authenticated over a trusted channel, then evaluate application policy. For example, an active token with only `orders.read` is insufficient to modify orders.

| Observed result | API decision in the example |
|---|---|
| `active: false` | Do not use token to grant access |
| `active: true`, has `orders.read` | Can proceed to check read operation |
| `active: true`, lacks `orders.update` | Deny update operation |
| `active: true`, tenant data mismatch | Deny access to another tenant's order |
| Missing `active` or string `"true"` instead of boolean | Do not treat as a valid introspection result |
| Malformed JSON or non-conforming response | Handle as validation failure; do not infer token is active |

Do not infer a specific reason from `active: false`. The API may not be able to distinguish expired, revoked, non-existent, wrong issuer, or out-of-scope for the querying party. User interfaces and internal logs should not assert a reason the response did not provide.

Several fields must be interpreted per the deployment contract:

- `scope` is the granted scope, not a list of all user business permissions.
- `client_id` identifies the client associated with the token request, not automatically the human subject.
- `sub` must be interpreted in the right identity domain; workloads must not be mistakenly linked to employee accounts.
- `aud` and `iss`, when used, must match the resource server and trust configuration.
- Timestamps like `exp` use units defined by the standard contract; never confuse Unix seconds with programming API milliseconds.

If the API needs a fact for authorization that the Authorization Server does not return, update the integration contract or use an appropriate policy source. Never fill in a broader default permission just to keep requests moving.

## 4. Introspection Differs from Decoding and Local JWT Verification

Three operations are often conflated despite having distinct purposes:

| Operation | Primary outcome | Limitation |
|---|---|---|
| Decode JWT | Reads header and payload | Does not prove origin or validity |
| Verify JWT at API | Evaluates cryptography and token constraints per config | Does not automatically query every state change at the issuing system |
| Introspection | Obtains status information via exchange with an authoritative system | Depends on endpoint, state data, and cache policy |

Introspection is not restricted to opaque tokens. An Authorization Server can also support introspection for structured tokens. Conversely, not every JWT issuer exposes this endpoint or tracks per-token state.

Architectural choices must rest on specific requirements. High-traffic APIs with short-lived tokens may favor local verification. Sensitive administrative actions may require querying fresher state or evaluating online policies. This is a design decision, not a rule that every API must call introspection on every request.

If combining both methods, define each result's role explicitly. Never use an unverified decoded JWT to supply missing permissions in an introspection response. Also do not automatically fall back to a weaker check mode when the introspection endpoint fails, unless a fallback design has been explicitly evaluated for revocation and access scope.

## 5. The Introspection Endpoint Is Part of the Trust Boundary

The API sends tokens to the introspection endpoint, so choosing the right endpoint is also a credential-protection decision. The endpoint must come from approved system configuration or metadata, never from a request parameter or client-specified URL.

Implementation controls must serve explicit goals:

| Goal | Design measure |
|---|---|
| Send tokens to the right system | Pin endpoint config source and verify HTTPS connection |
| Allow only authorized services to query | Dedicated credentials per API; restrict introspection scope |
| Limit token leakage | Do not place tokens in URLs, uncontrolled logs, or traces |
| Protect API credentials | Store in secret management with a rotation plan |
| Mitigate token probing and overload | Rate limits, request size limits, and concurrency controls |
| Minimize personal data exposure | Return and store only fields needed by the resource server |

Bearer tokens must be protected both in transit and at rest because whoever holds the token can use it to access resources. See [RFC 6750, Section 5](https://www.rfc-editor.org/rfc/rfc6750.html#section-5).

Never submit real tokens to public decoding or diagnostic tools. During incident support, use correlation IDs and error codes; collect sensitive data only with explicit storage scope, access controls, and retention limits.

Authorization to call the endpoint should also follow least privilege. An API that only needs to read token status relevant to itself should not be granted user-admin or token-issuance privileges merely to perform introspection.

## 6. Caching Introduces Delay in Observing Revocation

Calling introspection on every request increases connections and latency. Caching results can reduce cost, yet simultaneously extends how long the API uses stale data. If the response includes `exp`, never retain cached entries past that point. See [RFC 7662, Section 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4).

Consider a hypothetical policy with a maximum cache time of 30 seconds:

```text
10:00:00  API receives active=true and caches it
10:00:05  Authorization Server records token revocation
10:00:10  API uses valid cache entry, unaware of revocation
10:00:30  Cache expires; a new check can see active=false
```

The delay in the example is a consequence of cache design, not proof that the introspection endpoint malfunctioned. In real distributed systems, state propagation times can also affect the outcome.

An illustrative formula when `exp` is present:

```text
cacheValidUntil = min(responseReceivedAt + maxCacheTTL, tokenExpiration)
```

This is the example's caching policy, not a fixed TTL mandated by OAuth. When `exp` is absent, a finite designed cache limit is required; never keep `active: true` forever.

Several easily overlooked implementation details:

- Bind cache entries to the exact Authorization Server, caller identity, and resource context affecting the response.
- Do not share a cached result across tenants merely because tokens have the same string format.
- Protect caches like authentication data; raw tokens should never appear in metric labels or cache-key logs.
- Bound the capacity and lifetime of negative caches so junk tokens cannot exhaust memory.
- Coalesce concurrent lookups for the same context when appropriate to prevent multiple cache-miss requests from storming the endpoint.
- Do not automatically extend expired cache entries just because the network is failing.

The TTL must reflect the revocation delay the business accepts. A value reasonable for reading internal public catalogs may be unacceptable for privilege escalation or funds transfers.

## 7. Distinguishing Introspection, Revocation, and Logout

Introspection queries status; revocation requests token invalidation per supported mechanisms. RFC 7009 defines the revocation endpoint and notes that distributed systems can experience state propagation delay. See [RFC 7009, Section 2.1](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1).

Logout may also only end a session at one application or clear browser cookies. One cannot assume a single logout has revoked all access tokens, all refresh tokens, and all sessions across other applications.

For instance, when an employee leaves, the system must coordinate multiple steps: disabling the account per policy, handling sessions and tokens, updating application permissions, and checking how long APIs still use caches. Introspection only lets APIs observe changes that the Authorization Server actually reflects in token status or metadata.

Similarly, removing a user from a group may not immediately mark all access tokens inactive. If the system continues considering old tokens active with old scopes, the API cannot infer new permissions simply by adding an introspection call. Contracts for permission updates must be designed and tested separately.

## 8. Distinguishing a Rejected Token from a Failing Verification Service

There are at least two HTTP requests in the flow: client calls API, and API calls introspection. Status codes from the second request must not be copied mechanically to the first.

| Situation | Meaning for the API |
|---|---|
| Introspection returns `200` and `active: false` | Do not use token to grant access |
| Introspection rejects the API's credentials | API is not properly authenticated to query; inspect integration |
| Timeout, DNS error, or TLS error | No valid conclusion about token state from this call |
| `active: true` but lacks required scope | Token may be active, yet the operation is unauthorized |
| Malformed JSON response | Cannot be used as a validation result |

For Bearer authentication at resource APIs, RFC 6750 distinguishes `invalid_token` (commonly `401`) and `insufficient_scope` (commonly `403`). See [RFC 6750, Section 3.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1). A network error while querying introspection does not by itself prove the token was revoked.

Operationally, the API should preserve verification guarantees: without a valid check result or a policy-compliant valid cache entry, do not grant access merely because the verification service is failing. A dependency error such as `503` may be returned per API contract; that is an operational choice, not an `active: false` returned by the Authorization Server.

Timeouts must fit within the request latency budget. Retries must be bounded and used only for appropriate error types; endlessly retrying when credentials are invalid will not recover and can overload systems. Circuit breakers can limit calls to a failing dependency, but are never a reason to skip token validation.

## 9. Applying Results to Resource Authorization

An order-update request might require the following conditions:

```text
Token confirmed active via trusted source
        AND usage scope matches the API
        AND has scope orders.update
        AND subject belongs to the order's tenant
        AND policy permits modifying the order's current status
```

Scopes must be handled as distinct contract values, never matched with arbitrary substring containment. For instance, `orders.update-any` must never be treated as `orders.update` merely because it shares a prefix.

A service authorized to read orders also does not implicitly have permission to read orders of every tenant. The API must verify resource constraints after authenticating the token; active status does not replace ownership checks, tenant isolation, or approval requirements.

For privileged actions, identify explicitly which facts come from the token, which come from current policy sources, and the freshness requirement for each source. This prevents treating an introspection result as a blanket "allow" across all endpoints.

## 10. Self-Check of Key Cases

For the orders API using introspection, a design test suite should include:

| Scenario | Expected behavior |
|---|---|
| Active token, right context, sufficient scope, right tenant | Allow appropriate operation |
| Inactive token even though introspection returns HTTP `200` | Reject token |
| API uses wrong introspection credentials | Report integration error; do not grant access via unverified token |
| Active token lacking `orders.update` | Deny update |
| Response missing `active` or wrong data type | Reject response as validation evidence |
| Token revoked while cache still valid | Behavior matches published revocation latency |
| Cache expired and endpoint times out | Do not extend access from stale cache |
| Responses contain different data for two APIs | Cache does not mix caller contexts |
| Request carries huge token or many random tokens | Processing resource and cache limits hold |
| User logs out but token not yet revoked | Do not claim token is invalidated if system did not do so |

Token introspection is valuable when placed within an explicit contract between API and Authorization Server: which status source is authoritative, who may query, what information is returned, how long it is cached, and which additional conditions access decisions require. Understanding these points controls permission lifecycles while keeping latency and availability costs clear.
