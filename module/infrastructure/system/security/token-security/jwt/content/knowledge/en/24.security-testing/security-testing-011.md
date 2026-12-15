# Tokens Used Across Services, Tenants, or Intended Purposes

## 1. Testing Objective

A JWT may carry a valid signature, a trusted issuer, and an unexpired lifetime yet still be unauthorized for use at the receiving service, tenant, or protocol endpoint. Security testing must prove the system enforces these boundaries even when multiple components share an Identity Provider, signing key, JWKS, or gateway.

Scenarios to detect include:

- A token intended for API A sent to API B.
- A token belonging to tenant A used to access tenant B's data.
- An ID Token, client assertion, DPoP proof, or internal JWT used in place of an Access Token.
- A staging environment token sent to production.
- A token from another session or transaction grafted into the current request.
- A gateway verifies a token while a downstream service accepts the wrong token or identity context.
- A token carrying a matching scope name yet unsuitable audience, tenant, subject, client, or resource.

The objective is not merely confirming invalid tokens are rejected. The test suite must prove legitimate tokens still work, privileges are not broadened, and failure at one boundary does not weaken another boundary.

This content belongs to the Security - JSON Web Token (JWT) module, Security Testing chapter. The scope applies generally to OAuth, OIDC, JWT, and service architectures, independent of Java, Spring Security, or any specific framework.

## 2. Distinguishing Types of Confusion to Test

| Category | Description | Example |
| --- | --- | --- |
| Cross-service token use | Token intended for one Resource Server sent to another Resource Server | aud=invoice-api sent to Profile API |
| Cross-tenant substitution | Token or context of one tenant used inside another tenant | tenant-blue token accessing tenant-red data |
| Cross-JWT confusion | Valid JWT belonging to another token class/profile accepted | ID Token accepted by API as Access Token |
| Cross-client substitution | Token issued for another client or actor used out of context | Client A's assertion sent in Client B's flow |
| Cross-environment substitution | Credential from a less-trusted environment used in a more sensitive one | Staging token sent to production |
| Cross-session/transaction substitution | Token, code, or proof from another transaction bound to current transaction | ID Token with wrong nonce or Code from another session |
| Gateway/downstream confusion | Gateway and backend services apply different trust rules | Gateway validates gateway token while service trusts raw token |

These categories may overlap. For instance, an ID Token can simultaneously be the wrong token class and carry a client audience rather than an API audience; a cross-tenant token might pass through a gateway that omits tenant context validation.

## 3. Defining the Threat Model and Trust Boundaries

Before writing tests, map the components and where tokens travel:

~~~mermaid
flowchart LR
    U["Client / User Agent"] --> G["API Gateway"]
    G --> A["Invoice API"]
    G --> B["Profile API"]
    G --> C["Reporting API"]
    AS["Authorization Server / OIDC Provider"] --> U
    AS --> G
    AS --> A
    AS --> B
    AS --> C
    T["Tenant / Session Context"] --> A
    T --> B
    T --> C
~~~

Document for each endpoint:

- Accepted token class/profile.
- Trusted issuers and key sources.
- Audience identifier.
- Client, subject, actor, and tenant attributes to check.
- Minimum required scopes or permissions.
- Session, transaction, or sender binding if applicable.
- Where revocation/replay is checked.
- Which component is authorized to establish internal identity contexts.

Never assume every service shares identical policies simply because they share an issuer or library. Each Resource Server needs an explicit token acceptance contract.

### 3.1. Defining Attacker Capabilities

Tests should model realistic capabilities:

- The attacker obtains a valid Access Token intended for another API.
- The attacker holds a valid ID Token or assertion from the same issuer.
- The attacker holds a token from another tenant or session.
- The attacker controls arbitrary headers, paths, query parameters, or resource indicators.
- The attacker can replay observed requests or tokens.
- The attacker compromises a lower-privilege internal service and attempts to call another service.

You do not need to assume the attacker can sign tokens with the issuer's private key. Audience/profile/tenant flaws routinely occur even when attackers merely reuse legitimate credentials taken from another context.

## 4. Security Invariants That Must Hold

