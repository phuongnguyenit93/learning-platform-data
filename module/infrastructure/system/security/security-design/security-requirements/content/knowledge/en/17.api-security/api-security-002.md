# API authentication

## 1. What must API authentication prove?

A request sent to an API may carry a username, customer ID, tenant ID, or a string claiming to be a token. The presence of these values in a request does not prove the sender actually holds the corresponding identity.

**API authentication** is the process of verifying evidence to establish the identity of the principal calling the API. The principal may be a user via an application, an internal service, or an integration partner.

The desired outcome is not merely "the request has a token." The system must determine:

1. Which authority issued or manages the evidence?
2. Is the evidence valid at processing time and intended for this API?
3. What identity is established after verification?
4. How is that identity passed to the business layer so the caller cannot forge it?
5. When verification fails, how is the request handled?

In security requirements design, the statement "the API must have authentication" is insufficient for implementation or acceptance. You must specify which endpoints are protected, accepted mechanisms, verification conditions, and failure behavior.

## 2. Distinguish authentication from related concepts

| Concept | Question answered | Example |
| --- | --- | --- |
| Identification | Who does the caller claim to be? | Request sends `userId=42` |
| Authentication | Is there trustworthy evidence for that identity? | Access token is verified and mapped to a user |
| Authorization | What may the authenticated identity do with this resource? | User may only view orders within their granted scope |
| Transport protection | Who can read or modify data in transit? | HTTPS protects the channel between TLS termination points |
| Request integrity or proof of possession | Is the request bound to a key or proof of possession per protocol? | Request has cryptographic evidence verified per the chosen mechanism |

Successful authentication does not mean permission to access every endpoint. Conversely, an authorization rule checking `userId` in the body lacks a trustworthy basis if the calling API identity has not been authenticated.

HTTPS also does not automatically authenticate end users. In standard TLS, the client primarily verifies the server; client authentication requires an additional mechanism such as an access token or properly configured mTLS.

An API key can authenticate an integrated application under a defined contract. You must not automatically infer that it proves the identity of each individual user using that application.

## 3. Minimum threat model

Suppose an order management API has three types of callers:

- Users using a web or mobile application.
- Background services performing automated tasks.
- Partners calling an allocated set of integration functions.

The risks to evaluate are not completely identical, but all share common questions about authentication evidence.

| Threat | What could happen | Requirement to establish |
| --- | --- | --- |
| Authentication bypass | A new route or HTTP method lacks verification | Protect by default; only explicitly approved routes are public |
| Identity spoofing | Client sends `X-User-Id`, `tenantId`, or unverified claims | Establish identity only from verified evidence |
| Wrong token audience | A token intended for another API is accepted | Check audience per the API's contract |
| Untrusted token issuer | A token issued by an untrusted issuer is accepted | Bind issuer and trusted key configuration |
| Expired evidence reuse | Expired tokens or disabled credentials still work | Enforce time checks and appropriate revocation policy |
| Bearer token theft | Holder of token reuses it to impersonate | Protect tokens, limit lifetime and scope; consider sender-constraining when needed |
| Dependency attack | Identity service failure causes API to skip authentication | Fail-closed policy when unable to verify, with defined error behavior |
| Identity confusion via gateway | Backend trusts headers the client can set directly | Trust boundary and protected identity forwarding mechanism |

This model helps avoid a specification that only names a technology without stating required security properties. "Use JWT" does not automatically answer the questions in the table.

## 4. Choose mechanisms by principal and call flow

No single credential type fits every API. The choice must reflect who is calling, where credentials are issued, whether the caller can keep secrets, and how strict revocation requirements are.

| Mechanism | Identity typically established | Points to specify |
| --- | --- | --- |
| Bearer access token | User, application, or service depending on issuance flow | Issuer, audience, lifetime, token type, verification method, usage limits |
| API key | Provisioned application or partner | Owner, entropy, storage, rotation, revocation, scope limits |
| mTLS | Principal bound to certificate and private key | Trust chain, certificate expiry, identity mapping, revocation policy, TLS termination |
| Session cookie | User session created via login flow | Cookie attributes, session lifecycle, CSRF, cookie scope |
| Request signing or sender-constrained token | Principal able to prove key possession per protocol | Proof generation and verification, request binding, replay protection |

