# Token Audience: Restricting Tokens to the Right Receiving API

## Learning Objectives

After this lesson, learners will be able to:

1. Explain audience (aud) as the identifier of the resource server for which a token is issued to be used.
2. Distinguish aud from issuer, subject, client_id, scope, and authorized party.
3. Distinguish the audience of an OAuth access token from the audience of an OpenID Connect ID token.
4. Validate aud in string or array form and match it exactly against the configured resource identifier.
5. Understand the risks of token substitution, token forwarding, and confused deputy when multiple APIs share tokens.
6. Design per-resource token issuance using resource indicators and authorization server policies.
7. Verify audience alongside signature, issuer, expiration, token type, and required claims.
8. Handle both JWT access tokens and opaque access tokens via introspection.
9. Understand the limits of audience in the browser: aud limits where a token can be used, yet does not stop XSS from stealing or using the token at the intended API.
10. Test valid/invalid audience tokens and monitor errors safely in a staging environment.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; while practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, and security headers. In browser-side token security, audience helps restrict which resource servers are permitted to accept a token, thereby reducing the risk of a token issued for one API being misused or forwarded to another API.

## 1. What Problem Does Audience Solve?

A system often has multiple APIs:

    Browser application
          |
          +------> Orders API
          |
          +------> Billing API
          |
          +------> Profile API

A user logging in once may receive access tokens to call multiple services. If every API accepts the same token without checking whom the token was issued for, the token can be used outside its original intended destination.

Example:

1. The browser obtains an access token to read orders.
2. The token is mistakenly sent to the Billing API due to a frontend or gateway misconfiguration.
3. The Billing API checks only signature and expiration, not audience.
4. The Billing API may accept a token intended only for the Orders API.

The audience claim solves the recipient boundary: a token must explicitly specify the resource server or group of resource servers permitted to accept it. Each API checks whether the token has an audience matching that API itself.

### Audience Is Not Action Permissions

Audience answers:

**Which resource server was this token issued for?**

Scope answers:

**Which actions is this token allowed to perform within the resource?**

Example:

    aud   = https://orders-api.example.test
    scope = orders.read orders.write

The token is intended for the Orders API, with permissions to read and write orders. The Billing API should not accept that token simply because the signature is valid or it contains a similarly named scope.

## 2. Claims to Distinguish

Claims commonly appearing in tokens have different meanings:

| Claim | Meaning | Question Answered |
| --- | --- | --- |
| iss | Issuer, the party issuing the token | Who issued the token? |
| sub | Subject, the principal the token refers to | Whom or which entity does the token represent? |
| aud | Audience, intended resource server/recipient | Who is the token intended to be received by? |
| client_id | OAuth client that requested or is bound to the token | Which client application requested the token? |
| scope | Set of granted permissions or actions | What is the token allowed to do? |
| exp | Expiration time | Is the token still valid in time? |
| nbf | Not before time | Is the token allowed to be used yet? |
| iat | Issued at time | When was the token created? |
| jti | Token identifier | Can a specific token be identified? |
| azp | Authorized party in the OpenID Connect context | Which party is authorized to use the ID token? |

Do not substitute one claim for another. A token with a valid sub and appropriate scope must still be rejected if aud is not intended for the API receiving the request.

### Audience Differs from Browser Origin

An origin is the tuple of scheme, host, and port of a browser document:

    https://app.example.test

Audience is a resource server identifier agreed upon by the authorization server and the API:

    https://orders-api.example.test

The two values may match or differ depending on architecture. An audience can also be a URI identifier that is not a URL users open directly. Do not infer aud from window.location.origin and do not construct audiences by concatenating hostnames.

The API must use its configured canonical resource identifier, comparing according to the issuer's exact convention. Do not arbitrarily lowercase, strip trailing slashes, or normalize URIs unless the token-issuing system defines that normalization.

## 3. What Form Does aud Take in a JWT?