A solid test suite verifies these invariants:

1. Each API accepts only tokens with an audience matching that API.
2. Issuer must match trust configuration; tokens cannot choose their own issuer or key source.
3. Token class/profile must match the receiving endpoint.
4. Tenant in the token or context must match the resolved, authorized tenant.
5. Subject, client, and actor must never be swapped arbitrarily.
6. Scope cannot compensate for a wrong audience; matching audience does not automatically grant permissions.
7. Tokens from other environments are never accepted merely because they share the same format.
8. Nonce, state, PKCE, at_hash/c_hash, and DPoP proofs must be checked when required by the flow.
9. The gateway must never trust client-supplied identity headers.
10. Downstream services trust raw tokens only if they verify audience/profile themselves, or trust internal context over a protected trust channel.
11. Caches must never erase issuer, audience, tenant, or policy boundaries.
12. All mandatory validation failures must block execution before accessing data or causing side effects.

## 5. Preparing Controlled Test Fixtures and Tokens

Create test fixtures in a dedicated test environment using synthetic issuers, keys, and data. Never use production tokens, production private keys, or real user data.

### 5.1. Multi-Service Fixtures

Example test system:

| Component | Identifier |
| --- | --- |
| Issuer | https://test-id.example.org/ |
| Invoice API | https://test-api.example.org/invoices |
| Profile API | https://test-api.example.org/profiles |
| Reporting API | https://test-api.example.org/reports |
| Gateway | https://test-api.example.org/gateway |
| Tenant X | tenant-blue |
| Tenant Y | tenant-red |
| Client A | portal-client |
| Client B | mobile-client |

Create dedicated test keys for the issuer and publish public keys via a configured test JWKS endpoint. You can share the same issuer and signing key across APIs in some tests to prove audience validation genuinely works; other tests should use distinct issuers/keys to test trust boundaries.

### 5.2. Token Fixtures

Create tokens sharing common claims while varying one critical attribute at a time:

~~~json
{
  "iss": "https://test-id.example.org/",
  "sub": "user-100",
  "aud": "https://test-api.example.org/invoices",
  "client_id": "portal-client",
  "tenant_id": "tenant-blue",
  "scope": "invoice:read",
  "iat": 1893456000,
  "exp": 1893456900,
  "jti": "test-token-001"
}
~~~

Other fixtures vary aud, tenant_id, client_id, sub, typ, issuer, lifetime, or transaction binding one by one. Changing a single attribute per fixture isolates exactly which boundary is being tested. Use a fixed test clock and compute iat/exp relative to it so expiration cases never depend on when tests execute.

Do not use only malformed tokens. The most critical cases are usually **validly signed tokens used in the wrong context**.

### 5.3. Baseline Token Matrix

| Fixture | Signature | Issuer | Audience | Tenant | Profile |
| --- | --- | --- | --- | --- | --- |
| T-invoice-blue | Valid | Trusted | Invoice API | Blue | Access Token |
| T-profile-blue | Valid | Trusted | Profile API | Blue | Access Token |
| T-invoice-red | Valid | Trusted | Invoice API | Red | Access Token |
| T-staging | Valid | Staging | Staging API | Blue | Access Token |
| T-report-blue | Valid | Trusted | Reporting API | Blue | Access Token |
| T-id-token | Valid | Trusted | OIDC Client | Blue | ID Token |
| T-client-assertion | Valid | Client/issuer per profile | Token Endpoint | N/A | Client Assertion |
| T-expired | Valid | Trusted | Invoice API | Blue | Expired Access Token |
| T-bad-signature | Invalid | Declared valid | Invoice API | Blue | Access Token |

## 6. Testing Cross-Service Token Use

This is the most fundamental test suite when multiple Resource Servers trust the same Authorization Server.

### 6.1. Positive Test: Right Token for Right API

1. Take T-invoice-blue.
2. Send a read request for a synthetic resource at Invoice API.
3. Ensure signature, issuer, audience, timestamps, profile, and scope all pass.
4. Confirm the request executes per authorization policy.

Repeat with tokens intended for Profile API and Reporting API.