OAuth 2.0 provides an authorization and access token framework; the name OAuth alone should not be treated as a complete user login flow. When an application needs user login via OpenID Connect, ID tokens and access tokens serve different roles.

A resource API should not accept an ID token as an access token merely because both may use the JWT format. An ID token serves the client in an OpenID Connect authentication flow; the API needs evidence whose type, purpose, and audience match its own resource access contract.

### Public applications cannot keep a shared secret the way servers do

A key embedded in JavaScript code sent to a browser or inside an app package can be extracted. It must not be specified as strong proof that requests can only originate from a trusted application.

This does not mean every client-side API key is useless. A key can serve routing, usage metering, or project identification with limited privileges. However, those functions must not silently turn into sensitive data access rights or proof of user identity.

### Background services need dedicated service identities

An automated job should not use a fixed employee's token just to call an API. Service identities establish ownership, permission scope, credential rotation responsibility, and behavior when the service is decommissioned.

If a service truly calls on behalf of a user, there must be a clear delegation contract. Do not replace this flow by attaching an arbitrary `userId` alongside a service credential and treating it as user authentication.

## 5. Bearer tokens: whoever holds the token can use it

With a bearer token, possession of the token is the basis for presenting access evidence. Anyone who obtains the token can use it within the scope and lifetime accepted by the system, unless additional binding mechanisms are present.

Example request:

```http
GET /api/orders/ord-1042 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

`<access-token>` is a documentation placeholder, not a real token. This request is only secure when traversing a protected transport channel and properly verified by the API.

For APIs using the Authorization header, requirements should define a single location for receiving tokens. Do not open additional ways to accept tokens via query string, body, or a custom header without an explicit contract and corresponding evaluation.

Tokens in URLs easily enter browser history, access logs, observability tools, error reports, or URL forwarding paths. Renaming the parameter to an obscure name does not solve the problem.

When a request contains multiple Authorization headers, malformed tokens, or conflicting credential sources, the system needs to reject it per published rules. Do not concatenate values and arbitrarily pick one; differing interpretations between gateway and backend can create bypass paths.

### Protect tokens across the entire lifecycle

Requirements do not stop at the API receiving the token. Consider where tokens are issued, transmitted, stored, refreshed, and revoked:

- Do not log raw tokens in logs, error messages, or routine telemetry.
- Do not place real tokens in examples, source code, screenshots, or shared test data.
- Do not echo the token back in the response just to let the client know the server received it.
- Specify token storage locations suited to the client environment and threat model.
- Limit lifetime alongside granted scope according to risk.
- Maintain an incident procedure for when tokens or root credentials are compromised.

Encrypting tokens at rest reduces certain storage risks, but does not prevent a token from being stolen after the application decrypts it or misused on the client side.

## 6. JWT: verify evidence, do not just decode contents

JWT is a format capable of carrying claims. Seeing three dot-separated segments or reading the JSON inside does not prove the token is valid.

Decode functions typically just convert the representation into readable data. They do not necessarily verify signature, issuer, audience, or timestamps. Requirements must mandate proper **verify/validate** behavior according to a defined token profile.

### Verification conditions for an access token profile

| Component | What must be specified | Design pitfalls to avoid |
| --- | --- | --- |
| Issuing source | Trusted issuer from approved configuration | Trusting whatever `iss` the token self-declares |
| Verification key | Key bound to issuer and trusted key management mechanism | Using keys or URLs chosen arbitrarily by the token without control |
| Algorithm | Allowed algorithm set compatible with key type and profile | Accepting an algorithm simply because the token header requests it |
| Signature or equivalent protection | Cryptographic evidence verified using an appropriate library | Decoding only and using claims directly |
| Audience | Token issued for this API or a resource set including this API | Accepting tokens intended for another service |
| Time | `exp`, `nbf` if present, and profile time constraints | Ignoring expiration or loosening clock skew without bound |
| Token type and purpose | Evidence must be an access token type supported by the API | Using ID tokens or tokens from another flow |
| Identity claims | Required claims with types and meanings matching contract | Using email or arbitrary fields as a stable identity |

For profiles requiring expiring tokens, the presence and validity of `exp` must be checked; do not treat a missing claim as an infinitely lived token. Whether `iat` or other claims are mandatory depends on the profile; do not assume all JWTs share the same claim set.

Clock skew is a bounded tolerance for clock drift, not an excuse to accept expired tokens arbitrarily. Synchronize system clocks and put tolerance values into controlled configuration.

Do not hand-roll signature verification algorithms. The chosen library must be configured to enforce the exact profile and application conditions required, rather than assuming all checks are enabled automatically.

### Do not use claims before verification

Certain unverified details might be inspected to select a configuration within a trusted set, yet they remain untrusted input. They must not be relied upon to grant permissions, build an authoritative identity, or fetch an arbitrary key source.

For instance, `kid` should only help look up a key within the key set bound to an accepted issuer. It is not a file path, database query, or network address that the application is allowed to use directly.

Similarly, `iss`, `jku`, or key metadata inside a token must not turn into permission to fetch an arbitrary URL. Multi-issuer systems need an explicit catalog of allowed issuers and key sources.

### Identity should be namespaced by issuer

Two different issuers can use the same `sub` value for two different people. If the system supports multiple issuers, identity typically needs to be bound to both issuer and subject per the chosen model.

Email, display name, or a tenant code supplied by the request should not replace that binding. Mapping to internal accounts must follow clear rules, especially when emails can change or one person belongs to multiple tenants.

## 7. Opaque tokens and introspection

Not every access token is a JWT. An opaque token can be a value whose meaning the API cannot read directly. The API verifies it via an authoritative service or a designed session/token lookup mechanism.

Key requirements include:

1. Call only the trusted, configured verification endpoint over an appropriately protected channel.
2. The API authenticates itself to the verification service using the mechanism provisioned for that API.
3. Verify active status, timestamps, audience or resource bindings, and identity details per contract.
4. Do not treat a response that merely parses successfully as proof the token is active.
5. Specify timeouts, caching, failure behavior, and acceptable revocation latency.

If introspection results are cached, a revoked token may still be accepted during the allowed cache window. This is a property that must be documented and accepted, not an operational detail to overlook.

### Distinguish invalid tokens from inability to verify

These two scenarios are different:

- The authoritative service confirms the token is inactive.
- The API receives no answer due to timeout or dependency unavailability.

Neither may proceed into protected business logic without valid evidence per policy. However, response codes, metrics, and operational handling may differ. Dependency failures can return a temporary error, such as 503 per contract, instead of falsely concluding the user's credential is invalid.

An offline JWT verification design can continue processing using valid cached trusted keys when the issuer is temporarily unreachable. That is not skipping authentication provided all policy conditions remain satisfied. Limits on key freshness and required data must be clearly defined; do not allow caches to stay expired indefinitely just to keep the system running.

## 8. Gateway and backend boundaries

A system often places an API gateway or reverse proxy in front of services. The gateway may verify tokens and forward identity information to the backend.

Example internal header:

```http
X-Authenticated-Subject: user-42
```

This header is trustworthy only when all necessary design conditions are met. Having `Authenticated` in the name does not create trust.

You must specify:

- Where and how the backend can be called directly.
- How the gateway handles identity headers sent by clients.
- How the gateway–backend channel authenticates the sender and protects integrity.
- How identity is bound to the request, target service, and time if internal assertions are used.
- Which component verifies initial evidence and which verifies forwarded information.
- Whether identity can be spoofed via an alternate route or network path.

One option is for the backend to independently verify the appropriate access token. Another option is for the backend to trust only protected internal assertions under a clear contract. The choice depends on architecture; security requirements must state all conditions of the chosen approach.

Do not forward a token to every service without checking audience and scope. If a token is intended for API A, having A send it to B does not automatically make it valid evidence for B.

### User identity and calling service identity are not always the same

When service A calls B on behalf of a user, it may be necessary to distinguish the represented user from the application making the call. Keeping only a `userId` field while losing caller information can cause distorted traceability and policy enforcement.

Delegation rules or token exchange, if used, must identify these principals per the chosen protocol. Do not invent a custom header to replace all delegation relationships.

## 9. Processing pipeline for a protected endpoint

A processing flow can be described as follows:

```text
Request arrives at protected route
    → read credential per contract and input limits
    → select verifier from trusted configuration
    → verify evidence, timestamps, issuer, and intended audience
    → create authenticated internal identity
    → check permissions for action and resource
    → execute business logic