According to JSON Web Token (JWT), aud can be a StringOrURI or an array of StringOrURI:

    {
      "iss": "https://identity.example.test/",
      "sub": "user-123",
      "aud": "https://orders-api.example.test",
      "exp": 1790000000
    }

Or:

    {
      "iss": "https://identity.example.test/",
      "sub": "user-123",
      "aud": [
        "https://orders-api.example.test",
        "https://reporting-api.example.test"
      ],
      "exp": 1790000000
    }

In JWT, audience values are case-sensitive per StringOrURI rules. The API must match exactly against its registered and configured identifier.

### String Audience

If aud is a string:

    "aud": "https://orders-api.example.test"

The Orders API accepts it only when this value equals its expected audience.

### Array Audience

If aud is an array, the token is targeted at the listed audiences. A resource server can check whether its own audience is within that set, per the token profile and system policy.

However, a broad audience array increases the number of resource servers that can accept the same token. Prefer tokens dedicated per API when architecture allows. Only issue multi-audience tokens when there is a clear reason and all listed resource servers are trusted at the same required level.

### General JWT vs. JWT Access Token Profile

In general JWTs, aud is not a mandatory claim for every JWT type. However, an access token profile or system token contract may require aud. For example, JWT Profile for OAuth 2.0 Access Tokens (RFC 9068) requires audience in access tokens conforming to that profile.

An API must not ignore aud simply because a JWT library allows the claim to be absent. Define the accepted token profile and reject tokens missing audience when the profile requires it.

## 4. Access Tokens and ID Tokens Have Different Audiences

This is a critical distinction in systems using OpenID Connect.

### Access Token Audience

An access token is issued for a client to call a resource server. Therefore, aud identifies the API or resource the access token is intended for.

Example:

    {
      "iss": "https://identity.example.test/",
      "sub": "user-123",
      "aud": "https://orders-api.example.test",
      "client_id": "shop-web",
      "scope": "orders.read",
      "exp": 1790000000
    }

The Orders API is the receiving resource server and must verify its own audience.

### ID Token Audience

An ID token is issued by the authorization server to an OpenID Connect client so the client can verify the user's identity. In an ID token, aud must contain the client_id of the receiving OIDC client per OpenID Connect rules.

Example:

    {
      "iss": "https://identity.example.test/",
      "sub": "user-123",
      "aud": "shop-web",
      "exp": 1790000000
    }

Here shop-web is the client application, not the Orders API.

### Do Not Send ID Tokens to APIs as Access Tokens

ID tokens and access tokens serve two different purposes:

| Characteristic | ID Token | Access Token |
| --- | --- | --- |
| Recipient | OIDC client | Resource server/API |
| Audience is typically | client_id | Resource identifier/API |
| Purpose | Confirm login result and user authentication info | Grant access to resources per granted permissions |
| Used as bearer credential to call API | No | Yes, per token profile |

If an API accepts an ID token merely because the signature is valid, the API may suffer token substitution. An attacker could submit a token issued for a client to an API where the API was not the intended recipient.

The resource server must clearly define the accepted access token type, check the resource audience, and verify claims per the profile. Never use an ID token instead of an access token.

### azp Does Not Replace aud

In OpenID Connect, azp (authorized party) indicates the client authorized to use the ID token in certain situations. When an ID token has multiple audiences, the client needs to apply OpenID Connect's azp validation rules.

azp is not an API audience claim. Do not use azp to bypass aud checks and do not treat client_id as a resource server.

## 5. How Scope, Role, and Audience Work Together

A valid access token must have both the right recipient and the right permissions.

Example:

    {
      "iss": "https://identity.example.test/",
      "sub": "user-123",
      "aud": "https://orders-api.example.test",
      "scope": "orders.read",
      "exp": 1790000000
    }

The Orders API verifies:

1. Token was issued by a trusted issuer.
2. Signature is valid and algorithm is permitted.
3. Audience contains the exact Orders API.
4. Token is not expired and nbf has been reached.
5. Token type matches the API's access token profile.
6. Scope contains orders.read.
7. User has permission to read the specific order.