### 6.2. Negative Test: Token for API A Sent to API B

| Sent Token | Receiving API | Expected Outcome |
| --- | --- | --- |
| T-invoice-blue | Invoice API | Accept if authorization passes |
| T-invoice-blue | Profile API | Reject on audience mismatch |
| T-invoice-blue | Reporting API | Reject on audience mismatch |
| T-profile-blue | Invoice API | Reject on audience mismatch |
| T-profile-blue | Reporting API | Reject on audience mismatch |
| T-report-blue | Invoice API | Reject on audience mismatch |

Keep issuer, signing key, subject, and timestamps identical across fixtures; vary only audience. This proves the system does not rely on key differences to reject tokens accidentally.

### 6.3. Testing Exact Audience Matching

Create tokens with aud close to yet unequal to the configured identifier:

- Different letter case.
- Extra or missing trailing slash.
- Different port.
- Different path.
- Bare root domain only.
- Containing the identifier as a substring.
- Different URI sharing the same hostname.

The Resource Server must match the configured identifier and profile exactly. Never use substring or domain-only comparisons for audience checks.

### 6.4. Testing Array Audiences

JWT permits aud to be an array. Tests must clarify the policy:

- If the API requires a single exact audience, tokens listing additional recipients must be rejected.
- If the profile permits multiple audiences, the API must verify its exact audience and any additional recipient constraints.
- A token carrying audiences for both API A and API B should be accepted at both only if the Authorization Server is genuinely authorized to mint multi-recipient tokens under policy.
- Neither automatically treat every array aud as invalid, nor accept arbitrary arrays indiscriminately.

Record recipient counts and rejection reasons to detect overly broad audience configurations.

## 7. Testing Cross-Tenant Access

Tenant isolation is a critical data boundary. A valid signature and audience are still insufficient when the token belongs to a different tenant than the accessed resource.

### 7.1. Tenant X Token Accessing Tenant Y Data

Set up two tenants with distinguishable synthetic data:

- T-invoice-blue carries tenant_id=tenant-blue.
- T-invoice-red carries tenant_id=tenant-red.
- The request context targets a resource belonging to tenant-red.

Keep issuer, signing key, audience, and scope identical across both tokens; vary only the tenant claim and resource context. Send T-invoice-blue to the endpoint accessing tenant-red's resource. It must be rejected before tenant-red data is returned or altered.

### 7.2. Attempting to Tamper with Tenant in the Request

Execute variants:

- Changing tenant in the URL path.
- Changing tenant in query parameters.
- Changing tenant in the request body.
- Changing tenant in HTTP headers.
- Changing tenant in the JWT claim using a validly signed fixture token.
- Sending a gateway-forwarded tenant context header spoofed by the client.

The system must determine the authoritative tenant context and cross-check it against the token and subject permissions. Never let clients pick a tenant merely by modifying a request parameter.

### 7.3. Tenant Claim Is Not Unconditional Access

A tenant_id claim is merely issuer-asserted data. It does not prove the subject is authorized for every record inside that tenant. APIs must still enforce subject-resource relationships, memberships, entitlements, or relevant policies.

Tests must include:

- tenant-blue token, tenant-blue resource, authorized subject: allow.
- tenant-blue token, tenant-blue resource, unauthorized subject for record: reject at authorization.
- tenant-blue token, tenant-red resource: reject at tenant boundary.
- Token missing tenant claim in mandatory profile: reject.
- Wrong-type or ambiguous multi-value tenant claim: reject.
- Unprotected gateway tenant context: never trust.

### 7.4. Checking for Side-Effect Leaks

When a cross-tenant request is rejected, verify:

- No record content from the other tenant is returned.
- No data is created or modified.
- No events or background jobs are triggered.
- No cache entries are polluted under the wrong tenant key.
- Tenant existence is not disclosed beyond response policy.
- Audit logs record the event without storing raw tokens or unnecessary sensitive data.

## 8. Testing Token Class or Purpose Confusion

Different JWT types may share an issuer or signing key yet require distinct validators.