```

Authentication must complete before the endpoint's business side effects occur. A request must not create an order and only afterward discover the token is expired.

The pseudocode below illustrates responsibilities, not an authentication implementation to copy in place of a library or framework:

```text
handleProtectedRequest(request):
    credential = readCredentialStrictly(request)

    if credential is absent:
        return authenticationRequired()

    verification = configuredVerifier.verify(credential)

    if verification is INVALID:
        recordBoundedAuthenticationFailure()
        return invalidCredential()

    if verification is UNAVAILABLE:
        recordVerificationDependencyFailure()
        return verificationUnavailable()

    identity = mapVerifiedEvidenceToIdentity(verification)

    if identity cannot be established under the accepted profile:
        return invalidCredential()

    if not authorizationPolicy.allows(identity, request.action, request.resource):
        return forbidden()

    return executeBusinessOperation(identity, request)
```

`configuredVerifier` here must include the checks of the chosen mechanism. It must not be implemented with a function that merely decodes a JWT and returns `VALID`.

Internal identity should be passed via a security context or a data type with clear provenance. The business layer should not re-read `userId` from an untrusted header and bypass the established identity.

In systems using thread pools or asynchronous processing, the security context must be bound and cleared with proper lifecycle management. Do not allow subsequent requests to accidentally inherit leftover identity from a prior request. If a job executes later on a user's behalf, specify both the timing of permission checks and the job's delegation limits.

## 10. Responses when authentication fails

An API using bearer tokens typically needs to distinguish the following cases:

| Situation | Meaning | Typical behavior |
| --- | --- | --- |
| Missing evidence on a protected endpoint | No basis for authentication | 401 with appropriate challenge |
| Invalid or expired token | Evidence is not accepted | 401 per the API's bearer contract |
| Authenticated but insufficient permissions | Valid identity, permissions not met | 403 per authorization policy |
| Malformed credential or conflicting sources | Request violates contract | Reject per published rules; may be 400 depending on error type |
| Cannot complete verification due to dependency failure | No valid evidence to proceed | Do not execute business logic; return availability error per contract |

Example of missing bearer token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/json

{"code":"AUTHENTICATION_REQUIRED","message":"Authentication is required for access."}
```

For unaccepted tokens, the API may provide bearer error details matching the contract, but should not put raw tokens, key details, stack traces, or internal configuration in the response.

Machine-facing APIs should generally return API error responses rather than issuing a 302 redirect to an HTML login page. Clients need to distinguish credential errors from business data errors and infrastructure errors using a published interface.

Do not return a 200 response containing a "token invalid" message as if the request succeeded. Client, retry, and observability layers often rely on HTTP status codes for handling.

Public error verbosity must also be weighed. An endpoint accepting passwords may need generic messages to limit account enumeration; operational details should be recorded with controlled reason codes on an appropriate channel.

## 11. Credential lifecycle, revocation, and key rotation

### Do not promise instant revocation if the mechanism lacks that property