Audience does not automatically grant orders.read. Nor does scope turn a token intended for the Billing API into a valid token for the Orders API.

### Example Audience and Scope Matrix

| Token | Audience | Scope | Orders API |
| --- | --- | --- | --- |
| A | Orders API | orders.read | Accept for read operations if other checks pass |
| B | Orders API | orders.write | Accept for write operations if other checks pass |
| C | Billing API | orders.read | Reject due to wrong audience |
| D | Orders API | billing.pay | Insufficient permissions for reading/writing orders |
| E | Orders API | orders.read | Still reject if token is expired or signature is invalid |

After verifying the token, the backend still needs to enforce ownership, tenant, and object-level policies. The orders.read scope does not automatically allow a user to read orders of another tenant.

## 6. Audience Restriction During Token Issuance

Audience must be decided at the authorization server or token issuer based on the resources the client is allowed to access.

### Resource Indicator

OAuth 2.0 Resource Indicators (RFC 8707) defines the resource parameter so the client can specify the resource server for which it wants a token.

Example request to the authorization server:

    POST /oauth/token
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &code=AUTHORIZATION_CODE
    &redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback
    &client_id=shop-web
    &resource=https%3A%2F%2Forders-api.example.test

The authorization server checks whether the resource is registered or allowed by policy. The server can then issue a token with the corresponding audience.

Never blindly copy the client-sent resource value into aud. The issuer must verify the resource identifier, whether the client is permitted to request that resource, and the corresponding user consent/scope.

### Separate Tokens per API

Suppose the client needs to call Orders and Billing:

    Token A:
      aud = https://orders-api.example.test
      scope = orders.read

    Token B:
      aud = https://billing-api.example.test
      scope = invoices.read

The frontend or BFF must send the right token to the right API. If Token A is sent to the Billing API, the Billing API rejects it due to audience mismatch.

Per-resource tokens reduce impact if one API is misconfigured or a token leaks in one integration flow.

### Sending Tokens to the Right API from the Browser

Example sending an access token to the right API via the Authorization header:

    const response = await fetch(
      "https://orders-api.example.test/api/orders",
      {
        headers: {
          Authorization: "Bearer " + ordersAccessToken
        }
      }
    );

Do not put tokens in query strings, fragments, navigation URLs, or resource names. Do not log the Authorization header in the frontend. Browser DevTools can still show requests for a testing user; therefore, use only test tokens when debugging and do not share screenshots/logs containing credentials.

### Do Not Use Overly Broad Audiences

Example:

    "aud": [
      "https://orders-api.example.test",
      "https://billing-api.example.test",
      "https://admin-api.example.test"
    ]

This token can be accepted by multiple resource servers. If a less-protected API is compromised, a broad token can expand the blast radius.

Only use multi-audience when resources truly require the same token and share an equivalent trust boundary. Never add an admin API to audience merely to reduce token requests.

## 7. Resource Servers Must Verify Audience

Each API must know its own exact audience identifier. This value comes from trusted configuration, not from the request or unverified claims.

Example configuration:

    EXPECTED_ISSUER=https://identity.example.test/
    EXPECTED_AUDIENCE=https://orders-api.example.test

Processing flow:

    Receive Authorization: Bearer <token>
                 |
                 v
    Verify format and token profile
                 |
                 v
    Verify signature with trusted key
                 |
                 v
    Check issuer, audience, expiry, token type
                 |
                 v
    Check scope/role and object permissions
                 |
                 v
    Allow or reject request

Never decode a JWT and trust claims immediately. A JWT payload is just Base64URL-encoded data, not proof of authenticity. Signature verification or a trusted introspection mechanism must happen before trusting claims.

A signed JWT (JWS) is not synonymous with an encrypted JWT. An access token payload can usually be read by anyone holding the token. Do not put passwords, private keys, payment data, or internal secrets into claims assuming the signature conceals the content.

### Exact aud Check

