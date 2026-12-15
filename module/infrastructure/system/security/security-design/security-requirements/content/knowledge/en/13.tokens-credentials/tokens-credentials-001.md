# Access token

## 1. An access token represents granted access

An access token is a credential that a client presents to access protected resources. In OAuth, the authorization server issues a token based on an authorization grant; the resource server validates the token and decides whether to allow the request to access the resource. This is the role defined in [RFC 6749 — Access Token](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.4).

For example, a user authorizes an order-management application to read their orders. The application receives an access token intended for the Orders API with the `orders:read` scope. That token does not implicitly allow modifying orders, reading other users' orders, or calling the Payments API.

A useful perspective in security requirements design is:

```text
An access token partially answers the question:
    Who issued this credential,
    for which resource,
    representing which subject or delegation relationship,
    and under what constraints?

The resource server must still decide:
    Is this specific request allowed to execute right now?
```

Successfully logging in and possessing an access token does not grant unlimited access. A token may have a valid signature yet have the wrong audience, be expired, lack the required scope, have been revoked, or lack permission to access the requested business object.

The goal of specifying access tokens is to turn "the API only accepts authorized callers" into observable and verifiable conditions for issuance, validation, usage, expiration, and revocation.

## 2. Distinguishing access tokens from other credentials

| Component | Primary purpose | Typical usage location by design |
|---|---|---|
| Access token | Access protected resources within the granted scope | Target resource server or API |
| Refresh token | Request a new access token under a maintained grant | Authorization server, not business APIs |
| ID token | Provide authentication event information to the client per OpenID Connect | Client receives the ID token and validates it per the protocol |
| Client credential | Prove the client's identity or authority to the relevant system | For example, the token endpoint using a registered authentication method |
| Session ID | Reference a session in the application's session management mechanism | Component that receives and validates sessions |
| API key | Credential whose semantics are defined by the API | API or gateway with a corresponding policy |

Different credential types must not be substituted for one another merely because they are all strings or share the JWT format. A resource server must accept only the exact token type defined by its contract.

A typical mistake is an API accepting an ID token because it shares the same issuer and has a valid signature. However, an ID token is typically issued for the client, not as proof of authorization to call that API. Acceptance rules must be clearly separated to avoid token-type confusion.

An API key also does not inherently carry the full semantics of an OAuth access token. If a system uses API keys, it must separately specify the subject, scope, lifetime, revocation method, and scope-limiting capabilities of that credential type.

### User subjects and application subjects

An access token can appear in two different contexts:

- The client accesses resources under a delegation relationship associated with a user.
- The client accesses resources using the permissions of the application or workload itself.

The resource server needs to know which subject types the contract permits. It must not assume every `sub` represents an employee or end user. If the same identifier namespace contains both applications and users, the system must prevent mistaking a client for a privileged user.

Rules such as "only users who have completed step-up authentication may approve a transaction" cannot be applied to an application token simply by checking that the `sub` field exists.

## 3. Flow of responsibilities across components

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization server
    participant R as Resource server
    C->>A: Request token per allowed grant and policy
    A->>A: Validate client, grant, resource, and scope
    A-->>C: Access token and lifetime metadata
    C->>R: Resource request with access token
    R->>R: Validate token and authorization for the request
    R-->>C: Result or denial