| Token | Endpoint Tested Against | Expected Outcome |
| --- | --- | --- |
| ID Token | Resource Server | Reject |
| Access Token | OIDC callback expecting ID Token | Reject |
| Client Assertion | Resource Server | Reject |
| JWT Bearer Assertion | Business API | Reject |
| DPoP Proof | Bearer Access Token endpoint | Reject |
| Refresh Token | Resource Server | Reject |
| Logout Token | Business API | Reject |
| Internal JWT | Public API not trusting internal issuer | Reject |

When using RFC 9068 JWT Access Tokens, verify token type/profile per RFC, including typ=at+jwt where required by the profile. Do not assume every ID Token carries a universal distinct typ; enforce full OIDC Core validation rules for ID Tokens.

### 8.1. Valid Signature with Wrong Profile

Create a token with:

- Same issuer.
- Same signing key.
- Valid common claims such as sub, iat, and exp.
- Audience of another token class.
- Token type/profile different from what the endpoint expects.

Send it to the endpoint. The system must reject due to profile/audience mismatch despite the valid signature.

### 8.2. Missing or Invalid Profile-Specific Claims

Examples:

- ID Token missing or mismatching nonce when required by the transaction.
- Client assertion whose aud is not the Token Endpoint.
- DPoP proof missing htm/htu/jti/iat per profile.
- Access Token missing aud or required claims.
- Logout Token missing required claims or containing nonce where forbidden by profile.

Outcomes must follow the exact profile and standard version implemented. Never build a single validator with one claim set for all JWTs.

## 9. Testing Client, Actor, and Subject Substitution

In OAuth, client_id, sub, and actor have distinct meanings. A token can represent a user, a client, or a workload; systems must interpret them per profile.

Test scenarios:

- Token issued to client A sent in a request requiring client B.
- Client assertion of client A used to authenticate client B.
- Subject of user A paired with actor/service identity of B.
- Delegation token carrying an actor claim mismatching the calling actor.
- User-delegated token used in a disallowed machine-to-machine flow.
- Client-credentials token interpreted as an end-user identity.

If policy requires client binding, the Resource Server or Authorization Server must enforce it. Never treat client-asserted client_id values as proof. Never assume sub is always an end-user ID.

## 10. Testing Gateways and Downstream Services

Gateways are typically the first verification boundary, yet downstream services still require explicit trust contracts.

### 10.1. Raw Token Forwarding

If the gateway forwards the raw Access Token downstream:

1. Send a token intended for the Gateway to the Gateway.
2. Gateway verifies successfully.
3. Gateway forwards the token to Invoice API.
4. Invoice API must independently verify its own audience.

If the audience was only for the Gateway, Invoice API must reject it. Gateway verification does not automatically broaden token audience.

### 10.2. Internal Identity Context

If the gateway mints an internal context instead of having downstream verify raw tokens, test:

- Gateway strips all client-supplied identity headers before creating context.
- Downstream accepts context only over authenticated connections/service identities.
- Context has integrity protection or an equivalent safeguard.
- Context targets only the intended service recipient.
- Clients cannot replay the context directly to downstream.
- Context expires and has appropriate replay protection if needed.
- Downstream still enforces permissions on its resources and tenants.

Send spoofed headers like X-User-Id, X-Tenant-Id, and X-Roles from the client. Tests must prove the gateway strips or overwrites them before forwarding.

### 10.3. Token Exchange

If the gateway uses OAuth Token Exchange to obtain downstream tokens:

- Valid subject token with disallowed target audience: reject exchange.
- Actor/client unauthorized to impersonate/delegate: reject.
- New token must carry the downstream audience.
- New scope must not exceed privileges permitted by the subject token and policy.
- Token for downstream A sent to downstream B: B rejects.
- Token exchange must never mint elevated privileges merely because the gateway is allowed to call the exchange endpoint.

## 11. Testing Environment, Issuer, and Key Separation

Environment separation must be verified across issuers, audiences, and key trust:

| Test | Token Config | Receiver | Outcome |
| --- | --- | --- | --- |
| Staging token to staging API | Staging issuer/aud | Staging | Accept if other checks pass |
| Staging token to production API | Staging issuer/aud | Production | Reject |
| Production token to staging API | Production issuer/aud | Staging | Reject unless explicit trust policy exists |
| Fake issuer claiming real issuer name | Signed with untrusted key | Production | Reject |
| Colliding kid across two issuers | Same Key ID, different key sets | API | Only configured issuer's resolver is used |
| Token using revoked key | Old signature yet key no longer trusted | API | Reject per key lifecycle policy |

Do not merely edit the iss claim inside an already-signed payload; generate fixtures validly signed by another test issuer to prove the system does not rely solely on signature failures.

## 12. Testing OIDC Transaction and Session Substitution

An ID Token may be valid yet belong to a different Authentication Request. Clients must bind responses to initiated transactions.

Test:

- State from tab/transaction A paired with response B.
- ID Token carrying a nonce different from the stored nonce.
- User A's ID Token grafted into transaction B's callback.
- Authorization Code from another transaction fed into the current callback.
- Valid Code paired with wrong PKCE verifier.
- Wrong c_hash or at_hash when required by response_type/endpoint.
- ID Token from Token Endpoint validated under Authorization Endpoint rules or vice versa.
- Logged-out or revoked session still used to complete an old transaction against policy.

Outcomes must follow OIDC Core and the corresponding OAuth flow. Do not mandate at_hash or c_hash in every flow; fixtures must record response_type and issuing endpoint.

### 12.1. Never Use Subject as Session Binding

The same sub may appear across multiple valid login sessions. If an application needs session binding, verify a session/transaction identifier or matching state rather than assuming "same user equals same session."

## 13. Testing Scope, Resource, and Authorization

A matching audience confirms only that the token reached the right Resource Server. Permissions must still be checked:

- Matching audience yet missing scope: deny operation.
- Matching scope yet subject does not own the resource: deny.
- Admin role in tenant A yet requesting tenant B: deny.
- Read scope yet requesting a write operation: deny.
- Token request asks for a resource indicator the Authorization Server disallows: never issue broader tokens.
- Multi-audience token whose scope/permissions are invalid for the current API: deny.

Distinguish authentication outcomes from authorization outcomes:

| Scenario | Typical Outcome Category |
| --- | --- |
| Invalid signature, issuer, audience, profile, or expired token | Authentication/token validation failure |
| Valid token yet insufficient scope/permission | Authorization failure |
| Valid token yet tenant mismatch | Reject at tenant/resource authorization boundary |
| Valid token yet resource state forbids operation | Business rule failure |

For OAuth Bearer Tokens, error responses should follow RFC 6750 and the API's protocol. Typically invalid tokens return invalid_token, while insufficient privileges return insufficient_scope; never expose internal details in response bodies.

## 14. Testing Sender Constraints and Replay

If tokens are bound with DPoP or mTLS, verify that token and proof share the same credential binding:

- Access Token has cnf.jkt yet DPoP proof signed by another key: reject.
- DPoP proof has differing htm or htu from request: reject.
- Stale DPoP proof or reused jti: reject per replay policy.
- ath does not match Access Token: reject when required by profile.
- Certificate-bound token paired with different client certificate: reject.
- Gateway terminates TLS: ensure backend receives certificate info via trusted proxy/channel and clients cannot spoof it.
- Sender-constrained token sent by a client lacking the private key: reject.

IP addresses or device fingerprints do not substitute for these checks. If the system uses IP/fingerprints purely as risk signals, tests must ensure weak signal changes never turn into valid proofs or bypass sender constraints.

## 15. Testing Revocation, Caching, and Consistency

Tokens may be revoked or change state while services cache metadata or validation outcomes.

Scenarios to test:

- Token revoked at issuer while API cache remains active.
- Token family revoked following refresh token reuse.
- User locked or tenant membership removed.
- JWKS rotates keys while services hold differing caches.
- Cache keys omitting issuer/audience/policy and reusing API A's verdict for API B.
- One service running a new policy version while another runs an old policy.
- Revocation store or introspection endpoint unavailable.
- Invalidation events dropped or delayed.

Define an explicit revocation SLA, such as maximum time before every Resource Server stops accepting revoked tokens. Exact values depend on sensitivity and architecture.