Pseudo-code:

    function hasExpectedAudience(aud, expectedAudience) {
      if (typeof aud === "string") {
        return aud === expectedAudience;
      }

      if (Array.isArray(aud)) {
        return aud.some((value) =>
          typeof value === "string" &&
          value === expectedAudience
        );
      }

      return false;
    }

This function only illustrates the audience check. It does not verify signature, issuer, expiration, or token type. Never use this function alone to validate a JWT.

### Do Not Normalize Audience Arbitrarily

Avoid:

- Comparing only the hostname and ignoring scheme or port.
- Using endsWith() or contains().
- Stripping trailing slashes unless specified by the issuer.
- Decoding and modifying claims before signature verification.
- Accepting any aud if the claim is missing.
- Using an audience taken from a query parameter or request header as the expected value.

Audience is a semantic identifier agreed upon by the issuer and resource server. Compare by exact identifier.

## 8. Full JWT Verification, Not Just aud

Audience is only one step in validation. The resource server must validate tokens per the agreed profile.

Steps typically include:

1. Accept only signing algorithms in the configured allowlist.
2. Verify signature using a public key belonging to the trusted issuer.
3. Verify iss exactly.
4. Verify aud contains the expected resource identifier.
5. Verify exp and nbf with a small, bounded clock skew.
6. Verify token type/profile, such as JWT access token per RFC 9068.
7. Verify required claims such as client_id, sub, iat, or jti if required by the profile.
8. Verify scope/role.
9. Verify permissions on the specific resource.

### Do Not Trust Key URLs from the Token

Do not automatically fetch keys from jku or x5u specified by an arbitrary token header. Obtain JWKS from a configured issuer or verified metadata. Look up kid within the trusted key set and reject when no matching key is found.

### Algorithm Allowlist

Do not let the token decide which algorithm is accepted. Explicitly configure algorithms suitable for the issuer, reject alg=none, and prevent algorithm confusion between HMAC and asymmetric signatures.

### Token Type and Substitution

If the API accepts JWT access tokens per RFC 9068, verify the profile and typ as required, typically at+jwt in the JOSE header. Token type is part of validation; it does not replace audience.

Do not accept an arbitrary JWT just because the issuer signed it validly. One issuer can issue many types of JWTs for different purposes.

## 9. Opaque Access Tokens and Introspection

Not every access token is a JWT. An authorization server may issue an opaque token—a string carrying no JWT claims that the resource server can decode on its own.

Example:

    Authorization: Bearer 7c3f...opaque-value

The resource server can call an introspection endpoint per RFC 7662 over an authenticated server-to-server channel:

    POST /oauth/introspect
    Content-Type: application/x-www-form-urlencoded

    token=OPAQUE_ACCESS_TOKEN

Illustrative response:

    {
      "active": true,
      "iss": "https://identity.example.test/",
      "sub": "user-123",
      "aud": ["https://orders-api.example.test"],
      "client_id": "shop-web",
      "scope": "orders.read",
      "exp": 1790000000
    }

The resource server must verify active, audience, and required fields per its contract with the issuer. Never give introspection credentials to the browser and never call introspection directly from an SPA.

If the authorization server does not return aud, the resource server needs another verified contract to know which resource the token is intended for. Do not infer audience from the mere fact that the token was sent to the endpoint.

### Caching Introspection

Introspection results can be cached briefly to reduce load, yet must be balanced against token revocation capability. Long caches delay revocation enforcement. For sensitive operations, consider revalidation or short TTLs per the threat model.

## 10. Token Forwarding and Confused Deputy

A common mistake in multi-API architectures is service A receiving a token intended for A and forwarding that token directly to service B.

Example:

    Browser
       |
       | token aud=orders-api
       v
    Orders API
       |
       | forward raw token
       v
    Billing API

The Billing API must reject it because the token is not intended for the Billing API.

### Why Is Forwarding Dangerous?