```

This diagram does not depict a complete specific grant flow. User authentication steps, consent, or workload identity proof depend on the chosen protocol and architecture.

Responsibilities must be clearly defined:

| Component | Primary security responsibility |
|---|---|
| Authorization server | Issue tokens only on a valid basis; constrain resources, permissions, lifetime, and intended recipients |
| Client | Protect the token; send it only to authorized services; do not infer permissions to bypass server decisions |
| Resource server | Validate the token according to the contract; enforce authorization for the specific action and target object |
| Operational platform | Protect transport channels, trust configurations, keys, credentials, logs, and revocation mechanisms |

A client requesting a scope does not mean the authorization server must grant that scope. Issued permissions must stay within the limits of the client, grant, subject, and active policy.

If a request asks for scopes beyond what is allowed, the system must handle it according to the protocol and application contract: reject it or issue a narrower permission set with accurate metadata. Never silently issue broader permissions just to make the client work.

## 4. Token format and usage model are two independent dimensions

### 4.1. Opaque tokens and self-contained tokens

| Characteristic | Opaque token | Self-contained token, such as a signed JWT |
|---|---|---|
| How API retrieves metadata | Lookup or introspection by design | Read and validate claims according to profile |
| Local validation capability | Typically requires state data or a cache | Can be validated cryptographically locally using keys and trust config |
| Impact when permissions change | Depends on the state source and cache | Existing claims do not automatically change after issuance |
| Revocation before expiration | Requires ensuring all enforcement points know the new state | Requires a status-check mechanism or accepting the expiration wait window |
| Data exposed to token holder | Can be merely an opaque reference value | A signed-only JWT allows reading the payload |

There is no universal conclusion that opaque tokens are always more secure than JWTs, or that JWTs are always faster and more suitable. The choice must serve requirements around statefulness, latency, trust boundaries, privacy, and operability.

Clients should use tokens according to the contract and returned metadata, rather than relying on decoding access tokens themselves to drive business logic. A system should be able to change token formats without changing the token's role.

### 4.2. Bearer tokens and sender-constrained tokens

A bearer token allows any party possessing the token to use it without proving possession of a cryptographic key bound to the token. Therefore, the token must be protected in storage and in transit. See [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html#section-1).

A sender-constrained token additionally requires proof tied to a specified key or mechanism. Obtaining the raw token string alone is insufficient to use it, provided the resource server fully enforces that binding check.

These two dimensions are independent:

```text
Format:       opaque or self-contained
Usage model:  bearer or protocol-defined sender-constrained
```

A JWT does not automatically become replay-resistant just because it has a signature. The issuer's signature is not proof that the party sending the request is the original client.

RFC 9700 addresses privilege restriction and replay mitigation measures, including audience restriction and sender-constrained tokens. Adoption must be based on the deployed architecture and protocols. See [RFC 9700 — Token Replay Prevention](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.2).

## 5. Required constraints in the access token contract

The attributes below may reside directly inside the token or in metadata linked to an opaque token by an authoritative source.

| Constraint | Question to answer | Failure if omitted |
|---|---|---|
| Issuer | Who has authority to issue this token? | Accepting tokens from an untrusted source |
| Audience or target resource | Which service is permitted to accept this token? | Token for service A is accepted by service B |
| Subject and client | Which user or application is associated with the granted permissions? | Confusing users, workloads, or delegation relationships |
| Scope and permission limits | Which groups of operations does the token permit? | Permissions broader than intended |
| Time bounds | When does the token start and stop being accepted? | Not-yet-valid or expired tokens remain usable |
| Revocation status | Has a decision been made to invalidate it before expiration? | Compromised credentials continue to be accepted |
| Tenant or business domain | Within which organizational boundary may the permissions be used? | Cross-tenant access |
| Sender binding, if any | Does the sender provide the required additional proof? | Copied tokens can be used by an unauthorized sender |

### 5.1. Issuer and audience are not interchangeable

A token from a trusted issuer that is intended for a different API must still be rejected by the current API. Conversely, having an audience claim matching the API's name does not make an untrusted issuer valid.

For example:

```text
Allowed issuer: https://identity.example.test/
Orders API accepts audience: orders-api
Payments API accepts audience: payments-api

Token aud = orders-api:
    may proceed past the Orders API audience check;
    must not be accepted at the Payments API merely because of the same issuer.
```

Audience must be compared strictly according to the contract, without arbitrary prefix or substring matching. `orders-api-admin` is not implicitly equivalent to `orders-api`.

If multiple audiences are used, the design must prevent scope semantics from becoming ambiguous across resources. Do not issue one broad token for all services simply because those services belong to the same organization.

### 5.2. Scope is not the entirety of authorization

Suppose a token carries the `orders:read` scope. This may be a necessary condition to read orders, but it does not prove the user is allowed to read order `order-9001`.

The resource server must also check relationships to the resource: which tenant owns that order, whether the subject has permissions in that tenant, whether ownership or delegation matches, and whether the business state allows the action.

```text
Allow reading an order =
    token valid for Orders API
    AND has scope orders:read
    AND subject type permitted by endpoint
    AND subject has permission on that specific order
    AND tenant constraints and active policies pass