A JWT verified offline by an API using a trusted key can continue to be accepted until expiration, unless the API has additional revocation information or checks related state changes.

Logging out of a UI does not automatically delete tokens that were already copied. Revoking a refresh token can block issuing new access tokens but does not necessarily immediately invalidate all previously issued access tokens.

Requirements must clearly describe:

- Which events mandate invalidating a credential.
- Maximum acceptable latency between the event and API rejection.
- Which mechanism satisfies that latency.
- When the revocation mechanism is unreachable, how the API behaves.

Solutions may include short-lived tokens, introspection, session state checks, or designed revocation lists. Do not use a solution name to replace measurable metrics.

### Key rotation must preserve trust boundaries

Rotating signing keys must account for issued tokens, token lifetimes, key caches, and incident scenarios. Normal rotation may require an overlap period between new and old keys; when key compromise is suspected, emergency policies may require different behavior.

APIs should obtain keys from configured trusted sources, limit cache durations, and have appropriate update mechanisms. Do not perform an unbounded network fetch for every unknown `kid` sent by a client; that can turn authentication into a resource exhaustion vector or trigger cascading failures.

Verification criteria need to cover valid tokens during rotation, tokens using disallowed keys, and temporary key-source unavailability.

### API keys also have a lifecycle

API keys must have an owner, purpose, state, and revocation mechanism. Avoid a single key shared across multiple partners because compromise makes identifying the source and rotating individually difficult.

Even unpredictable keys can leak via logs or source code. The ability to rotate keys without modifying application code and the time window to invalidate old keys are operational requirements that must be designed in.

## 12. Browsers, cookies, and CSRF

When an API is called from a browser, how credentials are attached affects the threat model.

With session cookies, browsers can attach cookies automatically based on cookie rules and request policies. Therefore, CSRF must be considered for state-changing operations alongside session authentication.

Attributes such as `Secure`, `HttpOnly`, `SameSite`, domain/path scope, and cookie lifetime must fit the architecture. They have different effects: `HttpOnly` restricts JavaScript from reading cookies, yet does not stop every request initiated by a malicious page in the same context.

With bearer tokens readable by JavaScript, the risk of token theft via XSS must be assessed. Do not choose a storage location merely for programming convenience or because a generic checklist claims that place is "safe."

Some architectures use a backend-for-frontend (BFF) to manage credentials server-side with a separate browser session. If used, specify the session, CSRF, cookie boundaries, and backend-to-API calls; do not assume adding a server layer automatically solves every risk.

CORS governs certain aspects of response access from code running in a browser. It is not a mechanism for authenticating API callers and does not prevent non-browser clients from sending requests directly.

## 13. Observability and abuse controls

The system needs visibility into authentication activity without leaking credentials through the observability mechanisms themselves.

Useful data, depending on privacy and operational policies, includes:

- Request ID and timestamp.
- Endpoint or endpoint group.
- Authentication mechanism type.
- Outcome along with a reason code from a finite set.
- Verified identity if available and permitted to log.
- Caller metadata sufficient for abuse analysis per policy.

Do not take `sub` from an unverified token and log it as an authenticated account. Invalid credential events can be logged without attributing them to an authoritative identity.

Values written to logs need length limits and log-format sanitization. Do not log raw Authorization headers, refresh tokens, API keys, private keys, or full introspection responses containing sensitive data.

Abuse controls can be placed at multiple points:

| Control point | Purpose |
| --- | --- |
| Token issuance or login endpoint | Limit credential stuffing, brute-force attempts, and resource consumption |
| Token verification or introspection endpoint | Prevent unbounded checks from overloading dependencies |
| Key refresh mechanism | Limit refreshes triggered by unknown `kid` values and key-source failures |
| Resource API | Rate-limit traffic by principal and source per design |

Rate limiting does not replace authentication. A request allowed through a rate limiter must still provide valid evidence. Similarly, hard account lockouts based on failed attempts can be abused to cause denial of service; policies need to balance risk and have defined behavior.