- The token may carry broader scopes than service B needs.
- Service B might accidentally accept a token not intended for it.
- Service A can become a confused deputy, exercising user permissions on the wrong resource.
- Logging or tracing across multiple services increases places where the token can leak.
- If the token is stolen, the blast radius is larger if multiple APIs accept it.

### The Right Way to Handle It

When the Orders API needs to call the Billing API:

1. The Orders API authenticates the request and user context.
2. The backend obtains a new token intended for the Billing API via client credentials, token exchange, or an appropriate delegation mechanism.
3. The authorization server checks policy and issues a token whose aud is the Billing API.
4. The Billing API verifies issuer, audience, and permissions.
5. Services pass only the minimal required context, never forwarding raw bearer tokens that are not intended for the target resource.

OAuth Token Exchange (RFC 8693) can be used in some architectures to exchange tokens by actor/subject and target resource. Exchanges must still have clear policies; it is not a mechanism that automatically escalates tokens to higher privileges.

## 11. Audience and Browser Applications

Browsers generally do not verify tokens themselves to decide real access permissions. The resource server is where audience validation is enforced.

### SPA Calling Multiple APIs

An SPA may need tokens for multiple resources:

    SPA
      |
      +-- token for Orders API --> Orders API
      |
      +-- token for Billing API --> Billing API

The client should request tokens for the right resource as supported by the authorization server. Do not take a token for API A and use it for API B.

The frontend may read claims to display state or support UX, yet must never treat decoding aud in JavaScript as proof the token is valid. Users can alter client code, and unverified payloads are untrustworthy. The resource server must verify tokens and audiences on every request.

### Audience Does Not Protect Tokens from XSS

If XSS steals a token intended for the Orders API, its audience is still valid at the Orders API. Audience only causes the Billing API to reject that token; it does not stop an attacker from using the token at the designated resource.

Other risk-reduction layers:

- Prevent XSS using output encoding, CSP, and Trusted Types.
- Restrict tokens to short lifetimes and minimal scopes.
- Avoid storing long-lived bearer tokens in localStorage/sessionStorage.
- Consider a Backend-for-Frontend (BFF) keeping tokens server-side and using HttpOnly, Secure, appropriate SameSite session cookies.
- For SPAs needing to call APIs directly, keep tokens in memory when possible and minimize lifetime.
- Use sender-constrained tokens like DPoP when supported by the architecture and browser client.

Keeping tokens in memory reduces persistent storage, yet active XSS can still read tokens or call APIs on behalf of the user. A BFF also does not replace XSS and CSRF defenses.

### Audience Is Not CORS

They are two different control mechanisms:

| Mechanism | Question |
| --- | --- |
| CORS | Which origin's JavaScript does the browser allow to read cross-origin responses? |
| Token audience | Which resource server is permitted to accept the token? |

An API can allow CORS from app.example.test yet must still reject an access token with the wrong audience. Conversely, a valid-audience token does not cause the browser to let JavaScript read the response if CORS is invalid.

Do not use CORS instead of audience validation, and do not use aud instead of authorization or CORS.

## 12. Sender-Constrained Tokens and the Limits of Audience

Audience restriction limits which resource server accepts a token, yet a bearer token can still be used by someone else if stolen and sent to the right resource server.

With bearer tokens:

- Anyone possessing the token can try to use it while it remains valid.
- The resource server checks signature/audience/scope, yet does not necessarily know whether the sender is the original client.

### DPoP

Demonstrating Proof of Possession (DPoP) binds a token to a client's public key. The client sends a DPoP proof per request; the resource server verifies the proof and corresponding binding.

The token can contain a cnf claim with the key's thumbprint. The resource server must verify the DPoP proof per RFC 9449, including method, URI, timestamp, jti, access-token hash when applicable, and nonce if required by the server.

DPoP does not replace audience. The token must still target the right resource server. DPoP also does not stop XSS running in the browser from using the key or making requests on behalf of the user if the attacker controls the execution context.

### Mutual TLS

For clients capable of managing certificates, OAuth mTLS can bind tokens to the client's certificate. The resource server verifies the certificate matches the confirmation claim.