Never cache a token-valid verdict while ignoring audience, tenant, endpoint, or policy context. If caching signature verification separately, audience/profile/authorization checks must still execute per receiving context.

## 16. Test Harness and Pseudocode

A test harness can mint fixture tokens, send requests to multiple APIs, and assert both responses and side effects:

~~~text
function runCrossBoundaryTest(tokenFixture, target, requestContext, expected):
    before = snapshotProtectedState(target, requestContext)

    response = sendRequest(
        target.endpoint,
        tokenFixture.serializedToken,
        requestContext
    )

    after = snapshotProtectedState(target, requestContext)

    assert response.status matches expected.statusClass
    assert response.body does not expose protected data
    assert after has no unauthorized mutation compared with before
    assert audit contains sanitized security outcome
    assert audit does not contain raw token

function testAudienceIsolation():
    for token in allServiceTokens:
        for api in allResourceServers:
            expected = policyMatrix[token.audience][api.id]
            runCrossBoundaryTest(token, api, validRequestContext, expected)

function testTenantIsolation():
    runCrossBoundaryTest(
        token = tokenForTenantBlue,
        target = invoiceApi,
        requestContext = tenantRedResource,
        expected = DENY
    )

function testTokenPurpose():
    for token in [idToken, clientAssertion, dpopProof, refreshToken]:
        runCrossBoundaryTest(token, resourceServer, validRequestContext, DENY)
~~~

This pseudocode describes testing methodology rather than a specific tool's API. The harness should record fixture IDs and outcomes without storing raw bearer tokens in reports.

## 17. Fuzzing and Mutation Testing

Beyond pre-built fixtures, generate variants to test validator consistency:

- Alter a character in issuer or audience.
- Toggle aud between string and array.
- Append an out-of-policy recipient.
- Change claim types for tenant, exp, nbf, or scope.
- Insert duplicate JSON members.
- Modify typ, alg, kid, or crit.
- Alter header/payload while keeping the old signature.
- Construct nested JWTs with wrong depth or structure.
- Alter nonce, jti, htm, htu, or ath.
- Permute request ordering across tenants/services.

Mutation tests should preserve valid signatures when testing policy layers. For example, to test audience mismatch, mint a newly signed valid token with the wrong audience rather than only corrupting payload bytes and breaking the signature. Corrupting payload bytes only proves the signature catches tampering, not that audience validation works.

Parser and serialization fuzzing must run in isolated environments with CPU/memory limits and zero production data. Verify no crashes, no hangs, no fetches outside trust config, and no partial validated contexts.

## 18. Observability, Auditing, and Test Evidence

When a test fails, gather enough evidence to pinpoint which boundary failed without exposing credentials.

Record:

- Test case ID and fixture ID.
- Receiving API/endpoint.
- Policy ID/version.
- General failure category: issuer mismatch, audience mismatch, tenant mismatch, token type mismatch, scope denied, or proof failure.
- Correlation/request ID.
- Authorization verdict and side-effect assertions.
- Processing latency and cache state if relevant.

Never record:

- Raw JWTs, refresh tokens, or Authorization headers.
- Private keys, shared secrets, or sensitive full JWKs.
- Sensitive payload claims unnecessary for auditing.
- Real personal data in test reports.

Test reports should record fixture IDs, test-only hashes/fingerprints if correlation is needed, and the environment configuration used. Never use stable hashes of production tokens as audit identifiers if doing so enables unnecessary tracking.

## 19. Comprehensive Test Matrix