## 14. Verifiable security requirement templates

The table below illustrates requirements for an orders API using access tokens from a configured issuer. Figures for lifetimes, caches, and timeouts must be determined by the project based on risk; do not leave those items as implicit defaults with no accountable owner.

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| API-AUTHN-01 | Every protected data-access route and HTTP method must authenticate before business processing; public routes must be in an explicit allowlist | Route inventory and sending unauthenticated requests to each route group, including new routes and other methods |
| API-AUTHN-02 | The API must accept credentials only at the published location and syntax | Verify tokens in query string, conflicting credential sources, and duplicate headers create no bypass paths |
| API-AUTHN-03 | Access tokens must only be accepted when issuer, audience, token type, cryptographic proof, and timestamps meet the approved profile | Test tokens with wrong issuer, audience, signature, expiry, or purpose are all rejected |
| API-AUTHN-04 | Internal identity must only be constructed from successful verification results and mapped per the chosen namespace | Modifying `userId` in body or headers does not alter the authenticated identity |
| API-AUTHN-05 | Protected business logic cannot be entered when evidence is missing or unverifiable per policy | Induce verifier/dependency failure and verify no business side effects |
| API-AUTHN-06 | Gateway–backend boundary prevents identity spoofing and has no direct call path bypassing the contract | Test forged headers, alternate channels, and direct backend requests per deployment model |
| API-AUTHN-07 | Credential revocation meets the published maximum latency per credential type | Measure from revocation time to API rejection, including cache behavior |
| API-AUTHN-08 | Key rotation is controlled and does not trust arbitrary key sources specified by requests | Test new/old keys per policy, unknown `kid`, and failing key source |
| API-AUTHN-09 | Credentials do not appear in logs, error responses, or routine telemetry | Send identifiable test credentials and inspect in-scope observability channels |
| API-AUTHN-10 | Responses distinguish authentication failures, insufficient permissions, and availability errors per contract | Verify status codes, challenges, error schemas, and client behavior |
| API-AUTHN-11 | Security context is not mixed across concurrent requests or asynchronous tasks | Send concurrent requests with different identities and verify business context |
| API-AUTHN-12 | Credential issuance and verification mechanisms have appropriate resource limits and abuse signals | Test input limits, timeouts, rate limits, and reason codes without leaking secrets |

A complete requirement needs an implementation owner and verification environment. For example, API-AUTHN-06 cannot be accepted solely via a unit test of a header-reading function if the risk depends on network configuration or TLS termination.

## 15. Acceptance scenarios for the orders API

### 15.1. Valid token for the right API

```text
Given:
  Endpoint GET /api/orders/{id} is protected.
  Token is issued by an allowed issuer.
  Token is active and audience matches the orders API.
  Identity claims satisfy the API profile.

When:
  Request sends the token in the Authorization header per contract.

Then:
  The API creates an internal identity from verified evidence.
  The API proceeds to the authorization step for the requested order.
  Successful authentication does not by itself decide that the order may be returned.
```

### 15.2. Valid signature but wrong audience

```text
Given:
  Token has a valid signature from a trusted issuer.
  Token was issued for a different API.

When:
  Token is used at the orders API.

Then:
  Resource access authentication is rejected.
  No business operation is executed.
  Response follows the authentication error contract.
```

This case demonstrates that signature verification is necessary but insufficient. Multiple APIs trusting the same issuer does not make every token from that issuer usable everywhere.

### 15.3. Self-declared header does not change principal

```text
Given:
  Request carries a valid token for user A.
  Client adds X-User-Id for user B.

When:
  Request traverses a supported API access path.

Then:
  Authoritative identity does not become user B.
  Untrusted header is handled per the edge policy.
  Authorization uses the verified identity.
```

### 15.4. Verification service unavailable