This is typically an option for backend/service clients or managed-device environments; it is not the default solution for ordinary browser SPAs.

### Combining Layers

    Token validation:
      signature + issuer + audience + time + type + scope
                         |
                         v
      sender constraint (DPoP or mTLS if used)
                         |
                         v
      authorization by user, tenant, and object

Each layer handles a different type of risk. Never skip audience simply because DPoP or mTLS is in use.

## 13. Audience Errors and API Responses

When a token is not intended for the current resource server, the API must reject the request.

Example:

    HTTP/1.1 401 Unauthorized
    WWW-Authenticate: Bearer error="invalid_token"

Do not return sensitive details such as internal audience lists, unpublished service names, or token claims in client responses.

### Distinguishing 401 and 403

| Case | Typical Response |
| --- | --- |
| Missing token, bad signature, expired, or wrong audience | 401 Unauthorized, invalid_token |
| Token valid for API but lacks scope/permissions | 403 Forbidden, insufficient_scope or appropriate authorization error |
| User lacks permission for a specific object | 403 or 404 per resource-enumeration defense policy |

Do not leak detailed reasons to attackers. Internal logs can record reason codes such as invalid_audience, invalid_issuer, or insufficient_scope without logging raw tokens.

### Do Not Redirect Wrong-Audience Tokens

Do not automatically forward a wrong-audience token to another API or try multiple audiences until one accepts it. That masks routing bugs and can cause token confusion.

The client must request a token for the right resource from the authorization server.

## 14. Logging and Safe Token Handling

Audience validation identifies which resource receives a token, yet logs and telemetry can still expose tokens.

Do not log:

- Intact Authorization headers.
- JWTs or opaque tokens.
- Refresh tokens, DPoP private keys, or client secrets.
- Temporary tickets usable for authentication.
- Query strings containing credentials.

Minimal metadata that can be logged:

- Validation outcome.
- Error codes such as invalid_audience.
- Configured issuer identifier.
- Internal resource server identifier.
- Client ID or pseudonymous subject per log policy.
- JTI or token fingerprint if needed for investigation with controlled retention.
- Request correlation ID.

JTIs and fingerprints can still correlate user activity; store them only with purpose, restricted access, and retention limits.

When a token sent to the wrong API is discovered:

1. Reject the token at the resource server receiving the wrong audience.
2. Identify the client, service, or gateway that sent the wrong token.
3. Check whether the token was accepted by a wrong-audience API due to missing validation.
4. If the token may have been exposed, revoke it or wait for expiration per issuer capabilities.
5. Fix resource mapping and token acquisition.
6. Check whether logs/APM stored raw tokens and redact if needed.
7. Add regression tests for APIs receiving wrong-audience tokens.

## 15. Example Checking Audience in an API

Pseudo-code for a resource server:

    const expectedIssuer = "https://identity.example.test/";
    const expectedAudience = "https://orders-api.example.test";

    async function authenticateRequest(request) {
      const token = readBearerToken(request);
      if (!token) {
        throw unauthorized("missing_token");
      }

      const verified = await verifyJwtSignature(token, {
        trustedIssuer: expectedIssuer,
        allowedAlgorithms: ["RS256"]
      });

      const claims = verified.payload;

      if (claims.iss !== expectedIssuer) {
        throw unauthorized("invalid_issuer");
      }

      if (!hasExpectedAudience(claims.aud, expectedAudience)) {
        throw unauthorized("invalid_audience");
      }

      if (!isValidTimeWindow(claims.exp, claims.nbf)) {
        throw unauthorized("invalid_token_time");
      }

      if (verified.header.typ !== "at+jwt") {
        throw unauthorized("invalid_token_type");
      }

      return claims;
    }

This is pseudo-code, not a complete JWT library. verifyJwtSignature must verify signatures using a trusted JWKS, handling kid, issuer, and configured algorithms. isValidTimeWindow must check exp/nbf per the profile, small clock skew, and required claims. Checking typ at+jwt only applies when the issuer issues tokens per that JWT access token profile; do not apply it mechanically to every access token.