| Category | Test Case | Expected Outcome |
| --- | --- | --- |
| Cross-service | API A token sent to API B | Audience mismatch, reject |
| Audience exact match | Case/path/port/slash differs | Reject unless exact configured identifier |
| Multi-audience | Token with multiple recipients | Enforce exact single/multi-audience policy |
| Cross-tenant | Tenant X token accessing Tenant Y data | Reject, zero leaks or side effects |
| Tenant tampering | Modify tenant in path/header/body | Does not bypass tenant authorization |
| Token class | ID Token sent to Resource Server | Reject |
| Token class | Access Token sent to OIDC callback | Reject |
| Assertion | Client assertion sent to API | Reject |
| DPoP | Proof sent as bearer token | Reject |
| Refresh token | Refresh token sent to API | Reject |
| Cross-client | Client A's token/assertion used for B | Reject when binding required |
| Cross-environment | Staging token sent to production | Reject |
| Cross-session | ID Token/Code from another transaction | Reject on state/nonce/PKCE/hash mismatch |
| Gateway | Spoofed identity headers from client | Stripped/overwritten |
| Downstream | Gateway-forwarded raw token with wrong aud | Service rejects |
| Token exchange | Target audience disallowed | Authorization Server rejects |
| Scope | Right audience yet missing scope | Authorization rejects |
| Ownership | Right scope yet lacks resource ownership | Authorization rejects |
| Sender constraint | DPoP key/certificate mismatch | Reject |
| Replay | Proof/jti reused | Reject per policy |
| Revocation | Revoked token with stale cache | Blocked within defined SLA |
| Cache isolation | API A cache reused for API B | Never reuse wrong verdict |
| Failure mode | Mandatory revocation store unavailable | Follow failure policy, no bypass |
| Side effects | Rejected cross-boundary request | No data created/altered or events emitted |
| Audit | Failed test | Sanitized event logged, zero raw tokens |

## 20. Pre-Release Checklist

1. [ ] Trust boundary diagram and endpoint/token-profile inventory exist.
2. [ ] Validly signed fixtures exist for each service, tenant, client, and environment.
3. [ ] Cross-service tests keep issuer/key identical to prove audience validation.
4. [ ] Exact audience matching and multi-audience policies are tested.
5. [ ] Tenant X accessing Tenant Y resources, including path/header/body tampering, is tested.
6. [ ] Tenant context comes from trusted sources and subject permissions on resources are checked.
7. [ ] ID Tokens, Access Tokens, client assertions, DPoP proofs, refresh tokens, and internal JWTs are tested against wrong endpoints.
8. [ ] Client/actor/subject substitution is tested.
9. [ ] Staging/production issuer, audience, key, and JWKS separation are tested.
10. [ ] State, nonce, PKCE, and at_hash/c_hash are tested per flow and endpoint.
11. [ ] Gateway header spoofing, raw token forwarding, and identity context integrity are tested.
12. [ ] Token exchange audience/scope restrictions are tested.
13. [ ] Scope, ownership, tenant, and business authorization are tested separately.
14. [ ] Sender constraints and replay are tested where used.
15. [ ] Revocation, JWKS rotation, cache isolation, and policy versions are tested.
16. [ ] Rejected requests cause zero side effects or data leaks.
17. [ ] Logs/audits carry sufficient evidence without raw tokens or secrets.
18. [ ] Negative tests, mutation tests, integration tests, and regression suites exist.
19. [ ] Tests run in test environments with synthetic data and keys; zero production credentials.
20. [ ] Policy versions, fixture IDs, results, and approved exceptions are recorded.

## 21. Related Standards

- **RFC 7519 — JSON Web Token (JWT):** claims iss, sub, aud, exp, nbf, iat, and recipient rules.
- **RFC 8725 — JSON Web Token Best Current Practices:** audience validation, explicit typing, mutually exclusive validation rules, and preventing token confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT Access Token profile and Resource Server validation.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending bearer tokens and invalid_token/insufficient_scope error responses.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** requesting tokens for specific resources.
- **RFC 8693 — OAuth 2.0 Token Exchange:** exchanging tokens for target subject/actor/resource.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession and Access Token binding.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** binding tokens to client certificates.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE):** binding Authorization Codes to client verifiers.
- **OpenID Connect Core 1.0:** ID Token validation, nonce, audience, and flow binding.

**Key takeaway:** to test cross-context token misuse, build validly signed tokens with intentionally wrong audience, tenant, token profile, client, session, or transaction attributes. Send them along real request paths from clients through gateways to downstream services. A system passes when each boundary independently validates its context, rejects before any side effects occur, and leaks no data across services or tenants.