```

Swapping the `orderId` in the URL is an authorization test case, even when the token remains unchanged and completely valid.

### 5.3. Lifetimes must have explicit measurements and assumptions

"Short-lived access tokens" is not an acceptable acceptance criterion. You must specify the maximum lifetime, time source, boundary checks, and acceptable clock skew.

For example, a system might choose a maximum issued lifetime of 300 seconds and a maximum allowed clock skew of 30 seconds. These numbers are illustrative policy choices. If the resource server allows clock skew past `exp`, the effective acceptance window can exceed the issued lifetime and must be accounted for in the risk assessment.

Do not update `exp` on the client side, do not treat continuous activity as a reason to silently extend the same token, and do not take a client-asserted timestamp as the authoritative current time.

## 6. JWT access token example and limitations of the example

Suppose the system chooses the JWT access token profile per RFC 9068. Illustrative header:

```json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "issuer-key-01"
}
```

Illustrative payload:

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-2048",
  "aud": "orders-api",
  "client_id": "order-portal",
  "scope": "orders:read",
  "tenant_id": "tenant-17",
  "iat": 1800000000,
  "exp": 1800000300,
  "jti": "token-record-7012"
}
```

This is purely an explanatory structure. It has no signature and is not a valid token for real use. `tenant_id` is an application-specific claim requiring an agreed schema and semantics; merely seeing a claim with that name does not make it trustworthy.

`jti` can help identify a token in tracking or revocation mechanisms. The mere presence of `jti` does not make a token a single-use credential. If usage counts must be restricted, the system must enforce corresponding state or protocol controls.

With the RFC 9068 profile, the resource server must validate token type, issuer, audience, signature, and lifetime according to the profile's rules. Merely decoding the payload is not token validation. See [RFC 9068 — Validating JWT Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

A signed-only JWT does not protect its contents via encryption. Do not place passwords, client secrets, or unnecessary personal data in the payload. Included claims must have a clear purpose for the receiving service and satisfy the system's privacy requirements.

## 7. The resource server must validate using a complete chain

A conceptual validation chain can be described in pseudocode:

```text
handleProtectedRequest(request):
    credential = extractTokenUsingAllowedMechanism(request)
    trustedPolicy = selectConfiguredTokenPolicy(request.target)

    tokenContext = validateWithTrustedMechanism(credential, trustedPolicy)
    require tokenContext.type is allowed for this API
    require tokenContext.issuer is trusted
    require tokenContext.audience includes this resource
    require tokenContext.timeConstraints pass
    require tokenContext.revocationAndFreshnessConstraints pass
    require senderBinding passes when policy requires it

    principal = mapVerifiedSubjectAndClient(tokenContext)
    require actionAndObjectAuthorization(principal, request, tokenContext)

    executeBusinessOperation()
```

This is not a guide to writing a custom token-validation library. Cryptographic and protocol operations must be handled by appropriate components. The pseudocode only illustrates the constraints that must not be skipped before invoking business logic.

### 7.1. Do not let the token select the trust policy

Headers and payloads received over the network are untrusted prior to verification. Values such as `alg`, `kid`, `iss`, or key-lookup locations must not cause the application to automatically trust a new algorithm, key, or server.

For example, a request bearing an unknown issuer must not cause the API to dynamically download keys from an arbitrary URL and accept the token using the downloaded key. If an unverified issuer must be used to route the verification step, it may only map to pre-approved trust configurations; the token must then still be verified against the selected configuration.

`kid` is only key-selection data within a controlled mechanism. Do not use it directly as a file path, an unsafe query parameter, or a way to bypass verification when a key is not found.

### 7.2. Do not bypass validation when keys or metadata fail

Unknown keys, invalid signatures, or disallowed algorithms must cause the token to be rejected. Never fall back to a "decode-only" mode when the identity system is unresponsive.

If cached keys are used while still within trust limits, continuation of validation must follow a specified operational policy. Do not equate a temporary metadata source failure with all tokens being unverifiable, and do not treat such an error as permission to skip verification.

### 7.3. Opaque tokens and introspection