After authenticateRequest(), authorization middleware proceeds to check scope, role, tenant, and object-level permissions.

### Do Not Roll Your Own JWT Algorithm

In production:

- Use maintained JWT/OAuth libraries.
- Configure trusted issuers and JWKS endpoints outside the token.
- Pin algorithms per configuration.
- Validate all claims per the profile.
- Handle key rotation and safe JWKS caching.
- Never log raw tokens on exceptions.

## 16. Practice Testing Audience

Use only dummy tokens or test tokens in local/staging environments. Never paste real access tokens into public JWT debugging websites or share tokens via chat/logs.

### Step 1 — Prepare Two Resource Servers

Create two test APIs:

    Orders API:
      expectedAudience = https://orders-api.example.test

    Billing API:
      expectedAudience = https://billing-api.example.test

Use the same test issuer, but different audiences.

### Step 2 — Obtain a Token for the Orders API

Ask the authorization server to issue a token for the Orders API resource using the resource indicator mechanism or configured mapping.

Inspect the payload after the token has been verified in the test environment:

    aud = https://orders-api.example.test
    scope = orders.read

### Step 3 — Call the Right API

Send the token to the Orders API:

    GET /api/orders
    Authorization: Bearer ORDERS_TEST_TOKEN

Expected result: the token is accepted if signature, issuer, expiration, token type, scope, and object permissions are all valid.

### Step 4 — Misdirect to the Billing API

Send the same token to the Billing API:

    GET /api/invoices
    Authorization: Bearer ORDERS_TEST_TOKEN

Expected result: the Billing API returns 401 invalid_token due to audience mismatch. Must not fall back to Orders API or ignore aud.

### Step 5 — Test ID Token Substitution

Use an ID token from a test OIDC client to call the Orders API.

Expected result: the Orders API rejects it because an ID token is not an access token for the Orders resource. Check both token type/profile and audience.

### Step 6 — Test Negative Cases

- aud is missing.
- aud is a wrong string.
- aud is an array not containing the current API.
- aud contains multiple resources not permitted by policy.
- wrong issuer.
- bad signature or disallowed alg.
- expired token or nbf not yet reached.
- token has right audience but lacks scope.
- token has right audience/scope but user lacks object permission.
- opaque token introspection returns active=false or wrong aud.

Do not edit a JWT payload and expect the token to stay valid; modifying claims without re-signing must fail signature verification.

### Testing Matrix

| Test Case | Token / Condition | Expected Result |
| --- | --- | --- |
| Right resource | aud is Orders API | Orders API proceeds to check scope and permissions |
| Wrong resource | aud is Billing API | Orders API rejects with 401 |
| Missing aud | Token lacks audience in a required profile | Reject |
| Wrong aud type | aud is number/object | Reject |
| Valid array aud | Array contains Orders API and policy permits | Can accept per policy |
| Overly broad array aud | Contains unnecessary extra resources | Warn/do not issue per least privilege |
| ID token | Token intended for OIDC client | API rejects |
| Wrong issuer | iss mismatch | Reject |
| Bad signature | Tampered payload | Reject |
| Expired | exp in the past | Reject |
| Not yet valid | nbf in the future beyond clock skew | Reject |
| Missing scope | Right audience, insufficient scope | 403 or authorization error |
| No object permission | Right scope but object belongs to another user | Reject |
| Opaque token active=false | Introspection reports inactive | Reject |
| Opaque token wrong aud | Introspection aud lacks current resource | Reject |
| Forward token to wrong resource | Orders token sent to Billing API | Billing API rejects |

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Verifying only signature and exp | A valid token could still be intended for another API | Verify aud against the resource server |
| Skipping aud when claim is missing | Accepts tokens with no explicit recipient | Require audience per the token profile |
| Using scope instead of audience | Tokens from other APIs may be accepted | Check both aud and scope |
| Confusing client_id with aud | Accepts tokens intended for a client instead of a resource | Distinguish clients and resource servers |
| Sending ID tokens to APIs | Token substitution | APIs only accept the appropriate access token profile |
| Using azp instead of aud | Wrong token recipient | Apply proper OIDC and OAuth rules |
| Accepting any audience in an array | Expands where tokens are accepted | Multi-audience only with explicit policy |
| Matching hostnames by suffix | Spoofed origins/resources can slip through | Match exact configured identifier |
| Deriving aud from request Host | Clients/proxies can influence expected value | Use static audience from trusted config |
| Forwarding raw tokens across all services | Confused deputy and token reuse | Request a new token for the target resource |
| Thinking aud stops XSS from stealing tokens | Attackers still use the token at the right-audience API | Defend against XSS, use BFF, short-lived tokens, and sender constraints |
| Thinking CORS replaces audience | APIs can accept wrong-resource tokens | CORS and aud enforce two different boundaries |
| Checking aud only at the gateway | Downstream services may receive wrong tokens | Each resource server verifies tokens per policy |
| Decoding JWT and trusting claims | Unverified payload | Verify signature and profile before trusting claims |
| Logging tokens for debugging | Credentials leaked via logs/APM | Redact tokens, log error codes and correlation IDs |