```text
Given:
  Token type requires a result from a verification dependency.
  No valid cached result exists per policy.
  Dependency times out.

When:
  Request arrives at a protected endpoint.

Then:
  Business logic is not executed based on an unverified identity.
  The API returns an availability error per contract.
  Appropriate dependency failure metric or event is emitted.
  Raw credential is not logged for diagnostics.
```

## 16. Verification case matrix

| Case | Outcome to protect |
| --- | --- |
| Missing token | Does not enter protected business logic |
| Empty, oversized, or malformed token | Controlled rejection without unbounded resource processing |
| Tampered token payload or signature | No trusted identity created |
| Token from unlisted issuer | Rejected even if structurally valid |
| Token with wrong audience | Cannot reuse evidence from another resource |
| Expired or not-yet-valid token | Rejected per published timestamps and clock skew |
| ID token used instead of access token | Rejected if it does not match the token type supported by the API |
| Disallowed algorithm | Token cannot select a weaker verification method |
| Unknown `kid` or arbitrary key URL metadata | Does not read local files or make network calls outside trusted sources; refresh is bounded |
| Conflicting multiple credentials | Gateway and backend do not pick different identities |
| Missing or wrong-type identity claims | Does not infer identity from an arbitrary fallback field |
| Client-supplied identity header | Does not override verified identity |
| Revoked credential | Rejected within committed latency |
| Routine or emergency key rotation | Behavior matches respective policy without unintended trust expansion |
| Valid token without sufficient permissions | Passes authentication, blocked at authorization |
| Concurrent requests from multiple users | No security context cross-contamination |
| Verifier or key-source failure | Behavior matches policy without skipping verification |
| Failed request logged | Useful diagnostic info without leaking secrets |

Credentials used for verification should be generated for test environments and managed under those environments' rules. Do not copy production tokens into documentation, reports, or repositories as evidence.

When verifying "no business side effects," check the exact effects the endpoint can cause: data writes, event emissions, notifications, or job creation. Observing only the HTTP status code may be insufficient if processing occurred before authentication checks.

## 17. Common specification mistakes

### "We have HTTPS so requests are already trusted"

HTTPS protects the channel between TLS termination points. It does not replace verifying access tokens or client identities under the chosen mechanism. When TLS terminates at a proxy, the proxy–backend boundary must also be examined.

### "JWT claims are readable so it is authenticated"

Decode does not equal verify. Claims only form the basis of an identity when the token passes full profile validation, including issuer, audience, timestamps, and purpose.

### "The API is inside an internal network so skip authentication"

Network location can be one layer of control, but does not by itself prove service identity. You must define the trust model, access paths, and requirements for when an internal machine or service is compromised.

### "The gateway authenticated it so the backend trusts all headers"

True only when the design protects header provenance and the transport channel while blocking bypass paths. A client able to set an identity header itself is not authentication evidence.

### "When the identity provider fails, fail open to preserve uptime"

This strips the endpoint of its security property precisely when the system is hardest to observe. Design valid caching, fallback, and availability errors upfront; do not replace them by skipping evidence verification.

### "Logging out means all access tokens immediately become invalid"

This capability depends on token type and revocation mechanisms. Requirements must state measurable latency and proof of compliance, rather than relying on UI behavior.

### "Authentication succeeded so the resource may be viewed"

The API still needs to verify permissions on the appropriate action, object, and tenant. Valid identity merely provides a trustworthy input to that decision.

## 18. Turning security goals into concrete design

For every protected API, the team should trace a complete path: how principals obtain credentials, where the API receives evidence, what conditions the verifier checks, how identity is mapped, and how the business layer receives that identity.

Next, tie this path to failure scenarios: wrong-audience tokens, key changes, compromised credentials, dependency timeouts, unconfigured new routes, or requests taking a different network path. Each scenario must have observable behavior and an accountable owner.

API authentication design meets its goal when protected requests proceed only with contract-valid evidence, identity cannot be replaced by self-declared data, and the system preserves these conditions on both success and failure paths. Deciding what an authenticated principal may do with each resource then belongs to the authorization layer.