For opaque tokens, the API may query an internal source or use protected introspection. RFC 7662 describes introspection for obtaining active status and metadata to support access decisions. See [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html#section-2).

An `active: true` response does not replace audience, scope, and object-level permission checks. Data must come from an authoritative endpoint over an authenticated channel, with an authorized caller.

If introspection results are cached, the TTL and staleness limits must align with token lifetimes and revocation requirements. When sufficiently fresh data is unavailable for a sensitive operation, the system must handle it per the chosen policy and never fall back to allowing access.

## 8. Transmit and store tokens along proper trust boundaries

A bearer token request typically looks like:

```http
GET /orders/order-9001 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
```

`<access-token>` is a placeholder, not a credential value. Actual requests must be transmitted over a protected channel and sent only to servers authorized to receive the token.

### 8.1. Do not let tokens become ordinary diagnostic data

Tokens may pass through gateways, reverse proxies, applications, tracing, error collectors, and customer support tools. Redacting data at only one layer does not guarantee the remaining layers do not store tokens.

A policy might specify:

> Raw access tokens must not appear in URLs, logs, tracing attributes, error messages, analytics, or automatically generated support artifacts. Components must be configured to strip or redact credentials before emitting data outside authorized processing boundaries.

This is an example system policy and must also be enforced in automated request-capture tools. Do not allow debug modes enabled in production to disable this requirement.

Do not use real tokens in READMEs, screenshots, or shared test data. If a token needs to be identified during an investigation, use an audit-designed identifier or a controlled fingerprinting mechanism; do not log the full token by default for convenience.

### 8.2. Do not forward tokens to every downstream service

A service that receives a token for the Orders API is not implicitly allowed to forward that same token to the Payments API, an analytics service, or a user-supplied URL.

Before forwarding, verify:

- Is the target service authorized to receive that credential?
- Is the token's audience appropriate?
- Is a different credential with narrower scopes or a clearer delegation relationship required?
- How are the original caller and the intermediate application recorded and distinguished?

Do not use a single shared administrative token for all inter-service calls merely to avoid designing permissions. That practice destroys blast-radius containment and accountability for each access relationship.

### 8.3. Where tokens are kept depends on the client type

Server-side clients can hold tokens on the server within controlled boundaries. Native applications can use platform-provided secret storage, while still accounting for device loss or client compromise. JavaScript running in a browser faces the risk of same-origin code accessing any data it is permitted to read.

Therefore, the token storage architecture must be chosen based on the threat model. If a backend holds tokens on behalf of a browser, the session between the browser and the backend must also be protected. If credentials are sent automatically via cookies, CSRF must be evaluated; if tokens are readable by JavaScript, token exposure under XSS must be evaluated. No single storage option automatically eliminates all risks.

An `HttpOnly` cookie restricts JavaScript from reading the cookie value, but does not prove the application is immune to XSS or CSRF. Requirements to prevent credential theft must be separated from requirements to prevent unauthorized actions performed through an active client session.

## 9. Lifecycle, permission changes, and revocation

An access token must be viewed as part of an authorization lifecycle:

```text
Grant and authorization policy
    → issue bounded token
    → resource server validates on request
    → expire or revoke on event
    → issue new token only while the underlying grant remains valid
```

### 9.1. Expiration is not the same mechanism as revocation

Expiration relies on the token's time limit. Revocation is the decision to stop accepting a token or authorization relationship prior to that limit.

If a JWT is validated completely offline by the resource server, deleting the token from the client or revoking the refresh token does not invalidate the signature of an already issued access token. Stopping acceptance before expiration requires an appropriate mechanism such as status checks or another architectural control enforced at the resource server.

Short lifetimes reduce the window during which a leaked credential can be abused, but do not by themselves satisfy a revocation requirement faster than the remaining lifetime.

### 9.2. Permissions inside a token can become stale

A token issued at 09:00 contains the `payment_approver` role. At 09:01, the user is stripped of that role. If the resource server only reads signed claims without a state-update mechanism, the token may continue carrying that role until it expires.

The design must explicitly choose:

- Allow using permissions captured at issuance time within an approved window.
- Check active policies or entitlements at request-processing time.
- Revoke related tokens or sessions when a permission-change event occurs.
- Combine mechanisms, with a measurable staleness limit.

You cannot simultaneously promise "permission changes take effect within five seconds" and honor stale-permission tokens for many minutes without an additional check.

### 9.3. Explicitly state revocation scope and deadlines

An illustrative requirement:

> From the time `T0` when a permission revocation decision is committed at the authoritative source, all new authorization decisions across in-scope APIs must reject permissions derived solely from the revoked grant no later than `T0 + 5 seconds`. Checks must cover tokens and caches created prior to `T0`.

Five seconds is an example policy number. You must distinguish the time a request is received, when revocation is committed, when new token issuance stops, and when APIs actually reject existing tokens.

If only a single token is revoked, do other tokens from the same grant remain valid? If an account is locked, are standalone application tokens affected? If one device logs out, do other sessions remain intact? These questions must be answered in the lifecycle contract rather than left for individual APIs to guess.

### 9.4. Already-started work needs its own policy

Revoking an access token does not automatically roll back committed transactions or previously downloaded data. For long-running jobs, queues, and persistent connections, you must specify permission re-check points and behavior when a token expires or a grant is revoked.

For example, a data-export job is created with a valid token but has not yet executed. The system must know whether the job represents an independent authorization once accepted or must re-verify permissions at execution time. Do not copy a token into a queue message and assume that suffices for a job running hours later.

## 10. Error responses and operational observability

Responses must help the client handle errors appropriately without exposing credentials or sensitive policy details.

In the bearer token mechanism, RFC 6750 distinguishes invalid tokens from insufficient scope permissions; corresponding cases typically use HTTP 401 and 403 with specified challenge semantics. See [RFC 6750 — Error Codes](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1).

Example of an expired or invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Example of a valid token lacking the scope required by the endpoint contract:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope"
Cache-Control: no-store
```

These examples apply when a credential is sent and processed under the bearer mechanism. When a request has no credential at all or is malformed, protocol rules for that exact case must be applied rather than copying the same error payload into every situation.

An object-level access error may also require separate response rules so as not to leak resource existence. Do not force every business denial to report insufficient scope when the scope was actually sufficient.

Operations need to distinguish cause categories such as wrong issuer, wrong audience, expiration, invalid signature, revocation status, missing scope, and validation-source errors. Detailed information should be protected within observability systems rather than reflecting raw tokens or full internal configurations back to the client.

Clients must not infinitely loop requesting new tokens when the actual error is wrong audience or insufficient permissions. Every retry loop must be bounded and handle errors that cannot be resolved by refreshing separately.

## 11. Example specification for the Orders API

Suppose the system has separate Orders API and Payments API services. The Orders API accepts access tokens from a configured issuer, allowing only reading orders within tenants for which the subject has been granted access.

Illustrative choices:

- The Orders API audience is `orders-api`.
- The order-reading scope is `orders:read`.
- User tokens and workload tokens are distinguished per the issuer contract.
- Maximum access token issued lifetime is 300 seconds.
- Maximum allowed clock skew is 30 seconds, factored into acceptance times.
- Revoked permissions must cease to be honored in new decisions within at most five seconds of revocation commit.

The last item forces the design to include an appropriate revocation or live permission check; relying solely on a 300-second token does not meet that requirement.

| ID | Requirement | Acceptance criterion |
|---|---|---|
| AT-01 | Orders API only accepts access tokens matching the configured type and profile | ID tokens, refresh tokens, and client credentials cannot be used in place of access tokens even if similarly structured |
| AT-02 | The issuer must be in the trusted configuration and verification metadata must come from an authorized source | Self-signed tokens or tokens from unknown issuers are rejected; keys are not fetched from arbitrary URLs in tokens |
| AT-03 | Audience must contain the exact `orders-api` value per the contract | Tokens intended for `payments-api` or prefix-only matches cannot access the Orders API |
| AT-04 | JWT signatures must be verified using approved algorithms and keys before trusting claims | Modified payloads, invalid signatures, `alg=none`, disallowed algorithms, or untrusted keys are all rejected |
| AT-05 | Tokens must satisfy the specified lifetime and clock skew limits | Test before, at, and after time boundaries; no acceptance beyond the defined skew |
| AT-06 | Order-read endpoints require `orders:read` plus permission on the requested order | Tokens with sufficient scope attempting to access unauthorized orders or other tenants are still rejected |
| AT-07 | Subject type and client relationship must be appropriate for the endpoint | Workload tokens are not interpreted as human users merely because `sub` matches a user identifier format |
| AT-08 | The authorization server does not issue scopes or resources exceeding what the client and grant are permitted | Modifying token requests to ask for higher privileges does not produce out-of-policy permissions |
| AT-09 | All enforcement points must stop honoring revoked permissions within at most five seconds from `T0` | Replaying old tokens across nodes and caches that existed before revocation does not exceed the window |
| AT-10 | Validation-source failures must not cause the API to skip verification or use overly stale data for sensitive operations | Inject metadata/introspection failures; the API obeys the staleness policy and does not fall back to decode-only |
| AT-11 | Raw tokens must not appear in in-scope observability channels | Canary tokens in test environments do not appear verbatim in gateway logs, traces, errors, or analytics |
| AT-12 | Credentials may only be sent via approved mechanisms and to authorized services | Tokens in query parameters or forwarded to out-of-policy destinations do not succeed as valid access paths |
| AT-13 | Error responses must follow protocol semantics and not expose credentials | Malformed/invalid tokens and missing scopes are handled distinctly; messages contain no raw tokens |
| AT-14 | Key rotation and token configuration changes must preserve trust and revocation rules | New keys are ingested via configured sources; retired keys are not accepted beyond policy limits |

This requirement set connects risks to responsible components. AT-08 belongs to token issuance, AT-04 to cryptographic validation, AT-06 to business authorization, and AT-11 requires multiple operational layers to enforce together.

### Result matrix for an order-read endpoint

| Token | Permission on order | Expected result |
|---|---|---|
| Valid, correct audience, has `orders:read` | Authorized within the appropriate tenant | Request may proceed if other business conditions pass |
| Valid signature but wrong audience | Any | Rejected at token validation step |
| Valid, correct audience, but missing scope | Authorized on object | Rejected due to scope requirement |
| Valid and sufficient scope | Unauthorized on object | Rejected at object-level authorization |
| Revoked per active mechanism | Previously authorized | Rejected after revocation effective point |
| Is an ID token instead of an access token | Valid identity info | Rejected due to wrong credential type |

This matrix prevents a single check like "token valid" from obscuring distinct conditions that yield different outcomes.

## 12. Test scenarios from an abuse perspective

### Scenario A — Cross-API token reuse

Obtain a valid token intended for the Orders API and send it to the Payments API. Keep the issuer and signature intact to demonstrate the failure is not caused by tampering with the token.

The expected outcome is that the Payments API rejects it because the token is not intended for that resource. If the API only checks the signature, this test will expose the missing audience boundary.

### Scenario B — Changing the object while keeping the token

Log in with an account authorized to read order A, then change `orderId` to order B belonging to a different user or tenant.

The token may pass all cryptographic and scope checks. The resource server must still reject the request if the subject lacks permission on order B. This proves token validation and object-level authorization responsibilities are properly separated.

### Scenario C — Sending an ID token in the API authorization header

Send a validly issued ID token from the same identity system to an endpoint expecting an access token.

The API must reject it per the access token contract. Testing must avoid concluding validity based solely on the same signing key or the presence of `sub`; those are insufficient to distinguish credential purpose.

### Scenario D — Revocation while caches are warm

Call multiple nodes so they hold the token or introspection result in cache. Revoke the grant or permissions within the test scope, then continue using the old token against each node.

Measure from revocation commit to actual denial decisions. A successful response from the revocation endpoint does not substitute for observing enforcement at the resource server.

### Scenario E — Missing key or validation-source failure

Send a token with an unknown `kid`, or make the metadata/introspection source unreachable in the test environment.

The application must not skip signature checks, trust unverified claims, or use stale data beyond policy. Also observe controls on metadata fetch frequency so malicious requests cannot trigger amplification.

### Scenario F — Credential leakage through intermediary layers

Use a test-only canary token, sending requests through the gateway and defined error paths. Search for the canary value across authorized observability channels.

Results must not rely solely on main application logs. Proxies, tracing, and automated error collectors may also capture header copies. Test data containing credentials must be managed and cleaned up per environment procedures.

## 13. Specification pitfalls to avoid

| Vague or incorrect phrasing | What must be clarified |
|---|---|
| The API just needs a valid JWT | Token type, issuer, audience, algorithm, time bounds, status, and authorization |
| Being signed means the token is encrypted | Distinguish payload integrity from confidentiality |
| Having read scope allows reading all records | Enforce action, object, and tenant permissions |
| Short-lived tokens | Maximum lifetime, clock skew, and risk budget |
| Logging out invalidates all access tokens | Scope, revocation propagation mechanism, and deadlines at the resource server |
| Removing a role takes effect immediately | Handling stale claims, caches, and live permission checks |
| Use one token for all microservices | Audience, scope, and delegation relationships needed for each target |
| Not logging tokens in the backend is enough | Check gateways, proxies, tracing, errors, and support tools |
| `jti` prevents token reuse | Specify the enforcement mechanism if replay prevention or usage limits are needed |

An access token only becomes a verifiable security control when the issuer, client, and resource server all adhere to an explicit contract. That contract must state the granted permissions, resource and time limits, validation rules, how permissions are changed or terminated, and tie each condition to concrete test evidence.