## 18. Reinforcement Questions

**Question 1.** What does the audience of an access token identify?

**Answer:** The resource server or group of resource servers permitted to accept the token. The API must verify whether the audience contains its own identifier.

**Question 2.** How does aud differ from scope?

**Answer:** aud identifies the token's recipient; scope specifies the actions/permissions granted at that resource.

**Question 3.** What is the audience of an ID token typically?

**Answer:** The OIDC client_id of the client receiving the ID token. APIs must not use ID tokens in place of access tokens.

**Question 4.** Can JWT aud be an array?

**Answer:** Yes. JWT allows aud to be a string or an array of StringOrURI. The resource server must validate per the agreed profile and policy.

**Question 5.** Must audience always equal the SPA's origin?

**Answer:** No. Audience is the API's resource identifier; origin is the browser document's identifier. The two values may differ.

**Question 6.** If the Orders API receives a token intended for the Billing API, what should it do?

**Answer:** Reject the token due to wrong audience. The client or service must request a token intended for the target resource.

**Question 7.** Does audience prevent a token from being stolen and used at the right API?

**Answer:** No. Audience only limits which resource accepts the token. Short-lived tokens, XSS defenses, BFF, or sender-constrained tokens are needed to reduce replay risk.

**Question 8.** How is audience checked for an opaque token?

**Answer:** The resource server calls a trusted introspection endpoint and checks audience/metadata per its contract with the authorization server.

## 19. Summary

Audience specifies which resource server is permitted to accept an access token. Each API must match aud against its configured canonical resource identifier, while also verifying signature, issuer, expiration, token type, scope, and object-level permissions. Audience does not replace scope, client_id, sub, or authorization.

Do not confuse access token audiences with ID token audiences: ID tokens are for OIDC clients, while access tokens are for resource servers. When an application calls multiple APIs, prefer separate tokens per resource; do not forward one API's token to another API. With opaque tokens, use introspection and verify audience per the issuer contract.

In the browser, audience does not prevent XSS from stealing tokens or using tokens at the intended API. Combine audience restrictions with short-lived tokens, minimal scopes, XSS defenses, a BFF, or sender-constrained tokens where appropriate. CORS controls cross-origin response reading; audience controls which resource server accepts the token. The two mechanisms are independent and both require proper configuration.

## References

1. [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): aud, iss, sub claims and JWT rules.
2. [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and validation claims.
3. [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource parameter and audience restriction at token issuance.
4. [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token audience, client_id, and azp.
5. [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection for opaque access tokens.
6. [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens for target resources and actors in multi-service architectures.
7. [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens via proof-of-possession.
8. [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth 2.0 security best practices.
